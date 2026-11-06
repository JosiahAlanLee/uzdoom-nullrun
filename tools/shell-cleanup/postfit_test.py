from pathlib import Path
import sys,resource,json
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3));O=Path(sys.argv[1]);sys.path[:0]=[str(O/'vendor'),str(O/'generator'),str(O/'builder')]
import shell_geometry,room_shells
TM={t['id']:t for t in json.loads((O/'builder/chunk_library.json').read_text())['templates']}
t=TM['SLICE_TIDAL_HUB'];blob,report=shell_geometry.fit((O/'before/SLICE_TIDAL_HUB_seed101.iqm').read_bytes(),t);a=shell_geometry.audit(blob,t)
assert a['passed'] and report['cleanup']['audit']['same']==0 and report['cleanup']['audit']['exact_opposite_coincident']==0
# Exercise the generator's hash-bound loader for every template/seed.
loaded=[]
for tid in room_shells.IDS:
 for seed in [101,202]:
  asset=room_shells.asset(O/'clean-shell-assets',tid,seed,TM[tid]);assert asset['origin_inside'];loaded.append(dict(template=tid,seed=seed,origin_inside=True,radius=asset['radius']))
(O/'POSTFIT-TEST.json').write_text(json.dumps(dict(report=report,audit=a,hash_bound_assets=loaded),indent=2));print('POSTFIT_PASS',a,len(loaded),flush=True)
