#!/usr/bin/env python3
# Compile the production sampling functions with their actual data structs.
from pathlib import Path
import subprocess,tempfile
root=Path(__file__).resolve().parents[2]
s=(root/'src/r_data/models.cpp').read_text()
functions=s[s.index('double getCurrentFrame('):s.index('CalcModelFrameInfo CalcModelFrame(')]
h=(root/'src/common/models/bonecomponents.h').read_text()
struct=h[h.index('struct ModelAnim\n'):h.index('static_assert(sizeof(ModelAnim)')]
interp=h[h.index('struct ModelAnimFrameInterp\n'):h.index('struct ModelAnimFramePrecalculatedIQM')]
flags=h[h.index('enum EModelAnimFlags'):h.index('FQuaternion InterpolateQuat')]
code='''#include <algorithm>
#include <cmath>
#include <cassert>
#include <iostream>
using std::min; using std::max; using std::clamp;
constexpr int GameTicRate=35;
'''+flags+struct+interp+functions+'''
void sample(ModelAnim a,double key,int f1,int f2,double fraction) {
 ModelAnimFrameInterp out; calcFrame(a,a.startTic+key*35/a.framerate,out);
 assert(out.frame1==f1 && out.frame2==f2);assert(std::isfinite(out.inter));
 assert(std::abs(out.inter-fraction)<1e-6);
}
int main() {
 ModelAnim a; a.firstFrame=10;a.startFrame=10;a.loopFrame=10;a.lastFrame=10;a.framerate=1;a.flags=MODELANIM_LOOP;
 sample(a,0,10,10,0);sample(a,.5,10,10,.5);sample(a,1,10,10,0);sample(a,100.25,10,10,.25);
 // Two keys, including identical-pose keys, retain a two-interval period.
 a.lastFrame=11;sample(a,1.5,11,10,.5);sample(a,2,10,10,0);sample(a,2.5,10,11,.5);
 a.lastFrame=12;sample(a,2.5,12,10,.5);sample(a,3,10,10,0);
 // Intro keys followed by a proper loop; loopFrame can precede resumed startFrame.
 a.loopFrame=11;sample(a,2.5,12,11,.5);sample(a,3,11,11,0);sample(a,5,11,11,0);
 a.startFrame=11.5;sample(a,1.5,11,11,0);
 a.startFrame=12.5;sample(a,0,12,11,.5);sample(a,.5,11,11,0);
 a.startFrame=10;a.flags=0;sample(a,20,12,12,0);
 for (float rate : {0.f,-1.f}) {a.framerate=rate;bool looped=true;assert(getCurrentFrame(a,999,&looped)==10 && !looped);}
 a.framerate=1;a.flags=MODELANIM_LOOP;a.startTic=35;a.switchOffset=35;
 ModelAnimFrameInterp out;float blend;calcFrames(a,17.5,out,blend);
 assert(std::abs(blend-.5)<1e-6 && out.frame1==10 && out.frame2==10);
 calcFrames(a,35,out,blend);assert(blend==-1 && out.frame1==10);
 assert(getCurrentFrame(a,0,nullptr)==10);
 std::cout<<"PASS: one key, two keys, inclusive period, loop intro/resume, stopped/negative rate, transition\\n";
}
'''
with tempfile.TemporaryDirectory(dir=root/'tests/model-animation') as d:
 p=Path(d);(p/'test.cpp').write_text(code)
 subprocess.run(['c++','-std=c++17','-fsanitize=undefined,float-divide-by-zero','-g',str(p/'test.cpp'),'-o',str(p/'test')],check=True)
 subprocess.run([str(p/'test')],check=True)
