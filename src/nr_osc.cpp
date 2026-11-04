// SPDX-License-Identifier: GPL-3.0-or-later
#include "nr_osc.h"
#include <cmath>
#include <cstring>

namespace {
using R = NRParseResult;
bool printable(unsigned char c) { return c >= 32 && c <= 126; }
bool addressOK(const char* s, size_t n)
{
    if (n < 2 || n > NR_OSC_MAX_ADDR || s[0] != '/') return false;
    for (size_t k = 1; k < n; ++k)
        if (!printable(s[k]) || std::strchr("?*[]{},", s[k]) || (s[k] == '/' && s[k-1] == '/')) return false;
    return true;
}
R stringBlock(const uint8_t* b, size_t n, size_t& p, const char*& s, size_t& len)
{
    size_t start = p;
    while (p < n && b[p]) ++p;
    if (p == n) return R::Truncated;
    len = p - start;
    s = reinterpret_cast<const char*>(b + start);
    size_t end = start + ((len + 1 + 3) & ~size_t(3));
    if (end > n) return R::Truncated;
    while (++p < end) if (b[p]) return R::Padding;
    p = end;
    return R::Ok;
}
uint32_t read32(const uint8_t* b) { return uint32_t(b[0])<<24 | uint32_t(b[1])<<16 | uint32_t(b[2])<<8 | b[3]; }
}

NRParseResult NR_OSC_ParsePacket(const uint8_t* b, size_t n, NR_OSC_Message& out)
{
    out = {};
    if (!n) return R::Empty;
    if (n > NR_OSC_MAX_PACKET) return R::Oversized;
    if (b[0] == '#') return n >= 8 && !std::memcmp(b, "#bundle\0", 8) ? R::Bundle : R::Address;
    if (b[0] != '/') return R::Address;
    NR_OSC_Message m;
    size_t p = 0, len;
    R r = stringBlock(b, n, p, m.address, len);
    if (r != R::Ok) return r;
    if (!addressOK(m.address, len)) return R::Address;
    if (p == n || b[p] != ',') return R::Typetag;
    const char* tags;
    r = stringBlock(b, n, p, tags, len);
    if (r != R::Ok) return r;
    if (len - 1 > NR_OSC_MAX_ARGS) return R::TooManyArgs;
    m.nargs = int(len - 1);
    for (int k = 0; k < m.nargs; ++k)
    {
        char type = m.tags[k] = tags[k+1];
        if (type != 'i' && type != 'f' && type != 's') return R::UnsupportedType;
    }
    for (int k = 0; k < m.nargs; ++k)
    {
        if (m.tags[k] == 's')
        {
            r = stringBlock(b, n, p, m.s[k], len);
            if (r != R::Ok) return r;
            if (!len || len > NR_OSC_MAX_STR) return R::String;
            for (size_t j = 0; j < len; ++j) if (!printable(m.s[k][j])) return R::String;
        }
        else
        {
            if (n - p < 4) return R::Truncated;
            uint32_t bits = read32(b + p); p += 4;
            if (m.tags[k] == 'i') std::memcpy(&m.i[k], &bits, 4);
            else
            {
                float f; std::memcpy(&f, &bits, 4);
                if (!std::isfinite(f)) return R::Nonfinite;
                m.f[k] = f;
            }
        }
    }
    if (p != n) return R::TrailingBytes;
    out = m;
    return R::Ok;
}

size_t NR_OSC_Encode(const NR_OSC_Message& m, uint8_t* b, size_t cap)
{
    if (!m.address || m.nargs < 0 || m.nargs > NR_OSC_MAX_ARGS) return 0;
    size_t alen = std::strlen(m.address);
    if (!addressOK(m.address, alen)) return 0;
    size_t p = 0;
    auto str = [&](const char* s, size_t len) {
        size_t bytes = (len + 4) & ~size_t(3);
        if (bytes > cap - p) return false;
        std::memcpy(b+p, s, len); std::memset(b+p+len, 0, bytes-len); p += bytes;
        return true;
    };
    if (!str(m.address, alen)) return 0;
    char tags[NR_OSC_MAX_ARGS+2] = {','};
    for (int k=0;k<m.nargs;++k) tags[k+1]=m.tags[k];
    if (!str(tags, m.nargs+1)) return 0;
    for (int k=0;k<m.nargs;++k)
    {
        char t = m.tags[k];
        if (t == 's')
        {
            if (!m.s[k]) return 0;
            size_t len = std::strlen(m.s[k]);
            if (!len || len > NR_OSC_MAX_STR) return 0;
            for (size_t j=0;j<len;++j) if (!printable(m.s[k][j])) return 0;
            if (!str(m.s[k], len)) return 0;
        }
        else
        {
            if ((t != 'i' && t != 'f') || cap-p < 4) return 0;
            uint32_t bits;
            if (t=='i') std::memcpy(&bits, &m.i[k], 4);
            else { float f = float(m.f[k]); if (!std::isfinite(f)) return 0; std::memcpy(&bits,&f,4); }
            b[p++]=uint8_t(bits>>24); b[p++]=uint8_t(bits>>16); b[p++]=uint8_t(bits>>8); b[p++]=uint8_t(bits);
        }
    }
    return p;
}
bool NR_OSC_ValidName(const char* s)
{
    auto first=[](char c) { return (c>='a' && c<='z') || (c>='A' && c<='Z') || (c>='0' && c<='9') || c=='_'; };
    if (!s || !first(*s)) return false;
    size_t n=0;
    for (;s[n];++n) if (n>=NR_OSC_MAX_NAME || (!first(s[n]) && s[n]!='.') || (s[n]=='.' && s[n+1]=='.')) return false;
    return s[n-1]!='.';
}
