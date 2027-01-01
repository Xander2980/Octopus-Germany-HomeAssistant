# Octopus Germany for Home Assistant

Language / Sprache: [English](README.en.md) | [Deutsch](README.md)

[![Open in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=Xander2980&repository=Octopus-Germany-HomeAssistant&category=integration)

[![Release](https://img.shields.io/github/v/release/Xander2980/Octopus-Germany-HomeAssistant?logo=github)](https://github.com/Xander2980/Octopus-Germany-HomeAssistant/releases)
![Home Assistant ≥ 2026.12.0](https://img.shields.io/badge/Home_Assistant_%E2%89%A5-2026.12.0-41BDF5?logo=homeassistant&logoColor=white)
[![License MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)
[![Ask DeepWiki](https://img.shields.io/badge/Ask-DeepWiki-1e90ff)](https://deepwiki.com/Xander2980/Octopus-Germany-HomeAssistant)

Automatically reports your electricity meter reading to Octopus Energy Germany and shows electricity price,
account balance, last meter reading and contract end. If the account has or had gas, an additional device
"Octopus Gas" appears (display only, gas readings are not reported).

Unofficial project, not affiliated with Octopus. The user interface of the integration is in German, so German
labels are quoted as they appear.

![The integration in Home Assistant with the devices Octopus Strom and Octopus Gas](docs/screenshot.png)

![Sensors of the Octopus Strom device, meter number blacked out](docs/screenshot-strom.png)

![Sensors of the Octopus Gas device, meter number blacked out](docs/screenshot-gas.png)

### 💚 Support me: a coffee for the meter ☕⚡

**No more typing in meter readings?** Then feel free to buy me a coffee for it. 💚

[![Support me on Ko-fi](https://img.shields.io/badge/Ko--fi-Support_me-FF5E5B?style=for-the-badge&logo=ko-fi&logoColor=white)](https://ko-fi.com/xander29)

🐙 **Not with Octopus yet?** [Switch using my referral link](https://share.octopusenergy.de/sepia-macaw-322) (referral link: I receive a reward for it).

## Requirements

- Home Assistant 2026.12.0 or newer with the recorder enabled
- [HACS](https://hacs.xyz)
- E-mail and password of your Octopus customer portal
- A Home Assistant sensor with your meter reading in kWh or Wh (e.g. from an optical reading head).
  Only needed for reporting.

## Installation

Open directly in Home Assistant (HACS required):

[![Open in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=Xander2980&repository=Octopus-Germany-HomeAssistant&category=integration)

1. Download **Octopus Germany** in HACS (or: HACS → ⋮ → **Custom repositories** →
   `https://github.com/Xander2980/Octopus-Germany-HomeAssistant`, type **Integration**).
2. Restart Home Assistant.
3. Add the integration:

   [![Add integration](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=octopus_zaehlerstand)

   Or: **Settings → Devices & services → Add integration → Octopus Germany**.
4. Enter e-mail and password of the customer portal.

**Manual:** copy `custom_components/octopus_zaehlerstand` to `/config/custom_components/` and restart
Home Assistant.

## Setup

After installation, values are only displayed. Nothing is reported yet.

1. Click **Configure** on the integration.
2. Choose your own sensors for **Zählerstand-Sensor** (meter reading) and **Quellsensor** (source sensor).
   If you only have one sensor, choose it for both.
3. Do a dry run (see [Action](#action-report-meter-reading)) and check the result.
4. Only then enable **Zählerstand automatisch melden** (report automatically).

## Settings

<img src="docs/optionen-1.png" width="45%" alt="Options: reporting, reading days, times and repetitions"> <img src="docs/optionen-2.png" width="45%" alt="Options: sensors and limits">

| Setting | Default | Meaning |
|---|---|---|
| Zählerstand automatisch melden | off | Enables sending |
| Ablesetage | 15th and last day of month | Days to report for, multiple selection |
| Uhrzeit der Ablesung | 23:59 | Meter reading at this time on the reading day |
| Uhrzeit der Meldung | 01:00 | Sent the following day from this time |
| 1. Wiederholung nach Stunden | 2 | Extra run after the reporting time, 0 = none |
| 2. Wiederholung nach Stunden | 6 | Extra run after the reporting time, 0 = none |
| Werte von Octopus abfragen alle … Stunden | 6 | Sensor update interval |
| Zählerstand-Sensor | your meter reading sensor in kWh or Wh | Value that is reported |
| Quellsensor | the sensor of your reading head | Shows whether the reading head still delivers |
| Maximales Alter in Stunden | 3 | Maximum time without change of the source sensor before the reading |
| Maximaler Verbrauch je Tag in kWh | 60 | Higher values are considered implausible |
| Nachholfenster in Tagen | 7 | Missed dates are retried this long |
| Maximale Fehlversuche | 12 | After that the date counts as failed |

## Sensors

**Octopus Strom** (electricity)

| Sensor | Unit |
|---|---|
| Electricity price (gross, attribute `tarif`) | EUR/kWh |
| Electricity account balance | EUR |
| Last meter reading at Octopus | kWh |
| Date of the last meter reading | |
| Meter number | |
| Contract end | |

**Octopus Gas** (only if the account has or had gas)

| Sensor | Unit |
|---|---|
| Contract (active or ended) | |
| Tariff | |
| Price (only if there was a price during setup) | EUR/kWh |
| Account balance | EUR |
| Last meter reading | m³ |
| Date of the last meter reading | |
| Meter number | |
| Contract end | |

## How reporting works

The integration runs at startup, at the reporting time and at the repetitions. Before sending it checks:

- Does Octopus supply electricity through this meter on that date?
- Is the reading already known to Octopus? Then nothing is sent.
- Is there a different reading of yours for that date? Then nothing is sent.
- Is the value current and plausible (not lower than earlier readings, not above the daily maximum)?

The value is rounded down to whole kWh. Success and errors appear as notifications in Home Assistant.

## Action: report meter reading

**Developer tools → Actions → `octopus_zaehlerstand.melden`**

Dry run, sends nothing:

```yaml
action: octopus_zaehlerstand.melden
data:
  senden: false
```

Report a specific reading day afterwards:

```yaml
action: octopus_zaehlerstand.melden
data:
  datum: "2026-12-31"
  senden: true
```

Without `datum` the due dates are processed, without `senden` the integration setting applies.
If no date is due, the result is empty. Pass a `datum` for a dry run then.

## Troubleshooting

| Problem | Solution |
|---|---|
| Login failed | Test e-mail and password in the customer portal. If Octopus requires a CAPTCHA or a second factor, login does not work |
| Sensor has no valid value | Check sensor and recorder: history must exist for the reading time |
| Sensor is outdated | Check the reading head, or raise "Maximales Alter" |
| Implausible value | Compare with the customer portal, adjust the daily maximum if needed |
| Date failed | Fix the cause, then run the action with `datum` and `senden: true` |

Details are in `config/octopus_zaehlerstand/protokoll.jsonl` (per run) and `status.json` (per reading day).

**Not supported:** dual-rate meters, several active electricity meters, several active accounts.

## What else the API can do

The following functions are **not built in**. They are listed in the
[Octopus Germany API documentation](https://developer.oeg-kraken.energy/graphql/reference/) but were not tested
on an account.

- [Bills, transactions, payment schedule, payments, annual statements](https://developer.oeg-kraken.energy/graphql/reference/objects/accounttype/)
- [Consumption hourly or every 15 minutes](https://octopusenergy.de/blog/tipps-tricks/auf-der-suche-nach-deutschen-energie-vorreitern) (smart meter only, German article)
- [Day-ahead market prices (EPEX) in 15-minute steps](https://developer.oeg-kraken.energy/graphql/reference/queries/epexdayaheadprices/)
- [Estimated consumption for a period](https://developer.oeg-kraken.energy/graphql/reference/queries/estimatedelectricityconsumption/)
- [Plausibility check of a reading before sending](https://developer.oeg-kraken.energy/graphql/reference/queries/checkelectricitymeterreadingplausibility/)
- EV and wallbox: [devices](https://developer.oeg-kraken.energy/graphql/reference/queries/devices/),
  [planned](https://developer.oeg-kraken.energy/graphql/reference/queries/flexplanneddispatches/) and
  [completed charging windows](https://developer.oeg-kraken.energy/graphql/reference/queries/completeddispatches/)
- [Report gas meter readings](https://developer.oeg-kraken.energy/graphql/reference/mutations/)

## Support

[![Support me on Ko-fi](https://img.shields.io/badge/Ko--fi-Support_me-FF5E5B?style=flat-square&logo=ko-fi&logoColor=white)](https://ko-fi.com/xander29)

## Tests

    python -m unittest discover -s tests
