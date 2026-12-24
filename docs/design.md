# Requirements and design

Status: draft for Jack's review, 2026-12-17. No firmware yet.

Items marked **(guess)** are assumptions that need checking on the hardware or with Jack. Open questions are collected at the end.

## 1. Goal

Replace the Proflame 2 remote (broken screen) with a Wi-Fi controller that:

- gives full manual control of every function the remote has;
- runs a thermostat **on the ESP32 itself** when a temperature sensor is fitted (manual mode only without one), so it keeps working when Home Assistant or the network is down;
- never lets the burner run longer than a set limit (default 12 hours, chosen by each owner) without a new request, even across a power cut;
- reports metrics, logs and health into the existing home monitoring stack;
- is **usable by any Proflame 2 owner**, not only on Jack's fireplace and network (Jack, 2026-12-17: "mostly usable by anyone"). See section 9.

## 2. What we know about the fireplace

From the README and the maintainer's own Flipper recordings (kept out of git in `private/`):

- 315 MHz OOK, Proflame 2 protocol. Each remote has its own serial; it is configuration, never code (section 9).
- Every frame carries the **whole state**: power, flame 0–6, fan 0–6, light 0–6, aux, secondary burner, pilot mode (IPI/CPI), thermostat flag. There is **no readback**: the controller only knows what it last sent.
- The captured ON (flame 6, fan 2) and OFF work on the fireplace. Jack, 2026-12-17, about the generated Flipper pack: "I was using these files on the flipper and they were all working as expected." So the generated states and the checksum mapping are confirmed in practice; which individual files were tried isn't recorded.
- Prior art ([phidauex/proflame2-esp](https://github.com/phidauex/proflame2-esp), MIT, an ESPHome external component on ESP-IDF, ESP32-S3 supported): 5 repeats per command, at least 200 ms between commands, an RX path used only for pairing. It does not follow the OEM remote, and its docs tell you to pull the remote's batteries so the two don't fight. Its thermostat is a bang-bang loop on an HA sensor and shuts the burner off if that sensor goes away.

## 3. Firmware approach: ESPHome vs. our own

| | ESPHome + our own external component | Own firmware (ESP-IDF or Arduino + MQTT discovery) |
|---|---|---|
| HA integration | Native API, entities appear with no broker or YAML on the HA side | Write MQTT discovery payloads by hand; needs the broker up |
| Works without HA | Yes, all logic runs on the device | Yes |
| OTA, web UI, Wi-Fi fallback AP, safe mode after crash loops | Built in | Write or assemble each |
| Prometheus `/metrics` | Built in ([`prometheus:`](https://esphome.io/components/prometheus.html) on the web server) | Write it |
| Remote logs | Built in [`syslog:`](https://esphome.io/components/syslog/) component (UDP, RFC 5424) | Write it |
| Persistent state | `preferences` (NVS) with a write interval | NVS or a LittleFS file, full control |
| Proflame RF | Reuse/fork the prior-art component (MIT) | Port the encoder ourselves |
| Control over timing and safety logic | Full inside our C++ component; YAML glue around it | Full |
| Upkeep | ESPHome releases monthly and sometimes breaks external-component APIs; pin the version | We own every line, including Wi-Fi/OTA bugs |

**Recommendation: ESPHome, with the RF driver, safety timer and thermostat in one C++ external component that lives in this repo.**

- Almost everything that isn't fireplace-specific (OTA, HA API, metrics, syslog, web UI, Wi-Fi recovery) comes free and is well tested.
- The safety-critical parts (12-hour limit, min on/off, sensor fallback, boot-off rule) stay in our own code in one place, not spread across YAML lambdas, and not in Home Assistant.
- We vendor the prior-art protocol code (MIT, keep its licence notice) instead of pointing at someone else's `@main`, so an upstream change can't change what we transmit.
- Pin the ESPHome version in the repo and upgrade deliberately.

Own firmware becomes the better choice only if ESPHome's component model gets in the way of the RX/TX timing (CC1101 ISR) **(guess: unlikely, since the prior art already does both on ESP-IDF)**. We can revisit after the first bench build.

**Required ESPHome settings for "works without HA":** both [`api:`](https://esphome.io/components/api.html) and [`wifi:`](https://esphome.io/components/wifi/) default to `reboot_timeout: 15min`, so an HA or Wi-Fi outage would reboot the controller every 15 minutes, turn the fire off each time (7.3) and fire the reboot alert. The build sets `api: reboot_timeout: 0s`. For Wi-Fi we keep a long timeout (proposed 60 min) rather than 0, so a wedged network stack still recovers; the reboot then comes up off (section 7.3).

We would **not** use ESPHome's stock `thermostat:` climate: it only switches heat on/off, so flame modulation and our safety rules would end up in lambdas. A custom climate entity in our component is cleaner.

## 4. Hardware

### 4.1 Compute: yes, plenty

The ESP32-S3-N16R8 has two 240 MHz cores, 512 KB SRAM, 8 MB PSRAM and 16 MB flash. A thermostat is a few comparisons every few seconds plus a 91-bit radio frame now and then. ESPHome with Wi-Fi, API, web server, Prometheus and syslog uses well under half of one core and a few hundred KB of RAM **(guess, typical for ESPHome builds)**. There is no need for PSRAM at all. Running the logic locally is the right call.

### 4.2 Temperature sensor

| Sensor | Accuracy | Resolution | Interface | Notes |
|---|---|---|---|---|
| DHT11 | ±2 °C | 1 °C | single wire, slow | Too coarse for a 0.5 °C hysteresis; skip |
| DHT22 / AM2302 | ±0.5 °C | 0.1 °C | single wire, ≥2 s between reads | Fine if that's what's in the shop; known for occasional read failures and drift |
| SHT40 / SHT45 | ±0.2 °C / ±0.1 °C | 0.01 °C | I²C | Recommended: cheap (about $5–10 on a breakout), stable, has CRC |
| BME280 | ±0.5–1 °C | 0.01 °C | I²C | Adds pressure; self-heats a little |
| BMP180 | ±1 °C typ. (±2 °C max) | 0.1 °C | I²C (ESPHome `bmp085` platform) | Usable if already on hand; older and less accurate than the SHT40, no humidity |

Decision (Jack, 2026-12-17): he has a **DHT11**, so we buy an **SHT40** (or SHT45) on an I²C breakout as the primary sensor. The DHT11 is used only as a bench stand-in while the SHT40 is on its way; thermostat mode is not used for real on a DHT11.

Placement matters more than the sensor model:

- The fireplace's radiant heat will make a sensor near it read far too high. Put the sensor at least a few metres away, at seated height, out of direct line of sight of the glass **(guess: needs a test with HA sensors to pick the spot)**.
- Keep it off the ESP32 board itself (the S3 warms the board by a few degrees). A short cable or a separate small sensor enclosure works.
- The local sensor is the primary input; an HA sensor is a secondary cross-check (6.1).

**The HomePod mini in the room.** It has a temperature sensor, but getting it into HA is awkward (checked 2026-12-17):

- HA's own integrations (HomeKit Controller, Apple TV) can't read it.
- A community integration, [HomePod Sensor Link](https://github.com/barneyonline/ha-homepod-sensor-link) (HACS default since 2026-11-16, GPL-3.0), reads it locally over HomeKit. It needs HA 2026.12 or newer and HomeKit admin keys extracted from an encrypted iPhone backup, which may mean turning off SIP on an Apple Silicon Mac for a while. It's a few weeks old with little real-world feedback.
- The older route, an iOS Shortcuts automation posting to an HA webhook, is reported to stop running by itself after iOS 18 updates.
- The HomePod also warms itself a little while playing audio **(guess)**, and its reading updates slowly.

So the controller never depends on it. If Jack wants it later, it can be the secondary input.

### 4.3 Radio

Wiring for the generic ESP32-S3 + CC1101 build (also in `firmware/boards/esp32s3-cc1101.yaml`): VCC to 3V3 (never 5 V), GND, SCK GPIO12, MOSI GPIO11, MISO GPIO13, CSN GPIO10, GDO0 GPIO9, GDO2 unconnected. These avoid the N16R8's flash/PSRAM pins (26–37) and the strapping pins (0, 3, 45, 46). Attach the antenna before the board ever runs the firmware.

**Jack's module: EBYTE E07-M1101D (SMA), marked 433M.** Pins per EBYTE's datasheet (E07-M1101D-TH user manual v1.20, same 8-pin header): 1 GND, 2 VCC (1.8–3.6 V), 3 GDO0, 4 CSN, 5 SCK, 6 MOSI, 7 MISO/GDO1, 8 GDO2. On the board, pin 1 is the square pad; odd pins (1, 3, 5, 7) are one column, even pins (2, 4, 6, 8) the other.

**433 MHz board at 315 MHz.** The CC1101 chip itself covers 300–348 MHz, so it tunes to the Proflame frequency, but EBYTE specifies this module for 387–464 MHz: its matching network and filter are built for 433 MHz and will lose some power at 315 MHz **(guess: several dB to over 10 dB; not measured)**. The prior art recommends exactly this kind of 433 MHz module for Proflame and works with it, and a fireplace a few metres away needs little range. Nothing in software helps much: the firmware already uses the CC1101's maximum OOK power (PA table 0xC0, about +10 dBm). If range is poor on the bench: point the antenna well, try a 315 MHz antenna (a little better), or buy a 315 MHz-matched CC1101 module.

CC1101 on SPI with GDO0 wired (needed for receive). Use 315 MHz tuned parts if available **(guess: Jack's module is a multi-band board; check its matching network)**.

**Radio faults (built 2026-12-24, tested only against a simulated CC1101).** The controller reads the radio's main settings back before every command, after it, and every 10 s in between:

- Settings lost (a power dip): it sets the radio up again and carries on.
- No answer, or a command that breaks off: "Radio problem" turns on and the latest command is tried again, once a second after the first few tries, until it goes out. An OFF is never dropped, and it survives a restart.
- Out for more than a minute with the fire on, or with an ON waiting: OFF is sent when the radio works again, and the thermostat turns Off.
- The fireplace never confirms anything, so this shows that the radio sent the command, not that the fireplace heard it.

## 5. Manual controls (Home Assistant and on-device web UI)

**Entity layout (Jack, 2026-12-17: "Yes").** Home Assistant and HomeKit see native entities, so neither needs templates:

- **Fireplace** is a dimmable *light*: on/off is the fire, brightness is the flame height 1–6 (50 % = 3). HomeKit shows a dimmer.
- **Fan** is a *fan* with 6 speeds plus off. HomeKit shows a fan tile.
- **Thermostat** will be a *climate* entity (Heat/Off with a setpoint) once a sensor is fitted.
- Runtime remaining, Extend runtime, Emergency off, Last automatic off and the status-light settings stay as extra entities for dashboards and automations; leave them out of the HomeKit Bridge.

The light and fan drive the component's own power switch and level numbers (now internal), so the runtime limit, the boot-off rule and the runtime clock apply unchanged. A write that matches the current state sends nothing, so keeping the entities in step never restarts the runtime clock. The table below lists the underlying controls.

| Entity | Type | Range | Notes |
|---|---|---|---|
| Fireplace | switch | on/off | Turning on uses the last manual flame/fan/light |
| Flame | number | 1–6 | 0 is not "off" in the protocol; we hide it **(guess: does flame 0 with power on mean pilot only? test)** |
| Fan | number or HA fan | 0–6 | HA `fan` entity with 6 speeds is nicer in the UI |
| Light | light | off, 1–6 | brightness steps |
| Aux | switch | on/off | Only if the fireplace has an aux accessory |
| Secondary burner | switch | on/off | Only if fitted |
| Pilot mode | select | IPI / CPI | Config, rarely changed; hide under "configuration" |
| Thermostat | climate | OFF / HEAT, setpoint | See section 6 |
| Remaining runtime | sensor | minutes | Counts down from 12 h |
| Extend runtime | button | +12 h from now | Resets the safety timer |
| Resend state | button | | Re-transmits the current full state (useful after the OEM remote was used) |
| Emergency off | button | | Sends OFF three times, 300 ms apart, and disables the thermostat |
| Diagnostics | sensors | | Last TX time, TX count, last RX from OEM remote, sensor source, reboot reason |

Rules for sending:

- Every change sends one full-state frame (5 repeats) and then waits at least 200 ms before the next.
- Changes within 300 ms are coalesced into one frame, so dragging a slider doesn't flood the radio.
- The physical OEM remote still works. If the RX path hears a valid frame with our serial, we adopt that state as the new manual state, so HA stays truthful and the thermostat backs off (section 6.5). This is new compared with the prior art **(guess: needs a bench test that the CC1101 receives the remote cleanly)**.

## 6. Thermostat mode

**Built (2026-12-21), low-flame behaviour added 2026-12-22 (see the header of `firmware/packages/thermostat.yaml`):** `firmware/packages/thermostat.yaml`, ESPHome's `thermostat` climate on the ESP32 with the SHT40 (`packages/sht40.yaml`). Heat/Off, setpoint 15.5–26.5 °C (60–80 °F), deadband and overrun 0.5 °C, minimum on/off 15 min (substitutions `thermostat_min_on`/`thermostat_min_off`; bench tests use `-s thermostat_min_on 120 -s thermostat_min_off 120`, in seconds). Boots Off. A manual change to the fire turns the thermostat off and leaves the fire as set; the runtime limit, emergency off or a failed room sensor (6.4) turn it off and the fire stays out. Thermostat ignitions don't restart the runtime clock; turning it on or changing the setpoint does. The status light flickers orange while the thermostat has the fire lit and blue while the thermostat is on with the fire out (section 9.8).

**Finding (2026-12-22, live tests):** cmd1's low two bits are a mode (00 manual off, 01 manual on, 10/11 thermostat), and in thermostat mode the flame level is the heat request (per jeffgregx2/HACS-Proflame2's protocol notes). On Jack's fireplace:
- cmd1 0x03 with flame 6 from off: **beeps once and lights**.
- Flame 6 → 4 → 2 inside that mode: **silent**.
- Flame 0 inside that mode: **fire goes out, silently**.
- A frame with the bit set, power set and flame 6 does **not** turn it off (first test): "off" in thermostat mode is flame 0, not the power bit.
- Entering the mode at flame 0 from off: **beeps, no fire**. Then flame 0 → 6 inside the mode: **lights, silently**.
- Any fan change inside the mode **beeps**: fan up, fan down, and fan together with a flame change.
- Repeat with the fan preset (fan 6 sent with the fire off: nothing happens, no beep): mode + flame 6 beeps and lights, the fan starts ~5 min later once the firebox warms; mode + flame 0 puts the fire out silently and the fan keeps running; the plain OFF afterwards beeps and stops the fan.
So a quiet thermostat enters the mode once (one beep when Heat is chosen), lights, steps and turns off with the flame alone, and never touches the fan while it runs.
Safety OFFs always clear the bit and send a plain manual OFF. Since 2026-12-22 the normal build's thermostat uses this mode (quiet thermostat, see `firmware/packages/thermostat.yaml`); every person's command and every safety OFF is plain. `firmware/packages/flag_test.yaml` holds the test buttons.

On the night of 2026-12-22/23 the fire went out by itself after about nine hours with nothing sent, while the controller still had it lit at flame 6. The fireplace may stop after a long silence, as some remotes resend every few minutes. The thermostat now resends its unchanged command after "Thermostat resend interval" minutes with nothing sent (0 = never), only while the fireplace is in thermostat mode, never after an OFF, and without restarting the runtime clock. Tested 2026-12-23: repeated thermostat-mode commands, sent every minute while lit at flame 6, are silent.

### 6.1 Inputs

- **Primary:** the local SHT40, read every 10 s.
- **Secondary (optional):** an HA temperature sensor (for example the HomePod mini, if it's ever brought into HA), received over the ESPHome API (`homeassistant` sensor platform). Used as the fallback when the local sensor fails, and as a cross-check: if the two differ by more than 3 °C for 30 minutes, log a warning **(guess on thresholds)**.
- **Source order** is a setting (local first / HA first / local only). Default: **local first** while an HA sensor is configured, otherwise **local only**.
- A reading is **stale** after 5 minutes without an update **(guess)**.

### 6.2 Control loop (every 10 s)

- HEAT mode, setpoint `S`, room temperature `T`, hysteresis `h` (default 0.5 °C).
- Burner on when `T ≤ S − h`; burner off when `T ≥ S + h` (so a 1 °C band in total).
- **Flame modulation** while on, so the room approaches the setpoint gently instead of overshooting:
  - `T < S − 1.5 °C` → flame 6
  - `S − 1.5 ≤ T < S − 0.75` → flame 4
  - `S − 0.75 ≤ T < S + h` → flame 2 (lowest the user allows)
  - The flame steps are settings, and the max flame is capped by a "max thermostat flame" setting.
  - Flame changes no more often than every 5 minutes, and only one step band at a time, to avoid hunting and RF chatter.
- **Fan**: the thermostat leaves the fan **where the user set it** (Jack, 2026-12-17).
- **Light**: untouched by the thermostat.

### 6.3 Minimum times (protect the igniter and valve)

- Minimum on time and minimum off time: user settings, default **15 minutes** each (Jack, 2026-12-17).
- Maximum 6 ignitions per hour **(guess)**; beyond that, hold the burner off and log a warning.
- These do **not** apply to manual commands or to the safety off; a person can always turn it off at once.

### 6.4 Sensor fallback

1. Primary reading fresh → use it.
2. Primary stale → switch to the other source, log a warning, show "sensor source" in HA.
3. Both stale or out of range (below 5 °C or above 35 °C, or changing more than 3 °C in a minute) → **burner off**, thermostat stays in HEAT but reports "sensor fault", and an alert fires. It resumes by itself when a good reading returns.

**Built (2026-12-24), local sensor only, stricter than the plan above:** a failed sensor sends a safety OFF, turns the thermostat **Off** and switches on "Room sensor problem". The fire stays out until a person chooses Heat again; it does not resume by itself, and Heat is refused while the problem lasts.

- **Lost:** no usable reading for 5 minutes (`room_sensor_lost_s`).
- **Impossible:** three readings in a row outside 5–35 °C (`room_sensor_min_c`, `room_sensor_max_c`). Such readings never reach the average, so a single one does nothing.
- **Good again:** 12 usable readings in a row (2 minutes), which also flushes the average.
- **Not built:** the 3 °C-per-minute rule. A wrong but believable jump still passes, softened by the 2-minute average.
- A fire lit by hand is left alone: manual control doesn't use the sensor.

### 6.5 Manual use while in thermostat mode

- A manual on/off or flame change from HA, the web UI or the OEM remote **switches the thermostat to OFF** (manual wins). This is the simplest rule to reason about.
- Confirmed by Jack, 2026-12-17.

### 6.6 The fireplace's own thermostat flag

The protocol has a thermostat flag, used by the OEM remote's own thermostat mode. We **leave it at 0**: our loop decides on and off itself. **(guess: confirm the receiver doesn't do anything different with the flag set.)**

## 7. Runtime limit and power loss

### 7.1 Rule (Jack, 2026-12-17)

- The burner may run at most the **runtime limit** (default **12 hours**; each owner sets it, section 9.1) since the **last command from a person** other than OFF: turning it on, changing the flame or fan, or pressing Extend. Jack's example: on at low, later moved to high, so the clock counts from the move to high.
- Changes the thermostat makes itself do **not** restart the clock.
- The device can't tell an HA automation from a person, so every command arriving from HA, the web page or the OEM remote counts as a person.
- When the limit is reached the controller sends OFF (repeated 3 times, 300 ms apart), puts the thermostat in OFF, logs it, and raises an HA notification. A warning goes out 15 minutes before.

### 7.2 What is persisted

A small record in flash (ESPHome `preferences`, which is NVS: a key-value store with wear levelling; the "static file" in practice):

- the last manual settings (flame, fan, light), so turning on brings back what was used last;
- the thermostat setpoint and mode preference, and the runtime-limit setting;
- `burner_on` (bool): whether the controller last sent ON. Used only at boot (7.3).

Writes happen on changes only, a few per session. NVS will last far longer than the device at that rate.

### 7.3 Boot: always come up off (Jack, 2026-12-17)

Jack's reasoning: in a power cut the controller and the fireplace both lose power, so there is nothing to enforce while they're dark. When power comes back the controller reports online to Home Assistant, publishes OFF, and **never turns the burner on by itself at boot**.

The ESP32 can also restart **on its own** while the fireplace stays powered and possibly lit: a crash, the watchdog, an OTA update, or the USB cable being unplugged. To make "come up off" true in that case too:

1. On boot, read `burner_on`.
2. If it says the burner was on (or an OFF was still waiting for the radio), **send OFF once** (3 repeats), log "restarted while burner on, sent OFF", and raise an alert.
3. Otherwise send nothing.
4. Clear `burner_on`, publish OFF to HA, start idle.

Known behaviour: an OTA update during a burn turns the fire off. That's the price of never leaving the burner running without a controller watching it. **(Bench question: confirm Jack is fine with that, or allow an opt-in "OTA keeps the fire on" setting later.)**

This replaces the earlier resume-after-power-loss design (SNTP wait, resume with remaining time, optional DS3231 RTC), which is no longer needed.

## 8. Monitoring and logging

The controller works without any monitoring. For owners who run their own stack (Home Assistant, Prometheus, Loki, Grafana), the firmware offers these hooks, all optional and all configured per user.

### 8.1 Proposal

**Metrics, two paths:**

1. **Through Home Assistant.** The ESPHome entities appear in HA; if HA's Prometheus export is scraped, burner state, flame, fan, temperatures and runtime are there with no extra setup.
2. **Direct scrape of the device (`prometheus:` on the ESPHome web server, behind the same login).** This proves the controller itself is alive even when HA is down, which matters because the logic runs without HA. Suggested labels: `host="fireplace"`, `app="proflame"`.

Metrics the component exposes (as ESPHome sensors, so both paths get them):

| Metric | Why |
|---|---|
| burner requested, flame, fan, light, aux | what we last sent |
| room temperature, active source | thermostat input and fallback |
| setpoint, thermostat mode, heat demand | loop state |
| runtime used / remaining in session | runtime limit |
| ignitions in last hour | short-cycling |
| TX frames sent, RX frames heard from the OEM remote, RX decode errors | radio health |
| Wi-Fi RSSI, uptime, free heap, reboot reason | device health |

**Logs** (optional per user): ESPHome's built-in `syslog:` sends RFC 5424 over UDP (`firmware/packages/monitoring.yaml`). Point it at any syslog receiver, for example Grafana Alloy's `loki.source.syslog`, accepting only the controller's address. Send INFO and above; DEBUG stays on the serial/web log.

Events that should be easy to find, each a single log line: every TX (full state and its source: HA, web, thermostat, OEM remote, safety), thermostat on/off decisions with the temperature that caused them, sensor source switches, sensor faults, the runtime-limit auto-off and its 15-minute warning, boot with reboot reason and whether the boot sent OFF.

**Dashboard:** burner and flame over time against temperature and setpoint, runtime, RSSI/uptime, a log panel and alert history.

**Suggested alerts** (warnings):

| Rule | Condition |
|---|---|
| Fireplace controller down | direct scrape `up == 0` for 15 min, or the HA entity unavailable for 15 min |
| Thermostat sensor fault | thermostat in HEAT and sensor fault for 5 min |
| Runtime-limit auto-off | fired by the device; an HA phone notification is the quickest way to see it |
| Unexpected reboot | reboot reason not OTA/power-on |
| Short-cycling | more than 6 ignitions in an hour |
| Burner on with no controller | OEM remote heard turning the burner on while the controller says it's off |

**MQTT:** not needed. The ESPHome native API covers HA.

## 9. Usable by anyone

Reading of Jack's ask (guess, confirm): another Proflame 2 owner with an ESP32 and a CC1101 should be able to follow the README and get a working controller without editing code. Jack's own setup is just one configuration of it.

### 9.1 Generic core, personal configuration

- **No remote identity in code.** The serial and checksum constants are configuration (ESPHome `substitutions` in a git-ignored file), or **learned** with a pairing button: hold the original remote's button, the CC1101 hears it, and the device stores the serial and constants in flash. Prior art already has this flow; we keep it. A fireplace without a working remote can use a generated identity and the receiver's own learn button **(guess: check the Proflame 2 receiver's pairing procedure)**.
- **Fitted features are switches in config.** Fan, light, aux and secondary burner each have `enabled: true/false`. A disabled feature creates no HA entity and is always sent at a **fixed configured value**, defaulting to the original remote's own baseline (secondary 1, light 0, aux 0), so the frames stay as close as possible to what the real remote sends. (Jack's captured ON frame has secondary = 1; forcing 0 would send a frame his remote never sent.)
- **Jack's install:** flame and fan only; light, aux and secondary hidden (sent as 0, 0 and 1); pilot **IPI** (pilot bit 0, which matches his capture).
- **Any temperature sensor.** The thermostat takes any ESPHome sensor by `id` (SHT4x, DHT22, BME280, BMP180, an HA sensor). The SHT40 is the documented default, not a requirement.
- **Settings live on the device, not in the build** (so one prebuilt firmware fits everyone, 9.5): fitted features, runtime limit, minimum times and the optional log address are config entities in HA and the web page, stored in flash.
- **Units and limits.** °C or °F display, setpoint range, hysteresis, minimum times and flame steps are config with safe defaults. The runtime limit is the owner's choice (Jack, 2026-12-17: "Users should be able to decide"): default 12 hours, set in the config and adjustable on the device from 0.5 to 24 hours. Turning it off is possible only in the config (`runtime_limit: none`), never from the web page or HA, and logs a warning at every boot **(my reading of "decide"; confirm)**. A changed config value wins over the one saved on the device. Jack's own install keeps 12 hours.
- **Board profiles.** Pin maps as ESPHome packages: generic ESP32-S3 + CC1101 breakout (Jack's build), plus the LilyGO T-Embed CC1101 that the prior art supports. Classic ESP32 builds should work but are untested.
- **HA optional.** Everything works from the device's own web page; HA is an extra. Same for monitoring.
- **Temperature sensor optional** (Jack, 2026-12-17). With no sensor configured the device runs in **manual mode only**: no climate entity, no thermostat settings, everything else (controls, runtime limit, boot-off rule, monitoring) unchanged. Adding a sensor later and the `thermostat` package turns thermostat mode on.

### 9.2 Optional packages

Shipped as ESPHome `packages:` so a user includes only what they want:

| Package | What it adds |
|---|---|
| `core` (required) | radio, manual controls, runtime limit, boot-off rule, web UI |
| `thermostat` | climate entity and loop (section 6); needs a temperature sensor. Leave it out for manual mode only |
| `homeassistant` | HA API, HA sensor input, HA notifications |
| `monitoring` | Prometheus `/metrics` and syslog, with the endpoint as a substitution |
| `board-*` | pin maps |

An owner's own install is an example config that pulls these in, with their values in a git-ignored secrets file. Nothing about any one home (hosts, addresses, dashboards) goes in the core or the packages.

### 9.3 Documentation for a newcomer

- Getting started: parts list (with the SHT40), wiring diagram, flashing from the ESPHome dashboard or CLI. Power: USB 5 V is fine (Jack's plan).
- Placement: keep the controller and especially the temperature sensor away from the fireplace's heat; where exactly is the owner's call, and the docs only give guidance.
- Pairing with your own remote, and what to do without one.
- First test: **OFF first**, with the original remote at hand, then ON, then one setting at a time.
- Safety notes: keep the original remote, CO detector, what the 12-hour limit can and can't cover (7.3), "use at your own risk" for a gas appliance.
- Troubleshooting: no response from the fireplace, the original remote fighting the controller, Wi-Fi drops.

### 9.4 Setup workflow for a new user

Two ways in, one ending:

- **Easy:** wire the parts from the README diagram, open the project's web page in Chrome, plug in by USB and click Install (ESPHome web flasher, prebuilt firmware), then enter Wi-Fi in the browser (Improv).
- **Custom:** copy the example YAML that pulls our packages from GitHub, add `secrets.yaml`, flash from the ESPHome dashboard or CLI.
- **Then:** open the device web page or HA (auto-discovered), press **Pair remote** and a few buttons on the original remote; test **Off** first, then **On**; switch off features the fireplace doesn't have; set the runtime limit, minimum times and, if wanted, a log address.

### 9.6 Security (Jack, 2026-12-17: "good security")

What the build does:

- **Device web page:** on the home network at `http://<name>.local` (and the device's IP), works without HA, behind a username and password (ESPHome `web_server` auth). The Prometheus `/metrics` endpoint sits behind the same login (checked in ESPHome 2026.12.1: it registers through the guarded handler), so a Prometheus scrape job needs `basic_auth`.
- **Home Assistant link:** the ESPHome native API with its encryption key (Noise protocol), so HA traffic is encrypted and only a client with the key can control the fireplace.
- **Behind a reverse proxy (optional, built 2026-12-23, not yet run on a board):** `web_access: allowed_ips:` makes the web server answer only the listed IPv4 addresses, for example a proxy that adds HTTPS and its own sign-in; everyone else gets 403 before any login. Off unless the block is in the YAML. The setup hotspot is exempt (told apart by the hotspot's own address, because its 192.168.4.x range is also a common home range), and Home Assistant and OTA don't use the web server. The proxy must pass `Host` and `Origin` unchanged and keep the request's headers under 1024 bytes. When the proxy's sign-in runs out, the page says so and reloads instead of looking live with dead buttons.
- **Updates:** OTA needs a password.
- **Setup hotspot:** only appears when the home Wi-Fi can't be reached, and has its own password.
- **No shared secrets:** every install has its own keys and passwords in its own git-ignored `secrets.yaml`; nothing in the repo works as a default login. A placeholder serial of 0 means "not paired", and the controller refuses to transmit until it has a real identity.
- **Pairing** only listens for 60 s after someone presses Pair, and needs the physical original remote.

Limits to be honest about:

- The web page is **plain HTTP** with basic auth: someone already on the same network could sniff the password. ESPHome's web server doesn't do HTTPS on the ESP32 **(guess, check before publishing)**. So: keep it on the home or IoT network, never port-forward it, and use HA (which has its own login and TLS) for access from outside.
- **The easy browser-flash path** can't ship a password or key everyone shares. Proposed: the prebuilt firmware comes up with the web page and API locked until the owner sets a password during first setup, or the owner "adopts" it in the ESPHome dashboard, which generates their own keys and rebuilds. Decide before publishing (open question).

### 9.7 Device web page (Jack, 2026-12-17: "friendly for mobile or a laptop")

- First build: ESPHome's standard page (`web_server` version 3), a generic list of controls. Leave out `packages/web_page.yaml` and the `fireplace_page:` block to keep it.
- **Built 2026-12-23, not yet run on a board:** our own fireplace page, served from the device itself (no internet needed, embedded in the firmware with `web_server: js_include`; files in `firmware/web/`). Big **On/Off**, flame and fan sliders, the runtime countdown with **Extend**, a clearly separate **Emergency off**, current temperature and setpoint when a sensor is fitted, and settings (runtime limit, fitted features, minimum times, pairing) behind a Settings section. Layout adapts from phone to laptop; large touch targets; works in light and dark mode.
- **Turn off** and **Emergency off** also turn the thermostat off, so it can't relight a fire someone just put out. With the fire out, the flame buttons only choose the flame for **Light the fire**; they never light it.
- The page says it shows the last command sent, because the fireplace can't report back.
- `components/fireplace_page` keeps 24 hours of room temperature and flame in RAM (5-minute steps, empty after a restart) and serves them at `/fireplace.json`, behind the same login as the page. It isn't an entity, so it adds nothing to Home Assistant or Prometheus.
- The header shows the device's friendly name. An owner's own name and logo are an optional `brand:` setting, kept in their private config.
- The page has no log view; use `esphome logs` or the monitoring package.
- Temperatures on the page are in °F, like the thermostat settings.

### 9.8 Status light (Jack, 2026-12-17: "Build it like you described")

The board's own RGB LED (WS2812, `status_led_pin`, GPIO48 on most S3-N16R8 boards) shows what the controller is doing, in this priority order: fast red blink = radio fault (the CC1101 did not keep its settings at boot); white = sending a command; cyan blink = pairing a remote; slow amber blink = last 15 minutes before the runtime limit; flickering orange = fire lit by the thermostat; flickering red = fire lit by hand (flame-like, never fully dark, unlike the fault blink); both brighter at higher flame; slow purple pulse = no Wi-Fi; flickering blue = thermostat on, fire out; off = fireplace off. Thermostat colours changed 2026-12-22 at Jack's request (before: blue heating, green at setpoint, orange for any fire). "Status light" (switch) turns it off for a dark room and "Status light brightness" scales it; both are kept across restarts. Package: `firmware/packages/status_light.yaml`, optional.

### 9.9 Wi-Fi details survive updates

ESPHome stores Wi-Fi details entered on the setup hotspot under a key derived from the build's configuration when the YAML names a network, so every new build forgot them (seen 2026-12-17). When the YAML names no network the key is fixed, so the details survive every update. The build therefore has no `ssid`/`password`: everyone, the easy path included, enters the home network once on the "Fireplace setup" hotspot. Until it is set up the device reboots every 60 minutes (`wifi: reboot_timeout`), which is harmless because it boots off. Someone who prefers the network in `secrets.yaml` can add `ssid`/`password` back; the YAML then wins.

### 9.5 Publishing

- **Licence: MIT** (Jack, 2026-12-17: "MIT is great"). `LICENSE` is committed. The radio code copied from proflame2-esp (also MIT) keeps its original copyright notice.
- **Captures:** done 2026-12-17, at Jack's request. The captures moved to the git-ignored `private/` and git history was rewritten so no commit contains them; a scan of every object in the repository found no trace of the remote's serial. A bundle of the old history is kept outside the repo as an undo (`~/Development/esp32-proflame-before-history-rewrite.bundle`, still contains the serial; delete it once you're happy). This repo can now be published as is.
- **When:** public once there is a working build (Jack, 2026-12-17).
- **Upstream:** the protocol component might be better contributed back to proflame2-esp than forked, with our thermostat, safety timer and packages on top. Open question.

## 10. Safety

- Keep the OEM remote with batteries in the house as a manual fallback.
- CO detector near the fireplace (Jack likely has one; confirm).
- Test order on every new build: capture-matched OFF first, with the OEM remote at hand (repo `AGENTS.md`).
- No firmware path may block a manual OFF: OFF bypasses min-on time, coalescing and thermostat rules.
- The watchdog stays on; a crash loop drops into ESPHome safe mode, which sends nothing.

## 11. Build order

1. Bench: ESP32-S3 + CC1101, ESPHome with the vendored protocol code, transmit capture-matched OFF and ON, confirm on the fireplace.
2. Verify generated states one at a time (flame 3 / fan 4, then light, aux, secondary). Record each result in the repo.
3. RX: confirm we decode the OEM remote and adopt its state.
4. Manual entities in HA, metrics and logs into the monitoring stack.
5. Runtime limit and boot-off rule, tested by resetting the ESP32 mid-session.
6. Thermostat with the local sensor, then HA sensor and fallback.

## 12. Open questions for Jack

1. ~~**Sensor:**~~ Answered 2026-12-17: DHT11 in the shop, buy an SHT40. Which breakout (Adafruit, SparkFun or a generic one) is up to you; any I²C SHT40 works.
2. **HA sensor:** do you want the HomePod mini in HA as a secondary input (HomePod Sensor Link, see 4.2), or should we go local only for now (proposed)?
3. ~~**12-hour clock:**~~ Answered 2026-12-17: from the last command from a person other than OFF (7.1).
4. ~~**Power loss:**~~ Answered 2026-12-17: come up off, report online (7.3).
5. ~~**Receiver fail-safe / UPS:**~~ Moot: the fireplace loses power too (7.3).
6. ~~**Manual change during thermostat mode:**~~ Answered: thermostat switches off (6.5).
7. ~~**Fireplace features:**~~ Answered: flame and fan only, pilot IPI (9.1).
8. ~~**Fan in thermostat mode:**~~ Answered: stays where the user set it (6.2).
9. ~~**Min on/off times:**~~ Answered: user setting, default 15 min each (6.3).
10. ~~**Setpoint limits:**~~ Answered: 60–80 °F (about 16–27 °C).
11. ~~**Where it lives:**~~ Answered: USB power; placement is the owner's call, documented (9.3).
12. ~~**Logs into Loki:**~~ Answered: yes, optional per user (8.1).
13. ~~**Repo:**~~ Answered: public once something works (9.5).
14. **"Usable by anyone":** is the reading in 9 right (any Proflame 2 owner, via README and config), or did you mean something narrower, such as anyone in your household using it easily?
15. ~~**Publishing:**~~ Answered 2026-12-17: MIT, history rewritten to remove the remote ID (9.5).
16. **Upstream:** the "radio code" is proflame2-esp's code that builds and sends the 7-byte Proflame frame over the CC1101. Copy it into this repo (proposed, so their changes can't change what we transmit), or send our improvements back to them as well?
17. ~~**Hard cap:**~~ Answered 2026-12-17: owners decide; default 12 hours (9.1). Confirm that "decide" includes turning it off.
18. **OTA during a burn:** OK that an update or restart while the fire is on turns it off (7.3)? Seen 2026-12-17: an update pushed while Jack had the fire on turned it off. Proposal: refuse OTA while burning unless forced, or at least check before every update.
19. **Easy-path security:** for the prebuilt firmware, set the password on first setup, or require adoption in the ESPHome dashboard (9.6)?
