import logging
from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory, UnitOfTemperature, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, MANUFACTURER, MASTER_DEVICE, format_model

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Set up Tado Local number entities."""
    data = hass.data[DOMAIN][entry.entry_id]
    coordinator = data["coordinator"]
    base_url = data["base_url"]

    entities = []
    devices = coordinator.data.get("devices", []) if coordinator.data else []
    cloud_sync = coordinator.data.get("cloud_sync", {}) if coordinator.data else {}
    status_sync = (
        coordinator.data.get("status", {}).get("cloud_api", {}).get("sync_settings", {})
        if coordinator.data
        else {}
    )

    if cloud_sync or status_sync:
        for device in devices:
            if device.get("device_type") == MASTER_DEVICE:
                entities.append(TadoCloudSyncIntervalNumber(coordinator, device, base_url))
                break

    zones = coordinator.data.get("zones", []) if coordinator.data else []
    for zone in zones:
        if isinstance(zone.get("thermal_profile"), dict):
            entities.append(TadoZoneMaxPreheatNumber(coordinator, zone, base_url))
        entities.append(TadoZoneLimitNumber(coordinator, zone, base_url, is_max=False))
        entities.append(TadoZoneLimitNumber(coordinator, zone, base_url, is_max=True))

    async_add_entities(entities)


class TadoCloudSyncIntervalNumber(CoordinatorEntity, NumberEntity):
    """Number entity to configure Tado Cloud dynamic sync interval in minutes."""

    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.CONFIG
    _attr_icon = "mdi:cloud-sync-outline"
    _attr_translation_key = "cloud_sync_interval"
    _attr_native_min_value = 5
    _attr_native_max_value = 1440
    _attr_native_step = 5
    _attr_native_unit_of_measurement = UnitOfTime.MINUTES
    _attr_mode = NumberMode.BOX

    def __init__(self, coordinator, device_data, base_url):
        super().__init__(coordinator)
        self._device_id = device_data.get("device_id") or device_data.get("id")
        self._base_url = base_url
        self._attr_unique_id = f"tado_local_cloud_sync_interval_{self._device_id}"
        self._device_info_data = {"identifiers": {(DOMAIN, "device", self._device_id)}}

    @property
    def device_info(self):
        return self._device_info_data

    @property
    def native_value(self) -> float | None:
        if not self.coordinator.data:
            return None
        cs = self.coordinator.data.get("cloud_sync", {})
        if isinstance(cs, dict) and isinstance(cs.get("settings"), dict):
            return cs["settings"].get("dynamic_interval_minutes")
        sync_settings = (
            self.coordinator.data.get("status", {})
            .get("cloud_api", {})
            .get("sync_settings", {})
        )
        return sync_settings.get("dynamic_interval_minutes")

    async def async_set_native_value(self, value: float) -> None:
        url = f"{self._base_url}/api/cloud/sync"
        session = async_get_clientsession(self.hass)
        try:
            async with session.post(url, json={"dynamic_interval_minutes": int(value)}) as response:
                if response.status == 200:
                    await self.coordinator.async_request_refresh()
                else:
                    _LOGGER.error("Failed setting Cloud sync interval: %s", await response.text())
        except Exception as err:
            _LOGGER.error("Error setting Cloud sync interval: %s", err)


class TadoZoneMaxPreheatNumber(CoordinatorEntity, NumberEntity):
    """Number entity to configure Early Start maximum preheat lead time per zone."""

    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.CONFIG
    _attr_icon = "mdi:timer-cog-outline"
    _attr_translation_key = "max_preheat_minutes"
    _attr_native_min_value = 10
    _attr_native_max_value = 360
    _attr_native_step = 10
    _attr_native_unit_of_measurement = UnitOfTime.MINUTES
    _attr_mode = NumberMode.BOX

    def __init__(self, coordinator, zone_data, base_url):
        super().__init__(coordinator)
        self._zone_id = zone_data.get("zone_id") or zone_data.get("id")
        self._zone_name = zone_data.get("name")
        self._tado_zone_id = zone_data.get("tado_zone_id", "")
        self._base_url = base_url
        self._attr_unique_id = f"tado_local_max_preheat_{self._zone_id}"

    @property
    def device_info(self):
        return {
            "configuration_url": f"https://app.tado.com/en/main/home/zoneV2/{self._tado_zone_id}/",
            "identifiers": {(DOMAIN, "zone", self._zone_id)},
            "name": self._zone_name,
            "manufacturer": MANUFACTURER,
            "model": format_model("zone_control"),
        }

    @property
    def native_value(self) -> float | None:
        zones = self.coordinator.data.get("zones", []) if self.coordinator.data else []
        for zone in zones:
            zid = zone.get("zone_id") or zone.get("id")
            if zid == self._zone_id:
                tp = zone.get("thermal_profile")
                if isinstance(tp, dict):
                    return tp.get("max_preheat_minutes")
        return None

    async def async_set_native_value(self, value: float) -> None:
        url = f"{self._base_url}/api/skills/early_start/{self._zone_id}"
        session = async_get_clientsession(self.hass)
        try:
            async with session.post(url, json={"max_preheat_minutes": int(value)}) as response:
                if response.status == 200:
                    await self.coordinator.async_request_refresh()
                else:
                    _LOGGER.error(
                        "Failed setting max preheat for zone %s: %s",
                        self._zone_id,
                        await response.text(),
                    )
        except Exception as err:
            _LOGGER.error("Error setting max preheat for zone %s: %s", self._zone_id, err)


class TadoZoneLimitNumber(CoordinatorEntity, NumberEntity):
    """Number entity to configure local min or max temperature limits for a zone."""

    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.CONFIG
    _attr_native_min_value = 5.0
    _attr_native_max_value = 30.0
    _attr_native_step = 0.5
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_mode = NumberMode.BOX

    def __init__(self, coordinator, zone_data, base_url, is_max: bool):
        super().__init__(coordinator)
        self._zone_id = zone_data.get("zone_id") or zone_data.get("id")
        self._zone_name = zone_data.get("name")
        self._tado_zone_id = zone_data.get("tado_zone_id", "")
        self._base_url = base_url
        self._is_max = is_max
        key = "max_temp_limit" if is_max else "min_temp_limit"
        self._attr_icon = "mdi:thermometer-chevron-up" if is_max else "mdi:thermometer-chevron-down"
        self._attr_translation_key = key
        self._attr_unique_id = f"tado_local_{key}_{self._zone_id}"

    @property
    def device_info(self):
        return {
            "configuration_url": f"https://app.tado.com/en/main/home/zoneV2/{self._tado_zone_id}/",
            "identifiers": {(DOMAIN, "zone", self._zone_id)},
            "name": self._zone_name,
            "manufacturer": MANUFACTURER,
            "model": format_model("zone_control"),
        }

    @property
    def native_value(self) -> float | None:
        zones = self.coordinator.data.get("zones", []) if self.coordinator.data else []
        field = "max_temp" if self._is_max else "min_temp"
        for zone in zones:
            zid = zone.get("zone_id") or zone.get("id")
            if zid == self._zone_id:
                lim = zone.get("limits")
                if isinstance(lim, dict) and lim.get(field) is not None:
                    return lim.get(field)
        return 30.0 if self._is_max else 5.0

    async def async_set_native_value(self, value: float) -> None:
        url = f"{self._base_url}/zones/{self._zone_id}/limits"
        field = "max_temp" if self._is_max else "min_temp"
        session = async_get_clientsession(self.hass)
        try:
            async with session.post(url, json={field: float(value)}) as response:
                if response.status == 200:
                    await self.coordinator.async_request_refresh()
                else:
                    _LOGGER.error("Failed setting %s for zone %s: %s", field, self._zone_id, await response.text())
        except Exception as err:
            _LOGGER.error("Error setting %s for zone %s: %s", field, self._zone_id, err)
