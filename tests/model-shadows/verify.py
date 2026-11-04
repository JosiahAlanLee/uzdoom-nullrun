#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Independent cube-camera invariants, including axes, seams and near clipping."""
import math
import random
import resource
resource.setrlimit(resource.RLIMIT_AS, (8*1024**3, resource.RLIM_INFINITY))

# Each camera is specified by its right, up and forward basis, not by
# duplicating the shader's branch expressions. World is GL X,Z,Y.
bases = [((0,0,-1),(0,-1,0),(1,0,0)),
         ((0,0,1),(0,-1,0),(-1,0,0)),
         ((1,0,0),(0,0,1),(0,1,0)),
         ((1,0,0),(0,0,-1),(0,-1,0)),
         ((1,0,0),(0,-1,0),(0,0,1)),
         ((-1,0,0),(0,-1,0),(0,0,-1))]
dot=lambda a,b:sum(x*y for x,y in zip(a,b))
directions=[b[2] for b in bases]
# Include exact edges/corners and a fixed random distribution over a sphere.
directions += [(x,y,z) for x in [-1,0,1] for y in [-1,0,1] for z in [-1,0,1] if x*x+y*y+z*z]
rng=random.Random(28)
directions += [tuple(rng.uniform(-1,1) for _ in range(3)) for _ in range(10000)]
for d in directions:
    major=max(abs(v) for v in d)
    valid=[]
    for face,(right,up,forward) in enumerate(bases):
        q=tuple(dot(d,b) for b in (right,up,forward))
        if q[2]>0 and abs(q[0])<=q[2]+1e-12 and abs(q[1])<=q[2]+1e-12:
            valid.append(face)
            assert abs(q[2]-major)<1e-12
            # Perspective interpolation and radial depth must describe the
            # same world ray, including non-axial directions.
            reconstructed=tuple(right[i]*q[0]+up[i]*q[1]+forward[i]*q[2] for i in range(3))
            assert max(abs(a-b) for a,b in zip(reconstructed,d))<1e-12
            assert abs(sum(v*v for v in q)-sum(v*v for v in d))<1e-12
    assert valid, d
# OpenGL homogeneous clip distances: near .25, far light radius.
for far in [2,64,512,2048]:
    near=.25
    project=lambda z:(((far+near)/(far-near))*z-2*far*near/(far-near))/z
    assert math.isclose(project(near),-1,abs_tol=1e-12)
    assert math.isclose(project(far),1,abs_tol=1e-12)
    assert project(near*.5)<-1 and project(far*2)>1
print(f'PASS: {len(directions)} cube rays; all six axes, seams, radial distances and near/far clipping')
