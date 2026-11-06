"""Atomic package replacement, including link-count evidence and explicit skins."""
from pathlib import Path
import sys,os,json,zipfile,io,re
from PIL import Image
O=Path(sys.argv[1]);T=O/'trial';p=T/'magmace-lit.pk3';links=p.stat().st_nlink
with zipfile.ZipFile(p) as z:d={n:z.read(n) for n in z.namelist()}
for k in ['mace','original','model74','ergonomic']:d['models/weaponlit/rigid/'+k+'.iqm']=(O/(k+'-grip.iqm')).read_bytes()
for name,rgb in [('steel',(170,181,194)),('brass',(204,163,91)),('rubber',(120,128,137))]:
 b=io.BytesIO();Image.new('RGB',(8,8),rgb).save(b,format='PNG');d['models/weaponlit/ergonomic/'+name+'-albedo.png']=b.getvalue()
# SurfaceSkin indices are tied to the exported IQM mesh order, not GLB material IDs.
s=d['MODELDEF'].decode();s=re.sub(r'Model LoopTransitErgo \{[^}]*\}', '''Model LoopTransitErgo {FORCECULLBACKFACES Path "models/weaponlit" Model 0 "rigid/ergonomic.iqm" SurfaceSkin 0 0 "hands/albedo.png" SurfaceSkin 0 1 "ergonomic/steel-albedo.png" SurfaceSkin 0 2 "ergonomic/brass-albedo.png" SurfaceSkin 0 3 "ergonomic/rubber-albedo.png" SurfaceSkin 0 4 "original/gun-albedo.png" Scale 8 -8 8 Offset 0 -35.2 -15.2 AngleOffset 90 ViewModelFOV 90 BaseFrame FrameIndex NV75 A 0 0}''',s);d['MODELDEF']=s.encode()
# Move muzzle/fixture mounts with the held assembly. Comparison mode retains
# the previous mount coordinates; all shot state timing and damage stay intact.
import numpy as np
from scipy.spatial.transform import Rotation
fits={r['weapon']:r for r in json.loads((O/'FIT.json').read_text())}
with zipfile.ZipFile(O.parent/'mace-r3b/trial/magmace-lit.pk3') as base:weapon=base.read('weapon.zs').decode()
for method in ['LitMuzzle','LitLamp']:
 pattern=r'Vector3 '+method+r'\(\)\{.*?\}'
 old=re.search(pattern,weapon).group(0);body=old[old.index('{')+1:-1];branches=[]
 vals=re.findall(r'\((-?[0-9.]+),(-?[0-9.]+),(-?[0-9.]+)\)',body)
 for kind,value in zip(['ergonomic','model74','original'],vals):
  row=fits[kind];rr=Rotation.from_rotvec(row['rotation']).as_matrix();pivot=np.array(row['pivot']);v=np.array([float(x) for x in value]);world=v*8+np.array([0,35.2,-15.2]);point=(rr@(world-pivot)+pivot+row['translation']-np.array([0,35.2,-15.2]))/8;literal='('+','.join('%.9f'%x for x in point)+')';cl={'ergonomic':'LoopTransitErgo','model74':'LoopTransit74','original':'LoopTransit'}[kind];branches.append("if(GetClassName()=='"+cl+"')return "+literal+';')
 new='Vector3 '+method+'(){if(CVar.GetCVar("nr_weapon_placement").GetBool()){'+''.join(branches)+'}'+body+'}'
 weapon=weapon.replace(old,new)
d['weapon.zs']=weapon.encode()
# An explicit comparison flag keeps the complete r3b placement available.
with zipfile.ZipFile(O.parent/'mace-r3b/trial/magmace-lit.pk3') as old:
 for k in ['mace','original','model74','ergonomic']:d['models/weaponlit/r3b/'+k+'.iqm']=old.read('models/weaponlit/rigid/'+k+'.iqm')
if b'nr_weapon_placement' not in d['CVARINFO']:d['CVARINFO']+=b'\nserver bool nr_weapon_placement = true;\n'
if b'placement-r3c.zs' not in d['ZSCRIPT']:d['ZSCRIPT']+=b'\n#include "placement-r3c.zs"\n'
d['placement-r3c.zs']=b'''class NRWeaponPlacement:EventHandler {
 Array<Actor> Legacy;
 override void WorldTick(){let p=players[0].mo;if(!p||!p.player.ReadyWeapon)return;let a=p.player.ReadyWeapon;bool now=CVar.GetCVar("nr_weapon_placement").GetBool();bool rigid=CVar.GetCVar("nr_rigid_skeletons").GetBool()||a.GetClassName()=='LoopTransitErgo';if(!rigid)return;int at=Legacy.Find(a);bool was=at<Legacy.Size();if((now&&!was)||(!now&&was))return;String file="";if(a.GetClassName()=='LoopMagMace')file="mace.iqm";else if(a.GetClassName()=='LoopTransit')file="original.iqm";else if(a.GetClassName()=='LoopTransit74')file="model74.iqm";else if(a.GetClassName()=='LoopTransitErgo')file="ergonomic.iqm";if(file=="")return;String path=now?"models/weaponlit/rigid":"models/weaponlit/r3b";a.A_ChangeModel('',modelpath:path,model:file,animationpath:path,animation:file);a.SetAnimation('HOLD',flags:SAF_LOOP);if(now)Legacy.Delete(at);else Legacy.Push(a);Console.PrintfEx(PRINT_LOG|PRINT_NONOTIFY,"R3C_PLACEMENT class=%s fixed=%d",a.GetClassName(),now);}
}
'''
if b'"NRWeaponPlacement"' not in d['MAPINFO']:d['MAPINFO']=d['MAPINFO'].replace(b'"NRRigidSkeletons"',b'"NRRigidSkeletons", "NRWeaponPlacement"')
d['MACE-R3C.txt']=b'Visible rigid weapon placement, shoulders unchanged, upper/forearm 18/12.9599966u unchanged. Ergonomic skins: calibrated flat steel/brass/neoprene albedo with original normal/specular maps, sector/lamp lighting; no unlit/emissive flag. Old model and sprite routes retained.\n'
q=p.with_name(p.name+'.r3c-stage')
with zipfile.ZipFile(q,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
 for n,b in d.items():z.writestr(n,b)
os.replace(q,p);(O/'PACKAGE-REPLACEMENT.json').write_text(json.dumps(dict(path=str(p),previous_link_count=links,new_link_count=p.stat().st_nlink),indent=2));print('PACKAGE',links,'->',p.stat().st_nlink)
