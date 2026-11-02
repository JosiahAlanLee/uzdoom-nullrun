# Source and licensing

Shader files and this prototype harness: SPDX-License-Identifier:
AGPL-3.0-or-later. Distributed separately from the GPL-3.0-or-later engine.
License text: https://www.gnu.org/licenses/agpl-3.0.html
No HydraPy Python files or model weights are bundled. HydraPy was read only.

Source project: Josiah's HydraPy, local checkout `/home/echevarian/dev/hydrapy`.
Read-only source revision: `804420fba42d2782f01514de23338eb44c1d90e3`.
Source operators:

* `hydrapy/ops_paint.py`: `crackle`, `_np_crackle`: 3x3 Voronoi F1/F2 search,
  difference-of-distances border mask. Hash adapted; simplex warp/taper omitted.
  `veins` was inspected but its ridged multifractal is not included in this pass.
* `hydrapy/ops_marble.py`: `swirl`, `_np_swirl`: inverse circular displacement,
  exponential falloff about a circular stylus path. Adapted to toroidal coordinates.
* `hydrapy/physarum.py`: `Physarum.step_np`: 3x3 trail diffusion and decay,
  food weighting. The prototype replaces agents/sensor steering/deposition with
  local trail-field growth and diffused food. It is not an exact Physarum port.

HydraPy identifies itself as AGPL-3.0-or-later, derived in part from Olivia Jack
and contributors' Hydra. Preserve these notices with shader redistribution.
See the repository root LICENSE for the separate engine license.
