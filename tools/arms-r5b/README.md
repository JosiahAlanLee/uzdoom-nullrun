# Arms r5b — natural segment scale and bounded shoulder authoring

Writes only the Codex arms-r5 output, continuing its hardlinked v1.6-rc2 base.
It reuses the r4 IQM reader/packer, packaging, fixture capture and native-input
smoke harness. No engine C++/binary, creature, score, map or damage changes.
All model/package replacements stage then rename after checking link counts.

Use the hydrapy Python with `OPENBLAS_NUM_THREADS=1`. Analysis processes use
8GiB AS soft /12GiB hard limits; engine children explicitly use12GiB. GPU
captures use GPU-HEAVY.lock and wait for PLAYTEST-IN-PROGRESS to clear.

For this continued job, `r5b/FIT.json` is the recorded physical fit input.
Reproduction from a fresh output also needs tools/arms-r5's base clone and
source IQM extraction, then:

1. prepare.py checks the cached base IQMs against r4's read-only input snapshots,
   copies the v3/source JSON and capture helpers, and archives the earlier stop.
2. fit.py bootstraps natural-size contacts (no prior FIT required). receiver.py
   identifies the actual receiver triangle ROI. Run fit.py again with that ROI;
   it can warm-start the mace carry. FIT.json records all factors, transforms,
   physical contact offsets, shoulder excursions and residuals.
3. release.py OUTPUT is the **only final writing pipeline**. It holds an
   exclusive GENERATOR.lock, freezes source under a numbered release directory,
   then sequentially authors, fits the swing trajectory, blends/reprofiles,
   adds adjacent zero-length wrist bridges, packs, packages, audits, captures, runs plain launch/audio checks and exports.
   RELEASE.json identifies the successful run and every stage log. Source
   snapshots and hashes prevent ambiguous mid-run source changes.
4. Commit source, then finish.py OUTPUT writes current measured status and
   checksum manifests. The report must remain partial when cut, photo-pose,
   stock-proportion or screen targets fail. A successful numerical skeleton
   audit is not permission to claim visual approval.

Anatomy is in HUD map units (+Y forward,+Z up,+X right). Each shoulder has the
same base point. Only left-forward/inward protraction and right rise are
allowed in gun firing/pump/shouldered poses; the mace stays fixed. The original
v3 skin contains forearms/hands but no upper-arm skin. No mesh is invented to
hide that absence. Wrist weights blend only adjacent segments in a short zone;
all other vertices are rigid to their segment. The upper link remains unskinned.

The physical scales are baked into vertices/rest offsets, not animated scale
channels. Four finger chains open10° from GRIP; triangle-to-axis clearance
checks the resulting opening. The existing mace haft is narrowed radially to
fit it; the head and collar retain the natural-length scale. Topology and v3
materials remain. The camera is one ViewModelFOV70° and offset(1.5,10,6.4)u
for every rig. Projection explicitly includes UZDoom's4:3 FOV basis at16:9.
Receiver measurements use a recorded triangle ROI, not an arbitrary stock-axis
point. Native images remain necessary, particularly where the inherited HUD
covers the bottom of the view.

The final candidate, figures, held-pose IQMs, movie, current-score music check,
per-frame joint data and limitations are all under the output's REVIEW.md,
MEASUREMENTS.md and OPEN.md. No safety/luminance analysis is run in this lineage.

The wrist bridge neutral bind includes the HOLD forearm pronation. Six zero-length
helpers form adjacent chains; their globals preserve the existing wrist and palm
positions. SKIN-QC.json measures neutral displacement and radius retention for
every packed frame. This corrects the candy-wrapper bind without new geometry.
