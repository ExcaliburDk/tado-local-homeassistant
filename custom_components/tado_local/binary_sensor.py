import logging
from urllib.parse import urlparse
from homeassistant.core import HomeAssistant
from homeassistant.components.binary_sensor import (
    BinarySensorEntity,
    BinarySensorDeviceClass,
)
from homeassistant.const import EntityCategory
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.network import get_url
from .const import DOMAIN, MANUFACTURER, format_model, MASTER_DEVICE

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Configura i sensori binari Tado Local."""
    data = hass.data[DOMAIN][entry.entry_id]
    coordinator = data["coordinator"]
    base_url = data["base_url"]

    if "localhost" in base_url:
        ha_host = urlparse(get_url(hass)).hostname
        base_url = base_url.replace("localhost", ha_host)

    entities = []
    zones = coordinator.data.get("zones", []) if coordinator.data else []
    for zone in zones:
        entities.append(TadoZoneHeating(coordinator, zone))
        entities.append(TadoZoneOpenWindow(coordinator, zone))
        entities.append(TadoZoneOffline(coordinator, zone))
        entities.append(TadoZoneMoldWarning(coordinator, zone))
        entities.append(TadoZoneVentilationAdvisable(coordinator, zone))
        entities.append(TadoZoneVentilationNeeded(coordinator, zone))
        entities.append(TadoZoneOverrideActive(coordinator, zone))
        ztype = zone.get("zone_type", "HEATING")
        if ztype == "AIR_CONDITIONING":
            entities.append(TadoZoneCooling(coordinator, zone))
        if ztype in ("HEATING", "", None):
            entities.append(TadoZoneValveExercising(coordinator, zone))

    devices = coordinator.data.get("devices", []) if coordinator.data else []
    for device in devices:
        dev_type = device.get("device_type", "Device")
        if dev_type == MASTER_DEVICE:
            entities.append(TadoBridgeConnected(coordinator, device))
            entities.append(TadoCloudEnbled(coordinator, device))
            entities.append(TadoCloudAuthtenticated(coordinator, device, base_url))
            entities.append(TadoCloudThrottled(coordinator, device))
        else:
            entities.append(TadoDeviceBattery(coordinator, device))

    async_add_entities(entities)


class TadoZoneHeating(CoordinatorEntity, BinarySensorEntity):
    _attr_has_entity_name = True
    _attr_icon = "mdi:radiator"
    _attr_translation_key = "heating_active"

    def __init__(self, coordinator, zone_data):
        super().__init__(coordinator)
        self._zone_id = zone_data.get("zone_id") or zone_data.get("id")
        self._zone_name = zone_data.get("name")
        self._attr_unique_id = f"tado_local_heating_{self._zone_id}"
        self._tado_zone_id = zone_data.get("tado_zone_id", "")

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
    def is_on(self):
        zones = self.coordinator.data.get("zones", []) if self.coordinator.data else []
        for zone in zones:
            zid = zone.get("zone_id") or zone.get("id")
            if zid == self._zone_id:
                state = zone.get("state", zone)
                val = state.get("cur_heating", 0)
                return val == 1
        return False


class TadoZoneCooling(CoordinatorEntity, BinarySensorEntity):
    _attr_has_entity_name = True
    _attr_icon = "mdi:air-conditioner"
    _attr_translation_key = "cooling_active"

    def __init__(self, coordinator, zone_data):
        super().__init__(coordinator)
        self._zone_id = zone_data.get("zone_id") or zone_data.get("id")
        self._zone_name = zone_data.get("name")
        self._attr_unique_id = f"tado_local_cooling_{self._zone_id}"
        self._tado_zone_id = zone_data.get("tado_zone_id", "")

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
    def is_on(self):
        zones = self.coordinator.data.get("zones", []) if self.coordinator.data else []
        for zone in zones:
            zid = zone.get("zone_id") or zone.get("id")
            if zid == self._zone_id:
                state = zone.get("state", zone)
                val = state.get("cur_heating", 0)
                return val == 2
        return False


class TadoZoneOpenWindow(CoordinatorEntity, BinarySensorEntity):
    _attr_device_class = BinarySensorDeviceClass.WINDOW
    _attr_has_entity_name = True
    _attr_translation_key = "open_window"

    def __init__(self, coordinator, zone_data):
        super().__init__(coordinator)
        self._zone_id = zone_data.get("zone_id") or zone_data.get("id")
        self._zone_name = zone_data.get("name")
        self._attr_unique_id = f"tado_local_window_{self._zone_id}"
        self._tado_zone_id = zone_data.get("tado_zone_id", "")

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
    def is_on(self):
        zones = self.coordinator.data.get("zones", []) if self.coordinator.data else []
        for zone in zones:
            zid = zone.get("zone_id") or zone.get("id")
            if zid == self._zone_id:
                state = zone.get("state", zone)
                return state.get("window_open", False)
        return False


class TadoZoneValveExercising(CoordinatorEntity, BinarySensorEntity):
    """Binary sensor indicating whether Valve Exercise (summer flush) is active for the zone."""

    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_icon = "mdi:pipe-valve"
    _attr_translation_key = "valve_exercising"

    def __init__(self, coordinator, zone_data):
        super().__init__(coordinator)
        self._zone_id = zone_data.get("zone_id") or zone_data.get("id")
        self._zone_name = zone_data.get("name")
        self._attr_unique_id = f"tado_local_valve_exercising_{self._zone_id}"
        self._tado_zone_id = zone_data.get("tado_zone_id", "")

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
    def is_on(self):
        zones = self.coordinator.data.get("zones", []) if self.coordinator.data else []
        for zone in zones:
            zid = zone.get("zone_id") or zone.get("id")
            if zid == self._zone_id:
                return bool(zone.get("valve_exercise_active", False))
        return False


class TadoDeviceBattery(CoordinatorEntity, BinarySensorEntity):
    _attr_device_class = BinarySensorDeviceClass.BATTERY
    _attr_has_entity_name = True
    _attr_translation_key = "battery_low"

    def __init__(self, coordinator, device_data):
        super().__init__(coordinator)
        self._device_id = device_data.get("device_id") or device_data.get("id")
        self._serial = device_data.get("serial_number")
        if not self._serial:
            self._serial = f"Unknown_{self._device_id}"
        self._attr_unique_id = f"tado_local_batt_{self._device_id}"
        via_device = None
        zone_id = device_data.get("zone_id")
        zone_name = device_data.get("zone_name")
        if zone_id:
            via_device = (DOMAIN, "zone", zone_id)
        raw_model = device_data.get("device_type", "Device")
        model = device_data.get("model")
        if model:
            raw_model += " " + model
        sw_version = device_data.get("firmware_version", None)
        dev_name = f"Tado {zone_name} ({self._serial})" if zone_name else f"Tado {self._serial}"
        self._device_info_data = {
            "configuration_url": f"https://app.tado.com/en/main/settings/home/rooms-and-devices/device/{self._serial}",
            "identifiers": {(DOMAIN, "device", self._device_id)},
            "name": dev_name,
            "manufacturer": MANUFACTURER,
            "model": format_model(raw_model),
            "via_device": via_device,
            "suggested_area": zone_name,
            "sw_version": sw_version,
            "serial_number": self._serial,
        }

    @property
    def device_info(self):
        return self._device_info_data

    @property
    def is_on(self):
        devices = self.coordinator.data.get("devices", []) if self.coordinator.data else []
        for dev in devices:
            did = dev.get("device_id") or dev.get("id")
            if did == self._device_id:
                state = dev.get("state", dev)
                return state.get("battery_low", False)
        return False


class TadoBridgeConnected(CoordinatorEntity, BinarySensorEntity):
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_has_entity_name = True
    _attr_icon = "mdi:lan-connect"
    _attr_translation_key = "bridge_connected"

    def __init__(self, coordinator, device_data):
        super().__init__(coordinator)
        self._device_id = device_data.get("device_id") or device_data.get("id")
        self._attr_unique_id = f"tado_local_bridge_{self._device_id}"
        self._device_info_data = {
            "identifiers": {(DOMAIN, "device", self._device_id)}
        }

    @property
    def device_info(self):
        return self._device_info_data

    @property
    def is_on(self):
        status = self.coordinator.data.get("status", None) if self.coordinator.data else None
        if not status:
            return False
        return status.get("bridge_connected", False)


class TadoCloudEnbled(CoordinatorEntity, BinarySensorEntity):
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_has_entity_name = True
    _attr_icon = "mdi:cloud-check-variant"
    _attr_translation_key = "cloud_api_enabled"

    def __init__(self, coordinator, device_data):
        super().__init__(coordinator)
        self._device_id = device_data.get("device_id") or device_data.get("id")
        self._attr_unique_id = f"tado_local_cloud_{self._device_id}"
        self._device_info_data = {
            "identifiers": {(DOMAIN, "device", self._device_id)}
        }

    @property
    def device_info(self):
        return self._device_info_data

    @property
    def is_on(self):
        status = self.coordinator.data.get("status", None) if self.coordinator.data else None
        if not status:
            return False
        api = status.get("cloud_api", None)
        if not api:
            return False
        return api.get("enabled", False)


class TadoCloudAuthtenticated(CoordinatorEntity, BinarySensorEntity):
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_has_entity_name = True
    _attr_icon = "mdi:cloud-key"
    _attr_translation_key = "cloud_api_authenticated"

    def __init__(self, coordinator, device_data, base_url):
        super().__init__(coordinator)
        self._device_id = device_data.get("device_id") or device_data.get("id")
        self._attr_unique_id = f"tado_local_auth{self._device_id}"
        self._base_url = base_url
        self._device_info_data = {
            "identifiers": {(DOMAIN, "device", self._device_id)},
            "configuration_url": self._base_url,
        }

    @property
    def device_info(self):
        return self._device_info_data

    @property
    def is_on(self):
        status = self.coordinator.data.get("status", None) if self.coordinator.data else None
        if not status:
            return False
        api = status.get("cloud_api", None)
        if not api:
            return False
        return api.get("authenticated", False)


class _BaseZoneBinarySensor(CoordinatorEntity, BinarySensorEntity):
    """Shared base for zone-level binary sensors."""

    _attr_has_entity_name = True

    def __init__(self, coordinator, zone_data):
        super().__init__(coordinator)
        self._zone_id = zone_data.get("zone_id") or zone_data.get("id")
        self._zone_name = zone_data.get("name")
        self._tado_zone_id = zone_data.get("tado_zone_id", "")

    @property
    def device_info(self):
        return {
            "configuration_url": f"https://app.tado.com/en/main/home/zoneV2/{self._tado_zone_id}/",
            "identifiers": {(DOMAIN, "zone", self._zone_id)},
            "name": self._zone_name,
            "manufacturer": MANUFACTURER,
            "model": format_model("zone_control"),
        }

    def _get_zone(self):
        zones = self.coordinator.data.get("zones", []) if self.coordinator.data else []
        for zone in zones:
            zid = zone.get("zone_id") or zone.get("id")
            if zid == self._zone_id:
                return zone
        return {}


class TadoZoneOffline(_BaseZoneBinarySensor):
    """Indicates whether the zone thermostat is temporarily offline (auto-recovery pending)."""

    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_translation_key = "zone_offline"

    def __init__(self, coordinator, zone_data):
        super().__init__(coordinator, zone_data)
        self._attr_unique_id = f"tado_local_zone_offline_{self._zone_id}"

    @property
    def is_on(self):
        return bool(self._get_zone().get("offline", False))


class TadoZoneMoldWarning(_BaseZoneBinarySensor):
    """Indicates high mold risk based on humidity and dew point."""

    _attr_device_class = BinarySensorDeviceClass.MOISTURE
    _attr_translation_key = "mold_warning"

    def __init__(self, coordinator, zone_data):
        super().__init__(coordinator, zone_data)
        self._attr_unique_id = f"tado_local_mold_warning_{self._zone_id}"

    @property
    def is_on(self):
        ac = self._get_zone().get("air_comfort")
        return bool(isinstance(ac, dict) and ac.get("mold_risk") == "high")


class TadoZoneOverrideActive(_BaseZoneBinarySensor):
    """Indicates whether a timed Boost / Override is currently active for the zone."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_icon = "mdi:rocket-launch"
    _attr_translation_key = "override_active"

    def __init__(self, coordinator, zone_data):
        super().__init__(coordinator, zone_data)
        self._attr_unique_id = f"tado_local_override_active_{self._zone_id}"

    @property
    def is_on(self):
        ov = self._get_zone().get("manual_override")
        return bool(isinstance(ov, dict) and ov.get("active", False))


class TadoZoneVentilationAdvisable(_BaseZoneBinarySensor):
    """Indicates outdoor air is drier than indoor air (good time to open windows)."""

    _attr_icon = "mdi:window-open-variant"
    _attr_translation_key = "ventilation_advisable"

    def __init__(self, coordinator, zone_data):
        super().__init__(coordinator, zone_data)
        self._attr_unique_id = f"tado_local_ventilation_advisable_{self._zone_id}"

    @property
    def is_on(self):
        ac = self._get_zone().get("air_comfort")
        return bool(isinstance(ac, dict) and ac.get("ventilation_advisable") is True)


class TadoZoneVentilationNeeded(_BaseZoneBinarySensor):
    """Indicates room airing reminder is overdue based on Ventilation Tracker."""

    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_icon = "mdi:air-purifier-off"
    _attr_translation_key = "ventilation_needed"

    def __init__(self, coordinator, zone_data):
        super().__init__(coordinator, zone_data)
        self._attr_unique_id = f"tado_local_ventilation_needed_{self._zone_id}"

    @property
    def is_on(self):
        vent = self._get_zone().get("ventilation")
        return bool(isinstance(vent, dict) and vent.get("ventilation_needed", False))


class TadoCloudThrottled(CoordinatorEntity, BinarySensorEntity):
    """Indicates whether Cloud polling is auto-throttled due to low remaining quota."""

    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_has_entity_name = True
    _attr_translation_key = "cloud_throttled"

    def __init__(self, coordinator, device_data):
        super().__init__(coordinator)
        self._device_id = device_data.get("device_id") or device_data.get("id")
        self._attr_unique_id = f"tado_local_cloud_throttled_{self._device_id}"
        self._device_info_data = {"identifiers": {(DOMAIN, "device", self._device_id)}}

    @property
    def device_info(self):
        return self._device_info_data

    @property
    def is_on(self):
        cs = self.coordinator.data.get("cloud_sync", {}) if self.coordinator.data else {}
        quota = cs.get("quota", {}) if isinstance(cs, dict) else {}
        return bool(quota.get("is_throttled", False))
