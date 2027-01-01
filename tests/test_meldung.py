import datetime as dt
import sys
import tempfile
import types
import unittest
from pathlib import Path

# Paket ohne __init__ laden, damit die Tests ohne Home Assistant laufen
ORDNER = Path(__file__).resolve().parents[1] / "custom_components" / "octopus_zaehlerstand"
paket = types.ModuleType("oz")
paket.__path__ = [str(ORDNER)]
sys.modules["oz"] = paket

from oz import ablesetermine as at  # noqa: E402
from oz import ha_quelle, meldung, status as st  # noqa: E402
from oz import octopus_api as oa  # noqa: E402

UTC = dt.timezone.utc
TAG = dt.date(2026, 12, 31)


def stand(wert, tag=TAG):
    return {"value": str(wert), "wert": float(wert), "zeit": dt.datetime.combine(tag, dt.time(12), tzinfo=UTC),
            "origin": "CUSTOMER"}


class Kraken:
    def __init__(self, vorhanden=()):
        self.vorhanden, self.gesendet = list(vorhanden), []

    def kontonummer(self, vorgabe=None):
        return "konto"

    def zaehler_fuer(self, *_):
        return {"id": "1", "number": "Z", "malo": "M"}

    def staende(self, *_):
        return list(self.vorhanden)

    def obis_code(self, *_):
        return "1-0:1.8.0"

    def melden(self, konto, zaehler, datum, wert, obis):
        self.gesendet.append(wert)
        self.vorhanden.append(stand(wert, datum))
        return 1


class LaufTest(unittest.TestCase):
    def test_eigene_ablesezeit(self):
        zeiten = []
        lauf = self.lauf(Kraken(), senden=False)
        lauf.e = meldung.Einstellungen(ablesezeit=dt.time(12))
        lauf.ha_lesen = lambda stich: zeiten.append(stich) or 12679
        lauf.termin(TAG)
        self.assertEqual(zeiten, [dt.datetime(2026, 12, 31, 11, tzinfo=UTC)])

    def test_abgelehnte_anmeldung(self):
        for fehler, erwartet in ((oa.Anmeldefehler, True), (oa.CaptchaVerlangt, False)):
            kraken = Kraken()

            def abgelehnt(*_, fehler=fehler):
                raise fehler("abgelehnt")

            kraken.kontonummer = abgelehnt
            lauf = self.lauf(kraken)
            self.assertEqual(lauf.termin(TAG), meldung.Ergebnis.FEHLGESCHLAGEN)
            self.assertEqual(lauf.anmeldung_abgelehnt, erwartet)
            self.assertEqual(kraken.gesendet, [])

    def lauf(self, kraken, wert=12679, senden=True):
        ordner = tempfile.TemporaryDirectory()
        self.addCleanup(ordner.cleanup)
        return meldung.Lauf(ha_lesen=lambda _: wert, kraken=kraken,
                            status=st.Status(Path(ordner.name) / "s.json"),
                            einstellungen=meldung.Einstellungen(), senden=senden, ausgabe=lambda *_: None)

    def test_senden_probelauf_doppelt_unplausibel(self):
        for kraken, extra, erwartet, gesendet in (
                (Kraken(), {}, meldung.Ergebnis.GEMELDET, [12679]),
                (Kraken(), {"senden": False}, meldung.Ergebnis.PROBELAUF, []),
                (Kraken([stand(12679)]), {}, meldung.Ergebnis.SCHON_DA, []),
                (Kraken([stand(12441, dt.date(2026, 12, 15))]), {"wert": 12000}, meldung.Ergebnis.FEHLGESCHLAGEN, [])):
            self.assertEqual(self.lauf(kraken, **extra).termin(TAG), erwartet)
            self.assertEqual(kraken.gesendet, gesendet)


class Verlauf:
    """Wie HA: der Anfangswert trägt den Zeitpunkt des Abfragebeginns."""
    def __init__(self, geaendert):
        self.geaendert = geaendert

    def verlauf(self, entitaeten, start, ende):
        zeit = max(self.geaendert, start).isoformat()
        return {e: [{"state": "100", "last_changed": zeit, "attributes": {"unit_of_measurement": "kWh"}}]
                for e in entitaeten}


class QuelleTest(unittest.TestCase):
    stich = dt.datetime(2026, 12, 31, 22, 59, tzinfo=UTC)

    def test_frischer_wert(self):
        verlauf = Verlauf(self.stich - dt.timedelta(hours=1))
        self.assertEqual(ha_quelle.zaehlerstand_zum(verlauf, self.stich, "sensor.a", "sensor.b"), 100)

    def test_veralteter_wert_wird_erkannt(self):
        verlauf = Verlauf(self.stich - dt.timedelta(days=5))
        with self.assertRaises(ha_quelle.UngueltigerWert):
            ha_quelle.zaehlerstand_zum(verlauf, self.stich, "sensor.a", "sensor.b")


class UebersichtTest(unittest.TestCase):
    def test_preis_kontostand_vertrag(self):
        konto = {"ledgers": [{"ledgerType": "ELECTRICITY_LEDGER", "balance": -1234}],
                 "allProperties": [{"electricityMalos": [{"agreements": [
                     {"validFrom": "2023-05-03T22:00:00+00:00", "validTo": "2023-07-01T22:00:00+00:00",
                      "product": {"fullName": "alt"}, "unitRateGrossRateInformation": [{"grossRate": "36.8305"}]},
                     {"validFrom": "2026-12-14T23:00:00+00:00", "validTo": "2027-12-14T23:00:00+00:00",
                      "product": {"fullName": "neu"}, "unitRateGrossRateInformation": [{"grossRate": "33.5342"}]}]}]}]}
        e = oa.auswerten(konto, dt.datetime(2027, 1, 1, tzinfo=UTC))
        self.assertEqual((e["preis"], e["kontostand"], e["tarif"]), (0.335342, -12.34, "neu"))


class TerminTest(unittest.TestCase):
    def test_eigene_tage_und_uhrzeit(self):
        jetzt = dt.datetime(2027, 1, 2, 6, 0, tzinfo=UTC)
        self.assertEqual(at.faellige_termine(jetzt), [TAG])
        self.assertEqual(at.faellige_termine(jetzt, 7, ["1"], dt.time(6)), [dt.date(2027, 1, 1)])
        self.assertEqual(at.faellige_termine(jetzt, 7, ["1"], dt.time(8)), [])
        self.assertEqual(at.faellige_termine(jetzt, 7, []), [])
        self.assertEqual(at.stichzeitpunkt(TAG, dt.time(12)), dt.datetime(2026, 12, 31, 11, tzinfo=UTC))


class GasTest(unittest.TestCase):
    jetzt = dt.datetime(2027, 1, 1, tzinfo=UTC)

    def konto(self, ende):
        return {"ledgers": [{"ledgerType": "GAS_LEDGER", "balance": 0}], "allProperties": [
            {"gasMalos": [{"meters": [{"id": "1", "number": "G1"}], "agreements": [
                {"validFrom": "2023-10-31T23:00:00+00:00", "validTo": ende, "product": {"fullName": "neu"},
                 "unitRateGrossRateInformation": [{"grossRate": "10"}]},
                {"validFrom": "2021-10-31T23:00:00+00:00", "validTo": "2022-09-30T22:00:00+00:00",
                 "product": {"fullName": "alt"}}]}]}, {"gasMalos": []}]}

    def test_beendet_aktiv_ohne(self):
        e = oa.gas_auswerten(self.konto("2024-04-16T22:00:00+00:00"), self.jetzt)
        self.assertEqual((e["vertrag"], e["tarif"], e["preis"], e["zaehlernummer"]), ("beendet", "neu", None, "G1"))
        e = oa.gas_auswerten(self.konto(None), self.jetzt)
        self.assertEqual((e["vertrag"], e["preis"]), ("aktiv", 0.1))
        self.assertIsNone(oa.gas_auswerten({"allProperties": [{"gasMalos": []}]}, self.jetzt))


if __name__ == "__main__":
    unittest.main()
