"""Run the existing ordinary-launcher wave checks with a playtest watchdog."""
from pathlib import Path
import os,sys,subprocess,threading,time,signal,runpy
O=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104/env-layers-r1');original=subprocess.Popen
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
