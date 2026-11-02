/*
** hw_aabbtree.cpp
**
** AABB-tree used for ray testing
**
**---------------------------------------------------------------------------
**
** Copyright 2017 Magnus Norddahl
** Copyright 2017-2025 GZDoom Maintainers and Contributors
** Copyright 2025-2026 UZDoom Maintainers and Contributors
**
** SPDX-License-Identifier: GPL-3.0-or-later
**
**---------------------------------------------------------------------------
**
*/

#include <algorithm>
#include <cmath>
#include "hw_aabbtree.h"

namespace hwrenderer
{

TArray<int> LevelAABBTree::FindNodePath(unsigned int line, unsigned int node)
{
	const AABBTreeNode &n = nodes[node];

	if (n.aabb_left > treelines[line].x || n.aabb_right < treelines[line].x ||
		n.aabb_top > treelines[line].y || n.aabb_bottom < treelines[line].y)
	{
		return {};
	}

	TArray<int> path;
	if (n.line_index == -1)
	{
		path = FindNodePath(line, n.left_node);
		if (path.Size() == 0)
			path = FindNodePath(line, n.right_node);

		if (path.Size())
			path.Push(node);
	}
	else if (n.line_index == (int)line)
	{
		path.Push(node);
	}
	return path;
}

double LevelAABBTree::RayTest(const DVector3 &ray_start, const DVector3 &ray_end, const float *casters, int caster_count)
{
	// Precalculate some of the variables used by the ray/line intersection test
	DVector2 raydelta = (ray_end - ray_start).XY();
	double raydist2 = raydelta | raydelta;
	DVector2 raynormal = DVector2(raydelta.Y, -raydelta.X);
	double rayd = raynormal | ray_start.XY();
	if (raydist2 < 1.0)
		return 1.0f;

	double hit_fraction = 1.0;

	// Walk the tree nodes
	int stack[32];
	int stack_pos = 1;
	stack[0] = nodes.Size() - 1; // root node is the last node in the list
	while (stack_pos > 0)
	{
		int node_index = stack[stack_pos - 1];

		if (!OverlapRayAABB(ray_start.XY(), ray_end.XY(), nodes[node_index]))
		{
			// If the ray doesn't overlap this node's AABB we're done for this subtree
			stack_pos--;
		}
		else if (nodes[node_index].line_index != -1) // isLeaf(node_index)
		{
			// We reached a leaf node. Do a ray/line intersection test to see if we hit the line.
			hit_fraction = std::min(IntersectRayLine(ray_start.XY(), ray_end.XY(), nodes[node_index].line_index, raydelta, rayd, raydist2), hit_fraction);
			stack_pos--;
		}
		else if (stack_pos == 32)
		{
			stack_pos--; // stack overflow - tree is too deep!
		}
		else
		{
			// The ray overlaps the node's AABB. Examine its child nodes.
			stack[stack_pos - 1] = nodes[node_index].left_node;
			stack[stack_pos] = nodes[node_index].right_node;
			stack_pos++;
		}
	}

	// Fold circle casters into the result (wishlist item 22a: actor columns in the 2D shadow map).
	//
	// A caster is treated as an infinite vertical column whose cross section is a 2D circle.
	// For each circle that the ray crosses we use the FAR ray/circle intersection, not the
	// near one. This is the self-shadow trick: a fragment on the caster's own surface lies
	// on or inside the circle, at or before the far exit, so it compares against a stored
	// distance that is at least its own and stays lit. Everything behind the far exit is
	// shadowed. Using the near intersection instead would put the caster's front surface
	// past the stored distance and black the caster out.
	//
	// The map is 2D and z-less by design (see hw_shadowmap.cpp), so the column has no
	// height: a light under a floor already lights through it, and this only adds the
	// same 2D behaviour for actors.
	if (caster_count > 0 && casters != nullptr)
	{
		double raylen = sqrt(raydist2);
		DVector2 raystart = ray_start.XY();

		for (int i = 0; i < caster_count; i++)
		{
			const float *c = casters + i * 4;
			double cr = c[2];
			if (cr <= 0.0)
				continue;

			// Cheap early-out: skip the circle if its nearest point is beyond the ray end.
			DVector2 oc(c[0] - raystart.X, c[1] - raystart.Y);
			double oclen = sqrt(oc | oc);

			// A light inside (or on) a caster's circle belongs to the caster -
			// a creature's own glow, the player's flashlight. Every ray from
			// such a light exits the circle within roughly one diameter, so
			// folding the far exit in would clamp the whole light's reach to
			// the caster's size and black the light out. Skip the caster for
			// such lights instead; the carried light then reaches past its
			// owner, which is what a carried light should do. (The tradeoff:
			// the owner's column no longer occludes that one light, so things
			// behind the owner stay lit for it. Acceptable - the light sits
			// inside the body.) The 1.0 epsilon absorbs float position noise
			// for a light placed exactly on the circle.
			if (oclen <= cr + 1.0)
				continue;

			if (oclen - cr >= raylen)
				continue;

			// Ray/circle intersection. t_center is the fractional position of the
			// closest point on the ray line to the circle center; h is half the
			// chord length in ray fractions.
			double t_center = (oc | raydelta) / raydist2;
			DVector2 closest = raystart + raydelta * t_center;
			DVector2 diff = closest - DVector2(c[0], c[1]);
			double d2 = diff | diff;
			if (d2 >= cr * cr)
				continue; // ray misses the circle

			double t_far = t_center + sqrt(cr * cr - d2) / raylen;
			if (t_far > 0.0)
				hit_fraction = std::min(hit_fraction, t_far);
		}
	}

	return hit_fraction;
}

bool LevelAABBTree::OverlapRayAABB(const DVector2 &ray_start2d, const DVector2 &ray_end2d, const AABBTreeNode &node)
{
	// To do: simplify test to use a 2D test
	DVector3 ray_start = DVector3(ray_start2d, 0.0);
	DVector3 ray_end = DVector3(ray_end2d, 0.0);
	DVector3 aabb_min = DVector3(node.aabb_left, node.aabb_top, -1.0);
	DVector3 aabb_max = DVector3(node.aabb_right, node.aabb_bottom, 1.0);

	// Standard 3D ray/AABB overlapping test.
	// The details for the math here can be found in Real-Time Rendering, 3rd Edition.
	// We could use a 2D test here instead, which would probably simplify the math.

	DVector3 c = (ray_start + ray_end) * 0.5f;
	DVector3 w = ray_end - c;
	DVector3 h = (aabb_max - aabb_min) * 0.5f; // aabb.extents();

	c -= (aabb_max + aabb_min) * 0.5f; // aabb.center();

	DVector3 v = DVector3(fabs(w.X), fabs(w.Y), fabs(w.Z));

	if (fabs(c.X) > v.X + h.X || fabs(c.Y) > v.Y + h.Y || fabs(c.Z) > v.Z + h.Z)
		return false; // disjoint;

	if (fabs(c.Y * w.Z - c.Z * w.Y) > h.Y * v.Z + h.Z * v.Y ||
		fabs(c.X * w.Z - c.Z * w.X) > h.X * v.Z + h.Z * v.X ||
		fabs(c.X * w.Y - c.Y * w.X) > h.X * v.Y + h.Y * v.X)
		return false; // disjoint;

	return true; // overlap;
}

double LevelAABBTree::IntersectRayLine(const DVector2 &ray_start, const DVector2 &ray_end, int line_index, const DVector2 &raydelta, double rayd, double raydist2)
{
	// Check if two line segments intersects (the ray and the line).
	// The math below does this by first finding the fractional hit for an infinitely long ray line.
	// If that hit is within the line segment (0 to 1 range) then it calculates the fractional hit for where the ray would hit.
	//
	// This algorithm is homemade - I would not be surprised if there's a much faster method out there.

	const double epsilon = 0.0000001;
	const AABBTreeLine &line = treelines[line_index];

	DVector2 raynormal = DVector2(raydelta.Y, -raydelta.X);

	DVector2 line_pos(line.x, line.y);
	DVector2 line_delta(line.dx, line.dy);

	double den = raynormal | line_delta;
	if (fabs(den) > epsilon)
	{
		double t_line = (rayd - (raynormal | line_pos)) / den;
		if (t_line >= 0.0 && t_line <= 1.0)
		{
			DVector2 linehitdelta = line_pos + line_delta * t_line - ray_start;
			double t = (raydelta | linehitdelta) / raydist2;
			return t > 0.0 ? t : 1.0;
		}
	}

	return 1.0;
}


}
