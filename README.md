# Octopus-Germany-HomeAssistant

Meldet den Stromzählerstand am 15. und am Monatsletzten (Stand 23:59 Uhr) an Octopus Energy Germany
und zeigt Strompreis, Kontostand, letzten Zählerstand und Vertragsende. Hat oder hatte das Konto\nGas, erscheint zusätzlich das Gerät „Octopus Gas“ (nur Anzeige, Gasstände werden nicht gemeldet). Nicht von Octopus.

## Installation
HACS → ⋮ → Benutzerdefinierte Repositories → diese Repo-URL, Typ „Integration“. Herunterladen,
Home Assistant neu starten, dann „Integration hinzufügen“ → „Octopus Germany“.
Gesendet wird erst, wenn in den Einstellungen „wirklich senden“ eingeschaltet ist.

## Verhalten
Läuft beim Start und um 01, 03 und 07 Uhr. Vor dem Senden wird bei Octopus auf Doppelmeldung geprüft,
veraltete oder unplausible Werte werden nicht gesendet. Aktion `octopus_zaehlerstand.melden` für
Probelauf oder Nachmelden.

## Herkunft
Die Wahl der API-Felder für Preis und Kontostand orientiert sich an
[thecem/octopus_germany](https://github.com/thecem/octopus_germany) (MIT).

## Tests
    python -m unittest discover -s tests
