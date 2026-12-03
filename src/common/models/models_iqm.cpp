/*
** models_iqm.cpp
**
**
**
**---------------------------------------------------------------------------
**
** Copyright 2014-2016 Christoph Oelckers
** Copyright 2022-2025 GZDoom Maintainers and Contributors
** Copyright 2025-2026 UZDoom Maintainers and Contributors
**
** SPDX-License-Identifier: GPL-3.0-or-later
**
**---------------------------------------------------------------------------
**
*/

#include "filesystem.h"
#include "cmdlib.h"
#include "model_iqm.h"
#include "texturemanager.h"
#include "modelrenderer.h"
#include "engineerrors.h"
#include "dobject.h"
#include "bonecomponents.h"
#include "v_video.h"
#include "hw_bonebuffer.h"
#include "printf.h"
#include <algorithm>
#include <cmath>
#include <cstring>

static FString DescribeIQMName(const FString& fileName, const char* path, int lumpnum)
{
	if (fileName.IsNotEmpty()) return fileName;
	if (lumpnum >= 0)
	{
		const char* full = fileSystem.GetFileFullName(lumpnum);
		if (full && *full) return full;
	}
	if (path && *path) return path;
	return "<unknown.iqm>";
}

static size_t IQMFormatByteSize(IQMVertexArrayFormat fmt)
{
	switch (fmt)
	{
	case IQM_BYTE:
	case IQM_UBYTE:  return 1;
	case IQM_SHORT:
	case IQM_USHORT:
	case IQM_HALF:   return 2;
	case IQM_INT:
	case IQM_UINT:
	case IQM_FLOAT:  return 4;
	case IQM_DOUBLE: return 8;
	default:         return 0;
	}
}

static bool CheckIQMSection(const IQMFileReader& reader, const char* section, uint32_t count, uint32_t ofs, size_t elemSize, FString& outErr)
{
	constexpr uint64_t HEADER_BYTES = 124;
	if (count > 0)
	{
		if (ofs == 0)
		{
			outErr.Format("missing %s offset (ofs=0 with count=%u)", section, count);
			return false;
		}
		if (elemSize > 0 && uint64_t(count) > uint64_t(reader.Length()) / uint64_t(elemSize))
		{
			outErr.Format("%s count (%u) overflows file length (%d)", section, count, reader.Length());
			return false;
		}
		if (!reader.HasRange(ofs, uint64_t(count) * uint64_t(elemSize), HEADER_BYTES))
		{
			outErr.Format("%s section (ofs=%u, count=%u) out of file bounds (%d bytes)", section, ofs, count, reader.Length());
			return false;
		}
	}
	else if (ofs > 0 && !reader.HasRange(ofs, 0, HEADER_BYTES))
	{
		outErr.Format("%s offset (%u) out of file bounds (%d bytes)", section, ofs, reader.Length());
		return false;
	}
	return true;
}

IQMModel::IQMModel()
{
}

void IQMModel::InitRigidArmProfile()
{
 auto index=[&](const char*name){auto p=NamedJoints.CheckKey(FName(name,true));return p?*p:-1;};
 RigidArmProfile.driver=index("NR_WeaponMotion");
 if(RigidArmProfile.driver<0)return;
 for(int side=0;side<2;++side){const char*s=side==0?"L":"R";auto&a=RigidArmProfile.arms[side];
  auto id=[&](const char*suffix){return index((FString(s)+suffix).GetChars());};
  a.upper=id("_shoulder");a.elbow=id("_forearm");a.wrist=id("_wrist");a.palm=id("_palm");
  a.centre=index(side==0?"NR_GripCentreL":"NR_GripCentreR");a.socket=index(side==0?"Att_Foregrip":"Att_Grip");a.axis=index(side==0?"NR_GripAxisL":"NR_GripAxisR");a.free=index(side==0?"NR_GripFreeL":"NR_GripFreeR");
  if(a.upper<0||a.elbow<0||a.wrist<0||a.palm<0||a.centre<0||a.socket<0||a.axis<0)return;
  if(Joints[a.elbow].Parent!=a.upper||Joints[a.wrist].Parent!=a.elbow||Joints[a.palm].Parent!=a.wrist||Joints[a.centre].Parent!=a.palm)return;
 }
 for(unsigned i=0;i<Joints.Size();++i){if(Joints[i].Parent>=int(i))return;RigidArmProfile.parents.push_back(Joints[i].Parent);}
 RigidArmProfile.enabled=true;
}

IQMModel::~IQMModel()
{
}

void IQMModel::DeferLoad(const char* path, int lumpnum)
{
	mModelPath = path ? path : "";
	mLumpNum = lumpnum;
	mHeaderLoaded = false;
	mGeometryLoaded = false;
	mLoadFailed = false;
}

void IQMModel::EnsureLoaded()
{
	if (mHeaderLoaded || mLumpNum < 0) return;
	mHeaderLoaded = true;
	auto lump = fileSystem.ReadFile(mLumpNum);
	Load(mModelPath.GetChars(), mLumpNum, lump.string(), (int)lump.size());
}

void IQMModel::ResetFailedLoad()
{
	mLoadFailed = true;
	mHeaderLoaded = true;
	mGeometryLoaded = true;
	mHasBounds = false;
	for (int k = 0; k < 3; ++k) { mBoundsMin[k] = 0.0f; mBoundsMax[k] = 0.0f; }
	NamedAnimations.Clear();
	NamedJoints.Clear();
	RigidArmProfile = {};
	Meshes.Clear();
	Triangles.Clear();
	Joints.Clear();
	RootJoints.Clear();
	Poses.Clear();
	Anims.Clear();
	Bounds.Clear();
	VertexArrays.Clear();
	Vertices.Clear();
	baseframe.Clear();
	inversebaseframe.Clear();
	TRSData.Clear();
	boneData.Clear();
	NumVertices = 0;
	for (int s = 0; s < BONE_CACHE_SLOTS; ++s) mBoneCache[s] = BoneCacheSlot{};
	mNextBoneCacheSlot = 0;
	mActiveBoneCacheSlot = -1;
	mCachedBonesAreIdentity = true;
}

void IQMModel::ComputeFallbackBounds()
{
	mHasBounds = false;
	if (Vertices.Size() == 0)
	{
		Bounds.Clear();
		return;
	}
	const TArray<VSMatrix>* mats = (Joints.Size() > 0 && TRSData.Size() >= Joints.Size())
		? CalculateBonesIQM(0, 0, -1.0f, 0, -1.0f, 0, -1.0f, nullptr, nullptr, nullptr, nullptr, 0.0)
		: nullptr;
	float maxXYRadiusSq = 0.0f;
	float maxRadiusSq = 0.0f;
	for (const FModelVertex& v : Vertices)
	{
		float px = v.x, py = v.y, pz = v.z;
		if (mats != nullptr)
		{
			int tw = int(v.boneweight[0]) + int(v.boneweight[1]) + int(v.boneweight[2]) + int(v.boneweight[3]);
			if (tw > 0)
			{
				float invTw = 1.0f / float(tw);
				float sx = 0.0f, sy = 0.0f, sz = 0.0f;
				for (int k = 0; k < 4; ++k)
				{
					if (v.boneweight[k] == 0) continue;
					float w = float(v.boneweight[k]) * invTw;
					const float* m = (*mats)[v.boneselector[k]].get();
					sx += w * (m[0] * v.x + m[4] * v.y + m[8] * v.z + m[12]);
					sy += w * (m[1] * v.x + m[5] * v.y + m[9] * v.z + m[13]);
					sz += w * (m[2] * v.x + m[6] * v.y + m[10] * v.z + m[14]);
				}
				px = sx; py = sy; pz = sz;
			}
		}
		if (!mHasBounds)
		{
			mBoundsMin[0] = mBoundsMax[0] = px;
			mBoundsMin[1] = mBoundsMax[1] = py;
			mBoundsMin[2] = mBoundsMax[2] = pz;
			mHasBounds = true;
		}
		else
		{
			if (px < mBoundsMin[0]) mBoundsMin[0] = px;
			if (px > mBoundsMax[0]) mBoundsMax[0] = px;
			if (py < mBoundsMin[1]) mBoundsMin[1] = py;
			if (py > mBoundsMax[1]) mBoundsMax[1] = py;
			if (pz < mBoundsMin[2]) mBoundsMin[2] = pz;
			if (pz > mBoundsMax[2]) mBoundsMax[2] = pz;
		}
		float xySq = px * px + pz * pz;
		float rSq = xySq + py * py;
		if (xySq > maxXYRadiusSq) maxXYRadiusSq = xySq;
		if (rSq > maxRadiusSq) maxRadiusSq = rSq;
	}
	IQMBounds fb = {};
	fb.BBMins[0] = mBoundsMin[0]; fb.BBMins[1] = mBoundsMin[2]; fb.BBMins[2] = mBoundsMin[1];
	fb.BBMaxs[0] = mBoundsMax[0]; fb.BBMaxs[1] = mBoundsMax[2]; fb.BBMaxs[2] = mBoundsMax[1];
	fb.XYRadius = std::sqrt(maxXYRadiusSq);
	fb.Radius = std::sqrt(maxRadiusSq);
	if (Bounds.Size() == 0) Bounds.Resize(1);
	for (IQMBounds& b : Bounds) b = fb;
}

bool IQMModel::Load(const char* path, int lumpnum, const char* buffer, int length)
{
	mModelPath = path ? path : "";
	mLumpNum = lumpnum;
	mHeaderLoaded = true;
	mLoadFailed = false;
	auto fail = [&](const char* reason) -> bool
	{
		FString name = DescribeIQMName(mFileName, path, lumpnum);
		Printf(PRINT_HIGH, "LoadIQM: '%s': %s (skipping model)\n", name.GetChars(), reason);
		ResetFailedLoad();
		return false;
	};
	if (buffer == nullptr || length < 124)
	{
		FString err; err.Format("truncated IQM header (%d bytes, need >= 124)", length);
		return fail(err.GetChars());
	}

	try
	{
		IQMFileReader reader(buffer, length);

		char magic[16];
		reader.Read(magic, 16);
		if (memcmp(magic, "INTERQUAKEMODEL\0", 16) != 0)
			return fail("invalid INTERQUAKEMODEL magic");

		uint32_t version = reader.ReadUInt32();
		if (version != 2)
		{
			FString err; err.Format("unsupported IQM version %u (expected 2)", version);
			return fail(err.GetChars());
		}

		uint32_t filesize = reader.ReadUInt32();
		if (filesize > (uint32_t)length)
		{
			FString err; err.Format("header filesize (%u) exceeds file length (%d)", filesize, length);
			return fail(err.GetChars());
		}
		uint32_t flags = reader.ReadUInt32();
		uint32_t num_text = reader.ReadUInt32();
		uint32_t ofs_text = reader.ReadUInt32();
		uint32_t num_meshes = reader.ReadUInt32();
		uint32_t ofs_meshes = reader.ReadUInt32();
		uint32_t num_vertexarrays = reader.ReadUInt32();
		uint32_t num_vertices = reader.ReadUInt32();
		uint32_t ofs_vertexarrays = reader.ReadUInt32();
		uint32_t num_triangles = reader.ReadUInt32();
		uint32_t ofs_triangles = reader.ReadUInt32();
		uint32_t ofs_adjacency = reader.ReadUInt32();
		uint32_t num_joints = reader.ReadUInt32();
		uint32_t ofs_joints = reader.ReadUInt32();
		uint32_t num_poses = reader.ReadUInt32();
		uint32_t ofs_poses = reader.ReadUInt32();
		uint32_t num_anims = reader.ReadUInt32();
		uint32_t ofs_anims = reader.ReadUInt32();
		uint32_t num_frames = reader.ReadUInt32();
		uint32_t num_framechannels = reader.ReadUInt32();
		uint32_t ofs_frames = reader.ReadUInt32();
		uint32_t ofs_bounds = reader.ReadUInt32();
		uint32_t num_comment = reader.ReadUInt32();
		uint32_t ofs_comment = reader.ReadUInt32();
		uint32_t num_extensions = reader.ReadUInt32();
		uint32_t ofs_extensions = reader.ReadUInt32();

		FString secErr;
		if (!CheckIQMSection(reader, "text", num_text, ofs_text, 1, secErr)
			|| !CheckIQMSection(reader, "meshes", num_meshes, ofs_meshes, 24, secErr)
			|| !CheckIQMSection(reader, "vertexarrays", num_vertexarrays, ofs_vertexarrays, 20, secErr)
			|| !CheckIQMSection(reader, "triangles", num_triangles, ofs_triangles, 12, secErr)
			|| !CheckIQMSection(reader, "joints", num_joints, ofs_joints, 48, secErr)
			|| !CheckIQMSection(reader, "poses", num_poses, ofs_poses, 88, secErr)
			|| !CheckIQMSection(reader, "anims", num_anims, ofs_anims, 20, secErr)
			|| !CheckIQMSection(reader, "comment", num_comment, ofs_comment, 1, secErr)
			|| !CheckIQMSection(reader, "extensions", num_extensions, ofs_extensions, 16, secErr))
		{
			return fail(secErr.GetChars());
		}
		if (ofs_adjacency > 0 && !reader.HasRange(ofs_adjacency, uint64_t(num_triangles) * 12, 124))
		{
			secErr.Format("adjacency section (ofs=%u, count=%u) out of file bounds (%d bytes)", ofs_adjacency, num_triangles, length);
			return fail(secErr.GetChars());
		}
		if (ofs_bounds > 0 && !reader.HasRange(ofs_bounds, uint64_t(num_frames) * 32, 124))
		{
			secErr.Format("bounds section (ofs=%u, count=%u) out of file bounds (%d bytes)", ofs_bounds, num_frames, length);
			return fail(secErr.GetChars());
		}
		if (num_vertices > 0 && num_vertexarrays == 0)
			return fail("vertices present without vertex arrays");
		if (num_triangles > 0 && num_vertices == 0)
			return fail("triangles present with num_vertices=0");
		if (num_frames > 0 && num_poses != num_joints)
		{
			secErr.Format("num_poses (%u) != num_joints (%u) with num_frames=%u", num_poses, num_joints, num_frames);
			return fail(secErr.GetChars());
		}
		if (num_frames > 0 && num_poses > 0 && ofs_frames == 0)
			return fail("missing frames offset (ofs_frames=0)");
		if (uint64_t(num_frames) * uint64_t(num_poses) > 0x04000000ull)
			return fail("excessive frame*pose count");

		TArray<char> text;
		if (num_text > 0 && ofs_text > 0)
		{
			text.Resize(num_text);
			reader.SeekTo(ofs_text);
			reader.Read(text.Data(), text.Size());
			text[text.Size() - 1] = 0;
		}
		else
		{
			text.Resize(1);
			text[0] = 0;
		}

		VertexArrays.Resize(num_vertexarrays);
		bool hasPositionArray = false;
		if (num_vertexarrays > 0 && ofs_vertexarrays > 0)
		{
			reader.SeekTo(ofs_vertexarrays);
			for (IQMVertexArray& va : VertexArrays)
			{
				va.Type = (IQMVertexArrayType)reader.ReadUInt32();
				va.Flags = reader.ReadUInt32();
				va.Format = (IQMVertexArrayFormat)reader.ReadUInt32();
				va.Size = reader.ReadUInt32();
				va.Offset = reader.ReadUInt32();
				size_t fmtBytes = IQMFormatByteSize(va.Format);
				if (fmtBytes == 0 || va.Size == 0)
					return fail("invalid vertex array format or component count");
				if (num_vertices > 0)
				{
					uint64_t stride = uint64_t(va.Size) * uint64_t(fmtBytes);
					if (va.Offset == 0 || uint64_t(num_vertices) > uint64_t(length) / stride || !reader.HasRange(va.Offset, uint64_t(num_vertices) * stride, 124))
					{
						secErr.Format("vertex array (type=%u, ofs=%u) out of file bounds (%d bytes)", (unsigned)va.Type, va.Offset, length);
						return fail(secErr.GetChars());
					}
				}
				if (va.Type == IQM_POSITION) hasPositionArray = true;
			}
		}
		if (num_vertices > 0 && !hasPositionArray)
			return fail("missing IQM_POSITION vertex array");

		Meshes.Resize(num_meshes);
		Triangles.Resize(num_triangles);
		Joints.Resize(num_joints);
		Poses.Resize(num_poses);
		Anims.Resize(num_anims);
		NumVertices = num_vertices;

		if (num_meshes > 0 && ofs_meshes > 0)
			reader.SeekTo(ofs_meshes);
		for (IQMMesh& mesh : Meshes)
		{
			mesh.Name = reader.ReadName(text);
			mesh.Material = reader.ReadName(text);
			mesh.FirstVertex = reader.ReadUInt32();
			mesh.NumVertices = reader.ReadUInt32();
			mesh.FirstTriangle = reader.ReadUInt32();
			mesh.NumTriangles = reader.ReadUInt32();
			if (uint64_t(mesh.FirstVertex) + mesh.NumVertices > num_vertices || uint64_t(mesh.FirstTriangle) + mesh.NumTriangles > num_triangles)
				return fail("mesh vertex or triangle range out of bounds");
			mesh.Skin = LoadSkin(path, mesh.Material.GetChars());
		}

		if (num_triangles > 0 && ofs_triangles > 0)
			reader.SeekTo(ofs_triangles);
		for (IQMTriangle& triangle : Triangles)
		{
			triangle.Vertex[0] = reader.ReadUInt32();
			triangle.Vertex[1] = reader.ReadUInt32();
			triangle.Vertex[2] = reader.ReadUInt32();
			if (triangle.Vertex[0] >= num_vertices || triangle.Vertex[1] >= num_vertices || triangle.Vertex[2] >= num_vertices)
				return fail("triangle vertex index out of bounds");
		}

		if (num_joints > 0 && ofs_joints > 0)
			reader.SeekTo(ofs_joints);
		for (int i = 0; i < Joints.SSize(); i++)
		{
			IQMJoint& joint = Joints[i];

			FString name = reader.ReadName(text);

			joint.Name = name;

			if(!name.IsEmpty())
			{
				NamedJoints.Insert(joint.Name, i);
			}

			joint.Parent = reader.ReadInt32();
			joint.Translate.X = reader.ReadFloat();
			joint.Translate.Y = reader.ReadFloat();
			joint.Translate.Z = reader.ReadFloat();

			joint.Quaternion.X = reader.ReadFloat();
			joint.Quaternion.Y = reader.ReadFloat();
			joint.Quaternion.Z = reader.ReadFloat();
			joint.Quaternion.W = reader.ReadFloat();
			joint.Quaternion.MakeUnit();
			joint.Scale.X = reader.ReadFloat();
			joint.Scale.Y = reader.ReadFloat();
			joint.Scale.Z = reader.ReadFloat();

			if(joint.Parent < 0)
			{
				joint.Rotation = joint.Quaternion;
				joint.Scaling = joint.Scale;
				joint.Position = joint.Translate.ScaleXYZ(joint.Scaling);
				RootJoints.Push(i);
			}
			else if(joint.Parent >= i)
			{
				return fail("joint child comes before parent");
			}
			else if(joint.Parent >= Joints.SSize())
			{
				return fail("joint parent index out of bounds");
			}
			else
			{
				joint.Rotation = (Joints[joint.Parent].Rotation * joint.Quaternion).Unit();
				joint.Scaling = joint.Scale.ScaleXYZ(Joints[joint.Parent].Scaling);
				joint.Position = (Joints[joint.Parent].Rotation * joint.Translate.ScaleXYZ(joint.Scaling)) + Joints[joint.Parent].Position;
				Joints[joint.Parent].Children.Push(i);
			}
		}

		uint64_t channelsPerFrame = 0;
		if (num_poses > 0 && ofs_poses > 0)
			reader.SeekTo(ofs_poses);
		for (IQMPose& pose : Poses)
		{
			pose.Parent = reader.ReadInt32();
			pose.ChannelMask = reader.ReadUInt32();
			for (int b = 0; b < 10; ++b)
				if (pose.ChannelMask & (1u << b)) ++channelsPerFrame;
			for (int i = 0; i < 10; i++) pose.ChannelOffset[i] = reader.ReadFloat();
			for (int i = 0; i < 10; i++) pose.ChannelScale[i] = reader.ReadFloat();
		}

		if (num_anims > 0 && ofs_anims > 0)
			reader.SeekTo(ofs_anims);
		for(unsigned i = 0; i < Anims.Size(); i++)
		{
			IQMAnim& anim = Anims[i];
			anim.Name = reader.ReadName(text);
			NamedAnimations.Insert(anim.Name, i);

			anim.FirstFrame = reader.ReadUInt32();
			anim.NumFrames = reader.ReadUInt32();
			anim.Framerate = reader.ReadFloat();
			anim.Loop = !!(reader.ReadUInt32() & 1);
			if (num_frames > 0 && uint64_t(anim.FirstFrame) + anim.NumFrames > num_frames)
				return fail("animation frame range out of bounds");
		}

		baseframe.Resize(num_joints);
		inversebaseframe.Resize(num_joints);

		for (uint32_t i = 0; i < num_joints; i++)
		{
			const IQMJoint& j = Joints[i];

			VSMatrix m, invm;
			m.loadIdentity();
			m.translate(j.Translate.X, j.Translate.Y, j.Translate.Z);
			m.multQuaternion(j.Quaternion);
			m.scale(j.Scale.X, j.Scale.Y, j.Scale.Z);
			m.inverseMatrix(invm);
			if (j.Parent >= 0)
			{
				baseframe[i] = baseframe[j.Parent];
				baseframe[i].multMatrix(m);
				inversebaseframe[i] = invm;
				inversebaseframe[i].multMatrix(inversebaseframe[j.Parent]);
			}
			else
			{
				baseframe[i] = m;
				inversebaseframe[i] = invm;
			}
		}

		if (num_frames > 0 && num_poses > 0)
		{
			uint64_t frameBytes = uint64_t(num_frames) * channelsPerFrame * sizeof(uint16_t);
			if (!reader.HasRange(ofs_frames, frameBytes, 124))
			{
				secErr.Format("frames section (ofs=%u, bytes=%llu) out of file bounds (%d bytes)", ofs_frames, (unsigned long long)frameBytes, length);
				return fail(secErr.GetChars());
			}
			TRSData.Resize(num_frames * num_poses);
			reader.SeekTo(ofs_frames);
		}
		else
		{
			TRSData.Clear();
		}
		for (uint32_t i = 0; i < num_frames; i++)
		{
			for (uint32_t j = 0; j < num_poses; j++)
			{
				const IQMPose& p = Poses[j];

				FVector3 translate;
				translate.X = p.ChannelOffset[0]; if (p.ChannelMask & 0x01) translate.X += reader.ReadUInt16() * p.ChannelScale[0];
				translate.Y = p.ChannelOffset[1]; if (p.ChannelMask & 0x02) translate.Y += reader.ReadUInt16() * p.ChannelScale[1];
				translate.Z = p.ChannelOffset[2]; if (p.ChannelMask & 0x04) translate.Z += reader.ReadUInt16() * p.ChannelScale[2];

				FQuaternion quaternion;
				quaternion.X = p.ChannelOffset[3]; if (p.ChannelMask & 0x08) quaternion.X += reader.ReadUInt16() * p.ChannelScale[3];
				quaternion.Y = p.ChannelOffset[4]; if (p.ChannelMask & 0x10) quaternion.Y += reader.ReadUInt16() * p.ChannelScale[4];
				quaternion.Z = p.ChannelOffset[5]; if (p.ChannelMask & 0x20) quaternion.Z += reader.ReadUInt16() * p.ChannelScale[5];
				quaternion.W = p.ChannelOffset[6]; if (p.ChannelMask & 0x40) quaternion.W += reader.ReadUInt16() * p.ChannelScale[6];
				quaternion.MakeUnit();

				FVector3 scale;
				scale.X = p.ChannelOffset[7]; if (p.ChannelMask & 0x80) scale.X += reader.ReadUInt16() * p.ChannelScale[7];
				scale.Y = p.ChannelOffset[8]; if (p.ChannelMask & 0x100) scale.Y += reader.ReadUInt16() * p.ChannelScale[8];
				scale.Z = p.ChannelOffset[9]; if (p.ChannelMask & 0x200) scale.Z += reader.ReadUInt16() * p.ChannelScale[9];

				TRSData[i * num_poses + j].translation = translate;
				TRSData[i * num_poses + j].rotation = quaternion;
				TRSData[i * num_poses + j].scaling = scale;
			}
		}

		//If a model doesn't have an animation loaded, it will crash. We don't want that!
		if (num_frames <= 0)
		{
			num_frames = 1;
			TRSData.Resize(num_joints);
			std::copy(Joints.begin(), Joints.end(), TRSData.begin());
		}

		const bool hasFileBounds = (ofs_bounds > 0 && num_frames > 0);
		Bounds.Resize(hasFileBounds ? num_frames : 0);
		if (hasFileBounds)
			reader.SeekTo(ofs_bounds);
		for (IQMBounds& bound : Bounds)
		{
			bound.BBMins[0] = reader.ReadFloat();
			bound.BBMins[1] = reader.ReadFloat();
			bound.BBMins[2] = reader.ReadFloat();
			bound.BBMaxs[0] = reader.ReadFloat();
			bound.BBMaxs[1] = reader.ReadFloat();
			bound.BBMaxs[2] = reader.ReadFloat();
			bound.XYRadius = reader.ReadFloat();
			bound.Radius = reader.ReadFloat();
			// IQM bounds are (X, Y, Z); FModelVertex is (X, Z, Y)
			float bmin[3] = { bound.BBMins[0], bound.BBMins[2], bound.BBMins[1] };
			float bmax[3] = { bound.BBMaxs[0], bound.BBMaxs[2], bound.BBMaxs[1] };
			if (!mHasBounds)
			{
				for (int k = 0; k < 3; ++k) { mBoundsMin[k] = bmin[k]; mBoundsMax[k] = bmax[k]; }
				mHasBounds = true;
			}
			else
			{
				for (int k = 0; k < 3; ++k)
				{
					if (bmin[k] < mBoundsMin[k]) mBoundsMin[k] = bmin[k];
					if (bmax[k] > mBoundsMax[k]) mBoundsMax[k] = bmax[k];
				}
			}
		}

		InitRigidArmProfile();
		FString geomErr;
		if (!LoadGeometryFromReader(reader, hasFileBounds, geomErr))
			return fail(geomErr.GetChars());
		if (!hasFileBounds)
			ComputeFallbackBounds();
		return true;
	}
	catch (IQMReadErrorException)
	{
		return fail("unexpected end of file or invalid string offset");
	}
}

bool IQMModel::LoadGeometryFromReader(IQMFileReader& reader, bool accumulateRestBounds, FString& outError)
{
	if (mGeometryLoaded) return true;
	Vertices.Resize(NumVertices);
	if (NumVertices > 0)
		std::memset(Vertices.Data(), 0, Vertices.Size() * sizeof(FModelVertex));
	for (IQMVertexArray& vertexArray : VertexArrays)
	{
		if (NumVertices == 0) continue;
		size_t fmtBytes = IQMFormatByteSize(vertexArray.Format);
		uint64_t stride = uint64_t(vertexArray.Size) * uint64_t(fmtBytes);
		if (vertexArray.Offset == 0 || fmtBytes == 0 || vertexArray.Size == 0 || !reader.HasRange(vertexArray.Offset, uint64_t(NumVertices) * stride, 124))
		{
			outError.Format("vertex array (type=%u, ofs=%u) out of file bounds", (unsigned)vertexArray.Type, vertexArray.Offset);
			return false;
		}
		reader.SeekTo(vertexArray.Offset);
		if (vertexArray.Type == IQM_POSITION)
		{
			if (!LoadPosition(reader, vertexArray, accumulateRestBounds, outError)) return false;
		}
		else if (vertexArray.Type == IQM_TEXCOORD)
		{
			if (!LoadTexcoord(reader, vertexArray, outError)) return false;
		}
		else if (vertexArray.Type == IQM_NORMAL)
		{
			if (!LoadNormal(reader, vertexArray, outError)) return false;
		}
		else if (vertexArray.Type == IQM_BLENDINDEXES)
		{
			if (!LoadBlendIndexes(reader, vertexArray, outError)) return false;
		}
		else if (vertexArray.Type == IQM_BLENDWEIGHTS)
		{
			if (!LoadBlendWeights(reader, vertexArray, outError)) return false;
		}
	}
	if (Joints.Size() > 0)
	{
		for (const FModelVertex& v : Vertices)
		{
			for (int k = 0; k < 4; ++k)
			{
				if (v.boneweight[k] > 0 && v.boneselector[k] >= Joints.Size())
				{
					outError.Format("vertex blend bone index %u out of bounds (num_joints=%u)", (unsigned)v.boneselector[k], Joints.Size());
					return false;
				}
			}
		}
	}
	mGeometryLoaded = true;
	return true;
}

void IQMModel::LoadGeometry()
{
	if (mGeometryLoaded || mLoadFailed || mLumpNum < 0) return;
	FString err;
	try
	{
		auto lumpdata = fileSystem.ReadFile(mLumpNum);
		IQMFileReader reader(lumpdata.data(), (int)lumpdata.size());
		if (!LoadGeometryFromReader(reader, false, err))
		{
			FString name = DescribeIQMName(mFileName, mModelPath.GetChars(), mLumpNum);
			Printf(PRINT_HIGH, "LoadIQM: '%s': %s (skipping model)\n", name.GetChars(), err.GetChars());
			ResetFailedLoad();
		}
	}
	catch (IQMReadErrorException)
	{
		FString name = DescribeIQMName(mFileName, mModelPath.GetChars(), mLumpNum);
		Printf(PRINT_HIGH, "LoadIQM: '%s': unexpected end of file while reading geometry (skipping model)\n", name.GetChars());
		ResetFailedLoad();
	}
}

bool IQMModel::LoadPosition(IQMFileReader& reader, const IQMVertexArray& vertexArray, bool accumulateRestBounds, FString& outError)
{
	float lu = 0.0f, lv = 0.0f, lindex = -1.0f;
	if (vertexArray.Format == IQM_FLOAT && vertexArray.Size == 3)
	{
		for (FModelVertex& v : Vertices)
		{
			v.x = reader.ReadFloat();
			v.z = reader.ReadFloat();
			v.y = reader.ReadFloat();

			v.lu = lu;
			v.lv = lv;
			v.lindex = lindex;
			if (!accumulateRestBounds)
			{
			}
			else if (!mHasBounds)
			{
				mBoundsMin[0] = mBoundsMax[0] = v.x;
				mBoundsMin[1] = mBoundsMax[1] = v.y;
				mBoundsMin[2] = mBoundsMax[2] = v.z;
				mHasBounds = true;
			}
			else
			{
				if (v.x < mBoundsMin[0]) mBoundsMin[0] = v.x;
				if (v.x > mBoundsMax[0]) mBoundsMax[0] = v.x;
				if (v.y < mBoundsMin[1]) mBoundsMin[1] = v.y;
				if (v.y > mBoundsMax[1]) mBoundsMax[1] = v.y;
				if (v.z < mBoundsMin[2]) mBoundsMin[2] = v.z;
				if (v.z > mBoundsMax[2]) mBoundsMax[2] = v.z;
			}
		}
	}
	else
	{
		outError = "unsupported IQM_POSITION vertex format";
		return false;
	}
	return true;
}

bool IQMModel::LoadTexcoord(IQMFileReader& reader, const IQMVertexArray& vertexArray, FString& outError)
{
	if (vertexArray.Format == IQM_FLOAT && vertexArray.Size == 2)
	{
		for (FModelVertex& v : Vertices)
		{
			v.u = reader.ReadFloat();
			v.v = reader.ReadFloat();
		}
	}
	else
	{
		outError = "unsupported IQM_TEXCOORD vertex format";
		return false;
	}
	return true;
}

bool IQMModel::LoadNormal(IQMFileReader& reader, const IQMVertexArray& vertexArray, FString& outError)
{
	if (vertexArray.Format == IQM_FLOAT && vertexArray.Size == 3)
	{
		for (FModelVertex& v : Vertices)
		{
			float x = reader.ReadFloat();
			float y = reader.ReadFloat();
			float z = reader.ReadFloat();

			v.SetNormal(x, z, y);
		}
	}
	else
	{
		outError = "unsupported IQM_NORMAL vertex format";
		return false;
	}
	return true;
}

bool IQMModel::LoadBlendIndexes(IQMFileReader& reader, const IQMVertexArray& vertexArray, FString& outError)
{
	if (vertexArray.Format == IQM_UBYTE && vertexArray.Size == 4)
	{
		for (FModelVertex& v : Vertices)
		{
			int x = reader.ReadUByte();
			int y = reader.ReadUByte();
			int z = reader.ReadUByte();
			int w = reader.ReadUByte();
			v.SetBoneSelector(x, y, z, w);
		}
	}
	else if (vertexArray.Format == IQM_INT && vertexArray.Size == 4)
	{
		for (FModelVertex& v : Vertices)
		{
			int x = reader.ReadInt32();
			int y = reader.ReadInt32();
			int z = reader.ReadInt32();
			int w = reader.ReadInt32();
			if (x < 0 || x > 255 || y < 0 || y > 255 || z < 0 || z > 255 || w < 0 || w > 255)
			{
				outError = "IQM_BLENDINDEXES int index outside uint8 range";
				return false;
			}
			v.SetBoneSelector(x, y, z, w);
		}
	}
	else
	{
		outError = "unsupported IQM_BLENDINDEXES vertex format";
		return false;
	}
	return true;
}

bool IQMModel::LoadBlendWeights(IQMFileReader& reader, const IQMVertexArray& vertexArray, FString& outError)
{
	if (vertexArray.Format == IQM_UBYTE && vertexArray.Size == 4)
	{
		for (FModelVertex& v : Vertices)
		{
			int x = reader.ReadUByte();
			int y = reader.ReadUByte();
			int z = reader.ReadUByte();
			int w = reader.ReadUByte();
			v.SetBoneWeight(x, y, z, w);
		}
	}
	else if (vertexArray.Format == IQM_FLOAT && vertexArray.Size == 4)
	{
		for (FModelVertex& v : Vertices)
		{
			uint8_t x = (int)clamp(reader.ReadFloat() * 255.0f, 0.0f, 255.0f);
			uint8_t y = (int)clamp(reader.ReadFloat() * 255.0f, 0.0f, 255.0f);
			uint8_t z = (int)clamp(reader.ReadFloat() * 255.0f, 0.0f, 255.0f);
			uint8_t w = (int)clamp(reader.ReadFloat() * 255.0f, 0.0f, 255.0f);
			v.SetBoneWeight(x, y, z, w);
		}
	}
	else
	{
		outError = "unsupported IQM_BLENDWEIGHTS vertex format";
		return false;
	}
	return true;
}

void IQMModel::UnloadGeometry()
{
	Vertices.Reset();
	mGeometryLoaded = false;
}

int IQMModel::FindFrame(const char* name, bool nodefault)
{
	EnsureLoaded();
	// [MK] allow looking up frames by animation name plus offset (using a colon as separator)
	const char* colon = strrchr(name,':');
	size_t nlen = (colon==nullptr)?strlen(name):(colon-name);
	for (unsigned i = 0; i < Anims.Size(); i++)
	{
		if (!strnicmp(name, Anims[i].Name.GetChars(), nlen))
		{
			// if no offset is given, return the first frame
			if (colon == nullptr) return Anims[i].FirstFrame;
			unsigned offset = atoi(colon+1);
			if (offset >= Anims[i].NumFrames) return FErr_NotFound;
			return Anims[i].FirstFrame+offset;
		}
	}
	return FErr_NotFound;
}

int IQMModel::FindFirstFrame(FName name)
{
	EnsureLoaded();
	int * nam = NamedAnimations.CheckKey(name);
	if(nam) return Anims[*nam].FirstFrame;
	return FErr_NotFound;
}

int IQMModel::FindLastFrame(FName name)
{
	EnsureLoaded();
	int * nam = NamedAnimations.CheckKey(name);
	if(nam) return Anims[*nam].FirstFrame + Anims[*nam].NumFrames;
	return FErr_NotFound;
}

double IQMModel::FindFramerate(FName name)
{
	EnsureLoaded();
	int * nam = NamedAnimations.CheckKey(name);
	if(nam) return Anims[*nam].Framerate;
	return FErr_NotFound;
}

void IQMModel::RenderFrame(FModelRenderer* renderer, FGameTexture* skin, int frame1, int frame2, double inter, FTranslationID translation, const FTextureID* surfaceskinids, int boneStartPosition)
{
	EnsureLoaded();
	if (mLoadFailed || Meshes.Size() == 0) return;

	int effectiveBoneStart = boneStartPosition;
	if (effectiveBoneStart < 0 && boneData.Size() > 0 && !mCachedBonesAreIdentity)
	{
		unsigned int curClear = screen->mBones->GetClearCount();
		if (mActiveBoneCacheSlot >= 0)
		{
			auto &slot = mBoneCache[mActiveBoneCacheSlot];
			if (slot.uploadClearCount == curClear && slot.uploadBoneIndex >= 0)
			{
				effectiveBoneStart = slot.uploadBoneIndex;
			}
			else
			{
				effectiveBoneStart = screen->mBones->UploadBones(slot.bones);
				slot.uploadClearCount = curClear;
				slot.uploadBoneIndex = effectiveBoneStart;
			}
		}
		else
		{
			effectiveBoneStart = screen->mBones->UploadBones(boneData);
		}
	}
	renderer->SetupFrame(this, 0, 0, NumVertices, effectiveBoneStart);

	FGameTexture* lastSkin = nullptr;
	for (unsigned i = 0; i < Meshes.Size(); i++)
	{
		FGameTexture* meshSkin = skin;

		if (!meshSkin)
		{
			if (surfaceskinids && surfaceskinids[i].isValid())
			{
				meshSkin = TexMan.GetGameTexture(surfaceskinids[i], true);
			}
			else if (Meshes[i].Skin.isValid())
			{
				meshSkin = TexMan.GetGameTexture(Meshes[i].Skin, true);
			}
			else
			{
				continue;
			}
		}

		if (meshSkin->isValid())
		{
			if (meshSkin != lastSkin)
			{
				renderer->SetMaterial(meshSkin, false, translation);
				lastSkin = meshSkin;
			}
			renderer->DrawElements(Meshes[i].NumTriangles * 3, Meshes[i].FirstTriangle * 3 * sizeof(unsigned int));
		}
	}
}

void IQMModel::BuildVertexBuffer(FModelRenderer* renderer)
{
	EnsureLoaded();
	if (mLoadFailed) return;
	if (!GetVertexBuffer(renderer->GetType()))
	{
		LoadGeometry();
		if (mLoadFailed) return;

		auto vbuf = renderer->CreateVertexBuffer(true, true);
		SetVertexBuffer(renderer->GetType(), vbuf);

		FModelVertex* vertptr = vbuf->LockVertexBuffer(Vertices.Size());
		memcpy(vertptr, Vertices.Data(), Vertices.Size() * sizeof(FModelVertex));
		vbuf->UnlockVertexBuffer();

		unsigned int* indxptr = vbuf->LockIndexBuffer(Triangles.Size() * 3);
		memcpy(indxptr, Triangles.Data(), Triangles.Size() * sizeof(unsigned int) * 3);
		vbuf->UnlockIndexBuffer();

		UnloadGeometry();
	}
}

void IQMModel::AddSkins(uint8_t* hitlist, const FTextureID* surfaceskinids)
{
	EnsureLoaded();
	for (unsigned i = 0; i < Meshes.Size(); i++)
	{
		if (surfaceskinids && surfaceskinids[i].isValid())
			hitlist[surfaceskinids[i].GetIndex()] |= FTextureManager::HIT_Flat;
	}
}

void IQMModel::CollectSkins(TArray<FTextureID>& out, const FTextureID* surfaceskinids)
{
	EnsureLoaded();
	for (unsigned i = 0; i < Meshes.Size(); i++)
	{
		if (surfaceskinids && i < MD3_MAX_SURFACES && surfaceskinids[i].isValid())
			out.Push(surfaceskinids[i]);
		else if (Meshes[i].Skin.isValid())
			out.Push(Meshes[i].Skin);
	}
}

const TArray<TRS>* IQMModel::AttachAnimationData()
{
	EnsureLoaded();
	return &TRSData;
}

FQuaternion InterpolateQuat(const FQuaternion &from, const FQuaternion &to, float t, float invt)
{
	FQuaternion rot = from * invt;

	if ((rot | to * t) < 0)
	{
		rot.X *= -1;
		rot.Y *= -1;
		rot.Z *= -1;
		rot.W *= -1;
	}

	rot += to * t;

	return rot.Unit();
}

TRS InterpolateBone(const TRS &from, const TRS &to, float t, float invt)
{
	TRS bone;

	bone.translation = from.translation * invt + to.translation * t;
	bone.rotation = InterpolateQuat(from.rotation, to.rotation, t, invt);
	bone.scaling = from.scaling * invt + to.scaling * t;

	return bone;
}

#include "printf.h"


ModelAnimFrame IQMModel::PrecalculateFrame(const ModelAnimFrame &from, const ModelAnimFrameInterp &to, float inter, const TArray<TRS>* animationData)
{
	EnsureLoaded();
	if(inter <= 0)
	{
		return CalculateFrameIQM(to.frame1, to.frame2, to.inter, 0, -1.f, 0, -1.f, nullptr, animationData);
	}
	else if(std::holds_alternative<ModelAnimFrameInterp>(from))
	{
		auto &from_interp = std::get<ModelAnimFrameInterp>(from);

		return CalculateFrameIQM(from_interp.frame2, to.frame2, inter, from_interp.frame1, from_interp.inter, to.frame1, to.inter, nullptr, animationData);
	}
	else if(std::holds_alternative<ModelAnimFramePrecalculatedIQM>(from))
	{
		return CalculateFrameIQM(0, to.frame2, inter, 0, -1.f, to.frame1, to.inter, &std::get<ModelAnimFramePrecalculatedIQM>(from), animationData);
	}
	else
	{
		return CalculateFrameIQM(to.frame1, to.frame2, to.inter, 0, -1.f, 0, -1.f, nullptr, animationData);
	}
}

const TArray<VSMatrix>* IQMModel::CalculateBones(const ModelAnimFrame &from, const ModelAnimFrameInterp &to, float inter, const TArray<TRS>* animationData, TArray<BoneOverride> *in, BoneInfo *out, double time)
{
	EnsureLoaded();
	if(inter <= 0)
	{
		return CalculateBonesIQM(to.frame1, to.frame2, to.inter, 0, -1.f, 0, -1.f, nullptr, animationData, in, out, time);
	}
	else if(std::holds_alternative<ModelAnimFrameInterp>(from))
	{
		auto &from_interp = std::get<ModelAnimFrameInterp>(from);

		return CalculateBonesIQM(from_interp.frame2, to.frame2, inter, from_interp.frame1, from_interp.inter, to.frame1, to.inter, nullptr, animationData, in, out, time);
	}
	else if(std::holds_alternative<ModelAnimFramePrecalculatedIQM>(from))
	{
		return CalculateBonesIQM(0, to.frame2, inter, 0, -1.f, to.frame1, to.inter, &std::get<ModelAnimFramePrecalculatedIQM>(from), animationData, in, out, time);
	}
	else
	{
		return CalculateBonesIQM(to.frame1, to.frame2, to.inter, 0, -1.f, 0, -1.f, nullptr, animationData, in, out, time);
	}
}

// explicitly don't pass modelBoneOverrides when precalculating animation for interpolation, as it's applied _after_ animation
ModelAnimFramePrecalculatedIQM IQMModel::CalculateFrameIQM(int frame1, int frame2, float inter, int frame1_prev, float inter1_prev, int frame2_prev, float inter2_prev, const ModelAnimFramePrecalculatedIQM* precalculated, const TArray<TRS>* animationData)
{
	ModelAnimFramePrecalculatedIQM out;
	const TArray<TRS>& animationFrames = animationData ? *animationData : TRSData;

	out.precalcBones.Resize(Joints.Size());

	if (Joints.Size() > 0 && animationFrames.Size() > 0)
	{
		int numbones = Joints.SSize();

		int offset1 = frame1 * numbones;
		int offset2 = frame2 * numbones;

		int offset1_1 = frame1_prev * numbones;
		int offset2_1 = frame2_prev * numbones;

		float invt = 1.0f - inter;
		float invt1 = 1.0f - inter1_prev;
		float invt2 = 1.0f - inter2_prev;

		for (int i = 0; i < numbones; i++)
		{
			TRS prev;

			if(precalculated)
			{
				prev = precalculated->precalcBones[i];
			}
			else
			{
				if(frame1 >= 0 && (frame1_prev >= 0 || inter1_prev < 0))
				{
					prev = inter1_prev <= 0 ? animationFrames[offset1 + i] : InterpolateBone(animationFrames[offset1_1 + i], animationFrames[offset1 + i], inter1_prev, invt1);
				}
			}

			TRS next;

			if(frame2 >= 0 && (frame2_prev >= 0 || inter2_prev < 0))
			{
				next = inter2_prev <= 0 ? animationFrames[offset2 + i] : InterpolateBone(animationFrames[offset2_1 + i], animationFrames[offset2 + i], inter2_prev, invt2);
			}

			if(frame1 >= 0 || inter < 0)
			{
				out.precalcBones[i] = inter < 0 ? animationFrames[offset1 + i] : InterpolateBone(prev, next , inter, invt);
			}
		}
	}

	return out;
}

template<bool useIn, bool useOut>
const TArray<VSMatrix>* IQMModel::CalculateBonesIQMSpecialized(int frame1, int frame2, float inter, int frame1_prev, float inter1_prev, int frame2_prev, float inter2_prev, const ModelAnimFramePrecalculatedIQM* precalculated, const TArray<TRS>* animationData, TArray<BoneOverride> *in, BoneInfo *out, double time)
{
	const TArray<TRS>& animationFrames = animationData ? *animationData : TRSData;

	TArray<VSMatrix>* outMatrix = out ? &out->positions_with_override : &boneData;

	int numbones = Joints.SSize();

	if (numbones <= 0 || animationFrames.Size() == 0) return nullptr;

	outMatrix->Resize(numbones);

	assert(useOut == !!out);
	assert(useIn == !!in);

	if constexpr(useOut)
	{
		out->bones.Resize(numbones);
		out->bones_with_override.Resize(numbones);
		out->positions.Resize(numbones);
	}

	frame1 = clamp(frame1, 0, (animationFrames.SSize() - 1) / numbones);
	frame2 = clamp(frame2, 0, (animationFrames.SSize() - 1) / numbones);

	if constexpr (!useIn && !useOut)
	{
		if (!precalculated && !animationData)
		{
			for (int s = 0; s < BONE_CACHE_SLOTS; ++s)
			{
				auto &slot = mBoneCache[s];
				if (slot.valid &&
					frame1 == slot.frame1 && frame2 == slot.frame2 && fabsf(inter - slot.inter) <= 1e-4f &&
					frame1_prev == slot.frame1Prev && fabsf(inter1_prev - slot.inter1Prev) <= 1e-4f &&
					frame2_prev == slot.frame2Prev && fabsf(inter2_prev - slot.inter2Prev) <= 1e-4f)
				{
					mActiveBoneCacheSlot = s;
					mCachedBonesAreIdentity = slot.isIdentity;
					return slot.isIdentity ? nullptr : &slot.bones;
				}
			}
		}
	}

	unsigned int offset1 = frame1 * numbones;
	unsigned int offset2 = frame2 * numbones;

	unsigned int offset1_1 = frame1_prev * numbones;
	unsigned int offset2_1 = frame2_prev * numbones;

	float invt = 1.0f - inter;
	float invt1 = 1.0f - inter1_prev;
	float invt2 = 1.0f - inter2_prev;

	constexpr const float swapYZ[16]
	{
		1.0f, 0.0f, 0.0f, 0.0f,
		0.0f, 0.0f, 1.0f, 0.0f,
		0.0f, 1.0f, 0.0f, 0.0f,
		0.0f, 0.0f, 0.0f, 1.0f
	};

 auto readBone=[&](int i){
		TRS prev;

		if(precalculated)
		{
			prev = precalculated->precalcBones[i];
		}
		else
		{
			if(frame1 >= 0 && (frame1_prev >= 0 || inter1_prev < 0))
			{
				prev = inter1_prev <= 0 ? animationFrames[offset1 + i] : InterpolateBone(animationFrames[offset1_1 + i], animationFrames[offset1 + i], inter1_prev, invt1);
			}
		}

		TRS next;

		if(frame2 >= 0 && (frame2_prev >= 0 || inter2_prev < 0))
		{
			next = inter2_prev <= 0 ? animationFrames[offset2 + i] : InterpolateBone(animationFrames[offset2_1 + i], animationFrames[offset2 + i], inter2_prev, invt2);
		}

		TRS bone;

		if(frame1 >= 0 || inter < 0)
		{
			bone = inter < 0 ? animationFrames[offset1 + i] : InterpolateBone(prev, next , inter, invt);
		}

  return bone;
 };
 std::vector<nr_rigid::T> rigid;
 if(RigidArmProfile.enabled){
  rigid.resize(numbones);
  for(int i=0;i<numbones;++i){TRS bone=readBone(i);if constexpr(useOut)out->bones[i]=bone;if constexpr(useIn)(*in)[i].Modify(bone,time);
   rigid[i]={{bone.translation.X,bone.translation.Y,bone.translation.Z},{bone.rotation.X,bone.rotation.Y,bone.rotation.Z,bone.rotation.W},{bone.scaling.X,bone.scaling.Y,bone.scaling.Z}};
  }
  nr_rigid::solve(rigid,RigidArmProfile);
 }
 for(int i=0;i<numbones;++i){
  TRS bone;
  if(RigidArmProfile.enabled){auto&b=rigid[i];bone.translation=FVector3(float(b.p.x),float(b.p.y),float(b.p.z));bone.rotation=FQuaternion(float(b.q.x),float(b.q.y),float(b.q.z),float(b.q.w));bone.scaling=FVector3(float(b.s.x),float(b.s.y),float(b.s.z));}
  else{bone=readBone(i);if constexpr(useOut)out->bones[i]=bone;if constexpr(useIn)(*in)[i].Modify(bone,time);}
  if constexpr(useOut)out->bones_with_override[i]=bone;

		VSMatrix m;
		m.loadIdentity();
		m.translate(bone.translation.X, bone.translation.Y, bone.translation.Z);
		m.multQuaternion(bone.rotation);
		m.scale(bone.scaling.X, bone.scaling.Y, bone.scaling.Z);

		VSMatrix& result = (*outMatrix)[i];
		if (Joints[i].Parent >= 0)
		{
			result = (*outMatrix)[Joints[i].Parent];
			result.multMatrix(swapYZ);
			result.multMatrix(baseframe[Joints[i].Parent]);
			result.multMatrix(m);
			result.multMatrix(inversebaseframe[i]);
		}
		else
		{
			result.loadMatrix(swapYZ);
			result.multMatrix(m);
			result.multMatrix(inversebaseframe[i]);
		}
		result.multMatrix(swapYZ);

		if constexpr(useOut)
		{
			VSMatrix m;
			m.loadIdentity();
			m.translate(out->bones[i].translation.X, out->bones[i].translation.Y, out->bones[i].translation.Z);
			m.multQuaternion(out->bones[i].rotation);
			m.scale(out->bones[i].scaling.X, out->bones[i].scaling.Y, out->bones[i].scaling.Z);

			VSMatrix& result = out->positions[i];
			if (Joints[i].Parent >= 0)
			{
				result = out->positions[Joints[i].Parent];
				result.multMatrix(swapYZ);
				result.multMatrix(baseframe[Joints[i].Parent]);
				result.multMatrix(m);
				result.multMatrix(inversebaseframe[i]);
			}
			else
			{
				result.loadMatrix(swapYZ);
				result.multMatrix(m);
				result.multMatrix(inversebaseframe[i]);
			}
			result.multMatrix(swapYZ);
		}
	}

	if constexpr (!useIn && !useOut)
	{
		if (!precalculated && !animationData)
		{
			int s = mNextBoneCacheSlot;
			mNextBoneCacheSlot = (mNextBoneCacheSlot + 1) % BONE_CACHE_SLOTS;
			auto &slot = mBoneCache[s];
			slot.valid = true;
			slot.frame1 = frame1;
			slot.frame2 = frame2;
			slot.inter = inter;
			slot.frame1Prev = frame1_prev;
			slot.inter1Prev = inter1_prev;
			slot.frame2Prev = frame2_prev;
			slot.inter2Prev = inter2_prev;
			slot.uploadBoneIndex = -1;

			bool allIdentity = true;
			for (int i = 0; i < numbones && allIdentity; i++)
			{
				const float *mat = boneData[i].get();
				for (int k = 0; k < 16; k++)
				{
					float expected = (k % 5 == 0) ? 1.0f : 0.0f;
					if (fabsf(mat[k] - expected) > 1e-5f)
					{
						allIdentity = false;
						break;
					}
				}
			}
			slot.isIdentity = allIdentity;
			mActiveBoneCacheSlot = s;
			mCachedBonesAreIdentity = allIdentity;
			if (allIdentity) return nullptr;
			slot.bones = boneData;
			return &slot.bones;
		}
		else
		{
			mActiveBoneCacheSlot = -1;
			mCachedBonesAreIdentity = false;
		}
	}

	return outMatrix;
}

const TArray<VSMatrix>* IQMModel::CalculateBonesIQM(int frame1, int frame2, float inter, int frame1_prev, float inter1_prev, int frame2_prev, float inter2_prev, const ModelAnimFramePrecalculatedIQM* precalculated, const TArray<TRS>* animationData, TArray<BoneOverride> *in, BoneInfo *out, double time)
{
	if(in && in->size() != Joints.Size()) in = nullptr;

	if(in && out)
	{
		return CalculateBonesIQMSpecialized<true, true>(frame1, frame2, inter, frame1_prev, inter1_prev, frame2_prev, inter2_prev, precalculated, animationData, in, out, time);
	}
	else if(in)
	{
		return CalculateBonesIQMSpecialized<true, false>(frame1, frame2, inter, frame1_prev, inter1_prev, frame2_prev, inter2_prev, precalculated, animationData, in, out, time);
	}
	else if(out)
	{
		return CalculateBonesIQMSpecialized<false, true>(frame1, frame2, inter, frame1_prev, inter1_prev, frame2_prev, inter2_prev, precalculated, animationData, in, out, time);
	}
	else
	{
		return CalculateBonesIQMSpecialized<false, false>(frame1, frame2, inter, frame1_prev, inter1_prev, frame2_prev, inter2_prev, precalculated, animationData, in, out, time);
	}
}

const TArray<VSMatrix>* IQMModel::CalculateBonesOnlyOffsets(TArray<BoneOverride> *in, BoneInfo *out, double time)
{
	EnsureLoaded();
	int numbones = Joints.SSize();

	if(numbones <= 0) return nullptr;

	constexpr const float swapYZ[16]
	{
		1.0f, 0.0f, 0.0f, 0.0f,
		0.0f, 0.0f, 1.0f, 0.0f,
		0.0f, 1.0f, 0.0f, 0.0f,
		0.0f, 0.0f, 0.0f, 1.0f
	};

	if(in)
	{
		if(out)
		{
			out->bones.Resize(numbones);
			out->bones_with_override.Resize(numbones);
			out->positions.Resize(numbones);
			out->positions_with_override.Resize(numbones);

			for (int i = 0; i < numbones; i++)
			{
				TRS bone;

				out->bones[i] = {};

				(*in)[i].Modify(bone, time);

				out->bones_with_override[i] = bone;

				out->positions[i].loadIdentity();

				VSMatrix m;
				m.loadIdentity();
				m.translate(bone.translation.X, bone.translation.Y, bone.translation.Z);
				m.multQuaternion(bone.rotation);
				m.scale(bone.scaling.X, bone.scaling.Y, bone.scaling.Z);

				VSMatrix& result = out->positions_with_override[i];
				if (Joints[i].Parent >= 0)
				{
					result = out->positions_with_override[Joints[i].Parent];
					result.multMatrix(swapYZ);
					result.multMatrix(baseframe[Joints[i].Parent]);
					result.multMatrix(m);
					result.multMatrix(inversebaseframe[i]);
				}
				else
				{
					result.loadMatrix(swapYZ);
					result.multMatrix(m);
					result.multMatrix(inversebaseframe[i]);
				}
				result.multMatrix(swapYZ);
			}
		}
		else
		{
			boneData.Resize(numbones);

			for (int i = 0; i < numbones; i++)
			{
				TRS bone;

				(*in)[i].Modify(bone, time);

				VSMatrix m;
				m.loadIdentity();
				m.translate(bone.translation.X, bone.translation.Y, bone.translation.Z);
				m.multQuaternion(bone.rotation);
				m.scale(bone.scaling.X, bone.scaling.Y, bone.scaling.Z);

				VSMatrix& result = boneData[i];
				if (Joints[i].Parent >= 0)
				{
					result = boneData[Joints[i].Parent];
					result.multMatrix(swapYZ);
					result.multMatrix(baseframe[Joints[i].Parent]);
					result.multMatrix(m);
					result.multMatrix(inversebaseframe[i]);
				}
				else
				{
					result.loadMatrix(swapYZ);
					result.multMatrix(m);
					result.multMatrix(inversebaseframe[i]);
				}
				result.multMatrix(swapYZ);
			}
		}
	}
	else
	{
		if(out)
		{
			out->bones.Resize(numbones);
			out->bones_with_override.Resize(numbones);
			out->positions.Resize(numbones);
			out->positions_with_override.Resize(numbones);

			for (int i = 0; i < numbones; i++)
			{
				out->bones[i] = {};
				out->bones_with_override[i] = {};
				out->positions[i].loadIdentity();
				out->positions_with_override[i].loadIdentity();
			}
		}
		else
		{
			mActiveBoneCacheSlot = -1;
			mCachedBonesAreIdentity = true;
			return nullptr;
		}
	}

	return &boneData;
}
