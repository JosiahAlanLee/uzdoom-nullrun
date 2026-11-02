/*
** shadowmap.fp
**
**
**
**---------------------------------------------------------------------------
**
** Copyright 2017-2025 GZDoom Maintainers and Contributors
** Copyright 2025-2026 UZDoom Maintainers and Contributors
**
** SPDX-License-Identifier: GPL-3.0-or-later
**
**---------------------------------------------------------------------------
**
*/

layout(location=0) in vec2 TexCoord;
layout(location=0) out vec4 FragColor;

// A node in an AABB binary tree with lines stored in the leaf nodes
struct GPUNode
{
	vec2 aabb_min;  // Min xy values for the axis-aligned box containing the node and its subtree
	vec2 aabb_max;  // Max xy values
	int left;       // Left subnode index
	int right;      // Right subnode index
	int line_index; // Line index if it is a leaf node, otherwise -1
	int padding;    // Unused - maintains 16 byte alignment
};

// 2D line segment, referenced by leaf nodes
struct GPULine
{
	vec2 pos;       // Line start position
	vec2 delta;     // Line end position - line start position
};

layout(std430, binding = 4) buffer LightNodes
{
	GPUNode nodes[];
};

layout(std430, binding = 5) buffer LightLines
{
	GPULine lines[];
};

layout(std430, binding = 6) buffer LightList
{
	vec4 lights[];
};

// Actor column casters (wishlist item 22a): vec4(x, y, radius, unused) per actor.
// Binding point 8: LIGHTCASTERS_BINDINGPOINT in shaderuniforms.h (7 is the bone buffer).
// When the feature is off, ActorCasterCount is 0 and the buffer is empty.
layout(std430, binding = 8) buffer LightActorCasters
{
	vec4 casters[];
};

// Overlap test between line segment and axis-aligned bounding box. Returns true if they overlap.
bool overlapRayAABB(vec2 ray_start2d, vec2 ray_end2d, vec2 aabb_min2d, vec2 aabb_max2d)
{
	// To do: simplify test to use a 2D test
	vec3 ray_start = vec3(ray_start2d, 0.0);
	vec3 ray_end = vec3(ray_end2d, 0.0);
	vec3 aabb_min = vec3(aabb_min2d, -1.0);
	vec3 aabb_max = vec3(aabb_max2d, 1.0);

	vec3 c = (ray_start + ray_end) * 0.5f;
	vec3 w = ray_end - c;
	vec3 h = (aabb_max - aabb_min) * 0.5f; // aabb.extents();

	c -= (aabb_max + aabb_min) * 0.5f; // aabb.center();

	vec3 v = abs(w);

	if (abs(c.x) > v.x + h.x || abs(c.y) > v.y + h.y || abs(c.z) > v.z + h.z)
		return false; // disjoint;

	if (abs(c.y * w.z - c.z * w.y) > h.y * v.z + h.z * v.y ||
		abs(c.x * w.z - c.z * w.x) > h.x * v.z + h.z * v.x ||
		abs(c.x * w.y - c.y * w.x) > h.x * v.y + h.y * v.x)
		return false; // disjoint;

	return true; // overlap;
}

// Intersection test between two line segments.
// Returns the intersection point as a value between 0-1 on the ray line segment. 1.0 if there was no hit.
float intersectRayLine(vec2 ray_start, vec2 ray_end, int line_index, vec2 raydelta, float rayd, float raydist2)
{
	const float epsilon = 0.0000001;
	GPULine line = lines[line_index];

	vec2 raynormal = vec2(raydelta.y, -raydelta.x);

	float den = dot(raynormal, line.delta);
	if (abs(den) > epsilon)
	{
		float t_line = (rayd - dot(raynormal, line.pos)) / den;
		if (t_line >= 0.0 && t_line <= 1.0)
		{
			vec2 linehitdelta = line.pos + line.delta * t_line - ray_start;
			float t = dot(raydelta, linehitdelta) / raydist2;
			return t > 0.0 ? t : 1.0;
		}
	}

	return 1.0;
}

// Returns true if an AABB tree node is a leaf node. Leaf nodes contains a line.
bool isLeaf(int node_index)
{
	return nodes[node_index].line_index != -1;
}

// Perform ray intersection test between the ray line segment and all the lines in the AABB binary tree.
// Returns the intersection point as a value between 0-1 on the ray line segment. 1.0 if there was no hit.
float rayTest(vec2 ray_start, vec2 ray_end)
{
	vec2 raydelta = ray_end - ray_start;
	float raydist2 = dot(raydelta, raydelta);
	vec2 raynormal = vec2(raydelta.y, -raydelta.x);
	float rayd = dot(raynormal, ray_start);
	if (raydist2 < 1.0)
		return 1.0;

	float t = 1.0;

	// Walk the AABB binary tree searching for nodes touching the ray line segment's AABB box.
	// When it reaches a leaf node, use a line segment intersection test to see if we got a hit.

	int stack[32];
	int stack_pos = 1;
	stack[0] = NodesCount - 1;
	while (stack_pos > 0)
	{
		int node_index = stack[stack_pos - 1];

		if (!overlapRayAABB(ray_start, ray_end, nodes[node_index].aabb_min, nodes[node_index].aabb_max))
		{
			stack_pos--;
		}
		else if (isLeaf(node_index))
		{
			t = min(intersectRayLine(ray_start, ray_end, nodes[node_index].line_index, raydelta, rayd, raydist2), t);
			stack_pos--;
		}
		else if (stack_pos == 32)
		{
			stack_pos--; // stack overflow
		}
		else
		{
			stack[stack_pos - 1] = nodes[node_index].left;
			stack[stack_pos] = nodes[node_index].right;
			stack_pos++;
		}
	}

	return t;
}

void main()
{
	// Find the light that belongs to this texel in the shadowmap texture we output to:

	int lightIndex = int(gl_FragCoord.y);

	vec4 light = lights[lightIndex];
	float radius = light.w;
	vec2 lightpos = light.xy;

	if (radius > 0.0)
	{
		// We found an active light. Calculate the ray direction for the texel.
		//
		// The texels are laid out so that there are four projections:
		//
		// * top-left to top-right
		// * top-right to bottom-right
		// * bottom-right to bottom-left
		// * bottom-left to top-left
		//
		vec2 raydir;
		float u = gl_FragCoord.x / ShadowmapQuality * 4.0;
		switch (int(u))
		{
		case 0: raydir = vec2(u * 2.0 - 1.0, 1.0); break;
		case 1: raydir = vec2(1.0, 1.0 - (u - 1.0) * 2.0); break;
		case 2: raydir = vec2(1.0 - (u - 2.0) * 2.0, -1.0); break;
		case 3: raydir = vec2(-1.0, (u - 3.0) * 2.0 - 1.0); break;
		}

		// Find the position for the ray starting at the light position and travelling until light contribution is zero:
		vec2 pixelpos = lightpos + raydir * radius;

		// Check if we hit any line between the light and the end position:
		float t = rayTest(lightpos, pixelpos);

		// Fold actor columns into the hit (wishlist item 22a).
		//
		// A caster is an infinite vertical column whose cross section is a 2D
		// circle. For each circle the ray crosses we store the FAR
		// ray/circle intersection. That is what keeps the caster's own
		// surface lit: a fragment on the caster lies on or inside the circle,
		// at or before the far exit, so its distance never exceeds the stored
		// one. A wall or floor behind the caster is beyond the far exit and
		// is shadowed. Using the near intersection instead would put the
		// caster's front surface past the stored distance and black it out.
		//
		// The map is 2D and z-less by design (see hw_shadowmap.cpp), so the
		// column has no height, exactly like the wall lines it is folded
		// into.
		vec2 raydelta = pixelpos - lightpos;
		float raydist2 = dot(raydelta, raydelta);
		if (ActorCasterCount > 0 && raydist2 >= 1.0)
		{
			float raylen = sqrt(raydist2);

			for (int i = 0; i < ActorCasterCount; i++)
			{
				vec4 caster = casters[i];
				float cr = caster.z;
				if (cr <= 0.0)
					continue;

				vec2 oc = caster.xy - lightpos;
				float oclen = length(oc);

				// A light inside (or on) a caster's circle belongs to the
				// caster - a creature's own glow, the player's flashlight.
				// Every ray from such a light exits the circle within roughly
				// one diameter, so folding the far exit in would clamp the
				// whole light's reach to the caster's size and black the
				// light out. Skip the caster for such lights; the carried
				// light then reaches past its owner. The 1.0 epsilon absorbs
				// float position noise for a light exactly on the circle.
				if (oclen <= cr + 1.0)
					continue;

				if (oclen - cr >= raylen)
					continue; // circle entirely beyond the ray end

				// t_center: fractional position of the closest point on the ray
				// line to the circle center; h: half the chord in ray fractions.
				float t_center = dot(oc, raydelta) / raydist2;
				vec2 closest = lightpos + raydelta * t_center;
				vec2 diff = closest - caster.xy;
				float d2 = dot(diff, diff);
				if (d2 >= cr * cr)
					continue; // ray misses the circle

				float t_far = t_center + sqrt(cr * cr - d2) / raylen;
				if (t_far > 0.0)
					t = min(t, t_far);
			}
		}

		// Calculate the square distance for the hit, if any:
		vec2 delta = (pixelpos - lightpos) * t;
		float dist2 = dot(delta, delta);

		FragColor = vec4(dist2, 0.0, 0.0, 1.0);
	}
	else
	{
		FragColor = vec4(1.0, 0.0, 0.0, 1.0);
	}
}
