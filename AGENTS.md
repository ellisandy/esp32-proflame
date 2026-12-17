# Agent instructions

Firmware and tools for Jack's ESP32-S3 + CC1101 Proflame 2 fireplace controller.

- Never commit secrets: Wi-Fi passwords, API keys, Home Assistant tokens, OTA passwords. Use a git-ignored `secrets.yaml` / `secrets.h` with a committed placeholder example.
- `captures/` is reference data from the real remote. Do not edit or regenerate the original recordings (`Fire_on.sub`, `Fire_off.sub`).
- Transmitting controls a gas appliance. Do not claim a command works until it has been seen working on the fireplace, and keep the capture-matched OFF command as the first thing tested in any new build.
- Treat the remote's serial as private to this repository.
