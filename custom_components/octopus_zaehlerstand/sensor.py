from datetime import date

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN

SENSOREN = (
    ("preis", "Strompreis", None, "EUR/kWh"),
    ("kontostand", "Kontostand Strom", SensorDeviceClass.MONETARY, "EUR"),
    ("letzter_stand", "Letzter Zählerstand bei Octopus", SensorDeviceClass.ENERGY, "kWh"),
    ("letzter_stand_am", "Datum des letzten Zählerstands", None, None),
    ("vertragsende", "Vertragsende", None, None),
)


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = entry.runtime_data[1]
    async_add_entities(OctopusSensor(coordinator, entry, *s) for s in SENSOREN)


class OctopusSensor(CoordinatorEntity, SensorEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator, entry, schluessel, name, klasse, einheit):
        super().__init__(coordinator)
        self.schluessel = schluessel
        self._attr_name = name
        self._attr_device_class = klasse
        self._attr_native_unit_of_measurement = einheit
        self._attr_unique_id = f"{entry.entry_id}_{schluessel}"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, entry.entry_id)}, name="Octopus",
                                            manufacturer="Octopus Energy Germany",
                                            entry_type=DeviceEntryType.SERVICE)

    @property
    def native_value(self):
        wert = (self.coordinator.data or {}).get(self.schluessel)
        # als Text, weil Home Assistant Datumswerte sonst als JJJJ-MM-TT anzeigt
        return wert.strftime("%d.%m.%Y") if isinstance(wert, date) else wert

    @property
    def extra_state_attributes(self):
        if self.schluessel == "preis":
            return {"tarif": self.coordinator.data.get("tarif")}
        return None
