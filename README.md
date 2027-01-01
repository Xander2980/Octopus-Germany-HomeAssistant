# Octopus-Germany-HomeAssistant

Meldet den Stromzählerstand an den eingestellten Ablesetagen (Vorgabe: 15. und Monatsletzter, Stand zur Ablesezeit, Vorgabe 23:59 Uhr) an Octopus Energy Germany
und zeigt Strompreis, Kontostand, letzten Zählerstand und Vertragsende. Hat oder hatte das Konto\nGas, erscheint zusätzlich das Gerät „Octopus Gas“ (nur Anzeige, Gasstände werden nicht gemeldet). Nicht von Octopus.

## Installation
HACS → ⋮ → Benutzerdefinierte Repositories → diese Repo-URL, Typ „Integration“. Herunterladen,
Home Assistant neu starten, dann „Integration hinzufügen“ → „Octopus Germany“.
Gemeldet wird erst, wenn in den Einstellungen „Zählerstand automatisch melden“ eingeschaltet ist.
Dort lassen sich auch Ablesetage, Ablese- und Meldeuhrzeit, Wiederholungen und Abfrageabstand wählen.

## Verhalten
Läuft beim Start, zur eingestellten Uhrzeit (Vorgabe 01:00) sowie zu den Wiederholungen (Vorgabe 2 und 6 Stunden später). Vor dem Senden wird bei Octopus auf Doppelmeldung geprüft,
veraltete oder unplausible Werte werden nicht gesendet. Aktion `octopus_zaehlerstand.melden` für
Probelauf oder Nachmelden.

## Herkunft
Die Wahl der API-Felder für Preis und Kontostand orientiert sich an
[thecem/octopus_germany](https://github.com/thecem/octopus_germany) (MIT).

## Tests
    python -m unittest discover -s tests
