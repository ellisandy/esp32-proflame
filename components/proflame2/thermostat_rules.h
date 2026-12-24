#pragma once
// Pure decisions for the thermostat package (firmware/packages/thermostat.yaml),
// kept here so the host tests can check them without ESPHome.

#include <cmath>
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

// Decides whether the room sensor can be trusted to run the fire.
//
// A lost sensor doesn't say so: its last reading just stays, so without this
// the thermostat would heat on an old number until the runtime limit.
//
// - Impossible readings are dropped before they reach the average. One is
//   ignored; three in a row are a fault.
// - No good reading for the "lost" time is a fault.
// - A fault ends after a full average's worth of good readings in a row, so
//   nothing from before the fault is left in the average by then.
//
// The caller puts the fire out and turns the thermostat Off on a fault. A fault
// that ends never relights anything: a person has to choose Heat again.
class RoomSensorWatch {
 public:
  static constexpr uint8_t kBadInARow = 3;
  static constexpr uint8_t kGoodToRecover = 12;  // the smoothing window in thermostat.yaml

  // One reading in °C. True when it may be used.
  bool accept(float celsius, float min_c, float max_c, uint32_t now_ms) {
    if (!(celsius >= min_c && celsius <= max_c)) {  // NaN lands here too
      this->good_run_ = 0;
      if (this->bad_run_ < kBadInARow) this->bad_run_++;
      if (this->bad_run_ >= kBadInARow && this->fault_ == nullptr)
        this->fault_ = "room sensor readings are impossible";
      return false;
    }
    this->bad_run_ = 0;
    this->last_good_ms_ = now_ms;
    if (this->good_run_ < kGoodToRecover) this->good_run_++;
    if (this->good_run_ >= kGoodToRecover) this->fault_ = nullptr;
    return true;
  }

  // Call often. The fault, or nullptr while the sensor can be trusted. Before
  // the first reading the time counts from start-up.
  const char *check(uint32_t now_ms, uint32_t lost_ms) {
    if (now_ms - this->last_good_ms_ >= lost_ms) {
      this->good_run_ = 0;
      if (this->fault_ == nullptr) this->fault_ = "room sensor stopped answering";
    }
    return this->fault_;
  }
  const char *fault() const { return this->fault_; }

 protected:
  const char *fault_{nullptr};
  uint32_t last_good_ms_{0};
  uint8_t bad_run_{0};
  uint8_t good_run_{0};
};

}  // namespace proflame2
}  // namespace esphome
