"""Verbindet die Meldelogik mit Home Assistant."""
import asyncio
import datetime as dt
import logging
from pathlib import Path

from homeassistant.components import persistent_notification
from homeassistant.components.recorder import get_instance
from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util

from . import ablesetermine as at
from . import ha_quelle, meldung
from . import octopus_api as oa
from . import status as st
from .const import DOMAIN, HINWEIS_ID, STANDARD
from .verlauf import Verlauf


class Runner:
    def __init__(self, hass, entry):
        self.hass = hass
        self.entry = entry
        self.sperre = asyncio.Lock()
        self.ordner = Path(hass.config.path(DOMAIN))

    @property
    def optionen(self):
        return {**STANDARD, **self.entry.options}

    @property
    def sendezeit(self):
        return dt.time.fromisoformat(self.optionen["uhrzeit"])

    @property
    def ablesezeit(self):
        return dt.time.fromisoformat(self.optionen["ablesezeit"])

    def client(self):
        return oa.KrakenClient(email=self.entry.data["email"], passwort=self.entry.data["password"])

    async def melden(self, datum=None, senden=None):
        o = self.optionen
        senden = o["senden"] if senden is None else senden
        if not o.get("ha_sensor"):
            raise HomeAssistantError("Kein Zählerstand-Sensor gewählt (Integration → Konfigurieren)")
        jetzt = dt_util.utcnow()
        if datum and at.sendezeitpunkt(datum, self.sendezeit) > jetzt:
            raise HomeAssistantError(
                f"{datum:%d.%m.%Y} kann erst am Folgetag ab {self.sendezeit:%H:%M} Uhr gemeldet werden")
        async with self.sperre:
            termine = [datum] if datum else at.faellige_termine(
                jetzt, int(o["nachhol_tage"]), o["stichtage"], self.sendezeit)
            werte = {}
            for tag in termine:
                stich = at.stichzeitpunkt(tag, self.ablesezeit)
                try:
                    werte[stich] = await get_instance(self.hass).async_add_executor_job(
                        ha_quelle.zaehlerstand_zum, Verlauf(self.hass), stich,
                        o["ha_sensor"], o["ha_quellsensor"], float(o["max_alter_stunden"]))
                except ha_quelle.UngueltigerWert as ex:
                    werte[stich] = ex
            ergebnisse, abgelehnt = await self.hass.async_add_executor_job(
                self._lauf, termine, werte, senden, datum is not None, jetzt)
        if abgelehnt:
            self.entry.async_start_reauth(self.hass)
        return {tag.isoformat(): ergebnis for tag, ergebnis in ergebnisse.items()}

    def _hinweis(self, titel, text):
        self.hass.loop.call_soon_threadsafe(
            persistent_notification.async_create, self.hass, text, titel, HINWEIS_ID)

    def _lauf(self, termine, werte, senden, neu_versuchen, jetzt):
        o = self.optionen
        self.ordner.mkdir(exist_ok=True)

        def lesen(stich):
            wert = werte[stich]
            if isinstance(wert, Exception):
                raise wert
            return wert

        lauf = meldung.Lauf(
            ha_lesen=lesen,
            kraken=self.client(),
            status=st.Status(self.ordner / "status.json"),
            einstellungen=meldung.Einstellungen(
                max_kwh_pro_tag=float(o["max_kwh_pro_tag"]),
                nachhol_tage=int(o["nachhol_tage"]),
                max_versuche=int(o["max_versuche"]),
                ablesezeit=self.ablesezeit),
            senden=senden,
            hinweis=self._hinweis,
            protokoll=lambda **f: st.protokolliere(self.ordner / "protokoll.jsonl", **f),
            ausgabe=self._log,
        )
        if senden:
            lauf.verpasste_pruefen(jetzt)
        ergebnisse = lauf.run(termine, None, neu_versuchen=neu_versuchen)
        return ergebnisse, lauf.anmeldung_abgelehnt

    def _log(self, text):
        logging.getLogger(__package__).info("%s", text)

    def uebersicht(self):
        """Kontostand, Preis und letzter Stand bei Octopus (blockierend)."""
        client = self.client()
        konto = client.kontonummer()
        jetzt = dt.datetime.now(dt.timezone.utc)
        daten = client.uebersicht(konto, jetzt)
        daten["letzter_stand"] = daten["letzter_stand_am"] = daten["zaehlernummer"] = None
        try:
            zaehler = client.zaehler_fuer(konto, jetzt.astimezone(at.BERLIN).date())
            daten["zaehlernummer"] = zaehler["number"]
            staende = client.staende(konto, zaehler["id"], jetzt - dt.timedelta(days=400), jetzt)
        except oa.KeinLieferzeitraum:
            staende = []
        if staende:
            daten["letzter_stand"] = staende[-1]["wert"]
            daten["letzter_stand_am"] = staende[-1]["zeit"].astimezone(at.BERLIN).date()
        try:
            daten["gas"] = client.gas(konto, jetzt)
        except oa.OctopusFehler as ex:  # Gas darf den Strom-Teil nie ausfallen lassen
            logging.getLogger(__package__).warning("Gasdaten nicht lesbar: %s", ex)
            daten["gas"] = None
        return daten
