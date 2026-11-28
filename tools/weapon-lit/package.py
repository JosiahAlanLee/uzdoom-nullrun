from pathlib import Path
import sys,resource,json,zipfile,io,os,re,shutil
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,resource.RLIM_INFINITY));import numpy as np
from PIL import Image
O=Path(__file__).resolve().parent;T=O/'trial';B=O.parent/'shells-r1/trial';sys.path.insert(0,str(O));from safe_artifacts import atomic_text,atomic_copy
SRC=Path('/home/echevarian/dev/shared/codex/magmace-crash-20261104/trial-r2/magmace.pk3');ART=Path('/home/echevarian/dev/shared/claude/argon-web-pack-magmace-20261105/builds');ARMS=Path('/home/echevarian/dev/shared/codex/player-arms-20261103/v3/build')
with zipfile.ZipFile(SRC) as z:e={n:z.read(n) for n in z.namelist()}
def addfile(n,p):e[n]=Path(p).read_bytes()
def spec(albedo,rough,metal):
 a=np.asarray(Image.open(albedo).convert('RGB'),np.float32)/255;r=np.asarray(Image.open(rough).convert('L'),np.float32)/255;m=np.asarray(Image.open(metal).convert('L'),np.float32)/255;x=(.04*(1-m[:,:,None])+a*m[:,:,None])*np.sqrt(1-r[:,:,None]);out=io.BytesIO();Image.fromarray(np.uint8(np.clip(x,0,1)*255)).save(out,format='PNG');return out.getvalue()
for kind,sub,prefix in [('mace','magmace-grip-r2','magmace'),('model74','transit-r2','transit')]:
 for n in ['albedo','normal','roughness','metallic']:addfile(f'models/weaponlit/{kind}/{n}.png',ART/sub/f'{prefix}_{n}.png')
 provided_spec=ART/sub/f'{prefix}_specular.png'
 e[f'models/weaponlit/{kind}/specular.png']=provided_spec.read_bytes() if provided_spec.exists() else spec(ART/sub/f'{prefix}_albedo.png',ART/sub/f'{prefix}_roughness.png',ART/sub/f'{prefix}_metallic.png')
for n,src in [('albedo','albedo'),('normal','normal-engine'),('roughness','roughness'),('metallic','metallic'),('ao','ao')]:addfile(f'models/weaponlit/hands/{n}.png',ARMS/(src+'.png'))
e['models/weaponlit/hands/specular.png']=spec(ARMS/'albedo.png',ARMS/'roughness.png',ARMS/'metallic.png')
for kind in ['mace','model74','original']:addfile(f'models/weaponlit/{kind}.iqm',O/(kind+'-grip.iqm'))
with zipfile.ZipFile(B/'loop-models-v3.pk3') as z:
 e['sprites/NV74A0.png']=z.read('sprites/NVWPA0.png') # Weapon pickup validates Ready sprite even for models.
 for n in ['gun-albedo','gun-normal','gun-roughness','gun-metallic','gun-ao']:e[f'models/weaponlit/original/{n}.png']=z.read(f'models/loop/transit/{n}.png')
# Compute the old gun's specular from unchanged material maps.
for n in ['albedo','roughness','metallic']:
 p=O/('original-'+n+'.png');p.write_bytes(e['models/weaponlit/original/gun-'+n+'.png'])
e['models/weaponlit/original/specular.png']=spec(O/'original-albedo.png',O/'original-roughness.png',O/'original-metallic.png')
md=e['MODELDEF'].decode();a=md.index('Model LoopMagMace');b=md.index('\nModel MagMaceWorld',a);md=md[:a]+'''Model LoopMagMace {Path "models/weaponlit" Model 0 "mace.iqm" SurfaceSkin 0 0 "hands/albedo.png" SurfaceSkin 0 1 "mace/albedo.png" Scale 1 -1 1 AngleOffset 90 ViewModelFOV 90 BaseFrame FrameIndex MMAC A 0 0}
Model LoopTransit {FORCECULLBACKFACES Path "models/weaponlit" Model 0 "original.iqm" SurfaceSkin 0 0 "hands/albedo.png" SurfaceSkin 0 1 "original/gun-albedo.png" Scale 8 -8 8 Offset 0 -35.2 -15.2 AngleOffset 90 ViewModelFOV 90 BaseFrame FrameIndex NVWP A 0 0}
Model LoopTransit74 {FORCECULLBACKFACES Path "models/weaponlit" Model 0 "model74.iqm" SurfaceSkin 0 0 "hands/albedo.png" SurfaceSkin 0 1 "model74/albedo.png" SurfaceSkin 0 2 "original/gun-albedo.png" Scale 8 -8 8 Offset 0 -35.2 -15.2 AngleOffset 90 ViewModelFOV 90 BaseFrame FrameIndex NV74 A 0 0}
'''+md[b:];e['MODELDEF']=md.encode()
gl=e.get('GLDEFS',b'').decode()
for path,normal in [('mace/albedo.png','mace/normal.png'),('model74/albedo.png','model74/normal.png')]:
 folder=path.rsplit('/',1)[0];gl+=f'\nmaterial texture "models/weaponlit/{path}" {{normal "models/weaponlit/{normal}" specular "models/weaponlit/{folder}/specular.png" specularlevel 1.3 glossiness 18}}\n'
# Preserve the base's full PBR inputs for its existing hands and Transit.
gl+='\nmaterial texture "models/weaponlit/hands/albedo.png" {normal "models/weaponlit/hands/normal.png" metallic "models/weaponlit/hands/metallic.png" roughness "models/weaponlit/hands/roughness.png" ao "models/weaponlit/hands/ao.png"}\n'
gl+='material texture "models/weaponlit/original/gun-albedo.png" {normal "models/weaponlit/original/gun-normal.png" metallic "models/weaponlit/original/gun-metallic.png" roughness "models/weaponlit/original/gun-roughness.png" ao "models/weaponlit/original/gun-ao.png"}\n'
e['GLDEFS']=gl.encode()
s=e['magmace.zs'].decode().replace('level.levelnum!=46&&level.levelnum!=48','level.levelnum!=46&&level.levelnum!=48&&(level.levelnum<61||level.levelnum>63)')
# Keep the crash-fixed heavy action and magnetic abilities; add a light action.
s=s.replace(' States {\n Spawn:MMAC', ''' States {
 LightFire:MMAC A 0 {let w=LoopMagMace(player.ReadyWeapon);if(w)w.SetAnimation('LIGHT_SWING',interpolateTics:3);}
 MMAC A 11;MMAC A 1 Strike;MMAC A 16;MMAC A 0 {let w=LoopMagMace(player.ReadyWeapon);if(w)w.SetAnimation('HOLD',interpolateTics:5,flags:SAF_LOOP);}Goto Ready;
 Spawn:MMAC''',1)
s=s.replace("if(e.Name!='loop_service'&&e.Name!='nr_weapon_reload')return;","if(e.Name=='nr_mace_light'){let p=players[e.Player].mo;if(p&&p.player&&p.player.ReadyWeapon is 'LoopMagMace'&&!LoopPlayer(p).ActionLocked())p.player.SetPSprite(PSP_WEAPON,p.player.ReadyWeapon.FindState('LightFire'));return;}if(e.Name!='loop_service'&&e.Name!='nr_weapon_reload')return;")
# Share shedding/release logic with the sprite route.
ra=s.index('Reload:MMAC A 1 {');rb=s.index(' MMAC A 27;',ra);block=s[ra+len('Reload:MMAC A 1 '):rb]
s=s[:ra]+'Reload:MMAC A 1 NRMaceShed;'+s[rb:]
pos=s.index(' States {',s.index('class LoopMagMace :'))
block=block.replace("w.SetAnimation('SCRAPE',interpolateTics:3);","if(w.GetClassName()!='LoopMagMaceSprite')w.SetAnimation('SCRAPE',interpolateTics:3);")
s=s[:pos]+' action void NRMaceShed() '+block+'\n'+s[pos:]
s=s.replace("Super.PostBeginPlay();SetAnimation('HOLD',flags:SAF_LOOP);","Super.PostBeginPlay();if(GetClassName()!='LoopMagMaceSprite')SetAnimation('HOLD',flags:SAF_LOOP);")
s=s.replace("  SetNamedBoneScaling('Junk_State1_Half'","  if(GetClassName()!='LoopMagMaceSprite'){SetNamedBoneScaling('Junk_State1_Half'").replace("SB_REPLACE,0);if(!Owner","SB_REPLACE,0);}if(!Owner")
e['magmace.zs']=s.encode()
e['KEYCONF']=e.get('KEYCONF',b'')+b'\ndefaultbind k \"netevent nr_mace_light\"\n'
# Source overlay changes only sound selection; original model1 names and all mechanics remain.
s=(O/'base-weapon.zs').read_text()
profile=next(q for q in json.loads((O/'GRIP-DERIVATION.json').read_text()) if q['weapon']=='model74');proxy=profile['proxy_points_model_units']
def vector(v):return '('+','.join(f'{x:.9f}' for x in v)+')'
s=s.replace(' Default {+DECOUPLEDANIMATIONS', ' Vector3 LitMuzzle(){return GetClassName()==\'LoopTransit74\'?'+vector(proxy['Att_Muzzle'])+':(0,7,.28); }\n Vector3 LitLamp(){return GetClassName()==\'LoopTransit74\'?'+vector(proxy['Att_PilotLamp'])+':(0,7,.28); }\n Default {+DECOUPLEDANIMATIONS',1)
s=s.replace('double crossX=.28*sin(w.VMRoll),crossZ=.28*cos(w.VMRoll),yy=7*cos(w.RayPitch)+crossZ*sin(w.RayPitch),zz=-7*sin(w.RayPitch)+crossZ*cos(w.RayPitch);', 'Vector3 mount=w.LitMuzzle();double crossX=mount.X*cos(w.VMRoll)+mount.Z*sin(w.VMRoll),crossZ=-mount.X*sin(w.VMRoll)+mount.Z*cos(w.VMRoll),yy=mount.Y*cos(w.RayPitch)+crossZ*sin(w.RayPitch),zz=-mount.Y*sin(w.RayPitch)+crossZ*cos(w.RayPitch);')
# Same filtered lamp control, with a socket-derived mount for Model74 only.
with zipfile.ZipFile(B/'player-lamp.pk3') as z:lamp_entries={n:z.read(n) for n in z.namelist()}
lamp=lamp_entries['ZSCRIPT'].decode();lamp=lamp.replace('double xx=.28*sin(gun.VMRoll),zz=.28*cos(gun.VMRoll);','Vector3 mount=gun.LitLamp();double xx=mount.X*cos(gun.VMRoll)+mount.Z*sin(gun.VMRoll),zz=-mount.X*sin(gun.VMRoll)+mount.Z*cos(gun.VMRoll);').replace('double yy=7*cos(gun.VMPitch)+zz*sin(gun.VMPitch),zp=-7*sin(gun.VMPitch)+zz*cos(gun.VMPitch);','double yy=mount.Y*cos(gun.VMPitch)+zz*sin(gun.VMPitch),zp=-mount.Y*sin(gun.VMPitch)+zz*cos(gun.VMPitch);');lamp_entries['ZSCRIPT']=lamp.encode();q=O/'player-lamp.stage.pk3'
with zipfile.ZipFile(q,'w',zipfile.ZIP_DEFLATED) as z:
 for n,b in lamp_entries.items():z.writestr(n,b)
atomic_copy(q,T/'player-lamp.pk3');q.unlink();atomic_text(O/'player-lamp-lit.zs',lamp)
s=s.replace('A_StartSound("wp/transit/fire",','A_StartSound(w.GetClassName()==\'LoopTransit74\'?"transit74/fire":"wp/transit/fire",').replace('A_StartSound("wp/transit/mech",','A_StartSound(w.GetClassName()==\'LoopTransit74\'?"transit74/pump":"wp/transit/mech",').replace('A_StartSound("mechanism/feed",','A_StartSound(w.GetClassName()==\'LoopTransit74\'?"transit74/reload":"mechanism/feed",').replace('A_StartSound("mechanism/close",','A_StartSound(w.GetClassName()==\'LoopTransit74\'?"transit74/reload":"mechanism/close",');e['weapon.zs']=s.encode()
states=s[s.rfind(' States {'):];states=states[:states.rfind('}')];child='class LoopTransit74:LoopTransit {Default{Weapon.AmmoGive 0;Weapon.AmmoGive2 0;}int SeenShots,AnimUntil;override void Tick(){Super.Tick();if(Shots!=SeenShots){SeenShots=Shots;SetAnimation(\'FIRE\',interpolateTics:2);AnimUntil=level.time+35;}else if(AnimUntil>0&&level.time>=AnimUntil&&ViewPose==\'HOLD\'){SetAnimation(\'HOLD\',interpolateTics:3,flags:SAF_LOOP);AnimUntil=0;}}\n'+states.replace('NVWP','NV74')+'}\n'
# Provided sprite route, selectable without removing the model weapon.
SPR=Path('/home/echevarian/dev/shared/claude/render-queue/done/magmace-hud-sprites-r1/out');assert SPR.exists()
for p in (SPR/'sprites').rglob('*.png'):addfile(str(p.relative_to(SPR)),p)
e['TEXTURES']=SPR.joinpath('TEXTURES.magmace').read_bytes()
child+='''
class LoopMagMaceSprite:LoopMagMace {
 Default{-DECOUPLEDANIMATIONS}
 States {
 Spawn:MMHD A -1;Stop;
 Select:MMTK EDCBA 1 A_Raise(5);Loop;
 Deselect:MMTK ABCDE 1 A_Lower(6);Loop;
 Ready:MMHD ABCD 8 A_WeaponReady;Loop;
 LightFire:MMLS ABC 3;MMLS D 2;MMLS E 1 Strike;MMLS FGH 5;Goto Ready;
 Fire:MMHL ABCD 4;MMHL E 3;MMHL F 1 Strike;MMHL GHIJ 5;MMHL J 2;Goto Ready;
 AltFire:MMHD A 1 Flip;MMHD A 7;Goto Ready;
 Reload:MMSC A 1 NRMaceShed;MMSC BCDEFGH 4;Goto Ready;
 }
}
class NRWeaponVariants:EventHandler {
 override void WorldTick(){
  for(int i=0;i<MAXPLAYERS;i++){let p=players[i].mo;if(!playeringame[i]||!p||p.health<=0||!p.player.ReadyWeapon)continue;
   let w=p.player.ReadyWeapon;
   if(w is 'LoopMagMace'){bool sprite=CVar.GetCVar("nr_mace_sprites").GetBool();Name wanted=sprite?'LoopMagMaceSprite':'LoopMagMace';if(w.GetClassName()!=wanted){if(!p.FindInventory(wanted))p.GiveInventory(wanted,1);let next=Weapon(p.FindInventory(wanted));if(next&&p.player.PendingWeapon!=next){let old=LoopMagMace(w);let nw=LoopMagMace(next);nw.Junk=old.Junk;nw.CoolUntil=old.CoolUntil;old.Held=null;if(old.HeldHeap)old.HeldHeap.Release();old.HeldHeap=null;players[i].PendingWeapon=next;}}}
   if(w is 'LoopTransit'){bool model74=CVar.GetCVar("nr_transit_model").GetInt()==2;Name wanted=model74?'LoopTransit74':'LoopTransit';if(w.GetClassName()!=wanted){if(!p.FindInventory(wanted))p.GiveInventory(wanted,1);let next=Weapon(p.FindInventory(wanted));if(next&&p.player.PendingWeapon!=next){let old=LoopTransit(w);let nw=LoopTransit(next);nw.Tube=old.Tube;nw.ResetFeel();players[i].PendingWeapon=next;}}}
  }
 }
}
''';e['weapon-variants.zs']=child.encode();e['ZSCRIPT']+=b'\n#include "weapon-variants.zs"\n';e['CVARINFO']=b'server bool nr_mace_sprites=false;server int nr_transit_model=1;';e['MAPINFO']+=b'\nGameInfo{AddEventHandlers="NRWeaponVariants"}\n'
for p in (O/'normalized-sounds').glob('*.wav'):addfile('sounds/transit74/'+p.name,p)
e['SNDINFO']+=Path('/home/echevarian/dev/shared/claude/inputs/argon-web-weapons-r2-20261105/sndinfo_transit.txt').read_bytes().replace(b'transit/',b'transit74/')
e['GRIP-DERIVATION.json']=(O/'GRIP-DERIVATION.json').read_bytes();e['CREDITS-LIT-WEAPONS.txt']=b'Argon weapon geometry/textures/actions and supplied HUD sprites, GPL-3.0-or-later. JosiahAlanLee/Codex v3 player hands and runtime integration. Engine lighting adapted by hand from Argon intent against this fork. Sources remain read-only; all exports and material/audio derivations are private staged outputs.'
source=O/'package-src';source.mkdir(exist_ok=True)
for n,b in e.items():
 p=source/n;p.parent.mkdir(parents=True,exist_ok=True);tmp=p.with_name(p.name+'.stage');tmp.write_bytes(b);os.replace(tmp,p)
q=O/'magmace-lit.stage.pk3'
with zipfile.ZipFile(q,'w',zipfile.ZIP_DEFLATED) as z:
 for n,b in sorted(e.items()):z.writestr(n,b)
atomic_copy(q,T/'magmace-lit.pk3');q.unlink();orders=json.loads((B/'load-order.json').read_text())
for mode in orders:orders[mode].append('magmace-lit.pk3')
atomic_text(T/'load-order.json',json.dumps(orders,indent=2))
for name in ['fork.ini','player.ini']:
 p=T/name;atomic_text(p,p.read_text().replace('gl_weapon_purelightlevel=false','gl_weapon_purelightlevel=true'))
print('Packaged',len(e),'entries;',len([n for n in e if n.startswith('sounds/transit74/')]),'Model74 sounds; sprite fallback yes',flush=True)
