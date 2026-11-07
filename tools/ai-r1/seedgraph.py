from pathlib import Path
import sys,json,zipfile,os
import runpy
generate=runpy.run_path(str(Path(__file__).with_name('ai_graph_codegen.py')))['generate']
root=Path(sys.argv[1]);trial=Path(sys.argv[2]);p=root/'ai-r1.pk3';q=p.with_suffix('.stage')
with zipfile.ZipFile(trial/'ai-r1.pk3') as src,zipfile.ZipFile(q,'w',zipfile.ZIP_DEFLATED) as dst:
 for i in src.infolist():dst.writestr(i,generate(json.loads((root/'generated-metadata.json').read_text())) if i.filename=='ai-graph.zs' else src.read(i.filename))
os.replace(q,p)
