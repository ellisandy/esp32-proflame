#pragma once

#include <array>
#include <cstdint>

#include "esphome/components/proflame2/proflame2_cc1101.h"
#include "esphome/components/sensor/sensor.h"
#include "esphome/components/web_server_base/web_server_base.h"
#include "esphome/core/component.h"
#include "esphome/core/helpers.h"

namespace esphome {
namespace fireplace_page {

// Keeps 24 hours of room temperature and flame in RAM and serves them to the
// web page as GET /fireplace.json. The history starts empty after a restart.
class FireplacePage : public AsyncWebHandler, public Component {
 public:
  FireplacePage(web_server_base::WebServerBase *base, proflame2::ProFlame2Component *fireplace)
      : base_(base), fireplace_(fireplace) {}

  void set_temperature(sensor::Sensor *temperature) { this->temperature_ = temperature; }
  // A JSON object in a string literal; kept by pointer.
  void set_brand_json(const char *json) { this->brand_json_ = json; }

  void setup() override;
  float get_setup_priority() const override { return setup_priority::WIFI - 1.0f; }

  bool canHandle(AsyncWebServerRequest *request) const override;
  void handleRequest(AsyncWebServerRequest *request) override;

 protected:
  static constexpr uint32_t STEP_S = 300;  // one entry every 5 minutes
  static constexpr size_t COUNT = 24 * 3600 / STEP_S;
  static constexpr int16_t NO_READING = INT16_MIN;

  struct Entry {
    int16_t temperature;  // hundredths of a degree, in the sensor's own unit
    uint8_t flame;        // highest flame in the 5 minutes, 0 = fire out
  };

  void sample_();
  void store_();

  web_server_base::WebServerBase *base_;
  proflame2::ProFlame2Component *fireplace_;
  sensor::Sensor *temperature_{nullptr};
  const char *brand_json_{nullptr};
  uint8_t highest_flame_{0};

  // Written by the main loop, read by the web server's own task.
  Mutex lock_;
  std::array<Entry, COUNT> entries_{};
  size_t next_{0};
  size_t used_{0};
  uint32_t stored_ms_{0};
};

}  // namespace fireplace_page
}  // namespace esphome
