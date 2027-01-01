import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers import selector

from . import octopus_api as oa
from .const import DOMAIN, STANDARD


class Flow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input:
            client = oa.KrakenClient(email=user_input["email"], passwort=user_input["password"])
            try:
                await self.hass.async_add_executor_job(client.anmelden)
            except oa.Anmeldefehler:
                errors["base"] = "anmeldung"
            except oa.OctopusFehler:
                errors["base"] = "verbindung"
            else:
                await self.async_set_unique_id(user_input["email"].lower())
                self._abort_if_unique_id_configured()
                return self.async_create_entry(title="Octopus Germany", data=user_input)
        passwort = selector.TextSelector(selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD))
        return self.async_show_form(step_id="user", errors=errors, data_schema=vol.Schema(
            {vol.Required("email"): str, vol.Required("password"): passwort}))

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return Optionen()


class Optionen(config_entries.OptionsFlowWithReload):
    async def async_step_init(self, user_input=None):
        errors = {}
        if user_input is not None:
            if user_input["senden"] and not user_input.get("ha_sensor"):
                errors["ha_sensor"] = "sensor_fehlt"
            else:
                return self.async_create_entry(title="", data=user_input)
        jetzt = {**STANDARD, **self.config_entry.options, **(user_input or {})}
        sensor = selector.EntitySelector(selector.EntitySelectorConfig(domain="sensor"))

        def zahl(von, bis, schritt=1):
            return selector.NumberSelector(selector.NumberSelectorConfig(
                min=von, max=bis, step=schritt, mode=selector.NumberSelectorMode.BOX))

        tage = selector.SelectSelector(selector.SelectSelectorConfig(
            options=[{"value": str(t), "label": f"{t}."} for t in range(1, 32)]
            + [{"value": "letzter", "label": "Monatsletzter"}],
            multiple=True, mode=selector.SelectSelectorMode.DROPDOWN))

        felder = {
            "senden": bool,
            "stichtage": tage,
            "ablesezeit": selector.TimeSelector(),
            "uhrzeit": selector.TimeSelector(),
            "wiederholung_1": zahl(0, 23),
            "wiederholung_2": zahl(0, 23),
            "abfrage_stunden": zahl(1, 24),
            "ha_sensor": sensor,
            "ha_quellsensor": sensor,
            "max_alter_stunden": zahl(0.5, 48, 0.5),
            "max_kwh_pro_tag": zahl(1, 1000),
            "nachhol_tage": zahl(1, 31),
            "max_versuche": zahl(1, 50),
        }
        schema = {}
        for name, typ in felder.items():
            if typ is sensor:  # ohne Vorgabe: jeder wählt seine eigenen Sensoren
                schluessel = vol.Optional(name, description={"suggested_value": jetzt[name]})
            else:
                schluessel = vol.Required(name, default=jetzt[name])
            schema[schluessel] = typ
        return self.async_show_form(step_id="init", errors=errors, data_schema=vol.Schema(schema))
