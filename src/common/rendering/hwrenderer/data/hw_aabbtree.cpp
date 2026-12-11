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

double LevelAABBTree::RayTest(const DVector3 &ray_start, const DVector3 &ray_end, const float *casters, int caster_count, bool bounded)
{
	// Precalculate some of the variables used by the ray/line intersection test
	DVector2 raydelta = (ray_end - ray_start).XY();
	double raydist2 = raydelta | raydelta;
	double dz = ray_end.Z - ray_start.Z;
	if (!bounded && raydist2 < 1.0)
		return 1.0f;
	if (raydist2 + dz * dz < 1.0)
		return 1.0f;

	double hit_fraction = 1.0;

	if (raydist2 >= 1.0)
	{
		DVector2 raynormal = DVector2(raydelta.Y, -raydelta.X);
		double rayd = raynormal | ray_start.XY();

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
	}

	// Fold actor casters into the result (wishlist item 22a).
	// Each caster is stored as 8 floats: (x, y, radius, flags, zBottom, zTop, 0, 0).
	// When bounded is false, casters act as infinite 2D vertical columns using the far exit.
	// When bounded is true, casters are finite vertical cylinders clipped to [zBottom, zTop].
	if (caster_count > 0 && casters != nullptr)
	{
		double raylen = sqrt(raydist2);
		DVector2 raystart = ray_start.XY();

		for (int i = 0; i < caster_count; i++)
		{
			const float *c = casters + i * 8;
			double cr = c[2];
			if (cr <= 0.0)
				continue;

			DVector2 oc(c[0] - raystart.X, c[1] - raystart.Y);
			double oclen = sqrt(oc | oc);

			if (!bounded)
			{
				if (raydist2 < 1.0)
					continue;
				if (oclen <= cr + 1.0)
					continue;
				if (oclen - cr >= raylen)
					continue;

				double t_center = (oc | raydelta) / raydist2;
				DVector2 closest = raystart + raydelta * t_center;
				DVector2 diff = closest - DVector2(c[0], c[1]);
				double d2 = diff | diff;
				if (d2 >= cr * cr)
					continue;

				double t_far = t_center + sqrt(cr * cr - d2) / raylen;
				if (t_far > 0.0)
					hit_fraction = std::min(hit_fraction, t_far);
			}
			else
			{
				double zBot = c[4];
				double zTop = c[5];
				if (zTop <= zBot)
					continue;

				// Skip carried lights / own glow strictly inside the 3D caster cylinder.
				if (oclen <= cr + 1.0 && ray_start.Z >= zBot - 1.0 && ray_start.Z <= zTop + 1.0)
					continue;

				double t_cyl_near = -1.0e9;
				double t_cyl_far = 1.0e9;
				if (raydist2 > 1.0e-6)
				{
					if (oclen - cr >= raylen)
						continue;
					double t_center = (oc | raydelta) / raydist2;
					DVector2 closest = raystart + raydelta * t_center;
					DVector2 diff = closest - DVector2(c[0], c[1]);
					double d2 = diff | diff;
					if (d2 >= cr * cr)
						continue;
					double half_chord = sqrt(cr * cr - d2) / raylen;
					t_cyl_near = t_center - half_chord;
					t_cyl_far = t_center + half_chord;
				}
				else if (oclen >= cr)
				{
					continue;
				}

				double zBotEff = std::min(zBot + 0.5, zTop);
				double t_z_near = -1.0e9;
				double t_z_far = 1.0e9;
				if (fabs(dz) > 1.0e-6)
				{
					double t0 = (zBotEff - ray_start.Z) / dz;
					double t1 = (zTop - ray_start.Z) / dz;
					t_z_near = std::min(t0, t1);
					t_z_far = std::max(t0, t1);
				}
				else if (ray_start.Z < zBotEff || ray_start.Z > zTop)
				{
					continue;
				}

				double t_enter = std::max(t_cyl_near, t_z_near);
				double t_exit = std::min(t_cyl_far, t_z_far);
				if (t_enter < t_exit && t_exit > 0.0 && t_exit < 1.0)
					hit_fraction = std::min(hit_fraction, t_exit);
			}
		}
	}

	return hit_fraction;
}

bool LevelAABBTree::OverlapRayAABB(const DVector2 &ray_start2d, const DVector2 &ray_end2d, const AABBTreeNode &node)
{
	DVector2 c = (ray_start2d + ray_end2d) * 0.5;
	DVector2 w = ray_end2d - c;
	DVector2 h((node.aabb_right - node.aabb_left) * 0.5, (node.aabb_bottom - node.aabb_top) * 0.5);

	c.X -= (node.aabb_right + node.aabb_left) * 0.5;
	c.Y -= (node.aabb_bottom + node.aabb_top) * 0.5;

	DVector2 v(fabs(w.X), fabs(w.Y));

	if (fabs(c.X) > v.X + h.X || fabs(c.Y) > v.Y + h.Y)
		return false;

	if (fabs(c.X * w.Y - c.Y * w.X) > h.X * v.Y + h.Y * v.X)
		return false;

	return true;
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
