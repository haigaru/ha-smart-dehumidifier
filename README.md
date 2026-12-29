# Smart Dehumidifier

Turn an ordinary dehumidifier into a smart one in Home Assistant, using a smart plug with power metering and a humidity sensor.

[Tiếng Việt](README.vi.md)

> **About this project:** I'm a hobbyist and can't code. The ideas come from needs in my own home, and all the code was written by [Claude](https://claude.ai) (Anthropic's AI). Please keep that in mind when using it. Bug reports, suggestions and fixes are very welcome.

## Features

- Separate **turn-on** and **turn-off** humidity levels, adjustable from the dashboard
- **Humidity offset** for when the machine and the room sensor disagree
- Reports a **full or missing water tank** when power drops below your threshold, even if the tank was already full when the machine started
- Clears the alert and resumes by itself once the tank is emptied
- Follows the plug's physical button instead of fighting it
- Minimum time between automatic switches, to protect the compressor
- Resends commands the plug missed; stops if the humidity sensor goes silent for too long

## Screenshots

Screenshots show the Vietnamese interface. English is also available.

<table>
<tr><th>Dehumidifier card</th><th>Device page</th></tr>
<tr>
<td valign="top"><img src="https://raw.githubusercontent.com/haigaru/ha-smart-dehumidifier/main/images/card.png" alt="Dehumidifier card" width="280"></td>
<td valign="top"><img src="https://raw.githubusercontent.com/haigaru/ha-smart-dehumidifier/main/images/device.png" alt="Device page" width="520"></td>
</tr>
</table>

<table>
<tr><th>Setup screen</th></tr>
<tr>
<td valign="top"><img src="https://raw.githubusercontent.com/haigaru/ha-smart-dehumidifier/main/images/setup.png" alt="Setup screen" width="280"></td>
</tr>
</table>

## Requirements

- Home Assistant 2026.10 or later
- A dehumidifier that **starts by itself when it gets power** (usually one with mechanical controls). Set it to continuous mode: if it stops on its own humidistat, its power drops too and that would be reported as a full tank.

## Installation

**HACS:** ⋮ → Custom repositories → add `https://github.com/haigaru/ha-smart-dehumidifier`, type **Integration** → download → restart Home Assistant.

**Manual:** copy `custom_components/smart_dehumidifier` into Home Assistant's `custom_components` folder and restart.

Then go to **Settings → Devices & services → Add integration → Smart Dehumidifier**.

## Choosing the tank threshold

Note the power in each state and pick a value between the first two rows. Readings from my machine:

| State | Power |
|---|---|
| Tank full, machine stopped | under 1 W |
| Fan only | 18–25 W |
| Drying | 115–173 W |

→ Use **5 W**.

## Humidity offset

The offset is the machine's reading minus the room sensor's. If the machine shows 70% and the sensor 73%, enter **-3**. The turn-on level, the turn-off level and the humidity on the card all use the corrected value.

## Entities

| Entity | Meaning |
|---|---|
| Dehumidifier | On allows automatic running, off stops it completely. The humidity on the card is the **turn-off level**. |
| Tank full | On when the tank is full or missing |
| Status | Off, idle, drying, tank full, sensor lost, plug offline |
| Turn-on level, Turn-off level, Humidity offset, Tank full threshold | Adjustable settings |

Turning it on by hand starts the machine right away if humidity is above the turn-off level. With a full tank the plug stays on, so that emptying it can be detected.

## Example: notification

```yaml
alias: Dehumidifier - tank full
mode: single
triggers:
  - trigger: state
    entity_id: binary_sensor.dehumidifier_tank_full
    to: "on"
actions:
  - action: notify.notify
    data:
      title: Dehumidifier
      message: The water tank is full or missing.
```

## License

[MIT](LICENSE)
