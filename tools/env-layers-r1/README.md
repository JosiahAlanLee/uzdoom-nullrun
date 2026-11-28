Environment layers r1 uses Argon's GPL-3-or-later facility_state.py and
28,000-agent Physarum / Gray-Scott growth_bake.py from the20261107 lamps-growth
job. Owned source copies and data live in the output's inputs/ directory;
package.py, lamps.zs and growth.fp are the integration sources.

prepare.py hardlinks zfight-r2's trial/live trees, stages all path rebases and
never writes through an inherited inode. package.py adds a separate package per
runtime. integrate.py appends each route and installs the per-seed generator
hook; it does not change shell IQMs, MODELDEF, weapons, maps or the score bank.

Each declared fitting gets a non-colliding PointLight and a serialized binding.
Original world PointLights retain their actors and saved arguments; the lamp
layer fades their contribution out, then restores it when disabled. Player-owned
lights are excluded. All global lamp enable changes use42-tic ramps; sodium
warmup follows the facility's30–90s duration. No random flicker is introduced.
Newly replaced variant lights are suppressed in the same tick while enabled.
No synthetic hum is added when the bank has no actual ballast cue.

The fork exposes uNrEnvironment in the shared GL/Vulkan viewpoint block, with
matching CPU layout assertions. The material keeps the kit's normal/specular
maps, samples the actual level's RGBA density field and triplanar detail, and
adds broad matte grey-green/cream felt with low-contrast branching and salt.
The PNG grid row0 is minY: no Y flip (the shader sketch's comment was wrong).
textureGrad with fract coordinates keeps detail repeating even with a clamped
model skin sampler. Screens keep their existing separate materials.
Sodium's narrow amber RGB spectrum gets85% per-light albedo desaturation in the
specular material path; the white player lamp and ambient component are retained.
Stock supports the lamp actors but lacks the new growth/spectral uniform.

Defaults added in this trial: nr_env_lamps=1, nr_env_growth=1,
nr_env_growth_strength=0.65 (fork clamps strength0..1). Resource limits unchanged:
engine12GiB; numerical analysis/host8GiB soft12GiB hard. No personal audio setup
or play copies are touched.

compile.py honors the playtest marker and GPU flock, using private configs.
verify.py captures five rooms in off/lamps/growth/both modes at native1080p and
counts every actual SDL GL swap (not the image bridge's60Hz sampling). results.py
excludes2s of each7s phase. audio.py uses private Wave File Writer on both native
launchers. The copied launcher_audio.py additionally checks the actual live fork
route with private Rack/Pd support. All delivered evidence is under env-layers-r1.
