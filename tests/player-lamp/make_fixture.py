#!/usr/bin/env python3
"""Package stock-compatible lamp and one shared physical gun-drop hook."""
from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
import argparse,resource
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,8*1024**3))
p=argparse.ArgumentParser();p.add_argument('base',type=Path);p.add_argument('output',type=Path);a=p.parse_args();S=Path(__file__).resolve().parent
with ZipFile(a.base) as z:weapon=z.read('weapon.zs').decode()
needle='A_WeaponOffset(0,p.ActionLocked()?90:32,WOF_INTERPOLATE)'
assert weapon.count(needle)==1
weapon=weapon.replace(needle,"A_WeaponOffset(0,p.ActionLocked()?90:32+(NRWeightState(p.FindInventory('NRWeightState'))?18.*clamp(NRWeightState(p.FindInventory('NRWeightState')).Pain,0.,1.):0.),WOF_INTERPOLATE)")
with ZipFile(a.output,'w',ZIP_DEFLATED) as z:
 for n in ['CVARINFO','MENUDEF']:z.writestr(n,(S/n).read_bytes())
 z.writestr('ZSCRIPT',(S/'lamp.zs').read_bytes());z.writestr('weapon.zs',weapon)
 z.writestr('MAPINFO','gameinfo { AddEventHandlers = "NRPlayerLampControl" }')
