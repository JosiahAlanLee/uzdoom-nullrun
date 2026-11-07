"""Write explicit stop findings and baseline-only delivery metadata atomically."""
from pathlib import Path
import hashlib,json,os,shutil,subprocess,sys
O=Path(sys.argv[1]);T=O/'trial';B=O.parent/'demo-v1-6-rc2/trial'
def write(p,s):
    links=p.stat().st_nlink if p.exists() else 0
    q=p.with_name(p.name+'.r5-stage');q.write_text(s)
    if p.exists():shutil.copymode(p,q)
    os.replace(q,p)
    return links
f=json.loads((O/'FEASIBILITY.json').read_text());audio=json.loads((O/'PLAIN-AUDIO.json').read_text())
assert len(audio)==2 and all(r['exit_code']==0 and r['wave_writer'] and r['current_score'] and r['shots']>0 and not r['script_error'] for r in audio)
refs=Path('/home/echevarian/dev/shared/claude/inputs/references-arms-20261106')
provenance={}
for n in ['BODY-SCALE.md','POSE-REFERENCE.md']:
    data=(refs/n).read_bytes();(O/'inputs'/n).write_bytes(data)
    provenance[n]=dict(source=str(refs/n),sha256=hashlib.sha256(data).hexdigest())
(O/'INPUTS.json').write_text(json.dumps(provenance,indent=2))
lines=['# Arms r5 dimensional gate','',
'The requested r5 rig is not implemented. These are measurements of the read-only v3 and v1.6-rc2 assets, not fitted or rescaled assets. No r4 trial models are reused. R4 code conventions/forward-axis metadata are reused; BODY-SCALE and POSE-REFERENCE copies/hashes are in inputs/ and INPUTS.json.', '',
'## One uniform body scale is insufficient','',
'V3 has forearm and hand skin, no upper-arm skin. Measure the forearm from elbow to wrist joints; measure hand length from the wrist to furthest fingertip skin projected on wrist +Y in the straight bind pose. Both sides measure the same lengths.', '',
'| Source | Target | Required uniform factor from original v3 | Other resulting dimension |','|---|---|---|---|',
'| Forearm 3.240000u | 8.6u | 2.654321 | Hand 9.130864u, required6.1 |',
'| Hand 3.440000u | 6.1u | 1.773256 | Forearm 5.745349u, required8.6 |','',
'These factors differ by49.69%. Neither is an applied scale. Choosing either knowingly violates a required body dimension. No grip-diameter, upper-arm placement, pose or framing pass is claimed. The original v3 geometry needs a proportion edit (not a global scale) or an approved revised body table.', '',
'## Every weapon also fails the uniform-scale dimension intersection','',
'Factors below are relative to the visible base weapon, including its MODELDEF scale (8 for guns,1 for mace). They are proposed factors only. Mace length measures the Haft_Body skin along the haft; gun length measures non-hand/non-prop skin along the barrel axis. Grip socket is a geometric proxy for trigger location; the original side-handle model has no conventional stock. Socket re-authoring alone would not certify actual surface contact.', '',
'| Weapon | Source length u | Nominal factor | Socket gap after nominal factor u | Allowed factor intervals for all dimensions |','|---|---|---|---|']
for r in f['weapons']:
    intervals='; '.join(x['measure']+': '+('impossible (zero forward separation)' if x['scale_interval'] is None else '–'.join(f'{v:.6f}' for v in x['scale_interval'])) for x in r['scale_requirements'])
    lines.append(f"| {r['weapon']} | {r['source_longitudinal_extent_u']:.6f} | {r['uniform_weapon_scale_vs_base']:.6f} | {r['scaled_socket_spacing_u']:.6f} | {intervals} |")
lines += ['', 'Each row has an empty intersection. Moving or changing the camera cannot change these ratios. The mace needs socket/contact-surface repositioning to give11–14u between hands at a24–29u haft. The guns need a stock/grip/forend proportion change, rather than uniform rescaling. Per brief step2, weapon pose authoring stops here; arms are not bent or stretched to fake a fit.', '',
'## Additional centreline shotgun reach conflict','',
'For the prescribed straight, shouldered shotgun layout, the minimum butt-to-forend distance is11+14=25u. With12.8u shoulder separation and even the most favorable3° aim yaw, support-shoulder distance is sqrt(25²+12.8²−2×25×12.8×sin3°)=27.483540u. This bound assumes a normal centreline forend, not a lateral side-handle extension. Even granting the entire6.1u hand as extra reach gives10.6+8.6+6.1=25.3u: margin−2.183540u. At a165° elbow the margin is−2.346009u. A0–1u forward stock offset only increases distance. A global HUD camera transform changes none of these physical distances.', '',
'This is a separate layout warning, not a measured reach margin for an authored r5 pose. The literal trigger-to-forend14–19u may have intended a butt-to-forend measurement; that requires requester confirmation, not an automatic reinterpretation.', '',
'## Unperformed checks','',
'No compatible body/weapon pose exists under the uniform-only gate, so no r5 FOV/offset was chosen. Per-weapon screen positions, joint extrema, root margins, skin/grip contact and animation checks are NOT VERIFIED. No new ready sheet, combined IQMs, turntable or20s review clip is delivered; no music-gate result is claimed for a nonexistent clip. No render or safety/luminance analysis was run.', '',
'Full numeric source data: FEASIBILITY.json; all source IQMs are copied read-only snapshots under inputs/.']
write(O/'MEASUREMENTS.md','\n'.join(lines)+'\n')
open_text='''# Open — arms r5

The trial is available, but it is the unchanged v1.6-rc2 gameplay baseline, not a completed arms-r5 candidate. Its inherited tube/placement defects remain. No r5 asset has passed the dimensional gate.

1. Decide whether to permit editing v3 proportions (forearm/hand separately in a rest-pose remodel) while keeping each segment rigid in animation. A single uniform scale cannot produce forearm8.6u and hand6.1u from this mesh.
2. Resolve the literal shotgun stock/trigger/forend measurements. A conventional centreline forend25u ahead of the shoulder cannot be reached with the stated proportions, including a very generous full-hand extension. Is14–19u intended from the butt instead of the trigger? This is a question for Josiah/Claude, not a change made here.
3. Weapon mesh proportions and contact sockets must agree: uniform natural-length scaling leaves all four assets outside at least one required stock/grip/hand-spacing range. No shoulders moved to compensate.
4. After those inputs agree, resume r4 authoring at the new body scale; fit contacts first, then choose ONE54–70° camera/offset, audit every frame, deliver new native sheets/combined IQMs/20s current-score clip and music check. No r5 pose, reach, joint, root-margin or visual pass is implied by baseline launch success.

## OBJECTIONS

The required uniform-only transform has incompatible dimension constraints. This is a measurable input conflict, not an objection to fixed shoulders, rigid joints, no tubes, natural-size weapons or reference poses. No requirement was relaxed. No inherited module/default/guard was removed or downgraded. The baseline trial is delivered instead of being withheld; it does not solve the rejected arms.
'''
write(O/'OPEN.md',open_text)
play=['# Arms r5 playtest — baseline only','',
'The r5 arm fix does NOT work when played because it has not been applied. The requested trial directory exists, hardlinked from demo-v1-6-rc2/trial, not arms-r4. The inherited arms and their reported placement/tube defects remain. See MEASUREMENTS.md before treating this as a new weapon candidate.', '',
'Only own absolute launcher/live-source paths were rebased. Every gameplay package, score/bank and engine binary remains the same inode as the base; ini files and load-order.json are byte-identical. Defaults, guards and resource limits unchanged (engine12GiB). INHERITANCE.json records the comparison.', '',
'## Native launch/audio checks','']
for r in audio:
    play.append(f"- {r['launcher']}: exit{r['exit_code']}, shots{r['shots']}, Wave File Writer={r['wave_writer']}, current field61 score={r['current_score']}, RMS{r['audio_rms']:.6f}, duration{r['audio_seconds']:.2f}s.")
play+=['','These are short ordinary-input MAP61 startup/walk/fire smokes, not an unassisted playthrough or a default-display/subjective certification. Reused tools/arms-r4/plain.py supplies passive SDL keyboard/window-close instrumentation, offscreen rendering, VSync/background-pause overrides and a private wave sink. No gameplay helper, extra package/ini or clock override. Real audio endpoints blocked. Fork uses NR_NATIVE_MUSIC=1; inherited main-launcher live mode remains default and was not exercised. GPU flock and PLAYTEST marker honored. Both exited through normal SDL window close; actual process limits are saved in PLAIN-AUDIO.json.', '',
'No r5 review video/stills/combined-model exports exist; no current-score clip gate is claimed. No safety/luminance checks. No Occluder/creature or score changes.', '',
'Source commit: '+subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()+'.']
write(O/'PLAYTEST.md','\n'.join(play)+'\n')
write(O/'REVIEW.md','# Arms r5 review\n\nRead PLAYTEST.md first. This is a baseline-only delivery; no r5 rig is approved or implemented.\n\nMEASUREMENTS.md explains the incompatible scale intervals; OPEN.md lists the required decisions. FEASIBILITY.json and INPUTS.json provide reproducible numbers and provenance. PLAIN-AUDIO.json proves only baseline runtime startup/audio.\n')
for n in ['PLAYTEST.md','OPEN.md','REVIEW.md']:
    inherited=T/('V16-INHERITED-'+n)
    if (B/n).exists() and not inherited.exists():os.link(B/n,inherited)
    write(T/n,(O/n).read_text()+f'\nDetailed evidence: {O}\n')
write(T/'DEMO-FEATURES-ARMS-R5.md','# Arms r5 feature ledger\n\nAll inherited v1.6 feature ledgers/packages/launchers remain. Gameplay feature ABSENT versus v1.6: none.\n\n| Row | Status | Evidence |\n|---|---|---|\n| v1.6 gameplay/assets/defaults | unchanged | INHERITANCE.json |\n| r5 one body scale/natural-size fit | NOT IMPLEMENTED | MEASUREMENTS.md / FEASIBILITY.json |\n| r5 shared54–70° camera/poses/captures | NOT IMPLEMENTED | dimensional gate stopped authoring |\n| inherited arms defects | remain | PLAYTEST.md |\n')
# Preserve base manifest scope, replacing only hashes of our rebased docs/scripts.
paths=[line.split('  ',1)[1] for line in (B/'SHA256SUMS').read_text().splitlines() if '  ' in line]
paths+=['DEMO-FEATURES-ARMS-R5.md']+[p.name for p in T.glob('V16-INHERITED-*.md')]
sha=[]
for n in sorted(set(paths)):
    p=T/n
    if p.is_file():
        with p.open('rb') as h:digest=hashlib.file_digest(h,'sha256').hexdigest()
        sha.append(digest+'  '+n)
write(T/'SHA256SUMS','\n'.join(sha)+'\n')
print('BASELINE REPORTS AND MANIFEST WRITTEN; no r5 success claimed')
