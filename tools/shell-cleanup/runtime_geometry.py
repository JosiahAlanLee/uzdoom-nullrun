"""Run the unchanged packed-runtime triangle/volume audit on final IQMs."""
import sys,os,json,resource,concurrent.futures
from pathlib import Path
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
O=Path(sys.argv[1]);sys.path[:0]=[str(O/'vendor'),str(O.parent/'shells-r5/trial/levelgen')]
import shell_geometry
TM={t['id']:t for t in json.loads((O/'builder/chunk_library.json').read_text())['templates']}
NONZERO={t['id'] for t in TM.values() if t['floor_z_u']}
for t in TM.values():
 floor=t['floor_z_u'];t['ceiling_z_u']-=floor;t['floor_z_u']=0
 for sock in t['sockets']:sock['floor_z_u']=sock.get('floor_z_u',floor)-floor
def run(p):
 a=shell_geometry.audit(p.read_bytes(),TM[p.name.split('_seed')[0]]);return dict(file=p.name,**a)
if __name__=='__main__':
 rows=[]
 files=sorted((O/'after').glob('*.iqm'))
 with concurrent.futures.ProcessPoolExecutor(max_workers=4) as pool:
  for r in pool.map(run,files):rows.append(r);print(r,flush=True);(O/'RUNTIME-GEOMETRY.json').write_text(json.dumps(rows,indent=2))
 assert all(r['passed'] for r in rows)
