import logging
from homeassistant.core import HomeAssistant
from homeassistant.components.sensor import (
    SensorEntity,
    SensorDeviceClass,
    SensorStateClass,
)
from homeassistant.const import (
    PERCENTAGE,
    UnitOfEnergy,
    UnitOfPower,
    UnitOfTemperature,
    UnitOfTime,
    EntityCategory,
)
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN, MANUFACTURER, format_model, MASTER_DEVICE

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Configura i sensori Tado Local."""
    data = hass.data[DOMAIN][entry.entry_id]
    coordinator = data["coordinator"]

    entities = []

    # 1. Sensori Zona (Umidità, Temp Corrente, Temp Target)
    zones_data = coordinator.data.get("zones", []) if coordinator.data else []
    for zone in zones_data:
        entities.append(TadoZoneHumidity(coordinator, zone))
        entities.append(TadoZoneCurrentTemp(coordinator, zone))
        entities.append(TadoZoneTargetTemp(coordinator, zone))
        entities.append(TadoZoneDewPoint(coordinator, zone))
        entities.append(TadoZoneMoldRisk(coordinator, zone))
        entities.append(TadoZoneVttMoldSensor(coordinator, zone))
        entities.append(TadoZoneHoursSinceAiredSensor(coordinator, zone))
        entities.append(TadoZoneHeatingRate(coordinator, zone))
        entities.append(TadoZoneControlSource(coordinator, zone))
        entities.append(TadoZoneLocalScheduleBlocks(coordinator, zone))
        entities.append(TadoZoneManualOverride(coordinator, zone))
        if (zone.get("zone_type") or "HEATING").upper() in ("HEATING", ""):
            entities.append(TadoZoneValveInactivity(coordinator, zone))
            entities.append(TadoZoneValveOpeningEst(coordinator, zone))
            entities.append(TadoZoneValveOpeningCloud(coordinator, zone))
            entities.append(TadoZoneHeatingToday(coordinator, zone))
            entities.append(TadoZoneHeatingWeek(coordinator, zone))
            entities.append(TadoZoneEnergyTodaySensor(coordinator, zone))

    # 2. Sensori Dispositivo (Numero di Serie)
    devices_data = coordinator.data.get("devices", []) if coordinator.data else []
    cloud_sync = coordinator.data.get("cloud_sync", {}) if coordinator.data else {}
    for device in devices_data:
        entities.append(TadoDeviceSerial(coordinator, device))
        dev_type = device.get("device_type", "Device")
        if dev_type == MASTER_DEVICE:
            entities.append(TadoDeviceServer(coordinator, device))
            entities.append(TadoDeviceServerVersion(coordinator, device))
            entities.append(TadoApiDayLimit(coordinator, device))
            entities.append(TadoApiCallsLeft(coordinator, device))
            entities.append(TadoApiCallsUsed(coordinator, device))
            entities.append(TadoActiveScheduleProfile(coordinator, device))
            entities.append(TadoHealthScoreSensor(coordinator, device))
            entities.append(TadoActiveInsightsSensor(coordinator, device))
            entities.append(TadoSuppressedWritesSensor(coordinator, device))
            entities.append(TadoActiveHeatDemandSensor(coordinator, device))
            entities.append(TadoEnergyTodaySensor(coordinator, device))
            if cloud_sync:
                entities.append(TadoCloudSafeMaxSyncs(coordinator, device))
                entities.append(TadoCloudPlannedCalls(coordinator, device))

    async_add_entities(entities)


class TadoZoneBaseSensor(CoordinatorEntity, SensorEntity):
    """Classe base per sensori di zona."""

    _attr_has_entity_name = True

    def __init__(self, coordinator, zone_data):
        super().__init__(coordinator)
        self._zone_id = zone_data.get("zone_id") or zone_data.get("id")
        self._zone_name = zone_data.get("name")

    @property
    def device_info(self):
        return {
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

    def _get_zone_state(self):
        zone = self._get_zone()
        return zone.get("state", zone) if zone else {}


class TadoZoneHumidity(TadoZoneBaseSensor):
    """Sensore di umidità."""

    _attr_device_class = SensorDeviceClass.HUMIDITY
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_translation_key = "humidity"

    def __init__(self, coordinator, zone_data):
        super().__init__(coordinator, zone_data)
        self._attr_unique_id = f"tado_local_hum_{self._zone_id}"

    @property
    def native_value(self):
        return self._get_zone_state().get("hum_perc")


class TadoZoneCurrentTemp(TadoZoneBaseSensor):
    """Sensore Temperatura Corrente."""

    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_translation_key = "current_temperature"

    def __init__(self, coordinator, zone_data):
        super().__init__(coordinator, zone_data)
        self._attr_unique_id = f"tado_local_cur_temp_{self._zone_id}"

    @property
    def native_value(self):
        return self._get_zone_state().get("cur_temp_c")


class TadoZoneTargetTemp(TadoZoneBaseSensor):
    """Sensore Temperatura Impostata (Target)."""

    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_translation_key = "target_temperature"

    def __init__(self, coordinator, zone_data):
        super().__init__(coordinator, zone_data)
        self._attr_unique_id = f"tado_local_target_temp_{self._zone_id}"

    @property
    def native_value(self):
        return self._get_zone_state().get("target_temp_c")


class TadoDeviceSerial(CoordinatorEntity, SensorEntity):
    """Sensore seriale dispositivo."""

    _attr_has_entity_name = True
    _attr_translation_key = "serial_number"
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_icon = "mdi:barcode"

    def __init__(self, coordinator, device_data):
        super().__init__(coordinator)
        self._device_id = device_data.get("device_id") or device_data.get("id")
        self._serial = device_data.get("serial_number")
        if not self._serial:
            self._serial = f"Unknown_{self._device_id}"
        self._attr_unique_id = f"tado_local_serial_{self._device_id}"
        via_device = None
        zone_id = device_data.get("zone_id")
        zone_name = device_data.get("zone_name")
        if zone_id:
            via_device = (DOMAIN, "zone", zone_id)
        raw_model = device_data.get("device_type", "Device")
        dev_name = f"Tado {zone_name} ({self._serial})" if zone_name else f"Tado {self._serial}"
        self._device_info_data = {
            "identifiers": {(DOMAIN, "device", self._device_id)},
            "name": dev_name,
            "manufacturer": MANUFACTURER,
            "model": format_model(raw_model),
            "via_device": via_device,
            "suggested_area": zone_name,
            "serial_number": self._serial,
        }

    @property
    def device_info(self):
        return self._device_info_data

    @property
    def native_value(self):
        devices = self.coordinator.data.get("devices", []) if self.coordinator.data else []
        for dev in devices:
            did = dev.get("device_id") or dev.get("id")
            if did == self._device_id:
                return dev.get("serial_number", self._serial)
        return self._serial


class TadoDeviceServer(CoordinatorEntity, SensorEntity):
    """Sensore status server."""

    _attr_has_entity_name = True
    _attr_translation_key = "server_status"
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_icon = "mdi:server-network"

    def __init__(self, coordinator, device_data):
        super().__init__(coordinator)
        self._device_id = device_data.get("device_id") or device_data.get("id")
        self._attr_unique_id = f"tado_local_server_{self._device_id}"
        self._device_info_data = {
            "identifiers": {(DOMAIN, "device", self._device_id)}
        }

    @property
    def device_info(self):
        return self._device_info_data

    @property
    def native_value(self):
        status = self.coordinator.data.get("status", None) if self.coordinator.data else None
        if not status:
            return "unknown"
        return status.get("status", "unknown")


class TadoDeviceServerVersion(CoordinatorEntity, SensorEntity):
    """Sensore versione server."""

    _attr_has_entity_name = True
    _attr_translation_key = "server_version"
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_icon = "mdi:label-outline"

    def __init__(self, coordinator, device_data):
        super().__init__(coordinator)
        self._device_id = device_data.get("device_id") or device_data.get("id")
        self._attr_unique_id = f"tado_local_server_version_{self._device_id}"
        self._device_info_data = {
            "identifiers": {(DOMAIN, "device", self._device_id)}
        }

    @property
    def device_info(self):
        return self._device_info_data

    @property
    def native_value(self):
        status = self.coordinator.data.get("status", None) if self.coordinator.data else None
        if not status:
            return "unknown"
        return status.get("version", "unknown")

    @property
    def extra_state_attributes(self):
        status = self.coordinator.data.get("status", None) if self.coordinator.data else None
        if not isinstance(status, dict):
            return {}
        attrs = {}
        if status.get("timezone"):
            attrs["timezone"] = status.get("timezone")
        if status.get("server_time"):
            attrs["server_time"] = status.get("server_time")
        return attrs


class TadoApiDayLimit(CoordinatorEntity, SensorEntity):
    """Sensore limite giornaliero API."""

    _attr_has_entity_name = True
    _attr_translation_key = "api_limit"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_icon = "mdi:calendar-end-outline"
    _attr_suggested_display_precision = 0

    def __init__(self, coordinator, device_data):
        super().__init__(coordinator)
        self._device_id = device_data.get("device_id") or device_data.get("id")
        self._attr_unique_id = f"tado_local_api_limit_{self._device_id}"
        self._device_info_data = {
            "identifiers": {(DOMAIN, "device", self._device_id)}
        }

    @property
    def device_info(self):
        return self._device_info_data

    @property
    def native_value(self) -> int:
        if not self.coordinator.data:
            return -1
        rate_limit = (
            self.coordinator.data.get("status", {})
            .get("cloud_api", {})
            .get("rate_limit", None)
        )
        return rate_limit.get("granted_calls", 0) if rate_limit else -1


class TadoApiCallsLeft(CoordinatorEntity, SensorEntity):
    """Sensore API calls rimaste."""

    _attr_has_entity_name = True
    _attr_translation_key = "api_remaining"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_icon = "mdi:counter"
    _attr_suggested_display_precision = 0

    def __init__(self, coordinator, device_data):
        super().__init__(coordinator)
        self._device_id = device_data.get("device_id") or device_data.get("id")
        self._attr_unique_id = f"tado_local_api_remaining_{self._device_id}"
        self._device_info_data = {
            "identifiers": {(DOMAIN, "device", self._device_id)}
        }

    @property
    def device_info(self):
        return self._device_info_data

    @property
    def native_value(self) -> int:
        if not self.coordinator.data:
            return 0
        rate_limit = (
            self.coordinator.data.get("status", {})
            .get("cloud_api", {})
            .get("rate_limit", {})
        )
        return rate_limit.get("remaining_calls", 0)


class TadoApiCallsUsed(CoordinatorEntity, SensorEntity):
    """Sensore percentuale API usate."""

    _attr_has_entity_name = True
    _attr_translation_key = "api_used"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_icon = "mdi:gauge-low"
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_suggested_display_precision = 1

    def __init__(self, coordinator, device_data):
        super().__init__(coordinator)
        self._device_id = device_data.get("device_id") or device_data.get("id")
        self._attr_unique_id = f"tado_local_api_used_{self._device_id}"
        self._device_info_data = {
            "identifiers": {(DOMAIN, "device", self._device_id)}
        }

    @property
    def device_info(self):
        return self._device_info_data

    @property
    def native_value(self) -> float:
        if not self.coordinator.data:
            return 0.0
        rate_limit = (
            self.coordinator.data.get("status", {})
            .get("cloud_api", {})
            .get("rate_limit", {})
        )
        return rate_limit.get("usage_percent", 0.0)


class TadoZoneDewPoint(TadoZoneBaseSensor):
    """Dew point temperature sensor computed by server Air Comfort skill."""

    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_icon = "mdi:thermometer-water"
    _attr_translation_key = "dew_point"

    def __init__(self, coordinator, zone_data):
        super().__init__(coordinator, zone_data)
        self._attr_unique_id = f"tado_local_dew_point_{self._zone_id}"

    @property
    def native_value(self):
        comfort = self.coordinator.data.get("air_comfort", {}) if self.coordinator.data else {}
        if not isinstance(comfort, dict):
            return None
        z_comfort = comfort.get(str(self._zone_id)) or comfort.get(self._zone_id) or {}
        return z_comfort.get("dew_point")


class TadoZoneMoldRisk(TadoZoneBaseSensor):
    """Mold risk & ventilation recommendation sensor from Air Comfort skill."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_icon = "mdi:mushroom-outline"
    _attr_translation_key = "mold_risk"

    def __init__(self, coordinator, zone_data):
        super().__init__(coordinator, zone_data)
        self._attr_unique_id = f"tado_local_mold_risk_{self._zone_id}"

    def _get_comfort(self):
        comfort = self.coordinator.data.get("air_comfort", {}) if self.coordinator.data else {}
        if not isinstance(comfort, dict):
            return {}
        return comfort.get(str(self._zone_id)) or comfort.get(self._zone_id) or {}

    @property
    def native_value(self):
        return self._get_comfort().get("mold_risk_label")

    @property
    def extra_state_attributes(self):
        c = self._get_comfort()
        if not c:
            return {}
        return {
            "mold_risk": c.get("mold_risk"),
            "recommendation": c.get("recommendation"),
            "recommendation_label": c.get("recommendation_label"),
            "comfort_level": c.get("comfort_level"),
            "indoor_ah_g_m3": c.get("indoor_ah_g_m3"),
            "outdoor_ah_g_m3": c.get("outdoor_ah_g_m3"),
            "ah_delta_g_m3": c.get("ah_delta_g_m3"),
            "ventilation_advisable": c.get("ventilation_advisable"),
            "wall_surface_temp": c.get("wall_surface_temp"),
            "wall_surface_humidity": c.get("wall_surface_humidity"),
            "wall_condensation_risk": c.get("wall_condensation_risk"),
            "vtt_index": c.get("vtt_index"),
            "vtt_risk": c.get("vtt_risk"),
            "operative_temp": c.get("operative_temp"),
            "operative_boost_c": c.get("operative_boost_c"),
        }


class TadoZoneHeatingRate(TadoZoneBaseSensor):
    """Learned Early Start heating speed (°C/hour) sensor."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = "°C/h"
    _attr_icon = "mdi:speedometer"
    _attr_translation_key = "heating_rate"
    _attr_suggested_display_precision = 2

    def __init__(self, coordinator, zone_data):
        super().__init__(coordinator, zone_data)
        self._attr_unique_id = f"tado_local_heating_rate_{self._zone_id}"

    def _get_profile(self):
        zones = self.coordinator.data.get("zones", []) if self.coordinator.data else []
        for zone in zones:
            zid = zone.get("zone_id") or zone.get("id")
            if zid == self._zone_id:
                tp = zone.get("thermal_profile")
                return tp if isinstance(tp, dict) else {}
        return {}

    @property
    def native_value(self):
        return self._get_profile().get("heating_rate_c_per_hour")

    @property
    def extra_state_attributes(self):
        tp = self._get_profile()
        if not tp:
            return {}
        return {
            "sample_count": tp.get("sample_count", 0),
            "minutes_per_degree": tp.get("minutes_per_degree"),
            "cooling_rate_c_per_hour": tp.get("cooling_rate_c_per_hour"),
            "cooling_sample_count": tp.get("cooling_sample_count", 0),
            "max_preheat_minutes": tp.get("max_preheat_minutes"),
            "adaptive_enabled": tp.get("adaptive_enabled", True),
        }


class TadoZoneValveInactivity(TadoZoneBaseSensor):
    """Days since last valve movement (heating or summer flush)."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfTime.DAYS
    _attr_icon = "mdi:calendar-clock"
    _attr_translation_key = "valve_inactivity"

    def __init__(self, coordinator, zone_data):
        super().__init__(coordinator, zone_data)
        self._attr_unique_id = f"tado_local_valve_inactivity_{self._zone_id}"

    def _get_valve(self):
        zones = self.coordinator.data.get("zones", []) if self.coordinator.data else []
        for zone in zones:
            zid = zone.get("zone_id") or zone.get("id")
            if zid == self._zone_id:
                ve = zone.get("valve_exercise")
                return ve if isinstance(ve, dict) else {}
        return {}

    @property
    def native_value(self):
        return self._get_valve().get("days_inactive")

    @property
    def extra_state_attributes(self):
        ve = self._get_valve()
        if not ve:
            return {}
        return {
            "exercise_count": ve.get("exercise_count", 0),
            "last_active_heating_at": ve.get("last_active_heating_at"),
            "last_exercised_at": ve.get("last_exercised_at"),
            "needs_exercise": ve.get("needs_exercise", False),
            "inactivity_threshold_days": ve.get("inactivity_threshold_days"),
        }


class TadoZoneValveOpeningEst(TadoZoneBaseSensor):
    """Local real-time estimated valve opening percentage (0% closed - 100% open)."""

    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_icon = "mdi:pipe-valve"
    _attr_translation_key = "valve_opening_estimated"
    _attr_suggested_display_precision = 0

    def __init__(self, coordinator, zone_data):
        super().__init__(coordinator, zone_data)
        self._attr_unique_id = f"tado_local_valve_opening_est_{self._zone_id}"

    @property
    def native_value(self):
        return self._get_zone_state().get("estimated_valve_position")


class TadoZoneValveOpeningCloud(TadoZoneBaseSensor):
    """Exact valve opening percentage (heatingPower) synced periodically from Tado Cloud."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_icon = "mdi:valve"
    _attr_translation_key = "valve_opening_cloud"
    _attr_suggested_display_precision = 0

    def __init__(self, coordinator, zone_data):
        super().__init__(coordinator, zone_data)
        self._attr_unique_id = f"tado_local_valve_opening_cloud_{self._zone_id}"

    @property
    def native_value(self):
        return self._get_zone_state().get("cloud_valve_position")

    @property
    def extra_state_attributes(self):
        st = self._get_zone_state()
        updated = st.get("cloud_valve_updated_at")
        return {"cloud_updated_at": updated} if updated else {}


class TadoZoneControlSource(TadoZoneBaseSensor):
    """Indicates whether a room is controlled by Local Server or official Tado Server."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_icon = "mdi:server-network"
    _attr_translation_key = "control_source"

    def __init__(self, coordinator, zone_data):
        super().__init__(coordinator, zone_data)
        self._attr_unique_id = f"tado_local_control_source_{self._zone_id}"

    def _get_zone(self):
        zones = self.coordinator.data.get("zones", []) if self.coordinator.data else []
        for zone in zones:
            zid = zone.get("zone_id") or zone.get("id")
            if zid == self._zone_id:
                return zone
        return {}

    @property
    def native_value(self):
        zone = self._get_zone()
        if not zone:
            return None
        is_local = zone.get("control_source") == "local" or bool(zone.get("local_schedule_enabled", False))
        return "Local Server" if is_local else "Tado Server"

    @property
    def extra_state_attributes(self):
        zone = self._get_zone()
        if not zone:
            return {}
        is_local = bool(zone.get("local_schedule_enabled", False))
        return {
            "control_source": zone.get("control_source") or ("local" if is_local else "tado_cloud"),
            "local_schedule_enabled": is_local,
            "local_schedule_blocks": zone.get("local_schedule_blocks", 0),
        }


class TadoZoneLocalScheduleBlocks(TadoZoneBaseSensor):
    """Count of local schedule blocks configured for the zone."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_icon = "mdi:calendar-text"
    _attr_translation_key = "local_schedule_blocks"
    _attr_suggested_display_precision = 0

    def __init__(self, coordinator, zone_data):
        super().__init__(coordinator, zone_data)
        self._attr_unique_id = f"tado_local_schedule_blocks_{self._zone_id}"

    @property
    def native_value(self):
        zones = self.coordinator.data.get("zones", []) if self.coordinator.data else []
        for zone in zones:
            zid = zone.get("zone_id") or zone.get("id")
            if zid == self._zone_id:
                return zone.get("local_schedule_blocks", 0)
        return None


class TadoCloudSafeMaxSyncs(CoordinatorEntity, SensorEntity):
    """Safe maximum Tado Cloud syncs per day computed from API quota and connected equipment."""

    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_icon = "mdi:cloud-check-outline"
    _attr_translation_key = "cloud_max_syncs_safe"
    _attr_suggested_display_precision = 0

    def __init__(self, coordinator, device_data):
        super().__init__(coordinator)
        self._device_id = device_data.get("device_id") or device_data.get("id")
        self._attr_unique_id = f"tado_local_cloud_max_syncs_safe_{self._device_id}"
        self._device_info_data = {"identifiers": {(DOMAIN, "device", self._device_id)}}

    @property
    def device_info(self):
        return self._device_info_data

    @property
    def native_value(self):
        cs = self.coordinator.data.get("cloud_sync", {}) if self.coordinator.data else {}
        calc = cs.get("calculation", {}) if isinstance(cs, dict) else {}
        return calc.get("max_syncs_per_day_safe")

    @property
    def extra_state_attributes(self):
        cs = self.coordinator.data.get("cloud_sync", {}) if self.coordinator.data else {}
        if not isinstance(cs, dict):
            return {}
        calc = cs.get("calculation", {})
        eq = cs.get("equipment", {})
        quota = cs.get("quota", {})
        return {
            "max_syncs_per_day_raw": calc.get("max_syncs_per_day_raw"),
            "min_interval_minutes_safe": calc.get("min_interval_minutes_safe"),
            "min_interval_minutes_raw": calc.get("min_interval_minutes_raw"),
            "effective_reserve_calls": calc.get("effective_reserve_calls"),
            "reserve_breakdown": calc.get("reserve_breakdown"),
            "budget_status": calc.get("status"),
            "cloud_zones_count": eq.get("cloud_zones_count"),
            "local_zones_count": eq.get("local_zones_count"),
            "device_count": eq.get("device_count"),
            "night_economy_active_now": calc.get("night_economy_active_now"),
            "night_hours": calc.get("night_hours"),
            "is_throttled": quota.get("is_throttled"),
            "throttle_reserve": quota.get("throttle_reserve"),
            "learned_reset_time_utc": quota.get("learned_reset_time_utc"),
            "last_reset_detected_at": quota.get("last_reset_detected_at"),
        }


class TadoCloudPlannedCalls(CoordinatorEntity, SensorEntity):
    """Projected Tado Cloud API calls per day at the configured sync interval."""

    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_icon = "mdi:cloud-refresh-outline"
    _attr_translation_key = "cloud_planned_calls"
    _attr_suggested_display_precision = 1

    def __init__(self, coordinator, device_data):
        super().__init__(coordinator)
        self._device_id = device_data.get("device_id") or device_data.get("id")
        self._attr_unique_id = f"tado_local_cloud_planned_calls_{self._device_id}"
        self._device_info_data = {"identifiers": {(DOMAIN, "device", self._device_id)}}

    @property
    def device_info(self):
        return self._device_info_data

    @property
    def native_value(self):
        cs = self.coordinator.data.get("cloud_sync", {}) if self.coordinator.data else {}
        calc = cs.get("calculation", {}) if isinstance(cs, dict) else {}
        return calc.get("configured_total_calls_per_day")


class TadoZoneHeatingToday(TadoZoneBaseSensor):
    """Active heating duration accumulated today for the zone."""

    _attr_device_class = SensorDeviceClass.DURATION
    _attr_state_class = SensorStateClass.TOTAL_INCREASING
    _attr_native_unit_of_measurement = UnitOfTime.MINUTES
    _attr_icon = "mdi:fire-circle"
    _attr_translation_key = "heating_today"
    _attr_suggested_display_precision = 0

    def __init__(self, coordinator, zone_data):
        super().__init__(coordinator, zone_data)
        self._attr_unique_id = f"tado_local_heating_today_{self._zone_id}"

    @property
    def native_value(self):
        stats = self._get_zone().get("heating_stats")
        return stats.get("today_minutes", 0) if isinstance(stats, dict) else 0

    @property
    def extra_state_attributes(self):
        stats = self._get_zone().get("heating_stats")
        if not isinstance(stats, dict):
            return {}
        return {
            "last_24h_minutes": stats.get("last_24h_minutes", 0),
            "week_minutes": stats.get("week_minutes", 0),
        }


class TadoZoneHeatingWeek(TadoZoneBaseSensor):
    """Total heating duration over the last 7 days for the zone."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_device_class = SensorDeviceClass.DURATION
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfTime.MINUTES
    _attr_icon = "mdi:calendar-week"
    _attr_translation_key = "heating_week"
    _attr_suggested_display_precision = 0

    def __init__(self, coordinator, zone_data):
        super().__init__(coordinator, zone_data)
        self._attr_unique_id = f"tado_local_heating_week_{self._zone_id}"

    @property
    def native_value(self):
        stats = self._get_zone().get("heating_stats")
        return stats.get("week_minutes", 0) if isinstance(stats, dict) else 0


class TadoZoneManualOverride(TadoZoneBaseSensor):
    """Shows active Boost / timed / until-next-block override status for the zone."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_icon = "mdi:rocket-launch-outline"
    _attr_translation_key = "manual_override"

    def __init__(self, coordinator, zone_data):
        super().__init__(coordinator, zone_data)
        self._attr_unique_id = f"tado_local_manual_override_{self._zone_id}"

    @property
    def native_value(self):
        ov = self._get_zone().get("manual_override")
        if not isinstance(ov, dict) or not ov.get("active"):
            return "None"
        ov_type = ov.get("override_type", "override")
        temp = ov.get("target_temperature")
        temp_s = f" ({temp:.1f}°C)" if temp is not None else ""
        labels = {
            "boost": "Boost",
            "until_next_block": "Until Next Block",
            "timed": "Timed Override",
            "manual": "Manual Hold",
        }
        return f"{labels.get(ov_type, ov_type.title())}{temp_s}"

    @property
    def extra_state_attributes(self):
        ov = self._get_zone().get("manual_override")
        if not isinstance(ov, dict):
            return {"active": False}
        return ov


class TadoActiveScheduleProfile(CoordinatorEntity, SensorEntity):
    """Currently active named whole-house local schedule profile."""

    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_icon = "mdi:calendar-multiple-check"
    _attr_translation_key = "active_schedule_profile"

    def __init__(self, coordinator, device_data):
        super().__init__(coordinator)
        self._device_id = device_data.get("device_id") or device_data.get("id")
        self._attr_unique_id = f"tado_local_active_schedule_profile_{self._device_id}"
        self._device_info_data = {"identifiers": {(DOMAIN, "device", self._device_id)}}

    @property
    def device_info(self):
        return self._device_info_data

    @property
    def native_value(self):
        prof = self.coordinator.data.get("active_schedule_profile") if self.coordinator.data else None
        if isinstance(prof, dict) and prof.get("name"):
            return prof.get("name")
        return "None"

    @property
    def extra_state_attributes(self):
        prof = self.coordinator.data.get("active_schedule_profile") if self.coordinator.data else None
        if not isinstance(prof, dict):
            return {}
        return {
            "profile_id": prof.get("profile_id"),
            "description": prof.get("description"),
            "zone_count": prof.get("zone_count"),
            "block_count": prof.get("block_count"),
            "updated_at": prof.get("updated_at"),
        }


class TadoHealthScoreSensor(CoordinatorEntity, SensorEntity):
    """Composite 0-100 Home Health Score from Actionable Insights."""

    _attr_has_entity_name = True
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_icon = "mdi:heart-pulse"
    _attr_translation_key = "health_score"
    _attr_suggested_display_precision = 0

    def __init__(self, coordinator, device_data):
        super().__init__(coordinator)
        self._device_id = device_data.get("device_id") or device_data.get("id")
        self._attr_unique_id = f"tado_local_health_score_{self._device_id}"
        self._device_info_data = {"identifiers": {(DOMAIN, "device", self._device_id)}}

    @property
    def device_info(self):
        return self._device_info_data

    @property
    def native_value(self):
        ins = self.coordinator.data.get("insights") if self.coordinator.data else None
        if isinstance(ins, dict) and ins.get("health_score") is not None:
            return ins.get("health_score")
        st = self.coordinator.data.get("status", {}) if self.coordinator.data else {}
        return st.get("health_score", 100)

    @property
    def extra_state_attributes(self):
        ins = self.coordinator.data.get("insights") if self.coordinator.data else None
        if not isinstance(ins, dict):
            return {}
        return {
            "summary": ins.get("summary"),
            "top_severity": ins.get("top_severity"),
            "total_active": ins.get("total_active", 0),
            "counts": ins.get("counts"),
            "weekly_digest": ins.get("weekly_digest"),
        }


class TadoActiveInsightsSensor(CoordinatorEntity, SensorEntity):
    """Count and details of active deduplicated Actionable Insights."""

    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_icon = "mdi:lightbulb-alert-outline"
    _attr_translation_key = "active_insights"
    _attr_suggested_display_precision = 0

    def __init__(self, coordinator, device_data):
        super().__init__(coordinator)
        self._device_id = device_data.get("device_id") or device_data.get("id")
        self._attr_unique_id = f"tado_local_active_insights_{self._device_id}"
        self._device_info_data = {"identifiers": {(DOMAIN, "device", self._device_id)}}

    @property
    def device_info(self):
        return self._device_info_data

    @property
    def native_value(self):
        ins = self.coordinator.data.get("insights") if self.coordinator.data else None
        if isinstance(ins, dict):
            return ins.get("total_active", 0)
        st = self.coordinator.data.get("status", {}) if self.coordinator.data else {}
        return st.get("active_insights", 0)

    @property
    def extra_state_attributes(self):
        ins = self.coordinator.data.get("insights") if self.coordinator.data else None
        if not isinstance(ins, dict):
            return {}
        return {
            "summary": ins.get("summary"),
            "insights": ins.get("insights", []),
        }


class TadoSuppressedWritesSensor(CoordinatorEntity, SensorEntity):
    """Number of redundant HomeKit writes prevented by Smart Action Guard."""

    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_state_class = SensorStateClass.TOTAL_INCREASING
    _attr_icon = "mdi:shield-sync-outline"
    _attr_translation_key = "suppressed_writes"
    _attr_suggested_display_precision = 0

    def __init__(self, coordinator, device_data):
        super().__init__(coordinator)
        self._device_id = device_data.get("device_id") or device_data.get("id")
        self._attr_unique_id = f"tado_local_suppressed_writes_{self._device_id}"
        self._device_info_data = {"identifiers": {(DOMAIN, "device", self._device_id)}}

    @property
    def device_info(self):
        return self._device_info_data

    @property
    def native_value(self):
        st = self.coordinator.data.get("status", {}) if self.coordinator.data else {}
        return st.get("suppressed_writes", 0)


class TadoZoneVttMoldSensor(TadoZoneBaseSensor):
    """Dynamic Finnish VTT mould growth index (0.0-6.0) per room."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_icon = "mdi:mushroom-outline"
    _attr_translation_key = "vtt_mold_index"
    _attr_suggested_display_precision = 2

    def __init__(self, coordinator, zone_data):
        super().__init__(coordinator, zone_data)
        self._attr_unique_id = f"tado_local_vtt_mold_{self._zone_id}"

    @property
    def native_value(self):
        hyg = self._get_zone().get("hygrothermal")
        if isinstance(hyg, dict):
            return hyg.get("vtt_index")
        return None

    @property
    def extra_state_attributes(self):
        hyg = self._get_zone().get("hygrothermal")
        if not isinstance(hyg, dict):
            return {}
        return {
            "vtt_risk": hyg.get("vtt_risk"),
            "vtt_dry_hours": hyg.get("vtt_dry_hours"),
            "operative_temp": hyg.get("operative_temp"),
            "operative_boost_c": hyg.get("operative_boost_c"),
            "operative_comp_enabled": hyg.get("operative_comp_enabled"),
        }


class TadoZoneHoursSinceAiredSensor(TadoZoneBaseSensor):
    """Hours elapsed since last room airing (>=3 min window opening or manual mark)."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_device_class = SensorDeviceClass.DURATION
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfTime.HOURS
    _attr_icon = "mdi:window-open-variant"
    _attr_translation_key = "hours_since_aired"
    _attr_suggested_display_precision = 1

    def __init__(self, coordinator, zone_data):
        super().__init__(coordinator, zone_data)
        self._attr_unique_id = f"tado_local_hours_since_aired_{self._zone_id}"

    @property
    def native_value(self):
        vent = self._get_zone().get("ventilation")
        if isinstance(vent, dict):
            return vent.get("hours_since_aired")
        return None

    @property
    def extra_state_attributes(self):
        vent = self._get_zone().get("ventilation")
        if not isinstance(vent, dict):
            return {}
        return {
            "last_aired_at": vent.get("last_aired_at"),
            "last_aired_duration_minutes": vent.get("last_aired_duration_minutes"),
            "aired_count_today": vent.get("aired_count_today"),
            "remind_after_hours": vent.get("remind_after_hours"),
            "ventilation_needed": vent.get("ventilation_needed"),
            "status": vent.get("status"),
        }


class TadoZoneEnergyTodaySensor(TadoZoneBaseSensor):
    """Estimated energy consumption today (kWh) per heating zone."""

    _attr_device_class = SensorDeviceClass.ENERGY
    _attr_state_class = SensorStateClass.TOTAL_INCREASING
    _attr_native_unit_of_measurement = UnitOfEnergy.KILO_WATT_HOUR
    _attr_icon = "mdi:lightning-bolt-outline"
    _attr_translation_key = "zone_energy_today"
    _attr_suggested_display_precision = 2

    def __init__(self, coordinator, zone_data):
        super().__init__(coordinator, zone_data)
        self._attr_unique_id = f"tado_local_zone_energy_today_{self._zone_id}"

    @property
    def native_value(self):
        eng = self._get_zone().get("energy")
        if isinstance(eng, dict):
            return eng.get("today_kwh")
        return None

    @property
    def extra_state_attributes(self):
        eng = self._get_zone().get("energy")
        if not isinstance(eng, dict):
            return {}
        return {
            "radiator_watts": eng.get("radiator_watts"),
            "active_watts": eng.get("active_watts"),
            "last_24h_kwh": eng.get("last_24h_kwh"),
            "week_kwh": eng.get("week_kwh"),
            "today_cost": eng.get("today_cost"),
            "week_cost": eng.get("week_cost"),
            "currency": eng.get("currency"),
        }


class TadoActiveHeatDemandSensor(CoordinatorEntity, SensorEntity):
    """Live total active thermal power demand across all radiators (W)."""

    _attr_has_entity_name = True
    _attr_device_class = SensorDeviceClass.POWER
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfPower.WATT
    _attr_icon = "mdi:radiator"
    _attr_translation_key = "active_heat_demand"
    _attr_suggested_display_precision = 0

    def __init__(self, coordinator, device_data):
        super().__init__(coordinator)
        self._device_id = device_data.get("device_id") or device_data.get("id")
        self._attr_unique_id = f"tado_local_active_heat_demand_{self._device_id}"
        self._device_info_data = {"identifiers": {(DOMAIN, "device", self._device_id)}}

    @property
    def device_info(self):
        return self._device_info_data

    @property
    def native_value(self):
        es = self.coordinator.data.get("energy_summary") if self.coordinator.data else None
        if isinstance(es, dict):
            return es.get("active_watts", 0)
        return 0

    @property
    def extra_state_attributes(self):
        es = self.coordinator.data.get("energy_summary") if self.coordinator.data else None
        if not isinstance(es, dict):
            return {}
        total_w = es.get("total_radiator_watts") or 0
        active_w = es.get("active_watts") or 0
        return {
            "total_radiator_watts": total_w,
            "active_ratio_pct": round((active_w / total_w) * 100, 1) if total_w > 0 else 0.0,
        }


class TadoEnergyTodaySensor(CoordinatorEntity, SensorEntity):
    """Total estimated heating energy today across the home (kWh)."""

    _attr_has_entity_name = True
    _attr_device_class = SensorDeviceClass.ENERGY
    _attr_state_class = SensorStateClass.TOTAL_INCREASING
    _attr_native_unit_of_measurement = UnitOfEnergy.KILO_WATT_HOUR
    _attr_icon = "mdi:meter-electric-outline"
    _attr_translation_key = "energy_today"
    _attr_suggested_display_precision = 2

    def __init__(self, coordinator, device_data):
        super().__init__(coordinator)
        self._device_id = device_data.get("device_id") or device_data.get("id")
        self._attr_unique_id = f"tado_local_energy_today_{self._device_id}"
        self._device_info_data = {"identifiers": {(DOMAIN, "device", self._device_id)}}

    @property
    def device_info(self):
        return self._device_info_data

    @property
    def native_value(self):
        es = self.coordinator.data.get("energy_summary") if self.coordinator.data else None
        if isinstance(es, dict):
            return es.get("today_kwh", 0.0)
        return 0.0

    @property
    def extra_state_attributes(self):
        es = self.coordinator.data.get("energy_summary") if self.coordinator.data else None
        if not isinstance(es, dict):
            return {}
        settings = es.get("settings") or {}
        return {
            "today_cost": es.get("today_cost"),
            "week_kwh": es.get("week_kwh"),
            "week_cost": es.get("week_cost"),
            "today_m3": es.get("today_m3"),
            "week_m3": es.get("week_m3"),
            "last_24h_kwh": es.get("last_24h_kwh"),
            "currency": settings.get("currency"),
            "energy_unit": settings.get("energy_unit"),
            "unit_price": settings.get("unit_price"),
            "calibration_factor": settings.get("calibration_factor"),
        }
