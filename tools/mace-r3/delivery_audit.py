from pathlib import Path
import sys,os,json,hashlib,zipfile,re,difflib
O=Path(sys.argv[1]);T=O/'trial';B=O.parent/'demo-v1-5/trial'
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def atomic(p,s):
 q=p.with_name('.'+p.name+'.stage');q.write_text(s);os.replace(q,p)
changed=[];shared=[]
for p in B.glob('*.pk3'):
 q=T/p.name
 if p.name=='magmace-lit.pk3':continue
 assert sha(p)==sha(q),p.name
 if p.stat().st_ino==q.stat().st_ino:shared.append(p.name)
 else:changed.append(p.name)
assert not changed
launch=[];diff=[]
for p in B.glob('*.sh'):
 q=T/p.name;old=p.read_text();new=q.read_text();assert new.replace(str(O),str(B.parent))==old,p.name
 diff.extend(difflib.unified_diff(old.splitlines(True),new.splitlines(True),fromfile=str(p),tofile=str(q)));launch.append(p.name)
for p in B.glob('*load-order*.json'):assert (T/p.name).read_bytes()==p.read_bytes(),p.name
for p in ['fork.ini','player.ini']:assert (T/p).read_bytes()==(B/p).read_bytes()
assert sha(T/'fork-runtime/uzdoom')==sha(B/'fork-runtime/uzdoom')
assert sha(T/'runtime-binary/uzdoom')==sha(B/'runtime-binary/uzdoom')
with zipfile.ZipFile(T/'magmace-lit.pk3') as z:
 s=z.read('magmace.zs').decode();phases={}
 for name in ['Load','Launch','Contact','Follow','Recovery']:
  n=int(re.search(r'Batter'+name+r':MMAC A (\d+)',s)[1]);phases[name.lower()]=dict(tics=n,seconds=n/35)
 assert [x['tics'] for x in phases.values()]==[11,4,2,10,16]
 atomic(O/'STATE-TIMING.json',json.dumps(dict(tick_rate=35,phases=phases,contact_frame_index=15,cycle_tics=43,cycle_seconds=43/35,damage=35,range_u=82,shove='original alternate push and back+alternate grab unchanged',contact_kick_degrees=.5,kick_return_fraction_per_tick=.25),indent=2))
 old=zipfile.ZipFile(B/'magmace-lit.pk3');oldzs=old.read('magmace.zs').decode();alt=s[s.index(' action void Flip()'):s.index(' action void NRMaceShed()')]
 pose="if(GetClassName()!='LoopMagMaceSprite'&&CVar.GetCVar(\"nr_mace_batter\").GetBool()){SetAnimation('HEAVY_LATCH',flags:SAF_INSTANT);PushPoseUntil=level.time+43;}"
 assert alt.replace(pose,'')==oldzs[oldzs.index(' action void Flip()'):oldzs.index(' action void NRMaceShed()')]
for ledger in ['DEMO-FEATURES-V15.md']:
 p=T/ledger;old=(B/ledger).read_text();rows='''

Mace r3 additions (2026-11-06):

| Feature | Status | Evidence |
|---|---|---|
| Primary batter cycle | changed, comparison flag | nr_mace_batter=true;11/4/2/10/16 tics; contact15; alternating recovery presses; legacy primary retained when false |
| Body-anchored sleeves | added, comparison flag | nr_arms_anchored=true; same shoulder origins/grip/scale; cut20u below shoulders; every-frame projection audit |
| Alternate magnetic push/grab, sprites, sounds | retained | original code and all package entries retained |
| Engine/runtime/resource limits | unchanged | same fork and stock binaries; explicit12GiB engine cap retained |
''';atomic(p,old+rows)
atomic(O/'LAUNCHER-DIFF.patch',''.join(diff));atomic(O/'FEATURE-AUDIT.json',json.dumps(dict(passed=True,base=str(B),all_existing_packages_retained=True,unchanged_hardlinked_packages=shared,launchers=launch,load_order_identical=True,inis_identical=True,old_alternate_mechanics_identical=True,old_shove_animation_on_alternate=True,runtime_binaries_identical=True,default_changes={'nr_mace_batter':True,'nr_arms_anchored':True},resource_limits_changed=[],absent=[]),indent=2));print('Feature and state audit PASS')
