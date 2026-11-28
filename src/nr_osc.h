// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include <cstddef>
#include <cstdint>
constexpr int NR_OSC_PROTOCOL_VERSION = 2;
constexpr size_t NR_OSC_MAX_PACKET = 2048, NR_OSC_MAX_OUT_PACKET = 256;
constexpr int NR_OSC_MAX_ARGS = 12, NR_OSC_MAX_ADDR = 255, NR_OSC_MAX_NAME = 63, NR_OSC_MAX_STR = 255;
constexpr int NR_OSC_MAX_PACKETS_PER_FRAME = 64, NR_OSC_MAX_READS_PER_FRAME = 1024;
constexpr int NR_OSC_MAX_EVENTS_PER_FRAME = 32, NR_OSC_MAX_OUT_PER_FRAME = 256, NR_OSC_OUT_QUEUE = 512;
constexpr int NR_OSC_IN_RATE_LIMIT = 1000, NR_OSC_OUT_RATE_LIMIT = 2000;
constexpr int NR_OSC_WARN_THROTTLE_MS = 1000, NR_OSC_DEBUG_LIMIT = 100, NR_OSC_SOCKET_RETRY_MS = 1000;
enum class NRParseResult { Ok, Empty, Oversized, Bundle, Address, Typetag, Padding, String, Truncated, TrailingBytes, Nonfinite, TooManyArgs, UnsupportedType };
struct NR_OSC_Message
{
    const char* address = nullptr;
    char tags[NR_OSC_MAX_ARGS + 1]{};
    int32_t i[NR_OSC_MAX_ARGS]{};
    double f[NR_OSC_MAX_ARGS]{};
    const char* s[NR_OSC_MAX_ARGS]{};
    int nargs = 0;
};
NRParseResult NR_OSC_ParsePacket(const uint8_t*, size_t, NR_OSC_Message&);
// Zero on error. Capacity is explicit so unit fixtures can encode inbound messages too.
size_t NR_OSC_Encode(const NR_OSC_Message&, uint8_t*, size_t);
bool NR_OSC_ValidName(const char*);
