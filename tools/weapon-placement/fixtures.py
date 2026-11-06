"""Rebuild review-only lab score routing and same-camera r2 reference meshes."""
from pathlib import Path
import sys,os,json,zipfile,resource
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
O=Path(sys.argv[1]);R=O.parent;writes=[]
def save(p,d):
 before=p.stat().st_nlink if p.exists() else 0;q=p.with_suffix('.stage')
 with zipfile.ZipFile(q,'w',zipfile.ZIP_DEFLATED) as z:
  for n,b in d.items():z.writestr(n,b)
 os.replace(q,p);writes.append(dict(file=str(p),old_nlink=before,new_nlink=p.stat().st_nlink))
with zipfile.ZipFile(R/'mace-r3b/swing-lab.pk3') as z:d={n:z.read(n) for n in z.namelist()}
s=d['ZSCRIPT'].decode();s=s.replace('Ready=true;p.GiveInventory','''Ready=true;let music=NRMusic.Get();if(music)music.Mode=1;String root=CVar.GetCVar("nr_music_root").GetString();bool score=S_ChangeMusic("file://"..root.."/native/loop-v3.wav",0,true,true);SetMusicVolume(.68);Console.Printf("R3C_LAB_SCORE native/loop-v3.wav ok=%d",score);p.GiveInventory''');d['ZSCRIPT']=s.encode();save(O/'swing-lab.pk3',d)
with zipfile.ZipFile(R/'weapons-r2/trial/magmace-lit.pk3') as z:
 md=z.read('MODELDEF').decode()
 for kind in ['mace','original','model74']:
  d['models/weaponlit/r2ref/'+kind+'.iqm']=z.read('models/weaponlit/'+kind+'.iqm');md=md.replace('Model 0 "'+kind+'.iqm"','Model 0 "r2ref/'+kind+'.iqm"')
 d['MODELDEF']=md.encode()
save(O/'reference-lab.pk3',d);(O/'FIXTURE-WRITES.json').write_text(json.dumps(writes,indent=2));print('Fixtures rebuilt; no shipped map/score change')
