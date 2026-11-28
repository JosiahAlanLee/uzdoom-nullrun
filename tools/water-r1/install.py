from pathlib import Path
import os,json,zipfile,hashlib
O=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104/water-r1');T=O/'trial';B=O/'engine/build';writes=[]
def install(p,b,mode=None):
 links=p.stat().st_nlink if p.exists() else 0;q=p.with_name(p.name+'.water-stage');q.write_bytes(b)
 if mode:q.chmod(mode)
 os.replace(q,p);writes.append(dict(path=str(p),previous_links=links,sha256=hashlib.sha256(b).hexdigest()))
data=(B/'uzdoom').read_bytes();old=b'$ORIGIN:/home/echevarian/dev/shared/codex/nullrun-engine-fork-20261102/env/lib\0';new=b'$ORIGIN/lib\0';assert data.count(old)==1;install(T/'fork-runtime/uzdoom',data.replace(old,new+b'\0'*(len(old)-len(new))),0o755)
for p in B.glob('*.pk3'):install(T/'fork-runtime'/p.name,p.read_bytes())
with zipfile.ZipFile(T/'fork-runtime/uzdoom.pk3') as z:assert z.read('shaders/pp/water.fp')==Path('wadsrc/static/shaders/pp/water.fp').read_bytes()
(O/'INSTALL.json').write_text(json.dumps(writes,indent=2));print('Installed release fork; RPATH $ORIGIN/lib; exact shader in engine resources')
