// SPDX-License-Identifier: GPL-3.0-or-later
// Shared by scene and model-depth passes. MODEL_BONES selects their existing buffer.
// Quaternion convention: xyz imaginary, w real; matrices are column major.
vec4 QuaternionProduct(vec4 a, vec4 b)
{
	return vec4(a.w*b.xyz + b.w*a.xyz + cross(a.xyz,b.xyz), a.w*b.w-dot(a.xyz,b.xyz));
}

vec3 QuaternionRotate(vec4 q, vec3 v)
{
	return v + 2.0 * cross(q.xyz, cross(q.xyz, v) + q.w*v);
}

bool RigidBone(mat4 m)
{
	mat3 r = mat3(m);
	mat3 gram = transpose(r)*r;
	return abs(determinant(r)-1.0) < 0.001 &&
		length(gram[0]-vec3(1,0,0)) < 0.001 &&
		length(gram[1]-vec3(0,1,0)) < 0.001 &&
		length(gram[2]-vec3(0,0,1)) < 0.001;
}

vec4 BoneQuaternion(mat3 m)
{
	// Select the largest component, including at 180 degrees.
	vec4 c = vec4(1.0+m[0][0]-m[1][1]-m[2][2],
		1.0-m[0][0]+m[1][1]-m[2][2],
		1.0-m[0][0]-m[1][1]+m[2][2],
		1.0+m[0][0]+m[1][1]+m[2][2]);
	vec4 q;
	if (c.w >= max(max(c.x,c.y),c.z))
		q = vec4(m[1][2]-m[2][1],m[2][0]-m[0][2],m[0][1]-m[1][0],c.w);
	else if (c.x >= max(c.y,c.z))
		q = vec4(c.x,m[1][0]+m[0][1],m[2][0]+m[0][2],m[1][2]-m[2][1]);
	else if (c.y >= c.z)
		q = vec4(m[1][0]+m[0][1],c.y,m[2][1]+m[1][2],m[2][0]-m[0][2]);
	else
		q = vec4(m[2][0]+m[0][2],m[2][1]+m[1][2],c.z,m[0][1]-m[1][0]);
	return normalize(q);
}

bool SkinDualQuaternion(vec4 position, vec3 normal, vec4 weights, uvec4 selectors, int base, out vec4 resultPosition, out vec3 resultNormal)
{
	vec4 realPart = vec4(0), dualPart = vec4(0), reference = vec4(0);
	for (int i=0; i<4; ++i)
	{
		float weight = weights[i];
		if (weight == 0.0) continue;
		mat4 m = MODEL_BONES[base + int(selectors[i])];
		// DQS represents rigid transforms. Preserve scaled/sheared animations with LBS.
		if (!RigidBone(m)) return false;
		vec4 q = BoneQuaternion(mat3(m));
		if (reference == vec4(0)) reference = q;
		if (dot(reference,q) < 0.0) q = -q;
		realPart += weight*q;
		dualPart += weight*0.5*QuaternionProduct(vec4(m[3].xyz,0),q);
	}
	float magnitude = length(realPart);
	if (magnitude < 0.00001) return false;
	realPart /= magnitude;
	dualPart /= magnitude;
	dualPart -= realPart*dot(realPart,dualPart);
	vec3 translation = 2.0*QuaternionProduct(dualPart,vec4(-realPart.xyz,realPart.w)).xyz;
	resultPosition = vec4(QuaternionRotate(realPart,position.xyz)+translation,1);
	resultNormal = QuaternionRotate(realPart,normal);
	return true;
}

void SkinModel(vec4 position, vec3 normal, vec4 weights, uvec4 selectors, int base, bool dqs,
    out vec4 resultPosition, out vec3 resultNormal)
{
    if (dqs) {
        // One influence is already a rigid transform: DQS and LBS are identical.
        // Keep rigid plate meshes on the cheaper exact original matrix path.
        int influences=int(weights.x!=0.0)+int(weights.y!=0.0)+int(weights.z!=0.0)+int(weights.w!=0.0);
        if (influences>1 && SkinDualQuaternion(position,normal,weights,selectors,base,resultPosition,resultNormal)) return;
    }
    resultPosition=vec4(0); resultNormal=vec3(0);
    float totalWeight=weights.x+weights.y+weights.z+weights.w;
    vec4 weight=weights*(1.0/totalWeight);
    for(int i=0;i<4;++i) if(weight[i]!=0.0) {
        mat4 transform=MODEL_BONES[base+int(selectors[i])];
        resultPosition+=(transform*position)*weight[i];
        resultNormal+=(mat3(transform)*normal)*weight[i];
    }
    resultPosition.w=1.0;
}
