// SPDX-License-Identifier: GPL-3.0-or-later
// Static room geometry. Sector geometry remains responsible for collision,
// navigation, doors and acoustics. Derive and supply MODELDEF + spawn sprite.
// Use BeginPlay for setup: this class deliberately never enters the ticker,
// so PostBeginPlay, state actions, physics and skeletal animation do not run.
class StaticArchitecture : Actor
{
 Default
 {
  +NOINTERACTION
  +NOBLOCKMAP
  +NOGRAVITY
  +DONTINTERPOLATE
  +NOSPRITESHADOW
  -SOLID
  -SHOOTABLE
  Radius 1;
  Height 1;
  RenderRadius 1024;
 }
 override void BeginPlay()
 {
  Super.BeginPlay();
  ClearInterpolation();
  ChangeStatNum(STAT_ARCHITECTURE);
 }
 States
 {
 Spawn:
  TNT1 A -1;
  Stop;
 }
}
