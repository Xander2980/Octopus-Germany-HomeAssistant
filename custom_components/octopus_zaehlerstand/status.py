"""Persistenter Status pro Ablesedatum (status.json) und Protokoll (protokoll.jsonl).

Status je Ablesedatum (ISO-Datum als Schlüssel):
  offen          – noch nicht gemeldet (oder vorübergehender Fehler, wird wiederholt)
  läuft          – Meldung wurde abgeschickt, Ergebnis noch nicht bestätigt
  unklar         – ob die Meldung angekommen ist, ist unbekannt: vor jedem neuen Versuch bei Octopus prüfen
  erfolgreich    – bei Octopus bestätigt, nie wieder senden
  fehlgeschlagen – dauerhafter Fehler oder zu viele Versuche: nur noch manuell
"""
import contextlib
import datetime as dt
import json
import os
from pathlib import Path

try:
    import fcntl
except ImportError:  # Windows (nur Entwicklung/Tests)
    fcntl = None

OFFEN, LAEUFT, UNKLAR, ERFOLGREICH, FEHLGESCHLAGEN = "offen", "läuft", "unklar", "erfolgreich", "fehlgeschlagen"


class SchonAktiv(Exception):
    """Ein anderer Lauf hält die Sperre."""


@contextlib.contextmanager
def sperre(ordner):
    """Verhindert, dass zwei Läufe (z. B. Cron und manueller Aufruf) gleichzeitig arbeiten."""
    pfad = Path(ordner) / ".lock"
    with open(pfad, "a+") as f:
        if fcntl:
            try:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as e:
                raise SchonAktiv("Ein anderer Lauf ist gerade aktiv") from e
        try:
            yield
        finally:
            if fcntl:
                fcntl.flock(f, fcntl.LOCK_UN)


def _jetzt():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


class Status:
    def __init__(self, datei):
        self.datei = Path(datei)
        self.daten = json.loads(self.datei.read_text(encoding="utf-8")) if self.datei.exists() else {}

    def eintrag(self, datum):
        return self.daten.get(datum.isoformat(), {"status": OFFEN, "versuche": 0})

    def setze(self, datum, status, **felder):
        e = dict(self.eintrag(datum))
        e.update(felder, status=status, zeit=_jetzt())
        self.daten[datum.isoformat()] = e
        self._speichern()
        return e

    def letzte_meldung(self, vor):
        """Letzte erfolgreiche Meldung vor dem Datum `vor`: (datum, stand) oder None."""
        kandidaten = [(dt.date.fromisoformat(k), v["stand"]) for k, v in self.daten.items()
                      if v.get("status") == ERFOLGREICH and v.get("stand") is not None
                      and dt.date.fromisoformat(k) < vor]
        return max(kandidaten) if kandidaten else None

    def naechste_meldung(self, nach):
        """Erste erfolgreiche Meldung nach dem Datum `nach` (beim Nachholen): (datum, stand) oder None."""
        kandidaten = [(dt.date.fromisoformat(k), v["stand"]) for k, v in self.daten.items()
                      if v.get("status") == ERFOLGREICH and v.get("stand") is not None
                      and dt.date.fromisoformat(k) > nach]
        return min(kandidaten) if kandidaten else None

    def _speichern(self):
        tmp = self.datei.with_suffix(".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.daten, f, ensure_ascii=False, indent=1, sort_keys=True)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, self.datei)


def protokolliere(datei, **felder):
    """Eine Zeile JSON ans Protokoll anhängen (keine Zugangsdaten übergeben!)."""
    felder = {"zeitpunkt": _jetzt(), **felder}
    with open(datei, "a", encoding="utf-8") as f:
        f.write(json.dumps(felder, ensure_ascii=False, default=str) + "\n")
