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
        """Service to configure Tado Cloud sync interval and reserve budget."""
        payload = {}
        for key in ("auto_sync_enabled", "sync_devices_on_dynamic", "clear_calls_reserve"):
            if key in call.data:
                payload[key] = bool(call.data[key])
        for key in ("dynamic_interval_minutes", "static_interval_hours", "calls_reserve"):
            if key in call.data and call.data[key] is not None:
                payload[key] = int(call.data[key])
        url = f"{base_url}/api/cloud/sync"
        try:
            async with session.post(url, json=payload) as response:
                if response.status != 200:
                    _LOGGER.error("Error updating cloud sync settings: %s", await response.text())
        except Exception as err:
            _LOGGER.error("Connection error updating cloud sync settings: %s", err)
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


async def async_unload_services(hass: HomeAssistant) -> None:
    """Unload Tado Local services."""
    hass.services.async_remove(DOMAIN, "resume_all_schedules")
    hass.services.async_remove(DOMAIN, "turn_off_all_zones")
    hass.services.async_remove(DOMAIN, "run_valve_exercise")
    hass.services.async_remove(DOMAIN, "cancel_valve_exercise")
    hass.services.async_remove(DOMAIN, "set_away_mode")
    hass.services.async_remove(DOMAIN, "set_cloud_sync")
