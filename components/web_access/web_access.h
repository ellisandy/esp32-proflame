#pragma once

#include <array>
#include <cstdint>

#include "address_list.h"
#include "esphome/components/web_server_base/web_server_base.h"
#include "esphome/core/component.h"

namespace esphome {
namespace web_access {

// Answers 403 to every web request that doesn't come from a listed address.
// The web server asks its handlers in the order they were added and stops at
// the first that takes the request, so this one is added before all others.
class WebAccess : public AsyncWebHandler, public Component {
 public:
  WebAccess(web_server_base::WebServerBase *base, const Network *networks, size_t count)
      : base_(base), networks_(networks), count_(count) {}

  void setup() override { this->base_->add_handler_without_auth(this); }
  void dump_config() override;
  // Before the web page, metrics, web updates and the setup hotspot add theirs.
  float get_setup_priority() const override { return setup_priority::BUS; }

  // True means refused: handleRequest() then answers instead of the page.
  bool canHandle(AsyncWebServerRequest *request) const override;
  void handleRequest(AsyncWebServerRequest *request) override;

 protected:
  web_server_base::WebServerBase *base_;
  const Network *networks_;
  size_t count_;
  // Only the web server's own task touches these.
  uint32_t last_log_ms_{0};
  bool logged_{false};
};

}  // namespace web_access
}  // namespace esphome
