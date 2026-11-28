#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Audit full source captures and build labeled 10 FPS comparison packs."""
import json
from pathlib import Path
import resource
import shutil
import subprocess
import sys

resource.setrlimit(resource.RLIMIT_AS, (8*1024**3, 8*1024**3))
root=Path(sys.argv[1]).resolve()
repo=Path(__file__).resolve().parents[2]
pairs=[('lab','lab-variant-off','lab-variant-on'),('approach','loop-perf-off','loop-final-perf-on'),('topple','loop-variant-topple-off','loop-final-topple-on')]
modes=sorted({m for _,a,b in pairs for m in [a,b]}|{'lab-exact-parity-off','lab-exact-parity-baseline-off','stock-off','stock-topple-off','loop-variant-on'})
results={}
for mode in modes:
    source=root/'runs'/mode/'with-audio.mp4'
    results[mode]={'fps':json.loads((source.parent/'fps.json').read_text())}
    for label,script in [('global','tests/fog-v2/video_safety.py'),('local','tests/fog-anti-shafts/local_safety.py')]:
        report=root/(mode+'-'+label+'-safety.json')
        with (root/(mode+'-'+label+'-safety.log')).open('w') as log:
            run=subprocess.run([sys.executable,str(repo/script),str(source),str(report)],stdout=log,stderr=subprocess.STDOUT)
        results[mode][label]=json.loads(report.read_text()) if report.exists() else {'pass':False,'error':'No report'}
        results[mode][label]['exit_code']=run.returncode
out=root/'review-10fps'
out.mkdir(exist_ok=True)
index=['# Model shadows: 10 FPS review','',
       'Each A/B is aligned by capture elapsed time, not exact simulation tics. Left: circle fallback / mesh feature OFF. Right: mesh depth + contact ON. Audio is the unmodified left source track. These reduced-rate review videos and sheets are not the safety evidence; the full 20 FPS sources were audited without frame exclusions.','']
for name,off,on in pairs:
    left=root/'runs'/off/'with-audio.mp4'
    right=root/'runs'/on/'with-audio.mp4'
    video=out/(name+'-AB-10fps.mp4')
    graph="[0:v]fps=10,scale=640:400,drawtext=text='OFF - circles':x=12:y=12:fontcolor=white:box=1:boxcolor=black[a];[1:v]fps=10,scale=640:400,drawtext=text='ON - IQM depth':x=12:y=12:fontcolor=white:box=1:boxcolor=black[b];[a][b]hstack=inputs=2[v]"
    subprocess.run(['ffmpeg','-v','error','-y','-threads','1','-filter_complex_threads','1','-i',str(left),'-i',str(right),'-filter_complex',graph,'-map','[v]','-map','0:a?','-c:v','libx264','-threads','2','-preset','fast','-crf','18','-c:a','copy','-shortest',str(video)],check=True)
    sheets=out/name;sheets.mkdir(exist_ok=True)
    for old in sheets.glob('sheet-*.png'): old.unlink()
    subprocess.run(['ffmpeg','-v','error','-y','-threads','1','-filter_threads','1','-i',str(video),'-vf','scale=640:200,tile=5x4','-threads','1',str(sheets/'sheet-%03d.png')],check=True)
    index += [f'## {name}', '', f'[A/B video]({video.name})', '', f'Sources: `runs/{off}/with-audio.mp4`, `runs/{on}/with-audio.mp4`.', '', 'Sheets cover two seconds each, left-to-right then top-to-bottom:', '']
    index += [f'- [{p.name}]({name}/{p.name})' for p in sorted(sheets.glob('sheet-*.png'))]
    index += ['']
(out/'INDEX.md').write_text('\n'.join(index)+'\n')
(root/'ACCEPTANCE.json').write_text(json.dumps(results,indent=2)+'\n')
failed=[mode for mode,r in results.items() if not all(r[label].get('pass') for label in ['global','local'])]
print(json.dumps({'audited':len(modes),'failed':failed,'review':str(out/'INDEX.md')}))
sys.exit(bool(failed))
