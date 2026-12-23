// Host tests for components/web_access/address_list.h.

#include "../../components/web_access/address_list.h"

#include <cstdio>

using namespace esphome::web_access;

static int failures = 0;
static void expect(bool ok, const char *what) {
  if (!ok) {
    std::fprintf(stderr, "FAIL: %s\n", what);
    failures++;
  }
}
static constexpr uint32_t ip(uint32_t a, uint32_t b, uint32_t c, uint32_t d) { return a << 24 | b << 16 | c << 8 | d; }

int main() {
  const Network one[] = {{ip(192, 0, 2, 10), 0xffffffff}, {ip(198, 51, 100, 0), 0xffffff00}};
  expect(is_listed(ip(192, 0, 2, 10), one, 2), "the listed address is let in");
  expect(!is_listed(ip(192, 0, 2, 11), one, 2), "its neighbour is not");
  expect(!is_listed(ip(10, 2, 0, 192), one, 2), "nor the same bytes reversed");
  expect(is_listed(ip(198, 51, 100, 0), one, 2) && is_listed(ip(198, 51, 100, 255), one, 2), "a range's ends are in");
  expect(!is_listed(ip(198, 51, 101, 0), one, 2), "just past the range is out");
  expect(!is_listed(0, one, 2), "0.0.0.0 is out");
  expect(!is_listed(ip(192, 0, 2, 10), one, 0), "an empty list lets nobody in");

  uint32_t a = 0;
  const uint8_t mapped[16] = {0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0xff, 0xff, 192, 0, 2, 10};
  expect(mapped_ipv4(mapped, a) && a == ip(192, 0, 2, 10), "an IPv4-mapped address is read");
  const uint8_t real[16] = {0xfd, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0xff, 0xff, 192, 0, 2, 10};
  expect(!mapped_ipv4(real, a), "a real IPv6 address ending the same way is not");
  const uint8_t compat[16] = {0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 192, 0, 2, 10};
  expect(!mapped_ipv4(compat, a), "nor one without the mapped prefix");

  if (failures == 0)
    std::puts("address list: all tests passed");
  return failures != 0;
}
