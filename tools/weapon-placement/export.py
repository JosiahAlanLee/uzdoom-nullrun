"""Export native stills, explicit phase frames and requested15s clip; no safety run."""
from pathlib import Path
import sys,os,subprocess,json,re,shutil,resource
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
from PIL import Image,ImageDraw
O=Path(sys.argv[1]);V=O/'review';V.mkdir(exist_ok=True)
for mode in ['reference','fork','stock']:
 r=json.loads((O/('RECORD-'+mode+'.json')).read_text());R=Path(r['root'])
 for n in r['snapshots']:
  q=V/(mode+'-'+n+'.png');tmp=q.with_suffix('.stage.png');shutil.copy2(R/(n+'.png'),tmp);os.replace(tmp,q);assert Image.open(q).size==(1920,1080)
 if mode=='reference':continue
 text=(R/'log-proof.txt').read_text();frames=json.loads((R/'frames.json').read_text());start=next(i for i,f in enumerate(frames) if f['host']>=r['clip_start_host']);source=R/'with-audio.mp4';p=V/('mace-r3c-'+mode+'-15s.mp4');q=p.with_name(p.stem+'.stage.mp4');subprocess.run(['ffmpeg','-v','error','-y','-threads','1','-ss',str(start/35),'-i',str(source),'-t','15','-c:v','libx264','-threads','2','-preset','fast','-crf','18','-pix_fmt','yuv420p','-c:a','aac',str(q)],check=True);os.replace(q,p)
 first=int(re.search(r'MACE_R3 begin tic=(\d+)',text).group(1))
 phase=[]
 for n,dt in [('load',8),('launch',13),('contact',15),('follow-through',23)]:
  idx=next(i for i,f in enumerate(frames) if f['tic']>=first+dt);p=V/(mode+'-mace-'+n+'.png');q=p.with_name(p.stem+'.stage.png');subprocess.run(['ffmpeg','-v','error','-y','-threads','1','-i',str(source),'-vf',f'select=eq(n\\,{idx})','-frames:v','1',str(q)],check=True);os.replace(q,p);phase.append(dict(phase=n,tic=frames[idx]['tic'],attack_tic=dt,frame=idx))
 (O/('PHASES-'+mode+'.json')).write_text(json.dumps(phase,indent=2))
for kind in ['mace','original','model74','ergonomic']:
 ref='model74' if kind=='ergonomic' else kind;label='Model74 framing reference (ergonomic did not exist in r2)' if kind=='ergonomic' else 'Weapons r2 rig, same1920x1080 camera';left=Image.open(V/('reference-'+ref+('-ready.png' if ref=='mace' else '-held.png'))).convert('RGB');right=Image.open(V/('fork-'+kind+('-ready.png' if kind=='mace' else '-held.png'))).convert('RGB');canvas=Image.new('RGB',(3840,1110));canvas.paste(left,(0,30));canvas.paste(right,(1920,30));d=ImageDraw.Draw(canvas);d.text((12,8),label,fill='white');d.text((1932,8),'Mace r3c / native fork1920x1080',fill='white');canvas.save(V/(kind+'-r2-vs-r3c.jpg'),quality=94)
print('EXPORTED native HD stills, four mace phases,15s sound clips and reference comparisons')
