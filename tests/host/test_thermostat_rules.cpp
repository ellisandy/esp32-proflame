// Host tests for thermostat_rules.h: when the thermostat must turn itself Off.
// One case per OFF path, in each state the thermostat can be in.

#include "../../components/proflame2/thermostat_rules.h"

#include <cstdio>
#include <cstring>

using esphome::proflame2::thermostat_step_aside_reason;

static int failures = 0;

// States the thermostat can be in with Heat on.
struct State {
  const char *name;
  bool heating;  // climate action HEATING (else idle)
  bool burning;  // power bit before the event
};
static const State kStates[] = {
    {"heating, lit", true, true},
    {"idle, fire out at flame 0 in thermostat mode", false, true},
    {"idle, power off", false, false},
};

static void expect(bool ok, const char *path, const char *state, const char *want) {
  if (!ok) {
    std::fprintf(stderr, "FAIL: %s while %s: expected %s\n", path, state, want);
    failures++;
  }
}

int main() {
  for (const State &s : kStates) {
    // Every safety OFF clears the power bit and moves the safety counter.
    const char *safety_paths[] = {"emergency off (Home Assistant button)", "runtime limit",
                                  "emergency off (web page)", "restart while burning"};
    for (const char *path : safety_paths) {
      const char *r = thermostat_step_aside_reason(true, s.heating, 5, 5, 3, 2, s.burning, false);
      expect(r != nullptr, path, s.name, "Thermostat Off");
    }
    // A person's flame or on/off command.
    {
      const char *r = thermostat_step_aside_reason(true, s.heating, 6, 5, 2, 2, s.burning, s.burning);
      expect(r != nullptr && std::strcmp(r, "manual change") == 0, "manual command", s.name,
             "Thermostat Off (manual change)");
    }
    // The thermostat's own resend or flame step: nothing moves.
    {
      const char *r = thermostat_step_aside_reason(true, s.heating, 5, 5, 2, 2, s.burning, s.burning);
      expect(r == nullptr, "own resend or flame step", s.name, "stays on");
    }
    // Heat already off: never step aside again.
    {
      const char *r = thermostat_step_aside_reason(false, s.heating, 6, 5, 3, 2, s.burning, false);
      expect(r == nullptr, "any event with Heat off", s.name, "nothing");
    }
  }
  // Its own idle OFF of a fire that wasn't in thermostat mode: action is
  // already idle when the power bit drops, so it stays on.
  expect(thermostat_step_aside_reason(true, false, 5, 5, 2, 2, true, false) == nullptr,
         "thermostat's own idle OFF", "idle", "stays on");
  // Power bit dropped while heating by a path that moved no counter.
  expect(thermostat_step_aside_reason(true, true, 5, 5, 2, 2, true, false) != nullptr,
         "power dropped while heating", "heating", "Thermostat Off");

  if (failures) {
    std::fprintf(stderr, "%d thermostat rule test(s) failed\n", failures);
    return 1;
  }
  std::printf("thermostat rules: all OFF paths OK\n");
  return 0;
}
