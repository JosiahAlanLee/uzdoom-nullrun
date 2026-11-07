"""Run the existing ordinary-launcher wave checks with a playtest watchdog."""
from pathlib import Path
import os,sys,subprocess,threading,time,signal,runpy
O=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104/ai-r1');original=subprocess.Popen
class Watched(original):
 def __init__(self,cmd,*args,**kwargs):
  super().__init__(cmd,*args,**kwargs)
  if kwargs.get('start_new_session') and any(str(x).endswith(('run.sh','run-fork.sh')) for x in cmd):
   def watch():
    while self.poll() is None:
     if Path('/home/echevarian/dev/shared/PLAYTEST-IN-PROGRESS').exists():
      try:os.killpg(self.pid,signal.SIGKILL)
      except ProcessLookupError:pass
      return
     time.sleep(.2)
   threading.Thread(target=watch,daemon=True).start()
subprocess.Popen=Watched;sys.argv=[str(Path(__file__).parents[1]/'arms-r4/plain.py'),str(O),*sys.argv[1:]];runpy.run_path(sys.argv[0],run_name='__main__')
# Record the generated graph actually supplied by the ordinary NR_SEED launcher.
if os.environ.get('NR_SEED'):
 import json,hashlib,zipfile
 sessions=[p for p in (O/'trial').glob('session-*') if (p/'ai-r1.pk3').exists() and (p/'generated-metadata.json').exists()]
 assert sessions,'No generated NR_SEED graph';session=max(sessions,key=lambda p:p.stat().st_mtime)
 meta=json.loads((session/'generated-metadata.json').read_text());assert int(meta['61']['seed'])==int(os.environ['NR_SEED'])
 with zipfile.ZipFile(session/'ai-r1.pk3') as z:graph=z.read('ai-graph.zs');assert b'level.levelnum==61' in graph
 record=dict(seed=int(os.environ['NR_SEED']),session=str(session),graph_sha256=hashlib.file_digest((session/'ai-r1.pk3').open('rb'),'sha256').hexdigest(),maps={k:len(v['sidecar']['rooms']) for k,v in meta.items()})
 (O/'SEED-GRAPH-PROOF.json').write_text(json.dumps(record,indent=2))
 from shutil import copyfile
 dest=O/'evidence'/('seed'+os.environ['NR_SEED']+'-fork');dest.mkdir(parents=True,exist_ok=True)
 for name in ['native.wav','engine.log','game.log','plain-player-view.png']:
  q=dest/(name+'.stage');copyfile(O/'evidence/plain-fork'/name,q);os.replace(q,dest/name)
 record['audio_evidence']=str(dest);(O/'SEED-GRAPH-PROOF.json').write_text(json.dumps(record,indent=2))
