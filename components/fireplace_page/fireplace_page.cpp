#include "fireplace_page.h"

#include <algorithm>
#include <cinttypes>
#include <cmath>
#include <cstdio>
#include <string>

#include "esphome/core/hal.h"

namespace esphome {
namespace fireplace_page {

void FireplacePage::setup() {
  this->base_->init();
  this->base_->add_handler(this);
  this->set_interval("sample", 5000, [this]() { this->sample_(); });
  this->set_interval("store", STEP_S * 1000, [this]() { this->store_(); });
}

void FireplacePage::sample_() {
  const uint8_t flame = this->fireplace_->is_lit() ? this->fireplace_->get_flame_level() : 0;
  this->highest_flame_ = std::max(this->highest_flame_, flame);
}

void FireplacePage::store_() {
  this->sample_();
  Entry entry{NO_READING, this->highest_flame_};
  if (this->temperature_ != nullptr && this->temperature_->has_state()) {
    const float t = this->temperature_->state;
    if (std::isfinite(t) && std::fabs(t) < 300.0f)
      entry.temperature = static_cast<int16_t>(std::lround(t * 100.0f));
  }
  this->highest_flame_ = 0;
  LockGuard guard(this->lock_);
  this->entries_[this->next_] = entry;
  this->next_ = (this->next_ + 1) % COUNT;
  this->used_ = std::min(this->used_ + 1, COUNT);
  this->stored_ms_ = millis();
}

bool FireplacePage::canHandle(AsyncWebServerRequest *request) const {
  if (request->method() != HTTP_GET)
    return false;
#ifdef USE_ESP32
  char url_buf[AsyncWebServerRequest::URL_BUF_SIZE];
  return request->url_to(url_buf) == "/fireplace.json";
#else
  return request->url() == "/fireplace.json";
#endif
}

void FireplacePage::handleRequest(AsyncWebServerRequest *request) {
  std::string temperatures, flames;
  temperatures.reserve(COUNT * 5);
  flames.reserve(COUNT);
  uint32_t age_s = 0;
  char buf[16];
  {
    LockGuard guard(this->lock_);
    for (size_t i = 0; i < this->used_; i++) {
      const Entry &entry = this->entries_[(this->next_ + COUNT - this->used_ + i) % COUNT];
      if (i != 0)
        temperatures += ',';
      if (entry.temperature == NO_READING) {
        temperatures += "null";
      } else {
        snprintf(buf, sizeof(buf), "%d", entry.temperature);
        temperatures += buf;
      }
      flames += static_cast<char>('0' + entry.flame);
    }
    if (this->used_ != 0)
      age_s = (millis() - this->stored_ms_) / 1000;
  }
  // Oldest first. "age": seconds since the last entry was stored.
  AsyncResponseStream *stream = request->beginResponseStream("application/json");
  stream->addHeader("Cache-Control", "no-store");
  snprintf(buf, sizeof(buf), "%" PRIu32, age_s);
  stream->print("{\"step\":300,\"age\":");
  stream->print(buf);
  stream->print(",\"temperature\":[");
  stream->print(temperatures);
  stream->print("],\"flame\":\"");
  stream->print(flames);
  stream->print("\"");
  if (this->brand_json_ != nullptr) {
    stream->print(",\"brand\":");
    stream->print(this->brand_json_);
  }
  stream->print("}");
  request->send(stream);
}

}  // namespace fireplace_page
}  // namespace esphome
