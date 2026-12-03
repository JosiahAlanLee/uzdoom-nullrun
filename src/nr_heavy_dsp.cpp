// SPDX-License-Identifier: GPL-3.0-or-later
#include "nr_heavy_dsp.h"
#include "nr_hf_comfort_dsp.h"
#include "Heavy_nr_score.h"
#include "Heavy_nr_todi.h"
#include "Heavy_nr_darbari.h"
#include "Heavy_nr_sindhi.h"
#include "Heavy_nr_simhendra.h"
#include "Heavy_nr_ryukyu_moroder.h"
#include "Heavy_nr_iwato_genesis.h"
#include "Heavy_nr_hirajoshi_ymo.h"
#include "Heavy_nr_gagaku_ebm.h"
#include "Heavy_nr_pelog_kotekan.h"
#include "Heavy_nr_slendro_basic.h"
#include "Heavy_nr_degung_jungle.h"
#include "Heavy_nr_baleganjur_doom.h"
#include "Heavy_nr_hijazkar_muslim.h"
#include "Heavy_nr_saba_chaabi.h"
#include "Heavy_nr_huzzam_aksak.h"
#include "Heavy_nr_gnawa_trance.h"
#include "Heavy_nr_ambassel_grime.h"
#include "Heavy_nr_chahargah_synth.h"
#include "Heavy_nr_rustavi_industrial.h"
#include "Heavy_nr_shopi_electro.h"
#include "Heavy_nr_marwa_void.h"
#include "Heavy_nr_shivaranjani_fm.h"
#include "Heavy_nr_charukeshi_moroder.h"
#include "Heavy_nr_malkauns_abyss.h"
#include "Heavy_nr_croydon_vault.h"
#include "Heavy_nr_thornton_ossuary.h"
#include "Heavy_nr_millwall_furnace.h"
#include "Heavy_nr_plastician_ward.h"

#include <algorithm>
#include <cctype>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <mutex>
#include <set>
#include <sstream>
#include <string>
#include <vector>

#ifdef _WIN32
#  ifndef WIN32_LEAN_AND_MEAN
#    define WIN32_LEAN_AND_MEAN
#  endif
#  include <windows.h>
#else
#  include <dlfcn.h>
#endif

namespace {

using BuiltinFactory = HeavyContextInterface* (*)(double, int, int, int);

struct BuiltinScoreDef {
    const char* name;
    float gain;
    double bpm;
    BuiltinFactory make;
};

// Per-score host gain. Scores 5-24 (arsenal pack, 11-27) render 5-9 LU under the first five at default inputs;
// gains bring each to about -21.5 LUFS there, measured through nr_heavy_render (arsenal-loudness.txt).
static const BuiltinScoreDef kBuiltins[NR_SCORE_BUILTIN_COUNT] = {
    {"bhairav", 1.0f, 120.0, &hv_nr_score_new_with_options},
    {"todi", 4.5f, 120.0, &hv_nr_todi_new_with_options},
    {"darbari", 3.2f, 140.0, &hv_nr_darbari_new_with_options},
    {"sindhi", 3.6f, 140.0, &hv_nr_sindhi_new_with_options},
    {"simhendra", 3.76f, 116.0, &hv_nr_simhendra_new_with_options},
    {"ryukyu", 2.14f, 126.0, &hv_nr_ryukyu_moroder_new_with_options},
    {"iwato", 1.88f, 132.0, &hv_nr_iwato_genesis_new_with_options},
    {"hirajoshi", 1.91f, 128.0, &hv_nr_hirajoshi_ymo_new_with_options},
    {"gagaku", 2.45f, 112.0, &hv_nr_gagaku_ebm_new_with_options},
    {"pelog", 1.55f, 80.0, &hv_nr_pelog_kotekan_new_with_options},
    {"slendro", 1.97f, 118.0, &hv_nr_slendro_basic_new_with_options},
    {"degung", 1.68f, 82.0, &hv_nr_degung_jungle_new_with_options},
    {"baleganjur", 1.86f, 96.0, &hv_nr_baleganjur_doom_new_with_options},
    {"hijazkar", 2.02f, 108.0, &hv_nr_hijazkar_muslim_new_with_options},
    {"saba", 1.8f, 134.0, &hv_nr_saba_chaabi_new_with_options},
    {"huzzam", 1.78f, 84.0, &hv_nr_huzzam_aksak_new_with_options},
    {"gnawa", 1.93f, 124.0, &hv_nr_gnawa_trance_new_with_options},
    {"ambassel", 2.11f, 70.0, &hv_nr_ambassel_grime_new_with_options},
    {"chahargah", 2.66f, 110.0, &hv_nr_chahargah_synth_new_with_options},
    {"rustavi", 2.69f, 104.0, &hv_nr_rustavi_industrial_new_with_options},
    {"shopi", 2.21f, 97.14, &hv_nr_shopi_electro_new_with_options},
    {"marwa", 1.86f, 106.0, &hv_nr_marwa_void_new_with_options},
    {"shivaranjani", 1.91f, 130.0, &hv_nr_shivaranjani_fm_new_with_options},
    {"charukeshi", 1.8f, 122.0, &hv_nr_charukeshi_moroder_new_with_options},
    {"malkauns", 1.84f, 114.0, &hv_nr_malkauns_abyss_new_with_options},
    {"croydon_vault", 0.46f, 138.0, &hv_nr_croydon_vault_new_with_options},
    {"thornton_ossuary", 0.45f, 136.0, &hv_nr_thornton_ossuary_new_with_options},
    {"millwall_furnace", 0.40f, 130.0, &hv_nr_millwall_furnace_new_with_options},
    {"plastician_ward", 0.55f, 140.0, &hv_nr_plastician_ward_new_with_options}
};

struct ScoreSlot {
    std::string name;
    float gain = 1.0f;
    double bpm = 120.0;
    BuiltinFactory builtin_make = nullptr;
    bool had_builtin = false;
    void* lib_handle = nullptr;
    const NRScorePluginV1* plugin = nullptr;
    std::string plugin_path;
    std::string manifest_path;
    std::string source;
    double lufs_measured = 0.0;
    bool has_lufs = false;
};

#ifdef _WIN32
constexpr const char* kLibExt = ".dll";
void* OpenSharedLib(const char* path, std::string* err) {
    HMODULE h = LoadLibraryA(path);
    if (!h && err) {
        DWORD code = GetLastError();
        char buf[256] = {};
        FormatMessageA(FORMAT_MESSAGE_FROM_SYSTEM | FORMAT_MESSAGE_IGNORE_INSERTS,
                       nullptr, code, 0, buf, sizeof(buf) - 1, nullptr);
        *err = buf[0] ? std::string(buf) : ("Win32 error " + std::to_string(code));
    }
    return reinterpret_cast<void*>(h);
}
void* LookupSymbol(void* handle, const char* sym) {
    return reinterpret_cast<void*>(GetProcAddress(reinterpret_cast<HMODULE>(handle), sym));
}
void CloseSharedLib(void* handle) {
    if (handle) FreeLibrary(reinterpret_cast<HMODULE>(handle));
}
#else
constexpr const char* kLibExt = ".so";
void* OpenSharedLib(const char* path, std::string* err) {
    dlerror();
    void* h = dlopen(path, RTLD_NOW | RTLD_LOCAL);
    if (!h && err) {
        const char* msg = dlerror();
        *err = msg ? msg : "unknown dlopen error";
    }
    return h;
}
void* LookupSymbol(void* handle, const char* sym) {
    dlerror();
    return dlsym(handle, sym);
}
void CloseSharedLib(void* handle) {
    if (handle) dlclose(handle);
}
#endif

void EmitLog(NRScoreLogFn fn, void* user, const std::string& msg) {
    if (fn) {
        fn(msg.c_str(), user);
    } else {
        std::fprintf(stderr, "%s\n", msg.c_str());
    }
}

bool AsciiEqualsIgnoreCase(const std::string& a, const std::string& b) {
    if (a.size() != b.size()) return false;
    for (size_t i = 0; i < a.size(); ++i) {
        unsigned char ca = static_cast<unsigned char>(a[i]);
        unsigned char cb = static_cast<unsigned char>(b[i]);
        if (std::tolower(ca) != std::tolower(cb)) return false;
    }
    return true;
}

bool IsValidScoreName(const std::string& s) {
    if (s.empty() || s.size() > 128) return false;
    for (unsigned char c : s) {
        if (c <= 0x20 || c >= 0x7f || c == '/' || c == '\\') return false;
    }
    return true;
}

bool IsSafeRelativePluginPath(const std::string& s) {
    if (s.empty() || s.size() > 260) return false;
    if (s[0] == '/' || s[0] == '\\') return false;
    if (s.size() >= 2 && s[1] == ':') return false;
    std::filesystem::path p(s);
    for (const auto& part : p) {
        if (part == "..") return false;
    }
    return true;
}

bool EndsWith(const std::string& s, const char* suffix) {
    const size_t n = std::strlen(suffix);
    return s.size() >= n && s.compare(s.size() - n, n, suffix) == 0;
}

// Strict minimal RFC 8259 JSON parser for <name>.score.json manifests.
struct JsonParser {
    const char* s = nullptr;
    size_t len = 0;
    size_t pos = 0;
    std::string err;

    void SkipWs() {
        while (pos < len) {
            char c = s[pos];
            if (c == ' ' || c == '\t' || c == '\r' || c == '\n') {
                ++pos;
            } else {
                break;
            }
        }
    }

    bool Fail(const std::string& msg) {
        if (err.empty()) err = msg + " (at byte " + std::to_string(pos) + ")";
        return false;
    }

    bool ParseString(std::string& out) {
        SkipWs();
        if (pos >= len || s[pos] != '"') return Fail("expected string");
        ++pos;
        out.clear();
        while (pos < len) {
            unsigned char c = static_cast<unsigned char>(s[pos++]);
            if (c == '"') return true;
            if (c < 0x20) return Fail("unescaped control character in string");
            if (c == '\\') {
                if (pos >= len) return Fail("unterminated escape in string");
                char e = s[pos++];
                switch (e) {
                    case '"': out.push_back('"'); break;
                    case '\\': out.push_back('\\'); break;
                    case '/': out.push_back('/'); break;
                    case 'b': out.push_back('\b'); break;
                    case 'f': out.push_back('\f'); break;
                    case 'n': out.push_back('\n'); break;
                    case 'r': out.push_back('\r'); break;
                    case 't': out.push_back('\t'); break;
                    case 'u': {
                        if (pos + 4 > len) return Fail("truncated \\u escape");
                        unsigned code = 0;
                        for (int i = 0; i < 4; ++i) {
                            char h = s[pos++];
                            code <<= 4;
                            if (h >= '0' && h <= '9') code |= static_cast<unsigned>(h - '0');
                            else if (h >= 'a' && h <= 'f') code |= static_cast<unsigned>(10 + h - 'a');
                            else if (h >= 'A' && h <= 'F') code |= static_cast<unsigned>(10 + h - 'A');
                            else return Fail("invalid hex digit in \\u escape");
                        }
                        if (code < 0x80) {
                            out.push_back(static_cast<char>(code));
                        } else if (code < 0x800) {
                            out.push_back(static_cast<char>(0xC0 | (code >> 6)));
                            out.push_back(static_cast<char>(0x80 | (code & 0x3F)));
                        } else {
                            out.push_back(static_cast<char>(0xE0 | (code >> 12)));
                            out.push_back(static_cast<char>(0x80 | ((code >> 6) & 0x3F)));
                            out.push_back(static_cast<char>(0x80 | (code & 0x3F)));
                        }
                        break;
                    }
                    default:
                        return Fail("invalid escape character in string");
                }
            } else {
                out.push_back(static_cast<char>(c));
            }
        }
        return Fail("unterminated string");
    }

    bool ParseNumber(double& out, bool& is_int) {
        SkipWs();
        size_t start = pos;
        is_int = true;
        if (pos < len && s[pos] == '-') ++pos;
        if (pos >= len) return Fail("expected number");
        if (s[pos] == '0') {
            ++pos;
            if (pos < len && std::isdigit(static_cast<unsigned char>(s[pos]))) {
                return Fail("leading zero in number");
            }
        } else if (s[pos] >= '1' && s[pos] <= '9') {
            while (pos < len && std::isdigit(static_cast<unsigned char>(s[pos]))) ++pos;
        } else {
            return Fail("expected number");
        }
        if (pos < len && s[pos] == '.') {
            is_int = false;
            ++pos;
            if (pos >= len || !std::isdigit(static_cast<unsigned char>(s[pos]))) {
                return Fail("expected digit after decimal point");
            }
            while (pos < len && std::isdigit(static_cast<unsigned char>(s[pos]))) ++pos;
        }
        if (pos < len && (s[pos] == 'e' || s[pos] == 'E')) {
            is_int = false;
            ++pos;
            if (pos < len && (s[pos] == '+' || s[pos] == '-')) ++pos;
            if (pos >= len || !std::isdigit(static_cast<unsigned char>(s[pos]))) {
                return Fail("expected digit in exponent");
            }
            while (pos < len && std::isdigit(static_cast<unsigned char>(s[pos]))) ++pos;
        }
        std::string token(s + start, pos - start);
        char* endp = nullptr;
        double v = std::strtod(token.c_str(), &endp);
        if (!endp || endp != token.c_str() + token.size() || !std::isfinite(v)) {
            return Fail("invalid or non-finite number");
        }
        out = v;
        return true;
    }

    bool MatchLiteral(const char* lit) {
        size_t n = std::strlen(lit);
        if (pos + n <= len && std::memcmp(s + pos, lit, n) == 0) {
            pos += n;
            return true;
        }
        return false;
    }

    bool SkipValue(int depth = 0) {
        if (depth > 32) return Fail("JSON nesting too deep");
        SkipWs();
        if (pos >= len) return Fail("unexpected end of JSON");
        char c = s[pos];
        if (c == '"') {
            std::string tmp;
            return ParseString(tmp);
        }
        if (c == '-' || (c >= '0' && c <= '9')) {
            double tmp = 0;
            bool is_int = false;
            return ParseNumber(tmp, is_int);
        }
        if (c == '{') {
            ++pos;
            SkipWs();
            if (pos < len && s[pos] == '}') { ++pos; return true; }
            while (true) {
                std::string k;
                if (!ParseString(k)) return false;
                SkipWs();
                if (pos >= len || s[pos] != ':') return Fail("expected ':'");
                ++pos;
                if (!SkipValue(depth + 1)) return false;
                SkipWs();
                if (pos < len && s[pos] == ',') { ++pos; continue; }
                if (pos < len && s[pos] == '}') { ++pos; return true; }
                return Fail("expected ',' or '}'");
            }
        }
        if (c == '[') {
            ++pos;
            SkipWs();
            if (pos < len && s[pos] == ']') { ++pos; return true; }
            while (true) {
                if (!SkipValue(depth + 1)) return false;
                SkipWs();
                if (pos < len && s[pos] == ',') { ++pos; continue; }
                if (pos < len && s[pos] == ']') { ++pos; return true; }
                return Fail("expected ',' or ']'");
            }
        }
        if (MatchLiteral("true") || MatchLiteral("false") || MatchLiteral("null")) return true;
        return Fail("unexpected JSON token");
    }
};

struct ScoreRegistry {
    std::mutex mu;
    std::vector<ScoreSlot> slots;
    bool initialized = false;

    void EnsureInitLocked() {
        if (initialized) return;
        slots.clear();
        slots.reserve(NR_SCORE_BUILTIN_COUNT + 8);
        for (int i = 0; i < NR_SCORE_BUILTIN_COUNT; ++i) {
            ScoreSlot slot;
            slot.name = kBuiltins[i].name;
            slot.gain = kBuiltins[i].gain;
            slot.bpm = kBuiltins[i].bpm;
            slot.builtin_make = kBuiltins[i].make;
            slot.had_builtin = true;
            slots.push_back(std::move(slot));
        }
        initialized = true;
    }

    void ResetLocked() {
        for (auto& slot : slots) {
            if (slot.lib_handle) {
                CloseSharedLib(slot.lib_handle);
                slot.lib_handle = nullptr;
                slot.plugin = nullptr;
            }
        }
        slots.clear();
        initialized = false;
        EnsureInitLocked();
    }

    ~ScoreRegistry() {
        for (auto& slot : slots) {
            if (slot.lib_handle) {
                CloseSharedLib(slot.lib_handle);
                slot.lib_handle = nullptr;
                slot.plugin = nullptr;
            }
        }
    }
};

ScoreRegistry& Registry() {
    static ScoreRegistry reg;
    return reg;
}

int RegisterPluginInternal(const std::string& plugin_path, const NRScoreManifest* manifest,
                           const std::string& manifest_path, NRScoreLogFn log_fn, void* log_user) {
    std::error_code ec;
    if (!std::filesystem::exists(plugin_path, ec) || !std::filesystem::is_regular_file(plugin_path, ec)) {
        EmitLog(log_fn, log_user,
                "NR_SCORE_PLUGIN_WARN: skipping plugin '" + plugin_path + "': file does not exist");
        return -1;
    }

    std::string open_err;
    void* handle = OpenSharedLib(plugin_path.c_str(), &open_err);
    if (!handle) {
        EmitLog(log_fn, log_user,
                "NR_SCORE_PLUGIN_WARN: skipping plugin '" + plugin_path + "': dlopen failed: " + open_err);
        return -1;
    }

    auto entry = reinterpret_cast<NRScorePluginV1EntryFn>(LookupSymbol(handle, NR_SCORE_PLUGIN_ENTRYPOINT));
    if (!entry) {
        EmitLog(log_fn, log_user,
                "NR_SCORE_PLUGIN_WARN: skipping plugin '" + plugin_path +
                "': missing entrypoint symbol '" NR_SCORE_PLUGIN_ENTRYPOINT "'");
        CloseSharedLib(handle);
        return -1;
    }

    const NRScorePluginV1* api = entry();
    if (!api) {
        EmitLog(log_fn, log_user,
                "NR_SCORE_PLUGIN_WARN: skipping plugin '" + plugin_path + "': entrypoint returned NULL");
        CloseSharedLib(handle);
        return -1;
    }

    if (api->abi_version != NR_SCORE_PLUGIN_ABI_VERSION) {
        EmitLog(log_fn, log_user,
                "NR_SCORE_PLUGIN_WARN: skipping plugin '" + plugin_path + "': ABI version mismatch (got " +
                std::to_string(api->abi_version) + ", expected " + std::to_string(NR_SCORE_PLUGIN_ABI_VERSION) + ")");
        CloseSharedLib(handle);
        return -1;
    }

    if (api->struct_size != sizeof(NRScorePluginV1)) {
        EmitLog(log_fn, log_user,
                "NR_SCORE_PLUGIN_WARN: skipping plugin '" + plugin_path + "': ABI struct_size mismatch (got " +
                std::to_string(api->struct_size) + ", expected " + std::to_string(sizeof(NRScorePluginV1)) + ")");
        CloseSharedLib(handle);
        return -1;
    }

    if (!api->name || !IsValidScoreName(api->name)) {
        EmitLog(log_fn, log_user,
                "NR_SCORE_PLUGIN_WARN: skipping plugin '" + plugin_path + "': invalid or empty plugin name");
        CloseSharedLib(handle);
        return -1;
    }

    if (!api->create || !api->destroy || !api->process_interleaved || !api->send_float || !api->send_bang) {
        EmitLog(log_fn, log_user,
                "NR_SCORE_PLUGIN_WARN: skipping plugin '" + plugin_path + "': missing required ABI function pointer(s)");
        CloseSharedLib(handle);
        return -1;
    }

    if (!std::isfinite(api->default_bpm) || api->default_bpm <= 0.0 || api->default_bpm > 1000.0) {
        EmitLog(log_fn, log_user,
                "NR_SCORE_PLUGIN_WARN: skipping plugin '" + plugin_path + "': invalid default_bpm");
        CloseSharedLib(handle);
        return -1;
    }

    std::string final_name = api->name;
    float final_gain = 1.0f;
    double final_bpm = api->default_bpm;
    std::string final_source;
    double final_lufs = 0.0;
    bool final_has_lufs = false;

    if (manifest) {
        if (!AsciiEqualsIgnoreCase(manifest->name, api->name)) {
            EmitLog(log_fn, log_user,
                    "NR_SCORE_PLUGIN_WARN: manifest name '" + manifest->name +
                    "' differs from plugin name '" + std::string(api->name) +
                    "' for '" + plugin_path + "'; using manifest name");
        }
        final_name = manifest->name;
        final_gain = manifest->gain;
        final_bpm = manifest->bpm;
        final_source = manifest->source;
        final_lufs = manifest->lufs_measured;
        final_has_lufs = manifest->has_lufs;
    }

    auto& reg = Registry();
    std::lock_guard<std::mutex> lock(reg.mu);
    reg.EnsureInitLocked();

    int target_idx = -1;
    for (int i = 0; i < static_cast<int>(reg.slots.size()); ++i) {
        if (AsciiEqualsIgnoreCase(reg.slots[i].name, final_name)) {
            target_idx = i;
            break;
        }
    }

    if (target_idx >= 0) {
        ScoreSlot& slot = reg.slots[target_idx];
        if (slot.lib_handle) {
            CloseSharedLib(slot.lib_handle);
        }
        slot.name = final_name;
        slot.gain = final_gain;
        slot.bpm = final_bpm;
        slot.lib_handle = handle;
        slot.plugin = api;
        slot.plugin_path = plugin_path;
        slot.manifest_path = manifest_path;
        slot.source = final_source;
        slot.lufs_measured = final_lufs;
        slot.has_lufs = final_has_lufs;
        return target_idx;
    }

    ScoreSlot slot;
    slot.name = final_name;
    slot.gain = final_gain;
    slot.bpm = final_bpm;
    slot.builtin_make = nullptr;
    slot.had_builtin = false;
    slot.lib_handle = handle;
    slot.plugin = api;
    slot.plugin_path = plugin_path;
    slot.manifest_path = manifest_path;
    slot.source = final_source;
    slot.lufs_measured = final_lufs;
    slot.has_lufs = final_has_lufs;
    reg.slots.push_back(std::move(slot));
    return static_cast<int>(reg.slots.size()) - 1;
}

} // namespace

bool NRScoreParseManifestText(const char* json_text, NRScoreManifest* out, std::string* err) {
    if (!json_text || !out) {
        if (err) *err = "null input";
        return false;
    }
    size_t len = std::strlen(json_text);
    size_t start = 0;
    if (len >= 3 &&
        static_cast<unsigned char>(json_text[0]) == 0xEF &&
        static_cast<unsigned char>(json_text[1]) == 0xBB &&
        static_cast<unsigned char>(json_text[2]) == 0xBF) {
        start = 3;
    }

    JsonParser p;
    p.s = json_text;
    p.len = len;
    p.pos = start;

    p.SkipWs();
    if (p.pos >= p.len || p.s[p.pos] != '{') {
        if (err) *err = "manifest root must be a JSON object";
        return false;
    }
    ++p.pos;

    NRScoreManifest m;
    bool has_name = false, has_gain = false, has_bpm = false;

    p.SkipWs();
    if (p.pos < p.len && p.s[p.pos] == '}') {
        ++p.pos;
    } else {
        while (true) {
            std::string key;
            if (!p.ParseString(key)) {
                if (err) *err = p.err;
                return false;
            }
            p.SkipWs();
            if (p.pos >= p.len || p.s[p.pos] != ':') {
                if (err) *err = "expected ':' after key '" + key + "'";
                return false;
            }
            ++p.pos;
            p.SkipWs();

            if (key == "name") {
                if (!p.ParseString(m.name)) {
                    if (err) *err = "field 'name': " + p.err;
                    return false;
                }
                has_name = true;
            } else if (key == "plugin") {
                if (!p.ParseString(m.plugin)) {
                    if (err) *err = "field 'plugin': " + p.err;
                    return false;
                }
            } else if (key == "source") {
                if (p.MatchLiteral("null")) {
                    m.source.clear();
                } else if (!p.ParseString(m.source)) {
                    if (err) *err = "field 'source': " + p.err;
                    return false;
                }
            } else if (key == "gain") {
                double v = 0.0;
                bool is_int = false;
                if (!p.ParseNumber(v, is_int)) {
                    if (err) *err = "field 'gain': " + p.err;
                    return false;
                }
                m.gain = static_cast<float>(v);
                has_gain = true;
            } else if (key == "bpm") {
                double v = 0.0;
                bool is_int = false;
                if (!p.ParseNumber(v, is_int)) {
                    if (err) *err = "field 'bpm': " + p.err;
                    return false;
                }
                m.bpm = v;
                has_bpm = true;
            } else if (key == "lufs_measured" || key == "lufs") {
                if (p.MatchLiteral("null")) {
                    m.has_lufs = false;
                } else {
                    double v = 0.0;
                    bool is_int = false;
                    if (!p.ParseNumber(v, is_int)) {
                        if (err) *err = "field '" + key + "': " + p.err;
                        return false;
                    }
                    m.lufs_measured = v;
                    m.has_lufs = true;
                }
            } else if (key == "schema_version") {
                double v = 0.0;
                bool is_int = false;
                if (!p.ParseNumber(v, is_int) || !is_int) {
                    if (err) *err = "field 'schema_version' must be an integer";
                    return false;
                }
                m.schema_version = static_cast<int>(v);
            } else {
                if (!p.SkipValue()) {
                    if (err) *err = "field '" + key + "': " + p.err;
                    return false;
                }
            }

            p.SkipWs();
            if (p.pos < p.len && p.s[p.pos] == ',') {
                ++p.pos;
                continue;
            }
            if (p.pos < p.len && p.s[p.pos] == '}') {
                ++p.pos;
                break;
            }
            if (err) *err = "expected ',' or '}' in manifest object (at byte " + std::to_string(p.pos) + ")";
            return false;
        }
    }

    p.SkipWs();
    if (p.pos != p.len) {
        if (err) *err = "trailing content after JSON object";
        return false;
    }

    if (m.schema_version != 1) {
        if (err) *err = "unsupported schema_version " + std::to_string(m.schema_version) + " (expected 1)";
        return false;
    }
    if (!has_name || !IsValidScoreName(m.name)) {
        if (err) *err = "missing or invalid 'name'";
        return false;
    }
    if (!has_gain || !std::isfinite(m.gain) || m.gain <= 0.0f || m.gain > 100.0f) {
        if (err) *err = "missing or out-of-range 'gain' (must be in (0, 100])";
        return false;
    }
    if (!has_bpm || !std::isfinite(m.bpm) || m.bpm <= 0.0 || m.bpm > 1000.0) {
        if (err) *err = "missing or out-of-range 'bpm' (must be in (0, 1000])";
        return false;
    }
    if (!m.plugin.empty() && !IsSafeRelativePluginPath(m.plugin)) {
        if (err) *err = "invalid 'plugin' path (must be a relative filename inside scores dir)";
        return false;
    }

    *out = std::move(m);
    return true;
}

bool NRScoreParseManifestFile(const char* path, NRScoreManifest* out, std::string* err) {
    if (!path || !path[0]) {
        if (err) *err = "empty manifest path";
        return false;
    }
    std::ifstream ifs(path, std::ios::binary);
    if (!ifs) {
        if (err) *err = "unable to open manifest file";
        return false;
    }
    std::ostringstream ss;
    ss << ifs.rdbuf();
    std::string text = ss.str();
    if (text.size() > 1024 * 1024) {
        if (err) *err = "manifest file exceeds 1 MiB limit";
        return false;
    }
    return NRScoreParseManifestText(text.c_str(), out, err);
}

int NRScoreRegisterPluginFile(const char* plugin_path, const char* manifest_path,
                              NRScoreLogFn log_fn, void* log_user) {
    if (!plugin_path || !plugin_path[0]) {
        EmitLog(log_fn, log_user, "NR_SCORE_PLUGIN_WARN: empty plugin path");
        return -1;
    }
    NRScoreManifest manifest;
    const NRScoreManifest* manifest_ptr = nullptr;
    std::string mpath;
    if (manifest_path && manifest_path[0]) {
        std::string err;
        if (!NRScoreParseManifestFile(manifest_path, &manifest, &err)) {
            EmitLog(log_fn, log_user,
                    "NR_SCORE_PLUGIN_WARN: skipping manifest '" + std::string(manifest_path) + "': " + err);
            return -1;
        }
        manifest_ptr = &manifest;
        mpath = manifest_path;
    }
    return RegisterPluginInternal(plugin_path, manifest_ptr, mpath, log_fn, log_user);
}

int NRScoreScanDir(const char* dir_path, NRScoreLogFn log_fn, void* log_user) {
    if (!dir_path || !dir_path[0]) return 0;
    std::error_code ec;
    std::filesystem::path dir(dir_path);
    if (!std::filesystem::exists(dir, ec) || !std::filesystem::is_directory(dir, ec)) {
        return 0;
    }

    std::vector<std::filesystem::path> manifests;
    std::vector<std::filesystem::path> libs;

    for (const auto& entry : std::filesystem::directory_iterator(dir, ec)) {
        if (ec) break;
        if (!entry.is_regular_file(ec)) continue;
        std::string fname = entry.path().filename().string();
        if (EndsWith(fname, ".score.json")) {
            manifests.push_back(entry.path());
        } else if (EndsWith(fname, kLibExt)) {
            libs.push_back(entry.path());
        }
    }

    std::sort(manifests.begin(), manifests.end());
    std::sort(libs.begin(), libs.end());

    std::set<std::string> claimed_libs;
    int loaded = 0;

    auto canonical_key = [](const std::filesystem::path& p) -> std::string {
        std::error_code cec;
        auto c = std::filesystem::weakly_canonical(p, cec);
        return cec ? p.lexically_normal().string() : c.string();
    };

    for (const auto& mpath : manifests) {
        NRScoreManifest m;
        std::string err;
        if (!NRScoreParseManifestFile(mpath.string().c_str(), &m, &err)) {
            EmitLog(log_fn, log_user,
                    "NR_SCORE_PLUGIN_WARN: skipping manifest '" + mpath.string() + "': " + err);
            // Claim matching default <stem>.so/.dll so a broken manifest does not silently fall back to gain=1.0
            std::string fname = mpath.filename().string();
            std::string stem = fname.substr(0, fname.size() - std::strlen(".score.json"));
            claimed_libs.insert(canonical_key(dir / (stem + kLibExt)));
            continue;
        }

        std::filesystem::path lib_path;
        if (!m.plugin.empty()) {
            lib_path = dir / m.plugin;
        } else {
            std::string fname = mpath.filename().string();
            std::string stem = fname.substr(0, fname.size() - std::strlen(".score.json"));
            lib_path = dir / (stem + kLibExt);
        }
        claimed_libs.insert(canonical_key(lib_path));

        if (RegisterPluginInternal(lib_path.string(), &m, mpath.string(), log_fn, log_user) >= 0) {
            ++loaded;
        }
    }

    for (const auto& lpath : libs) {
        if (claimed_libs.count(canonical_key(lpath))) continue;
        if (RegisterPluginInternal(lpath.string(), nullptr, "", log_fn, log_user) >= 0) {
            ++loaded;
        }
    }

    return loaded;
}

void NRScoreResetRegistry() {
    auto& reg = Registry();
    std::lock_guard<std::mutex> lock(reg.mu);
    reg.ResetLocked();
}

int NRScoreCount() {
    auto& reg = Registry();
    std::lock_guard<std::mutex> lock(reg.mu);
    reg.EnsureInitLocked();
    return static_cast<int>(reg.slots.size());
}

const char* NRScoreName(int score) {
    auto& reg = Registry();
    std::lock_guard<std::mutex> lock(reg.mu);
    reg.EnsureInitLocked();
    return (score >= 0 && score < static_cast<int>(reg.slots.size())) ? reg.slots[score].name.c_str() : "?";
}

double NRScoreBPM(int score) {
    auto& reg = Registry();
    std::lock_guard<std::mutex> lock(reg.mu);
    reg.EnsureInitLocked();
    return (score >= 0 && score < static_cast<int>(reg.slots.size())) ? reg.slots[score].bpm : 120.0;
}

float NRScoreGain(int score) {
    auto& reg = Registry();
    std::lock_guard<std::mutex> lock(reg.mu);
    reg.EnsureInitLocked();
    return (score >= 0 && score < static_cast<int>(reg.slots.size())) ? reg.slots[score].gain : 1.0f;
}

int NRScoreFindByName(const char* name) {
    if (!name || !name[0]) return -1;
    std::string target(name);
    auto& reg = Registry();
    std::lock_guard<std::mutex> lock(reg.mu);
    reg.EnsureInitLocked();
    for (int i = 0; i < static_cast<int>(reg.slots.size()); ++i) {
        if (AsciiEqualsIgnoreCase(reg.slots[i].name, target)) return i;
    }
    return -1;
}

bool NRScoreGetInfo(int score, NRScoreInfo* out) {
    if (!out) return false;
    auto& reg = Registry();
    std::lock_guard<std::mutex> lock(reg.mu);
    reg.EnsureInitLocked();
    if (score < 0 || score >= static_cast<int>(reg.slots.size())) return false;
    const ScoreSlot& s = reg.slots[score];
    out->index = score;
    out->name = s.name;
    out->gain = s.gain;
    out->bpm = s.bpm;
    out->is_plugin = (s.plugin != nullptr);
    out->replaces_builtin = (s.plugin != nullptr && s.had_builtin);
    out->plugin_path = s.plugin_path;
    out->manifest_path = s.manifest_path;
    out->source = s.source;
    out->lufs_measured = s.lufs_measured;
    out->has_lufs = s.has_lufs;
    return true;
}

void NRHeavyDSP::Init(double rate, int score, bool use_gain_override, float gain_override) {
    sampleRate = rate > 0. ? rate : 48000.;
    BuiltinFactory builtin_make = nullptr;
    const NRScorePluginV1* chosen_plugin = nullptr;
    float chosen_gain = 1.0f;
    {
        auto& reg = Registry();
        std::lock_guard<std::mutex> lock(reg.mu);
        reg.EnsureInitLocked();
        int count = static_cast<int>(reg.slots.size());
        if (count <= 0) return;
        score = std::clamp(score, 0, count - 1);
        const ScoreSlot& slot = reg.slots[score];
        chosen_gain = use_gain_override ? gain_override : slot.gain;
        chosen_plugin = slot.plugin;
        builtin_make = slot.builtin_make;
    }
    gain = chosen_gain;
    if (chosen_plugin) {
        plugin = chosen_plugin;
        plugin_inst = plugin->create(rate, 64, 16, 0);
        if (!plugin_inst) {
            plugin = nullptr;
        }
    } else if (builtin_make) {
        context = builtin_make(rate, 64, 16, 0);
    }
}

NRHeavyDSP::NRHeavyDSP(double rate, int score) {
    Init(rate, score, false, 1.0f);
}

NRHeavyDSP::NRHeavyDSP(double rate, int score, float gain_override) {
    Init(rate, score, true, gain_override);
}

NRHeavyDSP::~NRHeavyDSP() {
    if (plugin && plugin_inst) {
        plugin->destroy(plugin_inst);
        plugin_inst = nullptr;
        plugin = nullptr;
    } else if (context) {
        hv_delete(context);
        context = nullptr;
    }
}

void NRHeavyDSP::Process(float* out, int frames, const NRScoreInputs& p, float hfComfort) {
    if (!Ready()) {
        std::memset(out, 0, frames * 2 * sizeof(float));
        return;
    }
    const float values[] = {p.section, p.intensity, p.menace, p.room, p.seed};
    const float old[] = {previous.section, previous.intensity, previous.menace, previous.room, previous.seed};

    if (plugin && plugin_inst) {
        static constexpr const char* kReceivers[5] = {
            "nr_section", "nr_intensity", "nr_menace", "nr_room", "nr_seed"
        };
        for (int k = 0; k < 5; k++) {
            if (first || values[k] != old[k]) {
                plugin->send_float(plugin_inst, kReceivers[k], values[k]);
            }
        }
        first = false;
        previous = p;
        // Use the same 64-frame quantum as Pd, also for arbitrary backend buffer sizes.
        for (int at = 0; at < frames;) {
            int n = std::min(64, frames - at);
            plugin->process_interleaved(plugin_inst, nullptr, out + at * 2, n);
            at += n;
        }
    } else {
        const unsigned ids[] = {
            HV_NR_SCORE_PARAM_IN_NR_SECTION,
            HV_NR_SCORE_PARAM_IN_NR_INTENSITY,
            HV_NR_SCORE_PARAM_IN_NR_MENACE,
            HV_NR_SCORE_PARAM_IN_NR_ROOM,
            HV_NR_SCORE_PARAM_IN_NR_SEED
        };
        for (int k = 0; k < 5; k++) {
            if (first || values[k] != old[k]) {
                hv_sendFloatToReceiver(context, ids[k], values[k]);
            }
        }
        first = false;
        previous = p;
        for (int at = 0; at < frames;) {
            int n = std::min(64, frames - at);
            hv_processInlineInterleaved(context, nullptr, out + at * 2, n);
            at += n;
        }
    }

    if (gain != 1.f) {
        for (int k = 0; k < frames * 2; k++) out[k] *= gain;
    }
    // nr_hf_comfort (#7): high shelf after the host gain; no filter object and no arithmetic at 0 (bit-identical bypass)
    const float target = NRHFComfortClamp(hfComfort);
    if (target > 0.f || comfortFilter) {
        if (!comfortFilter) comfortFilter = std::make_unique<NRHFComfortFilter>(sampleRate, 2);
        if (!comfortFilter->Process(out, frames, target)) comfortFilter.reset();
    }
}
