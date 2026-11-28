"""Native same-tic difference masks beside Claude's supplied reference renders."""
from pathlib import Path
import json,resource,shutil
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
import numpy as np
from scipy.ndimage import label
from PIL import Image,ImageDraw
O=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104/arms-eye');C=Path('/home/echevarian/dev/shared/claude/builds/arms-eye-height-20261107/pick');R=O/'review';R.mkdir(exist_ok=True);(R/'stills').mkdir(exist_ok=True);(R/'masks').mkdir(exist_ok=True)
meta=json.loads((O/'CAPTURE-stills.json').read_text());P=Path(meta['root']);rows=[]
def clean(mask):
 labs,n=label(mask);counts=np.bincount(labs.ravel());keep=counts>=64;keep[0]=False;return keep[labs]
def metrics(mask):
 y,x=np.nonzero(mask);return dict(coverage=float(mask.mean()),cx=float((x.mean()+.5)/1920),cy=float((y.mean()+.5)/1080),top=float(y.min()/1080))
for i in range(0,len(meta['records']),3):
 rec=meta['records'][i:i+3];assert len({r['tic'] for r in rec})==1
 name=rec[0]['label'].removesuffix('-default');kind=name.split('-')[0]
 a=np.array(Image.open(P/(name+'-nohud.png')).convert('RGB'),dtype=np.int16);b=np.array(Image.open(P/(name+'-background.png')).convert('RGB'),dtype=np.int16);assert a.shape==b.shape==(1080,1920,3)
 mask=clean(np.max(abs(a-b),axis=2)>12);m=metrics(mask);tag='ready' if name.endswith('ready') else 'fire' if name.endswith('mid-fire') else 'pump';ref=C/f'{kind}-{tag}-dz3-p0-y16.png';specific=ref.exists()
 if not specific:ref=C/f'{kind}-ready-dz3-p0-y16.png'
 c=np.array(Image.open(ref).convert('RGB'),dtype=np.int16);bg=np.median(c[:400].reshape(-1,3),axis=0);cm=clean(np.max(abs(c-bg),axis=2)>5);gold=metrics(cm)
 row=dict(frame=name,tic=rec[0]['tic'],engine=m,reference=gold,reference_path=str(ref),reference_action_matches=specific,method='native noHUD minus same-tic empty, delta>12/255; reference solid-background distance>5/255; components>=64px; framing comparison, not lighting match');rows.append(row)
 for suffix in ['default','nohud']:shutil.copyfile(P/(name+'-'+suffix+'.png'),R/'stills'/(name+'-'+suffix+'.png'))
 Image.fromarray((mask*255).astype('uint8')).save(R/'masks'/(name+'.png'))
 sheet=Image.new('RGB',(1920,570),'#111111');d=ImageDraw.Draw(sheet)
 for j,(title,p) in enumerate([('Native '+name,P/(name+'-default.png')),('Claude '+ref.stem,ref)]):
  im=Image.open(p).convert('RGB');im.thumbnail((960,540));sheet.paste(im,(960*j,30));d.text((960*j+10,8),title,fill='white')
 sheet.save(R/(name+'-vs-claude.png'));print(name,m,'reference',gold,flush=True)
(O/'ENGINE-MEASURES.json').write_text(json.dumps(dict(rows=rows,mask_scope='weapon+arms silhouette; lighting-sensitive conservative native masks'),indent=2))
sheet=Image.new('RGB',(1920,720),'#111111');d=ImageDraw.Draw(sheet)
for i,k in enumerate(['model74','ergonomic','original']):
 for j,p in enumerate([P/(k+'-ready-default.png'),C/(k+'-ready-dz3-p0-y16.png')]):
  im=Image.open(p).convert('RGB');im.thumbnail((640,360));sheet.paste(im,(i*640,j*360))
sheet.save(R/'ready-native-vs-claude.png')
