# ESP32 Proflame

A replacement controller for a Proflame 2 gas fireplace, built on an ESP32-S3-N16R8 with a CC1101 sub-GHz transceiver (315/433/868/915 MHz, SMA antenna).

## What is known

- RF: 315.000 MHz, OOK, symbol time about 415 µs. Protocol: Proflame 2, as decoded in [phidauex/proflame2-esp](https://github.com/phidauex/proflame2-esp) ([protocol notes](https://github.com/phidauex/proflame2-esp/blob/main/docs/protocol.md)).
- Every command is a 7-byte frame carrying the whole state: power, flame 0–6, fan 0–6, light 0–6, aux, secondary burner, pilot mode (CPI/IPI) and a thermostat flag. The fireplace has no readback.
- Recorded from the real remote: ON (flame 6, fan 2) and OFF. All other presets are generated and have not been tried on the fireplace. The cmd2 checksum mapping is still provisional; one more real-remote recording at a different flame or fan setting would confirm it.

## Layout

- `captures/flipper/Fire_on.sub`, `Fire_off.sub`: original Flipper Zero recordings of the real remote (2026-12-12).
- `captures/flipper/Proflame_Full/`: generated 68-file Flipper pack, with `manifest.json` (every state and payload) and `Tools/` (generator and decoder).
- `captures/flipper/Fireplace_Remote_Setup/`: 5-button Flipper Sub-GHz Remote map.

## Design

- `docs/design.md`: requirements and design (firmware choice, controls, thermostat, 12-hour limit, monitoring), with open questions.
