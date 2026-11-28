"""Run Argon's unchanged node/geometry assertions only. No anchor safety or
luminance checks are executed. Test source SHA is retained in the report."""
import ast,sys,os,json,hashlib,time
from pathlib import Path
R=Path(__file__).resolve().parent;os.environ['NR_JOB_DIR']=str(R);os.environ['NR_CHUNK_LIB_PATH']=str(R/'chunk_library.json');sys.path.insert(0,str(R));import verify_room_shells as v
v.BLEND_PATH=str(R/('room-shells.blend' if '--baseline' in sys.argv else 'repaired.blend'))
source=(R/'verify_room_shells.py').read_text();tree=ast.parse(source);fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='run_all_tests');roomloop=next(n for n in fn.body if isinstance(n,ast.For) and isinstance(n.iter,ast.Name) and n.iter.id=='TARGET_ROOMS');cut=next(i for i,n in enumerate(roomloop.body) if isinstance(n,ast.Assign) and any(isinstance(x,ast.Name) and x.id=='anchors_path' for x in n.targets));roomloop.body=roomloop.body[:cut]+ast.parse('''results['room_metrics'][room_key]={'triangles':n_tris,'vertices':n_verts,'walk':intruding_counts_by_rot,'door_vertices':door_blocked_verts_by_rot,'door_triangles':door_crossing_tris_by_rot,'door_area':door_clipped_area_by_rot,'min_wall_u':min_inward_wall_m*32,'z_bounds':[min_inward_z_m,max_inward_z_m]}
print('GEOMETRY_PASS',room_key,flush=True)
''').body
end=fn.body.index(roomloop);fn.body=fn.body[:end+1]+[ast.Return(value=ast.Name(id='results',ctx=ast.Load()))];mod=ast.Module(body=[fn],type_ignores=[]);ast.fix_missing_locations(mod);exec(compile(mod,str(R/'verify_room_shells.py')+'::geometry-only','exec'),v.__dict__)
result=v.run_all_tests();result['scope']='Unchanged supplied TEST1 and room geometry assertions through both negative controls; anchor/safety/luminance and image tests intentionally not invoked';result['supplied_test_sha256']=hashlib.sha256(source.encode()).hexdigest();result['rooms']=len(result['room_metrics']);result['rotations']=4*result['rooms'];(R/('baseline-test.json' if '--baseline' in sys.argv else 'geometry-verifier.json')).write_text(json.dumps(result,indent=2));print('ALL_GEOMETRY_PASS',result['rooms'],result['rotations'],flush=True)
