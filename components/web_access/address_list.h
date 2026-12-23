#pragma once
// Which IPv4 addresses the web server answers. Kept free of ESPHome so the
// host tests (tests/host/test_address_list.cpp) can check it.

#include <cstddef>
#include <cstdint>

namespace esphome {
namespace web_access {

struct Network {
  uint32_t address;  // host byte order
  uint32_t mask;
};

inline bool is_listed(uint32_t address, const Network *networks, size_t count) {
  for (size_t i = 0; i < count; i++) {
    if ((address & networks[i].mask) == (networks[i].address & networks[i].mask))
      return true;
  }
  return false;
}

// The IPv4 address inside an IPv4-mapped IPv6 one (::ffff:a.b.c.d), in host
// byte order. The web server listens on both, so IPv4 clients arrive this way.
// False for any real IPv6 address: those can't be listed and are refused.
inline bool mapped_ipv4(const uint8_t (&ip6)[16], uint32_t &address) {
  for (int i = 0; i < 10; i++) {
    if (ip6[i] != 0)
      return false;
  }
  if (ip6[10] != 0xff || ip6[11] != 0xff)
    return false;
  address = (uint32_t(ip6[12]) << 24) | (uint32_t(ip6[13]) << 16) | (uint32_t(ip6[14]) << 8) | ip6[15];
  return true;
}

}  // namespace web_access
}  // namespace esphome
