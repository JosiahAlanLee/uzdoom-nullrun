#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Run from the staged trial directory (copy here alongside capture_run.py)."""
from pathlib import Path
import json
import os
import resource
import sys
resource.setrlimit(resource.RLIMIT_AS, (8*1024**3, resource.RLIM_INFINITY))
out=Path(__file__).resolve().parent
mode=sys.argv[1]
lab=mode.startswith('lab-')
stock=mode.startswith('stock-')
baseline='baseline' in mode
enabled=mode.endswith('-on')
os.environ['NR9_MAP']='01' if lab else '46'
if not stock: os.environ['NR9_FORK']='1'
else: os.environ.pop('NR9_FORK',None)
files=[out/'lab.pk3'] if lab else [out/('approach-topple.pk3' if 'topple' in mode else 'approach.pk3')]
if not lab and not stock: files.insert(0,out/('baseline-fog.pk3' if baseline else 'model-fog.pk3'))
if baseline: os.environ['MODEL_SHADOW_ENGINE']=str(out/'baseline-runtime/uzdoom')
os.environ['CORNER_FILES']=json.dumps(list(map(str,files)))
os.environ['CORNER_CVARS']='vid_maxfps 60;cl_capfps false;nr_music_root '+str(out/'bank')
if lab and ('clean' in mode or 'parity' in mode): os.environ['CORNER_CVARS']+=';r_drawplayersprites false'
if 'parity' in mode: os.environ['CORNER_CVARS']+=';cl_capfps true;vid_maxfps 35'
if not stock: os.environ['CORNER_CVARS']+=';gl_light_shadowmap_models '+('true' if enabled else 'false')
if not stock and not baseline: os.environ['CORNER_CVARS']+=';gl_light_shadowmap_models_debug '+('false' if 'perf' in mode else 'true')
from capture_run import Session
import numpy as np
s=Session(mode,fps=20,candidate='.',audio=True)
try:
    s.sleep(2)
    s.command('snap walk')
    s.sleep(9)
    s.command('snap collapse')
    s.sleep(4)
    s.command('snap heap')
    s.sleep(9)
    s.command('snap final')
finally:
    s.close()
frames=json.loads((s.root/'frames.json').read_text())
values=[(b['seq']-a['seq'])/(b['host']-a['host']) for a,b in zip(frames,frames[1:]) if a['host']>5 and b['host']>a['host']]
result=dict(mode=mode,median_swap_fps=float(np.median(values)),p05_swap_fps=float(np.percentile(values,5)),samples=len(values),scope='60fps capped native swaps, 20fps capture; not uncapped GPU cost')
if 'parity' in mode: result['scope']='Static parity only: native interpolation disabled at 35fps; 20fps swap estimates alias and are not performance evidence'
(s.root/'fps.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result))
