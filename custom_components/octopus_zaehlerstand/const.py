DOMAIN = "octopus_zaehlerstand"
HINWEIS_ID = "octopus_zaehlerstand"
STANDARD = {
    "senden": False,
    "stichtage": ["15", "letzter"],
    "uhrzeit": "01:00:00",
    "ablesezeit": "23:59:00",
    "wiederholung_1": 2,
    "wiederholung_2": 6,
    "abfrage_stunden": 6,
    "ha_sensor": "sensor.stromzahler_zahlerstand",
    "ha_quellsensor": "sensor.ltibber_0100010800ff_in_k",
    "max_alter_stunden": 3.0,
    "max_kwh_pro_tag": 60.0,
    "nachhol_tage": 7,
    "max_versuche": 12,
}
