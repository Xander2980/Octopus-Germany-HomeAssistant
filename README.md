# Octopus Germany für Home Assistant

Language / Sprache: [English](README.en.md) | [Deutsch](README.md)

[![In HACS öffnen](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=Xander2980&repository=Octopus-Germany-HomeAssistant&category=integration)

[![Release](https://img.shields.io/github/v/release/Xander2980/Octopus-Germany-HomeAssistant?logo=github)](https://github.com/Xander2980/Octopus-Germany-HomeAssistant/releases)
![Home Assistant ≥ 2026.12.0](https://img.shields.io/badge/Home_Assistant_%E2%89%A5-2026.12.0-41BDF5?logo=homeassistant&logoColor=white)
[![License MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)
[![Ask DeepWiki](https://img.shields.io/badge/Ask-DeepWiki-1e90ff)](https://deepwiki.com/Xander2980/Octopus-Germany-HomeAssistant)

Meldet deinen Stromzählerstand automatisch an Octopus Energy Germany und zeigt Strompreis, Kontostand,
letzten Zählerstand und Vertragsende an. Hat oder hatte das Konto Gas, erscheint zusätzlich das Gerät
„Octopus Gas“ (nur Anzeige, Gasstände werden nicht gemeldet).

Inoffizielles Projekt, nicht von Octopus.

![Die Integration in Home Assistant mit den Geräten Octopus Strom und Octopus Gas](docs/screenshot.png)

![Sensoren des Geräts Octopus Strom, Zählernummer geschwärzt](docs/screenshot-strom.png)

![Sensoren des Geräts Octopus Gas, Zählernummer geschwärzt](docs/screenshot-gas.png)

### 💚 Support mich: ein Kaffee für den Zähler ☕⚡

**Du tippst keinen Zählerstand mehr ab?** Dann spendier mir dafür gern einen Kaffee. 💚

[![Unterstütze mich auf Ko-fi](https://img.shields.io/badge/Ko--fi-Unterst%C3%BCtze_mich-FF5E5B?style=for-the-badge&logo=ko-fi&logoColor=white)](https://ko-fi.com/xander29)

🐙 **Noch nicht bei Octopus?** [Wechsle über meinen Freunde-werben-Link](https://share.octopusenergy.de/sepia-macaw-322) (Werbelink: Ich bekomme dafür eine Prämie).

## Voraussetzungen

- Home Assistant ab 2026.12.0 mit aktivem Recorder
- [HACS](https://hacs.xyz)
- E-Mail und Passwort vom Octopus-Kundenportal
- Ein Sensor in Home Assistant mit deinem Zählerstand in kWh oder Wh (z. B. von einem Lesekopf).
  Nur nötig, wenn gemeldet werden soll.

## Installation

Direkt in Home Assistant öffnen (HACS wird benötigt):

[![In HACS öffnen](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=Xander2980&repository=Octopus-Germany-HomeAssistant&category=integration)

1. **Octopus Germany** in HACS herunterladen (oder: HACS → ⋮ → **Benutzerdefinierte Repositories** →
   `https://github.com/Xander2980/Octopus-Germany-HomeAssistant`, Typ **Integration**).
2. Home Assistant neu starten.
3. Integration hinzufügen:

   [![Integration hinzufügen](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=octopus_zaehlerstand)

   Oder: **Einstellungen → Geräte & Dienste → Integration hinzufügen → Octopus Germany**.
4. E-Mail und Passwort vom Kundenportal eingeben.

**Manuell:** `custom_components/octopus_zaehlerstand` nach `/config/custom_components/` kopieren und
Home Assistant neu starten.

## Einrichtung

Nach der Installation werden nur Werte angezeigt. Gemeldet wird noch nichts.

1. Bei der Integration auf **Konfigurieren** klicken.
2. Bei **Zählerstand-Sensor** und **Quellsensor** deine eigenen Sensoren wählen.
   Hast du nur einen Sensor, wähle ihn bei beiden.
3. Probelauf starten (siehe [Aktion](#aktion-zählerstand-melden)) und das Ergebnis prüfen.
4. Erst dann **Zählerstand automatisch melden** einschalten.

## Einstellungen

<img src="docs/optionen-1.png" width="45%" alt="Optionen: Melden, Ablesetage, Uhrzeiten und Wiederholungen"> <img src="docs/optionen-2.png" width="45%" alt="Optionen: Sensoren und Grenzwerte">

| Einstellung | Vorgabe | Bedeutung |
|---|---|---|
| Zählerstand automatisch melden | aus | Schaltet das Senden ein |
| Ablesetage | 15. und Monatsletzter | Tage, für die gemeldet wird. Mehrfachauswahl |
| Uhrzeit der Ablesung | 23:59 | Zählerstand zu diesem Zeitpunkt am Ablesetag |
| Uhrzeit der Meldung | 01:00 | Gesendet wird am Folgetag ab dieser Uhrzeit |
| 1. Wiederholung nach Stunden | 2 | Weiterer Lauf nach der Meldeuhrzeit, 0 = keiner |
| 2. Wiederholung nach Stunden | 6 | Weiterer Lauf nach der Meldeuhrzeit, 0 = keiner |
| Werte von Octopus abfragen alle … Stunden | 6 | Aktualisierung der Sensoren |
| Zählerstand-Sensor | dein Zählerstand-Sensor in kWh oder Wh | Wert, der gemeldet wird |
| Quellsensor | der Sensor deines Lesekopfs | Zeigt, ob der Lesekopf noch liefert |
| Maximales Alter in Stunden | 3 | So lange darf sich der Quellsensor vor der Ablesung nicht geändert haben |
| Maximaler Verbrauch je Tag in kWh | 60 | Höhere Werte gelten als unplausibel |
| Nachholfenster in Tagen | 7 | Verpasste Termine werden so lange nachgeholt |
| Maximale Fehlversuche | 12 | Danach gilt der Termin als fehlgeschlagen |

## Sensoren

**Octopus Strom**

| Sensor | Einheit |
|---|---|
| Strompreis (brutto, Attribut `tarif`) | EUR/kWh |
| Kontostand Strom | EUR |
| Letzter Zählerstand bei Octopus | kWh |
| Datum des letzten Zählerstands | |
| Zählernummer | |
| Vertragsende | |

**Octopus Gas** (nur wenn das Konto Gas hat oder hatte)

| Sensor | Einheit |
|---|---|
| Vertrag (aktiv oder beendet) | |
| Tarif | |
| Preis (nur wenn beim Einrichten ein Preis vorlag) | EUR/kWh |
| Kontostand | EUR |
| Letzter Zählerstand | m³ |
| Datum des letzten Zählerstands | |
| Zählernummer | |
| Vertragsende | |

## So läuft das Melden

Die Integration läuft beim Start, zur Meldeuhrzeit und zu den Wiederholungen. Vor dem Senden prüft sie:

- Liefert Octopus an diesem Datum Strom über den Zähler?
- Ist der Stand schon bei Octopus vorhanden? Dann wird nichts gesendet.
- Liegt dort ein abweichender Stand von dir? Dann wird nichts gesendet.
- Ist der Wert aktuell und plausibel (nicht kleiner als frühere Stände, nicht über dem Tagesmaximum)?

Der Wert wird auf ganze kWh abgerundet. Erfolg und Fehler erscheinen als Benachrichtigung in Home Assistant.

## Aktion: Zählerstand melden

**Entwicklerwerkzeuge → Aktionen → `octopus_zaehlerstand.melden`**

Probelauf, sendet nichts:

```yaml
action: octopus_zaehlerstand.melden
data:
  senden: false
```

Einen bestimmten Ablesetag nachmelden:

```yaml
action: octopus_zaehlerstand.melden
data:
  datum: "2026-12-31"
  senden: true
```

Ohne `datum` werden die fälligen Termine bearbeitet, ohne `senden` gilt die Einstellung der Integration.
Gibt es keinen fälligen Termin, ist das Ergebnis leer. Für einen Probelauf dann ein `datum` angeben.

## Fehlerhilfe

| Problem | Lösung |
|---|---|
| Anmeldung fehlgeschlagen | E-Mail und Passwort im Kundenportal testen. Verlangt Octopus ein CAPTCHA oder einen zweiten Faktor, funktioniert die Anmeldung nicht |
| Sensor hat keinen gültigen Wert | Sensor und Recorder prüfen: für den Ablesezeitpunkt muss Verlauf vorhanden sein |
| Sensor ist veraltet | Lesekopf prüfen, ggf. „Maximales Alter“ erhöhen |
| Unplausibler Wert | Stand mit dem Kundenportal vergleichen, ggf. Tagesmaximum anpassen |
| Termin fehlgeschlagen | Ursache beheben, dann die Aktion mit `datum` und `senden: true` ausführen |

Details stehen in `config/octopus_zaehlerstand/protokoll.jsonl` (je Lauf) und `status.json` (je Ablesetag).

**Nicht unterstützt:** Zweitarifzähler, mehrere gleichzeitig aktive Stromzähler, mehrere aktive Konten.

## Was die API noch kann

Die folgenden Funktionen sind **nicht eingebaut**. Sie stehen in der
[API-Dokumentation von Octopus Germany](https://developer.oeg-kraken.energy/graphql/reference/), wurden aber
nicht an einem Konto getestet.

- [Rechnungen, Buchungen, Abschlagsplan, Zahlungen, Jahresabrechnungen](https://developer.oeg-kraken.energy/graphql/reference/objects/accounttype/)
- [Verbrauch stündlich oder alle 15 Minuten](https://octopusenergy.de/blog/tipps-tricks/auf-der-suche-nach-deutschen-energie-vorreitern) (nur mit Smart Meter)
- [Börsenpreise (EPEX) im 15-Minuten-Raster](https://developer.oeg-kraken.energy/graphql/reference/queries/epexdayaheadprices/)
- [Geschätzter Verbrauch für einen Zeitraum](https://developer.oeg-kraken.energy/graphql/reference/queries/estimatedelectricityconsumption/)
- [Plausibilitätsprüfung eines Zählerstands vor dem Senden](https://developer.oeg-kraken.energy/graphql/reference/queries/checkelectricitymeterreadingplausibility/)
- E-Auto und Wallbox: [Geräte](https://developer.oeg-kraken.energy/graphql/reference/queries/devices/),
  [geplante](https://developer.oeg-kraken.energy/graphql/reference/queries/flexplanneddispatches/) und
  [abgeschlossene Ladefenster](https://developer.oeg-kraken.energy/graphql/reference/queries/completeddispatches/)
- [Gaszählerstand melden](https://developer.oeg-kraken.energy/graphql/reference/mutations/)

## Unterstützen

[![Unterstütze mich auf Ko-fi](https://img.shields.io/badge/Ko--fi-Unterst%C3%BCtze_mich-FF5E5B?style=flat-square&logo=ko-fi&logoColor=white)](https://ko-fi.com/xander29)

## Tests

    python -m unittest discover -s tests
