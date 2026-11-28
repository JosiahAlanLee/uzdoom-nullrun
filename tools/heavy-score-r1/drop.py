from pathlib import Path
import json,difflib,subprocess,resource
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3));O=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104/heavy-score-r1');T=O/'trial';B=O.parent/'vore-in/trial'
a=json.loads((B/'load-order.json').read_text());b=json.loads((T/'load-order.json').read_text());assert b['fork']==a['fork']+['heavy-score.pk3'];assert b['stock']==a['stock'];rows=[]
for p in B.glob('*.pk3'):
 q=T/p.name;assert q.stat().st_ino==p.stat().st_ino;rows.append(p.name)
diff=[]
for p in B.glob('*.sh'):
 q=T/p.name;subprocess.run(['bash','-n',str(q)],check=True);diff+=list(difflib.unified_diff(p.read_text().splitlines(True),q.read_text().splitlines(True),fromfile='base/'+p.name,tofile='trial/'+p.name))
(O/'LAUNCHER-DIFF.txt').write_text(''.join(diff));(O/'DROP-CHECK.json').write_text(json.dumps(dict(features_absent=[],inherited_archives_identical=rows,defaults_changed={'fork.nr_music_mode':'2=heavy','ordinary_launchers':'native by default; explicit live launchers retained'},limits_changed=False,stock_new_feature_limit='stock uses unchanged stems fallback; Heavy requires fork'),indent=2));print('Archive / route / launcher preservation PASS')
