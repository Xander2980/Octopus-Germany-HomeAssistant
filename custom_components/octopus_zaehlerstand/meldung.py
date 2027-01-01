"""Meldelogik (unverändert aus der geprüften App übernommen)."""
import datetime as dt
import time

from . import ablesetermine as at
from . import ha_quelle
from . import octopus_api as oa
from . import status as st

class Einstellungen:
    def __init__(self, max_kwh_pro_tag=60.0, nachhol_tage=7, max_versuche=12, versuche_pro_lauf=3, ablesezeit=at.STICHZEIT,
                 wartezeiten=(30, 120), kontonummer=None, zaehlernummer=None):
        self.max_kwh_pro_tag = max_kwh_pro_tag
        self.nachhol_tage = nachhol_tage
        self.ablesezeit = ablesezeit
        self.max_versuche = max_versuche
        self.versuche_pro_lauf = versuche_pro_lauf
        self.wartezeiten = wartezeiten
        self.kontonummer = kontonummer
        self.zaehlernummer = zaehlernummer


class Ergebnis:
    GEMELDET = "gemeldet"
    SCHON_DA = "schon_vorhanden"
    PROBELAUF = "probelauf"
    UEBERSPRUNGEN = "übersprungen"
    KEINE_LIEFERUNG = "keine_lieferung"
    WIEDERHOLEN = "wiederholen"
    UNKLAR = "unklar"
    FEHLGESCHLAGEN = "fehlgeschlagen"


class Unplausibel(Exception):
    pass


def gleich(a, b):
    return abs(float(a) - float(b)) < 0.5


def auf_datum(staende, datum):
    """Zählerstände, die bei Octopus auf das Ablesedatum fallen (Zeitzone tolerant)."""
    return [n for n in staende
            if datum in (n["zeit"].astimezone(at.BERLIN).date(), n["zeit"].astimezone(dt.timezone.utc).date())]


def pruefe_plausibel(stand, datum, status, octopus_staende, e):
    """Gegen die eigenen Meldungen (status.json) und die echten Stände bei Octopus."""
    vorher = status.letzte_meldung(datum)
    if vorher:
        tag_alt, stand_alt = vorher
        if stand < stand_alt:
            raise Unplausibel(f"{stand} kWh ist kleiner als die Meldung vom {tag_alt:%d.%m.%Y} ({stand_alt} kWh)")
        tage = max((datum - tag_alt).days, 1)
        if (stand - stand_alt) / tage > e.max_kwh_pro_tag:
            raise Unplausibel(f"{stand - stand_alt} kWh in {tage} Tagen seit der Meldung vom {tag_alt:%d.%m.%Y}")
    nachher = status.naechste_meldung(datum)
    if nachher and stand > nachher[1]:
        raise Unplausibel(f"{stand} kWh ist größer als die spätere Meldung vom {nachher[0]:%d.%m.%Y} ({nachher[1]} kWh)")
    frueher = [n for n in octopus_staende if n["zeit"].astimezone(at.BERLIN).date() < datum
               and n.get("typeOfRead") != "ESTIMATE"]
    if frueher:
        letzter = max(frueher, key=lambda n: n["zeit"])
        if stand < letzter["wert"] - 0.5:
            raise Unplausibel(f"{stand} kWh ist kleiner als der Stand bei Octopus vom "
                              f"{letzter['zeit'].astimezone(at.BERLIN):%d.%m.%Y} ({letzter['value']} kWh)")


class Lauf:
    """Ein Programmlauf. HA-Zugriff, Kraken-Client und Schlafen sind für Tests austauschbar."""

    def __init__(self, ha_lesen, kraken, status, einstellungen, senden=False, hinweis=None,
                 protokoll=None, schlafen=time.sleep, ausgabe=print):
        self.ha_lesen = ha_lesen            # Funktion(stichzeit_utc) -> int kWh
        self.kraken = kraken                # KrakenClient oder Fake
        self.status = status
        self.e = einstellungen
        self.senden = senden
        self._hinweis = hinweis             # Funktion(titel, text) oder None
        self._protokoll = protokoll         # Funktion(**felder) oder None
        self.schlafen = schlafen
        self.ausgabe = ausgabe
        self._konto = None
        self.anmeldung_abgelehnt = False

    # --- Hilfen ------------------------------------------------------------
    def hinweis(self, titel, text):
        if self.senden and self._hinweis:
            try:
                self._hinweis(titel, text)
            except Exception as ex:  # noqa: BLE001
                self.ausgabe(f"Hinweis an HA fehlgeschlagen: {ex}")

    def protokoll(self, datum, ergebnis, meldung="", stand=None, versuch=None):
        if self._protokoll:
            self._protokoll(ablesedatum=datum.isoformat(), stand=stand, quelle="home_assistant", weg="api",
                            ergebnis=ergebnis, meldung=meldung, versuch=versuch, probelauf=not self.senden)

    def setze(self, datum, zustand, **felder):
        if self.senden:
            return self.status.setze(datum, zustand, **felder)
        return None

    def konto(self):
        if self._konto is None:
            self._konto = self.kraken.kontonummer(self.e.kontonummer)
        return self._konto

    # --- Ablauf ------------------------------------------------------------
    def run(self, termine, stand_vorgabe=None, neu_versuchen=False):
        ergebnisse = {}
        for datum in termine:
            ergebnisse[datum] = self.termin_mit_wiederholung(datum, stand_vorgabe, neu_versuchen)
        return ergebnisse

    def termin_mit_wiederholung(self, datum, stand_vorgabe=None, neu_versuchen=False):
        for versuch in range(1, self.e.versuche_pro_lauf + 1):
            ergebnis = self.termin(datum, stand_vorgabe, neu_versuchen)
            if ergebnis not in (Ergebnis.WIEDERHOLEN, Ergebnis.UNKLAR) or versuch == self.e.versuche_pro_lauf:
                return ergebnis
            warte = self.e.wartezeiten[min(versuch - 1, len(self.e.wartezeiten) - 1)]
            self.ausgabe(f"  neuer Versuch in {warte} s")
            self.schlafen(warte)
        return ergebnis

    def termin(self, datum, stand_vorgabe=None, neu_versuchen=False):
        eintrag = self.status.eintrag(datum)
        if neu_versuchen and eintrag["status"] == st.FEHLGESCHLAGEN:
            # manuell angestoßen: wie "unklar" behandeln – erst bei Octopus prüfen, dann ggf. senden
            eintrag = self.setze(datum, st.UNKLAR, fehler=0) or {**eintrag, "status": st.UNKLAR, "fehler": 0}
        if eintrag["status"] in (st.ERFOLGREICH, st.FEHLGESCHLAGEN):
            self.ausgabe(f"{datum:%d.%m.%Y}: bereits {eintrag['status']} – nichts zu tun")
            return Ergebnis.UEBERSPRUNGEN

        self.ausgabe(f"{datum:%d.%m.%Y}: Stichzeitpunkt {at.stichzeitpunkt(datum, self.e.ablesezeit).astimezone(at.BERLIN):%d.%m.%Y %H:%M %Z}")
        stand = None
        try:
            # 1. Zählerstand aus Home Assistant
            stand = stand_vorgabe if stand_vorgabe is not None else self.ha_lesen(at.stichzeitpunkt(datum, self.e.ablesezeit))
            self.ausgabe(f"  Zählerstand: {stand} kWh" + (" (manuell vorgegeben)" if stand_vorgabe is not None else ""))

            # 2. Zähler bei Octopus und vorhandene Stände
            konto = self.konto()
            zaehler = self.kraken.zaehler_fuer(konto, datum, self.e.zaehlernummer)
            von = dt.datetime.combine(datum - dt.timedelta(days=400), dt.time(), tzinfo=at.BERLIN)
            bis = dt.datetime.combine(datum + dt.timedelta(days=2), dt.time(), tzinfo=at.BERLIN)
            octopus_staende = self.kraken.staende(konto, zaehler["id"], von, bis)
            am_tag = auf_datum(octopus_staende, datum)

            # 3. Schon gemeldet? (auch nach Neustart oder unklarem Ausgang)
            if any(gleich(n["wert"], stand) for n in am_tag):
                if eintrag["status"] in (st.LAEUFT, st.UNKLAR):
                    # eine frühere Meldung mit unklarem Ausgang ist doch angekommen
                    text = f"{stand} kWh für den {datum:%d.%m.%Y} an Octopus gemeldet (nachträglich bestätigt)."
                    self.setze(datum, st.ERFOLGREICH, stand=stand, meldung=text)
                    self.ausgabe(f"  {text}")
                    self.protokoll(datum, Ergebnis.GEMELDET, text, stand)
                    self.hinweis("Octopus-Zählerstand gemeldet", text)
                    return Ergebnis.GEMELDET
                self.ausgabe(f"  Octopus hat für den {datum:%d.%m.%Y} bereits {stand} kWh – nichts zu senden")
                self.setze(datum, st.ERFOLGREICH, stand=stand, meldung="bei Octopus bereits vorhanden")
                self.protokoll(datum, Ergebnis.SCHON_DA, stand=stand)
                return Ergebnis.SCHON_DA
            fremd = [n for n in am_tag if n.get("origin") == "CUSTOMER"]
            if fremd:
                werte = ", ".join(n["value"] for n in fremd)
                text = (f"Für den {datum:%d.%m.%Y} liegt bei Octopus schon ein Kundenstand ({werte} kWh) vor, "
                        f"Home Assistant hat {stand} kWh. Es wurde nichts gesendet – bitte prüfen.")
                return self._fehlschlag(datum, stand, text, eintrag)

            # 4. Plausibilität
            pruefe_plausibel(stand, datum, self.status, octopus_staende, self.e)
            obis = self.kraken.obis_code(konto, zaehler["id"], datum)

            # 5. Probelauf
            if not self.senden:
                self.ausgabe(f"  Probelauf: würde {stand} kWh für den {datum:%d.%m.%Y} an Zähler {zaehler['number']} "
                             f"(MaLo {zaehler['malo']}, Register {obis}) melden – NICHT gesendet")
                self.protokoll(datum, Ergebnis.PROBELAUF, stand=stand)
                return Ergebnis.PROBELAUF

            # 6. Senden
            versuch = eintrag.get("versuche", 0) + 1
            self.setze(datum, st.LAEUFT, stand=stand, versuche=versuch, meldung="gesendet, warte auf Antwort")
            try:
                erzeugt = self.kraken.melden(konto, zaehler["id"], datum, stand, obis)
            except oa.Zeitueberschreitung as ex:
                self.setze(datum, st.UNKLAR, meldung=str(ex))
                self.ausgabe(f"  UNKLAR: {ex} – wird vor dem nächsten Versuch bei Octopus geprüft")
                self.protokoll(datum, Ergebnis.UNKLAR, str(ex), stand, versuch)
                return Ergebnis.UNKLAR

            # 7. Bestätigen
            sichtbar = any(gleich(n["wert"], stand) for n in auf_datum(self.kraken.staende(konto, zaehler["id"], von, bis), datum))
            if sichtbar or (erzeugt or 0) >= 1:
                text = f"{stand} kWh für den {datum:%d.%m.%Y} an Octopus gemeldet."
                if not sichtbar:
                    text += " (Octopus bestätigt, in der Abfrage noch nicht sichtbar.)"
                self.setze(datum, st.ERFOLGREICH, stand=stand, meldung=text)
                self.ausgabe(f"  {text}")
                self.protokoll(datum, Ergebnis.GEMELDET, text, stand, versuch)
                self.hinweis("Octopus-Zählerstand gemeldet", text)
                return Ergebnis.GEMELDET
            text = "Octopus hat keine Ablesung angelegt und der Stand ist nicht sichtbar"
            self.setze(datum, st.UNKLAR, meldung=text)
            self.ausgabe(f"  UNKLAR: {text}")
            self.protokoll(datum, Ergebnis.UNKLAR, text, stand, versuch)
            return Ergebnis.UNKLAR

        except oa.KeinLieferzeitraum as ex:
            self.ausgabe(f"  {ex} – nichts zu melden")
            self.protokoll(datum, Ergebnis.KEINE_LIEFERUNG, str(ex), stand)
            return Ergebnis.KEINE_LIEFERUNG
        except (ha_quelle.DienstNichtErreichbar, oa.Voruebergehend) as ex:
            return self._voruebergehend(datum, stand, str(ex))
        except (ha_quelle.UngueltigerWert, Unplausibel, oa.Anmeldefehler, oa.Dauerhaft) as ex:
            if isinstance(ex, oa.Anmeldefehler) and not isinstance(ex, oa.CaptchaVerlangt):
                self.anmeldung_abgelehnt = True
            # CAPTCHA/MFA (CaptchaVerlangt ist ein Anmeldefehler) wird nie umgangen: abbrechen und melden
            return self._fehlschlag(datum, stand, str(ex), eintrag)

    def _voruebergehend(self, datum, stand, text):
        eintrag = self.status.eintrag(datum)
        fehler = eintrag.get("fehler", 0) + 1
        self.ausgabe(f"  vorübergehender Fehler: {text}")
        self.protokoll(datum, Ergebnis.WIEDERHOLEN, text, stand, fehler)
        if fehler >= self.e.max_versuche:
            return self._fehlschlag(datum, stand, f"{fehler} Fehlversuche, zuletzt: {text}", eintrag)
        # ein unklarer Status bleibt unklar (vor dem nächsten Senden wird bei Octopus geprüft)
        zustand = st.UNKLAR if eintrag["status"] in (st.UNKLAR, st.LAEUFT) else st.OFFEN
        self.setze(datum, zustand, fehler=fehler, meldung=text)
        return Ergebnis.WIEDERHOLEN

    def _fehlschlag(self, datum, stand, text, eintrag):
        self.ausgabe(f"  FEHLER: {text}")
        self.setze(datum, st.FEHLGESCHLAGEN, meldung=text, **({"stand": stand} if stand is not None else {}))
        self.protokoll(datum, Ergebnis.FEHLGESCHLAGEN, text, stand)
        self.hinweis("Octopus-Zählerstand: Fehler",
                     f"Ablesung {datum:%d.%m.%Y}: {text}\nBitte prüfen und ggf. manuell im Kundenportal eintragen.")
        return Ergebnis.FEHLGESCHLAGEN

    def verpasste_pruefen(self, jetzt):
        """Termine, die das Nachholfenster verlassen haben, ohne gemeldet zu sein: einmal melden."""
        grenze = jetzt.astimezone(at.BERLIN).date() - dt.timedelta(days=self.e.nachhol_tage)
        for schluessel, e in list(self.status.daten.items()):
            datum = dt.date.fromisoformat(schluessel)
            if datum < grenze and e["status"] not in (st.ERFOLGREICH, st.FEHLGESCHLAGEN):
                self._fehlschlag(datum, e.get("stand"), f"Nachholfenster von {self.e.nachhol_tage} Tagen "
                                 f"verstrichen (letzter Stand: {e['status']}, {e.get('meldung', '')})", e)
