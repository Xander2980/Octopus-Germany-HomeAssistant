"""Ablesetermine für Octopus: der 15. und der Monatsletzte, jeweils 23:59 Uhr deutscher Zeit.

Übermittelt wird am Folgetag ab 01:00 Uhr. Verpasste Termine (Container aus, Dienst nicht
erreichbar) werden innerhalb von NACHHOL_TAGE nachgeholt.
"""
import calendar
import datetime as dt
from zoneinfo import ZoneInfo

BERLIN = ZoneInfo("Europe/Berlin")
STICHZEIT = dt.time(23, 59)
SENDEZEIT = dt.time(1, 0)


def monatsletzter(jahr, monat):
    return dt.date(jahr, monat, calendar.monthrange(jahr, monat)[1])


def ist_ablesetag(tag):
    return tag.day == 15 or tag == monatsletzter(tag.year, tag.month)


def stichzeitpunkt(ablesetag):
    """23:59 Uhr am Ablesetag in deutscher Zeit (Sommer- oder Winterzeit), als UTC."""
    return dt.datetime.combine(ablesetag, STICHZEIT, tzinfo=BERLIN).astimezone(dt.timezone.utc)


def sendezeitpunkt(ablesetag):
    """Frühester Zeitpunkt der Übermittlung: Folgetag 01:00 Uhr deutscher Zeit, als UTC."""
    folgetag = ablesetag + dt.timedelta(days=1)
    return dt.datetime.combine(folgetag, SENDEZEIT, tzinfo=BERLIN).astimezone(dt.timezone.utc)


def faellige_termine(jetzt, nachhol_tage=7):
    """Alle Ablesetage, deren Sendezeitpunkt erreicht ist und die höchstens nachhol_tage zurückliegen.

    jetzt: zeitzonenbewusster Zeitpunkt. Ergebnis aufsteigend sortiert.
    """
    heute = jetzt.astimezone(BERLIN).date()
    termine = []
    for zurueck in range(nachhol_tage, 0, -1):
        tag = heute - dt.timedelta(days=zurueck)
        if ist_ablesetag(tag) and sendezeitpunkt(tag) <= jetzt:
            termine.append(tag)
    return termine
