#!/usr/bin/env python3
"""Filter/atlas invariants, independent of engine rendering tests."""
import resource,math
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,8*1024**3))
import numpy as np
rate=35.;a=.125966;freqs=[37*rate/360,29*rate/360]
for f in freqs:
 t=np.arange(3500)/rate;x=np.sin(2*math.pi*f*t);st=np.zeros(4);y=[]
 for sample in x:
  st[0]+=a*(sample-st[0])
  for i in range(1,4):st[i]+=a*(st[i-1]-st[i])
  y.append(st[-1])
 gain=np.sqrt(np.mean(np.array(y)[1750:]**2)/np.mean(x[1750:]**2))
 assert gain<.006,(f,gain)
 print('tremor frequency %.6f Hz, measured filter amplitude %.8f (%.2f dB)'%(f,gain,20*math.log10(gain)))
# Smooth beam positions for a bounded impulse, including direction wrap.
turn=lambda f,t:((t-f+180)%360+360)%360-180
assert abs(turn(179,-179)-2)<1e-9
assert abs(turn(-179,179)+2)<1e-9
assert abs(turn(1079,1)-2)<1e-9
assert abs(turn(1000,0)-80)<1e-9
for slot in range(5):
 for face in range(6):
  for u,v in [(0,0),(1,1),(.5,.5)]:
   # Half-texel clamping must stay in this light's atlas row at every face.
   uv=(np.clip([u,v],.5/256,1-.5/256)+[face,slot])/[6,5]
   assert int(uv[1]*5)==slot and int(uv[0]*6)==face
print('PASS: four-pole suppression, angle wrap, five-slot atlas isolation')
# A carried lamp must not lag by a walking/running distance. Old absolute-world
# smoothing settles >100 units behind this carrier; relative mount smoothing
# keeps the exact authored mount while rejecting local jitter.
relative=np.tile([25.6,-7.12,46.48],(4,1));absolute=relative.copy()
for tick in range(1000):
 carrier=np.array([4.*tick,0,0]);target=np.array([25.6,-7.12,46.48])
 relative[0]+=a*(target-relative[0]);absolute[0]+=a*(carrier+target-absolute[0])
 for i in range(1,4):
  relative[i]+=a*(relative[i-1]-relative[i]);absolute[i]+=a*(absolute[i-1]-absolute[i])
assert np.linalg.norm((carrier+relative[-1])-carrier-target)<1e-10
assert np.linalg.norm(absolute[-1]-carrier-target)>100
for f,t in [(1000,0),(-7200,359),(1079,1),(10000,-9000)]:
 expected=math.degrees(math.atan2(math.sin(math.radians(t-f)),math.cos(math.radians(t-f))))
 assert abs(turn(f,t)-expected)<1e-8
print('PASS: carrier-relative mount, absolute-filter negative control, accumulated turns')
# Near-wall muzzle light: a source 25.6u ahead crosses a wall while the 16u
# player capsule is still valid. The eye-to-emitter trace must leave 2u clearance.
wall=896.;eye=880.;muzzle=eye+25.6
clipped=eye+max(0.,wall-eye-2.)
assert muzzle>wall and clipped==894.
x=np.linspace(840,880,1001);bounded=np.minimum(x+25.6,wall-2.)
assert max(abs(np.diff(bounded)))<.041
print('PASS: opaque-wall clearance and continuous plane clipping')
