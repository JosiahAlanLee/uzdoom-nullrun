"""Summarize final native telemetry; no simulated-design results are counted."""
from pathlib import Path
import json,re,math
O=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104/ai-r1');root=Path(json.loads((O/'BOT-RUN.json').read_text())['root']);case=1;fair=[];slots={};covers=0;firstslot=None
for line in (root/'log-proof.txt').open():
 if line.startswith('AI_CASE_DONE'):case+=1
 if case==3 and line.startswith('AI_SLOT'):
  kv=dict(re.findall(r'(\w+)=([^ ]+)',line));tic=int(kv['tic']);firstslot=tic if firstslot is None else firstslot;role=int(kv['role']);id=kv['id']
  if role in [3,4] and kv['token']=='0':
   r=slots.setdefault(id,dict(first_committed_sample=tic,first_arrival_sample=None));dist=math.hypot(float(kv['x'])-float(kv['goalx']),float(kv['y'])-float(kv['goaly']))
   if dist<24 and r['first_arrival_sample'] is None:r['first_arrival_sample']=tic;r['arrival_delay_sampled_tics']=tic-r['first_committed_sample']
 if case==4 and line.startswith('AI_FAIR'):fair.append({k:int(v) for k,v in re.findall(r'(\w+)=(-?\d+)',line)})
 if case==5 and line.startswith('NR_AI_COVER'):covers+=1
result=dict(root=str(root),flank_slots=slots,observed_contact_frames=len(fair),bad_contact_frames=sum(x['bad'] for x in fair),minimum_found_lead_tics=min(x['found'] for x in fair),minimum_first_fov_lead_tics=min(x['seen'] for x in fair if x['seen']!=999),minimum_rear_cue_lead_tics=min(x['cue'] for x in fair if x['rear']),cover_reactions=covers,cover_repetitions=30)
(O/'ACCEPTANCE-DETAIL.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
