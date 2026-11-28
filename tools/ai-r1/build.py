from pathlib import Path
import zipfile,os,shutil,json
P=Path(__file__).parent/'src';R=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104');O=R/'ai-r1';B=R/'demo-v1-7-rc3/trial';T=O/'trial'
loop=(O/'base-loop.zs').read_text();loop=loop.replace(' void MoveTo(Actor p,double speed){',' Array<int> AIBlocked,AIBanUntil,AIDetourPath;Vector3 AIDetourOrigin;int AIDetourIndex;Vector3 AIStallGoal,AIStallPos,AIDetour;int AIViaSource,AIViaRoom,AIViaPortal,AIViaUntil;int AIStallAt,AIDetourUntil,AICurrentPortal;Vector3 AIGoal,AIWallGoal;bool AIWalk,AIOwnedStep;double AIOriginalStep;int AINotice,AIWallAt,AIVisitorMode;\n void MoveTo(Actor p,double speed){\n if(NRAIHooks.Active()&&AIWalk){NRAIHooks.Walk(self,AIGoal,speed);return;}')
loop=loop.replace('if(run.ActiveRoom!=Room||level.time<run.RoomEnteredAt+28)return;','if(NRAIHooks.Active()){if(NRAIHooks.Tick(self,LoopPlayer(p)))return;}else if(run.ActiveRoom!=Room||level.time<run.RoomEnteredAt+28)return;')
loop=loop.replace('override void Tick(){Super.Tick();if(self is', 'override void Tick(){NRAIHooks.StepFlags(self);Super.Tick();if(self is')
# Hits must work in rooms the hunters traverse; legacy gating retained when disabled.
loop=loop.replace('active.ActiveRoom!=Room','(!NRAIHooks.Active()&&active.ActiveRoom!=Room)')
loop=loop.replace('bool underside=CVar.', 'bool underside=!NRAIHooks.Active()&&CVar.').replace("bool under=CVar.GetCVar('nr_occluder_weakpoint').GetInt()==1", "bool under=!NRAIHooks.Active()&&CVar.GetCVar('nr_occluder_weakpoint').GetInt()==1")
loop=loop.replace('if(Clock<min(12,hit-18)){CommitAngle=AngleTo(p);Angle+=clamp(deltaangle(Angle,CommitAngle),-3.,3.);}else Angle=CommitAngle;',"if(NRAIDirector.Flag('nr_ai_occluder')&&self is 'LoopOccluder'){if(Clock<min(12,hit-18)){Angle+=clamp(deltaangle(Angle,AngleTo(p)),-3.,3.);CommitAngle=Angle;}else Angle=CommitAngle;}else{if(Clock<min(12,hit-18)){CommitAngle=AngleTo(p);Angle+=clamp(deltaangle(Angle,CommitAngle),-3.,3.);}else Angle=CommitAngle;}")
loop=loop.replace('NRRaveMix.Tick(self);','NRRaveMix.Tick(self);if(NRAIHooks.Muted(self)){A_StopSound(CHAN_VOICE);A_StopSound(5);}')
loop=loop.replace('*5.5;',"*(NRAIHooks.Active()?8.5:5.5);")
loop=loop.replace('Log("HEAD_ARMOUR_BLOCK");return 0;', 'Log("HEAD_ARMOUR_BLOCK");if(NRAIHooks.Active()){let d=NRAIDirector.Get();let b=d?d.FindOccluderBrain(self):null;if(b)b.OnHeadshotBaitHit();}return 0;')
visitor=(O/'base-trial-mobs.zs').read_text().replace('run.ActiveRoom!=Room', '(!NRAIHooks.Active()&&run.ActiveRoom!=Room)')
visitor=visitor.replace("  if((!NRAIHooks.Active()&&run.ActiveRoom!=Room)){", "  if(NRAIHooks.Visitor(self,p))return;\n  if((!NRAIHooks.Active()&&run.ActiveRoom!=Room)){")
visitor=visitor.replace('if(level.time<NoticeEnd){Angle+=clamp(deltaangle(Angle,AngleTo(p)),-3.,3.);','if(level.time<NoticeEnd){double aiYaw=NRAIHooks.Active()?atan2(AIGoal.Y-Pos.Y,AIGoal.X-Pos.X):AngleTo(p);Angle+=clamp(deltaangle(Angle,aiYaw),-3.,3.);')
visitor=visitor.replace('if(level.time<run.RoomEnteredAt+28)', 'if(!NRAIHooks.Active()&&level.time<run.RoomEnteredAt+28)')
# No attack timing edits; add sound-event hooks at existing contact/fire/service moments.
weapon=(O/'base-weapon.zs').read_text().replace('w.RoomTailAt=level.time+3;', 'NRAIDirector.EmitWeaponSound(self,false);w.RoomTailAt=level.time+3;').replace('w.Services++;', 'w.Services++;NRAIDirector.EmitServiceSound(self);')
with zipfile.ZipFile(B/'magmace-lit.pk3') as z:mace=z.read('magmace.zs').decode().replace('action void Strike(){','action void Strike(){NRAIDirector.EmitWeaponSound(self,true);')
# Repackage staged only. Earlier includes resolve these final lump versions in UZDoom.
for name,changes in [('interstitials.pk3',{'loop.zs':loop}),('visitor-contact.pk3',{'trial-mobs.zs':visitor}),('magmace-lit.pk3',{'weapon.zs':weapon,'magmace.zs':mace})]:
 p=T/name;q=p.with_suffix('.stage')
 with zipfile.ZipFile(B/name) as src,zipfile.ZipFile(q,'w',zipfile.ZIP_DEFLATED) as dst:
  for i in src.infolist():dst.writestr(i,changes.get(i.filename,src.read(i.filename)))
 os.replace(q,p)
p=T/'ai-r1.pk3';q=p.with_suffix('.stage')
with zipfile.ZipFile(q,'w',zipfile.ZIP_DEFLATED) as z:
 files=['ai-sound.zs','ai-squad.zs','ai-director.zs','ai-graph.zs','ai-integration.zs']
 for f in files:z.writestr(f,(P/f).read_bytes())
 z.writestr('MAPINFO','GameInfo { AddEventHandlers="NRAIDirector" }')
 z.writestr('CVARINFO','\n'.join('server bool '+n+' = '+v+';' for n,v in [('nr_ai_director','true'),('nr_ai_sound','true'),('nr_ai_squad','true'),('nr_ai_ambush','true'),('nr_ai_occluder','true'),('nr_ai_visitor','true'),('nr_ai_menace','true'),('nr_ai_crouch48','false')]))
os.replace(q,p)
# ZScript archives compile in order. Put mutually referencing Loop/Visitor/AI classes
# into the Loop compilation unit; keep every original include and model definition.
for name in ['loop-logic-v3.pk3','mobs.pk3']:
 p=T/name;q=p.with_suffix('.stage')
 with zipfile.ZipFile(B/name) as src,zipfile.ZipFile(q,'w',zipfile.ZIP_DEFLATED) as dst:
  for i in src.infolist():
   data=src.read(i.filename)
   if i.filename=='ZSCRIPT':
    if name=='loop-logic-v3.pk3':data+=b'\n#include "trial-mobs.zs"\n'+''.join(f'#include "{f}"\n' for f in files).encode()
    else:data=b'version "4.15.1"\n// trial-mobs.zs compiled with LoopMob and AI to resolve mutual types.\n'
   dst.writestr(i,data)
 os.replace(q,p)
# Preserve the current score bank and its meter boundary changes; feed menace mood.
p=T/'score-redo.pk3';q=p.with_suffix('.stage')
with zipfile.ZipFile(B/'score-redo.pk3') as src,zipfile.ZipFile(q,'w',zipfile.ZIP_DEFLATED) as dst:
 for i in src.infolist():
  data=src.read(i.filename)
  if i.filename=='ZSCRIPT':
   text=data.decode();text=text.replace('  // Mood controls layers only.', '  let ai=NRAIDirector(EventHandler.Find(\'NRAIDirector\'));if(current!=1000&&CVar.GetCVar("nr_ai_director").GetBool()&&CVar.GetCVar("nr_ai_menace").GetBool()&&ai&&ai.Menace)desired=ai.Menace.ScoreMood;\n  // Mood controls layers only.');data=text.encode()
  dst.writestr(i,data)
os.replace(q,p)
# Append to every route, including live, without dropping any entry.
for p in [*T.glob('*load*.json'),O/'live/load-order.json']:
 d=json.loads(p.read_text());changed=False
 if isinstance(d,dict):
  for v in d.values():
   if isinstance(v,list) and all(isinstance(n,str) for n in v) and 'combined.pk3' in v:
    if 'ai-r1.pk3' not in v:v.append('ai-r1.pk3');changed=True
 if changed:
  q=p.with_suffix('.stage');q.write_text(json.dumps(d,indent=2));os.replace(q,p)
# Shell launchers use their own literal arrays, not only JSON metadata.
for p in T.glob('*.sh'):
 s=p.read_text();base=s
 if 'magmace-lit.pk3' in s and 'ai-r1.pk3' not in s:
  s=s.replace('magmace-lit.pk3','magmace-lit.pk3 ai-r1.pk3') if "'magmace-lit.pk3'" not in s else s.replace("'magmace-lit.pk3'", "'magmace-lit.pk3' 'ai-r1.pk3'")
 if s!=base:
  q=p.with_suffix('.stage');q.write_text(s);q.chmod(p.stat().st_mode);os.replace(q,p)
print('Built AI overlays; timings preserved')

# NR_SEED builds get an acoustic graph from their actual generated metadata.
for src,dst in [('graph.py','ai_graph_codegen.py'),('seedgraph.py','build_ai_graph.py')]:shutil.copyfile(Path(__file__).parent/src,T/'levelgen'/dst)
for p in [T/'run.sh',T/'run-fork.sh']:
 s=p.read_text()
 if 'build_ai_graph.py' not in s:
  marker='  export NR_X=61'
  s=s.replace(marker,'  (ulimit -v 8388608; python3 "$PWD/levelgen/build_ai_graph.py" "$session" "$PWD")\n'+marker)
  s=s.replace('shells.pk3|stock-shells.pk3|generated-depths.pk3|chladni-drive.pk3)', 'shells.pk3|stock-shells.pk3|generated-depths.pk3|chladni-drive.pk3|ai-r1.pk3)')
  q=p.with_suffix('.stage');q.write_text(s);q.chmod(p.stat().st_mode);os.replace(q,p)
p=O/'live/chain.py';s=p.read_text()
if 'build_ai_graph.py' not in s:
 s=s.replace("   files=[str(run/Path(f).name)","   subprocess.run([PY,'-I','-B',str(build/'levelgen/build_ai_graph.py'),str(run),str(build)],check=True)\n   files=[str(run/Path(f).name)")
 s=s.replace("['shells.pk3','stock-shells.pk3','generated-depths.pk3','chladni-drive.pk3']", "['shells.pk3','stock-shells.pk3','generated-depths.pk3','chladni-drive.pk3','ai-r1.pk3']")
 q=p.with_suffix('.stage');q.write_text(s);os.replace(q,p)
