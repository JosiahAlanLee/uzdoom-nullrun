// SPDX-License-Identifier: GPL-3.0-or-later
#include "nr_clock.h"
#include <algorithm>
#include <cmath>
#include <climits>
namespace NRClock {
double BendForError(double error) { return std::clamp(NRCLOCK_KP*error,-NRCLOCK_MAX_BEND,NRCLOCK_MAX_BEND); }
double Clock::InternalRate() const { return std::clamp(std::isfinite(internalTempo)?internalTempo:120.,NRCLOCK_MIN_TEMPO,NRCLOCK_MAX_TEMPO)/60.; }
double Clock::Beat(double t) const { return running?anchorBeat+(t-anchorMs)*nominalRate*(1+bend)/1000.:stoppedBeat; }
double Clock::Seconds(double t) const { return secAnchor+(running?(t-secMs)/1000.:0); }
double Clock::Counter(double t) const { return extBeat+(running?(t-lastExtMs)*nominalRate/1000.:0); }
void Clock::Rebase(double t) { anchorBeat=Beat(t); secAnchor=Seconds(t); anchorMs=secMs=t; }
void Clock::Init(double t) { if(inited)return; inited=true; running=internalRunning; nominalRate=InternalRate(); anchorMs=secMs=lastExtMs=t; }
void Clock::Tick(double t)
{
    Init(t);
    if (external && t-lastExtMs>NRCLOCK_EXTERNAL_TIMEOUT_MS)
    {
        Rebase(t); stoppedBeat=anchorBeat; external=false; bend=0;
        nominalRate=InternalRate(); running=internalRunning;
    }
    else if (!external)
    {
        Rebase(t); stoppedBeat=anchorBeat; running=internalRunning;
        nominalRate=InternalRate(); bend=0;
    }
}
Snapshot Clock::Read(double t) const
{
    double b=Beat(t); int n=std::clamp(bpb,1,64);
    // Long-running internal clocks can exceed the wire anchor bound. Saturate
    // the derived integer before narrowing; the continuous double never wraps.
    double bar=std::floor(b/n)+1;
    return {b,b-std::floor(b),std::fmod(b,n),nominalRate*(1+bend)*60,Seconds(t),int(std::min(bar,double(INT_MAX))),n,running,external};
}
const char* Clock::FeedSeek(double t,double b)
{
    if(!std::isfinite(b))return "nonfinite";
    if(b<0 || b>=NRCLOCK_BEAT_MAX)return "range";
    Init(t); if(!external)nominalRate=InternalRate();
    anchorBeat=stoppedBeat=extBeat=b; anchorMs=lastExtMs=secMs=t;
    bend=secAnchor=0; running=external=true; return nullptr;
}
const char* Clock::FeedBeat(double t,double b)
{
    if(!std::isfinite(b))return "nonfinite";
    if(b<0 || b>=NRCLOCK_BEAT_MAX)return "range";
    Init(t); if(!external)return FeedSeek(t,b);
    double error=b-Beat(t);
    if(error < -NRCLOCK_WINDOW)return "late";
    if(error > NRCLOCK_WINDOW)return "out-of-window";
    if(std::abs(error) >= NRCLOCK_DUP_EPS)
    {
        Rebase(t); bend=BendForError(error); running=true;
    }
    extBeat=b; lastExtMs=t; return nullptr;
}
const char* Clock::FeedPhase(double t,double p)
{
    if(!std::isfinite(p))return "nonfinite";
    if(p<0 || p>=1)return "range";
    Init(t); if(!external)return "no-clock-anchor";
    return FeedBeat(t,std::round(Counter(t)-p)+p);
}
const char* Clock::FeedTempo(double t,double bpm)
{
    if(!std::isfinite(bpm))return "nonfinite";
    if(bpm<NRCLOCK_MIN_TEMPO || bpm>NRCLOCK_MAX_TEMPO)return "range";
    Init(t); double counter=Counter(t); Rebase(t);
    extBeat=counter; nominalRate=bpm/60.; bend=0; external=true; lastExtMs=t; return nullptr;
}
void Clock::FeedTransport(double t,bool run)
{
    Init(t); double counter=Counter(t); Rebase(t); extBeat=counter; lastExtMs=t; external=true;
    if(run!=running) { stoppedBeat=anchorBeat; running=run; if(run)bend=0; }
}
const char* Clock::FeedBar(double t,int bar)
{
    if(bar<1 || bar>NRCLOCK_BEAT_MAX)return "range";
    Init(t); return FeedSeek(t,(double(bar)-1)*std::clamp(bpb,1,64)+Read(t).barBeat);
}
const char* Clock::FeedBeatsPerBar(int n) { if(n<1 || n>64)return "range"; bpb=n; return nullptr; }
}
