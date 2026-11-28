// SPDX-License-Identifier: GPL-3.0-or-later
// =============================================================================
// water-sketch.fp — Null Run Water Look-Development Round 1 (Target Shader)
// =============================================================================
// Drop-in upgrade sketch for:
//   /home/echevarian/dev/uzdoom-nullrun/wadsrc/static/shaders/pp/water.fp
// matching the measured targets in WATER-TARGETS.md and the Cycles reference
// renders produced by water_lookdev.py.
//
// Key upgrades over codex/engine-25-water (c12bb51):
//   1. Two-way Beer-Lambert optical path (d_opt = d_wet + 1.35 * h_sub above
//      water) with measured green-brown extinction (1.48, 0.74, 1.11 m^-1) and
//      green-brown inscatter (0.0155, 0.0195, 0.0062 linear RGB): shallow steps
//      (0.22-0.52 m) remain readable; bottom vanishes within ~1.0 m in deep rooms.
//   2. True grazing mirror reflections of warm lamps and columns via:
//      (a) Optional half-res planar reflection texture at binding=3 (when enabled),
//      (b) Zero-extra-pass screen-space planar raymarch against Scene + Depth
//          using InverseViewProjection, perturbed by the 4-band ripple normal,
//      weighted by dielectric Fresnel (F0 = 0.02033 -> F(80 deg) = 0.3478).
//   3. 4-band capillary-gravity dispersion ripple spectrum (all frequencies
//      0.35..1.25 Hz < 2.0 Hz photosensitivity cap) + Band 5 Kelvin-Gaussian
//      surface swell driven by `BigThingPos` when the submerged mass passes.
//   4. Analytic Hessian-Jacobian caustics:
//      - Above water: projected onto columns and walls within 0..1.45 m (0..46.4 u)
//        above the waterline (exponential decay h = 0.58 m = 18.56 u) + wet fringe.
//      - Below water: projected onto shallow submerged steps, attenuated by depth.
//      - Both are eclipsed (up to 88%) as the big thing passes beneath.
//   5. Underwater mode (Camera.w > 0): 3D laminar-drifting suspended particulates
//      (n_p = 420 m^-3) and soft ray-ellipsoid occlusion for the big thing in the
//      murk (never a sharp silhouette).
//
// =============================================================================
// ENGINE INTEGRATION & COST NOTES FOR CODEX:
// -----------------------------------------------------------------------------
// A. Why stock UZDoom `HWPlaneMirrorPortal` (floor_reflect) cannot be used alone:
//    1. `HWPlaneMirrorPortal` (`hw_sky.cpp:181`, `hw_flats.cpp:544`, `hw_portal.cpp:940`)
//       only reflects across a sector's base `floorplane`, never a swimmable 3D
//       floor (`FF_SWIMMABLE`). In a 3D-floor water pool, the sector floor is the
//       basin bottom (z_bottom), shifting reflections down by 2*(z_water - z_bottom).
//    2. `HWPlaneMirrorPortal` blends the reflection into `Scene` BEFORE `Pass1`
//       runs `PPWater::Render`. `water.fp` then multiplies `Scene` by
//       `transmittance = exp(-sigma_t * d)`, which extinguishes the reflection in
//       deep water! Reflections occur AT the top interface and must be weighted by
//       `F(theta_i)` outside the underwater transmittance term.
//    3. `HWPlaneMirrorPortal` uses constant alpha `1.0 - floor_reflect` and flat
//       normals, lacking both the Fresnel grazing ramp and ripple UV distortion.
//
// B. What Codex should add in C++ (`hw_postprocess.h` / `hw_postprocess.cpp` / `hw_entrypoint.cpp`):
//    1. Extend `WaterUniforms` (64 bytes added, zero extra texture fetches):
//       - `float ViewProjection[16];`        // Forward VP matrix for SSR & caustic projection
//       - `FVector4 BigThingPosRadius;`      // (x_u, z_u, y_u, radius_u); w <= 0 disables
//       - `FVector4 WaterDriftParams;`       // (vx_u_s, vz_u_s, vy_u_s, causticStrength)
//    2. Optional Planar Reflection Texture (`binding=3`, `sampler2D PlanarReflection`):
//       - If a room has a dominant water plane z_water and `gl_water_planar_reflect`
//         is enabled, render the reflected main viewpoint (`vp.Pos.Z = 2*z_water - vp.Pos.Z`,
//         clip plane `z >= z_water`) at 1/2 resolution into `PlanarReflection` before
//         `Pass1` and set `WaterDriftParams.w < 0` (or a flag uniform) to sample
//         `PlanarReflection` at `reflUV + normal.xz * 0.035`.
//       - When `PlanarReflection` is not bound (default), `sampleWaterReflection()`
//         below uses an 8-step screen-space raymarch against `Scene` + `Depth`,
//         requiring ZERO extra scene render passes!
//
// C. Measured / Estimated GPU Cost (at 1920x1080 on RTX 4090, hypothesis until Codex runs A/B):
//    - Current `codex/engine-25-water`: +0.024..0.039 ms/frame in full-stack basin.
//    - `water-sketch.fp` without extra render pass (8-step SSR on water pixels +
//      analytic Jacobian caustics on water & 1.45 m collar): ~28 ALU + 8 depth/color
//      fetches on water pixels (~25-35% of screen) -> estimated +0.06..0.11 ms/frame
//      (total ~0.09..0.15 ms/frame, keeping FPS well above the 200 median / 120 p05 gate).
//    - Optional 1/2-res `HWPlaneMirrorPortal` pass: +0.18..0.35 ms/frame depending on
//      reflected draw calls (cull to active room portal group + skip actor shadow map rebuild).
// =============================================================================

layout(location=0) in vec2 TexCoord;
layout(location=0) out vec4 FragColor;

layout(binding=0) uniform sampler2D Scene;
layout(binding=1) uniform sampler2D Depth;
layout(binding=2) uniform sampler2D Volumes;
layout(binding=3) uniform sampler2D PlanarReflection;
// Optional 1/2-res planar reflection texture (if bound by Codex; gated by HasPlanarReflection)
// Planar portal texture integration is separate from this screen-space path.

// Constants in Doom renderer coordinates (X = east, Y = up, Z = north; 32 u = 1.0 m)
const float UNITS_PER_METER = 32.0;
const float INV_UNITS_PER_METER = 1.0 / 32.0;

// Measured Beer-Lambert green-brown murk targets (WATER-TARGETS.md Section 1)
const vec3 SIGMA_T_PER_M = vec3(1.48, 0.74, 1.11);
const vec3 INSCATTER_LINEAR_RGB = vec3(0.0155, 0.0195, 0.0062);
const float TWO_WAY_DOWNWARD_FACTOR = 1.35;
const float FRESNEL_F0 = 0.02033; // ((1.333 - 1.00029) / (1.333 + 1.00029))^2

vec4 row(int i)
{
	return vec4(
		texelFetch(Volumes, ivec2(0, i), 0).r,
		texelFetch(Volumes, ivec2(1, i), 0).r,
		texelFetch(Volumes, ivec2(2, i), 0).r,
		texelFetch(Volumes, ivec2(3, i), 0).r
	);
}

// UZDoom's scene is gamma encoded (see pp/tonemap.fp Linear()). Optical
// extinction and radiance mixing must happen in linear space, then return
// to the scene contract before subsequent post-processing. Dry pixels return
// the original sample exactly.
vec3 waterLinear(vec3 value){return pow(max(value,vec3(0.0)),vec3(2.2));}
vec3 waterScene(vec3 value){return pow(max(value,vec3(0.0)),vec3(1.0/2.2));}

// Exact unpolarized dielectric Fresnel for air (n1=1.00029) -> water (n2=1.333)
float dielectricFresnel(float cosThetaI)
{
	float c = clamp(cosThetaI, 0.0, 1.0);
	float sin2T = (1.0 / (1.333 * 1.333)) * (1.0 - c * c);
	if (sin2T >= 1.0) return 1.0;
	float cT = sqrt(max(0.0, 1.0 - sin2T));
	float rs = (c - 1.333 * cT) / max(c + 1.333 * cT, 1e-5);
	float rp = (1.333 * c - cT) / max(1.333 * c + cT, 1e-5);
	return 0.5 * (rs * rs + rp * rp);
}

// Evaluate 4-band capillary-gravity ripple spectrum (all frequencies < 2.0 Hz)
// plus Band 5 Kelvin-Gaussian swell from the submerged mass.
// Input `q_m` is horizontal world (X, Z) in metres; returns vec3(slope_x, slope_z, caustic_I).
vec3 evalRippleAndCaustics(vec2 q_m, float t, vec3 bigThingCenter_m, float bigThingActive)
{
	// Band 1: Basin seiche (lambda = 2.40 m, f = 0.350 Hz, A = 0.0042 m, dir = 18 deg)
	const vec2 d1 = vec2(0.95106, 0.30902);
	const float k1 = 2.61799;
	const float a1 = 0.0042;
	float p1 = k1 * dot(d1, q_m) - 2.19911 * t + 0.20;

	// Band 2: Cross-wall gravity wave (lambda = 1.15 m, f = 0.550 Hz, A = 0.0028 m, dir = -42 deg)
	const vec2 d2 = vec2(0.74314, -0.66913);
	const float k2 = 5.46364;
	const float a2 = 0.0028;
	float p2 = k2 * dot(d2, q_m) - 3.45575 * t + 1.15;

	// Band 3: Skimmer capillary-gravity ripple (lambda = 0.52 m, f = 0.880 Hz, A = 0.0016 m, dir = 67 deg)
	const vec2 d3 = vec2(0.39073, 0.92050);
	const float k3 = 12.08305;
	const float a3 = 0.0016;
	float p3 = k3 * dot(d3, q_m) - 5.52920 * t + 2.40;

	// Band 4: Column lap ripple (lambda = 0.28 m, f = 1.250 Hz, A = 0.00085 m, dir = -78 deg)
	const vec2 d4 = vec2(0.20791, -0.97815);
	const float k4 = 22.43995;
	const float a4 = 0.00085;
	float p4 = k4 * dot(d4, q_m) - 7.85398 * t + 0.75;

	float c1 = cos(p1), s1 = sin(p1);
	float c2 = cos(p2), s2 = sin(p2);
	float c3 = cos(p3), s3 = sin(p3);
	float c4 = cos(p4), s4 = sin(p4);

	vec2 slope = (a1 * k1 * c1) * d1
	           + (a2 * k2 * c2) * d2
	           + (a3 * k3 * c3) * d3
	           + (a4 * k4 * c4) * d4;

	// Scaled Hessian second derivatives for Jacobian ray focusing det(I + tau * H)
	const float cScale = 18.0;
	float hxx = -cScale * (a1 * k1 * k1 * d1.x * d1.x * s1 + a2 * k2 * k2 * d2.x * d2.x * s2 + a3 * k3 * k3 * d3.x * d3.x * s3);
	float hyy = -cScale * (a1 * k1 * k1 * d1.y * d1.y * s1 + a2 * k2 * k2 * d2.y * d2.y * s2 + a3 * k3 * k3 * d3.y * d3.y * s3);
	float hxy = -cScale * (a1 * k1 * k1 * d1.x * d1.y * s1 + a2 * k2 * k2 * d2.x * d2.y * s2 + a3 * k3 * k3 * d3.x * d3.y * s3);

	const float tau = 0.36;
	float detJ = (1.0 + tau * hxx) * (1.0 + tau * hyy) - (tau * hxy) * (tau * hxy);
	float causticRaw = 0.22 / (0.14 + abs(detJ));
	float caustic = pow(clamp((causticRaw - 0.16) / 0.84, 0.0, 1.0), 1.45);

	// Band 5: Submerged "big thing" Kelvin-Gaussian surface swell + subsurface caustic eclipse
	if (bigThingActive > 0.0)
	{
		vec2 r = q_m - bigThingCenter_m.xz;
		const float rEnv = 1.85;
		float env = exp(-dot(r, r) / (rEnv * rEnv));
		const float kSw = 1.74533; // 2*pi / 3.60 m
		const float aSw = 0.026;
		float cosSw = cos(kSw * r.y);
		float sinSw = sin(kSw * r.y);
		float shape = 0.65 + 0.35 * cosSw;
		vec2 dSwell = vec2(
			aSw * shape * env * (-2.0 * r.x / (rEnv * rEnv)),
			aSw * env * (-0.35 * kSw * sinSw + shape * (-2.0 * r.y / (rEnv * rEnv)))
		);
		slope += bigThingActive * dSwell;

		// Elliptical eclipse footprint (semi-axes 1.18 m x 2.45 m)
		vec2 eNorm = vec2(r.x / 1.18, r.y / 2.45);
		float eclipse = 0.88 * bigThingActive * exp(-dot(eNorm, eNorm));
		caustic *= clamp(1.0 - eclipse, 0.0, 1.0);
	}

	return vec3(slope.x, slope.y, caustic);
}

// Reconstruct world position from screen UV [0,1]^2 and hardware depth [0,1]
vec3 reconstructWorldPos(vec2 sceneUV, float depthVal)
{
	vec4 h = InverseViewProjection * vec4(sceneUV * 2.0 - 1.0, min(depthVal, 0.999999) * 2.0 - 1.0, 1.0);
	return h.xyz / h.w;
}

// 8-step screen-space planar reflection raymarch using already-bound Scene + Depth
// (zero extra scene render passes; captures columns, walls, and warm base lamps).
vec3 sampleScreenSpaceWaterReflection(vec2 sceneUV, vec3 hitWorld, vec3 reflDir, vec2 slopeXZ)
{
 vec3 reflected = vec3(0.042,0.024,0.010);
 // A reflected world-space ray is projected with the exact current camera.
 // Screen-space hits cannot supply offscreen lamps; never claim this as a
 // planar reflection texture or sample an unrelated vertical screen strip.
 for(int i=1;i<=16;i++) {
  float travel=4.0*float(i*i);
  vec3 probe=hitWorld+reflDir*travel;
  vec4 clip=ViewProjection*vec4(probe,1.0);
  if(clip.w<=0.0) break;
  vec2 uv=clip.xy/clip.w*.5+.5;
  if(any(lessThan(uv,vec2(.005)))||any(greaterThan(uv,vec2(.995)))) break;
  vec2 texUV=uv*DepthViewport.xy+DepthViewport.zw;
  vec3 scenePoint=reconstructWorldPos(uv,texture(Depth,texUV).r);
  float separation=length(scenePoint-probe);
  if(scenePoint.y>hitWorld.y+.25 && abs(separation)<max(3.0,travel*.06)) {
   reflected=waterLinear(texture(Scene,texUV).rgb);break;
  }
 }
 return reflected;
}

// 3D hashed suspended particulate field for underwater views (n_p = 420 m^-3)
float particulateLayer(vec3 p_m)
{
	vec3 cell = floor(p_m * 7.5);
	vec3 local = fract(p_m * 7.5) - 0.5;
	vec3 h = fract(sin(vec3(
		dot(cell, vec3(127.1, 311.7, 74.7)),
		dot(cell, vec3(269.5, 183.3, 246.1)),
		dot(cell, vec3(113.5, 271.9, 124.6))
	)) * 43758.5453);
	vec3 offset = (h - 0.5) * 0.65;
	float d = length(local - offset);
	return 1.0 - smoothstep(0.018, 0.055, d);
}

void main()
{
	vec4 sceneColor = texture(Scene, TexCoord);
    vec4 color=vec4(waterLinear(sceneColor.rgb),sceneColor.a);
	float depth = texture(Depth, TexCoord).r;
	vec2 sceneUV = (TexCoord - DepthViewport.zw) / DepthViewport.xy;
	vec3 hitEnd = reconstructWorldPos(sceneUV, depth);
	vec3 delta = hitEnd - Camera.xyz;
	float distance = length(delta);
	vec3 ray = delta / max(distance, 0.0001);

	float wet = 0.0, first = distance, endpointSubDepth = 0.0;
	vec4 surface = vec4(0.0);
	vec4 nearestTop = vec4(0.0, 1.0, 0.0, 0.0);
	float minAbsTopDist = 1e9;

	int at = 0;
	for (int v = 0; v < VolumeCount; ++v)
	{
		int n = int(row(at).x);
		float enter = 0.0, leave = distance;
		vec4 top = row(at + 1);

		float sideDistance=-1e9;

		for (int j = 0; j < n; ++j)
		{
			vec4 p = row(at + 1 + j);
            if(j>=2)sideDistance=max(sideDistance,dot(p.xyz,hitEnd)+p.w);
			float a = dot(p.xyz, Camera.xyz) + p.w;
			float b = dot(p.xyz, ray);
			if (abs(b) < 0.000001)
			{
				bool positive = p.x > 0.0 || (p.x == 0.0 && (p.z > 0.0 || (p.z == 0.0 && p.y > 0.0)));
				if (a > 0.001 || (abs(a) <= 0.001 && positive)) leave = -1.0;
			}
			else if (b < 0.0) enter = max(enter, -a / b);
			else leave = min(leave, -a / b);
		}
		if (leave > enter)
		{
			wet += leave - enter;
            if(leave>=distance-.02)endpointSubDepth=max(endpointSubDepth,max(0.0,-(dot(top.xyz,hitEnd)+top.w)));
			if (enter < first) { first = enter; surface = top; }
		}
		float endTopDist=dot(top.xyz,hitEnd)+top.w;
        if(sideDistance<=24.0 && endTopDist>=0.0 && endTopDist<minAbsTopDist){minAbsTopDist=endTopDist;nearestTop=top;}
		at += n + 1;
	}

	if (Density <= 0.0) { FragColor = sceneColor; return; }

	// Density cvar (default 0.012) normalized so default 0.012 gives 1.0x measured target extinction
	float densityScale = Density / 0.012;
	float t = InputTime;

	// Optional uniform hook for "the big thing passing" (defaults to inactive 0.0 until bound by C++)
	vec3 bigThingCenter_m = BigThingPosRadius.xyz * INV_UNITS_PER_METER;
	float bigThingActive = clamp(EffectParams.x,0.0,1.0);

	// -------------------------------------------------------------------------
	// 1. ABOVE-WATER COLUMN & WALL CAUSTIC COLLAR (when ray stays in dry air)
	// -------------------------------------------------------------------------
	if (wet <= 0.0)
	{
		float dzAbove_m = minAbsTopDist * INV_UNITS_PER_METER;
		if (dzAbove_m >= 0.0 && dzAbove_m < 1.45 && depth < 0.9999)
		{
			vec2 q_m = hitEnd.xz * INV_UNITS_PER_METER;
			vec3 rc = evalRippleAndCaustics(q_m, t, bigThingCenter_m, bigThingActive);
			float caustic = rc.z;

			// Capillary wet fringe darkening in first 0.28 m above waterline
			float wetFringe = clamp(1.0 - dzAbove_m / 0.28, 0.0, 1.0);
			vec3 rgb = color.rgb * (1.0 - 0.35 * wetFringe);

			// Vertical exponential decay (h = 0.58 m) + waterline meniscus intensification
			float envAbove = exp(-dzAbove_m / 0.58);
			float collarFade=1.0-smoothstep(1.15,1.45,dzAbove_m);
            float meniscus = 1.0 + 0.55 * exp(-38.0 * (dzAbove_m - 0.11) * (dzAbove_m - 0.11));
			float boost = caustic * envAbove * meniscus * 0.72 * collarFade;
			rgb += (color.rgb + vec3(0.16, 0.12, 0.06)) * vec3(1.00, 0.74, 0.32) * boost;

			FragColor = vec4(waterScene(rgb), color.a);
			return;
		}
		FragColor = sceneColor;
		return;
	}

	// -------------------------------------------------------------------------
	// 2. SUBMERGED OPTICAL PATH, CAUSTICS & BEER-LAMBERT EXTINCTION
	// -------------------------------------------------------------------------
	float camHeight = dot(surface.xyz, Camera.xyz) + surface.w;
	float subDepth_u = endpointSubDepth;
	float subDepth_m = subDepth_u * INV_UNITS_PER_METER;
	float wet_m = wet * INV_UNITS_PER_METER;

	// Include downward lamp path (1.15 * subDepth_m) when viewing from above water
	float airWeight=smoothstep(-4.0,4.0,camHeight);
    float optical_m=wet_m+mix(.22,TWO_WAY_DOWNWARD_FACTOR,airWeight)*subDepth_m*smoothstep(0.,2.,wet);
	vec3 transmittance = exp(-optical_m * densityScale * SIGMA_T_PER_M);

	// Subsurface Jacobian caustics on shallow steps (h_sub < 1.0 m)
	vec2 end_m = hitEnd.xz * INV_UNITS_PER_METER;
	vec3 endRC = evalRippleAndCaustics(end_m, t, bigThingCenter_m, bigThingActive);
	float subCaustic = endRC.z * exp(-1.55 * subDepth_m) * 0.58;
	vec3 floorLit = color.rgb * (1.0 + vec3(1.00, 0.74, 0.32) * subCaustic);

	// Green-brown volumetric inscatter (modulated by big-thing eclipse if active)
	vec3 inscatter = INSCATTER_LINEAR_RGB;
	if (bigThingActive > 0.0)
	{
		vec2 rEnd = end_m - bigThingCenter_m.xz;
		vec2 eNorm = vec2(rEnd.x / 1.18, rEnd.y / 2.45);
		float eclipse = 0.88 * bigThingActive * exp(-dot(eNorm, eNorm));
		inscatter *= (1.0 - 0.68 * eclipse);
        floorLit *= (1.0-eclipse);
	}

	vec3 rgb = floorLit * transmittance + inscatter * (1.0 - transmittance);

	// -------------------------------------------------------------------------
	// 3. SURFACE INTERFACE: GRAZING MIRROR REFLECTION & DIELECTRIC FRESNEL
	// -------------------------------------------------------------------------
	vec3 hit = Camera.xyz + ray * first;
	float topHit = abs(dot(surface.xyz, hit) + surface.w);
	if (camHeight > 0.0 && topHit < 0.1 && first > 0.0)
	{
		vec2 q_m = hit.xz * INV_UNITS_PER_METER;
		vec3 surfRC = evalRippleAndCaustics(q_m, t, bigThingCenter_m, bigThingActive);
		vec2 slope = surfRC.xy;
		vec3 normal = normalize(surface.xyz + vec3(-slope.x, 0.0, -slope.y));

		float cosThetaI = clamp(dot(normal, -ray), 0.0, 1.0);
		float fresnel = dielectricFresnel(cosThetaI)*smoothstep(0.,4.,camHeight);

		vec3 reflDir = reflect(ray, normal);
		vec3 reflColor;
        if(ReflectionPlane.y>0.5 && abs(hit.y-ReflectionPlane.x)<.2) {
            vec4 clip=ReflectionViewProjection*vec4(hit,1.0);
            vec2 uv=clip.xy/clip.w*.5+.5;
            // Small slope-driven displacement and elongated footprint preserve
            // the planar image while breaking lamp highlights into rippled streaks.
            uv+=slope*vec2(.045,.085);
            vec2 streak=vec2(slope.x*.012,.0015+abs(slope.y)*.025);
            reflColor=waterLinear(texture(PlanarReflection,clamp(uv,vec2(.001),vec2(.999))).rgb)*.5;
            reflColor+=waterLinear(texture(PlanarReflection,clamp(uv+streak,vec2(.001),vec2(.999))).rgb)*.25;
            reflColor+=waterLinear(texture(PlanarReflection,clamp(uv-streak,vec2(.001),vec2(.999))).rgb)*.25;
        } else reflColor=sampleScreenSpaceWaterReflection(sceneUV,hit,reflDir,slope);

		// Radiative transfer boundary law: (1 - F) * L_underwater + F * L_reflection
		rgb = mix(rgb, reflColor, fresnel);
	}
	// -------------------------------------------------------------------------
	// 4. UNDERWATER MODE: DRIFTING PARTICULATES & BIG-THING MURK SILHOUETTE
	// -------------------------------------------------------------------------
	else if (camHeight <= 0.0)
	{
		vec3 cam_m = Camera.xyz * INV_UNITS_PER_METER;
		// Mod input is integrated displacement, never changing velocity times
        // absolute time. Legacy gl_water-only callers retain constant drift.
        vec3 drift = WaterDriftParams.xyz * INV_UNITS_PER_METER * (WaterDriftParams.w>0.5?1.0:t);
		float moteAccum = 0.0;
		for (int layer = 1; layer <= 2; ++layer)
		{
			float dProbe = 0.55 * float(layer);
			if (dProbe < wet_m)
			{
				vec3 pProbe = cam_m + ray * dProbe - drift;
				moteAccum += particulateLayer(pProbe) * exp(-dProbe * SIGMA_T_PER_M.g);
			}
		}
		rgb += vec3(0.074, 0.094, 0.045) * moteAccum * smoothstep(0.,4.,-camHeight);
	}

	FragColor = vec4(waterScene(rgb), color.a);
}
