// SPDX-License-Identifier: GPL-3.0-or-later
#include "nr_heavy_dsp.h"
#include <algorithm>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <ctime>
#include <string>
#include <vector>

static double cpuTime() {
#ifdef CLOCK_THREAD_CPUTIME_ID
    timespec t{};
    clock_gettime(CLOCK_THREAD_CPUTIME_ID, &t);
    return t.tv_sec + t.tv_nsec / 1e9;
#else
    return double(std::clock()) / CLOCKS_PER_SEC;
#endif
}

static void logStderr(const char* msg, void*) {
    if (msg && msg[0]) std::fprintf(stderr, "%s\n", msg);
}

static void printRegistry() {
    const int n = NRScoreCount();
    for (int i = 0; i < n; ++i) {
        NRScoreInfo info;
        if (!NRScoreGetInfo(i, &info)) continue;
        if (info.is_plugin) {
            char lufsBuf[48] = "";
            if (info.has_lufs) std::snprintf(lufsBuf, sizeof(lufsBuf), " lufs=%.2f", info.lufs_measured);
            std::printf("NR_SCORE_REGISTRY index=%d name=%s kind=plugin%s gain=%.4f bpm=%.2f%s path=%s\n",
                        info.index, info.name.c_str(), info.replaces_builtin ? " replaces=builtin" : "",
                        info.gain, info.bpm, lufsBuf, info.plugin_path.c_str());
        } else {
            std::printf("NR_SCORE_REGISTRY index=%d name=%s kind=builtin gain=%.4f bpm=%.2f\n",
                        info.index, info.name.c_str(), info.gain, info.bpm);
        }
    }
}

int main(int argc, char** argv) {
    std::string pluginPath;
    std::string manifestPath;
    std::string scoresDir;
    std::string scoreName;
    bool hasGainOverride = false;
    float gainOverride = 1.0f;
    bool listOnly = false;
    std::vector<std::string> pos;

    for (int i = 1; i < argc; ++i) {
        std::string a(argv[i]);
        if (a == "--plugin" && i + 1 < argc) {
            pluginPath = argv[++i];
        } else if (a == "--manifest" && i + 1 < argc) {
            manifestPath = argv[++i];
        } else if (a == "--scores-dir" && i + 1 < argc) {
            scoresDir = argv[++i];
        } else if (a == "--score-name" && i + 1 < argc) {
            scoreName = argv[++i];
        } else if (a == "--gain" && i + 1 < argc) {
            hasGainOverride = true;
            gainOverride = static_cast<float>(std::atof(argv[++i]));
        } else if (a == "--list") {
            listOnly = true;
        } else if (a == "-h" || a == "--help") {
            std::fprintf(stderr,
                "Usage: nr_heavy_render [options] OUT SECONDS [SCORE] [COMFORT]\n"
                "Options:\n"
                "  --plugin PATH       Load score plugin (.so/.dll) directly\n"
                "  --manifest PATH     Optional <name>.score.json manifest for --plugin\n"
                "  --scores-dir DIR    Scan directory for score plugins\n"
                "  --score-name NAME   Select score by registry name\n"
                "  --gain FLOAT        Override host gain multiplier\n"
                "  --list              Print NR_SCORE_REGISTRY and exit\n");
            return 0;
        } else if (!a.empty() && a[0] == '-') {
            std::fprintf(stderr, "Unknown option: %s\n", a.c_str());
            return 2;
        } else {
            pos.push_back(a);
        }
    }

    if (!scoresDir.empty()) {
        NRScoreScanDir(scoresDir.c_str(), logStderr, nullptr);
    }

    int pluginSlot = -1;
    if (!pluginPath.empty()) {
        pluginSlot = NRScoreRegisterPluginFile(
            pluginPath.c_str(),
            manifestPath.empty() ? nullptr : manifestPath.c_str(),
            logStderr, nullptr);
        if (pluginSlot < 0) {
            std::fprintf(stderr, "Failed to load plugin: %s\n", pluginPath.c_str());
            return 5;
        }
    }

    if (listOnly) {
        printRegistry();
        return 0;
    }

    if (pos.size() < 2) {
        std::fprintf(stderr, "Usage: nr_heavy_render [options] OUT SECONDS [SCORE] [COMFORT]\n");
        return 2;
    }
    int seconds = std::atoi(pos[1].c_str());
    if (seconds < 1 || seconds > 1200) return 2;

    int scoreIdx = 0;
    if (!scoreName.empty()) {
        scoreIdx = NRScoreFindByName(scoreName.c_str());
        if (scoreIdx < 0) {
            std::fprintf(stderr, "Unknown score name: %s\n", scoreName.c_str());
            return 6;
        }
    } else if (pos.size() >= 3) {
        scoreIdx = std::atoi(pos[2].c_str());
    } else if (pluginSlot >= 0) {
        scoreIdx = pluginSlot;
    }

    // nr_hf_comfort (#7): optional 4th positional argument [comfort] 0..1, default 0 (bypass)
    const float comfort = pos.size() >= 4 ? static_cast<float>(std::atof(pos[3].c_str())) : 0.f;
    FILE* f = std::fopen(pos[0].c_str(), "wb");
    if (!f) return 3;

    NRHeavyDSP dsp = hasGainOverride ? NRHeavyDSP(48000, scoreIdx, gainOverride) : NRHeavyDSP(48000, scoreIdx);
    if (!dsp.Ready()) {
        std::fclose(f);
        return 4;
    }

    NRScoreInputs in;
    float out[128];
    double total = 0, cpu = 0, worst = 0;
    int deadlines = 0;
    long count = 0;
    for (long at = 0; at < long(seconds) * 48000; at += 64) {
        auto a = std::chrono::steady_clock::now();
        double c0 = cpuTime();
        dsp.Process(out, 64, in, comfort);
        cpu += cpuTime() - c0;
        double d = std::chrono::duration<double>(std::chrono::steady_clock::now() - a).count();
        total += d;
        worst = std::max(worst, d);
        deadlines += d > 64. / 48000;
        count++;
        std::fwrite(out, sizeof(float), 128, f);
    }
    std::fclose(f);
    std::printf("{\"seconds\":%d,\"cpu_seconds\":%.9f,\"cpu_percent\":%.6f,\"wall_seconds\":%.9f,\"max_callback_ms\":%.6f,\"deadline_misses\":%d,\"callbacks\":%ld}\n",
                seconds, cpu, cpu / seconds * 100, total, worst * 1000, deadlines, count);
    return 0;
}
