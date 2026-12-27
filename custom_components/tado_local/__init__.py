import asyncio
import logging
import json
import async_timeout
from datetime import timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import (
    DataUpdateCoordinator,
    UpdateFailed,
)
from homeassistant.components.persistent_notification import async_create
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .services import async_setup_services, async_unload_services
from .const import DOMAIN, CONF_IP_ADDRESS, CONF_PORT, CONF_UPDATE_INTERVAL, PLATFORMS

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Configura l'integrazione da una config entry."""

    # Legge dai dati iniziali o dalle opzioni modificate
    config = entry.options if entry.options else entry.data

    ip = config.get(CONF_IP_ADDRESS, entry.data.get(CONF_IP_ADDRESS))
    port = config.get(CONF_PORT, entry.data.get(CONF_PORT))
    interval = config.get(CONF_UPDATE_INTERVAL, entry.data.get(CONF_UPDATE_INTERVAL))

    base_url = f"http://{ip}:{port}"
    session = async_get_clientsession(hass)

    async def async_get_data():
        """Polling di backup: scarica dati completi (Zone + Device)."""
        try:
            async with async_timeout.timeout(15):
                # Zone
                async with session.get(f"{base_url}/zones") as resp_zones:
                    if resp_zones.status != 200:
                        raise UpdateFailed(f"Errore API Zones: {resp_zones.status}")
                    zones_json = await resp_zones.json()

                # Device
                async with session.get(f"{base_url}/devices") as resp_devices:
                    if resp_devices.status != 200:
                        raise UpdateFailed(f"Errore API Devices: {resp_devices.status}")
                    devices_json = await resp_devices.json()

                # Server status
                async with session.get(f"{base_url}/status") as resp_status:
                    if resp_status.status != 200:
                        raise UpdateFailed(f"Errore API Status: {resp_status.status}")
                    status_info = await resp_status.json()

                    cloud_api = status_info.get("cloud_api", None)
                    if cloud_api:
                        if cloud_api.get("enabled", False):
                            if not cloud_api.get("authenticated", False):
                                if cloud_api.get("authentication_required", False):
                                    _LOGGER.info(
                                        f"Cloud needs authentication: {cloud_api.get('message', '')}"
                                    )
                                    if cloud_api.get("user_code"):
                                        async_create(
                                            hass,
                                            f"{cloud_api.get('message', '')}\nUsercode: {cloud_api.get('user_code')}, Expires in: {cloud_api.get('auth_expires_in')} seconds.",
                                            title="Tado Local: Cloud Authentication Required",
                                            notification_id="tado_local_cloud_auth",
                                        )
                                    else:
                                        async_create(
                                            hass,
                                            "Look in TadoLocal Server log for details.",
                                            title="Tado Local: Cloud Authentication Required",
                                            notification_id="tado_local_cloud_auth",
                                        )

                zones_list = (
                    zones_json.get("zones", zones_json)
                    if isinstance(zones_json, dict)
                    else zones_json
                )
                devices_list = (
                    devices_json.get("devices", devices_json)
                    if isinstance(devices_json, dict)
                    else devices_json
                )
                away_mode = (
                    zones_json.get("away_mode")
                    if isinstance(zones_json, dict)
                    else None
                )
                holiday_mode = (
                    zones_json.get("holiday_mode")
                    if isinstance(zones_json, dict)
                    else None
                )
                active_schedule_profile = (
                    zones_json.get("active_schedule_profile")
                    if isinstance(zones_json, dict)
                    else None
                )
                outdoor_weather = (
                    zones_json.get("outdoor_weather")
                    if isinstance(zones_json, dict)
                    else None
                )
                guest_mode = (
                    zones_json.get("guest_mode")
                    if isinstance(zones_json, dict)
                    else None
                )
                insights_data = (
                    zones_json.get("insights")
                    if isinstance(zones_json, dict)
                    else None
                )
                energy_summary = (
                    zones_json.get("energy_summary")
                    if isinstance(zones_json, dict)
                    else None
                )

                # Optional Skills & Cloud Sync API endpoints (graceful fallback on older server builds)
                skills_data = {}
                air_comfort = {}
                cloud_sync = {}
                try:
                    async with session.get(f"{base_url}/api/skills") as resp_skills:
                        if resp_skills.status == 200:
                            s_json = await resp_skills.json()
                            if isinstance(s_json, dict):
                                skills_data = s_json.get("skills", {})
                except Exception:
                    pass

                try:
                    async with session.get(f"{base_url}/api/skills/air_comfort") as resp_comfort:
                        if resp_comfort.status == 200:
                            c_json = await resp_comfort.json()
                            if isinstance(c_json, dict):
                                air_comfort = c_json.get("air_comfort", {})
                except Exception:
                    pass

                try:
                    async with session.get(f"{base_url}/api/cloud/sync") as resp_cloud_sync:
                        if resp_cloud_sync.status == 200:
                            cs_json = await resp_cloud_sync.json()
                            if isinstance(cs_json, dict):
                                cloud_sync = cs_json
                except Exception:
                    pass

                if not insights_data:
                    try:
                        async with session.get(f"{base_url}/api/insights") as resp_ins:
                            if resp_ins.status == 200:
                                ins_json = await resp_ins.json()
                                if isinstance(ins_json, dict):
                                    insights_data = ins_json
                    except Exception:
                        pass

                return {
                    "zones": zones_list,
                    "devices": devices_list,
                    "status": status_info,
                    "skills": skills_data,
                    "air_comfort": air_comfort,
                    "away_mode": away_mode,
                    "holiday_mode": holiday_mode,
                    "guest_mode": guest_mode,
                    "insights": insights_data,
                    "active_schedule_profile": active_schedule_profile,
                    "outdoor_weather": outdoor_weather,
                    "cloud_sync": cloud_sync,
                    "energy_summary": energy_summary,
                }

        except Exception as err:
            raise UpdateFailed(f"Errore di connessione: {err}")

    coordinator = DataUpdateCoordinator(
        hass,
        _LOGGER,
        name="tado_local_data",
        update_method=async_get_data,
        update_interval=timedelta(seconds=interval),
    )

    await coordinator.async_config_entry_first_refresh()

    hass.data.setdefault(DOMAIN, {})
    hass.data[DOMAIN][entry.entry_id] = {
        "coordinator": coordinator,
        "base_url": base_url,
    }

    # Avviamo il background task per gli eventi SSE (Push)
    entry.async_create_background_task(
        hass,
        sse_listener(hass, coordinator, base_url),
        "tado_local_sse_listener",
    )

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    # Listener per ricaricare se le opzioni cambiano
    entry.async_on_unload(entry.add_update_listener(update_listener))

    await async_setup_services(hass, coordinator, base_url)

    return True


async def update_listener(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Ricarica l'integrazione quando le opzioni cambiano."""
    await hass.config_entries.async_reload(entry.entry_id)


async def sse_listener(
    hass: HomeAssistant, coordinator: DataUpdateCoordinator, base_url: str
):
    """Ascolta lo stream SSE con retry e sessione condivisa."""
    url = f"{base_url}/events"
    session = async_get_clientsession(hass)
    while True:
        try:
            async with session.get(url, timeout=None) as response:
                if response.status == 200:
                    async for line in response.content:
                        line_str = line.decode("utf-8").strip()
                        if line_str.startswith("data:"):
                            json_str = line_str[5:].strip()
                            try:
                                event_data = json.loads(json_str)
                                handle_event(coordinator, event_data)
                            except json.JSONDecodeError:
                                pass
                else:
                    _LOGGER.warning("SSE connection returned status %s, retrying in 10s", response.status)
        except asyncio.CancelledError:
            break
        except Exception as ex:
            _LOGGER.debug("SSE connection error: %s, retrying in 10s", ex)
        await asyncio.sleep(10)


def handle_event(coordinator: DataUpdateCoordinator, event: dict) -> None:
    """Aggiorna i dati locali."""
    event_type = event.get("type")
    current_data = coordinator.data
    if not current_data:
        return
    zones_list = current_data.get("zones", [])
    devices_list = current_data.get("devices", [])
    status_info = current_data.get("status", None)
    skills_data = current_data.get("skills", {})
    air_comfort = current_data.get("air_comfort", {})
    away_mode = current_data.get("away_mode", None)
    holiday_mode = current_data.get("holiday_mode", None)
    guest_mode = current_data.get("guest_mode", None)
    insights_data = current_data.get("insights", None)
    active_schedule_profile = current_data.get("active_schedule_profile", None)
    outdoor_weather = current_data.get("outdoor_weather", None)
    cloud_sync = current_data.get("cloud_sync", {})
    energy_summary = current_data.get("energy_summary", None)
    updated = False

    if event_type == "zone":
        zone_id = event.get("zone_id")
        new_state = event.get("state")
        if zone_id and new_state:
            for zone in zones_list:
                zid = zone.get("zone_id") or zone.get("id")
                if zid == zone_id:
                    zone["state"] = new_state
                    updated = True
                    break

    elif event_type == "device":
        device_id = event.get("device_id")
        new_state = event.get("state")
        if device_id and new_state:
            for device in devices_list:
                did = device.get("device_id") or device.get("id")
                if did == device_id:
                    device["state"] = new_state
                    updated = True
                    break

    elif event_type == "skill_away_mode":
        is_away = bool(event.get("is_away", False))
        away_temp = event.get("away_temp")
        if not isinstance(away_mode, dict):
            away_mode = {}
        away_mode["is_away"] = is_away
        if away_temp is not None:
            away_mode["away_temp"] = away_temp
        if isinstance(skills_data, dict) and isinstance(skills_data.get("away_mode"), dict):
            skills_data["away_mode"].setdefault("config", {})["is_away"] = is_away
        updated = True

    elif event_type == "skill_valve_exercise":
        zone_id = event.get("zone_id")
        status_val = event.get("status")
        is_ex = status_val == "started"
        for zone in zones_list:
            zid = zone.get("zone_id") or zone.get("id")
            if zid == zone_id:
                zone["valve_exercise_active"] = is_ex
                if isinstance(zone.get("valve_exercise"), dict):
                    zone["valve_exercise"]["is_exercising"] = is_ex
                    if status_val == "completed":
                        zone["valve_exercise"]["days_inactive"] = 0
                        zone["valve_exercise"]["needs_exercise"] = False
                        zone["valve_exercise"]["exercise_count"] = (
                            zone["valve_exercise"].get("exercise_count", 0) + 1
                        )
                updated = True
                break

    elif event_type == "skill_open_window":
        zone_id = event.get("zone_id")
        status_val = event.get("status")
        is_open = status_val == "opened"
        for zone in zones_list:
            zid = zone.get("zone_id") or zone.get("id")
            if zid == zone_id:
                zone["open_window_active"] = is_open
                updated = True
                break

    elif event_type == "skill_guest_mode":
        if not isinstance(guest_mode, dict):
            guest_mode = {}
        guest_mode["enabled"] = bool(event.get("enabled", False))
        updated = True

    if updated:
        coordinator.async_set_updated_data(
            {
                "zones": zones_list,
                "devices": devices_list,
                "status": status_info,
                "skills": skills_data,
                "air_comfort": air_comfort,
                "away_mode": away_mode,
                "holiday_mode": holiday_mode,
                "guest_mode": guest_mode,
                "insights": insights_data,
                "active_schedule_profile": active_schedule_profile,
                "outdoor_weather": outdoor_weather,
                "cloud_sync": cloud_sync,
                "energy_summary": energy_summary,
            }
        )


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Scarica una config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        hass.data[DOMAIN].pop(entry.entry_id)
        if not hass.data[DOMAIN]:
            await async_unload_services(hass)
    return unload_ok
