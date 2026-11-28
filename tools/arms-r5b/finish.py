"""Honest review handoff: report passed geometry and unresolved presentation."""
from pathlib import Path
import hashlib,json,os,subprocess,sys,math
O=Path(sys.argv[1]);D=O/'r5b';T=O/'trial';B=O.parent/'demo-v1-6-rc2/trial'
def write(p,s):
 links=p.stat().st_nlink if p.exists() else 0;q=p.with_name(p.name+'.r5b-stage');q.write_text(s);os.replace(q,p);return links
A=json.loads((D/'AUDIT.json').read_text());F={f['weapon']:f for f in json.loads((D/'FIT.json').read_text())};frames=json.loads((D/'PER-FRAME.json').read_text());G=json.loads((D/'GRASP.json').read_text());audio=json.loads((O/'PLAIN-AUDIO.json').read_text());commit=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
assert all(not r['joint_failures'] and not r['shoulder_failures'] for r in A)
assert len(audio)==2 and all(r['wave_writer'] and r['current_score'] and r['shots']>0 and r['exit_code']==0 for r in audio)
assert 'RESULT: PASS' in (O/'review/clip-music-check.txt').read_text()
current_sha=hashlib.sha256((T/'magmace-lit.pk3').read_bytes()).hexdigest()
assert all(r['weapon_overlay_sha256']==current_sha for r in audio)
release=json.loads((O/'RELEASE.json').read_text());assert all(r['exit_code']==0 for r in release['stages'])
for mode in ['probe','video']:
 capture=json.loads((O/('CAPTURE-'+mode+'.json')).read_text());proof=json.loads((Path(capture['root'])/'build.sha256.json').read_text());assert proof['magmace-lit.pk3']==current_sha
for r in A:assert hashlib.sha256((O/'review/models'/(r['weapon']+'-grip.iqm')).read_bytes()).hexdigest()==r['sha256']
lines=['# Arms r5b measurements','',
'Candidate is delivered with failures exposed. Joint/segment passes do not certify framing, stock fit or absence of visible forearm cuts. All numeric animation checks read the final quantized IQMs. No engine C++ or binary change.', '',
'## Body and materials','',
'Anatomical shoulders L(−6.4,−2.5,−7), R(6.4,−2.5,−7)u before the common HUD presentation offset. Upper link10.6u, forearm8.6u, straight wrist-to-fingertip hand6.1u. V3 supplies forearms/hands only; the upper link is unskinned. There is no v3 upper-arm mesh to scale or to blend into at the elbow. No new upper-arm skin, tubes, vertices or triangles were added. Canonical skin has29,892 triangles per weapon, replacing the base31,044 (the1,152 rejected added-arm triangles are removed). Original hand/rope skin materials, UVs and texture bytes remain.', '',
'| Segment | Source length u | Factor | Result u |','|---|---|---|---|',
'| Upper skeletal link | no v3 upper joint/skin; r4 authoring link14.798649 | 0.716282 versus r4 link | 10.6 |',
'| Forearm | 3.240000 | 2.654321 | 8.6 |','| Hand and all fingers | 3.440000 wrist-to-tip | 1.773256 | 6.1 |','',
'Forearm cross-section keeps the same X/Z proportions; its last1.2u tapers from forearm to hand scale. Adjacent forearm/wrist weights blend in a0.7u longitudinal joint zone through six zero-length wrist helpers. The helpers form adjacent chains; their bind orientations include HOLD pronation to prevent candy-wrapper collapse. SKIN-QC.json checks quantized neutral-bind displacement, non-adjacent blending and joint radius through every action. Away from the joint, skin is rigid to its segment. Elbow skin blending remains incomplete because the upper-arm skin is absent.', '',
'Four finger chains (thumb unchanged) open10° per joint from v3 GRIP to fit the smaller grasp. Triangle-to-axis clearance in the closed grip is L/R '+ '/'.join(f"{g['grasp_clear_diameter_u']:.6f}" for g in G)+'u, within1.0–1.4u. See GRASP.json. This is a geometric clearance test, not a fingertip contact-force simulation.', '',
'## Natural weapon sizes','', '| Weapon | Uniform factor versus visible v1.6 mesh | Longitudinal size u | Extra contact edit |','|---|---|---|---|']
for k in ['mace','model74','ergonomic','original']:
 f=F[k];extra='existing haft radius reduced to0.52u (diameter1.04); source contact spacing12.5u' if k=='mace' else 'right grip contact advanced0.35u on existing grip' if k=='model74' else 'butt contact centred on rear plate, not its top corner' if k=='ergonomic' else 'no conventional shoulder stock in this comparison model'
 lines.append(f"| {k} | {f['scale']:.6f} | {f['length']:.3f} | {extra} |")
lines+=['','Mace head/collar stay at the overall natural-length factor; the existing haft receives a radial grip correction without adding faces. GRIP-RADIUS.json records that radial factor. Overall length alone does not fix stock proportions: the inherited gun meshes still do not satisfy every11–11.5u LOP /14–19u trigger-to-forend dimension. The original side-handle Transit remains a comparison, not a certified conventional shotgun hold.', '',
'## Ready and shouldered fits','',
'Elbows are inside angles (180° straight); flexion is180 minus that number. Numerical pose target tolerance0.02° covers solver/packing error; hard skeletal rules use the same tolerance. Reach margin is19.2u minus required shoulder-to-wrist distance after accounting for the actual grasp orientation/offset, not the full hand length added arbitrarily to reach.', '',
'| Weapon / pose | Elbows L/R | Wrist flex/dev L; R | Shoulder offsets L; R u | Reach margins L/R u | R upper-arm abduction |','|---|---|---|---|']
for k,f in F.items():
 for name,p in f['poses'].items():
  d={ss:dict(v) for ss,v in p['diagnostics'].items()};
  for ss in ['L','R']:
   actual=next(x for x in frames if x['weapon']==k and x['side']==ss and x['action']==('HOLD' if name=='ready' else 'SHOULDERED') and x['frame']==0);d[ss].update(inside=actual['inside'],flex=actual['wrist_flex'],deviation=actual['wrist_deviation'])
  s=p['shoulder_offsets'];u=[p['arms']['R']['forearm'][i][3]-p['arms']['R']['shoulder'][i][3] for i in range(3)];abduction=math.degrees(math.atan2(u[0],-u[2]));lines.append(f"| {k}/{name} | {d['L']['inside']:.3f}/{d['R']['inside']:.3f} | {d['L']['flex']:.2f}/{d['L']['deviation']:.2f}; {d['R']['flex']:.2f}/{d['R']['deviation']:.2f} | {s['L']}; {s['R']} | {d['L']['reach_margin']:.3f}/{d['R']['reach_margin']:.3f} | {abduction:.2f}° versus45–80° gun target |")
lines+=['','Shoulders return to baseline in ready-low and during recovery; protraction only occurs in the firing/pump/SHOULDERED poses. Right rise is optional, not forced. Original Transit shouldered pose misses the photo elbow targets despite positive raw reach; it is not counted as a proper fit. The two other guns meet the150–165° support target and45–80° firing upper-arm target at the shouldered pose. Their pre-recoil bore axes lie within3° of forward. The unfit original comparison is hard-clamped at wrist limits; its packed contact residual remains visible in the frame data.', '',
'## One camera and screen targets','',
'ViewModelFOV70°, one global offset(1.5,10,6.4)u, baked in VM_root for every model. This offset is presentation only; reported anatomy subtracts it. UZDoom uses the4:3 FOV basis on a16:9 screen: projection scales by0.75 horizontally relative to a literal70° horizontal camera. See hw_entrypoint.cpp fovratio and RenderHUDModel in models.cpp. Square pixels are used. Coordinates below are normalized screen x/y from the upper left.', '',
'Receiver location uses an explicitly defined ROI on actual mesh triangles, clipped from trigger/grip−1 to+7u along the bore and .75–7u above the grip; its bounding-box centre is measured. FIT.json records the ROI. It is a repeatable geometric proxy for the receiver, not hand-picked pixels. Screenshots remain the visual evidence. Hand visible-vertex fraction does not account for the inherited paper HUD covering some lower pixels.', '',
'| Weapon | Receiver x/y | Hand centres L; R | Screen-target pass | Root offscreen minimum1080/720 px | Below-bottom minimum1080px |','|---|---|---|---|---|']
for r in A:
 h=r['screen_hands'];lines.append(f"| {r['weapon']} | {r['screen_receiver_roi']} | {h['L']['center']}; {h['R']['center']} | {r['screen_target_pass']} | {r['min_root_offscreen_1080']:.2f}/{r['min_root_offscreen_1080']*2/3:.2f} | {r['min_root_1080']:.2f} |")
lines+=['','Positive offscreen margin means the projected cut-ring bounding box is outside the frame; negative means possible visible cuts. The separate below-bottom measure is stricter and reports top-most cut height. Near-plane/side clipping is handled conservatively by bounding projected proximal-ring vertices. No positive all-action cut-margin claim is made where the table is negative. HUD bob/rock interpolation is not exhaustively certified by the packed-frame audit.', '',
'## Every action and limb','',
'Full per-frame data: PER-FRAME.json. The table summarizes each side separately; service/reload/grab/repair intentionally release the support grip and are excluded from held-contact maxima.', '',
'| Weapon/action/side | Elbow inside min–max | Wrist flex max | Wrist dev max | Root offscreen min1080px | Held-marker gap max u |','|---|---|---|---|---|']
for r in A:
 for action in r['actions']:
  for s in ['L','R']:
   rr=[x for x in frames if x['weapon']==r['weapon'] and x['action']==action and x['side']==s]
   lines.append(f"| {r['weapon']}/{action}/{s} | {min(x['inside'] for x in rr):.2f}–{max(x['inside'] for x in rr):.2f} | {max(abs(x['wrist_flex']) for x in rr):.2f} | {max(abs(x['wrist_deviation']) for x in rr):.2f} | {min(x['root_offscreen_1080'] for x in rr):.2f} | {max(x['contact_error_u'] for x in rr):.4f} |")
lines+=['',f"Worst joint-segment fractional deviation: {max(r['worst_segment_fraction'] for r in A):.9g}; required<.01. No packed elbow/wrist/shoulder-bound failures. Source frames retain every action name and source timing. Recoil is2.5u back,6° rise, approximately.3s return; modeled pumps4.5u. Gun raise14tics(.4s), lower10.5tics(.3s), bob1.5× with75ms lag. Original comparison model has no separate pump mesh.", '',
'The batter state clocks remain load11tics(.3143s), launch4(.1143s), contact2(.0571s), follow-through10(.2857s), recovery16(.4571s); contact at tic15. The orientation cycle retains full diagonal and alternate-level swings. TRAJECTORY-FIT.json records physical position adjustments at fixed full orientation; it does not resize arms. Any unresolved solver poses are retained and reported rather than hidden.']
write(O/'MEASUREMENTS.md','\n'.join(lines)+'\n')
rootfails=[r['weapon'] for r in A if r['min_root_offscreen_1080']<=0];screenfails=[r['weapon'] for r in A if not r['screen_target_pass']]
open_text=f'''# Open — arms r5b

The candidate is partial; do not infer complete weapon-hold approval from skeletal passes. It is delivered for Josiah's review.

- Native Model74 ready still shows an intrusive stock and visible forearm cut despite its numeric receiver/hand target pass; visual approval fails.
- Screen-target failures: {screenfails}. Inspect the native sheet, including lower hands behind the inherited HUD.
- Possible visible cut-ring frames: {rootfails}. V3 has no upper-arm skin. No replacement sleeves or new geometry were invented; elbow-to-upper-arm surface blending remains incomplete. Need an allowed full-arm v3-style asset or a demonstrably feasible framing/pose follow-up.
- Ergonomic Transit has a worst held-marker residual of1.121u through an action; original has0.326u. These remain contact defects even though ready/shouldered reach is positive.
- Original Transit shouldered elbow targets remain unmet. It has a side handle and no conventional stock. Model74 remains default2; original1 and ergonomic3 remain selectable.
- Overall natural size is applied, but inherited gun stock/grip ratios still miss parts of the literal BODY-SCALE LOP/forend table. No mesh remodel or shoulder displacement beyond the new allowance was used to disguise it.
- The mechanism fist and sprite fallback stay inherited2D routes; they have no common3D rig. All their packages/cvars/actions remain.
- NR_FIXED_ARMS=1 adds reference feel and exact-anchor HUD rocking;0 retains directional root-motion comparison and old feel sliders. Fixed mode bypasses those old raise/recoil sliders. The body dimensions and camera remain baked model changes in either mode; the rejected tubes are not restored.
- Two provisional generation sequences overlapped; both were stopped and their results superseded. The successful RELEASE.json run uses an exclusive single-writer authoring lock and frozen source.
- Several private MAP70 diagnostics intermittently crashed before the first game frame; GDB-timed runs passed without establishing a root cause. Later diagnostic code stopped destroying LoopRun and excludes2D callers from the3D bone driver. No isolated debugger root cause was established. Final non-debug media moved to MAP61 and passed; ordinary launcher results are recorded separately.
- Ordinary-input smokes are short launch/walk/fire checks, not full unassisted wins, a default-display subjective playtest or a live Rack/Pd session. No engine C++/binary change or music/Occluder change.

## OBJECTIONS

No objection to the new segment scaling or shoulder allowance. V3 lacks the upper-arm skin implied by the elbow surface-blending requirement. The remaining framing/cut/stock-fit failures are exposed as incomplete work, not waived or hidden. No module was withheld; the trial remains available.
'''
write(O/'OPEN.md',open_text)
play=['# Arms r5b playtest','',
'The candidate launches and the new rigs are delivered, but the complete visible, properly fitted arm goal remains partial. Read MEASUREMENTS.md and OPEN.md for actual framing/cut/stock failures. Original v3 rope-wrapped forearm/hand skin is used at natural segment lengths, with no grey tubes or added upper-arm skin.', '',
'## Ordinary native-input/audio smoke','']
for r in audio:play.append(f"- {r['launcher']}: exit{r['exit_code']}, shots{r['shots']}, Wave File Writer={r['wave_writer']}, current score={r['current_score']}, RMS{r['audio_rms']:.6f}.")
play+=['','These use tools/arms-r4/plain.py, passive SDL keyboard/window-close automation, private wave audio and blocked physical endpoints. No extra gameplay package/ini or game-clock override. Headless flags change VSync/background pause/capfps; this is not certification of default display settings. Fork uses NR_NATIVE_MUSIC=1; inherited main-launcher live mode is preserved but not exercised. Actual12GiB process limits are in PLAIN-AUDIO.json.', '',
'## Review pack','',
'Native1920×1080 ready sheets and the20s current-score movie use the private fixed-camera MAP61 diagnostic. The fixture fixes the camera, grants/selects weapons, clears director win/restart state only in that lab, and uses a private score-copy route for the unused MAP70 lab; the MAP61 capture uses unchanged current field61 music. These helpers are not in shipped launchers. Captures are diagnostic, not an unassisted gameplay run. The movie cycles the mace and three guns and includes batter/alternate swings and weapon SFX. Official clip-music-check.py PASS. No safety/luminance checks were run. Combined IQMs are supplied for Claude’s turntable template; no new Blender/Mac render was required or claimed.', '',
'## Defaults/scope','',
'New nr_fixed_arms=true and natural rig assets; one ViewModelFOV70° and global(1.5,10,6.4)u offset. Fixed mode constrains directional sway to body pitch and reference raise/recoil values, retaining0 for directional/slider comparison. Current animated shoulder TRS queries compensate HUD rock without scaling limbs. Only selected3D gun classes enable bone-info updates;2D routes retain their own behavior. Near-wall folding, mechanics, all existing sound/state clocks, shove/repeat, selectors1/2/3 and sprite fallback remain.', '',
'Only magmace-lit.pk3 changes among gameplay packages. All base feature ledgers remain, plus the r5b row. Launchers differ only by own-folder absolute paths; load list/cvars/ini are inherited. Base packages, bank and binaries remain hardlinks; engine12GiB and host8GiB limits unchanged. A new authoring-only GENERATOR.lock prevents concurrent output writers; it does not change game limits or behavior. No creature, score, damage/ammo or map change.', '',
'Source commit: '+commit+'. Earlier uniform-only r5 reports are archived in r5-stop/.']
write(O/'PLAYTEST.md','\n'.join(play)+'\n');write(O/'REVIEW.md','# Arms r5b review\n\nRead PLAYTEST.md first. Candidate is partial; inspect framing and cuts before approval.\n\n- review/ready-contact-sheet.png and individual native ready stills\n- review/arms-r5b-current-score-20s.mp4 and clip-music-check.txt\n- review/models/*-grip.iqm for Claude’s template\n- MEASUREMENTS.md; r5b/PER-FRAME.json; OPEN.md\n')
for n in ['PLAYTEST.md','OPEN.md','REVIEW.md']:write(T/n,(O/n).read_text()+'\nDetailed evidence: '+str(O)+'\n')
write(T/'DEMO-FEATURES-ARMS-R5B.md','# Arms r5b ledger\n\nAll inherited v1.6 ledgers remain; feature ABSENT versus v1.6: none.\n\n| Row | Status | Evidence |\n|---|---|---|\n| v1.6 packages/score/creatures/launchers | retained | INHERITANCE.json |\n| Natural segment/weapon scales | changed | MEASUREMENTS.md |\n| Wrist joint blend, opened GRIP, bounded shoulder motion | changed | r5b/AUDIT.json, GRASP.json |\n| All-target framing / no exposed cuts | incomplete | OPEN.md, native stills |\n| Original conventional shouldered hold | incomplete; comparison retained | FIT.json |\n| Grey added tubes | removed as instructed | canonical v3 skin triangle count |\n')
# Refresh inherited manifest scope plus new notes, never modify a hardlinked file.
paths=[x.split('  ',1)[1] for x in (B/'SHA256SUMS').read_text().splitlines() if '  ' in x]+['DEMO-FEATURES-ARMS-R5B.md','DEMO-FEATURES-ARMS-R5.md']+[p.name for p in T.glob('V16-INHERITED-*.md')]
hashes=[]
for n in sorted(set(paths)):
 if (T/n).is_file():
  with (T/n).open('rb') as h:digest=hashlib.file_digest(h,'sha256').hexdigest()
  hashes.append(digest+'  '+n)
write(T/'SHA256SUMS','\n'.join(hashes)+'\n')
hashes=[]
for p in sorted((O/'review').rglob('*')):
 if p.is_file() and p.name!='SHA256SUMS':
  with p.open('rb') as h:digest=hashlib.file_digest(h,'sha256').hexdigest()
  hashes.append(digest+'  '+str(p.relative_to(O/'review')))
write(O/'review/SHA256SUMS','\n'.join(hashes)+'\n');(O/'DISK-USAGE.txt').write_text(subprocess.check_output(['du','-sh',str(B),str(T)],text=True))
print('REPORTS WRITTEN; candidate partial, failures not hidden',flush=True)
