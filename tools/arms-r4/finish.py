"""Write the review ledger and checksum the actual delivered candidate."""
from pathlib import Path
import hashlib, json, os, subprocess, sys, resource
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))

out=Path(sys.argv[1]);trial=out/'trial';base=out.parent/'demo-v1-6-rc2/trial'
audit=json.loads((out/'RIG-AUDIT.json').read_text())
metrics=json.loads((out/'METRICS.json').read_text())
fits=json.loads((out/'FIT.json').read_text())
audio=json.loads((out/'PLAIN-AUDIO.json').read_text())
poses=json.loads((out/'POSE-TARGETS.json').read_text())
inheritance=json.loads((out/'INHERITANCE.json').read_text())
with (trial/'magmace-lit.pk3').open('rb') as f:overlay_sha=hashlib.file_digest(f,'sha256').hexdigest()
assert all(r['weapon_overlay_sha256']==overlay_sha and r['current_score'] for r in audio)
commit=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
mode=(out/'REVIEW-MODE.txt').read_text().strip()
music=(out/'review/clip-music-check.txt').read_text()
assert 'RESULT: PASS' in music
disk=subprocess.check_output(['du','-sh',str(base),str(trial)],text=True)
(out/'DISK-USAGE.txt').write_text(disk)
def atomic(path,text):
    stage=path.with_name(path.name+'.stage')
    stage.write_text(text);os.replace(stage,path)

opening='''# Arms r4 playtest

The candidate launches, but **the proper weapon-hold goal remains incomplete**.
The grey tubes and added upper-arm skin are gone. The original v3 forearms and
hands keep their size and rigid segment shapes. The gun stock/grip geometry at
the inherited scale does not meet both fixed palms in the required ready pose;
the player-eye stills show the resulting low weapons and grip gaps. The mace
also has a measured carry-grip error. These are defects, not visual approval.

The trial is available for review; promotion remains Josiah's decision.
'''
proof='\n## Verification\n\n'
for r in audio:
    proof+=f"- {r['launcher']}: MAP61 ordinary keyboard startup/walk/fire smoke, private Wave File Writer; RMS {r['audio_rms']:.6f}, {r['audio_seconds']:.2f}s audio, shots {r.get('shots',0)}. Passive SDL automation only; no extra game package or ini.\n"
proof+='''
The fork smoke uses the documented NR_NATIVE_MUSIC=1 fallback; its default
main launcher still selects the inherited live score. Live Rack/Pd was not
run in this arm-only round.

The ordinary-input smokes are not full wins or a subjective playtest. They use
passive SDL input/swap instrumentation and blocked physical audio endpoints;
no observer game package, fixture, game-clock override or extra ini loads.
Headless-only graphics flags disable VSync/background pause and cap60fps;
this is not a certification of the default physical-display configuration.
The engine address-space cap remains 12 GiB; analysis hosts remain at 8 GiB.

The 1920x1080 ready sheet and movie use a private MAP70 pose lab. It fixes the
camera, gives/selects weapons, removes NPCs and unregisters LoopRun only in
that fixture so an empty room cannot lock attacks as a completed level. A
private copy of the current score script routes MAP70 to the unchanged field61
audio. This fixture and score copy are not loaded by the delivered launchers.
The lab is diagnostic evidence, not an unassisted combat playthrough.

The native movie samples real-time gameplay at20fps (four encoder threads,
within the8GiB analysis cap). It includes overhand and recovery-repeat swings, contact at
tic15, and all three Transit selectors firing with native SFX. Music is the
current merged field61 score; clip-music-check.py passes. No safety or luminance
analysis was run in this round. The Mac rendered the held-pose studio sheet.
The final gun recoil encoding was corrected after that render; HOLD geometry
and the rendered ready pose are unchanged apart from IQM quantization.

## Rig measurements

See MEASUREMENTS.md, RIG-AUDIT.json and PER-FRAME-ANGLES.json for every action
and animation frame. These inspect the packed files, not authoring intentions.
All 37,471 arm/hand vertices per model match canonical v3 bone-local skin
within 0.000003 u; all use one bone influence. No sleeve or upper-arm mesh was
added. Every anatomical segment stays within 1% of rest length; every measured
elbow/wrist stays within the requested joint limits. Shoulder displacement is
zero in the authored animations. The minimum 1080p/720p cut margins and all
action-specific extrema are in the measurement table.

The two shoulder points are (-6,-2,-8) and (6,-2,-8) HUD units. Upper-arm and
forearm lengths are 14.798649 and 12.959998 u. V3 supplies hands/forearms
only; the unskinned upper-arm length and two shoulder anchors are explicit
authoring conventions, not additional skin geometry. Elbow angle is the inside angle,
180 degrees straight. The rule 'within 15 degrees of the same value' is
measured about a shared reference, allowing a 30-degree total span.

The rigid forearm can pronate about its axis; the reported sideways elbow and
wrist angles are local anatomical hinge measurements. Shoulder-pole rotations
are recorded in authoring diagnostics. The audit is not a clinical motion study.

## Weight and pose reference

POSE-TARGETS.md/JSON compares ready/load/pump poses with POSE-REFERENCE.md.
Gun recoil measures 2.5u camera-back, 6 degrees muzzle rise and .302s return.
The two modeled pumps travel 4.5u. Raise is .400s; lower approximately .314s;
bob is 1.5x with a 75ms lag. A stock is a derived rear-envelope anchor, not a
certified cheek/comb contact. The Model74 support elbow at pump peak misses
the 110–130 target; the mace lead elbow at load and neutral-wrist ready target
also miss. Their values are reported, not counted as passes.

## Defaults and preserved features

New nr_fixed_arms=true selects the fixed-anchor HUD feel and reference
raise/lower/recoil values. In this mode directional root yaw/roll/translation
sway is constrained to shoulder-line pitch; those old root signals are exposed
by nr_fixed_arms=false for comparison. That comparison moves the whole rig and is outside the fixed-
anchor guarantee; it still never scales an arm. Fixed-mode reference raise/recoil values bypass those old
feel sliders. Near-wall folding remains, about the shoulder line, without
scaling an arm. Free service/reach gestures are bounded in joint space to
keep the original v3 cuts off-screen. Mechanics, sounds and state clocks stay.

Model74 remains default2; original1 and ergonomic3 remain selectable. Mace
alternate shove, horizontal repeat, sprite route and all weapon/audio assets
remain. The inherited mechanism fist and sprite fallback are still 2D routes
and have no common 3D arm rig. That requested coverage is incomplete.

Only magmace-lit.pk3 differs among gameplay packages. INHERITANCE.json proves
unchanged load orders, no removed ZIP entries, and launcher equality after
the required own-folder path rebase. Occluder, creatures and current score
packages/bank are unchanged. All eight base packages and the bank remain
hardlinks. No engine binary, music, creature, damage/ammo rule or resource cap
changed. The obsolete tube-toggle handler is empty because its geometry was
explicitly rejected; its existing cvar remains for compatibility.
'''
proof+=f"\nSource commit: {commit}. Movie runtime: {mode}.\n\nIncremental trial disk (base counted first):\n\n```\n{disk}```\n"
atomic(out/'PLAYTEST.md',opening+proof)
open_text='''# Open

The candidate is partial. Do not treat the skeleton audit as a proper-hold pass.

## Natural-size weapon fit

STOCK-FIT.json contains the derived rear anchor, shoulder-to-socket distances
and maximum geometric reach. Seating a rear envelope at the shoulder never
moves or stretches a hand to hide the error. Model74's left socket is 37.696u
away; the absolute grasp reach is only 32.807u (4.889u short). Its stock/foregrip
layout needs revision to fit this canonical rig at the inherited grip radius.
The other weapons also miss the chosen fixed ready palms. The original has a
rear envelope rather than a conventional shoulder stock.

| Weapon | Left/right carry socket error u |
|---|---|
'''
for fit in fits:
    open_text+=f"| {fit['weapon']} | {fit['fit_errors_u']['L']:.4f}/{fit['fit_errors_u']['R']:.4f} |\n"
open_text+='''
Next work: revise weapon grip/foregrip/stock geometry or author a demonstrably
fitting pose within the same rig bounds. Do not enlarge, stretch or move the
shoulders to disguise the mismatch. A socket label alone cannot fix the mesh.

## Anchor convention

V3 has no upper-arm skin or shoulder joint. The 14.798649u unskinned upper
link and shoulders at(+/-6,-2,-8) are explicit authored choices. They remain
fixed across all four weapons; the original v3 forearm/hand skin is unchanged.

## Reference poses still incomplete

- Mace ready wrist neutrality is not met; load lead elbow is139.74 versus90–110.
- Model74 pump support elbow is133.91 versus110–130. Ergonomic is110.58.
- Original comparison model has no separate pump bone.
- True stock/cheek contact and grip-surface intersection are not certified.
- The mechanism fist and sprite fallback remain inherited 2D routes.
- Fixed-mode directional sway and feel-slider limitations are listed in
  PLAYTEST.md; nr_fixed_arms=false is the root-motion comparison.
- No full unassisted win, live Rack/Pd session or subjective approval was done
  in this arm-only round. Those packages and launchers are retained.

## Diagnostic history

Early private captures used a duplicate-config launcher invocation and were
1280x800 despite a requested1920x1080. The delivered lab uses the private
1920x1080 ini directly; plain launchers are proved separately. An early private
music-handler experiment produced a fork fatal error; its cause was not
isolated. It was removed from the lab. The current map-routing-only score copy
and final ordinary fork/stock launchers run successfully. The private X-server
startup now reads its complete display-number line before closing the pipe;
20fps real-time sampling replaces an encoder-bound fixed-tic recording. Superseded diagnostics
are not the review pack.

## OBJECTIONS

No objection to the fixed skeleton rules. The remaining fit/pose failures are
implementation defects or measured natural-size incompatibilities. The
candidate is delivered with those results exposed for Josiah's review.
'''
atomic(out/'OPEN.md',open_text)
ledger='''# Arms r4 feature delta against demo v1.6 rc2

All inherited DEMO-FEATURES-V16/RC2 rows remain historical evidence. No
inherited package, launcher, cvar, map, creature, sound or selector was removed.

| Feature | Status | Evidence |
|---|---|---|
| Occluder and current merged score | unchanged | same inodes, INHERITANCE.json |
| Base game1–8 and bank | unchanged, hardlinked | INHERITANCE.json |
| Fork/stock/native/live launchers and file lists | retained, paths rebased | canonical launcher diff |
| Grey arm tubes / added upper-arm geometry | removed as requested | canonical v3 skin comparison |
| One rigid 3D arm skeleton, four models | changed, numeric limits pass | RIG-AUDIT/PER-FRAME-ANGLES |
| Proper weapon grip and shouldered pose | incomplete | STOCK-FIT, native ready sheet, OPEN |
| Ready hand/elbow common-reference spread | pass | METRICS.json |
| Arm cut below frame, 1080/720 | pass in authored projection | MEASUREMENTS.md |
| Reference weight/recoil | implemented, pose misses listed | POSE-TARGETS.md |
| Fixed-mode sway / feel sliders | constrained, root comparison0 | nr_fixed_arms, PLAYTEST.md |
| Mace batter state timing, repeat, shove | retained | source ZIP diff, native contact logs |
| Model74 default2, original1, ergonomic3 | retained | CVARINFO, native selector captures |
| 2D mechanism fist / sprite fallback | retained; common 3D rig absent | native sheet |
| Engine12GiB and host8GiB caps | unchanged | launcher diff, PLAIN-AUDIO.json |
| New review movie | current music check PASS | review/clip-music-check.txt |
'''
atomic(trial/'DEMO-FEATURES-ARMS-R4.md',ledger)
atomic(trial/'OPEN.md',open_text+'\n## Inherited v1.6 rc2 Open (historical)\n\n'+(base/'OPEN.md').read_text())
atomic(trial/'PLAYTEST-V16-INHERITED.md',(base/'PLAYTEST.md').read_text())
atomic(trial/'PLAYTEST.md',opening+f"\nFull evidence: {out}/PLAYTEST.md\nOpen: {out}/OPEN.md\nReview: {out}/review/\n")
atomic(trial/'REVIEW.md',f"# Arms r4 candidate\n\nRead PLAYTEST.md first. Proper holds remain incomplete.\n\nReady sheet, movie and held-pose sheet: {out}/review/\n\nFull measurements: {out}/MEASUREMENTS.md and POSE-TARGETS.md\n")
atomic(out/'REVIEW.md',f"# Arms r4 review\n\nRead [PLAYTEST.md](PLAYTEST.md) first.\n\n[Ready sheet](review/ready-contact-sheet.png), [movie](review/arms-r4-current-score-20s.mp4), [Mac sheet](review/heldpose-mac-sheet.png).\n\n[Open](OPEN.md), [measurements](MEASUREMENTS.md), [pose targets](POSE-TARGETS.md).\n")

# Regenerate the inherited manifest from actual delivered files, replacing it
# atomically rather than writing through a hardlink into the base.
names=[]
for line in (trial/'SHA256SUMS').read_text().splitlines():
    if len(line)>66 and line[64:66] in ['  ',' *']:
        name=line[66:]
        if (trial/name).is_file():names.append(name)
names+=['PLAYTEST.md','PLAYTEST-V16-INHERITED.md','OPEN.md','REVIEW.md','DEMO-FEATURES-ARMS-R4.md']
checks=[]
for name in sorted(set(names)):
    with (trial/name).open('rb') as f:digest=hashlib.file_digest(f,'sha256').hexdigest()
    checks.append(digest+'  '+name)
atomic(trial/'SHA256SUMS','\n'.join(checks)+'\n')
review_checks=[]
for p in sorted((out/'review').rglob('*')):
    if p.is_file() and p.name!='SHA256SUMS':
        with p.open('rb') as f:digest=hashlib.file_digest(f,'sha256').hexdigest()
        review_checks.append(digest+'  '+str(p.relative_to(out/'review')))
atomic(out/'review/SHA256SUMS','\n'.join(review_checks)+'\n')
print('REPORTS AND MANIFESTS WRITTEN',commit)
