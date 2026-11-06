"""Replace detached overlays atomically; preserve source packages and legacy routes."""
import os,sys,json,zipfile,shutil,hashlib,re
from pathlib import Path
from PIL import Image
O=Path(sys.argv[1]);T=O/'trial';B=O.parent/'mace-r3/trial';changes=[]
def replace(p,data):
 links=p.stat().st_nlink if p.exists() else 0;p.parent.mkdir(parents=True,exist_ok=True);tmp=p.with_name(p.name+'.r3b-stage');tmp.write_bytes(data);os.replace(tmp,p);changes.append(dict(path=str(p.relative_to(T)),previous_links=links,sha256=hashlib.sha256(data).hexdigest()))
def rewrite(p,fn):
 with zipfile.ZipFile(p) as z:d={n:z.read(n) for n in z.namelist()}
 fn(d);tmp=p.with_name(p.name+'.r3b-stage')
 with zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
  for n,b in d.items():z.writestr(n,b)
 links=p.stat().st_nlink;os.replace(tmp,p);changes.append(dict(path=p.name,previous_links=links,sha256=hashlib.file_digest(p.open('rb'),'sha256').hexdigest()))
def weapon_changes(s):
 s=s.replace('LCLIP tic=%d pose=%s','LCLIP tic=%d class=%s pose=%s').replace('level.time,pose,MinDepth','level.time,GetClassName(),pose,MinDepth')
 # Ergonomic muzzle and sight mounts derive from the supplied authoring sockets.
 fit=next(x for x in json.loads((O/'RIG-FIT.json').read_text()) if x['weapon']=='ergonomic')
 for method,socket in [('LitMuzzle','Att_Muzzle'),('LitLamp','Att_Sight')]:
  point=fit['held_sockets'][socket];point=[point[0]/8,(point[1]-35.2)/8,(point[2]+15.2)/8]
  literal='('+','.join('%.9f'%v for v in point)+')'
  s=s.replace('Vector3 '+method+'(){return',"Vector3 "+method+"(){if(GetClassName()=='LoopTransitErgo')return "+literal+";return")
 s=s.replace("SetNamedBoneRotation('VM_root',Quat.FromAngles(VMYaw,0,-VMPitch)*Quat.AxisAngle((0,1,0),VMRoll),SB_ADD,1);","if(NRRigidSkeletons.Enabled(self))ClearNamedBoneRotation('VM_root');else SetNamedBoneRotation('VM_root',Quat.FromAngles(VMYaw,0,-VMPitch)*Quat.AxisAngle((0,1,0),VMRoll),SB_ADD,1);").replace("SetNamedBoneTranslation('VM_root',(Position,-Recoil+SafeForward,ModelZ),SB_ADD,1);","if(NRRigidSkeletons.Enabled(self))ClearNamedBoneTranslation('VM_root');else SetNamedBoneTranslation('VM_root',(Position,-Recoil+SafeForward,ModelZ),SB_ADD,1);");s=s.replace("SetNamedBoneScaling('VM_root',(DepthScale,DepthScale,DepthScale),SB_REPLACE,0);",'''if(NRRigidSkeletons.Enabled(self)){
   SetNamedBoneScaling('VM_root',(1,1,1),SB_REPLACE,0);
   double fold=1-DepthScale;SetNamedBoneRotation('NR_WallTuck',Quat.FromAngles(VMYaw,0,-VMPitch)*Quat.AxisAngle((0,1,0),VMRoll)*Quat.AxisAngle((1,0,0),45*fold),SB_ADD,1);SetNamedBoneTranslation('NR_WallTuck',(Position,-Recoil+SafeForward-2.5*fold,ModelZ-2*fold),SB_ADD,1);
  }else{SetNamedBoneScaling('VM_root',(DepthScale,DepthScale,DepthScale),SB_REPLACE,0);ClearNamedBoneRotation('NR_WallTuck');ClearNamedBoneTranslation('NR_WallTuck');}''')
 old="SetNamedBoneTranslation('L_forearm',(0,push,Work*LoopWeaponFeel.C('work_effort_u')),SB_ADD,1);SetNamedBoneRotation('L_forearm',Quat.FromAngles(0,0,Work*LoopWeaponFeel.C('work_roll_deg')),SB_ADD,1);"
 new="if(NRRigidSkeletons.Enabled(self)){ClearNamedBoneTranslation('L_forearm');SetNamedBoneRotation('L_shoulder',Quat.AxisAngle((1,0,0),push*8/18*57.2958),SB_ADD,1);}else{"+old+"}"
 if 'double GunDip' in s:
  s=s.replace("SetNamedBoneTranslation('Transit_body',(0,0,GunDip),SB_ADD,1);","SetNamedBoneTranslation('Transit_body',(0,0,GunDip),SB_ADD,1);if(NRRigidSkeletons.Enabled(self))SetNamedBoneScaling('NR_GripFreeR',handsOnly||GunDip<-.01?(1,1,1):(0,0,0),SB_REPLACE,1);")
 assert old in s;s=s.replace(old,new).replace("}else{ClearNamedBoneTranslation('L_forearm');", "}else{ClearNamedBoneRotation('L_shoulder');ClearNamedBoneTranslation('L_forearm');");s=s.replace('NRRigidSkeletons.Enabled(self)',"(CVar.GetCVar('nr_rigid_skeletons').GetBool()||GetClassName()=='LoopTransitErgo')");return s

def overlay(d):
 with zipfile.ZipFile(B/'magmace-lit.pk3') as z:d.clear();d.update({n:z.read(n) for n in z.namelist()})
 for kind in ['mace','original','model74','ergonomic']:d['models/weaponlit/rigid/'+kind+'.iqm']=(O/(kind+'-grip.iqm')).read_bytes()
 s=d['MODELDEF'].decode()
 for kind in ['mace','original','model74']:s=s.replace('Model 0 "'+kind+'.iqm"','Model 0 "rigid/'+kind+'.iqm"')
 s+='\nModel LoopTransitErgo {FORCECULLBACKFACES Path "models/weaponlit" Model 0 "rigid/ergonomic.iqm" SurfaceSkin 0 0 "hands/albedo.png" SurfaceSkin 0 1 "ergonomic/steel-albedo.png" SurfaceSkin 0 2 "ergonomic/brass-albedo.png" SurfaceSkin 0 3 "ergonomic/rubber-albedo.png" SurfaceSkin 0 4 "original/gun-albedo.png" Scale 8 -8 8 Offset 0 -35.2 -15.2 AngleOffset 90 ViewModelFOV 90 BaseFrame FrameIndex NV75 A 0 0}\n';d['MODELDEF']=s.encode()
 d['sprites/NV75A0.png']=d['sprites/NV74A0.png']
 for name,rgb,metal,rough in [('steel',(.22,.24,.26),.78,.42),('brass',(.64,.48,.24),.85,.36),('rubber',(.12,.13,.14),.08,.78)]:
  import io
  for suffix,color in [('albedo',tuple(round(x*255) for x in rgb)),('normal',(128,128,255)),('specular',tuple(round(255*((1-metal)*.04+metal*x)*(1-rough)) for x in rgb))]:
   buf=io.BytesIO();Image.new('RGB',(8,8),color).save(buf,format='PNG');d['models/weaponlit/ergonomic/'+name+'-'+suffix+'.png']=buf.getvalue()
  d['GLDEFS']+=('\nMaterial Texture "models/weaponlit/ergonomic/'+name+'-albedo.png" { Normal "models/weaponlit/ergonomic/'+name+'-normal.png" Specular "models/weaponlit/ergonomic/'+name+'-specular.png" SpecularLevel '+str((1-rough)*8)+' Glossiness '+str((1-rough)*32)+' }\n').encode()
 s=d['CVARINFO'].decode().replace('nr_transit_model=1','nr_transit_model=2');s+='\nserver bool nr_rigid_skeletons = true;\n';d['CVARINFO']=s.encode()
 s=d['weapon-variants.zs'].decode();base=s[:s.index('\nclass LoopMagMaceSprite')];ergo=('class LoopTransitErgo:LoopTransit74 {\n'+base[base.index(' States {'):]).replace('NV74','NV75')
 # Inspect animates the weapon on its socket; it does not interrupt service/fire.
 ergo=ergo.replace('Inspect:\n Fidget1:',"Inspect:NV75 A 0 {let w=player.ReadyWeapon;if(w)w.SetAnimation('INSPECT',interpolateTics:2);}\n NV75 A 28;NV75 A 0 {let w=player.ReadyWeapon;if(w)w.SetAnimation('HOLD',interpolateTics:3,flags:SAF_LOOP);}\n Goto Ready;\n Fidget1:")
 ergo_input="""
 override void NetworkProcess(ConsoleEvent e){if(e.Name!='nr_weapon_inspect')return;let p=LoopPlayer(players[e.Player].mo);let w=LoopTransitErgo(players[e.Player].ReadyWeapon);if(!p||!w||p.ActionLocked()||!w.CanFire()||w.ServiceUntil>0||w.ViewPose!='HOLD')return;if(level.time-w.CycleAt<max(1,int(LoopWeaponFeel.C('fire_cycle_tics'))))return;p.player.SetPSprite(PSP_WEAPON,w.FindState('Inspect'));Console.PrintfEx(PRINT_LOG|PRINT_NONOTIFY,"NR_WEAPON_INSPECT tic=%d class=%s",level.time,w.GetClassName());}
"""
 s=base+'\n'+ergo+s[len(base):];s=s.replace('class NRWeaponVariants:EventHandler {','class NRWeaponVariants:EventHandler {\n static Name TransitName(){int v=CVar.GetCVar("nr_transit_model").GetInt();return v==2?\'LoopTransit74\':v==3?\'LoopTransitErgo\':\'LoopTransit\';}')
 s=s.replace('bool model74=CVar.GetCVar("nr_transit_model").GetInt()==2;Name wanted=model74?\'LoopTransit74\':\'LoopTransit\';','Name wanted=TransitName();');s=s.replace('class NRWeaponVariants:EventHandler {','class NRWeaponVariants:EventHandler {'+ergo_input);d['weapon-variants.zs']=s.encode()
 d['KEYCONF']+=b'\naddslotdefault 2 LoopTransit74\naddslotdefault 2 LoopTransitErgo\nalias nr_weapon_inspect \"netevent nr_weapon_inspect\"\naddkeysection \"Null Run weapons\" NRWeaponKeys\naddmenukey \"Inspect ergonomic Transit\" nr_weapon_inspect\ndefaultbind i nr_weapon_inspect\n'
 # New skinning is default. Preserve all r3 model files and offer old weights/animations explicitly.
 d['ZSCRIPT']+=b'\n#include "rigid-skeletons.zs"\n'
 d['rigid-skeletons.zs']=b'''class NRRigidSkeletons:EventHandler {
 static bool Enabled(Actor a){return CVar.GetCVar("nr_rigid_skeletons").GetBool()||a is 'LoopTransitErgo';}
 Array<Actor> LegacySeen;
 bool Initialized,Previous;
 override void WorldTick(){bool now=CVar.GetCVar("nr_rigid_skeletons").GetBool();
  if(!Initialized||now!=Previous){let it=ThinkerIterator.Create('Actor');Actor a;while(a=Actor(it.Next())){
   String file="",fixedPath="models/weaponlit/rigid",oldPath="models/weaponlit";
   if(a.GetClassName()=='LoopMagMace')file="mace.iqm";else if(a.GetClassName()=='LoopTransit')file="original.iqm";else if(a.GetClassName()=='LoopTransit74')file="model74.iqm";
   if(file!=""&&!now){a.A_ChangeModel('',modelpath:oldPath,model:file,animationpath:oldPath,animation:file);a.SetAnimation('HOLD',flags:SAF_LOOP);}
   else if(file!=""&&Initialized&&now){a.A_ChangeModel('',modelpath:fixedPath,model:file,animationpath:fixedPath,animation:file);a.SetAnimation('HOLD',flags:SAF_LOOP);}
  }LegacySeen.Clear();Initialized=true;Previous=now;}
  // Inventory actors may be spawned after map initialization. Apply comparison
  // models once when they first become ready, without resetting every tic.
  if(!now)for(int i=0;i<MAXPLAYERS;i++)if(playeringame[i]&&players[i].ReadyWeapon){let a=players[i].ReadyWeapon;if(LegacySeen.Find(a)<LegacySeen.Size())continue;LegacySeen.Push(a);String file="";if(a.GetClassName()=='LoopMagMace')file="mace.iqm";else if(a.GetClassName()=='LoopTransit')file="original.iqm";else if(a.GetClassName()=='LoopTransit74')file="model74.iqm";if(file!=""){a.A_ChangeModel('',modelpath:"models/weaponlit",model:file,animationpath:"models/weaponlit",animation:file);a.SetAnimation('HOLD',flags:SAF_LOOP);}}
 }
}
'''
 mi=d['MAPINFO'].decode();mi=mi.replace('"NRAnchoredArms"','"NRAnchoredArms", "NRRigidSkeletons"');d['MAPINFO']=mi.encode()
 # New 140Hz source keys preserve the old 35Hz phase clock.
 s=d['magmace.zs'].decode();s=s.replace('startFrame:repeat?3:1','startFrame:repeat?(CVar.GetCVar("nr_rigid_skeletons").GetBool()?12:3):(CVar.GetCVar("nr_rigid_skeletons").GetBool()?4:1)');d['magmace.zs']=s.encode()
 paths={'armature':['models/loop/armature/armature-v3-4.iqm','models/armature/armature-v3-4.iqm'],'visitor':['models/mobs/visitor/visitor.iqm'],'occluder':['models/loop/occluder/occluder-v2.iqm','models/occluder/occluder.iqm']}
 orders=json.loads((T/'load-order.json').read_text())
 for kind,pp in paths.items():
  for path in pp:
   old=None
   for pkg in orders['fork']:
    with zipfile.ZipFile(B/pkg) as z:
     if path in z.namelist():old=z.read(path)
   if old is not None:d['models/rigid-legacy/'+path]=old;d[path]=(O/(kind+'-grip.iqm')).read_bytes()
 d['mace-r3-arms.zs']=d['mace-r3-arms.zs'].replace(b"w.SetNamedBoneScaling('NR_SleeveL'",b"w.SetNamedBoneScaling('NR_BodyL',s,SB_REPLACE,0);w.SetNamedBoneScaling('NR_BodyR',s,SB_REPLACE,0);w.SetNamedBoneScaling('NR_SleeveL'")
 d['weapon.zs']=weapon_changes(d['weapon.zs'].decode()).encode()
 d['MACE-R3B-CREDITS.txt']=b'Ergonomic original Transit: Argon, supplied by Claude, GPL-3. Rigid-chain retarget, grip constraints and sleeves: Codex. Original v3 rig and all source skins/actions retained.\n'
rewrite(T/'magmace-lit.pk3',overlay)
def loop(d):
 with zipfile.ZipFile(B/'loop-logic-v3.pk3') as z:d.clear();d.update({n:z.read(n) for n in z.namelist()})
 d['weapon.zs']=weapon_changes(d['weapon.zs'].decode()).encode()
rewrite(T/'loop-logic-v3.pk3',loop)
# Start with the selected gun rather than swapping a visible old model after spawn.
for p in T.glob('*.pk3'):
 if p.name.startswith('game-') or p.name in ['magmace-lit.pk3']:continue
 with zipfile.ZipFile(p) as z:names=[n for n in z.namelist() if n.endswith('.zs') and b"'LoopTransit'" in z.read(n) and (b'GiveInventory' in z.read(n) or b'FindInventory' in z.read(n))]
 if not names:continue
 def grants(d):
  for n in names:
   s=d[n].decode().replace('NRWeaponVariants.TransitName()',"(CVar.GetCVar('nr_transit_model').GetInt()==2?'LoopTransit74':CVar.GetCVar('nr_transit_model').GetInt()==3?'LoopTransitErgo':'LoopTransit')");s=re.sub(r"(GiveInventory|FindInventory)\('LoopTransit'",r"\1((CVar.GetCVar('nr_transit_model').GetInt()==2?'LoopTransit74':CVar.GetCVar('nr_transit_model').GetInt()==3?'LoopTransitErgo':'LoopTransit')",s);d[n]=s.encode()
 rewrite(p,grants)
for p in list(T.glob('*.ini')):
 s=p.read_text();n=re.sub(r'(?m)^nr_transit_model=1$','nr_transit_model=2',s)
 if s!=n:replace(p,n.encode())
for dest,src in [(T/'fork-runtime/uzdoom',O/'build/uzdoom'),(T/'runtime-binary/uzdoom',O/'stock-build/uzdoom')]:
 tmp=dest.with_name(dest.name+'.r3b-stage');shutil.copy2(src,tmp);os.chmod(tmp,0o755)
 import subprocess
 subprocess.run(['/home/echevarian/dev/shared/codex/e1-flatuv-20261103/patch-tools/bin/patchelf','--set-rpath','$ORIGIN/lib' if 'fork-runtime' in str(dest) else '$ORIGIN/../stock-lib',str(tmp)],check=True);links=dest.stat().st_nlink;os.replace(tmp,dest);changes.append(dict(path=str(dest.relative_to(T)),previous_links=links))
# Match the compiler's runtime without bundling audio/Pulse libraries.
for name in ['libstdc++.so.6','libgcc_s.so.1','libvpx.so.12']:
 src=T/'fork-runtime/lib'/name;dest=T/'stock-lib'/name
 if src.exists():replace(dest,src.read_bytes())
(O/'PACKAGE-WRITES.json').write_text(json.dumps(changes,indent=2))
print('packaged',len(changes),'atomic replacements')
