from pathlib import Path
import sys,json,resource,os,shutil,subprocess
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
import numpy as np
from PIL import Image,ImageDraw
O=Path(sys.argv[1]);views=json.loads((O/'views.json').read_text());allrows=[]
for state in ['before','after']:
 meta=json.loads((O/('RECORD-'+state+'.json')).read_text());root=Path(meta['root']);frames=json.loads((root/'frames.json').read_text());first=next(i for i,r in enumerate(frames) if r['tic']>=meta['clip_start_tic']);dest=O/'review'/f'shells-zfight-{state}-30s.mp4';tmp=dest.with_name(dest.stem+'.stage.mp4');
 if state!='before' or not dest.exists():
  subprocess.run(['ffmpeg','-v','error','-y','-threads','1','-ss',str(first/35),'-i',str(root/'with-audio.mp4'),'-t','30','-c:v','libx264','-threads','2','-preset','fast','-crf','18','-pix_fmt','yuv420p','-c:a','aac',str(tmp)],check=True);os.replace(tmp,dest)
 rows=[]
 for row in meta['pairs']:
  stage=row['room'];room=views[stage]['room'];template=views[stage]['template'];a=np.array(Image.open(root/f'room-{stage}-a.png').convert('RGB'));b=np.array(Image.open(root/f'room-{stage}-b.png').convert('RGB'));masks=[]
  for end in ['a','b']:
   maskroot=Path(json.loads((O/('MASK-'+state+'.json')).read_text())['root']);mask=np.array(Image.open(maskroot/f'mask-{stage}-{end}.png').convert('RGB'));masks.append((mask[:,:,0]>80)&(mask[:,:,2]>80)&(mask[:,:,1]<40)&(np.minimum(mask[:,:,0],mask[:,:,2])>.7*np.maximum(mask[:,:,0],mask[:,:,2])))
   src=root/f'room-{stage}-{end}.png';dst=O/'review'/f'{state}-room-{room}-{end}.png';q=dst.with_suffix('.stage.png');shutil.copy2(src,q);os.replace(q,dst)
  mask=masks[0]&masks[1];assert mask.sum()>1000,(state,room,int(mask.sum()));diff=abs(a.astype(np.int16)-b.astype(np.int16)).max(2)>63.75;changed=mask&diff;fraction=float(changed.sum()/mask.sum());assert row['b']['tic']==row['a']['tic']+1 and .01<row['camera_delta_u']<1
  heat=a.copy();heat[mask]=heat[mask]//3;heat[changed]=[255,50,0];Image.fromarray(heat).save(O/'review'/f'{state}-room-{room}-difference.png');Image.fromarray((mask*255).astype('uint8')).save(O/'evidence'/f'{state}-room-{room}-mask.png');result=dict(room=room,template=template,stage=stage,frame_tics=[row['a']['tic'],row['b']['tic']],camera_delta_u=row['camera_delta_u'],shell_pixels=int(mask.sum()),changed_pixels=int(changed.sum()),fraction=fraction);rows.append(result);print(state,result,flush=True)
 allrows.append(dict(state=state,rooms=rows,package_sha256=json.loads((root/'build.sha256.json').read_text())['shells.pk3']))
(O/'FLICKER.json').write_text(json.dumps(dict(definition='fraction of visible static shell pixels in both frames, max absolute RGB channel change>25percent fullscale; consecutive native game tics, camera displacement<1u; no image registration or temporal smoothing',captures=allrows),indent=2))
print('EXPORTED two30s native1080p sound clips, six room pairs per state, native surface masks and difference heatmaps')
