# Requirements and design

Status: draft for Jack's review, 2026-12-17. No firmware yet.

Items marked **(guess)** are assumptions that need checking on the hardware or with Jack. Open questions are collected at the end.

## 1. Goal

Replace the Proflame 2 remote (broken screen) with a Wi-Fi controller that:

- gives full manual control of every function the remote has;
- runs a thermostat **on the ESP32 itself**, so it keeps working when Home Assistant or the network is down;
- never lets the burner run longer than a set limit (default 12 hours, chosen by each owner) without a new request, even across a power cut;
- reports metrics, logs and health into the existing home monitoring stack;
- is **usable by any Proflame 2 owner**, not only on Jack's fireplace and network (Jack, 2026-12-17: "mostly usable by anyone"). See section 9.

## 2. What we know about the fireplace

From the README and the maintainer's own Flipper recordings (kept out of git in `private/`):

- 315 MHz OOK, Proflame 2 protocol. Each remote has its own serial; it is configuration, never code (section 9).
- Every frame carries the **whole state**: power, flame 0–6, fan 0–6, light 0–6, aux, secondary burner, pilot mode (IPI/CPI), thermostat flag. There is **no readback**: the controller only knows what it last sent.
- Only the captured ON (flame 6, fan 2) and OFF are proven on the fireplace. Every other state is generated and unproven. The cmd2 checksum mapping is provisional.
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
- The safety-critical parts (12-hour limit, min on/off, sensor fallback, power-loss resume) stay in our own code in one place, not spread across YAML lambdas, and not in Home Assistant.
- We vendor the prior-art protocol code (MIT, keep its licence notice) instead of pointing at someone else's `@main`, so an upstream change can't change what we transmit.
- Pin the ESPHome version in the repo and upgrade deliberately.

Own firmware becomes the better choice only if ESPHome's component model gets in the way of the RX/TX timing (CC1101 ISR) **(guess: unlikely, since the prior art already does both on ESP-IDF)**. We can revisit after the first bench build.

**Required ESPHome settings for "works without HA":** both [`api:`](https://esphome.io/components/api.html) and [`wifi:`](https://esphome.io/components/wifi/) default to `reboot_timeout: 15min`, so an HA or Wi-Fi outage would reboot the controller every 15 minutes, run the power-loss path each time and fire the reboot alert. The build sets `api: reboot_timeout: 0s`. For Wi-Fi we keep a long timeout (proposed 60 min) rather than 0, so a wedged network stack still recovers; the reboot then resumes safely from flash (section 7.3).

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

CC1101 on SPI with GDO0 wired (needed for receive). Use 315 MHz tuned parts if available **(guess: Jack's module is a multi-band board; check its matching network)**.

## 5. Manual controls (Home Assistant and on-device web UI)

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
- **Fan**: follows a setting (off / fixed level / "auto" that runs the fan only after the burner has been on 10 minutes, so it doesn't blow cold air) **(guess: check what Jack's fan does with a cold firebox)**.
- **Light**: untouched by the thermostat.

### 6.3 Minimum times (protect the igniter and valve)

- Minimum on time: 10 minutes **(guess)**.
- Minimum off time: 5 minutes **(guess)**.
- Maximum 6 ignitions per hour **(guess)**; beyond that, hold the burner off and log a warning.
- These do **not** apply to manual commands or to the safety off; a person can always turn it off at once.

### 6.4 Sensor fallback

1. Primary reading fresh → use it.
2. Primary stale → switch to the other source, log a warning, show "sensor source" in HA.
3. Both stale or out of range (below 5 °C or above 35 °C, or changing more than 3 °C in a minute) → **burner off**, thermostat stays in HEAT but reports "sensor fault", and an alert fires. It resumes by itself when a good reading returns.

### 6.5 Manual use while in thermostat mode

- A manual on/off or flame change from HA, the web UI or the OEM remote **switches the thermostat to OFF** (manual wins). This is the simplest rule to reason about.
- Alternative, if Jack prefers: a manual change holds for 2 hours, then the thermostat takes over again. Open question.

### 6.6 The fireplace's own thermostat flag

The protocol has a thermostat flag, used by the OEM remote's own thermostat mode. We **leave it at 0**: our loop decides on and off itself. **(guess: confirm the receiver doesn't do anything different with the flag set.)**

## 7. 12-hour maximum runtime and power loss

### 7.1 Rule

- The burner may run at most the **runtime limit** (default **12 hours**; each owner sets it, section 9.1) since the last explicit "on" or "extend" from a person (HA, web UI, OEM remote). Thermostat cycles do **not** reset the clock; only a person does. **(Interpretation: open question below.)**
- At 12 h the controller sends OFF (repeated 3 times, 300 ms apart), puts the thermostat in OFF, logs it, and raises an HA notification. A warning goes out 15 minutes before.

### 7.2 What is persisted

A small record in flash (ESPHome `preferences`, which is NVS: a key-value store with wear levelling; Jack's "static file" in practice). Fields:

- `burner_requested` (bool), last full state sent, thermostat mode and setpoint;
- `session_started_at` (Unix time from SNTP, if known);
- `runtime_used_s` (seconds the burner has been on in this session).

Writes: on every state change, and every 5 minutes while the burner is on. That is at most about 12 writes an hour; NVS on a 16 MB chip will last decades at that rate.

### 7.3 Power loss behaviour

A power cut to the ESP32 does not necessarily stop the fireplace. **(guess: Proflame 2 receivers usually have battery backup, so the burner may keep burning while the controller is dark.)** So on boot:

1. Read the record. If the burner was not requested, send nothing and start idle.
2. If it was requested:
   - When SNTP time is available (wait up to 60 s after Wi-Fi), compute `elapsed = now − session_started_at`. If `elapsed ≥ 12 h`, send OFF. Otherwise resume with the remaining time and re-send the stored full state.
   - If there is no time after 60 s (Wi-Fi or internet down), we can't know how long we were dark, so we **send OFF** **(safest default; open question)**.
3. Any boot that wasn't a clean OTA restart logs the reboot reason and raises an alert.

**What this cannot cover:** while the ESP32 has no power, nothing enforces the 12-hour limit. The fireplace keeps whatever state it was last sent until the controller comes back. Options:

- a small UPS or USB power bank on the controller's 5 V supply, so it keeps running through short outages;
- a fail-safe timeout in the Proflame receiver itself, if it has one **(not a claim: check the receiver's manual; open question)**.

A DS3231 battery-backed RTC module (about $5) would make this exact without network time. Optional, open question.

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
- **Fitted features are switches in config.** Fan, light, aux and secondary burner each have `enabled: true/false`; disabled features create no HA entity and are always sent as 0/off.
- **Any temperature sensor.** The thermostat takes any ESPHome sensor by `id` (SHT4x, DHT22, BME280, an HA sensor). The SHT40 is the documented default, not a requirement.
- **Units and limits.** °C or °F display, setpoint range, hysteresis, minimum times and flame steps are config with safe defaults. The runtime limit is the owner's choice (Jack, 2026-12-17: "Users should be able to decide"): default 12 hours, any value allowed. Turning it off needs an explicit `runtime_limit: none` and logs a warning at every boot **(my reading of "decide"; confirm)**. Jack's own install keeps 12 hours.
- **Board profiles.** Pin maps as ESPHome packages: generic ESP32-S3 + CC1101 breakout (Jack's build), plus the LilyGO T-Embed CC1101 that the prior art supports. Classic ESP32 builds should work but are untested.
- **HA optional.** Everything works from the device's own web page; HA is an extra. Same for monitoring.
- **Temperature sensor optional** (Jack, 2026-12-17). With no sensor configured the device runs in **manual mode only**: no climate entity, no thermostat settings, everything else (controls, runtime limit, power-loss resume, monitoring) unchanged. Adding a sensor later and the `thermostat` package turns thermostat mode on.

### 9.2 Optional packages

Shipped as ESPHome `packages:` so a user includes only what they want:

| Package | What it adds |
|---|---|
| `core` (required) | radio, manual controls, 12-hour limit, power-loss resume, web UI |
| `thermostat` | climate entity and loop (section 6); needs a temperature sensor. Leave it out for manual mode only |
| `homeassistant` | HA API, HA sensor input, HA notifications |
| `monitoring` | Prometheus `/metrics` and syslog, with the endpoint as a substitution |
| `board-*` | pin maps |

An owner's own install is an example config that pulls these in, with their values in a git-ignored secrets file. Nothing about any one home (hosts, addresses, dashboards) goes in the core or the packages.

### 9.3 Documentation for a newcomer

- Getting started: parts list (with the SHT40), wiring diagram, flashing from the ESPHome dashboard or CLI.
- Pairing with your own remote, and what to do without one.
- First test: **OFF first**, with the original remote at hand, then ON, then one setting at a time.
- Safety notes: keep the original remote, CO detector, what the 12-hour limit can and can't cover (7.3), "use at your own risk" for a gas appliance.
- Troubleshooting: no response from the fireplace, the original remote fighting the controller, Wi-Fi drops.

### 9.4 Publishing

- **Licence: MIT** (Jack, 2026-12-17: "MIT is great"). `LICENSE` is committed. The radio code copied from proflame2-esp (also MIT) keeps its original copyright notice.
- **Captures:** done 2026-12-17, at Jack's request. The captures moved to the git-ignored `private/` and git history was rewritten so no commit contains them; a scan of every object in the repository found no trace of the remote's serial. A bundle of the old history is kept outside the repo as an undo (`~/Development/esp32-proflame-before-history-rewrite.bundle`, still contains the serial; delete it once you're happy). This repo can now be published as is.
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
5. 12-hour timer and power-loss resume, tested by pulling power mid-session.
6. Thermostat with the local sensor, then HA sensor and fallback.

## 12. Open questions for Jack

1. ~~**Sensor:**~~ Answered 2026-12-17: DHT11 in the shop, buy an SHT40. Which breakout (Adafruit, SparkFun or a generic one) is up to you; any I²C SHT40 works.
2. **HA sensor:** do you want the HomePod mini in HA as a secondary input (HomePod Sensor Link, see 4.2), or should we go local only for now (proposed)?
3. **12-hour clock:** should it count from the last time a person turned it on or extended it (proposed), or total burner-on time, or reset with each thermostat cycle?
4. **Power loss without network time:** send OFF on boot (proposed), or trust the stored remaining time? Or add a ~$5 DS3231 RTC so the device always knows how long it was dark?
5. **Receiver fail-safe:** does your fireplace's manual mention any built-in auto-off or timeout on the receiver? And do you want a UPS or power bank on the controller so the 12-hour limit holds through short outages?
6. **Manual change during thermostat mode:** switch the thermostat off (proposed), or hold the manual setting for a while and then resume?
7. **Fireplace features:** which of fan, light, aux and secondary burner does your fireplace actually have? Do you run IPI or CPI pilot?
8. **Fan in thermostat mode:** off, a fixed level, or start after a delay?
9. **Min on/off times:** are 10 min on / 5 min off / 6 ignitions per hour acceptable, or does the fireplace manual say anything?
10. **Setpoint limits:** proposed range 10–28 °C (or °F display?), default 20 °C.
11. **Where it lives:** where will the ESP32 and sensor be mounted, and is there 5 V power there?
12. **Logs into Loki:** send device logs to Loki, or keep metrics via HA only for now?
13. **Repo:** when do you want it on GitHub, and public from the start or private first?
14. **"Usable by anyone":** is the reading in 9 right (any Proflame 2 owner, via README and config), or did you mean something narrower, such as anyone in your household using it easily?
15. ~~**Publishing:**~~ Answered 2026-12-17: MIT, history rewritten to remove the remote ID (9.4).
16. **Upstream:** the "radio code" is proflame2-esp's code that builds and sends the 7-byte Proflame frame over the CC1101. Copy it into this repo (proposed, so their changes can't change what we transmit), or send our improvements back to them as well?
17. ~~**Hard cap:**~~ Answered 2026-12-17: owners decide; default 12 hours (9.1). Confirm that "decide" includes turning it off.
