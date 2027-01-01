"""Ablesetermine für Octopus, jeweils 23:59 Uhr deutscher Zeit (Vorgabe: 15. und Monatsletzter).

Übermittelt wird am Folgetag ab der Sendezeit (Vorgabe 01:00 Uhr). Verpasste Termine (Container aus, Dienst nicht
erreichbar) werden innerhalb von NACHHOL_TAGE nachgeholt.
"""
import calendar
import datetime as dt
from zoneinfo import ZoneInfo

BERLIN = ZoneInfo("Europe/Berlin")
STICHZEIT = dt.time(23, 59)
SENDEZEIT = dt.time(1, 0)
STICHTAGE = ("15", "letzter")   # Monatstage als Text, "letzter" = Monatsletzter


def monatsletzter(jahr, monat):
    return dt.date(jahr, monat, calendar.monthrange(jahr, monat)[1])


def ist_ablesetag(tag, stichtage=STICHTAGE):
    return str(tag.day) in stichtage or ("letzter" in stichtage and tag == monatsletzter(tag.year, tag.month))


def stichzeitpunkt(ablesetag, stichzeit=STICHZEIT):
    """Ablesezeit (Vorgabe 23:59 Uhr) am Ablesetag in deutscher Zeit (Sommer- oder Winterzeit), als UTC."""
    return dt.datetime.combine(ablesetag, stichzeit, tzinfo=BERLIN).astimezone(dt.timezone.utc)


def sendezeitpunkt(ablesetag, sendezeit=SENDEZEIT):
    """Frühester Zeitpunkt der Übermittlung: Folgetag zur Sendezeit (deutsche Zeit), als UTC."""
    folgetag = ablesetag + dt.timedelta(days=1)
    return dt.datetime.combine(folgetag, sendezeit, tzinfo=BERLIN).astimezone(dt.timezone.utc)


def faellige_termine(jetzt, nachhol_tage=7, stichtage=STICHTAGE, sendezeit=SENDEZEIT):
    """Alle Ablesetage, deren Sendezeitpunkt erreicht ist und die höchstens nachhol_tage zurückliegen.

    jetzt: zeitzonenbewusster Zeitpunkt. Ergebnis aufsteigend sortiert.
    """
    heute = jetzt.astimezone(BERLIN).date()
    termine = []
    for zurueck in range(nachhol_tage, 0, -1):
        tag = heute - dt.timedelta(days=zurueck)
        if ist_ablesetag(tag, stichtage) and sendezeitpunkt(tag, sendezeit) <= jetzt:
            termine.append(tag)
    return termine
