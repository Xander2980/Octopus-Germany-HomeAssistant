"""Verlauf aus dem Recorder in der Form, die ha_quelle erwartet. Läuft im Recorder-Thread."""
from homeassistant.components.recorder import history


class Verlauf:
    def __init__(self, hass):
        self.hass = hass

    def verlauf(self, entitaeten, start, ende):
        ergebnis = {}
        for entitaet in entitaeten:
            zustaende = history.state_changes_during_period(
                self.hass, start, ende, entitaet, include_start_time_state=True, no_attributes=False
            ).get(entitaet.lower(), [])
            ergebnis[entitaet] = [
                {"state": z.state, "last_changed": z.last_changed.isoformat(), "attributes": dict(z.attributes)}
                for z in zustaende
            ]
        return ergebnis
