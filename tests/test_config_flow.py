"""Tests for the Sugar Valley NeoPool config flow."""

from __future__ import annotations

import asyncio
from typing import Any
from unittest.mock import AsyncMock, MagicMock, PropertyMock, patch

import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.sugar_valley_neopool.config_flow import (
    NeoPoolConfigFlow,
    NeoPoolOptionsFlow,
    get_topics_from_config,
)
from custom_components.sugar_valley_neopool.const import (
    CONF_CONNECTION_ERROR_RATE_THRESHOLD,
    CONF_DEVICE_NAME,
    CONF_DISCOVERY_PREFIX,
    CONF_ENABLE_REPAIR_NOTIFICATION,
    CONF_FAILURES_THRESHOLD,
    CONF_NODEID,
    CONF_OFFLINE_TIMEOUT,
    CONF_RECOVERY_SCRIPT,
    DEFAULT_ENABLE_REPAIR_NOTIFICATION,
    DEFAULT_FAILURES_THRESHOLD,
    DEFAULT_OFFLINE_TIMEOUT,
    DEFAULT_RECOVERY_SCRIPT,
    DOMAIN,
)
from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from .conftest import SAMPLE_NEOPOOL_PAYLOAD, create_mqtt_message

MOCK_ACQUIRE_NODEIDS_PATH = (
    "custom_components.sugar_valley_neopool.config_flow."
    "NeoPoolConfigFlow._acquire_and_store_nodeids"
)


def _make_acquire_side_effect(
    nodeid: str = "ABC123",
    nodeid_hashed: str = "AA55ABC123DEF456",
    nodeid_real: str = "ABC123",
    nodeid_masked: str | None = None,
):
    """Create a side_effect for _acquire_and_store_nodeids that sets flow attrs."""

    async def _side_effect(self, device_topic: str):
        self._nodeid = nodeid_hashed
        self._nodeid_hashed = nodeid_hashed
        self._nodeid_real = nodeid_real
        self._nodeid_masked = nodeid_masked
        return {
            "success": True,
            "nodeid": nodeid_hashed,
            "nodeid_hashed": nodeid_hashed,
            "nodeid_real": nodeid_real,
            "nodeid_masked": nodeid_masked,
        }

    return _side_effect


@pytest.fixture(name="neopool_setup", autouse=True)
def neopool_setup_fixture():
    """Mock neopool entry setup to avoid loading the full integration."""
    with patch(
        "custom_components.sugar_valley_neopool.async_setup_entry",
        return_value=None,
    ):
        yield


async def test_form_user_starts_with_user_step(hass: HomeAssistant) -> None:
    """Test the user config flow starts with user step (prerequisite confirmation)."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"


async def test_mqtt_discovery(hass: HomeAssistant) -> None:
    """Test MQTT discovery with valid NeoPool payload."""
    message = create_mqtt_message("tele/SmartPool/SENSOR", SAMPLE_NEOPOOL_PAYLOAD)

    with patch(
        MOCK_ACQUIRE_NODEIDS_PATH,
        _make_acquire_side_effect(),
    ):
        result = await hass.config_entries.flow.async_init(
            DOMAIN,
            context={"source": config_entries.SOURCE_MQTT},
            data=message,
        )

        assert result["type"] is FlowResultType.FORM
        assert result["step_id"] == "mqtt_confirm"

        # Confirm discovery
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {
                CONF_DEVICE_NAME: "NeoPool SmartPool",
            },
        )
        await hass.async_block_till_done()

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "NeoPool SmartPool"
    # Data now includes nodeid from MQTT discovery
    assert result["data"][CONF_DEVICE_NAME] == "NeoPool SmartPool"
    assert result["data"][CONF_DISCOVERY_PREFIX] == "SmartPool"
    assert CONF_NODEID in result["data"]


async def test_mqtt_discovery_invalid_topic(hass: HomeAssistant) -> None:
    """Test MQTT discovery with invalid topic format."""
    message = create_mqtt_message("invalid/topic/format", SAMPLE_NEOPOOL_PAYLOAD)

    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": config_entries.SOURCE_MQTT},
        data=message,
    )

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "invalid_discovery_info"


async def test_mqtt_discovery_not_neopool(hass: HomeAssistant) -> None:
    """Test MQTT discovery with non-NeoPool payload."""
    non_neopool_payload: dict[str, Any] = {
        "Sensor": {"Temperature": 25.0},
        "Wifi": {"RSSI": -50},
    }
    message = create_mqtt_message("tele/OtherDevice/SENSOR", non_neopool_payload)

    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": config_entries.SOURCE_MQTT},
        data=message,
    )

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "not_neopool_device"


async def test_mqtt_discovery_invalid_json(hass: HomeAssistant) -> None:
    """Test MQTT discovery with invalid JSON payload."""
    message = MagicMock()
    message.topic = "tele/SmartPool/SENSOR"
    message.payload = "not valid json"

    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": config_entries.SOURCE_MQTT},
        data=message,
    )

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "invalid_discovery_info"


async def test_mqtt_discovery_duplicate(hass: HomeAssistant) -> None:
    """Test MQTT discovery with already configured device."""
    # First discovery
    message = create_mqtt_message("tele/SmartPool/SENSOR", SAMPLE_NEOPOOL_PAYLOAD)
    with patch(
        MOCK_ACQUIRE_NODEIDS_PATH,
        _make_acquire_side_effect(),
    ):
        result = await hass.config_entries.flow.async_init(
            DOMAIN,
            context={"source": config_entries.SOURCE_MQTT},
            data=message,
        )
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {CONF_DEVICE_NAME: "NeoPool SmartPool"},
        )
        await hass.async_block_till_done()
        assert result["type"] is FlowResultType.CREATE_ENTRY

        # Second discovery with same device
        result = await hass.config_entries.flow.async_init(
            DOMAIN,
            context={"source": config_entries.SOURCE_MQTT},
            data=message,
        )

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_mqtt_confirm_default_name(hass: HomeAssistant) -> None:
    """Test MQTT confirmation uses default device name."""
    message = create_mqtt_message("tele/TestPool/SENSOR", SAMPLE_NEOPOOL_PAYLOAD)

    with patch(
        MOCK_ACQUIRE_NODEIDS_PATH,
        _make_acquire_side_effect(),
    ):
        result = await hass.config_entries.flow.async_init(
            DOMAIN,
            context={"source": config_entries.SOURCE_MQTT},
            data=message,
        )

        assert result["type"] is FlowResultType.FORM
        assert result["step_id"] == "mqtt_confirm"

        # Confirm without changing name (use default)
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {},  # Empty to use default
        )
        await hass.async_block_till_done()

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "NeoPool TestPool"  # Default name
    assert result["data"][CONF_DISCOVERY_PREFIX] == "TestPool"


async def test_options_flow_init(hass: HomeAssistant) -> None:
    """Test options flow initialization."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        minor_version=0,
        data={
            CONF_DEVICE_NAME: "Test Pool",
            CONF_DISCOVERY_PREFIX: "SmartPool",
            CONF_NODEID: "ABC123",
        },
        options={},
    )
    entry.add_to_hass(hass)

    result = await hass.config_entries.options.async_init(entry.entry_id)

    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "init"


async def test_reconfigure_flow_init(hass: HomeAssistant) -> None:
    """Test reconfigure flow initialization."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        minor_version=0,
        data={
            CONF_DEVICE_NAME: "Test Pool",
            CONF_DISCOVERY_PREFIX: "SmartPool",
            CONF_NODEID: "ABC123",
        },
    )
    entry.add_to_hass(hass)

    result = await entry.start_reconfigure_flow(hass)

    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "reconfigure"


async def test_reconfigure_flow_invalid_topic(hass: HomeAssistant) -> None:
    """Test reconfigure flow with invalid topic."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        minor_version=0,
        data={
            CONF_DEVICE_NAME: "Test Pool",
            CONF_DISCOVERY_PREFIX: "SmartPool",
            CONF_NODEID: "ABC123",
        },
    )
    entry.add_to_hass(hass)

    result = await entry.start_reconfigure_flow(hass)

    with patch(
        "homeassistant.components.mqtt.valid_subscribe_topic",
        side_effect=Exception("Invalid topic"),
    ):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            user_input={
                CONF_DEVICE_NAME: "Updated Pool",
                CONF_DISCOVERY_PREFIX: "invalid#topic",
            },
        )

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {CONF_DISCOVERY_PREFIX: "invalid_topic"}


# =============================================================================
# Config Flow Version Test
# =============================================================================


async def test_config_flow_version() -> None:
    """Test that config flow version is correct."""
    assert NeoPoolConfigFlow.VERSION == 1


# =============================================================================
# Direct Unit Tests (No Integration Loading Required)
# =============================================================================
# These tests instantiate the config flow class directly and mock the hass object,
# avoiding HA's integration loading mechanism that fails in CI environments.


class TestAsyncStepUserDirect:
    """Direct tests for async_step_user without full integration loading."""

    async def test_async_step_user_shows_prerequisite_form(self, mock_hass: MagicMock) -> None:
        """Test user step shows prerequisite confirmation form."""
        flow = NeoPoolConfigFlow()
        flow.hass = mock_hass
        flow.context = {"source": config_entries.SOURCE_USER}

        result = await flow.async_step_user(None)

        assert result["type"] == FlowResultType.FORM
        assert result["step_id"] == "user"

    async def test_async_step_yaml_migration_shows_form(self, mock_hass: MagicMock) -> None:
        """Test yaml_migration step shows form."""
        flow = NeoPoolConfigFlow()
        flow.hass = mock_hass
        flow.context = {"source": config_entries.SOURCE_USER}

        result = await flow.async_step_yaml_migration(None)

        assert result["type"] == FlowResultType.FORM
        assert result["step_id"] == "yaml_migration"


class TestAsyncStepMqttDirect:
    """Direct tests for async_step_mqtt without full integration loading."""

    async def test_async_step_mqtt_valid_payload(self, mock_hass: MagicMock) -> None:
        """Test MQTT discovery with valid NeoPool payload."""
        flow = NeoPoolConfigFlow()
        flow.hass = mock_hass
        flow.context = {"source": config_entries.SOURCE_MQTT}
        flow.async_set_unique_id = AsyncMock()
        flow._abort_if_unique_id_configured = MagicMock()

        async def _mock_acquire(device_topic):
            flow._nodeid = "AA55ABC123DEF456"
            flow._nodeid_hashed = "AA55ABC123DEF456"
            flow._nodeid_real = "ABC123"
            flow._nodeid_masked = None
            return {
                "success": True,
                "nodeid": "AA55ABC123DEF456",
                "nodeid_hashed": "AA55ABC123DEF456",
                "nodeid_real": "ABC123",
                "nodeid_masked": None,
            }

        flow._acquire_and_store_nodeids = _mock_acquire

        message = create_mqtt_message("tele/SmartPool/SENSOR", SAMPLE_NEOPOOL_PAYLOAD)

        result = await flow.async_step_mqtt(message)

        assert result["type"] == FlowResultType.FORM
        assert result["step_id"] == "mqtt_confirm"

    async def test_async_step_mqtt_invalid_topic(self, mock_hass: MagicMock) -> None:
        """Test MQTT discovery aborts with invalid topic format."""
        flow = NeoPoolConfigFlow()
        flow.hass = mock_hass
        flow.context = {"source": config_entries.SOURCE_MQTT}

        message = create_mqtt_message("invalid/topic", SAMPLE_NEOPOOL_PAYLOAD)

        result = await flow.async_step_mqtt(message)

        assert result["type"] == FlowResultType.ABORT
        assert result["reason"] == "invalid_discovery_info"

    async def test_async_step_mqtt_not_neopool(self, mock_hass: MagicMock) -> None:
        """Test MQTT discovery aborts when payload is not NeoPool."""
        flow = NeoPoolConfigFlow()
        flow.hass = mock_hass
        flow.context = {"source": config_entries.SOURCE_MQTT}

        non_neopool_payload: dict[str, Any] = {
            "Sensor": {"Temperature": 25.0},
        }
        message = create_mqtt_message("tele/Device/SENSOR", non_neopool_payload)

        result = await flow.async_step_mqtt(message)

        assert result["type"] == FlowResultType.ABORT
        assert result["reason"] == "not_neopool_device"

    async def test_async_step_mqtt_invalid_json(self, mock_hass: MagicMock) -> None:
        """Test MQTT discovery aborts when JSON is invalid."""
        flow = NeoPoolConfigFlow()
        flow.hass = mock_hass
        flow.context = {"source": config_entries.SOURCE_MQTT}

        message = MagicMock()
        message.topic = "tele/SmartPool/SENSOR"
        message.payload = "not valid json"

        result = await flow.async_step_mqtt(message)

        assert result["type"] == FlowResultType.ABORT
        assert result["reason"] == "invalid_discovery_info"


class TestAsyncStepMqttConfirmDirect:
    """Direct tests for async_step_mqtt_confirm without full integration loading."""

    async def test_async_step_mqtt_confirm_shows_form(self, mock_hass: MagicMock) -> None:
        """Test MQTT confirm step shows form."""
        flow = NeoPoolConfigFlow()
        flow.hass = mock_hass
        flow.context = {"source": config_entries.SOURCE_MQTT}
        flow._discovery_prefix = "SmartPool"
        flow._nodeid = "ABC123"

        result = await flow.async_step_mqtt_confirm(None)

        assert result["type"] == FlowResultType.FORM
        assert result["step_id"] == "mqtt_confirm"

    async def test_async_step_mqtt_confirm_creates_entry(self, mock_hass: MagicMock) -> None:
        """Test MQTT confirm creates entry."""
        flow = NeoPoolConfigFlow()
        flow.hass = mock_hass
        flow.context = {"source": config_entries.SOURCE_MQTT}
        flow._discovery_prefix = "SmartPool"
        flow._nodeid = "ABC123"
        flow.async_set_unique_id = AsyncMock()
        flow._abort_if_unique_id_configured = MagicMock()

        result = await flow.async_step_mqtt_confirm({CONF_DEVICE_NAME: "My NeoPool"})

        assert result["type"] == FlowResultType.CREATE_ENTRY
        assert result["title"] == "My NeoPool"
        assert result["data"][CONF_DISCOVERY_PREFIX] == "SmartPool"
        assert result["data"][CONF_NODEID] == "ABC123"


class TestAsyncStepReconfigureDirect:
    """Direct tests for async_step_reconfigure without full integration loading."""

    def _create_mock_reconfigure_entry(self) -> MagicMock:
        """Create a mock config entry for reconfigure tests."""
        entry = MagicMock()
        entry.data = {
            CONF_DEVICE_NAME: "Test Pool",
            CONF_DISCOVERY_PREFIX: "SmartPool",
            CONF_NODEID: "ABC123",
        }
        entry.options = {}
        entry.unique_id = "ABC123"
        return entry

    async def test_async_step_reconfigure_shows_form(self, mock_hass: MagicMock) -> None:
        """Test initial reconfigure form is shown."""
        flow = NeoPoolConfigFlow()
        flow.hass = mock_hass
        flow.context = {"source": config_entries.SOURCE_RECONFIGURE}

        mock_entry = self._create_mock_reconfigure_entry()
        flow._get_reconfigure_entry = MagicMock(return_value=mock_entry)

        result = await flow.async_step_reconfigure(None)

        assert result["type"] == FlowResultType.FORM
        assert result["step_id"] == "reconfigure"
        assert result["errors"] == {}

    async def test_async_step_reconfigure_success(self, mock_hass: MagicMock) -> None:
        """Test successful reconfiguration."""
        flow = NeoPoolConfigFlow()
        flow.hass = mock_hass
        flow.context = {"source": config_entries.SOURCE_RECONFIGURE}

        mock_entry = self._create_mock_reconfigure_entry()
        flow._get_reconfigure_entry = MagicMock(return_value=mock_entry)
        flow.async_set_unique_id = AsyncMock()
        flow._abort_if_unique_id_mismatch = MagicMock()
        flow.async_update_reload_and_abort = MagicMock(
            return_value={"type": FlowResultType.ABORT, "reason": "reconfigure_successful"}
        )
        # Mock the MQTT validation to avoid actual MQTT operations
        flow._validate_yaml_topic = AsyncMock(
            return_value={"valid": True, "nodeid": "ABC123", "payload": {}}
        )

        async def _mock_acquire(device_topic):
            flow._nodeid = "AA55ABC123DEF456"
            flow._nodeid_hashed = "AA55ABC123DEF456"
            flow._nodeid_real = "ABC123"
            flow._nodeid_masked = None
            return {
                "success": True,
                "nodeid": "AA55ABC123DEF456",
                "nodeid_hashed": "AA55ABC123DEF456",
                "nodeid_real": "ABC123",
                "nodeid_masked": None,
            }

        flow._acquire_and_store_nodeids = _mock_acquire

        await flow.async_step_reconfigure(
            {
                CONF_DEVICE_NAME: "New Pool Name",
                CONF_DISCOVERY_PREFIX: "NewTopic",
            }
        )

        flow.async_update_reload_and_abort.assert_called_once()


class TestOptionsFlowDirect:
    """Direct tests for NeoPoolOptionsFlow without full integration loading."""

    def _create_mock_config_entry(self) -> MagicMock:
        """Create a mock config entry for options flow tests."""
        entry = MagicMock()
        entry.data = {
            CONF_DEVICE_NAME: "Test Pool",
            CONF_DISCOVERY_PREFIX: "SmartPool",
            CONF_NODEID: "ABC123",
        }
        entry.options = {
            CONF_ENABLE_REPAIR_NOTIFICATION: DEFAULT_ENABLE_REPAIR_NOTIFICATION,
            CONF_FAILURES_THRESHOLD: DEFAULT_FAILURES_THRESHOLD,
            CONF_OFFLINE_TIMEOUT: DEFAULT_OFFLINE_TIMEOUT,
            CONF_RECOVERY_SCRIPT: DEFAULT_RECOVERY_SCRIPT,
        }
        entry.entry_id = "test_entry_id"
        return entry

    async def test_options_flow_shows_form(self) -> None:
        """Test initial options form is shown."""
        mock_entry = self._create_mock_config_entry()

        flow = NeoPoolOptionsFlow()
        flow.hass = MagicMock()
        with patch.object(
            type(flow), "config_entry", new_callable=PropertyMock, return_value=mock_entry
        ):
            result = await flow.async_step_init(None)

        assert result["type"] == FlowResultType.FORM
        assert result["step_id"] == "init"

    async def test_options_flow_saves_options(self) -> None:
        """Test options are saved correctly."""
        mock_entry = self._create_mock_config_entry()

        flow = NeoPoolOptionsFlow()
        flow.hass = MagicMock()
        with patch.object(
            type(flow), "config_entry", new_callable=PropertyMock, return_value=mock_entry
        ):
            # SO157 is now auto-enforced, no longer part of options form
            result = await flow.async_step_init(
                {
                    CONF_ENABLE_REPAIR_NOTIFICATION: True,
                    CONF_FAILURES_THRESHOLD: 10,
                    CONF_OFFLINE_TIMEOUT: 300,
                    CONF_RECOVERY_SCRIPT: "script.pool_recovery",
                }
            )

        assert result["type"] == FlowResultType.CREATE_ENTRY
        assert result["data"] == {
            CONF_ENABLE_REPAIR_NOTIFICATION: True,
            CONF_FAILURES_THRESHOLD: 10,
            CONF_OFFLINE_TIMEOUT: 300,
            CONF_RECOVERY_SCRIPT: "script.pool_recovery",
        }

    async def test_options_flow_schema_allows_clearing_recovery_script(self) -> None:
        """Clearing the recovery script via the form must remove it from options.

        Regression: vol.Optional(CONF_RECOVERY_SCRIPT, default=...) caused
        voluptuous to resurrect the saved value whenever the EntitySelector
        was cleared. The fix uses description={"suggested_value": ...}.

        This test exercises the actual voluptuous schema, which is where the
        bug lived — direct async_step_init(user_input) calls bypass the form
        validation that resurrects the default.
        """
        mock_entry = self._create_mock_config_entry()
        # Start from a state where a recovery script is already configured.
        mock_entry.options = {
            **mock_entry.options,
            CONF_RECOVERY_SCRIPT: "script.pool_recovery",
        }

        flow = NeoPoolOptionsFlow()
        flow.hass = MagicMock()
        with patch.object(
            type(flow), "config_entry", new_callable=PropertyMock, return_value=mock_entry
        ):
            form = await flow.async_step_init(None)

        schema = form["data_schema"]
        # Simulate what HA sends when the user CLEARS the EntitySelector:
        # the key is absent from the form data. The other (required) fields
        # are still submitted with valid values.
        form_data = {
            CONF_ENABLE_REPAIR_NOTIFICATION: True,
            CONF_FAILURES_THRESHOLD: 3,
            CONF_OFFLINE_TIMEOUT: 300,
            CONF_CONNECTION_ERROR_RATE_THRESHOLD: 5.0,
            # CONF_RECOVERY_SCRIPT deliberately absent
        }
        validated = schema(form_data)

        # With the buggy default=, validated would contain "script.pool_recovery".
        assert validated.get(CONF_RECOVERY_SCRIPT, "") in ("", None)


# =============================================================================
# Private Method Tests (MQTT Interactions)
# =============================================================================


class TestAutoDetectTopic:
    """Tests for _auto_detect_topic private method."""

    async def test_auto_detect_topic_success(self, mock_hass: MagicMock) -> None:
        """Test successful auto-detection of NeoPool topic."""
        flow = NeoPoolConfigFlow()
        flow.hass = mock_hass

        captured_callback = None

        async def mock_subscribe(hass, topic, callback, **kwargs):
            nonlocal captured_callback
            captured_callback = callback
            return MagicMock()

        with patch(
            "homeassistant.components.mqtt.async_subscribe",
            side_effect=mock_subscribe,
        ):
            # Start detection in background
            detect_task = asyncio.create_task(flow._auto_detect_topic(timeout_seconds=5))

            # Wait for subscription to be set up
            await asyncio.sleep(0.1)

            # Simulate NeoPool message
            mock_msg = MagicMock()
            mock_msg.topic = "tele/SmartPool/SENSOR"
            mock_msg.payload = '{"NeoPool": {"Temperature": 28.5}}'
            if captured_callback:
                captured_callback(mock_msg)

            result = await detect_task

        assert result == "SmartPool"

    async def test_auto_detect_topic_timeout(self, mock_hass: MagicMock) -> None:
        """Test auto-detection times out when no message received."""
        flow = NeoPoolConfigFlow()
        flow.hass = mock_hass

        with patch(
            "homeassistant.components.mqtt.async_subscribe",
            new_callable=AsyncMock,
            return_value=MagicMock(),
        ):
            result = await flow._auto_detect_topic(timeout_seconds=0.1)

        assert result is None

    async def test_auto_detect_topic_ignores_non_neopool(self, mock_hass: MagicMock) -> None:
        """Test auto-detection ignores non-NeoPool messages."""
        flow = NeoPoolConfigFlow()
        flow.hass = mock_hass

        captured_callback = None

        async def mock_subscribe(hass, topic, callback, **kwargs):
            nonlocal captured_callback
            captured_callback = callback
            return MagicMock()

        with patch(
            "homeassistant.components.mqtt.async_subscribe",
            side_effect=mock_subscribe,
        ):
            detect_task = asyncio.create_task(flow._auto_detect_topic(timeout_seconds=0.5))

            await asyncio.sleep(0.1)

            # Send non-NeoPool message
            mock_msg = MagicMock()
            mock_msg.topic = "tele/OtherDevice/SENSOR"
            mock_msg.payload = '{"Sensor": {"Temperature": 25.0}}'
            if captured_callback:
                captured_callback(mock_msg)

            result = await detect_task

        assert result is None

    async def test_auto_detect_topic_handles_invalid_json(self, mock_hass: MagicMock) -> None:
        """Test auto-detection handles invalid JSON gracefully."""
        flow = NeoPoolConfigFlow()
        flow.hass = mock_hass

        captured_callback = None

        async def mock_subscribe(hass, topic, callback, **kwargs):
            nonlocal captured_callback
            captured_callback = callback
            return MagicMock()

        with patch(
            "homeassistant.components.mqtt.async_subscribe",
            side_effect=mock_subscribe,
        ):
            detect_task = asyncio.create_task(flow._auto_detect_topic(timeout_seconds=0.5))

            await asyncio.sleep(0.1)

            # Send invalid JSON
            mock_msg = MagicMock()
            mock_msg.topic = "tele/SmartPool/SENSOR"
            mock_msg.payload = "not valid json"
            if captured_callback:
                captured_callback(mock_msg)

            result = await detect_task

        assert result is None


class TestValidateYamlTopic:
    """Tests for _validate_yaml_topic private method."""

    async def test_validate_yaml_topic_success(self, mock_hass: MagicMock) -> None:
        """Test successful validation of YAML topic."""
        flow = NeoPoolConfigFlow()
        flow.hass = mock_hass
        flow._trigger_telemetry = AsyncMock()

        captured_callback = None

        async def mock_subscribe(hass, topic, callback, **kwargs):
            nonlocal captured_callback
            captured_callback = callback
            return MagicMock()

        with patch(
            "homeassistant.components.mqtt.async_subscribe",
            side_effect=mock_subscribe,
        ):
            validate_task = asyncio.create_task(
                flow._validate_yaml_topic("SmartPool", timeout_seconds=5)
            )

            await asyncio.sleep(0.1)

            # Simulate valid NeoPool message with NodeID
            mock_msg = MagicMock()
            mock_msg.payload = (
                '{"NeoPool": {"Powerunit": {"NodeID": "ABC123"}, "Temperature": 28.5}}'
            )
            if captured_callback:
                captured_callback(mock_msg)

            result = await validate_task

        assert result["valid"] is True
        assert result["nodeid"] == "ABC123"
        assert "payload" in result

    async def test_validate_yaml_topic_triggers_telemetry(self, mock_hass: MagicMock) -> None:
        """Validation forces an immediate telemetry burst (issue #18).

        Tasmota's default TelePeriod is 300s and SENSOR is non-retained, so
        validation must nudge the device instead of waiting passively.
        """
        flow = NeoPoolConfigFlow()
        flow.hass = mock_hass
        flow._trigger_telemetry = AsyncMock()

        captured_callback = None

        async def mock_subscribe(hass, topic, callback, **kwargs):
            nonlocal captured_callback
            captured_callback = callback
            return MagicMock()

        with patch(
            "homeassistant.components.mqtt.async_subscribe",
            side_effect=mock_subscribe,
        ):
            validate_task = asyncio.create_task(
                flow._validate_yaml_topic("SmartPool", timeout_seconds=5)
            )

            await asyncio.sleep(0.1)

            mock_msg = MagicMock()
            mock_msg.payload = '{"NeoPool": {"Powerunit": {"NodeID": "ABC123"}}}'
            if captured_callback:
                captured_callback(mock_msg)

            result = await validate_task

        assert result["valid"] is True
        flow._trigger_telemetry.assert_awaited_once_with("SmartPool")

    async def test_validate_yaml_topic_timeout(self, mock_hass: MagicMock) -> None:
        """Test validation times out when no message received."""
        flow = NeoPoolConfigFlow()
        flow.hass = mock_hass
        flow._trigger_telemetry = AsyncMock()

        with patch(
            "homeassistant.components.mqtt.async_subscribe",
            new_callable=AsyncMock,
            return_value=MagicMock(),
        ):
            result = await flow._validate_yaml_topic("SmartPool", timeout_seconds=0.1)

        assert result["valid"] is False

    async def test_validate_yaml_topic_non_neopool(self, mock_hass: MagicMock) -> None:
        """Test validation fails for non-NeoPool payload."""
        flow = NeoPoolConfigFlow()
        flow.hass = mock_hass
        flow._trigger_telemetry = AsyncMock()

        captured_callback = None

        async def mock_subscribe(hass, topic, callback, **kwargs):
            nonlocal captured_callback
            captured_callback = callback
            return MagicMock()

        with patch(
            "homeassistant.components.mqtt.async_subscribe",
            side_effect=mock_subscribe,
        ):
            validate_task = asyncio.create_task(
                flow._validate_yaml_topic("SmartPool", timeout_seconds=0.5)
            )

            await asyncio.sleep(0.1)

            # Send non-NeoPool message
            mock_msg = MagicMock()
            mock_msg.payload = '{"Sensor": {"Temperature": 25.0}}'
            if captured_callback:
                captured_callback(mock_msg)

            result = await validate_task

        assert result["valid"] is False

    async def test_validate_yaml_topic_invalid_json(self, mock_hass: MagicMock) -> None:
        """Test validation handles invalid JSON."""
        flow = NeoPoolConfigFlow()
        flow.hass = mock_hass
        flow._trigger_telemetry = AsyncMock()

        captured_callback = None

        async def mock_subscribe(hass, topic, callback, **kwargs):
            nonlocal captured_callback
            captured_callback = callback
            return MagicMock()

        with patch(
            "homeassistant.components.mqtt.async_subscribe",
            side_effect=mock_subscribe,
        ):
            validate_task = asyncio.create_task(
                flow._validate_yaml_topic("SmartPool", timeout_seconds=0.5)
            )

            await asyncio.sleep(0.1)

            mock_msg = MagicMock()
            mock_msg.payload = "invalid json"
            if captured_callback:
                captured_callback(mock_msg)

            result = await validate_task

        assert result["valid"] is False


class TestAutoConfigureNodeid:
    """Tests for _auto_configure_nodeid private method."""

    async def test_auto_configure_nodeid_success(self, mock_hass: MagicMock) -> None:
        """Test successful NodeID auto-configuration with dual recognition."""
        flow = NeoPoolConfigFlow()
        flow.hass = mock_hass

        call_count = 0

        async def mock_wait_for_any(topic, **kwargs):
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                return "4C7525BFB344"  # First: real (SO157=1)
            return "AA55 1234 5678 9ABC DEF0 1234"  # Second: hashed (SO157=0)

        flow._wait_for_any_nodeid = AsyncMock(side_effect=mock_wait_for_any)
        flow._trigger_telemetry = AsyncMock()

        with patch(
            "custom_components.sugar_valley_neopool.config_flow.async_set_setoption157",
            new_callable=AsyncMock,
            return_value=True,
        ):
            result = await flow._auto_configure_nodeid("SmartPool")

        assert result["success"] is True
        assert result["nodeid_real"] == "4C7525BFB344"

    async def test_auto_configure_nodeid_failure(self, mock_hass: MagicMock) -> None:
        """Test NodeID auto-configuration failure when no NodeID received."""
        flow = NeoPoolConfigFlow()
        flow.hass = mock_hass

        flow._wait_for_any_nodeid = AsyncMock(return_value=None)
        flow._trigger_telemetry = AsyncMock()

        result = await flow._auto_configure_nodeid("SmartPool")

        assert result["success"] is False
        assert "error" in result

    async def test_auto_configure_nodeid_invalid_response(self, mock_hass: MagicMock) -> None:
        """Test NodeID auto-configuration when only invalid NodeIDs received."""
        flow = NeoPoolConfigFlow()
        flow.hass = mock_hass

        flow._wait_for_any_nodeid = AsyncMock(return_value="hidden")
        flow._trigger_telemetry = AsyncMock()

        result = await flow._auto_configure_nodeid("SmartPool")

        assert result["success"] is False


class TestWaitForAnyNodeid:
    """Tests for _wait_for_any_nodeid private method."""

    async def test_wait_for_any_nodeid_success(self, mock_hass: MagicMock) -> None:
        """Test successful waiting for NodeID."""
        flow = NeoPoolConfigFlow()
        flow.hass = mock_hass

        captured_callback = None

        async def mock_subscribe(hass, topic, callback, **kwargs):
            nonlocal captured_callback
            captured_callback = callback
            return MagicMock()

        with patch(
            "homeassistant.components.mqtt.async_subscribe",
            side_effect=mock_subscribe,
        ):
            wait_task = asyncio.create_task(
                flow._wait_for_any_nodeid("SmartPool", timeout_seconds=5)
            )

            await asyncio.sleep(0.1)

            # Simulate message with valid NodeID
            mock_msg = MagicMock()
            mock_msg.payload = '{"NeoPool": {"Powerunit": {"NodeID": "XYZ789"}}}'
            if captured_callback:
                captured_callback(mock_msg)

            result = await wait_task

        assert result == "XYZ789"

    async def test_wait_for_any_nodeid_timeout(self, mock_hass: MagicMock) -> None:
        """Test waiting for NodeID times out."""
        flow = NeoPoolConfigFlow()
        flow.hass = mock_hass

        with patch(
            "homeassistant.components.mqtt.async_subscribe",
            new_callable=AsyncMock,
            return_value=MagicMock(),
        ):
            result = await flow._wait_for_any_nodeid("SmartPool", timeout_seconds=0.1)

        assert result is None

    async def test_wait_for_any_nodeid_accepts_hashed(self, mock_hass: MagicMock) -> None:
        """Test waiting accepts hashed NodeID (AA55 prefix)."""
        flow = NeoPoolConfigFlow()
        flow.hass = mock_hass

        captured_callback = None

        async def mock_subscribe(hass, topic, callback, **kwargs):
            nonlocal captured_callback
            captured_callback = callback
            return MagicMock()

        with patch(
            "homeassistant.components.mqtt.async_subscribe",
            side_effect=mock_subscribe,
        ):
            wait_task = asyncio.create_task(
                flow._wait_for_any_nodeid("SmartPool", timeout_seconds=0.5)
            )

            await asyncio.sleep(0.1)

            # Send hashed NodeID - should be accepted now
            mock_msg = MagicMock()
            mock_msg.payload = '{"NeoPool": {"Powerunit": {"NodeID": "AA55 1234 5678"}}}'
            if captured_callback:
                captured_callback(mock_msg)

            result = await wait_task

        assert result == "AA55 1234 5678"


class TestYamlMigrationFlow:
    """Tests for YAML migration flow steps."""

    async def test_yaml_migration_not_selected(self, mock_hass: MagicMock) -> None:
        """Test when user doesn't select YAML migration."""
        flow = NeoPoolConfigFlow()
        flow.hass = mock_hass
        flow.context = {"source": config_entries.SOURCE_USER}

        # Mock discover_device step
        flow.async_step_discover_device = AsyncMock(
            return_value={"type": FlowResultType.FORM, "step_id": "discover_device"}
        )

        result = await flow.async_step_yaml_migration({"migrate_yaml": False})

        assert result["step_id"] == "discover_device"
        flow.async_step_discover_device.assert_called_once()

    async def test_yaml_migration_selected(self, mock_hass: MagicMock) -> None:
        """Test when user selects YAML migration."""
        flow = NeoPoolConfigFlow()
        flow.hass = mock_hass
        flow.context = {"source": config_entries.SOURCE_USER}

        # Mock yaml_detect step
        flow.async_step_yaml_detect = AsyncMock(
            return_value={"type": FlowResultType.FORM, "step_id": "yaml_detect"}
        )

        await flow.async_step_yaml_migration({"migrate_yaml": True})

        assert flow._migrate_yaml is True
        flow.async_step_yaml_detect.assert_called_once()

    async def test_yaml_detect_auto_detection_success(self, mock_hass: MagicMock) -> None:
        """Test YAML detect with successful auto-detection."""
        flow = NeoPoolConfigFlow()
        flow.hass = mock_hass
        flow.context = {"source": config_entries.SOURCE_USER}

        # Mock methods
        flow._auto_detect_topic = AsyncMock(return_value="SmartPool")
        flow._validate_yaml_topic = AsyncMock(
            return_value={"valid": True, "nodeid": "ABC123", "payload": {}}
        )
        flow._check_migratable_entities = AsyncMock(
            return_value={"type": FlowResultType.FORM, "step_id": "yaml_confirm"}
        )

        async def _mock_acquire(device_topic):
            flow._nodeid = "AA55ABC123DEF456"
            flow._nodeid_hashed = "AA55ABC123DEF456"
            flow._nodeid_real = "ABC123"
            flow._nodeid_masked = None
            return {
                "success": True,
                "nodeid": "AA55ABC123DEF456",
                "nodeid_hashed": "AA55ABC123DEF456",
                "nodeid_real": "ABC123",
                "nodeid_masked": None,
            }

        flow._acquire_and_store_nodeids = _mock_acquire

        await flow.async_step_yaml_detect()

        assert flow._yaml_topic == "SmartPool"
        assert flow._nodeid == "AA55ABC123DEF456"
        flow._check_migratable_entities.assert_called_once()

    async def test_yaml_detect_auto_detection_fails(self, mock_hass: MagicMock) -> None:
        """Test YAML detect falls back to manual when auto-detection fails."""
        flow = NeoPoolConfigFlow()
        flow.hass = mock_hass
        flow.context = {"source": config_entries.SOURCE_USER}

        flow._auto_detect_topic = AsyncMock(return_value=None)
        flow.async_step_yaml_topic = AsyncMock(
            return_value={"type": FlowResultType.FORM, "step_id": "yaml_topic"}
        )

        await flow.async_step_yaml_detect()

        flow.async_step_yaml_topic.assert_called_once()

    async def test_yaml_topic_validation_success(self, mock_hass: MagicMock) -> None:
        """Test YAML topic step with successful validation."""
        flow = NeoPoolConfigFlow()
        flow.hass = mock_hass
        flow.context = {"source": config_entries.SOURCE_USER}

        flow._validate_yaml_topic = AsyncMock(
            return_value={"valid": True, "nodeid": "ABC123", "payload": {}}
        )
        flow._check_migratable_entities = AsyncMock(
            return_value={"type": FlowResultType.FORM, "step_id": "yaml_confirm"}
        )

        async def _mock_acquire(device_topic):
            flow._nodeid = "AA55ABC123DEF456"
            flow._nodeid_hashed = "AA55ABC123DEF456"
            flow._nodeid_real = "ABC123"
            flow._nodeid_masked = None
            return {
                "success": True,
                "nodeid": "AA55ABC123DEF456",
                "nodeid_hashed": "AA55ABC123DEF456",
                "nodeid_real": "ABC123",
                "nodeid_masked": None,
            }

        flow._acquire_and_store_nodeids = _mock_acquire

        await flow.async_step_yaml_topic({"yaml_topic": "TestPool"})

        assert flow._yaml_topic == "TestPool"
        assert flow._nodeid == "AA55ABC123DEF456"

    async def test_yaml_topic_validation_failure(self, mock_hass: MagicMock) -> None:
        """Test YAML topic step with validation failure."""
        flow = NeoPoolConfigFlow()
        flow.hass = mock_hass
        flow.context = {"source": config_entries.SOURCE_USER}

        flow._validate_yaml_topic = AsyncMock(return_value={"valid": False})

        result = await flow.async_step_yaml_topic({"yaml_topic": "BadTopic"})

        assert result["type"] == FlowResultType.FORM
        assert result["errors"]["base"] == "cannot_connect"

    async def test_yaml_confirm_without_checkbox(self, mock_hass: MagicMock) -> None:
        """Test YAML confirm requires checkbox."""
        flow = NeoPoolConfigFlow()
        flow.hass = mock_hass
        flow.context = {"source": config_entries.SOURCE_USER}
        flow._yaml_topic = "SmartPool"
        flow._nodeid = "ABC123"
        flow._migrating_entities = []

        result = await flow.async_step_yaml_confirm({"confirm_migration": False})

        assert result["type"] == FlowResultType.FORM
        assert result["errors"]["base"] == "confirmation_required"

    async def test_yaml_confirm_proceeds_to_migration_result(self, mock_hass: MagicMock) -> None:
        """Test YAML confirm proceeds to migration result step when checkbox checked."""
        flow = NeoPoolConfigFlow()
        flow.hass = mock_hass
        flow.context = {"source": config_entries.SOURCE_USER}
        flow._yaml_topic = "SmartPool"
        flow._nodeid = "ABC123"
        flow._unique_id_prefix = "neopool_mqtt_"
        flow._migrating_entities = []

        # Mock entity registry for _perform_migration
        mock_registry = MagicMock()
        mock_registry.async_update_entity = MagicMock()

        with patch(
            "homeassistant.helpers.entity_registry.async_get",
            return_value=mock_registry,
        ):
            result = await flow.async_step_yaml_confirm({"confirm_migration": True})

        # Now redirects to yaml_migration_result step instead of creating entry directly
        assert result["type"] == FlowResultType.FORM
        assert result["step_id"] == "yaml_migration_result"
        # Migration result should be stored
        assert flow._migration_result is not None


class TestPerformMigration:
    """Tests for _perform_migration method."""

    async def test_perform_migration_success(self, mock_hass: MagicMock) -> None:
        """Test successful entity migration."""
        flow = NeoPoolConfigFlow()
        flow.hass = mock_hass
        flow._nodeid = "ABC123"
        flow._unique_id_prefix = "neopool_mqtt_"

        # Create mock entities to migrate
        entity1 = MagicMock()
        entity1.unique_id = "neopool_mqtt_water_temp"
        entity1.entity_id = "sensor.neopool_water_temp"

        entity2 = MagicMock()
        entity2.unique_id = "neopool_mqtt_ph_data"
        entity2.entity_id = "sensor.neopool_ph_data"

        flow._migrating_entities = [entity1, entity2]

        mock_registry = MagicMock()
        # Set up entities to simulate no collision
        mock_registry.entities.values.return_value = [entity1, entity2]
        mock_registry.async_remove = MagicMock()

        with patch(
            "homeassistant.helpers.entity_registry.async_get",
            return_value=mock_registry,
        ):
            result = await flow._perform_migration()

        assert result["entities_found"] == 2
        assert result["entities_migrated"] == 2
        assert len(result["entities_failed"]) == 0
        assert "sensor.neopool_water_temp" in result["migrated_list"]
        assert "sensor.neopool_ph_data" in result["migrated_list"]
        # Verify entity_id_mapping is populated
        assert "water_temp" in result["entity_id_mapping"]
        assert "ph_data" in result["entity_id_mapping"]

    async def test_perform_migration_partial_failure(self, mock_hass: MagicMock) -> None:
        """Test migration with some failures."""
        flow = NeoPoolConfigFlow()
        flow.hass = mock_hass
        flow._nodeid = "ABC123"
        flow._unique_id_prefix = "neopool_mqtt_"

        entity1 = MagicMock()
        entity1.unique_id = "neopool_mqtt_water_temp"
        entity1.entity_id = "sensor.neopool_water_temp"

        entity2 = MagicMock()
        entity2.unique_id = "neopool_mqtt_ph_data"
        entity2.entity_id = "sensor.neopool_ph_data"

        flow._migrating_entities = [entity1, entity2]

        mock_registry = MagicMock()
        # Set up entities to simulate no collision
        mock_registry.entities.values.return_value = [entity1, entity2]
        # First call succeeds (async_remove), second fails
        mock_registry.async_remove = MagicMock(side_effect=[None, ValueError("Remove failed")])

        with patch(
            "homeassistant.helpers.entity_registry.async_get",
            return_value=mock_registry,
        ):
            result = await flow._perform_migration()

        assert result["entities_found"] == 2
        assert result["entities_migrated"] == 1
        assert len(result["entities_failed"]) == 1
        assert "sensor.neopool_ph_data" in result["entities_failed"][0]

    async def test_perform_migration_empty_list(self, mock_hass: MagicMock) -> None:
        """Test migration with empty entity list."""
        flow = NeoPoolConfigFlow()
        flow.hass = mock_hass
        flow._nodeid = "ABC123"
        flow._unique_id_prefix = "neopool_mqtt_"
        flow._migrating_entities = []

        mock_registry = MagicMock()
        mock_registry.entities.values.return_value = []

        with patch(
            "homeassistant.helpers.entity_registry.async_get",
            return_value=mock_registry,
        ):
            result = await flow._perform_migration()

        assert result["entities_found"] == 0
        assert result["entities_migrated"] == 0
        assert len(result["entities_failed"]) == 0
        assert result["entity_id_mapping"] == {}


class TestYamlMigrationResultStep:
    """Tests for async_step_yaml_migration_result."""

    async def test_migration_result_shows_form(self, mock_hass: MagicMock) -> None:
        """Test migration result step shows form with results."""
        flow = NeoPoolConfigFlow()
        flow.hass = mock_hass
        flow.context = {"source": config_entries.SOURCE_USER}
        flow._yaml_topic = "SmartPool"
        flow._nodeid = "ABC123"
        flow._migration_result = {
            "entities_found": 5,
            "entities_migrated": 5,
            "entities_failed": [],
            "migrated_list": ["sensor.a", "sensor.b", "sensor.c"],
        }

        result = await flow.async_step_yaml_migration_result(None)

        assert result["type"] == FlowResultType.FORM
        assert result["step_id"] == "yaml_migration_result"
        # Production code uses individual placeholders
        placeholders = result["description_placeholders"]
        assert placeholders["entities_found"] == "5"
        assert placeholders["entities_migrated"] == "5"
        assert placeholders["errors_count"] == "0"

    async def test_migration_result_partial_success(self, mock_hass: MagicMock) -> None:
        """Test migration result shows partial success status."""
        flow = NeoPoolConfigFlow()
        flow.hass = mock_hass
        flow.context = {"source": config_entries.SOURCE_USER}
        flow._yaml_topic = "SmartPool"
        flow._nodeid = "ABC123"
        flow._migration_result = {
            "entities_found": 5,
            "entities_migrated": 3,
            "entities_failed": ["sensor.a: Error 1", "sensor.b: Error 2"],
            "migrated_list": ["sensor.c", "sensor.d", "sensor.e"],
        }

        result = await flow.async_step_yaml_migration_result(None)

        # Production code uses individual placeholders
        placeholders = result["description_placeholders"]
        assert placeholders["entities_found"] == "5"
        assert placeholders["entities_migrated"] == "3"
        assert placeholders["errors_count"] == "2"

    async def test_migration_result_all_failed(self, mock_hass: MagicMock) -> None:
        """Test migration result shows failed status when all fail."""
        flow = NeoPoolConfigFlow()
        flow.hass = mock_hass
        flow.context = {"source": config_entries.SOURCE_USER}
        flow._yaml_topic = "SmartPool"
        flow._nodeid = "ABC123"
        flow._migration_result = {
            "entities_found": 2,
            "entities_migrated": 0,
            "entities_failed": ["sensor.a: Error 1", "sensor.b: Error 2"],
            "migrated_list": [],
        }

        result = await flow.async_step_yaml_migration_result(None)

        # Production code uses individual placeholders
        placeholders = result["description_placeholders"]
        assert placeholders["entities_found"] == "2"
        assert placeholders["entities_migrated"] == "0"
        assert placeholders["errors_count"] == "2"

    async def test_migration_result_creates_entry(self, mock_hass: MagicMock) -> None:
        """Test migration result creates entry when user submits."""
        flow = NeoPoolConfigFlow()
        flow.hass = mock_hass
        flow.context = {"source": config_entries.SOURCE_USER}
        flow._yaml_topic = "SmartPool"
        flow._nodeid = "ABC123"
        flow._unique_id_prefix = "neopool_mqtt_"
        # Provide entity_id_mapping so device name extraction works
        # "neopool_smartpool_ph_data" with key "ph_data" -> "Neopool Smartpool"
        flow._migration_result = {
            "entities_found": 3,
            "entities_migrated": 3,
            "entities_failed": [],
            "migrated_list": [
                "sensor.neopool_smartpool_ph_data",
                "sensor.neopool_smartpool_redox_data",
                "sensor.neopool_smartpool_water_temperature",
            ],
            "entity_id_mapping": {
                "ph_data": "neopool_smartpool_ph_data",
                "redox_data": "neopool_smartpool_redox_data",
                "water_temperature": "neopool_smartpool_water_temperature",
            },
        }
        flow.async_set_unique_id = AsyncMock()
        flow._abort_if_unique_id_configured = MagicMock()

        result = await flow.async_step_yaml_migration_result({})

        assert result["type"] == FlowResultType.CREATE_ENTRY
        # Device name is extracted from entity_id_mapping:
        # "neopool_smartpool_ph_data" - "ph_data" = "neopool_smartpool" -> "Neopool Smartpool"
        assert result["title"] == "Neopool Smartpool"
        assert result["data"]["nodeid"] == "ABC123"
        assert result["data"]["migrate_yaml"] is True
        # Production code includes entity_id_mapping, not migration_completed
        assert "entity_id_mapping" in result["data"]


class TestFormatMigratedEntityList:
    """Tests for _format_migrated_entity_list method."""

    def test_format_migrated_entity_list_empty(self, mock_hass: MagicMock) -> None:
        """Test formatting empty entity list."""
        flow = NeoPoolConfigFlow()
        flow.hass = mock_hass

        result = flow._format_migrated_entity_list([])

        assert result == "None"

    def test_format_migrated_entity_list_few(self, mock_hass: MagicMock) -> None:
        """Test formatting list with few entities."""
        flow = NeoPoolConfigFlow()
        flow.hass = mock_hass

        entity_ids = ["sensor.a", "sensor.b", "sensor.c"]
        result = flow._format_migrated_entity_list(entity_ids)

        assert "sensor.a" in result
        assert "sensor.b" in result
        assert "sensor.c" in result
        assert "more" not in result

    def test_format_migrated_entity_list_many(self, mock_hass: MagicMock) -> None:
        """Test formatting list with many entities."""
        flow = NeoPoolConfigFlow()
        flow.hass = mock_hass

        entity_ids = [f"sensor.entity_{i}" for i in range(10)]
        result = flow._format_migrated_entity_list(entity_ids)

        # Should show first 5
        assert "sensor.entity_0" in result
        assert "sensor.entity_4" in result
        # Should not show beyond 5
        assert "sensor.entity_5" not in result
        # Should show "and X more"
        assert "5 more" in result


class TestFindMigratableEntities:
    """Tests for _find_migratable_entities and related methods."""

    def test_find_migratable_entities_with_matches(self, mock_hass: MagicMock) -> None:
        """Test finding migratable entities with matching prefix."""
        flow = NeoPoolConfigFlow()
        flow.hass = mock_hass

        # Create mock entities - migratable (no config_entry_id or different platform)
        entity1 = MagicMock()
        entity1.unique_id = "neopool_mqtt_water_temperature"
        entity1.config_entry_id = None
        entity1.platform = "mqtt"
        entity1.entity_id = "sensor.neopool_water_temperature"

        # Owned by mqtt platform (should be migratable)
        entity2 = MagicMock()
        entity2.unique_id = "neopool_mqtt_ph_data"
        entity2.config_entry_id = "mqtt_entry_id"
        entity2.platform = "mqtt"
        entity2.entity_id = "sensor.neopool_ph"

        # Different prefix (should not match)
        entity3 = MagicMock()
        entity3.unique_id = "other_entity"
        entity3.config_entry_id = None
        entity3.platform = "other"
        entity3.entity_id = "sensor.other"

        mock_registry = MagicMock()
        mock_registry.entities.values.return_value = [entity1, entity2, entity3]

        with patch(
            "homeassistant.helpers.entity_registry.async_get",
            return_value=mock_registry,
        ):
            result = flow._find_migratable_entities("neopool_mqtt_")

        assert len(result) == 2
        assert entity1 in result
        assert entity2 in result

    def test_find_migratable_entities_excludes_own_platform(self, mock_hass: MagicMock) -> None:
        """Test that entities already owned by this integration are excluded."""
        flow = NeoPoolConfigFlow()
        flow.hass = mock_hass

        # Entity already owned by sugar_valley_neopool (should be excluded)
        entity1 = MagicMock()
        entity1.unique_id = "neopool_mqtt_temp"
        entity1.config_entry_id = "existing_entry"
        entity1.platform = "sugar_valley_neopool"

        mock_registry = MagicMock()
        mock_registry.entities.values.return_value = [entity1]

        with patch(
            "homeassistant.helpers.entity_registry.async_get",
            return_value=mock_registry,
        ):
            result = flow._find_migratable_entities("neopool_mqtt_")

        assert len(result) == 0

    def test_format_entity_list_few_entities(self, mock_hass: MagicMock) -> None:
        """Test formatting entity list with few entities."""
        flow = NeoPoolConfigFlow()
        flow.hass = mock_hass

        entities = []
        for i in range(3):
            entity = MagicMock()
            entity.entity_id = f"sensor.entity_{i}"
            entities.append(entity)

        result = flow._format_entity_list(entities)

        assert "sensor.entity_0" in result
        assert "sensor.entity_1" in result
        assert "sensor.entity_2" in result
        assert "more" not in result

    def test_format_entity_list_many_entities(self, mock_hass: MagicMock) -> None:
        """Test formatting entity list with many entities."""
        flow = NeoPoolConfigFlow()
        flow.hass = mock_hass

        entities = []
        for i in range(10):
            entity = MagicMock()
            entity.entity_id = f"sensor.entity_{i}"
            entities.append(entity)

        result = flow._format_entity_list(entities)

        # Should show first 5
        assert "sensor.entity_0" in result
        assert "sensor.entity_4" in result
        # Should not show beyond 5
        assert "sensor.entity_5" not in result
        # Should show "and X more"
        assert "5 more" in result


class TestGetTopicsFromConfig:
    """Tests for get_topics_from_config function."""

    def test_get_topics_from_config(self, hass: HomeAssistant) -> None:
        """Test getting configured topics."""
        entry1 = MockConfigEntry(
            domain=DOMAIN,
            minor_version=0,
            data={CONF_DISCOVERY_PREFIX: "Pool1"},
        )
        entry1.add_to_hass(hass)

        entry2 = MockConfigEntry(
            domain=DOMAIN,
            minor_version=0,
            data={CONF_DISCOVERY_PREFIX: "Pool2"},
        )
        entry2.add_to_hass(hass)

        topics = get_topics_from_config(hass)

        assert "Pool1" in topics
        assert "Pool2" in topics


class TestFindActiveEntities:
    """Tests for _find_active_entities method."""

    def test_find_active_entities_all_active(self, mock_hass: MagicMock) -> None:
        """Test finding active entities when all have valid states."""
        flow = NeoPoolConfigFlow()
        flow.hass = mock_hass

        # Create mock entities
        entity1 = MagicMock()
        entity1.entity_id = "sensor.neopool_water_temp"

        entity2 = MagicMock()
        entity2.entity_id = "sensor.neopool_ph"

        # Mock states - both have valid states
        mock_state1 = MagicMock()
        mock_state1.state = "28.5"

        mock_state2 = MagicMock()
        mock_state2.state = "7.2"

        mock_hass.states.get.side_effect = {
            "sensor.neopool_water_temp": mock_state1,
            "sensor.neopool_ph": mock_state2,
        }.get

        result = flow._find_active_entities([entity1, entity2])

        assert len(result) == 2
        assert entity1 in result
        assert entity2 in result

    def test_find_active_entities_none_active(self, mock_hass: MagicMock) -> None:
        """Test finding active entities when all are unavailable."""
        flow = NeoPoolConfigFlow()
        flow.hass = mock_hass

        entity1 = MagicMock()
        entity1.entity_id = "sensor.neopool_water_temp"

        entity2 = MagicMock()
        entity2.entity_id = "sensor.neopool_ph"

        # Mock states - all unavailable
        mock_state1 = MagicMock()
        mock_state1.state = "unavailable"

        mock_state2 = MagicMock()
        mock_state2.state = "unknown"

        mock_hass.states.get.side_effect = {
            "sensor.neopool_water_temp": mock_state1,
            "sensor.neopool_ph": mock_state2,
        }.get

        result = flow._find_active_entities([entity1, entity2])

        assert len(result) == 0

    def test_find_active_entities_mixed(self, mock_hass: MagicMock) -> None:
        """Test finding active entities with mixed states."""
        flow = NeoPoolConfigFlow()
        flow.hass = mock_hass

        entity1 = MagicMock()
        entity1.entity_id = "sensor.neopool_water_temp"

        entity2 = MagicMock()
        entity2.entity_id = "sensor.neopool_ph"

        entity3 = MagicMock()
        entity3.entity_id = "sensor.neopool_redox"

        # Mock states - one active, one unavailable, one unknown
        mock_state1 = MagicMock()
        mock_state1.state = "28.5"  # active

        mock_state2 = MagicMock()
        mock_state2.state = "unavailable"

        mock_state3 = MagicMock()
        mock_state3.state = "unknown"

        mock_hass.states.get.side_effect = {
            "sensor.neopool_water_temp": mock_state1,
            "sensor.neopool_ph": mock_state2,
            "sensor.neopool_redox": mock_state3,
        }.get

        result = flow._find_active_entities([entity1, entity2, entity3])

        assert len(result) == 1
        assert entity1 in result

    def test_find_active_entities_no_state(self, mock_hass: MagicMock) -> None:
        """Test finding active entities when state doesn't exist."""
        flow = NeoPoolConfigFlow()
        flow.hass = mock_hass

        entity1 = MagicMock()
        entity1.entity_id = "sensor.neopool_water_temp"

        # Mock states - returns None (entity doesn't exist in state machine)
        mock_hass.states.get.return_value = None

        result = flow._find_active_entities([entity1])

        assert len(result) == 0


class TestYamlActiveWarningStep:
    """Tests for async_step_yaml_active_warning."""

    async def test_yaml_active_warning_shows_form(self, mock_hass: MagicMock) -> None:
        """Test yaml_active_warning step shows form with active entities."""
        flow = NeoPoolConfigFlow()
        flow.hass = mock_hass
        flow.context = {"source": config_entries.SOURCE_USER}

        # Create mock entities
        entity1 = MagicMock()
        entity1.entity_id = "sensor.neopool_water_temp"

        flow._migrating_entities = [entity1]

        # Mock active entity detection
        mock_state = MagicMock()
        mock_state.state = "28.5"
        mock_hass.states.get.return_value = mock_state

        result = await flow.async_step_yaml_active_warning(None)

        assert result["type"] == FlowResultType.FORM
        assert result["step_id"] == "yaml_active_warning"
        assert result["description_placeholders"]["active_count"] == "1"

    async def test_yaml_active_warning_retry_still_active(self, mock_hass: MagicMock) -> None:
        """Test yaml_active_warning retry when entities still active."""
        flow = NeoPoolConfigFlow()
        flow.hass = mock_hass
        flow.context = {"source": config_entries.SOURCE_USER}

        entity1 = MagicMock()
        entity1.entity_id = "sensor.neopool_water_temp"

        flow._migrating_entities = [entity1]

        # Mock - entity still active
        mock_state = MagicMock()
        mock_state.state = "28.5"
        mock_hass.states.get.return_value = mock_state

        result = await flow.async_step_yaml_active_warning({})

        assert result["type"] == FlowResultType.FORM
        assert result["step_id"] == "yaml_active_warning"
        assert result["errors"]["base"] == "yaml_still_active"

    async def test_yaml_active_warning_retry_now_inactive(self, mock_hass: MagicMock) -> None:
        """Test yaml_active_warning proceeds when entities become inactive."""
        flow = NeoPoolConfigFlow()
        flow.hass = mock_hass
        flow.context = {"source": config_entries.SOURCE_USER}
        flow._yaml_topic = "SmartPool"
        flow._nodeid = "ABC123"
        flow._unique_id_prefix = "neopool_mqtt_"

        entity1 = MagicMock()
        entity1.entity_id = "sensor.neopool_water_temp"

        flow._migrating_entities = [entity1]

        # Mock - entity now unavailable (YAML removed)
        mock_state = MagicMock()
        mock_state.state = "unavailable"
        mock_hass.states.get.return_value = mock_state

        result = await flow.async_step_yaml_active_warning({})

        # Should proceed to yaml_confirm step
        assert result["type"] == FlowResultType.FORM
        assert result["step_id"] == "yaml_confirm"

    async def test_check_migratable_entities_redirects_when_active(
        self, mock_hass: MagicMock
    ) -> None:
        """Test _check_migratable_entities redirects to warning when entities are active."""
        flow = NeoPoolConfigFlow()
        flow.hass = mock_hass
        flow.context = {"source": config_entries.SOURCE_USER}

        # Create mock entity
        entity1 = MagicMock()
        entity1.unique_id = "neopool_mqtt_water_temp"
        entity1.config_entry_id = None
        entity1.platform = "mqtt"
        entity1.entity_id = "sensor.neopool_water_temp"

        mock_registry = MagicMock()
        mock_registry.entities.values.return_value = [entity1]

        # Mock active state
        mock_state = MagicMock()
        mock_state.state = "28.5"
        mock_hass.states.get.return_value = mock_state

        with patch(
            "homeassistant.helpers.entity_registry.async_get",
            return_value=mock_registry,
        ):
            result = await flow._check_migratable_entities()

        assert result["type"] == FlowResultType.FORM
        assert result["step_id"] == "yaml_active_warning"

    async def test_check_migratable_entities_proceeds_when_inactive(
        self, mock_hass: MagicMock
    ) -> None:
        """Test _check_migratable_entities proceeds when entities are inactive."""
        flow = NeoPoolConfigFlow()
        flow.hass = mock_hass
        flow.context = {"source": config_entries.SOURCE_USER}
        flow._yaml_topic = "SmartPool"
        flow._nodeid = "ABC123"

        # Create mock entity
        entity1 = MagicMock()
        entity1.unique_id = "neopool_mqtt_water_temp"
        entity1.config_entry_id = None
        entity1.platform = "mqtt"
        entity1.entity_id = "sensor.neopool_water_temp"

        mock_registry = MagicMock()
        mock_registry.entities.values.return_value = [entity1]

        # Mock unavailable state (YAML already removed)
        mock_state = MagicMock()
        mock_state.state = "unavailable"
        mock_hass.states.get.return_value = mock_state

        with patch(
            "homeassistant.helpers.entity_registry.async_get",
            return_value=mock_registry,
        ):
            result = await flow._check_migratable_entities()

        # Should proceed to yaml_confirm step
        assert result["type"] == FlowResultType.FORM
        assert result["step_id"] == "yaml_confirm"

    async def test_yaml_prefix_redirects_when_active(self, mock_hass: MagicMock) -> None:
        """Test yaml_prefix redirects to warning when entities are active."""
        flow = NeoPoolConfigFlow()
        flow.hass = mock_hass
        flow.context = {"source": config_entries.SOURCE_USER}

        # Create mock entity with custom prefix
        entity1 = MagicMock()
        entity1.unique_id = "custom_prefix_water_temp"
        entity1.config_entry_id = None
        entity1.platform = "mqtt"
        entity1.entity_id = "sensor.custom_water_temp"

        mock_registry = MagicMock()
        mock_registry.entities.values.return_value = [entity1]

        # Mock active state
        mock_state = MagicMock()
        mock_state.state = "28.5"
        mock_hass.states.get.return_value = mock_state

        with patch(
            "homeassistant.helpers.entity_registry.async_get",
            return_value=mock_registry,
        ):
            result = await flow.async_step_yaml_prefix({"unique_id_prefix": "custom_prefix_"})

        assert result["type"] == FlowResultType.FORM
        assert result["step_id"] == "yaml_active_warning"
