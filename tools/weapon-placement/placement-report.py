"""Rendered centres in full-frame coordinates; Euclidean error in frame heights."""
from pathlib import Path
import sys,json,numpy as np,resource
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
from PIL import Image
from scipy.ndimage import label
O=Path(sys.argv[1]);s=json.loads((O/'SCREEN-MEASUREMENTS.json').read_text());rows=[]
for k in ['mace','model74','ergonomic','original']:
 ref='model74' if k=='ergonomic' else k;before={};after={};dist={}
 for part in ['weapon','L','R']:
  field='bbox_center' if part=='weapon' else 'centre';p=np.array(s['r2'][ref][part][field]);q=np.array(s['r3c'][k][part][field]);before[part]=p.tolist();after[part]=q.tolist();dist[part]=float(np.linalg.norm((q-p)*[1920/1080,1]))
 rows.append(dict(weapon=k,reference=ref,r2=before,r3c=after,error_fraction_of_frame_height=dist,pass_5percent=max(dist.values())<=.05));print(k,before,after,dist)
idroot=Path(json.loads((O/'ID-r3c.json').read_text())['root']);r=json.loads((O/'RECORD-fork.json').read_text());actual=Path(r['root'])/('ergonomic-room-only.png' if (Path(r['root'])/'ergonomic-room-only.png').exists() else 'ergonomic-held.png');a=np.array(Image.open(actual).convert('RGB'))/255;ids=np.array(Image.open(idroot/'ergonomic.png').convert('RGB'));mask=(ids[:,:,0]>100)&(ids[:,:,1]<20)&(ids[:,:,2]<20);lab,n=label(mask);counts=np.bincount(lab.ravel());counts[0]=0;mask=counts[lab]>20;lum=a@np.array([.2126,.7152,.0722]);linear=np.where(a<=.04045,a/12.92,((a+.055)/1.055)**2.4)@np.array([.2126,.7152,.0722]);fraction=float((lum[mask]>.15).mean());linear_fraction=float((linear[mask]>.15).mean());Image.fromarray((mask*255).astype('uint8')).save(O/'evidence/model3-weapon-mask.png');light=dict(image=str(actual),mask=str(O/'evidence/model3-weapon-mask.png'),weapon_pixels=int(mask.sum()),rec709_encoded_fraction_above_015=fraction,rec709_linear_fraction_above_015=linear_fraction,sector_light=192,lamp_mode=0 if actual.name=='ergonomic-room-only.png' else 1,unlit_or_fullbright=False,method='color-ID visibility mask from same mesh and camera; no video/global luminance or safety check');print('MODEL3',light)
r=dict(weapons=rows,definition='weapon bbox centre; visible hand pixel centroid; normalized to full1920x1080 frame, Euclidean distance normalized by1080',ergonomic_reference='Model74 framing: ergonomic did not exist in weapons r2',material_test=light,pass_placement=all(r['pass_5percent'] for r in rows),pass_material=fraction>=.6 and linear_fraction>=.6);(O/'PLACEMENT-AND-MATERIAL.json').write_text(json.dumps(r,indent=2));assert r['pass_placement'] and r['pass_material']
