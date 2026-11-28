from pathlib import Path
import json,os,subprocess,sys,resource
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
O=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104/arms-argon-r2');R=O/'review';meta=json.loads((O/'CAPTURE-video.json').read_text());run=Path(meta['root']);frames=json.loads((run/'frames.json').read_text());start=next(r['frame'] for r in frames if r['tic']>=meta['first_tic'])/20
p=R/'argon-arms-current-score-20s.mp4';q=p.with_name(p.stem+'.stage.mp4');subprocess.run(['ffmpeg','-v','error','-y','-ss',str(start),'-i',str(run/'with-audio.mp4'),'-t','20','-c:v','libx264','-preset','fast','-threads','2','-crf','18','-pix_fmt','yuv420p','-c:a','aac','-movflags','+faststart',str(q)],check=True);os.replace(q,p)
r=subprocess.run([sys.executable,'-I','/home/echevarian/dev/shared/claude/tools/demo-gate/clip-music-check.py',str(p)],text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT);(R/'clip-music-check.txt').write_text(r.stdout);print(r.stdout);assert r.returncode==0
(R/'movie-probe.json').write_text(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(p)],text=True));print('Export PASS')
