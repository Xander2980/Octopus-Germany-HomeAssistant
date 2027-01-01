from datetime import date

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN

STROM = (
    ("preis", "Strompreis", None, "EUR/kWh"),
    ("kontostand", "Kontostand Strom", SensorDeviceClass.MONETARY, "EUR"),
    ("letzter_stand", "Letzter Zählerstand bei Octopus", SensorDeviceClass.ENERGY, "kWh"),
    ("letzter_stand_am", "Datum des letzten Zählerstands", None, None),
    ("zaehlernummer", "Zählernummer", None, None),
    ("vertragsende", "Vertragsende", None, None),
)
GAS = (
    ("vertrag", "Vertrag", None, None),
    ("tarif", "Tarif", None, None),
    ("preis", "Preis", None, "EUR/kWh"),
    ("kontostand", "Kontostand", SensorDeviceClass.MONETARY, "EUR"),
    ("letzter_stand", "Letzter Zählerstand", SensorDeviceClass.GAS, "m³"),
    ("letzter_stand_am", "Datum des letzten Zählerstands", None, None),
    ("zaehlernummer", "Zählernummer", None, None),
    ("vertragsende", "Vertragsende", None, None),
)


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = entry.runtime_data[1]
    async_add_entities(OctopusSensor(coordinator, entry, False, *s) for s in STROM)
    gas = (coordinator.data or {}).get("gas")
    if gas:
        async_add_entities(OctopusSensor(coordinator, entry, True, *s) for s in GAS
                           # ein beendeter Vertrag hat keinen Preis
                           if s[0] != "preis" or gas["preis"] is not None)


class OctopusSensor(CoordinatorEntity, SensorEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator, entry, ist_gas, schluessel, name, klasse, einheit):
        super().__init__(coordinator)
        self.ist_gas = ist_gas
        self.schluessel = schluessel
        self._attr_name = name
        self._attr_device_class = klasse
        self._attr_native_unit_of_measurement = einheit
        zusatz = "_gas" if ist_gas else ""
        self._attr_unique_id = f"{entry.entry_id}{zusatz}_{schluessel}"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, f"{entry.entry_id}{zusatz}")},
                                            name="Octopus Gas" if ist_gas else "Octopus Strom",
                                            manufacturer="Octopus Energy Germany",
                                            entry_type=DeviceEntryType.SERVICE)

    @property
    def _daten(self):
        daten = self.coordinator.data or {}
        return (daten.get("gas") or {}) if self.ist_gas else daten

    @property
    def native_value(self):
        wert = self._daten.get(self.schluessel)
        # als Text, weil Home Assistant Datumswerte sonst als JJJJ-MM-TT anzeigt
        return wert.strftime("%d.%m.%Y") if isinstance(wert, date) else wert

    @property
    def extra_state_attributes(self):
        if self.schluessel == "preis" and not self.ist_gas:
            return {"tarif": self._daten.get("tarif")}
        return None
