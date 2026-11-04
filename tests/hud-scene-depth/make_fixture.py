#!/usr/bin/env python3
"""Emit read-only-scene diagnostics using an existing combined trial's HUD asset."""
from pathlib import Path
import argparse,re,zipfile
p=argparse.ArgumentParser();p.add_argument('output',type=Path);p.add_argument('--trial',type=Path,required=True);a=p.parse_args()
with zipfile.ZipFile(a.trial/'loop-models-v3.pk3') as z:
 source=z.read('MODELDEF').decode()
m=re.search(r'Model LoopTransit\s*\{[^}]+\}',source)
if not m:raise SystemExit('Combined trial has no LoopTransit MODELDEF')
entries={
'ZSCRIPT': b'version "4.15.1"\nclass R2Views:EventHandler {\n int Stage;bool Dirty;ui bool Ready;\n override void NetworkProcess(ConsoleEvent e){if(e.Name==\'r2_stage\'){Stage=e.Args[0];Dirty=true;}}\n override void WorldTick(){\n  let p=players[0].mo;if(!p)return;\n  p.bINVULNERABLE=true;p.bNOGRAVITY=true;\n  if(level.levelnum==46){\n   Vector3 pos;switch(Stage){case 1:pos=(400,96,0);break;case 2:pos=(864,-96,0);break;case 3:pos=(1312,96,0);break;default:pos=(-96,-96,0);break;}\n   p.SetOrigin(pos,false);p.Vel=(0,0,0);p.Angle=Stage==4?90:0;p.Pitch=0;\n   let run=LoopRun(EventHandler.Find(\'LoopRun\'));if(run)for(int i=0;i<run.Mobs.Size();i++){run.Mobs[i].Room=99;run.Mobs[i].Awake=false;}\n  }\n  if(Dirty){Console.PrintfEx(PRINT_NONOTIFY,"R2_STAGE %d map=%d xyz=%.3f,%.3f,%.3f",Stage,level.levelnum,p.Pos.X,p.Pos.Y,p.Pos.Z);Dirty=false;}\n }\n override void RenderOverlay(RenderEvent e){\n  if(!Ready){Ready=true;Console.PrintfEx(PRINT_NONOTIFY,"R2_RENDER_READY");}\n  CVar cv=CVar.FindCVar(\'r2_depth\');PPShader.SetEnabled(\'R2Depth\',cv&&cv.GetBool());PPShader.SetUniform1f(\'R2Depth\',\'HeightMode\',CVar.FindCVar(\'r2_height\').GetBool()?1:0);\n  let p=players[0].mo;if(p&&p.player&&p.player.ReadyWeapon&&CVar.FindCVar(\'r2_report\').GetBool())Console.PrintfEx(PRINT_NONOTIFY,"R2_WEAPON %s",p.player.ReadyWeapon.GetClassName());\n }\n}\n\nclass R2StaticTransit:LoopTransit {\n override void Tick(){Super.Tick();\n  SetAnimation(\'HOLD\',framerate:0,startFrame:0,loopFrame:0,endFrame:0,interpolateTics:0,flags:SAF_INSTANT);\n  SetNamedBoneRotation(\'VM_root\',Quat.FromAngles(0,0,0),SB_ADD,0);\n  SetNamedBoneScaling(\'VM_root\',(1,1,1),SB_REPLACE,0);\n  SetNamedBoneTranslation(\'VM_root\',(0,0,0),SB_ADD,0);\n  SetNamedBoneTranslation(\'Transit_body\',(0,0,0),SB_ADD,0);\n }\n}\n',
'MAPINFO': b'GameInfo { AddEventHandlers="R2Views" }',
'CVARINFO': b'server bool r2_depth=false;server bool r2_report=false;\nserver bool r2_height=false;\n',
'GLDEFS': b'HardwareShader PostProcess beforebloom { Name R2Depth Shader "shaders/r2depth.fp" 330 NeedsDepth Uniform float HeightMode = 0 }',
'shaders/r2depth.fp': b'void main(){\n vec2 uv=(TexCoord-DepthViewport.zw)/DepthViewport.xy;\n float d=texture(DepthTexture,TexCoord).r;\n vec4 h=DepthInverseViewProjection*vec4(uv*2.-1.,min(d,.999999)*2.-1.,1.);\n vec2 center=DepthViewport.zw+DepthViewport.xy*.5;\n vec4 hn=DepthInverseViewProjection*vec4(0.,0.,-1.,1.);\n vec4 hf=DepthInverseViewProjection*vec4(0.,0.,0.,1.);\n vec3 eye=hn.xyz/hn.w-normalize(hf.xyz/hf.w-hn.xyz/hn.w)/DepthLinearize.y;\n float dist=length(h.xyz/h.w-eye);\n // R: far-depth bit; G/B: world distance in units, fixed 16-bit byte encoding.\n float u=floor(clamp(HeightMode>.5?h.y/h.w+32768.:dist,0.,65535.));\n FragColor=vec4(d>=.999999?1.:0.,floor(u/256.)/255.,mod(u,256.)/255.,1.);\n}',
}
entries['MODELDEF']=m.group().replace('Model LoopTransit','Model R2StaticTransit').encode()
a.output.parent.mkdir(parents=True,exist_ok=True)
with zipfile.ZipFile(a.output,'w',zipfile.ZIP_DEFLATED) as z:
 for name,data in entries.items():z.writestr(name,data)
print(a.output)
