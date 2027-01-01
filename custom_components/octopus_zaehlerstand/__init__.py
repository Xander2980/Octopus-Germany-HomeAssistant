"""Octopus Germany: Zählerstand automatisch melden, Preis und Kontostand anzeigen."""
import datetime as dt
import logging

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse, callback
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.event import async_track_time_change
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from . import octopus_api as oa
from .const import DOMAIN
from .runner import Runner

_LOGGER = logging.getLogger(__name__)
PLATFORMS = ["sensor"]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
SCHEMA_MELDEN = vol.Schema({vol.Optional("datum"): cv.date, vol.Optional("senden"): cv.boolean})


async def async_setup(hass: HomeAssistant, config) -> bool:
    async def melden(call: ServiceCall):
        ergebnisse = {}
        for entry in hass.config_entries.async_loaded_entries(DOMAIN):
            runner, coordinator = entry.runtime_data
            ergebnisse[entry.title] = await runner.melden(call.data.get("datum"), call.data.get("senden"))
            await coordinator.async_request_refresh()
        return {"ergebnisse": ergebnisse}

    hass.services.async_register(DOMAIN, "melden", melden, schema=SCHEMA_MELDEN,
                                 supports_response=SupportsResponse.OPTIONAL)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    runner = Runner(hass, entry)

    async def laden():
        try:
            return await hass.async_add_executor_job(runner.uebersicht)
        except oa.CaptchaVerlangt as ex:  # ein neues Passwort hilft hier nicht
            raise UpdateFailed(str(ex)) from ex
        except oa.Anmeldefehler as ex:
            raise ConfigEntryAuthFailed(str(ex)) from ex
        except oa.OctopusFehler as ex:
            raise UpdateFailed(str(ex)) from ex

    coordinator = DataUpdateCoordinator(hass, _LOGGER, config_entry=entry, name=DOMAIN,
                                        update_method=laden,
                                        update_interval=dt.timedelta(hours=float(runner.optionen["abfrage_stunden"])))
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = (runner, coordinator)

    async def lauf(*_):
        if runner.optionen["senden"]:
            await runner.melden()
        await coordinator.async_request_refresh()

    @callback
    def beim_start(_hass):
        entry.async_create_background_task(hass, lauf(), f"{DOMAIN}_start")

    # zur eingestellten Uhrzeit, dazu die eingestellten Wiederholungen (0 = keine)
    zeit = runner.sendezeit
    plus = [int(runner.optionen[k]) for k in ("wiederholung_1", "wiederholung_2")]
    stunden = sorted({(zeit.hour + p) % 24 for p in [0, *plus]})
    entry.async_on_unload(async_track_time_change(hass, lauf, hour=stunden, minute=zeit.minute, second=0))
    entry.async_on_unload(async_at_started(hass, beim_start))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
