// SPDX-License-Identifier: AGPL-3.0-or-later
// Source: HydraPy hydrapy/physarum.py Physarum.step_np trail blur/decay + food.
// Trail-field approximation ONLY: no GPU agents, sensing angles or point deposit.
#version 330 core
// COMMON
void main() {
    vec4 old=readState(uv);
    vec2 px=1.0/vec2(textureSize(previousState,0));
    float trail=0.0, food=old.g*0.998;
    float occupied=0.0, bestFood=0.0;
    for(int y=-1;y<=1;++y) for(int x=-1;x<=1;++x) {
        vec4 n=readState(uv+vec2(x,y)*px);
        trail+=n.r/9.0;
        occupied=max(occupied,n.r);
        bestFood=max(bestFood,n.g);
    }
    for(int i=0;i<seedCount;++i) {
        if(seedChannels[i]==1) food=max(food,clamp(influence(uv,seeds[i]),0.0,1.0));
        if(seedChannels[i]==0) occupied=max(occupied,clamp(influence(uv,seeds[i]),0.0,1.0));
    }
    food=max(food,bestFood*0.995);
    // A slow propagating field, biased by the food gradient. No flashing/glow.
    float growth=max(0.0,occupied-old.r)*0.035*(0.1+food);
    float next=max(old.r*0.9995,mix(old.r,trail,0.015)+growth);
    result=vec4(clamp(next,0.0,1.0),food,0.0,1.0);
}
