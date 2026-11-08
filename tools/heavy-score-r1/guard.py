"""Own-process playtest watchdog; never signals another job or personal runtime."""
from pathlib import Path
import os,signal,threading,time
MARKER=Path('/home/echevarian/dev/shared/PLAYTEST-IN-PROGRESS')
def install(Session):
 os.environ.update(__GL_SHADER_DISK_CACHE='1',__GL_SHADER_DISK_CACHE_PATH='/home/echevarian/dev/shared/codex/nullrun-combined-20261104/heavy-score-r1/graphics-cache')
 original=Session.__init__
 def init(self,*args,**kwargs):
  def watch():
   while True:
    p=getattr(self,'p',None)
    if p is not None:
     if p.poll() is not None:return
     if MARKER.exists():
      print('PLAYTEST_INTERRUPT: stopping only own engine '+str(p.pid),flush=True)
      try:os.killpg(p.pid,signal.SIGTERM if os.environ.get('NR_V14_LIVE')=='1' else signal.SIGKILL)
      except ProcessLookupError:pass
      return
    time.sleep(.2)
  threading.Thread(target=watch,daemon=True).start();original(self,*args,**kwargs)
 Session.__init__=init
