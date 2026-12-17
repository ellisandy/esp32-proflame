// Host tests for proflame2_frame.h. No ESPHome needed.
//
// 1. For every possible state and several identities, the new pure encoder
//    gives exactly the same 91-bit packet as a verbatim copy of upstream's
//    original build_packet() (commit d590c2a).
// 2. Checksums agree with the upstream decoder's compute_checksum().
// 3. Optional, local only: `test_frame --vectors FILE` checks lines of
//    "power flame fan light aux secondary cpi thermostat serial c1 d1 c2 d2 PAYLOAD"
//    (hex payload, 14 digits), for example generated from a private capture
//    pack by tests/host/private_vectors.py. Nothing private is committed.

#include "../../components/proflame2/proflame2_frame.h"
#include "../../components/proflame2/proflame2_decode.h"

#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <sstream>
#include <string>

using namespace esphome::proflame2;

static int failures = 0;
#define EXPECT(c, ...)                         \
  do {                                         \
    if (!(c)) {                                \
      std::fprintf(stderr, "FAIL: " __VA_ARGS__); \
      std::fprintf(stderr, "\n");              \
      if (++failures > 20) std::exit(1);       \
    }                                          \
  } while (0)

// ---- verbatim logic of upstream ProFlame2Component::build_packet -------
static uint8_t up_parity(uint16_t data) {
  uint8_t ones = 0;
  for (int i = 0; i < 9; i++)
    if (data & (1 << i)) ones++;
  return ones & 1;
}
static uint8_t up_checksum(uint8_t cmd_byte, uint8_t c_const, uint8_t d_const) {
  uint8_t high_nibble = (cmd_byte >> 4) & 0x0F;
  uint8_t low_nibble = cmd_byte & 0x0F;
  uint8_t x = (c_const ^ (high_nibble << 1) ^ high_nibble ^ (low_nibble << 1)) & 0x0F;
  uint8_t y = (d_const ^ high_nibble ^ low_nibble) & 0x0F;
  return (x << 4) | y;
}
static void up_build_packet(uint32_t serial_number_, const ProFlame2Command &st,
                            uint8_t c1, uint8_t d1, uint8_t c2, uint8_t d2,
                            uint8_t *packet) {
  memset(packet, 0, 12);
  uint8_t serial1 = (serial_number_ >> 16) & 0xFF;
  uint8_t serial2 = (serial_number_ >> 8) & 0xFF;
  uint8_t serial3 = serial_number_ & 0xFF;
  uint8_t cmd1 = (st.pilot_cpi ? 0x80 : 0x00) | ((st.light_level & 0x07) << 4) |
                 (st.thermostat ? 0x02 : 0x00) | (st.power ? 0x01 : 0x00);
  uint8_t cmd2 = (st.secondary_flame ? 0x80 : 0x00) | ((st.fan_level & 0x07) << 4) |
                 (st.aux_power ? 0x08 : 0x00) | (st.flame_level & 0x07);
  uint8_t checksum1 = up_checksum(cmd1, c1, d1);
  uint8_t checksum2 = up_checksum(cmd2, c2, d2);
  uint16_t words[7];
  auto make_word = [&](uint8_t data, bool pad_bit) -> uint16_t {
    uint8_t parity = up_parity(static_cast<uint16_t>(data) | (pad_bit ? 0x100 : 0x000));
    uint16_t w = 0;
    w |= (1 << 12);
    w |= (1 << 11);
    w |= (static_cast<uint16_t>(data) << 3);
    if (pad_bit) w |= (1 << 2);
    w |= (static_cast<uint16_t>(parity) << 1);
    w |= 0x01;
    return w;
  };
  words[0] = make_word(serial1, true);
  words[1] = make_word(serial2, false);
  words[2] = make_word(serial3, false);
  words[3] = make_word(cmd1, false);
  words[4] = make_word(cmd2, false);
  words[5] = make_word(checksum1, false);
  words[6] = make_word(checksum2, false);
  int bit_index = 0;
  for (int w = 0; w < 7; w++) {
    for (int b = 12; b >= 0; b--) {
      int byte_index = bit_index / 8;
      int bit_offset = 7 - (bit_index % 8);
      if (words[w] & (1 << b)) packet[byte_index] |= (1 << bit_offset);
      bit_index++;
    }
  }
}
// -------------------------------------------------------------------------

static void test_matches_upstream() {
  // Public example identities: upstream's own test serial and made-up ones.
  const ProFlame2Identity ids[] = {
      {0x320A02, 0x8, 0xE, 0xB, 0x7},
      {0x123456, 0x4, 0x9, 0x1, 0xC},
      {0xABCDEF, 0x0, 0x0, 0xF, 0xF},
      {0x000001, 0x5, 0xA, 0x3, 0x6},
  };
  long checked = 0;
  for (const auto &id : ids)
    for (int power = 0; power < 2; power++)
      for (int cpi = 0; cpi < 2; cpi++)
        for (int th = 0; th < 2; th++)
          for (int light = 0; light <= 6; light++)
            for (int sec = 0; sec < 2; sec++)
              for (int fan = 0; fan <= 6; fan++)
                for (int aux = 0; aux < 2; aux++)
                  for (int flame = 0; flame <= 6; flame++) {
                    ProFlame2Command st{cpi != 0, (uint8_t) light, th != 0, power != 0,
                                        sec != 0, (uint8_t) fan, aux != 0, (uint8_t) flame};
                    uint8_t a[12], b[12], data[7];
                    up_build_packet(id.serial, st, id.c1, id.d1, id.c2, id.d2, a);
                    frame::payload(id, st, data);
                    frame::packet_bits(data, b);
                    EXPECT(memcmp(a, b, 12) == 0, "packet differs from upstream (serial %06X)",
                           (unsigned) id.serial);
                    EXPECT(data[5] == ProFlame2Decoder::compute_checksum(data[3], id.c1, id.d1),
                           "err1 disagrees with decoder");
                    EXPECT(data[6] == ProFlame2Decoder::compute_checksum(data[4], id.c2, id.d2),
                           "err2 disagrees with decoder");
                    checked++;
                  }
  std::printf("ok: %ld states x identities match upstream encoding\n", checked);
}

static int test_vectors(const char *path) {
  std::ifstream in(path);
  if (!in) {
    std::fprintf(stderr, "cannot open %s\n", path);
    return 2;
  }
  std::string line;
  int n = 0;
  while (std::getline(in, line)) {
    if (line.empty() || line[0] == '#') continue;
    std::istringstream ss(line);
    int power, flame, fan, light, aux, sec, cpi, th;
    std::string serial_s, c1, d1, c2, d2, want;
    ss >> power >> flame >> fan >> light >> aux >> sec >> cpi >> th >> serial_s >> c1 >> d1 >> c2 >> d2 >> want;
    ProFlame2Identity id{(uint32_t) std::stoul(serial_s, nullptr, 16),
                         (uint8_t) std::stoul(c1, nullptr, 16), (uint8_t) std::stoul(d1, nullptr, 16),
                         (uint8_t) std::stoul(c2, nullptr, 16), (uint8_t) std::stoul(d2, nullptr, 16)};
    ProFlame2Command st{cpi != 0, (uint8_t) light, th != 0, power != 0,
                        sec != 0, (uint8_t) fan, aux != 0, (uint8_t) flame};
    uint8_t data[7];
    frame::payload(id, st, data);
    char got[15];
    for (int i = 0; i < 7; i++) std::snprintf(got + 2 * i, 3, "%02x", data[i]);
    for (auto &ch : want) ch = (char) std::tolower(ch);
    // Don't print payloads: they contain the remote's serial.
    EXPECT(want == got, "vector %d (power=%d flame=%d fan=%d light=%d aux=%d sec=%d cpi=%d th=%d) differs",
           n + 1, power, flame, fan, light, aux, sec, cpi, th);
    n++;
  }
  std::printf("ok: checked %d private vectors\n", n);
  return 0;
}

int main(int argc, char **argv) {
  test_matches_upstream();
  if (argc == 3 && std::strcmp(argv[1], "--vectors") == 0) test_vectors(argv[2]);
  if (failures) {
    std::fprintf(stderr, "%d failure(s)\n", failures);
    return 1;
  }
  std::printf("all host tests passed\n");
  return 0;
}
