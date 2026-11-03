# IQM DQS and model readability (ENGINE 35 / 36)

OpenGL cvars `gl_model_dqs` and `gl_model_readability` default **false**.
Enable them in a Null Run configuration, or use the separate trial described
below. Vulkan and GLES retain stock skinning and lighting even when these cvars
are set. No bone buffer format or SSBO binding changes.

DQS converts the four contributing skin matrices to dual quaternions in the
vertex shader. It aligns quaternion hemispheres, normalizes the blend, removes
the dual part parallel to the real part, and rotates positions and normals.
A vertex with any non-rigid contributing bone uses the original LBS path.
Reflections, scale and shear cannot be represented by unit dual quaternions.
This does not change authoritative bone queries, animation timing or asset data.
DQS can change authored hand/foot contacts and should be reviewed per asset.

Readability uses squared half-Lambert for attenuated dynamic-light diffuse on
normal, specular and PBR model materials. PBR and Blinn specular attenuation,
roughness, metallic and gloss maps stay intact. A neutral grazing rim adds at
most 0.025 per RGB channel before fog. Only model fragments receive it; ambient
sector light and room surfaces are unchanged. Models without directional
material lighting receive the rim but have no directional diffuse to wrap.

Generate the lab with existing asset deliveries (no assets are redistributed
in this repository):

```
python tests/model-dqs/make_fixture.py ARMATURE_ATTACKS_PK3 OCCLUDER_V2_PK3 OUTPUT_PK3
```

Armature input is the v3-4 `armature-attacks-v3-4.pk3` delivery; Occluder input is
`occluder-fog-v2.pk3`. `--map MAP49` embeds the same lab in a separate loop trial.
`netevent dq_stage N 0` selects a fixed pose; `N 1` exercises its animation.
Stages: Ratchet impact 26, Pile-Driver impact 30, Occluder COIL 11, STRIKE 7.
Both models retain their original PBR texture maps in a dim room with fog and a
side light. Fixed independent cameras avoid player interpolation differences.

Job outputs and runnable verification scripts:
`/home/echevarian/dev/shared/codex/engine-35-36-dqs-rim/`.
See `REVIEW.md` there for actual verification status; generated fixtures and
launchers are not evidence of a successful runtime test.
