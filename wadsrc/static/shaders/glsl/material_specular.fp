/*
** material_specular.fp
**
**
**
**---------------------------------------------------------------------------
**
** Copyright 2013-2016 Christoph Oelckers
** Copyright 2017-2025 GZDoom Maintainers and Contributors
** Copyright 2025-2026 UZDoom Maintainers and Contributors
**
** SPDX-License-Identifier: GPL-3.0-or-later
**
**---------------------------------------------------------------------------
**
*/

vec2 lightAttenuation(int i, vec3 normal, vec3 viewdir, float lightcolorA, float glossiness, float specularLevel)
{
	vec4 lightpos = lights[i];
	vec3 d = lightpos.xyz - pixelpos.xyz;
	float dist2 = dot(d, d);
	if (dist2 >= lightpos.w * lightpos.w)
		return vec2(0.0); // Early out lights touching surface but not this fragment

	vec4 lightspot1 = lights[i+2];
	vec4 lightspot2 = lights[i+3];

	float invDist = inversesqrt(max(dist2, 1e-12));
	float lightdistance = dist2 * invDist;
	float attenuation = clamp((lightpos.w - lightdistance) / lightpos.w, 0.0, 1.0);

	if (lightspot1.w == 1.0)
		attenuation *= spotLightAttenuation(lightpos, lightspot1.xyz, lightspot2.x, lightspot2.y);

	vec3 lightdir = d * invDist;

	float specularAttenuation = attenuation;
	if (lightcolorA < 0.0) specularAttenuation *= clamp(dot(normal,lightdir),0.0,1.0);
	if (lightcolorA < 0.0) // Sign bit is the attenuated light flag
		{
		float ndotl = dot(normal, lightdir);
		float diffuse = clamp(ndotl,0.0,1.0);
		if ((uModelFeatures & 2) != 0) diffuse = pow(clamp(ndotl*0.5+0.5,0.0,1.0),2.0);
		attenuation *= diffuse;
	}

	if (attenuation > 0.0) // Skip shadow map test if possible
		{
		float shadow = shadowAttenuation(lightpos, lightcolorA);
		attenuation *= shadow;
		specularAttenuation *= shadow;
	}

	if (attenuation <= 0.0)
		return vec2(0.0);

	vec3 halfdir = normalize(viewdir + lightdir);
	float specAngle = clamp(dot(halfdir, normal), 0.0f, 1.0f);
	float phExp = glossiness * 4.0f;
	return vec2(attenuation, ((uModelFeatures & 2) != 0 ? specularAttenuation : attenuation) * specularLevel * pow(specAngle, phExp));
}

// Approximate monochromatic sodium only for its narrow amber spectrum.
// Apply per-light rather than bleaching the white player lamp / ambient albedo.
vec3 NREnvSpectral(Material material,vec3 lightRGB,float attenuation){
 if(uNrEnvironment.x<61. || uNrEnvironment.x>63. || uNrEnvironment.w<=0. || lightRGB.r<=.001 || lightRGB.b>lightRGB.r*.035 || lightRGB.g<lightRGB.r*.48 || lightRGB.g>lightRGB.r*.80)return vec3(0);
 float grey=dot(material.Base.rgb,vec3(.2126,.7152,.0722));
 return (vec3(grey)-material.Base.rgb)*lightRGB*attenuation*.85*uNrEnvironment.w;
}
vec3 ProcessMaterialLight(Material material, vec3 color)
{
	vec4 dynlight = uDynLightColor;
	vec4 specular = vec4(0.0, 0.0, 0.0, 1.0);

	vec3 spectral=vec3(0);
	vec3 normal = material.Normal;
	vec3 viewdir = normalize(uCameraPos.xyz - pixelpos.xyz);

	if (uLightIndex >= 0)
	{
		ivec4 lightRange = ivec4(lights[uLightIndex]) + ivec4(uLightIndex + 1);
		if (lightRange.z > lightRange.x)
		{
			// modulated lights
			for(int i=lightRange.x; i<lightRange.y; i+=4)
			{
				vec4 lightcolor = lights[i+1];
				vec2 attenuation = lightAttenuation(i, normal, viewdir, lightcolor.a, material.Glossiness, material.SpecularLevel);
				dynlight.rgb += lightcolor.rgb * attenuation.x;
                spectral+=NREnvSpectral(material,lightcolor.rgb,attenuation.x);
				specular.rgb += lightcolor.rgb * attenuation.y;
			}

			// subtractive lights
			for(int i=lightRange.y; i<lightRange.z; i+=4)
			{
				vec4 lightcolor = lights[i+1];
				vec2 attenuation = lightAttenuation(i, normal, viewdir, lightcolor.a, material.Glossiness, material.SpecularLevel);
				dynlight.rgb -= lightcolor.rgb * attenuation.x;
				specular.rgb -= lightcolor.rgb * attenuation.y;
			}
		}
	}

	if ( uLightBlendMode == 1 )
	{	// COLOR_CORRECT_CLAMPING
		dynlight.rgb = color + desaturate(dynlight).rgb;
		specular.rgb = desaturate(specular).rgb;

		dynlight.rgb = ((dynlight.rgb / max(max(max(dynlight.r, dynlight.g), dynlight.b), 1.4) * 1.4));
		specular.rgb = ((specular.rgb / max(max(max(specular.r, specular.g), specular.b), 1.4) * 1.4));
	}
	else if ( uLightBlendMode == 2 )
	{	// UNCLAMPED
		dynlight.rgb = color + desaturate(dynlight).rgb;
		specular.rgb = desaturate(specular).rgb;
	}
	else
	{
		dynlight.rgb = clamp(color + desaturate(dynlight).rgb, 0.0, 1.4);
		specular.rgb = clamp(desaturate(specular).rgb, 0.0, 1.4);
	}

	vec3 frag = material.Base.rgb * dynlight.rgb + material.Specular * specular.rgb + spectral;

	if (uLightIndex >= 0)
	{
		ivec4 lightRange = ivec4(lights[uLightIndex]) + ivec4(uLightIndex + 1);
		if (lightRange.w > lightRange.z)
		{
			vec4 addlight = vec4(0.0,0.0,0.0,0.0);

			// additive lights
			for(int i=lightRange.z; i<lightRange.w; i+=4)
			{
				vec4 lightcolor = lights[i+1];
				vec2 attenuation = lightAttenuation(i, normal, viewdir, lightcolor.a, material.Glossiness, material.SpecularLevel);
				addlight.rgb += lightcolor.rgb * attenuation.x;
			}

			frag = clamp(frag + desaturate(addlight).rgb, 0.0, 1.0);
		}
	}

	return frag;
}
