#pragma once

// Pure Proflame 2 frame encoding, with no ESPHome dependency so it can be
// tested on a computer (tests/host). This is the encoding from upstream's
// ProFlame2Component::build_packet(), moved here unchanged in behaviour;
// tests/host/test_frame.cpp checks it bit for bit against a copy of the
// original upstream function for every possible state.

#include <cstdint>
#include <cstring>

namespace esphome {
namespace proflame2 {

// Full fireplace state carried by every frame.
struct ProFlame2Command {
  bool pilot_cpi;        // 0=IPI, 1=CPI
  uint8_t light_level;   // 0-6
  bool thermostat;
  bool power;

  bool secondary_flame;
  uint8_t fan_level;     // 0-6
  bool aux_power;
  uint8_t flame_level;   // 0-6
};

// Pairing identity of one remote: 24-bit serial and the four 4-bit ECC
// constants.
struct ProFlame2Identity {
  uint32_t serial;
  uint8_t c1, d1, c2, d2;
};

namespace frame {

inline uint8_t cmd1_byte(const ProFlame2Command &s) {
  return (s.pilot_cpi ? 0x80 : 0x00) | ((s.light_level & 0x07) << 4) |
         (s.thermostat ? 0x02 : 0x00) | (s.power ? 0x01 : 0x00);
}

inline uint8_t cmd2_byte(const ProFlame2Command &s) {
  return (s.secondary_flame ? 0x80 : 0x00) | ((s.fan_level & 0x07) << 4) |
         (s.aux_power ? 0x08 : 0x00) | (s.flame_level & 0x07);
}

// X = (c ^ (hi<<1) ^ hi ^ (lo<<1)) & 0xF ; Y = (d ^ hi ^ lo) & 0xF
inline uint8_t checksum(uint8_t cmd_byte, uint8_t c_const, uint8_t d_const) {
  uint8_t hi = (cmd_byte >> 4) & 0x0F;
  uint8_t lo = cmd_byte & 0x0F;
  uint8_t x = (c_const ^ (hi << 1) ^ hi ^ (lo << 1)) & 0x0F;
  uint8_t y = (d_const ^ hi ^ lo) & 0x0F;
  return (x << 4) | y;
}

// Parity over 9 bits (data + pad).
inline uint8_t parity9(uint16_t data) {
  uint8_t ones = 0;
  for (int i = 0; i < 9; i++) {
    if (data & (1 << i)) ones++;
  }
  return ones & 1;
}

// The 7 data bytes: serial (3), cmd1, cmd2, err1, err2. This is the form the
// Flipper pack's manifest and the README use ("payload").
inline void payload(const ProFlame2Identity &id, const ProFlame2Command &s,
                    uint8_t out[7]) {
  out[0] = (id.serial >> 16) & 0xFF;
  out[1] = (id.serial >> 8) & 0xFF;
  out[2] = id.serial & 0xFF;
  out[3] = cmd1_byte(s);
  out[4] = cmd2_byte(s);
  out[5] = checksum(out[3], id.c1 & 0x0F, id.d1 & 0x0F);
  out[6] = checksum(out[4], id.c2 & 0x0F, id.d2 & 0x0F);
}

// 7 words of 13 bits: sync(1) guard(1) data(8) pad(1) parity(1) guard(1),
// pad is 1 on the first word only, parity over data+pad. Packed MSB first
// into 91 bits (12 bytes, last 5 bits zero).
inline void packet_bits(const uint8_t data[7], uint8_t packet[12]) {
  memset(packet, 0, 12);
  int bit_index = 0;
  for (int w = 0; w < 7; w++) {
    const bool pad = (w == 0);
    const uint8_t par =
        parity9(static_cast<uint16_t>(data[w]) | (pad ? 0x100 : 0x000));
    uint16_t word = (1 << 12) | (1 << 11) |
                    (static_cast<uint16_t>(data[w]) << 3) | (pad ? (1 << 2) : 0) |
                    (static_cast<uint16_t>(par) << 1) | 0x01;
    for (int b = 12; b >= 0; b--) {
      if (word & (1 << b)) {
        packet[bit_index / 8] |= (1 << (7 - (bit_index % 8)));
      }
      bit_index++;
    }
  }
}

}  // namespace frame
}  // namespace proflame2
}  // namespace esphome
