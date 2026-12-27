"""Select platform for Tado Local (room presence and valve control mode)."""
import logging
from homeassistant.components.select import SelectEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import DOMAIN, MANUFACTURER, format_model

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Set up Tado Local select entities."""
    data = hass.data[DOMAIN][entry.entry_id]
    coordinator = data["coordinator"]
    base_url = data["base_url"]

    entities = []
    zones = coordinator.data.get("zones", []) if coordinator.data else []
    for zone in zones:
        entities.append(TadoZonePresenceSelect(coordinator, zone, base_url))
        entities.append(TadoZoneValveControlModeSelect(coordinator, zone, base_url))

    async_add_entities(entities)


class _TadoZoneBaseSelect(CoordinatorEntity, SelectEntity):
    """Base class for per-zone select entities."""

    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator, zone_data, base_url):
        super().__init__(coordinator)
        self._zone_id = zone_data.get("zone_id") or zone_data.get("id")
        self._zone_name = zone_data.get("name")
        self._tado_zone_id = zone_data.get("tado_zone_id", "")
        self._base_url = base_url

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
        for z in zones:
            if (z.get("zone_id") or z.get("id")) == self._zone_id:
                return z
        return {}


class TadoZonePresenceSelect(_TadoZoneBaseSelect):
    """Select per-room occupancy mode ('follow_home', 'occupied', 'unoccupied')."""

    _attr_icon = "mdi:account-home-outline"
    _attr_translation_key = "zone_presence_mode"
    _attr_options = ["follow_home", "occupied", "unoccupied"]

    def __init__(self, coordinator, zone_data, base_url):
        super().__init__(coordinator, zone_data, base_url)
        self._attr_unique_id = f"tado_local_zone_presence_{self._zone_id}"

    @property
    def current_option(self) -> str:
        val = self._get_zone().get("presence_mode") or "follow_home"
        return val if val in self._attr_options else "follow_home"

    async def async_select_option(self, option: str) -> None:
        url = f"{self._base_url}/zones/{self._zone_id}/presence"
        session = async_get_clientsession(self.hass)
        try:
            async with session.post(url, json={"presence_mode": option}) as resp:
                if resp.status == 200:
                    await self.coordinator.async_request_refresh()
                else:
                    _LOGGER.error("Failed setting zone %s presence=%s: %s", self._zone_id, option, await resp.text())
        except Exception as err:
            _LOGGER.error("Error setting zone %s presence: %s", self._zone_id, err)


class TadoZoneValveControlModeSelect(_TadoZoneBaseSelect):
    """Select external room thermometer compensation mode ('offset' vs 'valve_target')."""

    _attr_icon = "mdi:valve"
    _attr_translation_key = "valve_control_mode"
    _attr_entity_registry_enabled_default = False
    _attr_options = ["offset", "valve_target"]

    def __init__(self, coordinator, zone_data, base_url):
        super().__init__(coordinator, zone_data, base_url)
        self._attr_unique_id = f"tado_local_valve_control_mode_{self._zone_id}"

    @property
    def current_option(self) -> str:
        ext = self._get_zone().get("external_sensors")
        val = ext.get("valve_control_mode") if isinstance(ext, dict) else "offset"
        return val if val in self._attr_options else "offset"

    async def async_select_option(self, option: str) -> None:
        url = f"{self._base_url}/zones/{self._zone_id}/external/config"
        session = async_get_clientsession(self.hass)
        try:
            async with session.post(url, json={"valve_control_mode": option}) as resp:
                if resp.status == 200:
                    await self.coordinator.async_request_refresh()
                else:
                    _LOGGER.error("Failed setting zone %s valve mode=%s: %s", self._zone_id, option, await resp.text())
        except Exception as err:
            _LOGGER.error("Error setting zone %s valve mode: %s", self._zone_id, err)
