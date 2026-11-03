#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Compare native outputs with the renderer's independently composed matrix."""
import sys,json,math
from pathlib import Path
import numpy as np
rows=[]
for line in Path(sys.argv[1]).read_text().splitlines():
 if not line.startswith('FLATUV '):continue
 label,plane,ok,*values=line.split()[1:]; x,y,u,v,sx,sy,ox,oy,angle,w,h,z=map(float,values)
 r=math.radians(-angle);c,s=math.cos(r),math.sin(r)
 R=np.array([[c,-s,0],[s,c,0],[0,0,1.]])
 S2=np.diag([64/w,64/h,1]);T=np.array([[1,0,ox/w],[0,1,oy/h],[0,0,1.]])
 S1=np.diag([sx,sy,1]);point=np.array([x/64,-y/64,1])
 expected=(S1@T@S2@R@point)[:2]%1;actual=np.array([u,v]);err=float(max(abs(actual-expected)))
 # Deliberately omit R: must fail the rotated UDMF cases even after wrapping.
 bad=(S1@T@S2@point)[:2];delta=(bad-actual+.5)%1-.5
 rows.append(dict(label=label,plane=int(plane),error=err,unrotated_error=float(max(abs(delta)))))
 assert int(ok)==1 and err<2e-6,(line,expected,err)
assert len(rows)==14,len(rows)
assert all(r['unrotated_error']>1/128 for r in rows if r['label']=='udmf')
assert 'FLATUV_INVALID 1' in Path(sys.argv[1]).read_text()
print(json.dumps(dict(pass_check=True,cases=len(rows),max_error=max(r['error'] for r in rows),negative_unrotated_fails=True,rows=rows),indent=2))
