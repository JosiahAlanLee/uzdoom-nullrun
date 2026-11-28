"""Replace arm/weapon models and HUD feel only; keep creatures and score bytes."""
from pathlib import Path
import os,sys,json,zipfile,re,shutil,resource
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3));O=Path(sys.argv[1]);T=O/'trial';B=O.parent/'demo-v1-6-rc2/trial';changes=[]
with zipfile.ZipFile(B/'magmace-lit.pk3') as z:d={n:z.read(n) for n in z.namelist()}
for kind in ['mace','original','model74','ergonomic']:
 data=(O/(kind+'-grip.iqm')).read_bytes()
 for path in [f'models/weaponlit/rigid/{kind}.iqm',f'models/weaponlit/r3b/{kind}.iqm',f'models/weaponlit/{kind}.iqm']:
  if path in d:d[path]=data
md=d['MODELDEF'].decode();md=md.replace('Scale 8 -8 8 Offset 0 -35.2 -15.2','Scale 1 -1 1 Offset 0 0 0');d['MODELDEF']=md.encode()
d['CVARINFO']+=b'\nserver bool nr_fixed_arms = true;\n'
s=d['weapon.zs'].decode();s=s.replace('int RoomTailAt,','int AR4FireUntil; int RoomTailAt,')
# Exact weight clocks, restricted to this weapon viewmodel class. No damage,
# ammo, creature, director or score configuration changes.
for key,value in [('raise_tics','14.'),('lower_tics','10.5'),('recoil_back_u','2.5'),('recoil_pitch_deg','7.'),('recoil_omega','18.')]:s=s.replace("LoopWeaponFeel.C('"+key+"')", "(CVar.GetCVar('nr_fixed_arms').GetBool()?"+value+":LoopWeaponFeel.C('"+key+"'))")
s=s.replace("double bob=LoopWeaponFeel.C('bob_u')*sin", "double bob=(CVar.GetCVar('nr_fixed_arms').GetBool()?1.5:1)*LoopWeaponFeel.C('bob_u')*sin")
s=s.replace('w.FireAt=level.time;',"w.FireAt=level.time;if(CVar.GetCVar('nr_fixed_arms').GetBool()){w.SetAnimation('FIRE',interpolateTics:0);w.AR4FireUntil=level.time+35;}")
s=s.replace("if(LoopWeaponFeel.C('diagnostics')>.5)Console.PrintfEx(PRINT_LOG|PRINT_NONOTIFY,\"LCLIP", "if(CVar.GetCVar('nr_fixed_arms').GetBool())NR4Arms.Apply(self);\n  if(LoopWeaponFeel.C('diagnostics')>.5)Console.PrintfEx(PRINT_LOG|PRINT_NONOTIFY,\"LCLIP")
d['weapon.zs']=s.encode()
d['ZSCRIPT']+=b'\n#include "arms-r4.zs"\n'
d['arms-r4.zs']=b'''class NR4Arms:EventHandler {
 static void Apply(LoopTransit w){
  let p=LoopPlayer(w.Owner);if(!p)return;
  if(!CVar.GetCVar('nr_fixed_arms').GetBool()){
   w.ClearNamedBoneRotation('AR4_Torso',0);w.ClearNamedBoneTranslation('AR4_Torso',0);
   w.SetNamedBoneRotation('VM_root',Quat.FromAngles(w.VMYaw,0,-w.VMPitch)*Quat.AxisAngle((0,1,0),w.VMRoll)*Quat.AxisAngle((1,0,0),-45*(1-w.DepthScale)),SB_ADD,.5);
   w.SetNamedBoneTranslation('VM_root',(8*w.Position,8*(-w.Recoil+w.SafeForward),8*w.ModelZ),SB_ADD,.5);
   w.SetNamedBoneScaling('VM_root',(1,1,1),SB_REPLACE,0);return;
  }
  w.ClearNamedBoneRotation('VM_root',0);w.ClearNamedBoneTranslation('VM_root',0);w.SetNamedBoneScaling('VM_root',(1,1,1),SB_REPLACE,0);
  w.ClearNamedBoneRotation('L_shoulder',0);w.ClearNamedBoneTranslation('L_forearm',0);w.ClearNamedBoneRotation('L_forearm',0);
  // The rocking axis is the line joining the two shoulders. Both anchors
  // remain exactly fixed; bob changes joint orientation, never segment size.
  double t=level.time/35.-.075,bob=1.5*LoopWeaponFeel.C('bob_u')*sin(360*clamp(LoopWeaponFeel.C('bob_hz'),0.,2.)*t)*p.MoveWeight;
  double pitch=clamp(-(w.VMPitch+w.Kick)-45*(1-w.DepthScale)+bob*1.8,-60.,10.);
  w.SetNamedBoneRotation('AR4_Torso',Quat.AxisAngle((1,0,0),pitch),SB_ADD,.5);
  if(w.AR4FireUntil>0&&level.time>=w.AR4FireUntil&&w.ViewPose=='HOLD'){w.SetAnimation('HOLD',interpolateTics:3,flags:SAF_LOOP);w.AR4FireUntil=0;}
 }
}
'''
# ZScript resolves static class names in include order. Keep this HUD helper
# inside LoopTransit to avoid a forward-reference cycle with the weapon class.
helper=d.pop('arms-r4.zs').decode();body=helper.split('static void Apply(LoopTransit w){',1)[1].rsplit('\n }\n}',1)[0]
s=d['weapon.zs'].decode().replace('NR4Arms.Apply(self)','ApplyFixedArms()')
s=s.replace(' Default {+DECOUPLEDANIMATIONS', ' void ApplyFixedArms(){let w=self;'+body+'\n }\n Default {+DECOUPLEDANIMATIONS',1);d['weapon.zs']=s.encode();d['ZSCRIPT']=d['ZSCRIPT'].replace(b'\n#include "arms-r4.zs"\n',b'')
s=d['weapon.zs'].decode();s=s.replace("if((CVar.GetCVar('nr_rigid_skeletons').GetBool()||GetClassName()=='LoopTransitErgo')){\n   SetNamedBoneScaling", "if(!CVar.GetCVar('nr_fixed_arms').GetBool()&&(CVar.GetCVar('nr_rigid_skeletons').GetBool()||GetClassName()=='LoopTransitErgo')){\n   SetNamedBoneScaling")
s=s.replace("if((CVar.GetCVar('nr_rigid_skeletons').GetBool()||GetClassName()=='LoopTransitErgo'))SetNamedBoneScaling('NR_GripFreeR'", "if(!CVar.GetCVar('nr_fixed_arms').GetBool()&&(CVar.GetCVar('nr_rigid_skeletons').GetBool()||GetClassName()=='LoopTransitErgo'))SetNamedBoneScaling('NR_GripFreeR'")
s=s.replace("}else{SetNamedBoneScaling('VM_root',(DepthScale,DepthScale,DepthScale)","}else if(!CVar.GetCVar('nr_fixed_arms').GetBool()){SetNamedBoneScaling('VM_root',(DepthScale,DepthScale,DepthScale)")
s=s.replace("if(CVar.GetCVar('nr_fixed_arms').GetBool())ApplyFixedArms();","ApplyFixedArms();").replace("'NR_WallTuck'","'AR4_Torso'")
s=re.sub(r"SetNamedBoneScaling\('NR_GripFreeR'[^;]+;","ClearNamedBoneRotation('AR4_WeaponMotion',0);",s)
d['weapon.zs']=s.encode()
# The rejected sleeve geometry is gone; retain the registered class as a no-op.
d['mace-r3-arms.zs']=b'class NRAnchoredArms:EventHandler { override void WorldTick(){} }\n'
p=T/'magmace-lit.pk3';links=p.stat().st_nlink;q=p.with_name(p.name+'.r4-stage')
with zipfile.ZipFile(q,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
 for n,b in d.items():z.writestr(n,b)
os.replace(q,p);changes.append(dict(file=p.name,previous_link_count=links))
# Rebase only inherited absolute job paths. Asset lists and existing +cvars stay.
L=O/'live';source=O.parent/'demo-v1-6-rc2/live'
if source.exists():
 # Plain recursive hardlink copy, without importing the preparation side effects.
 def clone(a,b):
  b.mkdir(parents=True,exist_ok=True)
  for p in a.iterdir():
   q=b/p.name
   if q.exists() or q.is_symlink():continue
   if p.is_dir():clone(p,q)
   else:os.link(p.resolve(),q)
 clone(source,L)
for root in [T,L]:
 if not root.exists():continue
 for p in root.rglob('*'):
  if not p.is_file() or p.suffix not in ['.sh','.py']:continue
  text=p.read_text(errors='replace');new=text.replace(str(O.parent/'demo-v1-6-rc2'),str(O))
  if new!=text:
   links=p.stat().st_nlink;q=p.with_name(p.name+'.r4-stage');q.write_text(new);shutil.copymode(p,q);os.replace(q,p);changes.append(dict(file=str(p.relative_to(O)),previous_link_count=links))
(O/'PACKAGE.json').write_text(json.dumps(changes,indent=2));print('PACKAGED arm models and HUD transforms only',flush=True)
