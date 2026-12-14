# SNZB-02UL — E-ink temperature & humidity sensor

Bundled quirk: `sonoff_snzb02ul` · model: **SNZB-02UL** ·
real-device verification: **未验证 / not verified**

## What you get after installing the package

| Entity | What it does |
| --- | --- |
| **`Remote sensor source`** (switch) | Master switch for the remote-readings feature |
| `Remote temperature data` (sensor) | Remote temperature shown on the E-ink display |
| `Remote humidity data` (sensor) | Remote humidity shown on the E-ink display |
| `Remote pressure data` (sensor) | Remote pressure shown on the E-ink display |
| `Comfort temperature min` / `max`, `Comfort humidity min` / `max` (number ×4) | The display's comfort band |
| `Display unit` (select) | Celsius / Fahrenheit |
| `Temperature offset` / `Humidity offset` (number ×2) | Calibration offsets for the local readings (±50) |
| `Dew Point` (sensor) | Calculated dew point |
| `VPD` (sensor) | Calculated vapor-pressure deficit, in hPa |

(ZHA's standard entities — local temperature, humidity, battery — appear as
usual.)

## Prerequisites

- **Turn on `Remote sensor source` before the remote readings work** — the
  bundled blueprint only forwards readings while this switch is on. Turning
  the switch on also triggers the blueprint to re-sync the current values.
- Battery device: it sleeps between reports — wake it (press the button)
  before writing settings; if a setting does not take effect, wake it again.
- Pairing (from the official guide): pull out the battery insulation sheet to
  power on; if pairing times out, press and hold the button for 5 seconds to
  re-enter pairing mode.

## Feature 1 — remote readings (blueprint "Sync Remote Sources to SNZB-02UL")

Forward external temperature, humidity and pressure to the E-ink display:

1. Settings → Automations & scenes → Automations → **Create automation** →
   choose **Sync Remote Sources to SNZB-02UL**.
2. Fill in the blueprint:
   - **SNZB-02UL target device** — the display that receives the readings;
   - **External temperature sensor** — **required**, from another device, any
     brand (°C/°F/K converted automatically);
   - **External humidity sensor** — optional;
   - **External pressure sensor** — optional.
3. Save. The automation forwards each enabled source when it updates (and on
   Home Assistant start). Readings appear on the device page and the E-ink
   display — after the source sensor's next report, not instantly.

## Feature 2 — weather on the display (blueprint "Weather Response → SNZB-02UL")

The SNZB-02UL asks for the current weather over the air; the bundled quirk
turns that request into a Home Assistant event and the blueprint answers it:

1. Settings → Automations & scenes → Automations → **Create automation** →
   choose **Weather Response → SNZB-02UL (ZHA / Zigbee2MQTT)**.
2. Fill in the blueprint:
   - **SNZB-02UL target device** — the display;
   - **Weather entity** — the `weather.*` entity to answer from.
3. Save. When the device requests the weather, the display updates from that
   entity. No switch on the device needs to be enabled for this.

Both blueprints are installed automatically with the package (Settings →
Automations & scenes → Blueprints) and support ZHA and Zigbee2MQTT devices.

Real-device verification: **未验证 / not verified** — the flows above follow
the official knowledge-base guide; confirm on hardware during acceptance.
