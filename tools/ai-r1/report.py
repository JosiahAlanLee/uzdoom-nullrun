from pathlib import Path
import json,re,shutil,subprocess,resource,hashlib,os
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3));O=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104/ai-r1');review=O/'review';review.mkdir(exist_ok=True)
# Use only the final explicitly recorded run, never count earlier/superseded diagnostics.
record=json.loads((O/'BOT-RUN.json').read_text());root=Path(record['root']);s=(root/'log-proof.txt').read_text();cases=[]
for i,name in enumerate(['hearing and search','rear sense','tokens and flank','bark/FOV fairness','cover retreat','ambush and lure','Occluder bands and leash','Visitor and menace'],1):
 checks=[dict(age=int(a),pass_=v=='1',name=n) for a,v,n in re.findall(r'AI_ASSERT test='+str(i)+r' age=(\d+) pass=(\d) name=([^\n]+)',s)]
 cases.append(dict(case=i,name=name,assertions=checks,assertions_pass=bool(checks) and all(x['pass_'] for x in checks)))
traces=[dict(age=int(a),room=int(r),menace=float(m),mean=float(n),backstage=int(b)) for a,r,m,n,b in re.findall(r'AI_TRACE age=(\d+) x=[^ ]+ y=[^ ]+ room=(\d+) menace=([\d.]+) mean=([\d.]+) backstage=(\d+)',s)]
roles=[int(x) for x in re.findall(r'NR_AI_BARK[^\n]* role=(\d+)',s)];breathers=[int(x) for x in re.findall(r'NR_AI_BREATHER_RETURN[^\n]* duration=(\d+)',s)];assert roles and all(x!=0 for x in roles),'Uncommitted bark';assert breathers and all(1575<=x<=3150 for x in breathers),'Breather duration';passed=sum(c['assertions_pass'] for c in cases);result=dict(cases=cases,passed_assertion_groups=passed,total=8,root=str(root),vm_abort='VM execution aborted' in s,bark_roles_committed=all(x!=0 for x in roles),breather_durations=breathers,trace_samples=len(traces),visitor_rooms=sorted(set(x['room'] for x in traces)),backstage_observed=any(x['backstage'] for x in traces),complete_3min_means=[min([x['mean'] for x in traces if x['age']>=6300] or [0]),max([x['mean'] for x in traces if x['age']>=6300] or [0])])
(O/'BOT-RESULTS.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
if (O/'CAPTURE.json').exists():
 r=Path(json.loads((O/'CAPTURE.json').read_text())['root']);shutil.copyfile(r/'with-audio.mp4',review/'ai-r1-current-score-90s.mp4')
 for n in ['visitor-door','armature-pack','occluder-wall']:shutil.copyfile(r/(n+'.png'),review/(n+'.png'))
