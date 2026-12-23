#pragma once
// Pure decisions for the thermostat package (firmware/packages/thermostat.yaml),
// kept here so the host tests can check them without ESPHome.

#include <cstdint>

namespace esphome {
namespace proflame2 {

// Why the thermostat must turn itself Off this second, or nullptr to carry on.
//
// The thermostat steps aside, and never relights on its own, after:
// - a person's flame or on/off command (manual_changes moved);
// - any safety OFF: emergency off, the runtime limit, a restart while burning
//   (safety_offs moved). This holds whatever the thermostat was doing: heating,
//   idle with the fire out at flame 0 in thermostat mode, or idle with the
//   power off. Before 2026-12-23 only a safety OFF while heating counted, so an
//   emergency off or the runtime limit while idle left Heat on, and it could
//   relight later.
// - the power bit dropping while it was heating, by any other path.
// Its own idle OFF, flame steps and resends move neither counter.
inline const char *thermostat_step_aside_reason(bool heat_mode, bool heating,
                                                uint32_t manual_changes, uint32_t seen_manual,
                                                uint32_t safety_offs, uint32_t seen_safety,
                                                bool was_burning, bool burning) {
  if (!heat_mode) return nullptr;
  if (manual_changes != seen_manual) return "manual change";
  if (safety_offs != seen_safety) return "safety OFF (emergency off, runtime limit or restart)";
  if (heating && was_burning && !burning) return "fire turned off by a safety rule";
  return nullptr;
}

}  // namespace proflame2
}  // namespace esphome
