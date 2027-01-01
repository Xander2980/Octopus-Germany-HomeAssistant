"""Schlanker Client für die Kraken-GraphQL-API von Octopus Energy Deutschland (nur Standardbibliothek).

Der Token wird nur im Speicher gehalten und nie ausgegeben.
"""
import datetime as dt
import json
import urllib.error
import urllib.request
from zoneinfo import ZoneInfo

API_URL = "https://api.oeg-kraken.energy/v1/graphql/"
BERLIN = ZoneInfo("Europe/Berlin")
STANDARD_OBIS = "1-1:1.8.0"


class OctopusFehler(Exception):
    """Basis aller Fehler aus der API."""

    def __init__(self, text, code=None):
        super().__init__(text + (f" [{code}]" if code else ""))
        self.code = code


class Voruebergehend(OctopusFehler):
    """Netz, Zeitüberschreitung, 5xx, Ratenbegrenzung, interner Kraken-Fehler: später erneut versuchen."""


class Zeitueberschreitung(Voruebergehend):
    """Antwort blieb aus: Ob eine Mutation angekommen ist, ist unbekannt."""


class Anmeldefehler(OctopusFehler):
    """Zugangsdaten falsch, API-Zugang gesperrt oder Token abgelehnt."""


class CaptchaVerlangt(Anmeldefehler):
    """Octopus verlangt ein CAPTCHA oder einen zweiten Faktor: wird bewusst nicht umgangen."""


class Dauerhaft(OctopusFehler):
    """Fachlicher Fehler (ungültige Daten, Zähler ohne MaLo …): Wiederholen hilft nicht."""


class KeinLieferzeitraum(OctopusFehler):
    """Für das Ablesedatum gibt es (noch) keine Stromlieferung durch Octopus."""


ANMELDE_CODES = {"KT-CT-1111", "KT-CT-1112", "KT-CT-1124", "KT-CT-1134", "KT-CT-1135", "KT-CT-11334"}
VORUEBERGEHEND_CODES = {"KT-DE-6413", "KT-CT-1199"}

Q_LOGIN = """mutation Login($input: ObtainJSONWebTokenInput!) {
  obtainKrakenToken(input: $input) { token }
}"""

Q_KONTEN = """query Konten { viewer { accounts { number status } } }"""

Q_KONTO = """query Konto($konto: String!) {
  account(accountNumber: $konto) {
    number
    status
    properties {
      id
      electricityMalos {
        maloNumber
        meloNumber
        firstDayOfSupply
        lastDayOfSupply
        meter { id number }
      }
    }
  }
}"""

Q_UEBERSICHT = """query Uebersicht($konto: String!) {
  account(accountNumber: $konto) {
    ledgers { ledgerType balance }
    allProperties {
      electricityMalos {
        agreements { validFrom validTo product { fullName } unitRateGrossRateInformation { grossRate } }
      }
    }
  }
}"""

Q_GAS = """query Gas($konto: String!) {
  account(accountNumber: $konto) {
    ledgers { ledgerType balance }
    allProperties {
      gasMalos {
        agreements { validFrom validTo product { fullName } unitRateGrossRateInformation { grossRate } }
        meters { id number }
      }
    }
  }
}"""

Q_GAS_STAENDE = """query GasStaende($konto: String!, $zaehler: ID!) {
  gasMeterReadings(accountNumber: $konto, meterId: $zaehler, first: 100) {
    edges { node { value readAt } }
  }
}"""

Q_REGISTER = """query Register($konto: String!, $zaehler: ID!) {
  electricityMeterReadingsByRegister(accountNumber: $konto, meterId: $zaehler) {
    registers { obisCode registerType activeFrom activeTo }
  }
}"""

Q_STAENDE = """query Staende($konto: String!, $zaehler: ID!, $von: DateTime, $bis: DateTime) {
  electricityMeterReadings(accountNumber: $konto, meterId: $zaehler, readFrom: $von, readTo: $bis, last: 100) {
    edges { node { value readAt registerObisCode typeOfRead origin status } }
  }
}"""

Q_MELDEN = """mutation Melden($input: ReadingsInput!) {
  createElectricityMeterReadings(input: $input) { readingDate numberOfReadingsCreated }
}"""


def _datum(text):
    return dt.date.fromisoformat(text[:10]) if text else None


def _zeit(text):
    return dt.datetime.fromisoformat(text.replace("Z", "+00:00"))


class KrakenClient:
    def __init__(self, email=None, passwort=None, api_key=None, url=API_URL, timeout=30):
        if not api_key and not (email and passwort):
            raise Anmeldefehler("Weder OCTOPUS_API_KEY noch OCTOPUS_EMAIL/OCTOPUS_PASSWORT gesetzt")
        self._email, self._passwort, self._api_key = email, passwort, api_key
        self.url = url
        self.timeout = timeout
        self._token = None

    # --- Transport -------------------------------------------------------
    def _post(self, query, variablen, mit_token=True):
        kopf = {"Content-Type": "application/json", "Accept": "application/json",
                "User-Agent": "octopus-zaehlerstand-ha"}
        if mit_token:
            kopf["Authorization"] = self._token
        req = urllib.request.Request(self.url, data=json.dumps({"query": query, "variables": variablen}).encode(),
                                     headers=kopf, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                antwort = json.loads(r.read())
        except urllib.error.HTTPError as e:
            try:
                antwort = json.loads(e.read())
            except Exception:  # noqa: BLE001
                antwort = None
            if not (antwort and antwort.get("errors")):
                if e.code == 429 or e.code >= 500:
                    raise Voruebergehend(f"Octopus antwortet mit HTTP {e.code}") from e
                if e.code in (401, 403):
                    raise Anmeldefehler(f"Octopus lehnt die Anfrage ab (HTTP {e.code})") from e
                raise Dauerhaft(f"Octopus antwortet mit HTTP {e.code}") from e
        except TimeoutError as e:
            raise Zeitueberschreitung("Keine Antwort von Octopus (Zeitüberschreitung)") from e
        except urllib.error.URLError as e:
            if isinstance(e.reason, TimeoutError):
                raise Zeitueberschreitung("Keine Antwort von Octopus (Zeitüberschreitung)") from e
            raise Voruebergehend(f"Octopus nicht erreichbar: {e.reason}") from e
        except OSError as e:
            raise Voruebergehend(f"Octopus nicht erreichbar: {e}") from e
        except json.JSONDecodeError as e:
            raise Voruebergehend("Octopus lieferte keine gültige JSON-Antwort") from e

        if antwort.get("errors"):
            raise self._fehler(antwort["errors"][0])
        return antwort.get("data") or {}

    @staticmethod
    def _fehler(err):
        ext = err.get("extensions") or {}
        code = ext.get("errorCode")
        text = err.get("message", "Unbekannter Fehler")
        details = " ".join(str(d.get("message", d)) for d in (ext.get("validationErrors") or []))
        gesamt = f"{text} {details}".strip()
        if "captcha" in gesamt.lower() or "mfa" in gesamt.lower() or "two-factor" in gesamt.lower():
            return CaptchaVerlangt(f"Octopus verlangt eine zusätzliche Bestätigung: {gesamt}", code)
        if code in ANMELDE_CODES or ext.get("errorType") in ("AUTHORIZATION", "AUTHENTICATION"):
            return Anmeldefehler(f"Anmeldung bei Octopus fehlgeschlagen: {gesamt}", code)
        if code in VORUEBERGEHEND_CODES or "too many" in gesamt.lower():
            return Voruebergehend(f"Octopus vorübergehend gestört: {gesamt}", code)
        return Dauerhaft(f"Octopus meldet: {gesamt}", code)

    def _anfrage(self, query, variablen=None):
        if not self._token:
            self.anmelden()
        try:
            return self._post(query, variablen or {})
        except Anmeldefehler as e:
            if e.code not in ("KT-CT-1111", "KT-CT-1124"):  # nur abgelaufene/ungültige Token neu holen
                raise
            self._token = None
            self.anmelden()
            return self._post(query, variablen or {})

    # --- Fachliche Aufrufe ------------------------------------------------
    def anmelden(self):
        eingabe = {"APIKey": self._api_key} if self._api_key else {"email": self._email, "password": self._passwort}
        daten = self._post(Q_LOGIN, {"input": eingabe}, mit_token=False)
        token = (daten.get("obtainKrakenToken") or {}).get("token")
        if not token:
            raise Anmeldefehler("Octopus lieferte keinen Token")
        self._token = token

    def konten(self):
        return (self._anfrage(Q_KONTEN).get("viewer") or {}).get("accounts") or []

    def kontonummer(self, vorgabe=None):
        if vorgabe:
            return vorgabe
        aktiv = [k["number"] for k in self.konten() if k.get("status") not in ("CLOSED", "WITHDRAWN")]
        if len(aktiv) != 1:
            raise Dauerhaft(f"{len(aktiv)} Octopus-Konten gefunden – bitte OCTOPUS_KONTONUMMER in .env setzen")
        return aktiv[0]

    def konto(self, kontonummer):
        konto = self._anfrage(Q_KONTO, {"konto": kontonummer}).get("account")
        if not konto:
            raise Dauerhaft(f"Konto {kontonummer} nicht gefunden")
        return konto

    def uebersicht(self, kontonummer, jetzt):
        """Kontostand in Euro und der aktuell gültige Stromvertrag (Preis brutto in Euro je kWh)."""
        konto = self._anfrage(Q_UEBERSICHT, {"konto": kontonummer}).get("account") or {}
        return auswerten(konto, jetzt)

    def gas(self, kontonummer, jetzt):
        """Gasvertrag und letzter Gaszählerstand (nur lesen). None, wenn das Konto nie Gas hatte."""
        konto = self._anfrage(Q_GAS, {"konto": kontonummer}).get("account") or {}
        ergebnis = gas_auswerten(konto, jetzt)
        if ergebnis and ergebnis["zaehler_id"]:
            daten = self._anfrage(Q_GAS_STAENDE, {"konto": kontonummer, "zaehler": ergebnis["zaehler_id"]})
            knoten = [k["node"] for k in (daten.get("gasMeterReadings") or {}).get("edges") or []]
            knoten = [n for n in knoten if n.get("value") not in (None, "")]
            if knoten:
                letzter = max(knoten, key=lambda n: _zeit(n["readAt"]))
                ergebnis["letzter_stand"] = float(letzter["value"])
                ergebnis["letzter_stand_am"] = _zeit(letzter["readAt"]).astimezone(BERLIN).date()
        return ergebnis

    def zaehler_fuer(self, kontonummer, datum, zaehlernummer=None):
        """Zähler, über den Octopus am `datum` Strom liefert: dict(id, number, malo, ...)."""
        kandidaten, alle = [], []
        for objekt in self.konto(kontonummer).get("properties") or []:
            for malo in objekt.get("electricityMalos") or []:
                zaehler = malo.get("meter") or {}
                if not zaehler.get("id"):
                    continue
                if zaehlernummer and str(zaehler.get("number")) != str(zaehlernummer):
                    continue
                beginn = _datum(malo.get("firstDayOfSupply"))
                ende = _datum(malo.get("lastDayOfSupply"))
                eintrag = {"id": str(zaehler["id"]), "number": zaehler.get("number"),
                           "malo": malo.get("maloNumber"), "beginn": beginn, "ende": ende}
                alle.append(eintrag)
                if beginn and beginn <= datum and (ende is None or datum <= ende):
                    kandidaten.append(eintrag)
        if not kandidaten:
            zeitraeume = ", ".join(f"{z['number']}: {z['beginn']} bis {z['ende'] or 'offen'}" for z in alle) or "keine"
            raise KeinLieferzeitraum(f"Am {datum:%d.%m.%Y} liefert Octopus keinen Strom (Zähler: {zeitraeume})")
        if len({z["id"] for z in kandidaten}) > 1:
            raise Dauerhaft("Mehrere Zähler aktiv – bitte OCTOPUS_ZAEHLERNUMMER in .env setzen")
        return kandidaten[0]

    def obis_code(self, kontonummer, zaehler_id, datum):
        daten = self._anfrage(Q_REGISTER, {"konto": kontonummer, "zaehler": zaehler_id})
        register = (daten.get("electricityMeterReadingsByRegister") or {}).get("registers") or []
        aktiv = [r for r in register if r.get("obisCode")
                 and (_datum(r.get("activeFrom")) or dt.date.min) <= datum
                 and datum <= (_datum(r.get("activeTo")) or dt.date.max)]
        bezug = sorted({r["obisCode"] for r in aktiv if ":1.8." in r["obisCode"]})
        if len(bezug) > 1:
            raise Dauerhaft(f"Mehrere Bezugsregister ({', '.join(bezug)}) – Zweitarifzähler wird nicht unterstützt")
        return bezug[0] if bezug else STANDARD_OBIS

    def staende(self, kontonummer, zaehler_id, von, bis):
        """Zählerstände zwischen zwei Zeitpunkten (ohne stornierte)."""
        daten = self._anfrage(Q_STAENDE, {"konto": kontonummer, "zaehler": zaehler_id,
                                          "von": von.isoformat(), "bis": bis.isoformat()})
        kanten = (daten.get("electricityMeterReadings") or {}).get("edges") or []
        ergebnis = []
        for k in kanten:
            n = k.get("node") or {}
            if n.get("status") == "CANCELLED" or n.get("value") in (None, ""):
                continue
            ergebnis.append({**n, "wert": float(n["value"]), "zeit": _zeit(n["readAt"])})
        return sorted(ergebnis, key=lambda n: n["zeit"])

    def melden(self, kontonummer, zaehler_id, datum, stand, obis):
        eingabe = {"accountNumber": kontonummer, "meterId": zaehler_id, "readingDate": datum.isoformat(),
                   "readings": [{"value": str(stand), "registerObisCode": obis}]}
        ergebnis = self._anfrage(Q_MELDEN, {"input": eingabe}).get("createElectricityMeterReadings") or {}
        return ergebnis.get("numberOfReadingsCreated")


def auswerten(konto, jetzt):
    ergebnis = {"kontostand": None, "preis": None, "tarif": None, "vertragsende": None}
    for buch in konto.get("ledgers") or []:
        if buch.get("ledgerType") == "ELECTRICITY_LEDGER" and buch.get("balance") is not None:
            ergebnis["kontostand"] = buch["balance"] / 100
    for objekt in konto.get("allProperties") or []:
        for malo in objekt.get("electricityMalos") or []:
            for v in malo.get("agreements") or []:
                if not v.get("validFrom") or _zeit(v["validFrom"]) > jetzt:
                    continue
                if v.get("validTo") and _zeit(v["validTo"]) <= jetzt:
                    continue
                saetze = v.get("unitRateGrossRateInformation") or []
                if len(saetze) == 1:
                    ergebnis["preis"] = round(float(saetze[0]["grossRate"]) / 100, 6)
                ergebnis["tarif"] = (v.get("product") or {}).get("fullName")
                ergebnis["vertragsende"] = _datum(v.get("validTo"))
    return ergebnis


def gas_auswerten(konto, jetzt):
    """Der aktuelle Gasvertrag, sonst der zuletzt beendete."""
    malos = [m for objekt in konto.get("allProperties") or [] for m in objekt.get("gasMalos") or []]
    if not malos:
        return None
    paare = [(v, m) for m in malos for v in m.get("agreements") or []
             if v.get("validFrom") and _zeit(v["validFrom"]) <= jetzt]
    ergebnis = {"kontostand": None, "preis": None, "tarif": None, "vertragsende": None, "vertrag": "beendet",
                "zaehlernummer": None, "zaehler_id": None, "letzter_stand": None, "letzter_stand_am": None}
    for buch in konto.get("ledgers") or []:
        if buch.get("ledgerType") == "GAS_LEDGER" and buch.get("balance") is not None:
            ergebnis["kontostand"] = buch["balance"] / 100
    malo = malos[0]
    if paare:
        vertrag, malo = max(paare, key=lambda p: _zeit(p[0]["validFrom"]))
        ergebnis["tarif"] = (vertrag.get("product") or {}).get("fullName")
        ergebnis["vertragsende"] = _datum(vertrag.get("validTo"))
        if not vertrag.get("validTo") or _zeit(vertrag["validTo"]) > jetzt:
            ergebnis["vertrag"] = "aktiv"
            saetze = vertrag.get("unitRateGrossRateInformation") or []
            if len(saetze) == 1:
                ergebnis["preis"] = round(float(saetze[0]["grossRate"]) / 100, 6)
    zaehler = (malo.get("meters") or [{}])[0]
    ergebnis["zaehlernummer"], ergebnis["zaehler_id"] = zaehler.get("number"), zaehler.get("id")
    return ergebnis
