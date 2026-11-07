from pathlib import Path
import json,subprocess,resource,os,re,shutil
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
from PIL import Image
O=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104/demo-v1-7-rc2');R=O/'review';D=O/'ocr';D.mkdir(exist_ok=True);a=json.loads((O/'CANDIDATE-LIVE.json').read_text());b=json.loads((O/'BASELINE-LIVE.json').read_text());P=Path(a['root']);B=Path(b['root'])
assert a['all_screen_osc_lines']==a['cold_start_screen_osc_lines']==0 and a['all_log_osc_lines_in_60s']>0 and a['debug_screen_warnings']>0
shutil.copyfile(P/'20s.png',R/'rc2-default.png');shutil.copyfile(B/'20s.png',R/'rc1-default.png');shutil.copyfile(P/'debug-2.png',R/'rc2-debug1.png')
import numpy as np,cv2

def font_mask(im):
 a=np.array(im.convert('RGB').crop((0,0,150,150)),dtype=np.int16)
 return ((a.min(2)>120)&((a.max(2)-a.min(2))<6)).astype('float32')
template=font_mask(Image.open(R/'rc1-default.png'))[26:44,:66]
control={}
for label,p in [('baseline',R/'rc1-default.png'),('debug1',R/'rc2-debug1.png')]:
 control[label]=float(cv2.matchTemplate(font_mask(Image.open(p)),template,cv2.TM_CCOEFF_NORMED).max())
 assert control[label]>.95,control
proc=subprocess.Popen(['ffmpeg','-v','error','-i',str(R/'rc2-live-score-60s.mp4'),'-an','-vf','crop=150:150:0:0','-pix_fmt','rgb24','-f','rawvideo','pipe:1'],stdout=subprocess.PIPE)
hits=[];frames=0;maximum=0.
while True:
 data=proc.stdout.read(150*150*3)
 if not data:break
 assert len(data)==150*150*3
 mask=font_mask(Image.frombytes('RGB',(150,150),data));score=float(cv2.matchTemplate(mask,template,cv2.TM_CCOEFF_NORMED).max());maximum=max(maximum,score)
 if score>.8:hits.append({'frame':frames,'score':score})
 frames+=1
assert proc.wait()==0 and frames>=1199
wire=[]
for line in (Path(a['live_root'])/'osc.jsonl').read_text().splitlines():
 r=json.loads(line)
 if r.get('address')=='/nr/status' and a['start']<=r['host']<=a['end']:wire.append(r['args'])
assert len(wire)>20
assert all(x[0]<=y[0] and x[1]<=y[1] for x,y in zip(wire,wire[1:]));assert wire[-1][0]>wire[0][0] and wire[-1][1]-wire[0][1]>=56
report=dict(screen_notifications_all_60s=0,cold_start_screen_notifications=0,log_lines_all_60s=a['all_log_osc_lines_in_60s'],rejection_malformed_log_lines=a['log_warnings'],debug1_screen_warnings=a['debug_screen_warnings'],video_frames_checked=frames,font_prefix_hits=hits,font_prefix_maximum_score=maximum,font_prefix_positive_control_scores=control,counter_status_samples=len(wire),counter_start=wire[0][:4],counter_end=wire[-1][:4],counter_monotonic=True,count_method='Full engine notification-output stream (-stdout) plus PrintString PRINT_LOG source proof; all delivered video frames checked for native NR_OSC prefix glyph template in default notification region. Positive controls are baseline/debug-on native stills. Generic OCR was unsuitable for this pixel font and is not used as evidence.')
(O/'SCREEN-LOG-PROOF.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2));assert not hits
probe=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(R/'rc2-live-score-60s.mp4')],text=True));v=next(s for s in probe['streams'] if s['codec_type']=='video');assert (v['width'],v['height'])==(1920,1080) and abs(float(probe['format']['duration'])-60)<.2;(R/'movie-probe.json').write_text(json.dumps(probe,indent=2))
