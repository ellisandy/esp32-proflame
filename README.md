# ESP32 Proflame

A replacement controller for Proflame 2 gas fireplaces (MIT licence, meant for any Proflame 2 owner). The reference build is built on an ESP32-S3-N16R8 with a CC1101 sub-GHz transceiver (315/433/868/915 MHz, SMA antenna).

## What is known

- RF: 315.000 MHz, OOK, symbol time about 415 µs. Protocol: Proflame 2, as decoded in [phidauex/proflame2-esp](https://github.com/phidauex/proflame2-esp) ([protocol notes](https://github.com/phidauex/proflame2-esp/blob/main/docs/protocol.md)).
- Every command is a 7-byte frame carrying the whole state: power, flame 0–6, fan 0–6, light 0–6, aux, secondary burner, pilot mode (CPI/IPI) and a thermostat flag. The fireplace has no readback.
- Recorded from the real remote: ON (flame 6, fan 2) and OFF. The generated Flipper presets were also used on the maintainer's fireplace and worked as expected, which confirms the checksum mapping in practice.

## Layout

- `components/proflame2/`: the ESPHome component. Started as a copy of [proflame2-esp](https://github.com/dangerouslaser/proflame2-esp) (MIT, see its `NOTICE.md`); this project adds the runtime limit, boot-off rule, saved settings and a host-testable encoder.
- `components/fireplace_page/`: the 24-hour history and optional header name for the web page.
- `components/web_access/`: optional list of the only addresses the web page answers, for a controller behind a reverse proxy.
- `firmware/`: example config (`fireplace.yaml`), board pin maps (`boards/`), optional packages (`packages/`) and the device's web page (`web/`).
- `hardware/`: the rev A carrier board (`carrier/`) and a 3D-printed case for the perfboard build (`case/`).
- `tests/host/`: encoder and decoder tests that run on a computer (`tests/host/run.sh`).
- `docs/`: design and, later, setup guides.
- `private/` (git-ignored, local only): the maintainer's own Flipper recordings and generated pack. They identify one remote, so they are never committed.

## Design

- `docs/design.md`: requirements and design (firmware choice, controls, thermostat, 12-hour limit, monitoring), with open questions.

## Building (work in progress, not yet tested on a fireplace)

```sh
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp firmware/secrets.example.yaml firmware/secrets.yaml   # then edit it
.venv/bin/esphome compile firmware/fireplace.yaml
tests/host/run.sh
```

Wiring for the generic ESP32-S3 + CC1101 build is in `firmware/boards/esp32s3-cc1101.yaml`. Power it from USB. Keep the controller, and especially a temperature sensor, away from the fireplace's heat.

**Before you trust it:** the first thing to test on a new build is OFF, with the original remote in reach.
