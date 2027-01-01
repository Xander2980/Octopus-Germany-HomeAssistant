"""Historischen Zählerstand aus Home Assistant lesen (Wert zum Stichzeitpunkt 23:59 Uhr)."""
import datetime as dt
import json
import math
import urllib.error
import urllib.parse
import urllib.request


class DienstNichtErreichbar(Exception):
    """Vorübergehender Fehler: später erneut versuchen."""


class UngueltigerWert(Exception):
    """Kein verlässlicher Zählerstand vorhanden (veraltet, unbekannt, falsche Einheit)."""


def _zeit(text):
    return dt.datetime.fromisoformat(text.replace("Z", "+00:00"))


def _zahl(state):
    try:
        wert = float(state)
    except (TypeError, ValueError):
        return None
    return wert if math.isfinite(wert) else None


class HomeAssistant:
    def __init__(self, url, token, timeout=20):
        self.url = url.rstrip("/")
        self.token = token
        self.timeout = timeout

    def request(self, pfad, daten=None):
        req = urllib.request.Request(
            self.url + pfad,
            data=json.dumps(daten).encode() if daten is not None else None,
            headers={"Authorization": f"Bearer {self.token}", "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                return json.loads(r.read() or b"null")
        except urllib.error.HTTPError as e:
            if e.code in (401, 403):
                raise UngueltigerWert(f"Home Assistant lehnt den Token ab (HTTP {e.code})") from e
            raise DienstNichtErreichbar(f"Home Assistant antwortet mit HTTP {e.code}") from e
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            raise DienstNichtErreichbar(f"Home Assistant nicht erreichbar: {e}") from e

    def verlauf(self, entitaeten, start, ende):
        """Zustände der Entitäten zwischen start und ende, inkl. Zustand zum Startzeitpunkt."""
        pfad = ("/api/history/period/" + urllib.parse.quote(start.isoformat())
                + "?filter_entity_id=" + ",".join(entitaeten)
                + "&end_time=" + urllib.parse.quote(ende.isoformat())
                + "&minimal_response")
        antwort = self.request(pfad) or []
        ergebnis = {e: [] for e in entitaeten}
        for liste in antwort:
            if liste:
                eid = liste[0].get("entity_id")
                if eid in ergebnis:
                    ergebnis[eid] = liste
        return ergebnis

    def hinweis(self, titel, text, notification_id="octopus_zaehlerstand"):
        self.request("/api/services/persistent_notification/create",
                     {"title": titel, "message": text, "notification_id": notification_id})


def zaehlerstand_zum(ha, stichzeit, sensor, quellsensor=None, max_alter_stunden=3.0):
    """Zählerstand (kWh, abgerundet auf ganze kWh) zum Stichzeitpunkt.

    Der Wert ist der letzte gültige Zustand von `sensor` bis einschließlich `stichzeit`.
    Ob der Lesekopf zu dem Zeitpunkt noch lieferte, wird am `quellsensor` geprüft
    (der sich bei jedem Verbrauch ändert): seine letzte Änderung darf höchstens
    max_alter_stunden vor dem Stichzeitpunkt liegen.
    """
    # Der Verlauf stempelt den Anfangswert auf den Abfragebeginn. Deshalb etwas früher beginnen,
    # sonst gilt ein lange unveränderter Wert nie als veraltet.
    start = stichzeit - dt.timedelta(hours=max_alter_stunden, minutes=5)
    entitaeten = [sensor] + ([quellsensor] if quellsensor and quellsensor != sensor else [])
    verlauf = ha.verlauf(entitaeten, start, stichzeit)

    zustaende = [z for z in verlauf[sensor] if _zeit(z["last_changed"]) <= stichzeit]
    gueltig = [z for z in zustaende if _zahl(z.get("state")) is not None]
    if not gueltig:
        letzter = zustaende[-1]["state"] if zustaende else "kein Verlauf"
        raise UngueltigerWert(f"{sensor} hat zum {stichzeit:%d.%m.%Y %H:%M} UTC keinen gültigen Wert ({letzter})")
    wert = _zahl(gueltig[-1]["state"])

    einheit = ((verlauf[sensor][0].get("attributes") or {}).get("unit_of_measurement") or "").strip()
    if einheit == "Wh":
        wert /= 1000
    elif einheit != "kWh":
        raise UngueltigerWert(f"{sensor} hat die Einheit {einheit!r}, erwartet kWh oder Wh")

    pruef = quellsensor or sensor
    pruef_zustaende = [z for z in verlauf[pruef] if _zeit(z["last_changed"]) <= stichzeit
                       and _zahl(z.get("state")) is not None]
    if not pruef_zustaende:
        raise UngueltigerWert(f"{pruef} lieferte vor dem Stichzeitpunkt keine Werte")
    letzte_aenderung = max(_zeit(z["last_changed"]) for z in pruef_zustaende)
    if stichzeit - letzte_aenderung > dt.timedelta(hours=max_alter_stunden):
        raise UngueltigerWert(f"{pruef} ist veraltet: letzte Änderung {letzte_aenderung:%d.%m.%Y %H:%M} UTC")

    if wert < 0:
        raise UngueltigerWert(f"Negativer Zählerstand {wert}")
    return math.floor(wert + 1e-9)
