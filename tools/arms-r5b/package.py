"""Reuse r4 packaging, preserve inherited features, apply one global camera."""
from pathlib import Path
import json,os,sys,zipfile,subprocess
O=Path(sys.argv[1]);D=O/'r5b'
for k in ['mace','model74','ergonomic','original']:
 p=O/(k+'-grip.iqm');q=p.with_suffix('.r5b-stage');q.write_bytes((D/(k+'-grip.iqm')).read_bytes());os.replace(q,p)
subprocess.run([sys.executable,str(Path(__file__).resolve().parents[1]/'arms-r4/package.py'),str(O)],check=True)
p=O/'trial/magmace-lit.pk3';links=p.stat().st_nlink
with zipfile.ZipFile(p) as z:data={n:z.read(n) for n in z.namelist()}
data['MODELDEF']=data['MODELDEF'].replace(b'ViewModelFOV 90',b'ViewModelFOV 70')
s=data['weapon.zs'].decode().replace('int AR4FireUntil;', 'bool NR5BoneInfoReady; int AR4FireUntil;')
s=s.replace("double pitch=clamp(-(w.VMPitch+w.Kick)-45*(1-w.DepthScale)+bob*1.8,-60.,10.);", "double pitch=clamp(-w.VMPitch-45*(1-w.DepthScale)+bob*1.8,-60.,10.);")
old="w.SetNamedBoneRotation('AR4_Torso',Quat.AxisAngle((1,0,0),pitch),SB_ADD,.5);"
new=old.replace('SB_ADD,.5','SB_ADD,0')+'''
  // Keep each animated shoulder anchor fixed under HUD body rock. These are
  // current local animated TRS values, not rest-pose guesses. The inverse
  // rotation changes translation only; limb lengths and geometry never scale.
  if(w.GetClassName()=='LoopTransit'||w.GetClassName()=='LoopTransit74'||w.GetClassName()=='LoopTransitErgo'){
  if(!w.NR5BoneInfoReady){w.SetModelFlag(0,IQM_GET_BONE_INFO|IQM_GET_BONE_INFO_RECALC);w.NR5BoneInfoReady=true;}
  let [lq,lp,ls]=w.GetNamedBoneTRS('L_shoulder',false);
  let [rq,rp,rs]=w.GetNamedBoneTRS('R_shoulder',false);
  w.SetNamedBoneTranslation('L_shoulder',(0,cos(pitch)*lp.y+sin(pitch)*lp.z-lp.y,-sin(pitch)*lp.y+cos(pitch)*lp.z-lp.z),SB_ADD,0);
  w.SetNamedBoneTranslation('R_shoulder',(0,cos(pitch)*rp.y+sin(pitch)*rp.z-rp.y,-sin(pitch)*rp.y+cos(pitch)*rp.z-rp.z),SB_ADD,0);}
'''
assert old in s;s=s.replace(old,new);s=s.replace("w.ClearNamedBoneRotation('AR4_Torso',0);w.ClearNamedBoneTranslation('AR4_Torso',0);","w.ClearModelFlag(0,IQM_GET_BONE_INFO|IQM_GET_BONE_INFO_RECALC);w.NR5BoneInfoReady=false;w.ClearNamedBoneRotation('AR4_Torso',0);w.ClearNamedBoneTranslation('AR4_Torso',0);w.ClearNamedBoneTranslation('L_shoulder',0);w.ClearNamedBoneTranslation('R_shoulder',0);")
s=s.replace("void ApplyFixedArms(){let w=self;","void ApplyFixedArms(){let w=self;if(w.GetClassName()!='LoopTransit'&&w.GetClassName()!='LoopTransit74'&&w.GetClassName()!='LoopTransitErgo')return;")
data['weapon.zs']=s.encode();q=p.with_name(p.name+'.r5b-stage')
with zipfile.ZipFile(q,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
 for n,b in data.items():z.writestr(n,b)
os.replace(q,p);(D/'PACKAGE.json').write_text(json.dumps(dict(previous_link_count=links,model_fov_degrees=70,global_offset=[1.5,10,6.4],no_packages_removed=True),indent=2));print('R5B PACKAGED',flush=True)
