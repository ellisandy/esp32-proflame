# Agent instructions

Firmware and tools for Jack's ESP32-S3 + CC1101 Proflame 2 fireplace controller.

- Never commit secrets: Wi-Fi passwords, API keys, Home Assistant tokens, OTA passwords. Use a git-ignored `secrets.yaml` / `secrets.h` with a committed placeholder example.
- Jack's Flipper captures live in the git-ignored `private/captures/` and must never be committed: they encode his remote's serial. Do not edit or regenerate the original recordings (`Fire_on.sub`, `Fire_off.sub`). Git history was rewritten on 2026-12-17 to remove them.
- The project is MIT-licensed and meant to be usable by any Proflame 2 owner: no remote serial, Wi-Fi details or home-infra specifics in committed code, docs or examples. Use placeholders.
- Transmitting controls a gas appliance. Do not claim a command works until it has been seen working on the fireplace, and keep the capture-matched OFF command as the first thing tested in any new build.
- Treat the remote's serial as private: it stays in `private/` and in git-ignored secrets files only.
