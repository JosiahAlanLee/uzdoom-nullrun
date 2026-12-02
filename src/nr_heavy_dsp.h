// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include "HvHeavy.h"
#include "nr_score_plugin.h"
#include <memory>
class NRHFComfortFilter;
#include <string>

struct NRScoreInputs { float section=0, intensity=1, menace=0, room=0, seed=20261107; };

// Built-in score count; runtime registry size is NRScoreCount() (built-ins + appended plugins).
enum { NR_SCORE_BUILTIN_COUNT=29, NR_SCORE_COUNT=29 };

struct NRScoreManifest {
    int schema_version = 1;
    std::string name;
    std::string plugin;       // optional relative library filename (e.g. "croydon_vault.so")
    float gain = 1.0f;
    double bpm = 120.0;
    std::string source;
    double lufs_measured = 0.0;
    bool has_lufs = false;
};

struct NRScoreInfo {
    int index = -1;
    std::string name;
    float gain = 1.0f;
    double bpm = 120.0;
    bool is_plugin = false;
    bool replaces_builtin = false;
    std::string plugin_path;
    std::string manifest_path;
    std::string source;
    double lufs_measured = 0.0;
    bool has_lufs = false;
};

typedef void (*NRScoreLogFn)(const char* message, void* user_data);

int NRScoreCount();
const char* NRScoreName(int score);
double NRScoreBPM(int score);
float NRScoreGain(int score);
int NRScoreFindByName(const char* name);
bool NRScoreGetInfo(int score, NRScoreInfo* out);

bool NRScoreParseManifestText(const char* json_text, NRScoreManifest* out, std::string* err = nullptr);
bool NRScoreParseManifestFile(const char* path, NRScoreManifest* out, std::string* err = nullptr);

int NRScoreRegisterPluginFile(const char* plugin_path, const char* manifest_path = nullptr,
                              NRScoreLogFn log_fn = nullptr, void* log_user = nullptr);
int NRScoreScanDir(const char* dir_path, NRScoreLogFn log_fn = nullptr, void* log_user = nullptr);
void NRScoreResetRegistry();

class NRHeavyDSP {
    HeavyContextInterface* context = nullptr;
    const NRScorePluginV1* plugin = nullptr;
    NRScoreInstance* plugin_inst = nullptr;
    NRScoreInputs previous{};
    bool first = true;
    float gain = 1.0f;
    double sampleRate = 48000.;
    std::unique_ptr<NRHFComfortFilter> comfortFilter;  // nr_hf_comfort (#7); null = bypass
    void Init(double rate, int score, bool use_gain_override, float gain_override);
public:
    explicit NRHeavyDSP(double rate, int score = 0);
    NRHeavyDSP(double rate, int score, float gain_override);
    ~NRHeavyDSP();
    NRHeavyDSP(const NRHeavyDSP&) = delete;
    NRHeavyDSP& operator=(const NRHeavyDSP&) = delete;
    bool Ready() const { return context != nullptr || (plugin != nullptr && plugin_inst != nullptr); }
    void Process(float* stereo, int frames, const NRScoreInputs& inputs, float hfComfort = 0.f);
};
