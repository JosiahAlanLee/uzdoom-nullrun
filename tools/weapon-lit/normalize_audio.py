from pathlib import Path
import subprocess,json,re,resource,os,sys
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,8*1024**3));O=Path(__file__).resolve().parent;sys.path.insert(0,str(O));from safe_artifacts import atomic_text
src=Path('/home/echevarian/dev/shared/claude/inputs/argon-web-weapons-r2-20261105/unpacked-transit_15_wavs_48khz/sounds/transit');out=O/'normalized-sounds';out.mkdir(exist_ok=True);rows=[]
for p in sorted(src.glob('*.wav')):
 r=subprocess.run(['ffmpeg','-hide_banner','-nostats','-i',str(p),'-af','loudnorm=I=-25.4:TP=-4:LRA=7:print_format=json','-f','null','-'],capture_output=True,text=True,check=True);a=json.loads(r.stderr[r.stderr.rfind('{'):]);dest=out/p.name;tmp=out/(p.stem+'.stage.wav')
 opts=f"loudnorm=I=-25.4:TP=-4:LRA=7:measured_I={a['input_i']}:measured_TP={a['input_tp']}:measured_LRA={a['input_lra']}:measured_thresh={a['input_thresh']}:offset={a['target_offset']}:linear=true:print_format=json"
 r=subprocess.run(['ffmpeg','-hide_banner','-nostats','-y','-i',str(p),'-af',opts,'-ar','48000','-c:a','pcm_s16le',str(tmp)],capture_output=True,text=True,check=True);b=json.loads(r.stderr[r.stderr.rfind('{'):]);os.replace(tmp,dest);rows.append(dict(file=p.name,input=a,output=b));print(p.name,b['output_i'],b['output_tp'],flush=True)
assert len(rows)==15;atomic_text(O/'AUDIO-NORMALIZATION.json',json.dumps(rows,indent=2))
