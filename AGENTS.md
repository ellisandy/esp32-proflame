# Agent instructions

Firmware and tools for Jack's ESP32-S3 + CC1101 Proflame 2 fireplace controller.

- Never commit secrets: Wi-Fi passwords, API keys, Home Assistant tokens, OTA passwords. Use a git-ignored `secrets.yaml` / `secrets.h` with a committed placeholder example.
- Jack's Flipper captures live in the git-ignored `private/captures/` and must never be committed: they encode his remote's serial. Do not edit or regenerate the original recordings (`Fire_on.sub`, `Fire_off.sub`). Git history was rewritten on 2026-12-17 to remove them.
- The project is MIT-licensed and meant to be usable by any Proflame 2 owner: no remote serial, Wi-Fi details or home-infra specifics in committed code, docs or examples. Use placeholders.
- Transmitting controls a gas appliance. Do not claim a command works until it has been seen working on the fireplace, and keep the capture-matched OFF command as the first thing tested in any new build.
- Treat the remote's serial as private: it stays in `private/` and in git-ignored secrets files only.
- Checks before committing: `tests/host/run.sh` (also checks the encoder against the private capture pack when it is present), `.venv/bin/esphome config firmware/fireplace.yaml`, and `tests/host/check_no_serial.sh` (checks tree and history for the serial without printing it).
- Changes to `components/proflame2/` that come from upstream stay distinguishable: mark our additions with `esp32-proflame` comments and keep upstream changes in their own commits.
- Never flash or transmit without Jack present: a build is only "working" after OFF and ON are seen on the fireplace.
- Before any flash or OTA, and before opening the USB serial port (it resets the board), check the fireplace is off: any restart while burning sends OFF.
