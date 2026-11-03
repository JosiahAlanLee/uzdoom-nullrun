#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Independent geometry and extinction regression checks for anti-shafts."""
import math

def shadow_u(x,y):
    if abs(y)>abs(x):return (.125 if y>=0 else .625)+x/y*.125
    return (.375 if x>=0 else .875)-y/x*.125

def shadow_direction(u):
    q=u*4;side=int(q);v=q-side
    return [(v*2-1,1),(1,1-v*2),(1-v*2,-1),(-1,v*2-1)][side]
for i in range(10000):
    theta=(i+.5)*2*math.pi/10000
    x,y=math.cos(theta),math.sin(theta)
    dx,dy=shadow_direction(shadow_u(x,y));norm=math.hypot(dx,dy)
    assert abs(dx/norm-x)<1e-12 and abs(dy/norm-y)<1e-12
# Far-exit column shadow semantics: a lamp at origin, radius-20 actor at x=100.
# Its own surface remains lit; fog at x=160 darkens; off-axis fog stays lit.
def hit_at(y):
    return 100+math.sqrt(20**2-y*y) if abs(y)<20 else math.inf
assert 80<hit_at(0) and 160>hit_at(0) and 160<hit_at(30)
# Emergence knee contributes little at arm's length, hides distant body contrast.
def transmittance(s):
    x=s/128;return math.exp(-.0022*s-1.8*x**6/(1+x**5))
assert transmittance(48)>.88
assert transmittance(224)<.04
assert all(transmittance(s+1)<transmittance(s) for s in range(768))
print('PASS: 10000 polar projections, actor far-exit semantics, monotone emergence knee')
# World mask keeps the corridor clear but retains a fog column when looking
# from outside the room. A camera-position enable switch would return zero.
def room(x):
    a=max(0,min(1,(x-448)/64));b=max(0,min(1,(x-1280)/64))
    return a*a*(3-2*a)*(1-b*b*(3-2*b))
assert room(400)==0 and room(600)==1 and room(1400)==0
assert sum(room(400+(i+.5)*400/1000) for i in range(1000))*.4>300
print('PASS: world-masked density remains visible from outside the doorway')
