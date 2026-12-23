#include "web_access.h"

#include <cinttypes>
#include <cstring>

#include <esp_http_server.h>
#include <esp_netif.h>
#include <lwip/sockets.h>

#include "esphome/core/hal.h"
#include "esphome/core/log.h"

namespace esphome {
namespace web_access {

static const char *const TAG = "web_access";
static constexpr uint32_t LOG_EVERY_MS = 60000;

static bool to_ipv4(const sockaddr_storage &from, uint32_t &address) {
  if (from.ss_family == AF_INET) {
    address = ntohl(reinterpret_cast<const sockaddr_in *>(&from)->sin_addr.s_addr);
    return true;
  }
#if LWIP_IPV6
  if (from.ss_family == AF_INET6) {
    uint8_t ip6[16];
    memcpy(ip6, &reinterpret_cast<const sockaddr_in6 *>(&from)->sin6_addr, sizeof(ip6));
    return mapped_ipv4(ip6, address);
  }
#endif
  return false;
}

static bool peer_address(AsyncWebServerRequest *request, uint32_t &address) {
  sockaddr_storage peer{};
  socklen_t len = sizeof(peer);
  const int fd = httpd_req_to_sockfd(static_cast<httpd_req_t *>(*request));
  return fd >= 0 && getpeername(fd, reinterpret_cast<sockaddr *>(&peer), &len) == 0 && to_ipv4(peer, address);
}

// Whether the client is on the setup hotspot: it reached the hotspot's own
// address while the hotspot is up. The client's address can't tell, because
// the hotspot's range (192.168.4.x) is also a common home range.
static bool on_setup_hotspot(AsyncWebServerRequest *request) {
  esp_netif_t *ap = esp_netif_get_handle_from_ifkey("WIFI_AP_DEF");
  esp_netif_ip_info_t info{};
  if (ap == nullptr || !esp_netif_is_netif_up(ap) || esp_netif_get_ip_info(ap, &info) != ESP_OK || info.ip.addr == 0)
    return false;
  sockaddr_storage local{};
  socklen_t len = sizeof(local);
  uint32_t address;
  const int fd = httpd_req_to_sockfd(static_cast<httpd_req_t *>(*request));
  return fd >= 0 && getsockname(fd, reinterpret_cast<sockaddr *>(&local), &len) == 0 && to_ipv4(local, address) &&
         address == ntohl(info.ip.addr);
}

bool WebAccess::canHandle(AsyncWebServerRequest *request) const {
  uint32_t address;
  if (peer_address(request, address) && is_listed(address, this->networks_, this->count_))
    return false;
  return !on_setup_hotspot(request);
}

void WebAccess::handleRequest(AsyncWebServerRequest *request) {
  const uint32_t now = millis();
  if (!this->logged_ || now - this->last_log_ms_ >= LOG_EVERY_MS) {
    this->logged_ = true;
    this->last_log_ms_ = now;
    uint32_t a;
    if (peer_address(request, a)) {
      ESP_LOGW(TAG, "Refused a web request from %u.%u.%u.%u (not in allowed_ips)", unsigned(a >> 24),
               unsigned(a >> 16 & 0xff), unsigned(a >> 8 & 0xff), unsigned(a & 0xff));
    } else {
      ESP_LOGW(TAG, "Refused a web request from an IPv6 or unknown address");
    }
  }
  request->send(403, "text/plain", "This controller answers only its listed addresses.\n");
}

void WebAccess::dump_config() {
  ESP_LOGCONFIG(TAG, "Web access: only these addresses, plus the setup hotspot");
  for (size_t i = 0; i < this->count_; i++) {
    const uint32_t a = this->networks_[i].address;
    ESP_LOGCONFIG(TAG, "  %u.%u.%u.%u mask %08" PRIx32, unsigned(a >> 24), unsigned(a >> 16 & 0xff),
                  unsigned(a >> 8 & 0xff), unsigned(a & 0xff), this->networks_[i].mask);
  }
}

}  // namespace web_access
}  // namespace esphome
