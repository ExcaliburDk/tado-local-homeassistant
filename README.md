# Tado Local - Home Assistant Integration

![Tado Local](https://img.shields.io/badge/Tado-Local_Control-blue.svg)
![Home Assistant](https://img.shields.io/badge/Home%20Assistant-Compatible-green.svg)
![IoT Class](https://img.shields.io/badge/IoT_Class-Local_Push-orange.svg)
![Latest Version](https://img.shields.io/badge/Version-v1.8.0-brightgreen.svg)
![License](https://img.shields.io/badge/License-GPL--3.0-blue.svg)

## 🚀 Introduction
This custom integration for **Home Assistant** interfaces completely locally with your Tado devices via the **TadoLocal** bridge server ([ExcaliburDk/tado-local-server](https://github.com/ExcaliburDk/tado-local-server), e.g., running on QNAP NAS, Docker, or Raspberry Pi).

Unlike the standard Tado cloud integration, **this component does not depend on Tado Cloud for routine heating operations**. It communicates directly with your local bridge via HomeKit and REST + Server-Sent Events (SSE) for instant local push updates, offline resilience, adaptive comfort, energy analytics, and full protection against Tado Cloud API rate limits.

---

## ✨ Key Features

- **100% Local Push Control & Zeroconf Discovery**:
  - Instant Server-Sent Events (SSE) push stream updates climate, device, energy, and skill states immediately.
  - Automatic network discovery (`_http._tcp.local.` `tado-local*`).
- **Rich Climate Control (`hvac_action` & Control Source)**:
  - `HEAT` (`5.0 °C`–`30.0 °C` respecting per-zone limits), `AUTO` (resumes Local Schedule or Tado Schedule without unnecessary Cloud calls), and `OFF` (frost protection).
  - Live `hvac_action` (`heating / idle / cooling / off`), valve opening `%`, and control-source attributes.
- **Home Health Score, Energy & Hygrothermal Sensors**:
  - Hub sensors: **Home Health Score (`0–100`)**, **Active Insights**, **Active Heat Demand (`W`)**, **Total Energy Today (`kWh` + cost / `m³` / meter calibration factor)**, **Action Guard Suppressed Writes**, and **Cloud Quota & Safe Syncs/Day**.
  - Per-zone sensors: **VTT Mould Growth Index (`0–6`)**, **Hours Since Last Aired**, **Zone Energy Today (`kWh` + active Watts)**, **Dew Point**, **Mold Risk** (`indoor/outdoor AH`, `wall_surface_temp`, `operative_temp`), **Estimated & Cloud Valve Opening (%)**, **Heating Today / 7 Days**, **Learned Heating Rate (`°C/h`)**, **Control Source**, and **Active Override**.
- **Full Automation Controls (Switches, Binary Sensors, Selects, Numbers, Buttons & Services)**:
  - Binary sensors for **Heating / Cooling Active**, **Open Window**, **Airing Overdue**, **Ventilation Advisable**, **Mold Risk Warning**, **Boost / Override Active**, **Valve Exercise Active**, **Cloud Quota Throttled**, **Thermostat Offline**, and **Low Battery**.
  - Switches for **Away / Holiday / Guest Mode**, global & per-zone **Operative Temperature ($T_{\text{op}}$) Comfort Boost**, **Optimal Stop (Coast-in)**, **Dedicated Away Schedule**, **Guest Exempt**, **Child Lock**, **Cloud Auto-Throttle & Night Economy**, **Optional External Window / Temp Calibration**, and **All 5 Skills**.
  - Selects for **Room Presence** (`Follow Home/Away`, `Always Occupied`, `Empty Setback`) and **Smart Valve Control Mode** (`Offset Sync` vs. `Local Valve Target`).
  - Buttons for **Identify (Blink Display)**, **Boost (30m) / Resume Schedule**, **Flush Valve (Summer Flush)**, **Mark Freshly Aired**, **Resume Heating (Cancel Window)**, and **Sync Cloud and Batteries**.

---

## 📋 Changelog

### v1.8.0 *(Requires `tado-local-server` v2.5.0+)*
- 🍃 **Dynamic VTT Mould Index & Operative Temperature ($T_{\text{op}}$) Comfort Boost**:
  - Added per-room **VTT Mould Index** diagnostic sensor (`0.0–6.0` with `vtt_risk`, `vtt_dry_hours`, `operative_temp`, `operative_boost_c`) and enriched `Mold Risk` attributes.
  - Added global **Operative Temperature Comfort Boost** switch and per-room **Operative Cold-Wall Boost** switch.
- 🔋 **Energy Estimator, Active Watts & Meter Auto-Calibration**:
  - Added Hub **Active Heat Demand (`W`)**, **Total Energy Today (`kWh`)** (with cost, 7d, `m³`, and calibration factor), and per-room **Energy Today (`kWh`)** sensors.
  - Added `tado_local.configure_energy` and `tado_local.record_meter_reading` services.
- 🌬️ **Ventilation / Air-Exchange Tracker ("Sidst udluftet")**:
  - Added per-room **Hours Since Last Aired** sensor, **Airing Overdue** (`problem`) binary sensor, **Mark Freshly Aired** button, and `tado_local.mark_room_aired` service.

### v1.7.0 *(Requires `tado-local-server` v2.4.0+)*
- ❤️ **Home Health Score & Actionable Insights**:
  - Added Hub **Home Health Score (`0–100`)**, **Active Insights**, and **Action Guard Suppressed Writes** sensors.
- 🏡 **Dedicated Away Schedule, Room Presence & Guest Mode**:
  - Added **Guest Mode** switch (`tado_local.set_guest_mode`), per-room **Guest Exempt** and **Dedicated Away Schedule** switches, and **Room Presence** select (`follow_home / occupied / unoccupied` + `tado_local.set_zone_presence`).
- 🎛️ **Optimal Stop & Valve Target Mode**:
  - Added **Optimal Stop (Coast-in)** switch and **Smart Valve Control Mode** select (`offset` vs. `valve_target`).

### v1.6.0
- 🌦️ **Weather-Compensated Early Start & Presence-Aware Overrides**:
  - Extended `tado_local.boost_zone` with optional `presence_aware` flag (auto-clears holds when switching Home ↔ Away).
- 🔌 **Optional External Sensors (Opt-in, disabled by default)**:
  - Added optional per-zone **External Window Sensor** and **External Temp Calibration** configuration switches (`entity_registry_enabled_default = false`).
  - Added services `tado_local.configure_external_sensors`, `tado_local.report_external_window`, and `tado_local.report_external_temperature`.

### v1.5.0
- 📋 **Named Schedule Profiles**:
  - Added **Active Schedule Profile** diagnostic sensor and `tado_local.apply_schedule_profile` service to switch whole-house schedule presets via automations.
- 🍃 **Smart Air Comfort v2 (Cold Wall & Ventilation Advice)**:
  - Added per-room **Ventilation Advisable** binary sensor (compares indoor vs outdoor absolute humidity in g/m³).
  - Enriched **Mold Risk** attributes with `indoor_ah_g_m3`, `outdoor_ah_g_m3`, `ah_delta_g_m3`, `wall_surface_temp`, `wall_surface_humidity`, and `wall_condensation_risk`.
  - Added `tado_local.set_outdoor_weather` service to push outdoor sensors or trigger Open-Meteo refreshes.
- 🛡️ **Cloud Quota Auto-Throttle & Reset Learning**:
  - Added **Cloud Auto-Throttle Protection** switch, **Cloud Quota Throttled** binary sensor, and `learned_reset_time_utc` attribute on Cloud Safe Max Syncs.
  - Extended `tado_local.set_cloud_sync` with `auto_throttle_enabled`, `throttle_reserve`, and `pause_when_throttled`.

### v1.4.1
- 🏷️ Synced `hacs.json` and `manifest.json` version metadata for HACS discovery.

### v1.4.0
- 🚀 **Boost, Timed Overrides & Resume Schedule**:
  - Added **Boost All (25°C / 30m)**, **Cancel All Overrides**, and per-room **Boost (30m)** / **Resume Schedule** buttons.
  - Added per-room **Manual Override** diagnostic sensor and **Override Active** binary sensor.
  - Added services `tado_local.boost_zone` and `tado_local.cancel_override`.
- 🛡️ **Temperature Limits & Child Lock**:
  - Added per-zone **Min Temp Limit** and **Max Temp Limit** (`number`, 5.0–30.0 °C) and **Child Lock** (`switch`).
  - Added service `tado_local.set_zone_limits`.
- ✈️ **Holiday Mode & Cloud Night Economy Window**:
  - Added global **Holiday Mode** switch (`tado_local.set_holiday_mode` service) and **Night Economy Window** switch (`tado_local.set_cloud_sync` extended).
- 📊 **Heating Stats, Mold Risk & Offline Recovery**:
  - Added **Heating Today** / **Heating (7 Days)** duration sensors, **Mold Risk Warning** binary sensor, and **Offline (Auto-Recovery)** diagnostic binary sensor.

### v1.3.0
- 🏠 **Control Source Visibility (`Local Server` vs `Tado Server`)**:
  - Added per-zone **Control Source** (`Local Server` / `Tado Server`) and **Local Schedule Blocks** diagnostic sensors.
  - Added `control_source`, `local_schedule_enabled`, and `local_schedule_blocks` attributes to Climate entities.
  - Setting Climate HVAC mode to `AUTO` on a zone with Local Schedule enabled now resumes the local schedule immediately without spending a Tado Cloud API call.
- ☁️ **Configurable Tado Cloud Sync & Quota Budget**:
  - Added **Cloud Sync Interval** (`number`, 5–1440 min), **Cloud Auto Sync** (`switch`), and **Cloud Sync Device List** (`switch`) entities on the Tado Bridge device.
  - Added **Cloud Safe Max Syncs/Day** and **Cloud Planned Calls/Day** diagnostic sensors reflecting your Tado quota and connected equipment.
  - Added `tado_local.set_cloud_sync` service for automations.
- ⏱️ **Adaptive Early Start Max Preheat Lead Time**:
  - Added per-zone **Max Preheat Lead Time** (`number`, 10–360 min) configuration entity.

### v1.2.1
- 🔧 **Valve Opening Percentage Sensors (`0–100%`)**:
  - Added **Valve Opening (Estimated)** (`%`) – real-time local estimate computed from active heating state, temperature deficit, and flush activity (`0%` closed → `100%` fully open).
  - Added **Valve Opening (Cloud)** (`%`) – actual Tado `heatingPower.percentage` updated on every Cloud sync.

### v1.2.0
- 🚿 **Valve Exercise (Summer Flush)**:
  - Added **Flush All Valves** and **Stop Valve Flush** buttons on the Tado Bridge device.
  - Added per-room **Flush Valve** buttons (`TadoZoneValveFlushButton`), **Valve Exercise Active** binary sensor, and **Valve Inactivity** (days) diagnostic sensor.
- 🚶 **Local Away Mode & Skills Switches**:
  - Added **Away Mode** switch (`switch.*_away_mode`), per-zone **Local Schedule** switches, and global Skill toggle switches (`open_window`, `early_start`, `valve_exercise`, `air_comfort`, `care_protect`).
- 🪟 **Resume Heating from Window Pause**:
  - Added per-room **Resume Heating (Cancel Window)** button (`TadoZoneResumeHeatingButton`).
- 🍃 **Air Comfort & Early Start Sensors**:
  - Added per-room **Dew Point**, **Mold Risk**, and **Learned Heating Rate (°C/h)** sensors.
- ⚡ **Instant SSE Updates & New Services**:
  - Real-time SSE handling for `skill_away_mode`, `skill_valve_exercise`, and `skill_open_window`.
  - Added services: `tado_local.run_valve_exercise`, `tado_local.cancel_valve_exercise`, and `tado_local.set_away_mode`.

### v1.1.6
- ✨ **Identify (Blink Display)**: Added `TadoIdentifyButton` entity for all radiator thermostats (`button.tado_<room>_<serial>_identify`). Pressing it physically blinks the LED display on the valve via HomeKit identify routine.
- 🌐 Added localized naming strings and icons for identify entities.

### v1.1.5
- 🔥 **Native `hvac_action`**: Climate entities now report real-time heating state (`HEATING` when `cur_heating` is true, `IDLE` when target temp reached, `OFF` when heating is disabled), giving accurate orange flame status in Lovelace cards.

### v1.1.4
- 🏷️ **Thermostat Device Naming**: Thermostats are now named `Tado <Room> (<Serial>)` instead of just serial numbers.
- 🏠 **Suggested Areas**: Automatically assigns Home Assistant Area matching the Tado room name upon discovery.
- 🔋 **Battery Low Attribute**: Added `battery_low` boolean attribute directly to climate entities for easy dashboard badges.
- 🔄 **Cloud & Battery Sync Button**: Added `Sync Cloud and Batteries` button entity calling `POST /refresh/cloud`.

### v1.1.3
- 🛡️ **Session Leak Fix**: Switched to Home Assistant's managed `async_get_clientsession(hass)` to resolve `aiohttp.ClientSession` warnings and leaks (Issue #11).
- ❄️ **Lower Min Temperature**: Reduced minimum target temperature from 7.0 °C to 5.0 °C.
- ⏱️ **Extended Window Timeout**: Expanded window open timeout configuration range up to 480 minutes (8 hours) (Issue #10).
- 📅 **Persistent Smart Schedule**: Fixed `AUTO` mode resume by sending `heating_enabled=true&persistant=true` (Issue #1).
- 📜 **License**: Added GPL-3.0 license to comply with upstream repository (Issue #9).

---

## 🛠️ Prerequisites

You must have the **TadoLocal** server running on your local network (e.g. running as a Docker container on QNAP NAS, Synology, Unraid, or Linux):
- GitHub Repository: [ExcaliburDk/tado-local-server](https://github.com/ExcaliburDk/tado-local-server) (`v2.5.0+` recommended for `v1.8.0`)
- Default API Port: `4407` (or `4408` if mapped).

---

## 📦 Installation

### Option 1: Via HACS (Recommended)
1. In Home Assistant, open **HACS** → **Integrations**.
2. Click the three dots in the top right corner → **Custom repositories**.
3. Enter Repository URL: `https://github.com/ExcaliburDk/tado-local-homeassistant` and Category: **Integration**.
4. Click **Add**, find **Tado Local** in the list, and click **Download**.
5. Restart Home Assistant.
6. Go to **Settings** → **Devices & Services** → **Add Integration** → search for **Tado Local**.
7. Enter your TadoLocal Server IP (e.g. `10.0.0.181`) and Port (`4407` or `4408`).

### Option 2: Manual Installation
1. Download the latest release from the [Releases](https://github.com/ExcaliburDk/tado-local-homeassistant/releases) page.
2. Copy the `custom_components/tado_local` folder into your Home Assistant `<config>/custom_components/` directory.
3. Restart Home Assistant.
4. Add the integration via **Settings** → **Devices & Services**.

---

## ☕ Credits & Attribution
- Based on upstream work by [array81/tado-local](https://github.com/array81/tado-local) and [ampscm/TadoLocal](https://github.com/ampscm/TadoLocal).
- Maintained and extended by [@ExcaliburDk](https://github.com/ExcaliburDk).

## 📜 License
This project is licensed under the **GNU General Public License v3.0 (GPL-3.0)**.
