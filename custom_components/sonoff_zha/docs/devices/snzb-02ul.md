# SNZB-02UL — E-ink temperature & humidity sensor

Bundled quirk: `sonoff_snzb02ul` · model: **SNZB-02UL** ·
real-device verification: **未验证 / not verified**

## What you get after installing the package

| Entity | What it does |
| --- | --- |
| **`Remote sensor source`** (switch) | Master switch for the remote-readings feature |
| **`External temperature source`** (select) | The package's native feature: pick the sensor whose temperature the display shows (no blueprint needed); present while `Remote sensor source` is on |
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

- **Turn on `Remote sensor source` before the remote readings work** — neither
  the bundled blueprint nor the native `External temperature source` Select
  forwards anything while this switch is off. Turning the switch on makes the
  blueprint re-sync the current values, and makes the native Select appear on
  the device page.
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

### The same feature without a blueprint

Installing the package also adds an **`External temperature source`** Select
(外部温度来源) to this device's page, which does the temperature half of the
blueprint above with no automation to create:

1. Turn on `Remote sensor source` (the Select appears while it is on).
2. On the device page, pick a temperature sensor from another device. Any
   `sensor.*` with the temperature device class qualifies (°C/°F/K are
   converted); the 02UL's own sensors are not offered.
3. That is the whole setup. The current reading is pushed straight away, then
   on every source update and once every 15 minutes; the choice is stored in
   the integration's settings and survives restarts. Turning
   `Remote sensor source` off removes the Select again.

What it covers and how it writes:

- **Temperature only.** The value goes to the quirk's remote-temperature
  attribute — cluster `0xFC11`, attribute `0xFFF1`, endpoint 1, signed
  centidegrees — through ZHA's `zha.set_zigbee_cluster_attribute` service, i.e.
  the very attribute the bundled blueprint writes; the quirk forwards it to the
  device as a physical `0x601E` packet. Humidity and pressure are **not** part
  of this — use the blueprint for those.
- Readings outside **−20 … 60 °C** are clamped to that window, and the value is
  snapped to **0.1 °C** before scaling — the same limits the blueprint accepts.
- Battery device: the write goes over the air, so a display that is asleep can
  refuse it. Wake it (press the button); the 15-minute refresh retries on its
  own and a failed write is logged.
- Blueprint **and** native Select at the same time: harmless, but the
  temperature is pushed twice. Pick one of the two.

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
the official knowledge-base guide; confirm on hardware during acceptance. For
the native Select in particular, confirm on a real device that ZHA reports the
device registry model as `SNZB-02UL` and that the remote-temperature attribute
lives on endpoint 1 — the feature only serves a model it recognises, and it
needs the device's ZHA (IEEE) identifier to write to.
