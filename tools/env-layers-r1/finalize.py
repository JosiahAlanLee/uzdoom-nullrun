from pathlib import Path
import json,hashlib,os,shutil,resource,subprocess
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3));O=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104/env-layers-r1');T=O/'trial';B=O.parent/'zfight-r2/trial'
def load(n):return json.loads((O/n).read_text())
r=load('RESULTS.json');a=load('PLAIN-AUDIO.json');counts=load('FACILITY-COUNTS.json');assert len(a)==2 and all(v['wave_writer'] and v['audio_rms']>.0001 and v['shots']>0 and not v['script_error'] for v in a)
live=load('CAPTURE-fork-seed1.json');assert live['exit']==0 and live['nonzero_rms']>.0001 and not live['script_errors']
review=load('NATIVE-REVIEW.json');root=Path(review['root']);snap=load(str(root/'build.sha256.json')) if False else json.loads((root/'build.sha256.json').read_text());assert snap['env-layers.pk3']==hashlib.file_digest((T/'env-layers.pk3').open('rb'),'sha256').hexdigest()
lines=['# Environment layers r1','', 'Candidate available at trial/. Native captures are controlled player-eye views, not an unassisted playthrough. Both plain native launchers received real movement/fire input with private Wave File Writer.','', '## Facility and material results','']
for m,c in counts.items():lines.append(f"MAP{m}, seed{c['seed']}: {c['rooms']} rooms, {c['fittings']} fittings; types {c['types']}; states {c['states']}.")
lines+=['',f"Native MAP61 fitting actors: {r['native_lamps']}; types {r['types']}; states {r['states']}. All12 shell kinds share the kit skin; all72 default/alt IQMs and every MODELDEF remain byte-identical to the base. Separate screen materials are retained.",'', '| Room/template | Baseline median/p05 | Both layers median/p05 | Gate |','|---|---:|---:|---|']
for x in r['rooms']:lines.append(f"| {x['room']}: {x['template']} | {x['off']['median']:.1f}/{x['off']['p05']:.1f} | {x['both']['median']:.1f}/{x['both']['p05']:.1f} | {'PASS' if x['both']['gate'] else 'FAIL'} |")
lines+=['', 'Every native SDL_GL_SwapWindow is counted, including passive image readback overhead. Native1920x1080; first2s of each7s state excluded. RESULTS.json also records lamps-only and growth-only measurements. Twenty original1080p PNGs are in review/, named room<index>-off/lamps/growth/both; CLOSEUP-REVIEW.json maps delivered indices to actual room ids and close-up poses; NATIVE-REVIEW.json records the wider benchmark.','', 'Facility state and growth bakes were regenerated on the real base metadata. All source negative controls pass. Outside fungal mass0; wall/damp enrichment and portal connectivity pass. DENSITY-REGISTRATION.json proves that direct UV Y follows the bake; the sketch incorrectly flipped it. Actual NR_SEED7 generator hook produces its own facility-state.json, bakes and runtime packages (SEED7-PROOF.json; build verified, not claimed as a native seed7 playthrough).','', 'Lamp layer: all five palette types and on/aged/dead/warmup. Original world lamp actors/args are retained, with42-tic fades and off restoration; new fitting lights start dark and fade in. Warmup uses each fitting’s30–90s duration. No oscillator/flicker. White player-lamp contribution is retained; narrow-amber sodium gets per-light85% desaturation in the fork specular path. Growth: static world-space triplanar material, softer low-contrast branching, damp felt and subtle salt; original normal/specular maps preserved. No added geometry.','', '## Verification and preservation','', 'Release GL/Vulkan engine build and native ZScript compile on fork/stock pass. Native GL stills/FPS and both Wave File Writer launcher checks pass unless a room is marked FAIL above. Audio records: PLAIN-AUDIO.json and AUDIO.log. Actual default live fork route: AUDIO-LIVE.log / CAPTURE-fork-seed1.json. No safety/luminance runs or retained videos in this task.','', 'DROP-CHECK.json / LAUNCHER-DIFF.txt: every inherited base archive and route entry retained in order; only environment packages appended, generator hook added and fork runtime changed. Shell zfight cleanup, arms, all weapon routes, creatures, maps, score, screens and existing cvars retained. Features ABSENT versus zfight-r2: none.','', 'Defaults added: nr_env_lamps=1, nr_env_growth=1, nr_env_growth_strength=0.65. Limits unchanged12GiB engine and8GiB soft12GiB hard analysis/host. All changed packages and runtime files replaced by staged rename; no write through hardlinks.','', '## Open','', 'Diagnostic PROBE-RUN.json and uniform/field/world PNGs confirm native shell material binding, environment controls and spatial density sampling. Dry views intentionally remain subtle.\n\nStock renders lamp states but does not support the fork’s new growth/spectral viewpoint uniform; it retains the inherited shell material. Full LPS desaturation currently covers specular materials; unmodified basic/PBR lighting paths keep RGB hue only. The inherited bank has a gate hum, not a ballast cue, so no ballast hum was substituted. Future vertically stacked rooms need density slices rather than the current2D macro field. Room ambient lighting is retained; a dead fitting emits zero dynamic light without removing the inherited ambient layer.','', '## OBJECTIONS','', 'None. No inherited feature was removed or downgraded.']
s='\n'.join(lines)+'\n'
for p in [O/'OPEN.md',O/'REVIEW.md',O/'VERIFIED.md',T/'OPEN.md',T/'REVIEW.md']:
 q=p.with_name(p.name+'.stage');q.write_text(s);os.replace(q,p)
ledger='''# Environment feature ledger versus zfight-r2

All inherited ledger rows remain present; DROP-CHECK.json proves ordered archive preservation.

| Row | Status | Evidence |
|---|---|---|
| All zfight-r2 features, meshes, variants, score, weapons and routes | present | archive identity / ordered route check |
| Per-seed facility state and graph-constrained growth bake | added | FACILITY-COUNTS, GROWTH.log, SEED7-PROOF |
| Five lamp types and four states | added | native ENV_LAMP records and20 stills |
| Static triplanar felt/mycelium on all kit shell skins | added on fork | custom material and review PNGs |
| Stock growth / sodium spectral shader | unavailable new fork feature | stock retains base material and lamp RGB states |
| nr_env_lamps / nr_env_growth / strength | new defaults1 /1 /0.65 | CVARINFO |
| Engine/host limits | unchanged |12GiB /8GiB soft12GiB hard |
| Features ABSENT versus base | none | DROP-CHECK |
'''
p=T/'DEMO-FEATURES-ENV-R1.md';q=p.with_suffix('.stage');q.write_text(ledger);os.replace(q,p)
# Keep only newly created launcher sessions outside the shipped trial.
for p in T.glob('session-*'):
 if p.is_dir() and not (B/p.name).exists():
  dst=O/'evidence/trial-sessions'/p.name;dst.parent.mkdir(parents=True,exist_ok=True)
  if not dst.exists():shutil.move(str(p),dst)
base={line.split('  ',1)[1]:line.split('  ',1)[0] for line in (B/'SHA256SUMS').read_text().splitlines()};sums=[]
for p in sorted(T.rglob('*')):
 if not p.is_file() or p.is_symlink() or p.name=='SHA256SUMS':continue
 rel=str(p.relative_to(T));b=B/rel;h=base[rel] if rel in base and b.exists() and p.stat().st_ino==b.stat().st_ino else hashlib.file_digest(p.open('rb'),'sha256').hexdigest();sums.append(h+'  '+rel)
p=T/'SHA256SUMS';q=p.with_suffix('.stage');q.write_text('\n'.join(sums)+'\n');os.replace(q,p)
(O/'STATUS.json').write_text(json.dumps(dict(outcome='done' if r['pass_'] else 'partial',fps_gate=r['pass_'],stills=20,audio_both_pass=True,features_absent=[],stock_growth=False),indent=2));print(s)
