import logging
from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.const import EntityCategory
from .const import DOMAIN, MANUFACTURER, MASTER_DEVICE, format_model

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Set up Tado Local buttons."""
    data = hass.data[DOMAIN][entry.entry_id]
    coordinator = data["coordinator"]
    base_url = data["base_url"]

    entities = []
    devices = coordinator.data.get("devices", []) if coordinator.data else []
    for device in devices:
        dev_type = device.get("device_type")
        if dev_type == MASTER_DEVICE:
            entities.append(TadoCloudSyncButton(coordinator, device, base_url))
            entities.append(TadoValveExerciseAllButton(coordinator, device, base_url))
            entities.append(TadoValveExerciseCancelAllButton(coordinator, device, base_url))
        elif dev_type == "thermostat":
            entities.append(TadoIdentifyButton(coordinator, device, base_url))

    zones = coordinator.data.get("zones", []) if coordinator.data else []
    for zone in zones:
        ztype = (zone.get("zone_type") or "HEATING").upper()
        if ztype in ("HEATING", ""):
            entities.append(TadoZoneValveFlushButton(coordinator, zone, base_url))
        entities.append(TadoZoneResumeHeatingButton(coordinator, zone, base_url))

    async_add_entities(entities)


class TadoCloudSyncButton(CoordinatorEntity, ButtonEntity):
    """Button to trigger cloud refresh (e.g. for battery status)."""

    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.CONFIG
    _attr_icon = "mdi:cloud-sync"
    _attr_translation_key = "refresh_cloud"

    def __init__(self, coordinator, device_data, base_url):
        super().__init__(coordinator)
        self._device_id = device_data.get("device_id") or device_data.get("id")
        self._base_url = base_url
        self._attr_unique_id = f"tado_local_cloud_sync_{self._device_id}"
        self._device_info_data = {
            "identifiers": {(DOMAIN, "device", self._device_id)}
        }

    @property
    def device_info(self):
        return self._device_info_data

    async def async_press(self) -> None:
        """Handle the button press."""
        url = f"{self._base_url}/refresh/cloud"
        session = async_get_clientsession(self.hass)
        try:
            async with session.post(url) as response:
                if response.status == 200:
                    _LOGGER.info("Tado cloud battery sync completed successfully")
                    await self.coordinator.async_request_refresh()
                else:
                    _LOGGER.error("Failed to refresh Tado cloud: %s", await response.text())
        except Exception as err:
            _LOGGER.error("Error connecting to TadoLocal server during cloud sync: %s", err)


class TadoIdentifyButton(CoordinatorEntity, ButtonEntity):
    """Button to trigger physical thermostat display blinking / identify."""

    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_icon = "mdi:flash-outline"
    _attr_translation_key = "identify"

    def __init__(self, coordinator, device_data, base_url):
        super().__init__(coordinator)
        self._device_id = device_data.get("device_id") or device_data.get("id")
        self._base_url = base_url
        self._attr_unique_id = f"tado_local_identify_{self._device_id}"
        self._device_info_data = {
            "identifiers": {(DOMAIN, "device", self._device_id)}
        }

    @property
    def device_info(self):
        return self._device_info_data

    async def async_press(self) -> None:
        """Handle the button press."""
        url = f"{self._base_url}/devices/{self._device_id}/identify"
        session = async_get_clientsession(self.hass)
        try:
            async with session.post(url) as response:
                if response.status == 200:
                    _LOGGER.info("Tado identify triggered for device %s", self._device_id)
                else:
                    _LOGGER.warning("Failed to trigger identify on device %s: %s", self._device_id, await response.text())
        except Exception as err:
            _LOGGER.error("Error triggering identify for device %s: %s", self._device_id, err)


class TadoValveExerciseAllButton(CoordinatorEntity, ButtonEntity):
    """Button to trigger summer valve flush across all heating zones."""

    _attr_has_entity_name = True
    _attr_icon = "mdi:valve-open"
    _attr_translation_key = "valve_exercise_all"

    def __init__(self, coordinator, device_data, base_url):
        super().__init__(coordinator)
        self._device_id = device_data.get("device_id") or device_data.get("id")
        self._base_url = base_url
        self._attr_unique_id = f"tado_local_valve_exercise_all_{self._device_id}"
        self._device_info_data = {
            "identifiers": {(DOMAIN, "device", self._device_id)}
        }

    @property
    def device_info(self):
        return self._device_info_data

    async def async_press(self) -> None:
        url = f"{self._base_url}/api/skills/valve_exercise/run"
        session = async_get_clientsession(self.hass)
        try:
            async with session.post(url) as response:
                if response.status == 200:
                    _LOGGER.info("Triggered Valve Exercise across all zones")
                    await self.coordinator.async_request_refresh()
                else:
                    _LOGGER.error("Failed to start valve exercise: %s", await response.text())
        except Exception as err:
            _LOGGER.error("Error triggering valve exercise: %s", err)


class TadoValveExerciseCancelAllButton(CoordinatorEntity, ButtonEntity):
    """Button to stop active/queued valve exercises and restore normal states."""

    _attr_has_entity_name = True
    _attr_icon = "mdi:valve-closed"
    _attr_translation_key = "valve_exercise_cancel_all"

    def __init__(self, coordinator, device_data, base_url):
        super().__init__(coordinator)
        self._device_id = device_data.get("device_id") or device_data.get("id")
        self._base_url = base_url
        self._attr_unique_id = f"tado_local_valve_exercise_cancel_{self._device_id}"
        self._device_info_data = {
            "identifiers": {(DOMAIN, "device", self._device_id)}
        }

    @property
    def device_info(self):
        return self._device_info_data

    async def async_press(self) -> None:
        url = f"{self._base_url}/api/skills/valve_exercise/cancel"
        session = async_get_clientsession(self.hass)
        try:
            async with session.post(url) as response:
                if response.status == 200:
                    _LOGGER.info("Cancelled all active Valve Exercises")
                    await self.coordinator.async_request_refresh()
                else:
                    _LOGGER.error("Failed cancelling valve exercise: %s", await response.text())
        except Exception as err:
            _LOGGER.error("Error cancelling valve exercise: %s", err)


class TadoZoneValveFlushButton(CoordinatorEntity, ButtonEntity):
    """Button to flush/exercise radiator valves in a single zone."""

    _attr_has_entity_name = True
    _attr_icon = "mdi:pipe-valve"
    _attr_translation_key = "zone_valve_flush"

    def __init__(self, coordinator, zone_data, base_url):
        super().__init__(coordinator)
        self._zone_id = zone_data.get("zone_id") or zone_data.get("id")
        self._zone_name = zone_data.get("name")
        self._tado_zone_id = zone_data.get("tado_zone_id", "")
        self._base_url = base_url
        self._attr_unique_id = f"tado_local_zone_flush_{self._zone_id}"

    @property
    def device_info(self):
        return {
            "configuration_url": f"https://app.tado.com/en/main/home/zoneV2/{self._tado_zone_id}/",
            "identifiers": {(DOMAIN, "zone", self._zone_id)},
            "name": self._zone_name,
            "manufacturer": MANUFACTURER,
            "model": format_model("zone_control"),
        }

    async def async_press(self) -> None:
        url = f"{self._base_url}/api/skills/valve_exercise/run"
        session = async_get_clientsession(self.hass)
        try:
            async with session.post(url, params={"zone_id": self._zone_id}) as response:
                if response.status == 200:
                    _LOGGER.info("Started Valve Exercise flush for zone %s", self._zone_id)
                    await self.coordinator.async_request_refresh()
                else:
                    _LOGGER.warning("Failed flushing valve for zone %s: %s", self._zone_id, await response.text())
        except Exception as err:
            _LOGGER.error("Error flushing valve for zone %s: %s", self._zone_id, err)


class TadoZoneResumeHeatingButton(CoordinatorEntity, ButtonEntity):
    """Button to cancel Open Window pause and immediately resume heating in a zone."""

    _attr_has_entity_name = True
    _attr_icon = "mdi:window-closed"
    _attr_translation_key = "zone_resume_heating"

    def __init__(self, coordinator, zone_data, base_url):
        super().__init__(coordinator)
        self._zone_id = zone_data.get("zone_id") or zone_data.get("id")
        self._zone_name = zone_data.get("name")
        self._tado_zone_id = zone_data.get("tado_zone_id", "")
        self._base_url = base_url
        self._attr_unique_id = f"tado_local_zone_resume_{self._zone_id}"

    @property
    def device_info(self):
        return {
            "configuration_url": f"https://app.tado.com/en/main/home/zoneV2/{self._tado_zone_id}/",
            "identifiers": {(DOMAIN, "zone", self._zone_id)},
            "name": self._zone_name,
            "manufacturer": MANUFACTURER,
            "model": format_model("zone_control"),
        }

    async def async_press(self) -> None:
        url = f"{self._base_url}/api/skills/open_window/{self._zone_id}/cancel"
        session = async_get_clientsession(self.hass)
        try:
            async with session.post(url) as response:
                if response.status == 200:
                    _LOGGER.info("Resumed heating (cancelled open window) for zone %s", self._zone_id)
                    await self.coordinator.async_request_refresh()
                else:
                    _LOGGER.warning("Failed resuming heating for zone %s: %s", self._zone_id, await response.text())
        except Exception as err:
            _LOGGER.error("Error resuming heating for zone %s: %s", self._zone_id, err)
