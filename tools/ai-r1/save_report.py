"""Verify actual native reload by clock rewind and restored AI state, not an EH callback.
The serialized observer emitted no WorldLoaded log on this reload.
"""
from pathlib import Path
import json,re,zipfile,sys
O=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104/ai-r1')
def analyze(root):
 root=Path(root);s=(root/'log-proof.txt').read_text();assert 'AI_FLAGS pass=1' in s and 'AI_MASTER_RESTORE pass=1' in s and 'Game saved.' in s
 states=re.findall(r'AI_SAVE_STATE tic=(\d+) hash=(-?\d+)',s);rewinds=[i for i in range(1,len(states)) if int(states[i][0])<int(states[i-1][0])];assert len(rewinds)==1,rewinds
 i=rewinds[0];before=states[i-1];restored=states[i];assert before[1]==restored[1]
 save=root/'saves/ai-proof.zds'
 with zipfile.ZipFile(save) as z:
  info=json.loads(z.read('info.json'));saved=z.read('map61.map.json').decode()
 types=['NRAIDirector','NRSensorMemory','NRVisitorStalkerBrain','NRMenaceGauge'];assert all('"classtype":"'+n+'"' in saved for n in types)
 assert info['Current Map']=='MAP61';assert 'VM execution aborted' not in s
 result=dict(mode='save',root=str(root),before=before,restored=restored,state_hash_equal=True,clock_rewind=True,serialized_types=types,flags_pass=True,method='native save archive plus actual load clock rewind and equal AI memory/identity/LKP hash')
 (O/'CONTROL-save.json').write_text(json.dumps(result,indent=2));return result
if __name__=='__main__':print(analyze(sys.argv[1]))
