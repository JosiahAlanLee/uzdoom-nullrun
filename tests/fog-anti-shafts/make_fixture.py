#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Build a fork-only overlay; stock must omit this package from its load order."""
from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
import argparse
p=argparse.ArgumentParser();p.add_argument('output',type=Path);args=p.parse_args()
s=Path(__file__).resolve().parent
with ZipFile(args.output,'w',ZIP_DEFLATED) as z:
    z.writestr('GLDEFS',(s/'GLDEFS').read_bytes())
    z.writestr('ZSCRIPT',(s/'controller.zs').read_bytes())
    z.writestr('shaders/anti-shafts.fp',(s/'fog.fp').read_bytes())
    z.writestr('MAPINFO','gameinfo { AddEventHandlers = "NRAntiShaftController" }')
print(args.output)
