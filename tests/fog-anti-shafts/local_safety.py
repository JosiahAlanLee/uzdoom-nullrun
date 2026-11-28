#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Conservative local pulse audit. Normalized RGB luma, not a certification.

Every decoded frame is checked, with no cuts. 8x6 tiles supplement the existing
whole-frame metric. Any >=.10 step fails. Opposing >=.02 steps are counted in a
sliding second; more than four fails (>2 cycles/s). Saturated-red intensity is
checked independently, so equal-luma red transitions cannot disappear in Y.
Python and its ffmpeg child are limited to 8 GiB address space.
"""
import argparse,json,resource,subprocess
from pathlib import Path
import numpy as np
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,8*1024**3))

def metrics(values,fps):
    x=np.asarray(values);d=np.diff(x,axis=0)
    signs=np.where(abs(d)>=.02,np.sign(d),0)
    last=np.zeros(x.shape[1]);events=[]
    for row in signs:
        event=(row!=0)&(last!=0)&(row!=last)
        events.append(event)
        last=np.where(row!=0,row,last)
    ev=np.array(events,dtype=int)
    max_reversals=0
    for i in range(len(ev)):
        max_reversals=max(max_reversals,int(ev[max(0,i-int(np.ceil(fps))+1):i+1].sum(axis=0).max()))
    return dict(max_step=float(abs(d).max()),steps_ge_10_percent=int((abs(d)>=.1).sum()),
                max_opposing_transitions_per_second=max_reversals,
                pass_check=bool(abs(d).max()<.1 and max_reversals<=4))

def analyze(path):
    meta=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(path)]))
    v=next(s for s in meta['streams'] if s['codec_type']=='video')
    a,b=map(float,v['avg_frame_rate'].split('/'));fps=a/b
    proc=subprocess.Popen(['ffmpeg','-v','error','-threads','1','-filter_threads','1','-i',str(path),'-vf','scale=160:96','-f','rawvideo','-pix_fmt','rgb24','-'],stdout=subprocess.PIPE)
    tile=[];red=[];means=[]
    while True:
        raw=proc.stdout.read(160*96*3)
        if not raw:break
        assert len(raw)==160*96*3
        rgb=np.frombuffer(raw,np.uint8).reshape(96,160,3)/255.
        y=rgb@np.array([.2126,.7152,.0722]);means.append([y.mean()])
        tile.append(y.reshape(6,16,8,20).mean(axis=(1,3)).ravel())
        sat=np.where(rgb[:,:,0]/np.maximum(rgb.sum(axis=2),1e-6)>=.8,rgb[:,:,0],0.)
        red.append(sat.reshape(6,16,8,20).mean(axis=(1,3)).ravel())
    assert proc.wait()==0 and len(tile)>1
    report=dict(path=str(path),frames=len(tile),fps=fps,grid='8x6',excluded_frames=[],
                has_audio=any(s['codec_type']=='audio' for s in meta['streams']),
                global_luma=metrics(means,fps),tile_luma=metrics(tile,fps),tile_red=metrics(red,fps))
    report['pass']=all(report[k]['pass_check'] for k in ['global_luma','tile_luma','tile_red']) and report['has_audio']
    return report

def selftest():
    constant=np.full((120,48),.04);assert metrics(constant,30)['pass_check']
    local=constant.copy();local[:,9]=.04+(.8*(np.arange(120)%10<5))
    assert metrics(local.mean(axis=1,keepdims=True),30)['pass_check']
    assert not metrics(local,30)['pass_check']
    pulse=constant.copy();pulse[:,1]=.04+.03*(np.arange(120)%6<3)
    assert not metrics(pulse,30)['pass_check']
    print('PASS: steady, localized flash, and >2 Hz pulse controls')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('video',nargs='?');p.add_argument('output',nargs='?');p.add_argument('--selftest',action='store_true');args=p.parse_args()
    if args.selftest:selftest()
    else:
        r=analyze(Path(args.video));Path(args.output).write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r,indent=2));raise SystemExit(0 if r['pass'] else 1)
