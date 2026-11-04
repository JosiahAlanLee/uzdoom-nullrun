// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
constexpr double NRCLOCK_MIN_TEMPO=20, NRCLOCK_MAX_TEMPO=400, NRCLOCK_MAX_BEND=.03;
constexpr double NRCLOCK_KP=.05, NRCLOCK_WINDOW=.5, NRCLOCK_DUP_EPS=.001;
constexpr double NRCLOCK_EXTERNAL_TIMEOUT_MS=2000, NRCLOCK_BEAT_MAX=16777216;
namespace NRClock {
// Proportional bend, independently testable beyond the accepted anchor window.
double BendForError(double error);
// The pure core takes a sampled time and cvar inputs explicitly; the engine adapter
// samples I_msTimeF once per operation. Tests exercise the identical core.
struct Snapshot { double beat, phase, barBeat, tempo, seconds; int bar, bpb; bool running, external; };
struct Clock {
    double anchorBeat=0, anchorMs=0, nominalRate=2, bend=0, stoppedBeat=0;
    double extBeat=0, lastExtMs=0, secAnchor=0, secMs=0;
    bool running=true, external=false, inited=false;
    double internalTempo=120; int bpb=4; bool internalRunning=true;
    void Init(double t);
    void Tick(double t);
    Snapshot Read(double t) const;
    const char* FeedBeat(double t,double b);
    const char* FeedPhase(double t,double p);
    const char* FeedSeek(double t,double b);
    const char* FeedBar(double t,int bar);
    const char* FeedTempo(double t,double bpm);
    void FeedTransport(double t,bool run);
    const char* FeedBeatsPerBar(int n);
private:
    double Beat(double t) const;
    double Seconds(double t) const;
    double Counter(double t) const;
    double InternalRate() const;
    void Rebase(double t);
};
}
