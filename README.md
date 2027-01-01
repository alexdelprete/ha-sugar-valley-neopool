# Sugar Valley NeoPool - Home Assistant Integration

<!-- BEGIN SHARED:repo-sync:badges -->
<!-- Synced by repo-sync on 2027-01-01 -->

[![GitHub Release](https://img.shields.io/github/v/release/alexdelprete/ha-sugar-valley-neopool?style=for-the-badge)](https://github.com/alexdelprete/ha-sugar-valley-neopool/releases)
[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20A%20Coffee-donate-yellow?style=for-the-badge&logo=buy-me-a-coffee)](https://www.buymeacoffee.com/alexdelprete)
[![Tests](https://img.shields.io/github/actions/workflow/status/alexdelprete/ha-sugar-valley-neopool/test.yml?style=for-the-badge&label=Tests)](https://github.com/alexdelprete/ha-sugar-valley-neopool/actions/workflows/test.yml)
[![Coverage](https://img.shields.io/codecov/c/github/alexdelprete/ha-sugar-valley-neopool?style=for-the-badge)](https://codecov.io/gh/alexdelprete/ha-sugar-valley-neopool)
[![GitHub Downloads](https://img.shields.io/github/downloads/alexdelprete/ha-sugar-valley-neopool/total?style=for-the-badge)](https://github.com/alexdelprete/ha-sugar-valley-neopool/releases)

<!-- END SHARED:repo-sync:badges -->

## Introduction

Home Assistant custom integration for **Sugar Valley NeoPool** controllers
connected via **Tasmota MQTT**. Provides comprehensive monitoring and control
of your pool system through Home Assistant.

> 💬 **Community support & discussion:** join the official
> [Sugar Valley NeoPool topic on the Home Assistant Community forum][forum].

## Features

### Sensors

- **Water Temperature** - Current pool water temperature
- **pH** - pH level, state, and pump status
- **Redox (ORP)** - Oxidation-reduction potential
- **Hydrolysis** - Chlorine production level, state, runtime statistics, setpoint
  (g/h), max capacity, and unit
- **Chlorine** - Chlorine level (for controllers with chlorine module)
- **Conductivity** - Conductivity level (for controllers with conductivity module)
- **Ionization** - Current ionization level (for controllers with ionization module)
- **Controller Time** - NeoPool controller internal clock (diagnostic,
  throttled to 5-min updates)
- **Filtration** - Mode and speed
- **Powerunit** - Voltage diagnostics (5V, 12V, 24-30V, 4-20mA)
- **Connection** - Modbus communication statistics (lifetime cumulative,
  reset-aware across Tasmota reboots)
- **Connection Error Rate** - Rolling 10-minute Modbus failure
  percentage (diagnostic)
- **AUX Operating Mode** - AUX1–4 operating mode (Manual / Timer / Countdown),
  pushed by the Tasmota driver in `Relay.AuxMode` (Tasmota v16.0.0 and later;
  auto-disabled on older firmware)

### Binary Sensors

- Module presence (pH, Redox, Hydrolysis, Chlorine, Conductivity, Ionization)
- Named relay states (Acid, Base, Redox, Chlorine, Conductivity,
  Heating, UV, Valve)
- Water flow and tank level indicators
- Hydrolysis redox controlled
- **Connection Problem** - Triggered when the rolling Modbus error rate
  exceeds a configurable threshold (default 5%)

### Controls

- **Switches** - Filtration, plus configuration switches (UV mode, climate,
  smart antifreeze, hydrolysis cover reduction / temperature shutdown)
- **Light** - Pool light (dedicated light entity)
- **Selects** - Filtration mode/speed, Boost mode, and **AUX1–4 mode**
  (Auto / On / Off)

  > **No Berry extension required for AUX.** AUX relays are driven through their
  > controller timer-block mode register using the built-in `NPWrite` / `NPExec`
  > commands: **Auto** follows the controller schedule, **On** forces the relay
  > on, **Off** forces it off. The live relay output is exposed separately as
  > read-only `AUX1–4` binary sensors. With Tasmota v16.0.0 or later the
  > driver also pushes each AUX's operating mode (`Relay.AuxMode`), so the mode
  > selects reflect keypad changes at the next telemetry without polling; on
  > older firmware the mode is read once at startup and kept current by the
  > integration's own writes.
- **Numbers** - pH Min/Max, Redox setpoint, Hydrolysis setpoint, Chlorine setpoint,
  Ionization setpoint
- **Buttons** - Clear error state, Sync controller time

### Additional Features

- **Dynamic device info**: Device registry shows actual device metadata from
  MQTT telemetry:
  - **Model**: The controller's machine type from `NeoPool.Type` (e.g.,
    "Hidrolife", "Oxilife", "Bayrol", "Hayward"); the manufacturer is
    always "Sugar Valley". The driver's abbreviated "Hay" is shown as
    "Hayward", and an unassigned type falls back to "NeoPool Controller"
  - **Firmware version**: Combined Tasmota and Powerunit versions
    (e.g., "Tasmota 14.4.1 / Powerunit V3.45")
  - **Configuration URL**: Links directly to the Tasmota device web UI
  - **Serial number**: Hashed System ID for device identification
- **Translated sensor names**: Sensor names displayed in your Home Assistant
  language (supports German, English, Spanish, Estonian, Finnish, French,
  Italian, Norwegian, Portuguese, and Swedish)
- **Options flow**: Adjust offline timeout, recovery script, repair
  notification settings, and the connection error-rate threshold at
  runtime
- **Reconfigure flow**: Change device name and MQTT topic
- **Dynamic entity management**: Sensor and number entities for chlorine,
  ionization, and conductivity modules auto-enable when the controller
  reports the module installed and auto-disable when it's removed.
  Hydrolysis g/h-labeled entities auto-disable when the controller is
  in `%` display mode and re-enable when flipped back to `g/h`. See
  the [Dynamic Entity Management](#dynamic-entity-management) section
- **Repair notifications**: Device offline issues are surfaced in Home
  Assistant's repair system with configurable threshold
- **Recovery notifications**: Detailed timing info (downtime, script execution)
  when device recovers
- **Device triggers**: Automate based on device connection events (offline,
  online, recovered)
- **Recovery script**: Optionally execute a script when failure threshold
  is reached
- **Diagnostics**: Downloadable diagnostics file for troubleshooting
- **Tasmota firmware updates**: A firmware update entity shows the Tasmota
  version the device runs and the latest NeoPool build in this repository's
  [firmware/](firmware/README.md) folder. See
  [Tasmota Firmware Updates](#tasmota-firmware-updates)
- **Automatic NodeID migration**: Detects and fixes entities created with
  masked NodeIDs on startup
- All changes apply immediately without Home Assistant restart

## Requirements

- Home Assistant 2024.1.0 or newer
- Tasmota firmware with NeoPool support
  ([Documentation](https://tasmota.github.io/docs/NeoPool/))
- MQTT broker configured in Home Assistant

### NodeID and SetOption157

The integration uses the NeoPool hardware NodeID to create stable,
unique identifiers for all entities. It works regardless of the Tasmota
`SetOption157` setting:

- **SO157=0 (default)**: Modern Tasmota versions output a hashed NodeID
  (prefix `AA55`). Older versions mask it with `XXXX`.
- **SO157=1**: The real hardware NodeID is shown.

During setup, the integration automatically reads **both** the hashed
and real NodeIDs by briefly toggling SO157. Both values are stored, so
the device is recognized regardless of how SO157 is set afterward.
No manual configuration of SO157 is required.

<!-- BEGIN SHARED:repo-sync:installation -->
<!-- Synced by repo-sync on 2027-01-01 -->

<!-- ha-marketplace:exclude-start -->

## Installation

### Marketplace (Recommended)

Home Assistant 2026.11 and later ship the Marketplace, which replaces HACS. If this
integration is not listed in the catalog, add the repository by link:

1. Open **Settings** → **Marketplace** in your Home Assistant instance (administrators only;
   custom repositories require a GitHub connection)
1. Select **Add from link** in the upper-right corner
1. Enter `https://github.com/alexdelprete/ha-sugar-valley-neopool` and select **Add**
1. Open the repository page, select **Install**, review the version and confirm
1. Restart Home Assistant when a repair asks you to, then add the integration under
   **Settings** → **Devices & services**

### Manual Installation

1. Download the latest release from [GitHub Releases](https://github.com/alexdelprete/ha-sugar-valley-neopool/releases)
1. Extract the `custom_components/sugar_valley_neopool` folder
1. Copy it to your Home Assistant `config/custom_components/` directory
1. Restart Home Assistant

<!-- ha-marketplace:exclude-end -->

<!-- END SHARED:repo-sync:installation -->

## Configuration

### Initial Setup

1. Go to **Settings** → **Devices & Services**
1. Click **Add Integration**
1. Search for "Sugar Valley NeoPool"
1. **Confirm prerequisites**: If you previously used the YAML package, you
   must have already removed it and restarted Home Assistant. Confirm that
   no active YAML package is running.
1. **Choose setup path**:
   - **Fresh installation**: Leave the migration checkbox unchecked. You'll
     be asked to enter your device name and MQTT topic.
   - **Migrate from YAML**: Check the migration checkbox to preserve your
     existing entities and historical data. See
     [Migration Steps](#migration-steps) below.

The integration also supports **automatic MQTT discovery** - if your Tasmota
device is publishing NeoPool data, it may be discovered automatically.

### Runtime Options

After installation, you can adjust runtime settings without restart:

1. Go to **Settings** > **Devices & Services** > **Sugar Valley NeoPool**
1. Click **Configure** to open the options dialog
1. Adjust the available options:
   - **Recovery script**: Script to execute when failure threshold is reached
   - **Enable repair notifications**: Toggle repair issue creation on/off
   - **Failures threshold**: Number of consecutive LWT offline messages before
     triggering notifications (1-10)
   - **Offline timeout**: How long the device must be offline before triggering
     notifications (60-3600 seconds)
1. Click **Submit** - changes apply immediately

### Reconfiguring Connection Settings

To change the device name or MQTT topic:

1. Go to **Settings** > **Devices & Services** > **Sugar Valley NeoPool**
1. Click the **three-dot menu** (⋮) on the integration card
1. Select **Reconfigure**
1. Update the settings and click **Submit**

Note: Entity IDs are based on the device NodeID, so changing the device name
or topic will not affect your historical data or automations.

## Migration from YAML Package

If you're currently using the YAML package
([`ha_neopool_mqtt_package.yaml`](docs/ha_neopool_mqtt_package.yaml)):

> ⚠️ **CRITICAL**: You **MUST** remove the YAML package and restart Home
> Assistant **BEFORE** adding this integration. If you skip this step:
>
> - You will get **duplicate entities** (both YAML and integration entities)
> - Both sets will be active and receiving updates simultaneously
> - You'll need to manually clean up the mess afterward
>
> The YAML package creates entities dynamically - they won't "transfer" to the
> integration automatically. The migration deletes the old MQTT entities and
> recreates them with the same entity IDs to preserve history.

### Migration Steps

1. **Remove/comment out** the YAML package from your `configuration.yaml`
1. **Restart Home Assistant** - this is essential! After restart, the entities
   will remain in the registry but become "unavailable" (no longer receiving
   updates from the YAML package)
1. **Install** this custom integration through HACS or manually (see above)
1. **Add the integration** in Home Assistant:
   - Go to **Settings** → **Devices & Services** → **Add Integration**
   - Search for "Sugar Valley NeoPool"
   - Confirm that no active YAML package is running
   - Check **"Yes, migrate my entities from the old YAML package"**
1. **Auto-detection**: The integration will automatically:
   - Scan for NeoPool messages and detect your MQTT topic
   - Find migratable entities using the default `neopool_mqtt_` prefix
   - If not found, use smart detection with NeoPool-specific signatures
   - Acquire device NodeID automatically
1. **Active entity check**: If the integration detects entities are still
   receiving updates (YAML package still running), it will warn you and
   ask you to remove the YAML package first
1. **Custom prefix support**: If your YAML used a custom `unique_id` prefix:
   - Smart detection will find entities using NeoPool-specific signatures
     (hydrolysis_runtime, system_id, etc.)
   - You'll be asked to confirm the detected prefix
   - Or you can manually enter your custom prefix
   - If no entities are found at all, you can skip migration and proceed
     with a fresh device setup instead
1. **Review and confirm**: Before migration, you'll see:
   - Validated MQTT topic and NodeID
   - List of entities to be migrated
   - Confirmation checkbox (required to proceed)
1. **Migration result**: After confirming, you'll see:
   - Number of entities found and migrated
   - List of successfully migrated entities
   - Any errors that occurred

### How Auto-Detection Works

The integration uses two auto-detection mechanisms during setup:

**MQTT Topic Detection**: The integration subscribes to the wildcard topic
`tele/+/SENSOR` and waits up to 10 seconds for a message containing
`"NeoPool"` in the JSON payload. If found, the device topic is extracted
automatically. Note that the `+` wildcard only matches single-level topics
(e.g., `SmartPool`). If you use a multi-level custom Tasmota topic (e.g.,
`tasmota/GA_po_IO_Oxilife`), auto-detection won't find it and you'll be
asked to enter the topic manually.

**Entity Prefix Detection**: When migrating, the integration first searches
for entities with the default `neopool_mqtt_` prefix. If none are found, it
falls back to smart detection: it scans all MQTT platform entities and checks
if their `unique_id` values end with NeoPool-specific signatures such as
`water_temperature`, `ph_data`, `hydrolysis_runtime_total`, and others. Each
signature carries a confidence weight. If the total confidence score is high
enough, the detected prefix is presented for your confirmation. Otherwise,
you can enter a custom prefix manually or skip migration entirely.

### How History Preservation Works

The migration process preserves your historical data by:

1. **Finding** your old MQTT entities by their `unique_id` prefix
1. **Extracting** the actual `entity_id` from each entity (handles custom names)
1. **Deleting** the old MQTT entities from the entity registry
1. **Creating** new entities with the **same `entity_id`** as the deleted ones

Since Home Assistant's recorder indexes history by `entity_id`, your graphs,
statistics, and long-term data are preserved when the new entity uses the
same `entity_id` as the old one.

The integration also extracts your device name from the migrated entity IDs
to preserve any customizations (e.g., if your entities were named
`sensor.my_pool_ph_data`, the device will be named "My Pool").

### Why NodeID?

The integration uses the hardware NodeID from your NeoPool controller to
create stable unique identifiers:

- **Pattern**: `neopool_mqtt_{nodeid}_{entity_key}`
- **Example**: `neopool_mqtt_4C7525BFB344_water_temperature`
- **Benefits**:
  - Stable IDs that survive MQTT topic changes
  - Support for multiple NeoPool controllers without conflicts
  - Hardware-based identification instead of software configuration

### Automatic NodeID Migration

If entities were created with old-format NodeIDs (masked XXXX or real),
the integration automatically detects and migrates them on startup to use
the hashed NodeID as the canonical identifier.

**What gets preserved:**

- All historical data (graphs, statistics, long-term statistics)
- Entity IDs (e.g., `sensor.neopool_water_temperature`)
- Entity customizations (friendly names, icons, areas)
- Automation and script references

To monitor the migration process, [enable debug logging](#enable-debug-logging).

### Startup Validation and Runtime Monitoring

The integration performs automatic validation and monitoring to ensure
reliable operation.

#### Startup Validation (Every Restart)

On every Home Assistant startup, the integration runs a validation/reconciliation
process to ensure everything is properly configured:

| Check | Description | Action if Failed |
|-------|-------------|------------------|
| **NodeID Migration** | Scans for old-format unique_ids | Migrates to hashed NodeID |
| **Entity ID Mapping** | Checks YAML-migrated entity_ids | Renames to preserve original IDs |
| **Orphaned Entity Cleanup** | Finds replaced/renamed entities | Removes deprecated entities |
| **Device Registry** | Verifies device identifier | Updates if needed |

**Why run on every startup?**

- Users might restore backups with old entity configurations
- Safer to always verify than assume persisted state is correct
- Operations are idempotent (running multiple times produces same result)

After the first successful validation, subsequent startups quickly verify
everything is aligned and log debug messages like "already correct" or
"migration not needed".

#### Runtime Monitoring (While Running)

While Home Assistant is running, the integration monitors:

| Monitor | Description | Action |
|---------|-------------|--------|
| **Device Availability** | Subscribes to LWT topic | Marks entities unavailable |
| **NodeID Recognition** | Matches NodeID against stored values | Recognizes hashed, real, or masked |

Entity registry changes (unique_id migration, entity cleanup) only run
at startup.

### Troubleshooting Migration

**Problem**: "Cannot read from this MQTT topic"

- Verify your Tasmota device is online and publishing to the topic you entered
- Check the topic name matches exactly (case-sensitive)
- Verify MQTT broker is working: look for `tele/{topic}/SENSOR` messages

**Problem**: "No migratable entities found"

- Verify entities with the `neopool_mqtt_` prefix exist in your entity registry
- Entities already owned by this integration cannot be migrated again
- The integration uses smart detection with NeoPool-specific signatures
  (hydrolysis_runtime, system_id, etc.) to find entities
- If smart detection finds your entities, you'll be asked to confirm the
  detected prefix and confidence level
- If automatic detection fails, you can manually enter your custom prefix

**Problem**: "YAML package still active" warning

- The integration detected entities are still receiving updates
- This means you haven't removed/commented out the YAML package yet
- **To fix**:
  1. Remove/comment out the YAML package from `configuration.yaml`
  2. Restart Home Assistant
  3. Click "Retry" in the config flow to check again

**Problem**: "Failed to configure NodeID"

- Ensure the device is online and reachable via MQTT, then retry setup

**Problem**: Entities appear duplicated

- This happens if you didn't remove the YAML package before adding the
  integration. The YAML package creates entities dynamically via MQTT, so:
  - The old YAML entities continue to receive updates (active)
  - The new integration creates its own entities with the migrated unique_ids
  - Both sets of entities appear and update simultaneously
- **To fix**:
  1. Remove/comment out the YAML package from `configuration.yaml`
  2. Restart Home Assistant
  3. The YAML-created entities will become unavailable
  4. You may need to manually delete the orphaned entities from
     **Settings** → **Devices & Services** → **Entities** tab
- **Prevention**: Always remove the YAML package and restart HA **before**
  running the migration wizard

**Problem**: Finding your custom unique_id prefix

If you need to find your custom prefix manually:

1. Go to **Settings** → **Devices & Services** → **Entities** tab
2. Search for any NeoPool entity (e.g., `sensor.neopool_water_temperature`)
3. Click the entity and then the gear icon to see its **Unique ID**
4. The prefix is everything before the entity key (e.g., if unique_id is
   `my_pool_water_temperature`, the prefix is `my_pool_`)

## Device Triggers

The integration provides device triggers that allow you to create automations
based on device connection events.

### Available Triggers

| Trigger | Description |
|---------|-------------|
| **Device offline** | Fires when the device goes offline (MQTT LWT) |
| **Device online** | Fires when the device comes back online |
| **Device recovered** | Fires when the device recovers after extended outage |

### How to Use Device Triggers

1. Go to **Settings > Automations & Scenes > Create Automation**
1. Click **Add Trigger** and select **Device**
1. Select your NeoPool device
1. Choose from the available triggers

### Device Trigger Automation Example

Get notified when your NeoPool device goes offline and comes back online:

```yaml
automation:
  - alias: "NeoPool Device Offline Alert"
    trigger:
      - platform: device
        domain: sugar_valley_neopool
        device_id: YOUR_DEVICE_ID
        type: device_offline
    action:
      - service: notify.mobile_app
        data:
          title: "NeoPool Offline"
          message: "The NeoPool device is unreachable. Check Tasmota device."

  - alias: "NeoPool Device Recovered"
    trigger:
      - platform: device
        domain: sugar_valley_neopool
        device_id: YOUR_DEVICE_ID
        type: device_recovered
    action:
      - service: notify.mobile_app
        data:
          title: "NeoPool Online"
          message: "The NeoPool device is back online and responding."
```

## Recovery Script

You can configure a recovery script in [Runtime Options](#runtime-options).
The script runs automatically when the device has been offline for the
configured failure threshold.

### Recovery Script Variables

When the recovery script runs, it receives context variables that you can use
in your script actions. Access these using the `trigger` context:

| Variable | Description | Example Value |
|----------|-------------|---------------|
| `device_name` | The configured device name | `"Pool Controller"` |
| `mqtt_topic` | The MQTT topic for the device | `"SmartPool"` |
| `nodeid` | The device's hardware NodeID | `"ABC123"` |
| `failures_count` | Number of consecutive failures | `3` |

### Example Recovery Script

Create a script that restarts a smart plug and sends a notification with
device details:

```yaml
script:
  neopool_recovery:
    alias: "NeoPool Recovery Script"
    sequence:
      - service: notify.mobile_app
        data:
          title: "NeoPool Recovery"
          message: >
            {{ device_name }} failed {{ failures_count }} times.
            MQTT topic: {{ mqtt_topic }}. Restarting power...
      - service: switch.turn_off
        target:
          entity_id: switch.tasmota_smart_plug
      - delay:
          seconds: 10
      - service: switch.turn_on
        target:
          entity_id: switch.tasmota_smart_plug
      - service: notify.mobile_app
        data:
          title: "NeoPool Recovery Complete"
          message: "Power cycled for {{ device_name }} (NodeID: {{ nodeid }})"
```

## Lovelace Dashboards

Four example dashboards are provided under [`lovelace/`](lovelace/) —
two for **fresh installs** and two for users who **migrated from the
YAML package**.

**Fresh install** (default device name `NeoPool`):

- [`ha_neopool_lovelace.yaml`](lovelace/ha_neopool_lovelace.yaml) —
  full-width desktop layout (mushroom cards + masonry 400 px).
- [`ha_neopool_lovelace_responsive.yaml`](lovelace/ha_neopool_lovelace_responsive.yaml)
  — mobile-friendly layout (tile cards + masonry 320 px).

**Migrated from the YAML package** (entity IDs still `neopool_mqtt_*`):

- [`ha_neopool_lovelace_migrated.yaml`](lovelace/ha_neopool_lovelace_migrated.yaml)
  — full-width variant.
- [`ha_neopool_lovelace_responsive_migrated.yaml`](lovelace/ha_neopool_lovelace_responsive_migrated.yaml)
  — responsive variant.

All four files cover the same scope (sensors, controls, setpoints,
modules, relay states, power-unit voltages, connection diagnostics) and
use **conditional cards** so the chlorine, ionization, and conductivity
sections auto-hide when those modules aren't installed.

The migrated variants additionally drop tiles for the three relay-state
entities (pH / Filtration / Light) that the integration deletes during
migration, and use the YAML package's entity-ID slugs.

All files are designed to be pasted under `views:` in an existing
dashboard's raw configuration.

### How to apply a dashboard

1. Install the required custom cards via [HACS][hacs] — see
   [`lovelace/README.md`](lovelace/README.md) for the full list.
1. Open **Settings → Dashboards** → pick a dashboard → **⋮ → Edit
   dashboard → ⋮ → Raw configuration editor**.
1. Paste the chosen file's contents under `views:`.
1. Save. The new view appears as a tab.

### Caveats

- **Device name assumption.** Each file assumes a specific entity-ID
  prefix (`neopool_` for fresh installs, `neopool_mqtt_` for migrated
  installs). If you set a custom device name during setup, find/replace
  the prefix with your slug before applying.
- **Not sure which file?** Open **Settings → Devices & services →
  NeoPool → Entities** and look at one entity's ID. Starts with
  `sensor.neopool_mqtt_…`? You migrated, use the `_migrated.yaml`
  files. Starts with `sensor.neopool_…` (no `_mqtt_`)? Fresh install,
  use the others.

See [`lovelace/README.md`](lovelace/README.md) for the full custom-card
dependency list, installation notes, and entity-ID reference.

[hacs]: <https://hacs.xyz>

## MQTT Topic Configuration

In your Tasmota device, the MQTT topic is configured under
**Configuration** → **Configure MQTT** → **Topic**.

The integration expects MQTT messages on these topics:

- `tele/{topic}/SENSOR` - Sensor data (JSON)
- `tele/{topic}/LWT` - Last Will and Testament (Online/Offline)
- `cmnd/{topic}/{command}` - Commands

## Tasmota NeoPool Setup

For detailed Tasmota NeoPool setup instructions, see the
[official documentation](https://tasmota.github.io/docs/NeoPool/).
NodeID handling is covered in [Requirements](#nodeid-and-setoption157).

## Tasmota Firmware Updates

The integration adds a firmware update entity
(`update.<device>_tasmota_firmware`) to the device. It compares the Tasmota
version the device reports (`Status 2`) with the newest build published in
[firmware/](firmware/README.md), which a GitHub workflow rebuilds from every
Tasmota stable release with the NeoPool driver included. A new version is
offered 24 hours after it is published.

**Install from Home Assistant (ESP32, ESP32-S3, ESP32-C3)**: when the device
already runs one of the NeoPool builds (Tasmota reports `tasmota32-neopool`,
`tasmota32s3-neopool` or `tasmota32c3-neopool`), the entity has an
**Install** button. It sends Tasmota's own OTA commands (`OtaUrl` +
`Upgrade 1`) with the matching file from this repository. This is a normal
upgrade: the device keeps its settings. The entity shows the update as in
progress until the device comes back and reports the new version (up to 10
minutes).

**Read-only (ESP8266 and other builds)**: on ESP8266 devices and on any
other Tasmota build, the entity reports new versions but has no Install
button. Upgrade these by hand with the files listed in
[firmware/README.md](firmware/README.md).

> **Tip:** Make a backup of the Tasmota configuration (Tasmota web UI →
> Configuration → Backup Configuration) before upgrading.

## Known Limitations

- **Single device per integration**: Each config entry supports one NeoPool
  device. To monitor multiple devices, add the integration multiple times
- **Tasmota firmware required**: The integration communicates via MQTT
  with Tasmota; direct RS485/Modbus is not supported
- **Push-based updates**: Data is received via MQTT push; frequency depends
  on your `NPTelePeriod` setting

## Dynamic Entity Management

The integration watches the SENSOR telemetry stream continuously and
automatically enables or disables entities based on what the controller
reports — so your device page stays clean as you add, remove, or
reconfigure pool equipment without needing to touch Home Assistant's
entity settings manually.

### What gets managed

These signals from `tele/{topic}/SENSOR` drive the auto-management:

- **`NeoPool.Modules.{Chlorine,Ionization,Conductivity}`** — the matching
  sensor / number entities (`chlorine_data`, `chlorine_setpoint`,
  `ionization_data`, `ionization_setpoint`, `conductivity_data`) are
  disabled when the module isn't installed (`value == 0`).
- **`NeoPool.Relay.{Acid,Base,Redox,Chlorine,Conductivity,Heating,UV,Valve}`**
  — the matching `relay_*_state` binary sensors are disabled when the
  relay isn't assigned on the controller (key not emitted).
- **`NeoPool.Hydrolysis.Unit`** (`%` or `g/h`) — the three g/h-labeled
  hydrolysis sensors (`hydrolysis_data` g/h, `hydrolysis_setpoint_gh`,
  `hydrolysis_max`) are disabled in `%` mode, where the absolute g/h
  value isn't recoverable from telemetry.
- **`NeoPool.Temperature`** — the driver only publishes it when the
  controller has its temperature measurement enabled (the probe is
  optional). Without it, `water_temperature` and the `smart_antifreeze`
  switch are disabled.

### End-to-end scenarios

- **Install a chlorine module mid-session** → next SENSOR telemetry
  reports `Modules.Chlorine = 1` → integration re-enables
  `sensor.chlorine_data` and `number.chlorine_setpoint` in the registry
  → schedules an automatic reload → ~1-2 second blip across the
  integration's entities → chlorine entities now live and reporting
  data, with no manual intervention.
- **Remove a relay assignment from the controller** → Tasmota stops
  emitting that relay key in the JSON → integration disables the
  matching binary sensor on next telemetry tick. No reload — the entity
  just gets hidden from the UI immediately.
- **Flip the controller display unit `g/h` → `%`** → next telemetry
  carries `Hydrolysis.Unit: "%"` → the three g/h-labeled sensors get
  disabled. No reload (disable-only).
- **Flip `%` → `g/h`** → g/h sensors re-enabled → reload scheduled so
  the entities materialize with live values.
- **No change** → integration sees identical signals to last seen, no
  registry writes, no reload. Watching is cheap.

### Manual control is sticky

If you disable an entity yourself via the UI (Settings → Devices &
services → NeoPool → Entities → toggle off), the integration **does
not** re-enable it even when the underlying module is present. Only
entities that the integration itself disabled get auto-re-enabled.

### Where to see it happen

Enable / disable transitions log at `WARNING` level so they're visible
in the default Home Assistant log without needing to switch on debug
logging:

```text
WARNING (MainThread) [custom_components.sugar_valley_neopool]
  Disabled module entity sensor.neopool_chlorine_data
  (Chlorine module not installed)

WARNING (MainThread) [custom_components.sugar_valley_neopool]
  Re-enabled mode entity sensor.neopool_hydrolysis_max
  (controller is in g/h mode)
```

If a reload is triggered (re-enable transition), you'll also see:

```text
WARNING (MainThread) [custom_components.sugar_valley_neopool]
  Re-enabled 2 previously-disabled entities, scheduling integration
  reload: ['sensor.neopool_chlorine_data', 'number.neopool_chlorine_setpoint']
```

## Connection Health Monitoring

Two diagnostic entities surface the health of the Modbus connection
between the Tasmota device and the NeoPool controller — useful for
spotting flaky RS485 wiring, interference, or controller-side issues.

### `sensor.neopool_connection_error_rate`

Reports the rolling 10-minute Modbus failure rate as a percentage:

```text
((no_response + out_of_range) / requests) × 100
```

The window is **sliding** rather than lifetime, so recent issues are
reflected within minutes regardless of how big the cumulative
denominator has grown. A healthy NeoPool/Tasmota pair runs at ~0%.
Values above 5% sustained for more than a few minutes typically
indicate a real connection problem (loose RS485 terminals, marginal
cable run, electrical interference).

Goes `unknown` for the first few minutes after HA startup (the
window needs ≥2 samples to compute a delta) and clears itself when a
Tasmota reboot is detected within the window (so the reset's
counter-drop doesn't pollute the rate).

### `binary_sensor.neopool_connection_problem`

`device_class=problem`. Turns **on** when the rolling rate exceeds a
configurable threshold (default 5%), **off** when it drops back below.
Use as the trigger for any notification mechanism you prefer.

#### Tuning the threshold

Settings → Devices & services → NeoPool → **Configure** → set
*Connection error-rate threshold* (0.1% – 100%, default 5%).

Reasonable starting points:

- **Short, shielded RS485 (≤5m)**: 1–2% — anything more is unusual
- **Typical install (5–15m unshielded)**: 5% (default)
- **Long / shared cable / known noisy environment**: 10%+

The change takes effect immediately (the integration reloads
automatically when options change). No HA restart needed.

#### Example automation

Copy/paste into your automations YAML and tweak as you like:

```yaml
automation:
  - alias: NeoPool — connection error rate high
    description: Notify when the Modbus connection becomes unhealthy
    trigger:
      - platform: state
        entity_id: binary_sensor.neopool_connection_problem
        to: "on"
        for: "00:05:00"   # sustained 5 min — ignore transient spikes
    action:
      - service: persistent_notification.create
        data:
          title: NeoPool connection unhealthy
          message: >
            Error rate is
            {{ states('sensor.neopool_connection_error_rate') }}%
            (threshold exceeded for 5+ min). Check RS485 wiring,
            Tasmota logs, and the controller's Modbus settings.
```

For migrated YAML-package installs, replace `neopool_` with
`neopool_mqtt_` in the entity IDs.

## Recorder Considerations

A handful of entities update frequently. The integration handles this
in two ways internally so the default configuration is sensible at any
`TelePeriod` setting:

- **Throttling**: entities like `sensor.neopool_controller_time` track
  every SENSOR message in memory but only write a new state to the
  recorder once per fixed interval (5 minutes for `controller_time`).
- **Lifetime cumulative**: the four `sensor.neopool_connection_*`
  entities aggregate Tasmota's volatile RAM counters into smooth
  lifetime totals across Tasmota reboots, and write once per hour.
  State persists across HA restarts via `RestoreEntity`.

Net effect: the entities most prone to recorder spam stay clean
regardless of how aggressive your `TelePeriod` setting is.

### `sensor.controller_time` (throttled to 5 min)

Updates the displayed value on every SENSOR tick (time always
advances), but only writes a new state to the recorder once per 5
minutes. Caps at ~288 rows/day regardless of `TelePeriod`. Useful as
a sanity-check for the controller's clock and for verifying the
**Sync Controller Time** button worked.

### Connection diagnostics (lifetime cumulative, hourly writes)

`sensor.neopool_connection_requests`, `sensor.neopool_connection_responses`,
`sensor.neopool_connection_no_response`,
`sensor.neopool_connection_out_of_range`.

The underlying Tasmota counters (`MBRequests`, `MBNoError`,
`MBNoResponse`, `DataOutOfRange`) live in Tasmota RAM and reset to 0
every Tasmota restart — same behaviour as `MqttCount` / `Uptime` etc.
The integration accumulates them across resets in memory: each new
raw value contributes its delta to the entity's lifetime cumulative,
and a drop (negative delta) is treated as a Tasmota-reboot signal so
the new value itself becomes the delta from 0. The cumulative
survives HA restarts via `RestoreEntity`.

State writes are throttled to once per hour — exactly what HA's
statistics engine needs to compute hourly aggregates, so long-term
trend graphs (*"Modbus error rate over the last 30 days"*) work
cleanly. About 96 recorder rows per day total for all four entities,
no matter what `TelePeriod` you've set on the Tasmota side.

Snapshot diagnostics (current per-Tasmota-uptime counters) are still
visible via Tasmota's own web UI / MQTT, but the lifetime numbers in
Home Assistant are the canonical view now.

### Hydrolysis lifetime counters (recorded on every SENSOR tick)

`sensor.neopool_hydrolysis_runtime_total`,
`sensor.neopool_hydrolysis_runtime_part`,
`sensor.neopool_hydrolysis_runtime_pol1`,
`sensor.neopool_hydrolysis_runtime_pol2`,
`sensor.neopool_hydrolysis_polarity_changes`.

These come from Modbus registers in the NeoPool controller's
persistent storage (`MBF_CELL_RUNTIME_*`). They survive both Tasmota
and NeoPool reboots — true lifetime counters of the electrolysis cell
hardware itself. They update on every SENSOR tick (no throttle)
because they only change while hydrolysis is actively running, and
each change is a small persistent increment that's worth recording
for cell-usage tracking.

### Raw row counts per day

Assuming hydrolysis runs ~6 h/day. Per device, all integration
entities combined:

| `TelePeriod` | Recorder rows/day | 10-day DB footprint |
|---|---|---|
| 300s (default) | ~570 | ~1.4 MB |
| 60s | ~3,000 | ~7 MB |
| 30s | ~6,000 | ~15 MB |
| 10s | ~17,500 | ~44 MB |
| 1s | ~173,000 | ~430 MB |

The connection cumulative entities contribute a constant ~96 rows/day
regardless of `TelePeriod`. The hydrolysis runtime counters scale
with `TelePeriod` only during active hydrolysis. `controller_time`
contributes a constant ~288 rows/day. Most of the variance above
comes from the runtime counters.

### How to reduce churn further

For most users the defaults are fine. If you run an aggressive
`TelePeriod` (≤10s) and want to cut the per-tick runtime-counter
rows, add a recorder exclude block. The hourly long-term statistics
are stored separately and remain available for trend graphs even when
raw history is excluded.

```yaml
recorder:
  exclude:
    entities:
      # Hydrolysis runtime counters — NeoPool-persistent. Excluding
      # them from raw history keeps the hourly long-term statistics,
      # which are stored separately and remain available for trend
      # graphs.
      - sensor.neopool_hydrolysis_runtime_total
      - sensor.neopool_hydrolysis_runtime_part
      - sensor.neopool_hydrolysis_runtime_pol1
      - sensor.neopool_hydrolysis_runtime_pol2
      - sensor.neopool_hydrolysis_polarity_changes
```

The connection diagnostics no longer need a `recorder.exclude` entry
— their hourly throttling already caps their volume.

Note: entity IDs in the example assume the default device name
`NeoPool`. Migrated installs use the `neopool_mqtt_*` prefix instead —
see [Lovelace Dashboards](#lovelace-dashboards) for the same naming
caveat.

For broader recorder tuning options (purge interval, commit interval,
etc.) see the [Home Assistant recorder documentation][recorder-docs].

[recorder-docs]: <https://www.home-assistant.io/integrations/recorder/>

## Troubleshooting

### Enable Debug Logging

Add this to your `configuration.yaml`:

```yaml
logger:
  default: warning
  logs:
    custom_components.sugar_valley_neopool: debug
```

After adding this configuration, restart Home Assistant for the changes to
take effect.

### Getting FULL Debug Logs

When reporting issues, it's essential to provide **complete** debug logs.
Follow these steps to capture a full debug log:

#### Step 1: Enable Debug Logging (if not already done)

Add the logger configuration shown above to your `configuration.yaml` and
restart Home Assistant.

#### Step 2: Clear Existing Logs

Before reproducing the issue, clear your log file to make it easier to find
relevant entries:

1. Go to **Settings** > **System** > **Logs**
1. Click **Clear** (top-right) to clear the current logs

#### Step 3: Reproduce the Issue

Perform the exact steps that cause the problem. For example:

- If entities go unavailable, wait for it to happen
- If a command fails, execute the command
- If setup fails, try adding/reconfiguring the integration

#### Step 4: Download the Full Log File

**Option A: From the Home Assistant UI**

1. Go to **Settings** > **System** > **Logs**
1. Click **Download full log** (top-right, download icon)
1. Save the `home-assistant.log` file

**Option B: From the File System**

The log file is located at:

- **Home Assistant OS/Supervised**: `/config/home-assistant.log`
- **Docker**: Inside your config volume, e.g., `/path/to/config/home-assistant.log`
- **Core**: In your config directory, typically `~/.homeassistant/home-assistant.log`

#### Step 5: Filter for Relevant Entries (Optional)

To extract only NeoPool-related entries, use these commands:

```bash
# Linux/macOS
grep "sugar_valley_neopool" home-assistant.log > neopool-debug.log

# Windows PowerShell
Select-String -Path home-assistant.log `
  -Pattern "sugar_valley_neopool" | Out-File neopool-debug.log
```

#### What the Debug Log Contains

With debug logging enabled, you'll see:

- **MQTT subscriptions**: Topics being subscribed to
- **MQTT messages**: Received sensor data and LWT status
- **Entity updates**: State changes and value transformations
- **Commands**: Outgoing MQTT commands
- **Migration**: Entity migration process details
- **Errors**: Detailed error messages with stack traces

**Example debug log entries:**

```text
DEBUG [custom_components.sugar_valley_neopool.sensor]
  Sensor water_temperature subscribed to tele/SmartPool/SENSOR

DEBUG [custom_components.sugar_valley_neopool.entity]
  Received MQTT message on tele/SmartPool/SENSOR

DEBUG [custom_components.sugar_valley_neopool.sensor]
  Sensor water_temperature updated: 28.5
```

### Temporary Debug Logging (Without Restart)

You can enable debug logging temporarily without restarting Home Assistant:

1. Go to **Developer Tools** > **Services**
1. Select service `logger.set_level`
1. Enter this YAML:

   ```yaml
   custom_components.sugar_valley_neopool: debug
   ```

1. Click **Call Service**

> **Note**: This method only enables debug logging until the next Home
> Assistant restart. For persistent debug logging, use the `configuration.yaml`
> method.

### Include MQTT Debug Logs (Advanced)

For MQTT-related issues, you may also need MQTT debug logs:

```yaml
logger:
  default: warning
  logs:
    custom_components.sugar_valley_neopool: debug
    homeassistant.components.mqtt: debug
```

> **Warning**: MQTT debug logging can be very verbose. Only enable it when
> specifically troubleshooting MQTT connectivity issues, and disable it
> afterward.

### View and Download Diagnostics

1. Go to **Settings** > **Devices & Services** > **Sugar Valley NeoPool**
1. Click the **three-dot menu** (⋮) on the integration card
1. Select **Download diagnostics**

The diagnostic file contains sanitized device information and configuration.
Sensitive data like NodeID and MQTT topics are automatically redacted.

### Common Issues

1. **Entities show as unavailable**

   - Check that your Tasmota device is online and publishing to MQTT
   - Verify the MQTT topic matches your configuration
   - Check the LWT topic shows "Online"

1. **Commands not working**

   - Ensure the Tasmota device has write access to NeoPool
   - Check MQTT broker permissions

### Reporting Issues

When [opening an issue][issues], please include:

1. **Diagnostic file**: Download from Settings > Devices & Services >
   Sugar Valley NeoPool > three-dot menu (⋮) > Download diagnostics
1. **Home Assistant version** (Settings > About)
1. **Integration version** (Settings > Devices & Services > Sugar Valley
   NeoPool)
1. **Full debug logs**: Follow the [Getting FULL Debug Logs](#getting-full-debug-logs)
   section above
1. **Steps to reproduce** the issue with exact actions taken

## Development

This project uses a comprehensive test suite:

```bash
# Install development dependencies
uv sync --all-extras --dev

# Run tests with coverage
uv run pytest tests/ --cov=custom_components/sugar_valley_neopool \
  --cov-report=term-missing -v

# Run linting
ruff format .
ruff check . --fix

# Run type checking
mypy custom_components/sugar_valley_neopool --ignore-missing-imports
```

**CI/CD Workflows:**

- **Tests**: Runs pytest with coverage on every push/PR to main
- **Validate**: Runs hassfest and HACS validation
- **Release**: Automatically creates ZIP on GitHub release publish with
  version validation

<!-- BEGIN SHARED:repo-sync:contributing -->
<!-- Synced by repo-sync on 2027-01-01 -->

## Contributing

Contributions are welcome! Please follow these steps:

1. Fork the repository
1. Create a feature branch (`git checkout -b feature/my-feature`)
1. Make your changes
1. Run linting: `pre-commit run --all-files`
1. Commit your changes (`git commit -m "feat: add my feature"`)
1. Push to your branch (`git push origin feature/my-feature`)
1. Open a Pull Request

Please ensure all CI checks pass before requesting a review.

See [CONTRIBUTING.md](CONTRIBUTING.md) for the development environment (devcontainer, tests, live
Home Assistant instance) and the Windows caveats.

<!-- END SHARED:repo-sync:contributing -->

## AI-assisted development

This integration is built by Alessandro ([@alexdelprete][repo-owner]) &
Claude — a human and an LLM working together. Architecture decisions, design
trade-offs, the NeoPool/Tasmota domain grounding (Modbus register quirks,
firmware behaviour, what each entity should actually represent), and the
"what should this actually do?" calls are mine. A large share of the typing,
refactors, test scaffolding, and tedious MQTT/entity-registry plumbing was
done by [Claude Code][claude-code].

Every line is reviewed and tested — CI runs `ruff` lint + a 97%+ coverage
test suite + HACS/hassfest validation on every push, and releases are
version-gated. This note is here because transparency about how software is
made matters more than pretending otherwise.

## Coffee

_If you like this integration, I'll gladly accept some quality coffee,
but please don't feel obliged._ :)

[![BuyMeCoffee][buymecoffee-button]][buymecoffee]

<!-- BEGIN SHARED:repo-sync:license -->
<!-- Synced by repo-sync on 2027-01-01 -->

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

<!-- END SHARED:repo-sync:license -->

## Acknowledgments

- [Tasmota](https://tasmota.github.io/) for the excellent NeoPool support
- [Home Assistant](https://www.home-assistant.io/) community
- [ha-sinapsi-alfa](https://github.com/alexdelprete/ha-sinapsi-alfa) for the
  integration template

---

[buymecoffee]: https://www.buymeacoffee.com/alexdelprete
[buymecoffee-button]: https://img.buymeacoffee.com/button-api/?text=Buy%20me%20a%20coffee&emoji=%E2%98%95&slug=alexdelprete&button_colour=FFDD00&font_colour=000000&font_family=Lato&outline_colour=000000&coffee_colour=ffffff
[issues]: https://github.com/alexdelprete/ha-sugar-valley-neopool/issues
[forum]: https://community.home-assistant.io/t/sugar-valley-neopool-home-assistant-integration/1012365
[repo-owner]: https://github.com/alexdelprete
[claude-code]: https://claude.com/claude-code
