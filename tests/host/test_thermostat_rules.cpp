// Host tests for thermostat_rules.h: when the thermostat must turn itself Off,
// and when the room sensor can't be trusted.
// One case per OFF path, in each state the thermostat can be in.

#include "../../components/proflame2/thermostat_rules.h"

#include <cmath>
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

  // The room sensor watch: 10 s readings, 5-35 °C, lost after 300 s.
  {
    using esphome::proflame2::RoomSensorWatch;
    const uint32_t kLost = 300000;
    auto feed = [](RoomSensorWatch &w, float c, uint32_t t) { return w.accept(c, 5, 35, t); };

    RoomSensorWatch w;
    expect(w.check(299999, kLost) == nullptr, "no reading yet", "starting", "no fault before 5 min");
    expect(w.check(300000, kLost) != nullptr, "no reading ever", "starting", "a fault at 5 min");

    RoomSensorWatch lost;
    uint32_t t = 10000;
    expect(feed(lost, 20, t), "good reading", "running", "used");
    expect(lost.check(t + kLost - 1, kLost) == nullptr, "short gap", "running", "no fault");
    expect(lost.check(t + kLost, kLost) != nullptr, "sensor stops", "running", "a fault");
    t += kLost;
    for (int i = 1; i <= 12; i++) {
      t += 10000;
      feed(lost, 20, t);
      expect((lost.check(t, kLost) == nullptr) == (i == 12), "readings return", "fault",
             "good only at the 12th");
    }

    RoomSensorWatch bad;
    t = 10000;
    feed(bad, 20, t);
    expect(!feed(bad, -45, t += 10000), "-45 °C", "running", "dropped");
    expect(!feed(bad, NAN, t += 10000), "NaN", "running", "dropped");
    expect(bad.fault() == nullptr, "two bad readings", "running", "no fault");
    expect(feed(bad, 20, t += 10000), "good reading between", "running", "used");
    feed(bad, 130, t += 10000);
    feed(bad, 130, t += 10000);
    expect(bad.fault() == nullptr, "two more bad readings", "running", "no fault");
    feed(bad, 130, t += 10000);
    expect(bad.fault() != nullptr, "three bad in a row", "running", "a fault");
    for (int i = 0; i < 11; i++) feed(bad, 20, t += 10000);
    feed(bad, 40, t += 10000);  // one bad reading starts the count again
    for (int i = 0; i < 11; i++) feed(bad, 20, t += 10000);
    expect(bad.fault() != nullptr, "recovery interrupted", "fault", "still a fault");
    feed(bad, 20, t += 10000);
    expect(bad.fault() == nullptr, "12 good in a row", "fault", "good again");
    expect(feed(bad, 5, t) && feed(bad, 35, t), "the limits themselves", "running", "used");

    // millis() wraps after 49.7 days.
    RoomSensorWatch wrap;
    feed(wrap, 20, 0xFFFFF000u);
    expect(wrap.check(0x00001000u, kLost) == nullptr, "clock wrap", "running", "no fault");
    expect(wrap.check(0xFFFFF000u + kLost, kLost) != nullptr, "lost across a wrap", "running", "a fault");
  }

  if (failures) {
    std::fprintf(stderr, "%d thermostat rule test(s) failed\n", failures);
    return 1;
  }
  std::printf("thermostat rules: all OFF paths and the room sensor watch OK\n");
  return 0;
}
