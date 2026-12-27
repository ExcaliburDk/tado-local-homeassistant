"""Services for Tado Local."""
from __future__ import annotations
import logging
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)


async def async_setup_services(
    hass: HomeAssistant, coordinator: DataUpdateCoordinator, base_url: str
) -> None:
    """Set up the services for Tado Local."""
    session = async_get_clientsession(hass)

    async def _async_send_all_zones_update(heating_enabled: bool, persistent: bool):
        url = f"{base_url}/zones/set"
        params = {
            "heating_enabled": "true" if heating_enabled else "false",
            "persistant": "true" if persistent else "false",
        }
        try:
            async with session.post(url, params=params) as response:
                if response.status != 200:
                    _LOGGER.error("Errore update Tado: %s", await response.text())
        except Exception as err:
            _LOGGER.error("Errore connessione update: %s", err)

    async def handle_resume_schedules(call: ServiceCall) -> None:
        """Service to resume all schedules."""
        persistent = call.data.get("persistent", False)
        _LOGGER.debug("Service call: resume_all_schedules(persistent=%s)", persistent)
        await _async_send_all_zones_update(True, persistent)
        await coordinator.async_request_refresh()

    async def handle_turn_off_all(call: ServiceCall) -> None:
        """Service to turn off all zones."""
        persistent = call.data.get("persistent", False)
        _LOGGER.debug("Service call: turn_off_all_zones(persistent=%s)", persistent)
        await _async_send_all_zones_update(False, persistent)
        await coordinator.async_request_refresh()

    async def handle_run_valve_exercise(call: ServiceCall) -> None:
        """Service to trigger summer valve flush across all zones or a single zone."""
        zone_id = call.data.get("zone_id")
        params = {"zone_id": int(zone_id)} if zone_id is not None else None
        url = f"{base_url}/api/skills/valve_exercise/run"
        try:
            async with session.post(url, params=params) as response:
                if response.status != 200:
                    _LOGGER.error("Error running valve exercise: %s", await response.text())
        except Exception as err:
            _LOGGER.error("Connection error running valve exercise: %s", err)
        await coordinator.async_request_refresh()

    async def handle_cancel_valve_exercise(call: ServiceCall) -> None:
        """Service to cancel active valve exercise across all zones or a single zone."""
        zone_id = call.data.get("zone_id")
        params = {"zone_id": int(zone_id)} if zone_id is not None else None
        url = f"{base_url}/api/skills/valve_exercise/cancel"
        try:
            async with session.post(url, params=params) as response:
                if response.status != 200:
                    _LOGGER.error("Error cancelling valve exercise: %s", await response.text())
        except Exception as err:
            _LOGGER.error("Connection error cancelling valve exercise: %s", err)
        await coordinator.async_request_refresh()

    async def handle_set_away_mode(call: ServiceCall) -> None:
        """Service to activate or deactivate local Away Mode."""
        is_away = bool(call.data.get("is_away", False))
        away_temp = call.data.get("away_temp")
        payload = {"is_away": is_away}
        if away_temp is not None:
            payload["away_temp"] = float(away_temp)
        url = f"{base_url}/api/skills/away"
        try:
            async with session.post(url, json=payload) as response:
                if response.status != 200:
                    _LOGGER.error("Error setting away mode: %s", await response.text())
        except Exception as err:
            _LOGGER.error("Connection error setting away mode: %s", err)
        await coordinator.async_request_refresh()

    async def handle_set_cloud_sync(call: ServiceCall) -> None:
        """Service to configure Tado Cloud sync interval, reserve budget, and Night Economy."""
        payload = {}
        for key in ("auto_sync_enabled", "sync_devices_on_dynamic", "clear_calls_reserve", "night_economy_enabled", "auto_throttle_enabled", "pause_when_throttled"):
            if key in call.data:
                payload[key] = bool(call.data[key])
        for key in ("dynamic_interval_minutes", "static_interval_hours", "calls_reserve", "night_interval_minutes", "throttle_reserve"):
            if key in call.data and call.data[key] is not None:
                payload[key] = int(call.data[key])
        for key in ("night_start", "night_end"):
            if key in call.data and call.data[key]:
                payload[key] = str(call.data[key])
        url = f"{base_url}/api/cloud/sync"
        try:
            async with session.post(url, json=payload) as response:
                if response.status != 200:
                    _LOGGER.error("Error updating cloud sync settings: %s", await response.text())
        except Exception as err:
            _LOGGER.error("Connection error updating cloud sync settings: %s", err)
        await coordinator.async_request_refresh()

    async def handle_boost_zone(call: ServiceCall) -> None:
        """Service to boost or apply timed / until-next-block override to one or all zones."""
        zone_id = call.data.get("zone_id")
        payload = {
            "temperature": float(call.data.get("temperature", 25.0)),
            "until_next_block": bool(call.data.get("until_next_block", False)),
        }
        if call.data.get("duration_minutes") is not None:
            payload["duration_minutes"] = int(call.data["duration_minutes"])
        if "presence_aware" in call.data:
            payload["presence_aware"] = bool(call.data["presence_aware"])
        url = f"{base_url}/zones/{int(zone_id)}/boost" if zone_id is not None else f"{base_url}/zones/boost"
        try:
            async with session.post(url, json=payload) as response:
                if response.status != 200:
                    _LOGGER.error("Error boosting zone(s): %s", await response.text())
        except Exception as err:
            _LOGGER.error("Connection error boosting zone(s): %s", err)
        await coordinator.async_request_refresh()

    async def handle_cancel_override(call: ServiceCall) -> None:
        """Service to cancel active Boost / override for one or all zones."""
        zone_id = call.data.get("zone_id")
        url = (
            f"{base_url}/zones/{int(zone_id)}/override/cancel"
            if zone_id is not None
            else f"{base_url}/zones/override/cancel"
        )
        try:
            async with session.post(url) as response:
                if response.status != 200:
                    _LOGGER.error("Error cancelling override: %s", await response.text())
        except Exception as err:
            _LOGGER.error("Connection error cancelling override: %s", err)
        await coordinator.async_request_refresh()

    async def handle_set_zone_limits(call: ServiceCall) -> None:
        """Service to set per-zone min/max temperature limits and hardware child lock."""
        zone_id = int(call.data["zone_id"])
        payload = {}
        for k in ("min_temp", "max_temp"):
            if k in call.data and call.data[k] is not None:
                payload[k] = float(call.data[k])
        for k in ("clear_min", "clear_max", "child_lock"):
            if k in call.data:
                payload[k] = bool(call.data[k])
        url = f"{base_url}/zones/{zone_id}/limits"
        try:
            async with session.post(url, json=payload) as response:
                if response.status != 200:
                    _LOGGER.error("Error setting limits for zone %s: %s", zone_id, await response.text())
        except Exception as err:
            _LOGGER.error("Connection error setting zone limits: %s", err)
        await coordinator.async_request_refresh()

    async def handle_set_holiday_mode(call: ServiceCall) -> None:
        """Service to enable/disable Holiday Mode with optional return_at timestamp."""
        payload = {"enabled": bool(call.data.get("enabled", False))}
        if call.data.get("holiday_temp") is not None:
            payload["holiday_temp"] = float(call.data["holiday_temp"])
        if call.data.get("return_at"):
            payload["return_at"] = str(call.data["return_at"])
        if call.data.get("preheat_minutes") is not None:
            payload["preheat_minutes"] = int(call.data["preheat_minutes"])
        url = f"{base_url}/api/skills/holiday"
        try:
            async with session.post(url, json=payload) as response:
                if response.status != 200:
                    _LOGGER.error("Error setting holiday mode: %s", await response.text())
        except Exception as err:
            _LOGGER.error("Connection error setting holiday mode: %s", err)
        await coordinator.async_request_refresh()

    async def handle_apply_schedule_profile(call: ServiceCall) -> None:
        """Service to apply a saved named schedule profile across rooms."""
        payload = {"apply_enabled": bool(call.data.get("apply_enabled", True))}
        if call.data.get("profile_id") is not None:
            payload["profile_id"] = int(call.data["profile_id"])
        if call.data.get("profile_name"):
            payload["profile_name"] = str(call.data["profile_name"])
        url = f"{base_url}/api/schedules/profiles/apply"
        try:
            async with session.post(url, json=payload) as response:
                if response.status != 200:
                    _LOGGER.error("Error applying schedule profile: %s", await response.text())
        except Exception as err:
            _LOGGER.error("Connection error applying schedule profile: %s", err)
        await coordinator.async_request_refresh()

    async def handle_set_outdoor_weather(call: ServiceCall) -> None:
        """Service to push outdoor temperature/humidity or weather config to Air Comfort v2."""
        payload = {}
        for k in ("outdoor_temp", "outdoor_humidity", "latitude", "longitude", "wall_insulation_factor", "ventilation_ah_threshold"):
            if k in call.data and call.data[k] is not None:
                payload[k] = float(call.data[k])
        if call.data.get("weather_source"):
            payload["weather_source"] = str(call.data["weather_source"])
        if "fetch_now" in call.data:
            payload["fetch_now"] = bool(call.data["fetch_now"])
        url = f"{base_url}/api/skills/weather"
        try:
            async with session.post(url, json=payload) as response:
                if response.status != 200:
                    _LOGGER.error("Error setting outdoor weather: %s", await response.text())
        except Exception as err:
            _LOGGER.error("Connection error setting outdoor weather: %s", err)
        await coordinator.async_request_refresh()

    hass.services.async_register(
        DOMAIN, "resume_all_schedules", handle_resume_schedules
    )
    hass.services.async_register(
        DOMAIN, "turn_off_all_zones", handle_turn_off_all
    )
    hass.services.async_register(
        DOMAIN, "run_valve_exercise", handle_run_valve_exercise
    )
    hass.services.async_register(
        DOMAIN, "cancel_valve_exercise", handle_cancel_valve_exercise
    )
    hass.services.async_register(
        DOMAIN, "set_away_mode", handle_set_away_mode
    )
    hass.services.async_register(
        DOMAIN, "set_cloud_sync", handle_set_cloud_sync
    )
    hass.services.async_register(
        DOMAIN, "boost_zone", handle_boost_zone
    )
    hass.services.async_register(
        DOMAIN, "cancel_override", handle_cancel_override
    )
    hass.services.async_register(
        DOMAIN, "set_zone_limits", handle_set_zone_limits
    )
    hass.services.async_register(
        DOMAIN, "set_holiday_mode", handle_set_holiday_mode
    )
    hass.services.async_register(
        DOMAIN, "apply_schedule_profile", handle_apply_schedule_profile
    )
    async def handle_configure_external_sensors(call: ServiceCall) -> None:
        """Service to opt in/out external window contacts and room temperature sensors for a zone."""
        zone_id = int(call.data["zone_id"])
        payload = {}
        for k in ("ext_window_enabled", "ext_temp_enabled", "apply_offset_to_cloud"):
            if k in call.data:
                payload[k] = bool(call.data[k])
        for k in ("window_open_delay_s", "window_close_delay_s", "window_max_timeout_m", "temp_cooldown_m"):
            if k in call.data and call.data[k] is not None:
                payload[k] = int(call.data[k])
        if call.data.get("temp_threshold_c") is not None:
            payload["temp_threshold_c"] = float(call.data["temp_threshold_c"])
        for k in ("ext_window_sensor", "ext_temp_sensor", "valve_control_mode"):
            if k in call.data and call.data[k] is not None:
                payload[k] = str(call.data[k])
        url = f"{base_url}/zones/{zone_id}/external/config"
        try:
            async with session.post(url, json=payload) as response:
                if response.status != 200:
                    _LOGGER.error("Error configuring external sensors: %s", await response.text())
        except Exception as err:
            _LOGGER.error("Connection error configuring external sensors: %s", err)
        await coordinator.async_request_refresh()

    async def handle_report_external_window(call: ServiceCall) -> None:
        """Service to forward an opt-in HA window/door contact sensor state to a zone."""
        zone_id = int(call.data["zone_id"])
        payload = {
            "is_open": bool(call.data["is_open"]),
            "skip_delay": bool(call.data.get("skip_delay", False)),
        }
        if call.data.get("sensor_name"):
            payload["sensor_name"] = str(call.data["sensor_name"])
        url = f"{base_url}/zones/{zone_id}/external/window"
        try:
            async with session.post(url, json=payload) as response:
                if response.status != 200:
                    _LOGGER.error("Error reporting external window: %s", await response.text())
        except Exception as err:
            _LOGGER.error("Connection error reporting external window: %s", err)
        await coordinator.async_request_refresh()

    async def handle_report_external_temperature(call: ServiceCall) -> None:
        """Service to forward an opt-in external room temperature sensor reading for offset calibration."""
        zone_id = int(call.data["zone_id"])
        payload = {"external_temp": float(call.data["external_temp"])}
        if call.data.get("sensor_name"):
            payload["sensor_name"] = str(call.data["sensor_name"])
        url = f"{base_url}/zones/{zone_id}/external/temperature"
        try:
            async with session.post(url, json=payload) as response:
                if response.status != 200:
                    _LOGGER.error("Error reporting external temp: %s", await response.text())
        except Exception as err:
            _LOGGER.error("Connection error reporting external temp: %s", err)
        await coordinator.async_request_refresh()

    async def handle_set_zone_presence(call: ServiceCall) -> None:
        """Service to set per-room occupancy mode ('follow_home', 'occupied', 'unoccupied') and guest flag."""
        zone_id = int(call.data["zone_id"])
        payload = {}
        if call.data.get("presence_mode"):
            payload["presence_mode"] = str(call.data["presence_mode"])
        if "guest_exempt" in call.data:
            payload["guest_exempt"] = bool(call.data["guest_exempt"])
        if call.data.get("unoccupied_temp") is not None:
            payload["unoccupied_temp"] = float(call.data["unoccupied_temp"])
        url = f"{base_url}/zones/{zone_id}/presence"
        try:
            async with session.post(url, json=payload) as response:
                if response.status != 200:
                    _LOGGER.error("Error setting zone presence: %s", await response.text())
        except Exception as err:
            _LOGGER.error("Connection error setting zone presence: %s", err)
        await coordinator.async_request_refresh()

    async def handle_set_guest_mode(call: ServiceCall) -> None:
        """Service to enable/disable Guest Mode across exempted rooms."""
        payload = {"enabled": bool(call.data.get("enabled", False))}
        url = f"{base_url}/api/skills/guest"
        try:
            async with session.post(url, json=payload) as response:
                if response.status != 200:
                    _LOGGER.error("Error setting guest mode: %s", await response.text())
        except Exception as err:
            _LOGGER.error("Connection error setting guest mode: %s", err)
        await coordinator.async_request_refresh()

    async def _post_json(path: str, payload: dict, label: str) -> None:
        url = f"{base_url}{path}"
        try:
            async with session.post(url, json=payload) as response:
                if response.status != 200:
                    _LOGGER.error("Error %s: %s", label, await response.text())
        except Exception as err:
            _LOGGER.error("Connection error %s: %s", label, err)

    async def handle_mark_room_aired(call: ServiceCall) -> None:
        """Mark a zone as freshly aired out to reset its Ventilation Tracker."""
        zone_id = int(call.data["zone_id"])
        duration = int(call.data.get("duration_minutes", 10))
        await _post_json(
            f"/zones/{zone_id}/ventilation/aired",
            {"duration_minutes": duration},
            f"marking zone {zone_id} aired",
        )
        await coordinator.async_request_refresh()

    async def handle_configure_energy(call: ServiceCall) -> None:
        """Update energy estimator pricing/calibration or per-zone radiator watts."""
        cfg_payload = {}
        for k in ("energy_unit", "currency"):
            if call.data.get(k):
                cfg_payload[k] = str(call.data[k])
        for k in ("unit_price", "kwh_per_m3", "calibration_factor", "boiler_efficiency"):
            if call.data.get(k) is not None:
                cfg_payload[k] = float(call.data[k])
        if cfg_payload:
            await _post_json("/api/energy/config", cfg_payload, "configuring energy settings")
        if call.data.get("zone_id") is not None and call.data.get("radiator_watts") is not None:
            zid = int(call.data["zone_id"])
            watts = int(call.data["radiator_watts"])
            await _post_json(f"/zones/{zid}/energy", {"radiator_watts": watts}, f"setting zone {zid} watts")
        await coordinator.async_request_refresh()

    async def handle_record_meter_reading(call: ServiceCall) -> None:
        """Record a utility meter reading to auto-calibrate energy estimates."""
        payload = {"meter_value": float(call.data["meter_value"])}
        if call.data.get("notes"):
            payload["notes"] = str(call.data["notes"])
        await _post_json("/api/energy/meter", payload, "recording meter reading")
        await coordinator.async_request_refresh()

    hass.services.async_register(
        DOMAIN, "set_outdoor_weather", handle_set_outdoor_weather
    )
    hass.services.async_register(
        DOMAIN, "configure_external_sensors", handle_configure_external_sensors
    )
    hass.services.async_register(
        DOMAIN, "report_external_window", handle_report_external_window
    )
    hass.services.async_register(
        DOMAIN, "report_external_temperature", handle_report_external_temperature
    )
    hass.services.async_register(
        DOMAIN, "set_zone_presence", handle_set_zone_presence
    )
    hass.services.async_register(
        DOMAIN, "set_guest_mode", handle_set_guest_mode
    )
    hass.services.async_register(
        DOMAIN, "mark_room_aired", handle_mark_room_aired
    )
    hass.services.async_register(
        DOMAIN, "configure_energy", handle_configure_energy
    )
    hass.services.async_register(
        DOMAIN, "record_meter_reading", handle_record_meter_reading
    )


async def async_unload_services(hass: HomeAssistant) -> None:
    """Unload Tado Local services."""
    hass.services.async_remove(DOMAIN, "resume_all_schedules")
    hass.services.async_remove(DOMAIN, "turn_off_all_zones")
    hass.services.async_remove(DOMAIN, "run_valve_exercise")
    hass.services.async_remove(DOMAIN, "cancel_valve_exercise")
    hass.services.async_remove(DOMAIN, "set_away_mode")
    hass.services.async_remove(DOMAIN, "set_cloud_sync")
    hass.services.async_remove(DOMAIN, "boost_zone")
    hass.services.async_remove(DOMAIN, "cancel_override")
    hass.services.async_remove(DOMAIN, "set_zone_limits")
    hass.services.async_remove(DOMAIN, "set_holiday_mode")
    hass.services.async_remove(DOMAIN, "apply_schedule_profile")
    hass.services.async_remove(DOMAIN, "set_outdoor_weather")
    hass.services.async_remove(DOMAIN, "configure_external_sensors")
    hass.services.async_remove(DOMAIN, "report_external_window")
    hass.services.async_remove(DOMAIN, "report_external_temperature")
    hass.services.async_remove(DOMAIN, "set_zone_presence")
    hass.services.async_remove(DOMAIN, "set_guest_mode")
    hass.services.async_remove(DOMAIN, "mark_room_aired")
    hass.services.async_remove(DOMAIN, "configure_energy")
    hass.services.async_remove(DOMAIN, "record_meter_reading")
