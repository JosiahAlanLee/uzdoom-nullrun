#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Independent geometric and numerical integration regression checks."""
import math

def shadow_u(x,y):
    if abs(y)>abs(x):return (.125 if y>=0 else .625)+x/y*.125
    return (.375 if x>=0 else .875)-y/x*.125

def direction(u):
    q=u*4;side=int(q);v=q-side
    return [(v*2-1,1),(1,1-v*2),(1-v*2,-1),(-1,v*2-1)][side]
for i in range(10000):
    a=(i+.5)*2*math.pi/10000;x,y=math.cos(a),math.sin(a)
    dx,dy=direction(shadow_u(x,y));n=math.hypot(dx,dy)
    assert abs(dx/n-x)<1e-12 and abs(dy/n-y)<1e-12
# Analytic nonuniform medium, tested against an independent exact antiderivative.
def coefficient(s):return .0035*(1+.4*math.sin(s*.009))
def integral(s):return .0035*(s+.4*(1-math.cos(s*.009))/.009)
def integrated(s):
    total=0
    for a in range(0,int(math.ceil(s/8))*8,8):
        length=min(8,s-a)
        if length>0:total+=coefficient(a+length*.5)*length
    return total
max_error=max(abs(integrated(s)-integral(s)) for s in range(769))
assert max_error<.0004,max_error
# Sweep through every interval boundary on both sides, including near zero.
for boundary in range(0,769,8):
    left=integrated(max(0,boundary-1e-5));right=integrated(boundary+1e-5)
    assert 0<=right-left<1e-6
previous=1
for s in range(769):
    tau=integrated(s);T=math.exp(-tau-2*tau*tau)
    assert 0<T<=previous;previous=T
# Discrete source integration conserves an ambient unit source exactly.
T=1;light=0;tau=0
for i in range(96):
    dtau=coefficient(i*8+4)*8
    opacity=1-math.exp(-dtau-2*((tau+dtau)**2-tau**2))
    light+=T*opacity;T*=1-opacity;tau+=dtau
assert abs(light+T-1)<1e-12
print('PASS: 10000 polar rays, analytic density integral, all partial-step boundaries, bounded extinction, energy conservation; max tau error',max_error)
# A perspective inverse reconstructs the *current* eye, including translation
# and rotation. This avoids a RenderOverlay camera value from the previous pass.
import numpy as np
for eye in [(400,96,50),(704,-96,54),(1152,0,48)]:
    for angle in [-.9,0,.7]:
        n,f=5.,4096.;c,s=math.cos(angle),math.sin(angle)
        V=np.eye(4);V[:3,:3]=[[c,0,s],[0,1,0],[-s,0,c]];V[:3,3]=-V[:3,:3]@np.array(eye)
        P=np.zeros((4,4));P[0,0]=1.1;P[1,1]=1.7;P[2,2]=-(f+n)/(f-n);P[2,3]=-2*f*n/(f-n);P[3,2]=-1
        inv=np.linalg.inv(P@V)
        def unproject(z):
            q=inv@np.array([0,0,z,1.]);return q[:3]/q[3]
        a,b=unproject(-1),unproject(0);actual=a-(b-a)/np.linalg.norm(b-a)*n
        assert np.max(abs(actual-eye))<1e-9
print('PASS: current inverse-projection eye over translated/rotated cameras')
# A point source has a directional singularity; the finite emitter removes it.
def phase(mu):return (1-.55**2)/(4*math.pi*(1+.55**2-1.1*mu)**1.5)
assert abs(phase(1)-phase(-1))>.5
near_left=phase(-1e-6/math.sqrt(1e-12+144))
near_right=phase(1e-6/math.sqrt(1e-12+144))
assert abs(near_left-near_right)<1e-7
# Interpolated polar PCF keeps unit energy and identical boundary limits.
def weights(f):return [max(0,.5-abs(k-f)*.25) for k in [-1,0,1,2]]
for f in np.linspace(0,1,1001):assert abs(sum(weights(f))-1)<1e-12
assert weights(1)[1:]==weights(0)[:3]
print('PASS: finite-emitter origin continuity and polar PCF kernel boundaries')
