"""Export native review evidence only; do not substitute studio pictures."""
from pathlib import Path
import json,os,resource,shutil,subprocess,sys
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
from PIL import Image,ImageDraw
O=Path(sys.argv[1]);R=O/'review';R.mkdir(exist_ok=True);pmeta=json.loads((O/'CAPTURE-probe.json').read_text());P=Path(pmeta['root']);names=['mace','model74','ergonomic','original','hook','sprite'];sheet=Image.new('RGB',(1920,800),'#181818');draw=ImageDraw.Draw(sheet)
for i,n in enumerate(names):
 src=P/(n+'-ready.png');p=Image.open(src).convert('RGB');assert p.size==(1920,1080);shutil.copyfile(src,R/('fork-'+n+'-ready.png'));x=i%3*640;y=i//3*400;draw.text((x+10,y+10),n+(' / inherited 2D' if i>3 else ' / v3 segment scales'),fill='white');p.thumbnail((640,360));sheet.paste(p,(x,y+35))
sheet.save(R/'ready-contact-sheet.png');(R/'models').mkdir(exist_ok=True)
for n in names[:4]:shutil.copyfile(O/'r5b'/(n+'-grip.iqm'),R/'models'/(n+'-grip.iqm'))
meta=json.loads((O/'CAPTURE-video.json').read_text());run=Path(meta['root']);frames=json.loads((run/'frames.json').read_text());first=next(r['frame'] for r in frames if r['tic']>=meta['first_tic']);cap=json.loads((run/'capture.json').read_text());start=first/cap['fps'];movie=R/'arms-r5b-current-score-20s.mp4';stage=movie.with_name(movie.stem+'.stage.mp4')
subprocess.run(['ffmpeg','-v','error','-y','-ss',str(start),'-i',str(run/'with-audio.mp4'),'-t','20','-c:v','libx264','-preset','fast','-threads','2','-crf','18','-pix_fmt','yuv420p','-c:a','aac','-movflags','+faststart',str(stage)],check=True);os.replace(stage,movie)
gate=subprocess.run([sys.executable,'-I','/home/echevarian/dev/shared/claude/tools/demo-gate/clip-music-check.py',str(movie)],text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT);(R/'clip-music-check.txt').write_text(gate.stdout);print(gate.stdout);assert gate.returncode==0
(R/'movie-probe.json').write_text(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(movie)],text=True));(R/'PROVENANCE.json').write_text(json.dumps(dict(probe=str(P),video=str(run),diagnostic_map=61,music='unchanged current merged field61; private map route only',mac_render=False,combined_iqms='final packed HOLD models for Claude template'),indent=2));print('REVIEW EXPORTED',flush=True)
