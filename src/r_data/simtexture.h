// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include <array>
#include <memory>
#include <string>
#include <vector>
#include "zstring.h"
class FTexture;
class FScanner;
class FSerializer;
class FLevelLocals;

namespace SimTextures
{
struct Seed { float u, v, radius, amount; int channel; };
struct Definition
{
    FString name, step, display;
    FTexture* texture = nullptr;
    int size = 256;
    double rate = 15;
    std::vector<std::pair<FString, float>> params;
    uint32_t signature = 0;
};
struct State;
struct Backend
{
    virtual ~Backend() = default;
    virtual void Update(State&, bool step) = 0;
    virtual void Snapshot(std::vector<float>&) = 0;
    virtual unsigned Texture() const = 0;
};
struct State
{
    const Definition* definition;
    std::vector<Seed> seeds;
    std::vector<std::pair<FString, float>> params;
    std::vector<float> snapshot;
    std::unique_ptr<Backend> backend;
    bool paused = false, dirty = true;
    uint64_t steps = 0, lastVisible = 0;
    double nextUpdate = 0, lastWallUpdate = -1;
    double gpuMs = 0, gpuPeakMs = 0;
};
extern bool Enabled; // empty registry: no maps, passes, queries, or GL state work
void Parse(FScanner&);
std::vector<State>& States(FLevelLocals*);
State* Find(const FString&);
State* ForTexture(FTexture*);
void Forget(FLevelLocals*);
void Serialize(FSerializer&, FLevelLocals*);
bool AddSeed(const FString&, double, double, double, int, double);
bool SetParam(const FString&, const FString&, double);
bool Pause(const FString&, bool);
extern uint64_t Frame;
}
