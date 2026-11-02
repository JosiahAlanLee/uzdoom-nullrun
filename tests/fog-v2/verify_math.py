#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Independent references for quadrature, cone membership and FP16 history safety."""
from pathlib import Path
import sys,types,json
import numpy as np
source=(Path(__file__).parent/'argon_reference.py').read_text()
# Keep formulas unchanged; refine only the two cancellation-sensitive numerical tests.
source=source.replace('n_ref = 1024','n_ref = 8192').replace('eps = 1e-5','eps = 1e-4')
a=types.ModuleType('argon_refined');sys.modules[a.__name__]=a;exec(compile(source,'argon_refined','exec'),a.__dict__)
report=a.run_all_volumetric_fog_tests()

def clip(c,w,s,pos,axis,cosine,radius):
 m=c-pos;b=np.dot(m,w);disc=b*b-np.dot(m,m)+radius*radius
 if disc<=0:return None
 lo=max(0,-b-np.sqrt(disc));hi=min(s,-b+np.sqrt(disc))
 h=np.dot(m,axis);v=np.dot(w,axis)
 if abs(v)<1e-7:
  if h<0:return None
 elif v>0:lo=max(lo,-h/v)
 else:hi=min(hi,-h/v)
 if hi<=lo:return None
 k=cosine*cosine;A=v*v-k;B=2*(h*v-k*np.dot(m,w));C=h*h-k*np.dot(m,m)
 if abs(A)<1e-7:
  if abs(B)<1e-7:
   if C<0:return None
  elif B>0:lo=max(lo,-C/B)
  else:hi=min(hi,-C/B)
  return (lo,hi) if hi>lo else None
 roots=B*B-4*A*C
 if roots<=0:return (lo,hi) if A>0 else None
 cuts=sorted([lo,hi,np.clip((-B-np.sqrt(roots))/(2*A),lo,hi),np.clip((-B+np.sqrt(roots))/(2*A),lo,hi)])
 spans=[(l,h) for l,h in zip(cuts,cuts[1:]) if (A*(l+h)*.5+B)*(l+h)*.5+C>=0 and h>l]
 return (min(x[0] for x in spans),max(x[1] for x in spans)) if spans else None
rng=np.random.default_rng(402)
for i in range(600):
 c=rng.uniform(-3,3,3);w=rng.normal(size=3);w/=np.linalg.norm(w)
 pos=rng.uniform(-2,2,3);axis=rng.normal(size=3);axis/=np.linalg.norm(axis)
 cosine=rng.uniform(.5,.98);radius=rng.uniform(1,6);s=10.
 interval=clip(c,w,s,pos,axis,cosine,radius)
 ts=(np.arange(8192)+.5)*s/8192
 delta=c+ts[:,None]*w-pos;distance=np.linalg.norm(delta,axis=1)
 expected=(distance<radius)&(delta@axis>=distance*cosine)
 actual=np.zeros_like(expected) if interval is None else (ts>=interval[0])&(ts<=interval[1])
 assert np.array_equal(actual,expected),(i,interval,int(np.count_nonzero(actual!=expected)))
report['cone_clip']={'rays':600,'membership_samples_per_ray':8192,'agreement':True}
# Adversarial fog-only steps, including black startup, sudden intense light and extinction.
weights=np.array([.2126,.7152,.0722]);prev=np.zeros((4096,4));maximum=0.
for frame in range(300):
 raw=rng.uniform(0,20 if frame%3 else 0.001,prev.shape);raw[:,3]=rng.uniform(0,1,len(prev))
 blended=prev*.82+raw*.18
 oldY=prev[:,:3]@weights;newY=blended[:,:3]@weights
 target=np.clip(newY,np.maximum(0,oldY-.075*np.maximum(oldY,.0001)),oldY+.075*np.maximum(oldY,.0001))
 blended[:,:3]*=(target/np.maximum(newY,1e-20))[:,None]
 step=.075*np.maximum(prev[:,3],.0001)
 blended[:,3]=np.clip(blended[:,3],np.maximum(0,prev[:,3]-step),np.minimum(1,prev[:,3]+step))
 result=blended.astype(np.float16).astype(float)
 change=np.abs(result[:,:3]@weights-oldY)
 assert np.all(change<=.08*np.maximum(oldY,.0001)+1e-7)
 assert np.all(np.abs(result[:,3]-prev[:,3])<=.08*np.maximum(prev[:,3],.0001)+1e-7)
 maximum=max(maximum,float(np.max(change/np.maximum(oldY,.0001))))
 prev=result
report['fp16_fog_history']={'frames':300,'pixels':4096,'max_relative_luma_step_with_black_floor':maximum,'ceiling':.08,'quantization_tolerance':1e-7}
print(json.dumps(report,indent=2))
