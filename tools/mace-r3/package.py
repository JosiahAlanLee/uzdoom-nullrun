from pathlib import Path
import sys,zipfile,io,json,os,hashlib
O=Path(sys.argv[1]);T=O/'trial';B=O.parent/'demo-v1-5/trial'
def atomic(p,b):
 p=Path(p);q=p.with_name('.'+p.name+'.stage');q.write_bytes(b);os.replace(q,p)
with zipfile.ZipFile(B/'magmace-lit.pk3') as z:entries={n:z.read(n) for n in z.namelist()}
s=entries['magmace.zs'].decode();s=s.replace('bool AltWasDown;', 'bool AltWasDown; bool BatterAttackDown; int BatterStartAt,BatterRecoveryAt,BatterEndAt,BatterPlane,NextBatterPlane,PushPoseUntil; double BatterKick;')
s=s.replace('override void Tick(){Super.Tick();let p=LoopPlayer(Owner);','''override void Tick(){Super.Tick();let p=LoopPlayer(Owner);
  if(p&&p.player&&p.player.ReadyWeapon==self&&PushPoseUntil>0&&level.time>=PushPoseUntil){PushPoseUntil=0;SetAnimation('HOLD',interpolateTics:3,flags:SAF_LOOP);}
  if(p&&BatterKick>.0001){double d=BatterKick*.25;p.Pitch+=d;BatterKick-=d;}
  if(p&&p.player){bool down=(p.player.original_cmd.buttons&BT_ATTACK)!=0;bool pressed=down&&!BatterAttackDown;BatterAttackDown=down;
   if(pressed&&CVar.GetCVar("nr_mace_batter").GetBool()&&GetClassName()!='LoopMagMaceSprite'&&p.player.ReadyWeapon==self&&p.health>0&&level.time>=BatterRecoveryAt&&level.time<BatterEndAt&&BatterEndAt>0&&!p.ActionLocked())p.player.SetPSprite(PSP_WEAPON,FindState('BatterRepeat'));
  }
''')
pos=s.index(' action void Strike()')
s=s[:pos]+''' action state NRBatterStart(bool repeat=false){
  let w=LoopMagMace(player.ReadyWeapon);if(!w)return null;
  if(!CVar.GetCVar("nr_mace_batter").GetBool())return w.FindState('LegacyFire');
  w.BatterPlane=repeat?w.NextBatterPlane:0;
  w.NextBatterPlane=repeat?(w.BatterPlane==1?2:1):1;
  w.PushPoseUntil=0;w.BatterStartAt=level.time;w.BatterRecoveryAt=level.time+27;w.BatterEndAt=level.time+43;
  w.SetAnimation(w.BatterPlane==0?'BAT_OVERHAND':w.BatterPlane==1?'BAT_LEVEL_L':'BAT_LEVEL_R',startFrame:repeat?3:1,interpolateTics:repeat?2:1,flags:repeat?0:SAF_INSTANT);
  Console.PrintfEx(PRINT_LOG|PRINT_NONOTIFY,"MACE_R3 begin tic=%d plane=%d recovery=%d end=%d",level.time,w.BatterPlane,w.BatterRecoveryAt,w.BatterEndAt);
  return null;
 }
 action void NRBatterEnd(){let w=LoopMagMace(player.ReadyWeapon);if(w){w.BatterEndAt=0;w.SetAnimation('HOLD',interpolateTics:2,flags:SAF_LOOP);}}
''' +s[pos:]
s=s.replace('Fire:MMAC A 0 {let w=LoopMagMace(player.ReadyWeapon);if(w)w.SetAnimation(\'HEAVY_LATCH\'', '''Fire:MMAC A 0 NRBatterStart;
 Goto BatterLoad;
 BatterRepeat:MMAC A 0 NRBatterStart(true);
 BatterLoad:MMAC A 11;
 BatterLaunch:MMAC A 4;
 BatterContact:MMAC A 2 Strike;
 BatterFollow:MMAC A 10;
 BatterRecovery:MMAC A 16;
 MMAC A 0 NRBatterEnd;Goto Ready;
 LegacyFire:MMAC A 0 {let w=LoopMagMace(player.ReadyWeapon);if(w)w.SetAnimation('HEAVY_LATCH' ''')
push_pose="if(GetClassName()!='LoopMagMaceSprite'&&CVar.GetCVar(\"nr_mace_batter\").GetBool()){SetAnimation('HEAVY_LATCH',flags:SAF_INSTANT);PushPoseUntil=level.time+43;}"
s=s.replace('Held=null;CoolUntil=level.time+175;', 'Held=null;CoolUntil=level.time+175;'+push_pose)
s=s.replace("if(w){w.Held=null;if(w.HeldHeap)","if(w){w.PushPoseUntil=0;w.Held=null;if(w.HeldHeap)")
s=s.replace("if(w)w.SetAnimation('LIGHT_SWING'", "if(w){w.PushPoseUntil=0;}if(w)w.SetAnimation('LIGHT_SWING'")
s=s.replace("if(w)w.SetAnimation('HEAVY_LATCH'", "if(w){w.PushPoseUntil=0;}if(w)w.SetAnimation('HEAVY_LATCH'")
s=s.replace('if(run){run.KickPitch+=.5;Pitch-=.5;run.AlertRoom(run.ActiveRoom);}', 'if(CVar.GetCVar("nr_mace_batter").GetBool()&&w.BatterEndAt>level.time){Pitch-=.5;w.BatterKick+=.5;if(run)run.AlertRoom(run.ActiveRoom);}else if(run){run.KickPitch+=.5;Pitch-=.5;run.AlertRoom(run.ActiveRoom);}')
s=s.replace('Console.PrintfEx(PRINT_LOG|PRINT_NONOTIFY,"MAGMACE swing tic=%d hits=%d",level.time,hits);','Console.PrintfEx(PRINT_LOG|PRINT_NONOTIFY,"MAGMACE swing tic=%d hits=%d",level.time,hits);Console.PrintfEx(PRINT_LOG|PRINT_NONOTIFY,"MACE_R3 contact tic=%d frame=%d plane=%d",level.time,level.time-w.BatterStartAt,w.BatterPlane);')
entries['magmace.zs']=s.encode()
entries['CVARINFO']+=b'\nserver bool nr_mace_batter = true;\nserver bool nr_arms_anchored = true;\n'
entries['ZSCRIPT']+=b'\n#include "mace-r3-arms.zs"\n'
entries['mace-r3-arms.zs']=b'''class NRAnchoredArms:EventHandler {
 override void WorldTick(){for(int i=0;i<MAXPLAYERS;i++)if(playeringame[i]&&players[i].ReadyWeapon){let w=players[i].ReadyWeapon;if(w is 'LoopMagMace'||w is 'LoopTransit'){bool enabled=CVar.GetCVar("nr_arms_anchored").GetBool();Vector3 s=enabled?(1,1,1):(0,0,0);w.SetNamedBoneScaling('NR_SleeveL',s,SB_REPLACE,0);w.SetNamedBoneScaling('NR_SleeveR',s,SB_REPLACE,0);w.SetNamedBoneScaling('NR_SleeveElbowL',s,SB_REPLACE,0);w.SetNamedBoneScaling('NR_SleeveElbowR',s,SB_REPLACE,0);}}}
}'''
entries['MAPINFO']+=b'\nGameInfo { AddEventHandlers = "NRAnchoredArms" }\n'
for kind in ['mace','original','model74']:entries['models/weaponlit/'+kind+'.iqm']=(O/(kind+'-grip.iqm')).read_bytes()
entries['CREDITS-MACE-R3.txt']=b'Mace r3: Codex, for Josiah. Uses existing Argon mace and v3 arms; added sleeve meshes and batter-cycle keys. GPL-3.0 game assets. Original source retained.\n'
b=io.BytesIO()
with zipfile.ZipFile(b,'w',zipfile.ZIP_DEFLATED) as z:
 for n,d in entries.items():z.writestr(n,d)
atomic(T/'magmace-lit.pk3',b.getvalue())
with zipfile.ZipFile(B/'magmace-lit.pk3') as z:old={n:z.read(n) for n in z.namelist()}
changed=[n for n,d in entries.items() if old.get(n)!=d];removed=sorted(set(old)-set(entries));assert not removed
atomic(O/'PACKAGE-DIFF.json',json.dumps(dict(changed=changed,removed=removed),indent=2).encode());print(changed)
