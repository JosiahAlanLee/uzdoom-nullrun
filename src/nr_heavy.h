// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
class SoundStream;
namespace NRHeavy {
 void Init();
 bool Requested();
 void Update();
 void Shutdown();
 void Pause(bool);
 void Underrun(SoundStream*);
}
