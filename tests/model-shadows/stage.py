#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Stage an isolated trial. All writes go to the supplied new directory."""
import json
from pathlib import Path
import resource
import shutil
from zipfile import ZipFile, ZIP_DEFLATED
import sys

resource.setrlimit(resource.RLIMIT_AS, (8*1024**3, resource.RLIM_INFINITY))
out = Path(sys.argv[1]).resolve()
base = Path('/home/echevarian/dev/shared/codex/nullrun-loop-20261103/loop-v4-2')
fog = Path('/home/echevarian/dev/shared/codex/fog-shafts-trial-20261103')
files = json.loads((base/'load-order.json').read_text())
out.mkdir(parents=True, exist_ok=True)
for name in files + ['freedoom2.wad', 'fork.ini', 'player.ini', 'run.sh']:
    shutil.copy2(base/name, out/name)
(out/'fork.ini').write_text((out/'fork.ini').read_text().replace('[GlobalSettings]', '[GlobalSettings]\ngl_light_shadowmap_models=true'))
for name in ['bank', 'runtime-binary', 'stock-lib']:
    (out/name).symlink_to((base/name).resolve(), target_is_directory=True)
(out/'fork-runtime').mkdir(exist_ok=True)
(out/'fork-runtime/lib').symlink_to((base/'fork-runtime/lib').resolve(), target_is_directory=True)
(out/'load-order.json').write_text(json.dumps(files, indent=2)+'\n')
(out/'load-order-fork.json').write_text(json.dumps(files+['model-fog.pk3'], indent=2)+'\n')
launcher = (fog/'run-fork.sh').read_text().replace('anti-shafts.pk3', 'model-fog.pk3')
launcher = launcher.replace('+gl_light_shadowmap_actors true', '+gl_light_shadowmap_actors true +gl_light_shadowmap_models true')
(out/'run-fork.sh').write_text(launcher)
(out/'run-fork.sh').chmod(0o755)
for name in ['observer-only.pk3', 'approach.pk3', 'capture_run.py']:
    shutil.copy2(fog/name, out/name)
p=out/'capture_run.py'
p.write_text(p.read_text().replace("cmd[0]=str(self.candidate/'fork-runtime/uzdoom')", "cmd[0]=os.environ.get('MODEL_SHADOW_ENGINE',str(self.candidate/'fork-runtime/uzdoom'))"))
(out/'baseline-runtime').mkdir(exist_ok=True)
for src in (fog/'fork-runtime').iterdir():
    if src.is_file(): shutil.copy2(src,out/'baseline-runtime'/src.name)
shutil.copy2(fog/'anti-shafts.pk3',out/'baseline-fog.pk3')
with ZipFile(out/'approach.pk3') as src, ZipFile(out/'approach-topple.pk3','w',ZIP_DEFLATED) as dst:
    for name in src.namelist():
        data=src.read(name)
        if name=='ZSCRIPT':
            text=data.decode().replace('if(level.time>=350)', 'if(level.time>=350&&level.time<700)')
            text=text.replace('if(!Setup)return;', '''if(!Setup)return;
if(level.time==700){Star.SetOrigin((740,-120,0),false);Star.DamageMobj(p,p,1000,'C5Shot');Console.PrintfEx(PRINT_LOG|PRINT_NONOTIFY,"SCENE TOPPLE tic=%d",level.time);}
if(level.time>=700&&level.time%7==0)Console.PrintfEx(PRINT_LOG|PRINT_NONOTIFY,"SCENE TOPPLE_POSE tic=%d roll=%.3f pitch=%.3f hp=%d",level.time,Star.Roll,Star.Pitch,Star.health);
''')
            data=text.encode()
        dst.writestr(name,data)
with ZipFile(fog/'anti-shafts.pk3') as src, ZipFile(out/'model-fog.pk3','w',ZIP_DEFLATED) as dst:
    for name in src.namelist():
        data=src.read(name)
        if name=='shaders/anti-shafts.fp':
            data=data.decode().replace('visibility(p,lamp,colors[l].w)', 'visibility(p,lamp,colors[l].w)*FogModelVisibility(p,l)').encode()
        dst.writestr(name,data)
# Standalone lab: an actual animated IQM, deliberately without NOINTERACTION
# so it participates in blockmap caster selection. The lamp stays fixed.
viewer=Path('/home/echevarian/dev/shared/codex/nullrun-creature-volume-20261102/iqm-ab/viewer/armature-ab.pk3')
with ZipFile(viewer) as src, ZipFile(out/'lab.pk3','w',ZIP_DEFLATED) as dst:
    for name in src.namelist():
        if name.startswith(('maps/','models/')) or name in ['MODELDEF','GLDEFS','sprites/ABMDA0.png']:
            dst.writestr(name,src.read(name))
    dst.writestr('MAPINFO','gameinfo { AddEventHandlers = "ShadowLab" }')
    dst.writestr('ZSCRIPT','''version "4.15.1"
class ABModel:Actor {
 Default { Radius 14; Height 58; +NOGRAVITY +DECOUPLEDANIMATIONS +CASTSPRITESHADOW }
 States { Spawn: ABMD A -1; Stop; }
}
class ShadowLab:EventHandler {
 ABModel M; DynamicLight Lamp; int Clock;
 override void WorldLoaded(WorldEvent e) {
  M=ABModel(Actor.Spawn('ABModel',(0,24,0)));
  M.Angle=270;M.SetAnimation('walk',flags:SAF_INSTANT|SAF_LOOP);
  Lamp=DynamicLight(Actor.Spawn('PointLight',(0,112,92)));
  Lamp.args[0]=190;Lamp.args[1]=180;Lamp.args[2]=160;Lamp.args[3]=100;
 }
 override void WorldTick() {
  Clock++;let p=players[0].mo;if(!p||!M)return;
  if(level.time%4==0)Console.PrintfEx(PRINT_LOG|PRINT_NONOTIFY,"C71_FRAME tic=%d map=%d x=%.4f y=%.4f z=%.3f yaw=%.3f pitch=%.3f health=%d",level.time,level.levelnum,p.Pos.X,p.Pos.Y,p.Pos.Z,p.Angle,p.Pitch,p.health);
  p.SetOrigin((110,-135,0),false);p.Angle=123;p.Pitch=8;p.Vel=(0,0,0);
  if(Clock<350)M.SetOrigin((20*sin(Clock*.3),24,0),true);
  if(Clock==350)M.SetAnimation('collapse',flags:SAF_INSTANT);
  if(Clock==430)M.SetAnimation('heap',flags:SAF_INSTANT|SAF_LOOP);
 }
}
''')
print(out)
