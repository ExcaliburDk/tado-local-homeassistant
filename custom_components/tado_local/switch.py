import logging
from homeassistant.components.switch import SwitchEntity
from homeassistant.core import HomeAssistant
from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.const import EntityCategory

from .const import DOMAIN, MANUFACTURER, MASTER_DEVICE, format_model

_LOGGER = logging.getLogger(__name__)

SKILL_IDS = [
    ("open_window", "mdi:window-open-variant"),
    ("early_start", "mdi:clock-fast"),
    ("valve_exercise", "mdi:pipe-valve"),
    ("air_comfort", "mdi:air-filter"),
    ("care_protect", "mdi:shield-check-outline"),
]


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Set up Tado Local switches."""
    data = hass.data[DOMAIN][entry.entry_id]
    coordinator = data["coordinator"]
    base_url = data["base_url"]

    entities = []
    devices = coordinator.data.get("devices", []) if coordinator.data else []
    skills = coordinator.data.get("skills", {}) if coordinator.data else {}
    cloud_sync = coordinator.data.get("cloud_sync", {}) if coordinator.data else {}
    status_sync = (
        coordinator.data.get("status", {}).get("cloud_api", {}).get("sync_settings", {})
        if coordinator.data
        else {}
    )

    for device in devices:
        if device.get("device_type") == MASTER_DEVICE:
            entities.append(TadoAwayModeSwitch(coordinator, device, base_url))
            entities.append(TadoHolidayModeSwitch(coordinator, device, base_url))
            entities.append(TadoGuestModeSwitch(coordinator, device, base_url))
            if cloud_sync or status_sync:
                entities.append(TadoCloudAutoSyncSwitch(coordinator, device, base_url))
                entities.append(TadoCloudSyncDevicesSwitch(coordinator, device, base_url))
                entities.append(TadoCloudNightEconomySwitch(coordinator, device, base_url))
                entities.append(TadoCloudAutoThrottleSwitch(coordinator, device, base_url))
            if skills:
                if "early_start" in skills:
                    entities.append(TadoOptimalStopSwitch(coordinator, device, base_url))
                if "air_comfort" in skills:
                    entities.append(TadoOperativeComfortSwitch(coordinator, device, base_url))
                for skill_id, icon in SKILL_IDS:
                    if skill_id in skills:
                        entities.append(
                            TadoSkillToggleSwitch(coordinator, device, base_url, skill_id, icon)
                        )
            break

    zones = coordinator.data.get("zones", []) if coordinator.data else []
    for zone in zones:
        entities.append(TadoZoneLocalScheduleSwitch(coordinator, zone, base_url))
        entities.append(TadoZoneAwayScheduleSwitch(coordinator, zone, base_url))
        entities.append(TadoZoneGuestExemptSwitch(coordinator, zone, base_url))
        entities.append(TadoZoneOperativeCompSwitch(coordinator, zone, base_url))
        entities.append(TadoZoneChildLockSwitch(coordinator, zone, base_url))
        entities.append(TadoZoneExternalWindowSwitch(coordinator, zone, base_url))
        entities.append(TadoZoneExternalTempSwitch(coordinator, zone, base_url))

    async_add_entities(entities)


class TadoAwayModeSwitch(CoordinatorEntity, SwitchEntity):
    """Switch to toggle local Away Mode across all zones."""

    _attr_has_entity_name = True
    _attr_icon = "mdi:home-export-outline"
    _attr_translation_key = "away_mode"

    def __init__(self, coordinator, device_data, base_url):
        super().__init__(coordinator)
        self._device_id = device_data.get("device_id") or device_data.get("id")
        self._base_url = base_url
        self._attr_unique_id = f"tado_local_away_mode_{self._device_id}"
        self._device_info_data = {
            "identifiers": {(DOMAIN, "device", self._device_id)}
        }

    @property
    def device_info(self):
        return self._device_info_data

    @property
    def is_on(self) -> bool:
        if not self.coordinator.data:
            return False
        away_mode = self.coordinator.data.get("away_mode")
        if isinstance(away_mode, dict):
            return bool(away_mode.get("is_away", False))
        skills = self.coordinator.data.get("skills", {})
        if isinstance(skills, dict):
            away_skill = skills.get("away_mode", {})
            if isinstance(away_skill, dict):
                return bool(away_skill.get("config", {}).get("is_away", False))
        return False

    async def _set_away(self, is_away: bool) -> None:
        url = f"{self._base_url}/api/skills/away"
        session = async_get_clientsession(self.hass)
        try:
            async with session.post(url, json={"is_away": is_away}) as response:
                if response.status == 200:
                    await self.coordinator.async_request_refresh()
                else:
                    _LOGGER.error("Failed to set Away Mode=%s: %s", is_away, await response.text())
        except Exception as err:
            _LOGGER.error("Error setting Away Mode: %s", err)

    async def async_turn_on(self, **kwargs) -> None:
        await self._set_away(True)

    async def async_turn_off(self, **kwargs) -> None:
        await self._set_away(False)


class TadoSkillToggleSwitch(CoordinatorEntity, SwitchEntity):
    """Switch to enable/disable a global server skill."""

    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator, device_data, base_url, skill_id: str, icon: str):
        super().__init__(coordinator)
        self._device_id = device_data.get("device_id") or device_data.get("id")
        self._base_url = base_url
        self._skill_id = skill_id
        self._attr_icon = icon
        self._attr_translation_key = f"skill_{skill_id}"
        self._attr_unique_id = f"tado_local_skill_{skill_id}_{self._device_id}"
        self._device_info_data = {
            "identifiers": {(DOMAIN, "device", self._device_id)}
        }

    @property
    def device_info(self):
        return self._device_info_data

    @property
    def is_on(self) -> bool:
        skills = self.coordinator.data.get("skills", {}) if self.coordinator.data else {}
        skill = skills.get(self._skill_id, {}) if isinstance(skills, dict) else {}
        return bool(skill.get("enabled", False)) if isinstance(skill, dict) else False

    async def _toggle_skill(self, enabled: bool) -> None:
        url = f"{self._base_url}/api/skills/{self._skill_id}/toggle"
        session = async_get_clientsession(self.hass)
        try:
            async with session.post(url, json={"enabled": enabled}) as response:
                if response.status == 200:
                    await self.coordinator.async_request_refresh()
                else:
                    _LOGGER.error("Failed to toggle skill %s: %s", self._skill_id, await response.text())
        except Exception as err:
            _LOGGER.error("Error toggling skill %s: %s", self._skill_id, err)

    async def async_turn_on(self, **kwargs) -> None:
        await self._toggle_skill(True)

    async def async_turn_off(self, **kwargs) -> None:
        await self._toggle_skill(False)


class TadoZoneLocalScheduleSwitch(CoordinatorEntity, SwitchEntity):
    """Switch to enable/disable the local schedule engine for a zone."""

    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.CONFIG
    _attr_icon = "mdi:calendar-check"
    _attr_translation_key = "local_schedule"

    def __init__(self, coordinator, zone_data, base_url):
        super().__init__(coordinator)
        self._zone_id = zone_data.get("zone_id") or zone_data.get("id")
        self._zone_name = zone_data.get("name")
        self._tado_zone_id = zone_data.get("tado_zone_id", "")
        self._base_url = base_url
        self._attr_unique_id = f"tado_local_schedule_switch_{self._zone_id}"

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
    def is_on(self) -> bool:
        zones = self.coordinator.data.get("zones", []) if self.coordinator.data else []
        for zone in zones:
            zid = zone.get("zone_id") or zone.get("id")
            if zid == self._zone_id:
                return bool(zone.get("local_schedule_enabled", False))
        return False

    async def _set_schedule(self, enabled: bool) -> None:
        url = f"{self._base_url}/zones/{self._zone_id}/schedule/toggle"
        session = async_get_clientsession(self.hass)
        try:
            async with session.post(url, json={"enabled": enabled}) as response:
                if response.status == 200:
                    await self.coordinator.async_request_refresh()
                else:
                    _LOGGER.error("Failed toggling local schedule for zone %s: %s", self._zone_id, await response.text())
        except Exception as err:
            _LOGGER.error("Error toggling local schedule for zone %s: %s", self._zone_id, err)

    async def async_turn_on(self, **kwargs) -> None:
        await self._set_schedule(True)

    async def async_turn_off(self, **kwargs) -> None:
        await self._set_schedule(False)


class TadoCloudAutoSyncSwitch(CoordinatorEntity, SwitchEntity):
    """Switch to enable/disable automatic background Tado Cloud syncing."""

    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.CONFIG
    _attr_icon = "mdi:cloud-sync"
    _attr_translation_key = "cloud_auto_sync"

    def __init__(self, coordinator, device_data, base_url):
        super().__init__(coordinator)
        self._device_id = device_data.get("device_id") or device_data.get("id")
        self._base_url = base_url
        self._attr_unique_id = f"tado_local_cloud_auto_sync_{self._device_id}"
        self._device_info_data = {"identifiers": {(DOMAIN, "device", self._device_id)}}

    @property
    def device_info(self):
        return self._device_info_data

    @property
    def is_on(self) -> bool:
        if not self.coordinator.data:
            return False
        cs = self.coordinator.data.get("cloud_sync", {})
        if isinstance(cs, dict) and isinstance(cs.get("settings"), dict):
            return bool(cs["settings"].get("auto_sync_enabled", True))
        sync_settings = (
            self.coordinator.data.get("status", {})
            .get("cloud_api", {})
            .get("sync_settings", {})
        )
        return bool(sync_settings.get("auto_sync_enabled", True))

    async def _set_enabled(self, enabled: bool) -> None:
        url = f"{self._base_url}/api/cloud/sync"
        session = async_get_clientsession(self.hass)
        try:
            async with session.post(url, json={"auto_sync_enabled": enabled}) as response:
                if response.status == 200:
                    await self.coordinator.async_request_refresh()
                else:
                    _LOGGER.error("Failed toggling Cloud auto sync: %s", await response.text())
        except Exception as err:
            _LOGGER.error("Error toggling Cloud auto sync: %s", err)

    async def async_turn_on(self, **kwargs) -> None:
        await self._set_enabled(True)

    async def async_turn_off(self, **kwargs) -> None:
        await self._set_enabled(False)


class TadoCloudSyncDevicesSwitch(CoordinatorEntity, SwitchEntity):
    """Switch to toggle fetching deviceList on every dynamic sync (2 calls vs 1)."""

    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.CONFIG
    _attr_icon = "mdi:devices"
    _attr_translation_key = "cloud_sync_devices"

    def __init__(self, coordinator, device_data, base_url):
        super().__init__(coordinator)
        self._device_id = device_data.get("device_id") or device_data.get("id")
        self._base_url = base_url
        self._attr_unique_id = f"tado_local_cloud_sync_devices_{self._device_id}"
        self._device_info_data = {"identifiers": {(DOMAIN, "device", self._device_id)}}

    @property
    def device_info(self):
        return self._device_info_data

    @property
    def is_on(self) -> bool:
        if not self.coordinator.data:
            return False
        cs = self.coordinator.data.get("cloud_sync", {})
        if isinstance(cs, dict) and isinstance(cs.get("settings"), dict):
            return bool(cs["settings"].get("sync_devices_on_dynamic", True))
        sync_settings = (
            self.coordinator.data.get("status", {})
            .get("cloud_api", {})
            .get("sync_settings", {})
        )
        return bool(sync_settings.get("sync_devices_on_dynamic", True))

    async def _set_sync_devices(self, enabled: bool) -> None:
        url = f"{self._base_url}/api/cloud/sync"
        session = async_get_clientsession(self.hass)
        try:
            async with session.post(url, json={"sync_devices_on_dynamic": enabled}) as response:
                if response.status == 200:
                    await self.coordinator.async_request_refresh()
                else:
                    _LOGGER.error("Failed updating sync_devices_on_dynamic: %s", await response.text())
        except Exception as err:
            _LOGGER.error("Error updating sync_devices_on_dynamic: %s", err)

    async def async_turn_on(self, **kwargs) -> None:
        await self._set_sync_devices(True)

    async def async_turn_off(self, **kwargs) -> None:
        await self._set_sync_devices(False)


class TadoHolidayModeSwitch(CoordinatorEntity, SwitchEntity):
    """Switch to toggle local Holiday Mode across all zones."""

    _attr_has_entity_name = True
    _attr_icon = "mdi:airplane"
    _attr_translation_key = "holiday_mode"

    def __init__(self, coordinator, device_data, base_url):
        super().__init__(coordinator)
        self._device_id = device_data.get("device_id") or device_data.get("id")
        self._base_url = base_url
        self._attr_unique_id = f"tado_local_holiday_mode_{self._device_id}"
        self._device_info_data = {"identifiers": {(DOMAIN, "device", self._device_id)}}

    @property
    def device_info(self):
        return self._device_info_data

    @property
    def is_on(self) -> bool:
        hm = self.coordinator.data.get("holiday_mode") if self.coordinator.data else None
        return bool(isinstance(hm, dict) and hm.get("enabled", False))

    @property
    def extra_state_attributes(self):
        hm = self.coordinator.data.get("holiday_mode") if self.coordinator.data else None
        return hm if isinstance(hm, dict) else {}

    async def _set_holiday(self, enabled: bool) -> None:
        url = f"{self._base_url}/api/skills/holiday"
        session = async_get_clientsession(self.hass)
        try:
            async with session.post(url, json={"enabled": enabled, "clear_return_at": not enabled}) as response:
                if response.status == 200:
                    await self.coordinator.async_request_refresh()
                else:
                    _LOGGER.error("Failed setting Holiday Mode=%s: %s", enabled, await response.text())
        except Exception as err:
            _LOGGER.error("Error setting Holiday Mode: %s", err)

    async def async_turn_on(self, **kwargs) -> None:
        await self._set_holiday(True)

    async def async_turn_off(self, **kwargs) -> None:
        await self._set_holiday(False)


class TadoCloudNightEconomySwitch(CoordinatorEntity, SwitchEntity):
    """Switch to enable/disable the Night Economy Window for Cloud Sync."""

    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.CONFIG
    _attr_icon = "mdi:weather-night"
    _attr_translation_key = "cloud_night_economy"

    def __init__(self, coordinator, device_data, base_url):
        super().__init__(coordinator)
        self._device_id = device_data.get("device_id") or device_data.get("id")
        self._base_url = base_url
        self._attr_unique_id = f"tado_local_cloud_night_economy_{self._device_id}"
        self._device_info_data = {"identifiers": {(DOMAIN, "device", self._device_id)}}

    @property
    def device_info(self):
        return self._device_info_data

    @property
    def is_on(self) -> bool:
        cs = self.coordinator.data.get("cloud_sync", {}) if self.coordinator.data else {}
        settings = cs.get("settings", {}) if isinstance(cs, dict) else {}
        return bool(settings.get("night_economy_enabled", False))

    @property
    def extra_state_attributes(self):
        cs = self.coordinator.data.get("cloud_sync", {}) if self.coordinator.data else {}
        settings = cs.get("settings", {}) if isinstance(cs, dict) else {}
        return {
            "night_start": settings.get("night_start", "23:00"),
            "night_end": settings.get("night_end", "06:00"),
            "night_interval_minutes": settings.get("night_interval_minutes", 0),
        }

    async def _set_night(self, enabled: bool) -> None:
        url = f"{self._base_url}/api/cloud/sync"
        session = async_get_clientsession(self.hass)
        try:
            async with session.post(url, json={"night_economy_enabled": enabled}) as response:
                if response.status == 200:
                    await self.coordinator.async_request_refresh()
                else:
                    _LOGGER.error("Failed toggling Night Economy=%s: %s", enabled, await response.text())
        except Exception as err:
            _LOGGER.error("Error toggling Night Economy: %s", err)

    async def async_turn_on(self, **kwargs) -> None:
        await self._set_night(True)

    async def async_turn_off(self, **kwargs) -> None:
        await self._set_night(False)


class TadoZoneChildLockSwitch(CoordinatorEntity, SwitchEntity):
    """Switch to enable/disable hardware Child Lock on thermostats in a zone."""

    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.CONFIG
    _attr_icon = "mdi:lock-outline"
    _attr_translation_key = "child_lock"

    def __init__(self, coordinator, zone_data, base_url):
        super().__init__(coordinator)
        self._zone_id = zone_data.get("zone_id") or zone_data.get("id")
        self._zone_name = zone_data.get("name")
        self._tado_zone_id = zone_data.get("tado_zone_id", "")
        self._base_url = base_url
        self._attr_unique_id = f"tado_local_child_lock_{self._zone_id}"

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
    def is_on(self) -> bool:
        zones = self.coordinator.data.get("zones", []) if self.coordinator.data else []
        for zone in zones:
            zid = zone.get("zone_id") or zone.get("id")
            if zid == self._zone_id:
                lim = zone.get("limits")
                return bool(isinstance(lim, dict) and lim.get("child_lock", False))
        return False

    async def _set_lock(self, enabled: bool) -> None:
        url = f"{self._base_url}/zones/{self._zone_id}/limits"
        session = async_get_clientsession(self.hass)
        try:
            async with session.post(url, json={"child_lock": enabled}) as response:
                if response.status == 200:
                    await self.coordinator.async_request_refresh()
                else:
                    _LOGGER.error("Failed setting child lock for zone %s: %s", self._zone_id, await response.text())
        except Exception as err:
            _LOGGER.error("Error setting child lock for zone %s: %s", self._zone_id, err)

    async def async_turn_on(self, **kwargs) -> None:
        await self._set_lock(True)

    async def async_turn_off(self, **kwargs) -> None:
        await self._set_lock(False)


class TadoCloudAutoThrottleSwitch(CoordinatorEntity, SwitchEntity):
    """Switch to enable/disable Auto-Throttle protection below quota reserve."""

    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.CONFIG
    _attr_icon = "mdi:shield-speed"
    _attr_translation_key = "cloud_auto_throttle"

    def __init__(self, coordinator, device_data, base_url):
        super().__init__(coordinator)
        self._device_id = device_data.get("device_id") or device_data.get("id")
        self._base_url = base_url
        self._attr_unique_id = f"tado_local_cloud_auto_throttle_{self._device_id}"
        self._device_info_data = {"identifiers": {(DOMAIN, "device", self._device_id)}}

    @property
    def device_info(self):
        return self._device_info_data

    @property
    def is_on(self) -> bool:
        cs = self.coordinator.data.get("cloud_sync", {}) if self.coordinator.data else {}
        settings = cs.get("settings", {}) if isinstance(cs, dict) else {}
        return bool(settings.get("auto_throttle_enabled", True))

    async def _set_throttle(self, enabled: bool) -> None:
        url = f"{self._base_url}/api/cloud/sync"
        session = async_get_clientsession(self.hass)
        try:
            async with session.post(url, json={"auto_throttle_enabled": enabled}) as response:
                if response.status == 200:
                    await self.coordinator.async_request_refresh()
                else:
                    _LOGGER.error("Failed toggling Auto-Throttle=%s: %s", enabled, await response.text())
        except Exception as err:
            _LOGGER.error("Error toggling Auto-Throttle: %s", err)

    async def async_turn_on(self, **kwargs) -> None:
        await self._set_throttle(True)

    async def async_turn_off(self, **kwargs) -> None:
        await self._set_throttle(False)


class _TadoZoneExternalOptInSwitch(CoordinatorEntity, SwitchEntity):
    """Opt-in zone external sensor switch (disabled by default in Entity Registry)."""

    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.CONFIG
    _attr_entity_registry_enabled_default = False

    def __init__(self, coordinator, zone_data, base_url, field: str, key: str, icon: str):
        super().__init__(coordinator)
        self._zone_id = zone_data.get("zone_id") or zone_data.get("id")
        self._zone_name = zone_data.get("name")
        self._tado_zone_id = zone_data.get("tado_zone_id", "")
        self._base_url = base_url
        self._field = field
        self._attr_icon = icon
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
    def is_on(self) -> bool:
        zones = self.coordinator.data.get("zones", []) if self.coordinator.data else []
        for zone in zones:
            zid = zone.get("zone_id") or zone.get("id")
            if zid == self._zone_id:
                ext = zone.get("external_sensors")
                return bool(isinstance(ext, dict) and ext.get(self._field, False))
        return False

    async def _set_flag(self, enabled: bool) -> None:
        url = f"{self._base_url}/zones/{self._zone_id}/external/config"
        session = async_get_clientsession(self.hass)
        try:
            async with session.post(url, json={self._field: enabled}) as response:
                if response.status == 200:
                    await self.coordinator.async_request_refresh()
                else:
                    _LOGGER.error("Failed updating %s for zone %s: %s", self._field, self._zone_id, await response.text())
        except Exception as err:
            _LOGGER.error("Error updating %s for zone %s: %s", self._field, self._zone_id, err)

    async def async_turn_on(self, **kwargs) -> None:
        await self._set_flag(True)

    async def async_turn_off(self, **kwargs) -> None:
        await self._set_flag(False)


class TadoZoneExternalWindowSwitch(_TadoZoneExternalOptInSwitch):
    """Opt-in switch enabling external door/window contact pausing for the zone."""

    def __init__(self, coordinator, zone_data, base_url):
        super().__init__(
            coordinator, zone_data, base_url,
            "ext_window_enabled", "external_window_optin", "mdi:window-closed-variant",
        )


class TadoZoneExternalTempSwitch(_TadoZoneExternalOptInSwitch):
    """Opt-in switch enabling external room temperature offset calibration for the zone."""

    def __init__(self, coordinator, zone_data, base_url):
        super().__init__(
            coordinator, zone_data, base_url,
            "ext_temp_enabled", "external_temp_optin", "mdi:thermometer-probe",
        )


class TadoGuestModeSwitch(CoordinatorEntity, SwitchEntity):
    """Global switch to enable Guest Mode (keeps guest_exempt rooms warm when Away)."""

    _attr_has_entity_name = True
    _attr_icon = "mdi:account-multiple-check-outline"
    _attr_translation_key = "guest_mode"

    def __init__(self, coordinator, device_data, base_url):
        super().__init__(coordinator)
        self._device_id = device_data.get("device_id") or device_data.get("id")
        self._base_url = base_url
        self._attr_unique_id = f"tado_local_guest_mode_{self._device_id}"
        self._device_info_data = {"identifiers": {(DOMAIN, "device", self._device_id)}}

    @property
    def device_info(self):
        return self._device_info_data

    @property
    def is_on(self) -> bool:
        gm = self.coordinator.data.get("guest_mode") if self.coordinator.data else None
        if isinstance(gm, dict):
            return bool(gm.get("enabled", False))
        aw = self.coordinator.data.get("away_mode") if self.coordinator.data else None
        return bool(isinstance(aw, dict) and aw.get("guest_mode", False))

    async def _set_guest(self, enabled: bool) -> None:
        url = f"{self._base_url}/api/skills/guest"
        session = async_get_clientsession(self.hass)
        try:
            async with session.post(url, json={"enabled": enabled}) as resp:
                if resp.status == 200:
                    await self.coordinator.async_request_refresh()
                else:
                    _LOGGER.error("Failed toggling Guest Mode: %s", await resp.text())
        except Exception as err:
            _LOGGER.error("Error toggling Guest Mode: %s", err)

    async def async_turn_on(self, **kwargs) -> None:
        await self._set_guest(True)

    async def async_turn_off(self, **kwargs) -> None:
        await self._set_guest(False)


class TadoOptimalStopSwitch(CoordinatorEntity, SwitchEntity):
    """Toggle Optimal Stop (coast-in before cooler schedule transitions)."""

    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.CONFIG
    _attr_icon = "mdi:waves-arrow-right"
    _attr_translation_key = "optimal_stop"

    def __init__(self, coordinator, device_data, base_url):
        super().__init__(coordinator)
        self._device_id = device_data.get("device_id") or device_data.get("id")
        self._base_url = base_url
        self._attr_unique_id = f"tado_local_optimal_stop_{self._device_id}"
        self._device_info_data = {"identifiers": {(DOMAIN, "device", self._device_id)}}

    @property
    def device_info(self):
        return self._device_info_data

    @property
    def is_on(self) -> bool:
        skills = self.coordinator.data.get("skills", {}) if self.coordinator.data else {}
        es = skills.get("early_start", {}) if isinstance(skills, dict) else {}
        cfg = es.get("config", {}) if isinstance(es, dict) else {}
        return bool(cfg.get("optimal_stop_enabled", True))

    async def _set_opt(self, enabled: bool) -> None:
        url = f"{self._base_url}/api/skills/early_start/config"
        session = async_get_clientsession(self.hass)
        try:
            async with session.post(url, json={"config": {"optimal_stop_enabled": enabled}}) as resp:
                if resp.status == 200:
                    await self.coordinator.async_request_refresh()
                else:
                    _LOGGER.error("Failed toggling Optimal Stop: %s", await resp.text())
        except Exception as err:
            _LOGGER.error("Error toggling Optimal Stop: %s", err)

    async def async_turn_on(self, **kwargs) -> None:
        await self._set_opt(True)

    async def async_turn_off(self, **kwargs) -> None:
        await self._set_opt(False)


class TadoZoneGuestExemptSwitch(CoordinatorEntity, SwitchEntity):
    """Mark a room as Guest Exempt so it stays on Home schedule while Guest Mode is on."""

    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.CONFIG
    _attr_icon = "mdi:bed-outline"
    _attr_translation_key = "guest_exempt"

    def __init__(self, coordinator, zone_data, base_url):
        super().__init__(coordinator)
        self._zone_id = zone_data.get("zone_id") or zone_data.get("id")
        self._zone_name = zone_data.get("name")
        self._tado_zone_id = zone_data.get("tado_zone_id", "")
        self._base_url = base_url
        self._attr_unique_id = f"tado_local_guest_exempt_{self._zone_id}"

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
    def is_on(self) -> bool:
        zones = self.coordinator.data.get("zones", []) if self.coordinator.data else []
        for z in zones:
            if (z.get("zone_id") or z.get("id")) == self._zone_id:
                return bool(z.get("guest_exempt", False))
        return False

    async def _set_exempt(self, enabled: bool) -> None:
        url = f"{self._base_url}/zones/{self._zone_id}/presence"
        session = async_get_clientsession(self.hass)
        try:
            async with session.post(url, json={"guest_exempt": enabled}) as resp:
                if resp.status == 200:
                    await self.coordinator.async_request_refresh()
                else:
                    _LOGGER.error("Failed updating guest_exempt for zone %s: %s", self._zone_id, await resp.text())
        except Exception as err:
            _LOGGER.error("Error updating guest_exempt for zone %s: %s", self._zone_id, err)

    async def async_turn_on(self, **kwargs) -> None:
        await self._set_exempt(True)

    async def async_turn_off(self, **kwargs) -> None:
        await self._set_exempt(False)


class TadoZoneAwayScheduleSwitch(CoordinatorEntity, SwitchEntity):
    """Enable/disable dedicated Away Schedule for a zone."""

    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.CONFIG
    _attr_entity_registry_enabled_default = False
    _attr_icon = "mdi:calendar-export-outline"
    _attr_translation_key = "away_schedule"

    def __init__(self, coordinator, zone_data, base_url):
        super().__init__(coordinator)
        self._zone_id = zone_data.get("zone_id") or zone_data.get("id")
        self._zone_name = zone_data.get("name")
        self._tado_zone_id = zone_data.get("tado_zone_id", "")
        self._base_url = base_url
        self._attr_unique_id = f"tado_local_away_schedule_{self._zone_id}"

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
    def is_on(self) -> bool:
        zones = self.coordinator.data.get("zones", []) if self.coordinator.data else []
        for z in zones:
            if (z.get("zone_id") or z.get("id")) == self._zone_id:
                return bool(z.get("away_schedule_enabled", False))
        return False

    async def _set_away_sched(self, enabled: bool) -> None:
        url = f"{self._base_url}/zones/{self._zone_id}/schedule/away/toggle"
        session = async_get_clientsession(self.hass)
        try:
            async with session.post(url, json={"enabled": enabled}) as resp:
                if resp.status == 200:
                    await self.coordinator.async_request_refresh()
                else:
                    _LOGGER.error("Failed toggling away schedule for zone %s: %s", self._zone_id, await resp.text())
        except Exception as err:
            _LOGGER.error("Error toggling away schedule for zone %s: %s", self._zone_id, err)

    async def async_turn_on(self, **kwargs) -> None:
        await self._set_away_sched(True)

    async def async_turn_off(self, **kwargs) -> None:
        await self._set_away_sched(False)


class TadoOperativeComfortSwitch(CoordinatorEntity, SwitchEntity):
    """Global switch for Operative Temperature (T_op) cold-wall comfort compensation."""

    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.CONFIG
    _attr_icon = "mdi:home-thermometer-outline"
    _attr_translation_key = "operative_comfort_global"

    def __init__(self, coordinator, device_data, base_url):
        super().__init__(coordinator)
        self._device_id = device_data.get("device_id") or device_data.get("id")
        self._base_url = base_url
        self._attr_unique_id = f"tado_local_operative_comfort_global_{self._device_id}"
        self._device_info_data = {"identifiers": {(DOMAIN, "device", self._device_id)}}

    @property
    def device_info(self):
        return self._device_info_data

    @property
    def is_on(self) -> bool:
        skills = self.coordinator.data.get("skills", {}) if self.coordinator.data else {}
        ac = skills.get("air_comfort", {}) if isinstance(skills, dict) else {}
        cfg = ac.get("config", {}) if isinstance(ac, dict) else {}
        return bool(cfg.get("operative_comfort_enabled", False))

    async def _set_op(self, enabled: bool) -> None:
        url = f"{self._base_url}/api/skills/air_comfort/config"
        session = async_get_clientsession(self.hass)
        try:
            async with session.post(url, json={"config": {"operative_comfort_enabled": enabled}}) as resp:
                if resp.status == 200:
                    await self.coordinator.async_request_refresh()
                else:
                    _LOGGER.error("Failed toggling Operative Comfort: %s", await resp.text())
        except Exception as err:
            _LOGGER.error("Error toggling Operative Comfort: %s", err)

    async def async_turn_on(self, **kwargs) -> None:
        await self._set_op(True)

    async def async_turn_off(self, **kwargs) -> None:
        await self._set_op(False)


class TadoZoneOperativeCompSwitch(CoordinatorEntity, SwitchEntity):
    """Per-room switch for Operative Temperature (T_op) cold-wall comfort compensation."""

    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.CONFIG
    _attr_entity_registry_enabled_default = False
    _attr_icon = "mdi:thermometer-plus"
    _attr_translation_key = "operative_comp"

    def __init__(self, coordinator, zone_data, base_url):
        super().__init__(coordinator)
        self._zone_id = zone_data.get("zone_id") or zone_data.get("id")
        self._zone_name = zone_data.get("name")
        self._tado_zone_id = zone_data.get("tado_zone_id", "")
        self._base_url = base_url
        self._attr_unique_id = f"tado_local_operative_comp_{self._zone_id}"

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
    def is_on(self) -> bool:
        zones = self.coordinator.data.get("zones", []) if self.coordinator.data else []
        for z in zones:
            if (z.get("zone_id") or z.get("id")) == self._zone_id:
                hyg = z.get("hygrothermal")
                return bool(isinstance(hyg, dict) and hyg.get("operative_comp_enabled", False))
        return False

    async def _set_zone_op(self, enabled: bool) -> None:
        url = f"{self._base_url}/zones/{self._zone_id}/hygrothermal"
        session = async_get_clientsession(self.hass)
        try:
            async with session.post(url, json={"operative_comp_enabled": enabled}) as resp:
                if resp.status == 200:
                    await self.coordinator.async_request_refresh()
                else:
                    _LOGGER.error("Failed toggling operative comp for zone %s: %s", self._zone_id, await resp.text())
        except Exception as err:
            _LOGGER.error("Error toggling operative comp for zone %s: %s", self._zone_id, err)

    async def async_turn_on(self, **kwargs) -> None:
        await self._set_zone_op(True)

    async def async_turn_off(self, **kwargs) -> None:
        await self._set_zone_op(False)
