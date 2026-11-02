#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Adapted from the local Omission video_safety.py, preserving its measurement.
from pathlib import Path
import subprocess,json,sys
import numpy as np
video=Path(sys.argv[1]);output=Path(sys.argv[2])
p=subprocess.Popen(['ffmpeg','-v','error','-i',str(video),'-vf','scale=160:90','-f','rawvideo','-pix_fmt','rgb24','pipe:1'],stdout=subprocess.PIPE)
means=[]
while True:
 raw=p.stdout.read(160*90*3)
 if not raw:break
 assert len(raw)==160*90*3
 a=np.frombuffer(raw,np.uint8).reshape(90,160,3)
 means.append(float((a*[.2126,.7152,.0722]).sum(-1).mean()/255.))
assert p.wait()==0
assert len(means)>=450
steps=np.abs(np.diff(means))
report={'frames':len(means),'cuts':[],'scope':'Unmodified native 15-second default-settings fixture capture, including real view motion. Whole-frame mean-luma absolute step/full-white; no exclusions, fades or pixel edits. This does not certify arbitrary gameplay or replace fog-layer safety tests.','max_global_luminance_step':float(steps.max()),'over_10_percent':int((steps>.1).sum()),'p99':float(np.quantile(steps,.99)),'pass':bool(np.max(steps)<=.1)}
output.write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
assert report['pass']
