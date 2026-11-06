from pathlib import Path
import sys,shutil
O=Path(sys.argv[1]);D=O/'builder';src=Path(__file__).resolve().parent
for n in ['cleanup.py','fast_audit.py']:shutil.copy2(src/n,D/n)
p=D/'build_room_shells.py';s=p.read_text();hook='''def cleanup_export_iqm(filepath):
    """Post-export visible-surface cleanup. Never offsets geometry or changes UVs.

    Runs outside Blender so its Python version does not constrain Shapely wheels.
    Configure NR_SHELL_CLEANUP_PYTHON to a Python with NumPy/Shapely2.1+.
    Returns the real output counts for the export metadata. See CLEANUP.md.
    """
    import subprocess, sys
    python = os.environ.get("NR_SHELL_CLEANUP_PYTHON", "/home/echevarian/miniconda3/envs/hydrapy/bin/python")
    env = dict(os.environ, OPENBLAS_NUM_THREADS="1", PYTHONDONTWRITEBYTECODE="1")
    result = subprocess.run([python, "-B", os.path.join(os.path.dirname(__file__), "cleanup.py"), filepath, CHUNK_LIB_PATH], env=env, check=True, text=True, stdout=subprocess.PIPE)
    return json.loads(result.stdout)


'''
if 'def cleanup_export_iqm' not in s:s=s.replace('def export_iqm_v2(static_obj, filepath: str) -> dict:',hook+'def export_iqm_v2(static_obj, filepath: str) -> dict:')
s=s.replace('return {"vertices": num_verts, "triangles": num_tris, "submeshes": num_meshes, "bytes": filesize}', 'cleanup = cleanup_export_iqm(filepath)\n    return {"vertices": cleanup["output_vertices"], "triangles": cleanup["output_triangles"], "submeshes": num_meshes, "bytes": os.path.getsize(filepath), "cleanup": cleanup}')
s=s.replace('"/home/echevarian/dev/shared/codex/room-shells-r3-20261105"','os.path.join(os.path.dirname(__file__), "builder-output")').replace('"/home/echevarian/dev/shared/deepseek/nullrun-cistern-chunks-20261102/chunk_library.json"','os.path.join(os.path.dirname(__file__), "chunk_library.json")');p.write_text(s);compile(s,str(p),'exec');print(p)
