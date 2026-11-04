// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include "nr_osc.h"
#include <algorithm>
namespace NRBounds {
struct Slot { uint8_t bytes[NR_OSC_MAX_OUT_PACKET]{}; size_t n=0; };
struct Ring {
    Slot slots[NR_OSC_OUT_QUEUE];
    unsigned head=0,count=0;
    bool push(const Slot& s) {
        bool dropped=count==NR_OSC_OUT_QUEUE;
        if(dropped)pop();
        slots[(head+count)%NR_OSC_OUT_QUEUE]=s;++count;return dropped;
    }
    Slot& front() {return slots[head];}
    void pop() {head=(head+1)%NR_OSC_OUT_QUEUE;--count;}
    void clear() {head=count=0;}
};
struct Rolling {
    double at[NR_OSC_OUT_RATE_LIMIT]{}; unsigned first=0,count=0;
    bool take(double t,unsigned limit) {
        while(count && t-at[first]>=1000) {first=(first+1)%NR_OSC_OUT_RATE_LIMIT;--count;}
        if(count>=limit)return false;
        at[(first+count)%NR_OSC_OUT_RATE_LIMIT]=t;++count;return true;
    }
};
struct Bucket {
    double tokens=0,last=0; bool inited=false;
    bool take(double t,double rate) {
        if(!inited){tokens=rate/2;last=t;inited=true;}
        tokens=std::min(rate/2,tokens+(t-last)*rate/1000);last=t;
        if(tokens<1)return false;
        --tokens;return true;
    }
};
}
