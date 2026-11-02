#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
out=Path(__file__).resolve().parent
common='''vec3 worldAt(vec2 uv, float depth) {
    vec2 sceneUV = (uv - DepthViewport.zw) / DepthViewport.xy;
    vec4 p = DepthInverseViewProjection * vec4(sceneUV * 2.0 - 1.0, depth * 2.0 - 1.0, 1.0);
    return p.xyz / p.w; // renderer coordinates: Doom X, Z, Y
}
'''
depth=common+'''void main() {
    float d = texture(DepthTexture, TexCoord).r;
    float distance = 1.0 / (d * DepthLinearize.x + DepthLinearize.y);
    vec3 world = worldAt(TexCoord, d);
    float value = TexCoord.x < 0.5 ? clamp(distance / 2048.0, 0.0, 1.0) : clamp(world.y / 256.0, 0.0, 1.0);
    FragColor = vec4(vec3(value), 1.0);
}
'''
fog=common+'''// Solenoidal XY velocity (psi_y, -psi_x); do not normalize.
vec2 flow(vec2 q, float t) {
    return vec2(-0.15 * sin(15.0*q.y - 2.0*t), -0.15 * cos(15.0*q.x + 1.5*t));
}
void main() {
    vec4 color = texture(InputTexture, TexCoord);
    float depth = texture(DepthTexture, TexCoord).r;
    if (depth >= 1.0) { FragColor = color; return; }
    vec3 nearPoint = worldAt(TexCoord, 0.0);
    vec3 endPoint = worldAt(TexCoord, depth);
    float distance = length(endPoint - nearPoint);
    float density = 0.0;
    for (int i=0; i<8; ++i) {
        vec3 p = mix(nearPoint, endPoint, (float(i)+0.5)/8.0);
        vec3 q = p * 0.006;
        float t = InputTime * 0.025;
        q.xz -= 0.15 * flow(q.xz, t);
        float noise = 0.75 + 0.25*sin(q.x+t)*sin(q.y+0.4*t)*sin(q.z-0.3*t);
        density += (0.2 + exp(-max(p.y - FogFloor, 0.0)/128.0))*noise/8.0;
    }
    float amount = 1.0-exp(-distance*FogDensity*density);
    // Zone color/density must be ramped by the mod; no flashing oscillator.
    FragColor = vec4(mix(color.rgb, FogColor, amount * clamp(InputTime/4.0, 0.0, 1.0)), color.a);
}
'''
for name,shader in [('depth',depth),('fog',fog)]:
    defs=f'HardwareShader PostProcess beforebloom {{ Name NR{name} Shader "shaders/{name}.fp" 330 NeedsDepth Enabled\n'
    if name=='fog': defs+='Uniform vec3 FogColor = 0.18 0.21 0.19\nUniform float FogDensity = 0.0018\nUniform float FogFloor = 0.0\n'
    defs+='}\n'
    with ZipFile(out/(name+'.pk3'),'w',ZIP_DEFLATED) as z:
        z.writestr('GLDEFS',defs);z.writestr('shaders/'+name+'.fp','// SPDX-License-Identifier: GPL-3.0-or-later\n'+shader)
        if name=='fog':
            z.writestr('MAPINFO','gameinfo { AddEventHandlers = "NRDepthFogZones" }')
            z.writestr('ZSCRIPT', '''version "4.14"
// SPDX-License-Identifier: GPL-3.0-or-later
class NRDepthFogZones : EventHandler {
    ui double Red, Green, Blue, Density, FloorHeight;
    override void RenderOverlay(RenderEvent e) {
        let p = players[consoleplayer].mo;
        if (!p) return;
        // Demonstration zones only; replace with authored sector tags in Null Run.
        double zone = p.CurSector.Index() % 2;
        Red += (0.18 - Red) * 0.01;
        Green += (0.21 + 0.02*zone - Green) * 0.01;
        Blue += (0.19 + 0.06*zone - Blue) * 0.01;
        Density += (0.0018 - Density) * 0.01;
        FloorHeight += (p.floorz - FloorHeight) * 0.01;
        PPShader.SetUniform3f("NRfog", "FogColor", (Red, Green, Blue));
        PPShader.SetUniform1f("NRfog", "FogDensity", Density);
        PPShader.SetUniform1f("NRfog", "FogFloor", FloorHeight);
    }
}
''')
    (out/(name+'.fp')).write_text('// SPDX-License-Identifier: GPL-3.0-or-later\n'+shader)

# Rebuild the standalone controlled sky room from its reviewable UDMF source.
import struct
lumps=[('MAP01',b''),('TEXTMAP',(out/'sky-room.udmf').read_bytes()),('ENDMAP',b'')]
data=b''; directory=b''
for name,blob in lumps:
    directory+=struct.pack('<II8s',12+len(data),len(blob),name.encode())
    data+=blob
wad=struct.pack('<4sII',b'PWAD',len(lumps),12+len(data))+data+directory
with ZipFile(out/'depth.pk3') as source:
    defs=source.read('GLDEFS'); shader=source.read('shaders/depth.fp')
with ZipFile(out/'sky.pk3','w',ZIP_DEFLATED) as sky:
    sky.writestr('maps/map01.wad',wad)
    sky.writestr('GLDEFS',defs)
    sky.writestr('shaders/depth.fp',shader)
