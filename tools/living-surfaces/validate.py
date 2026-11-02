#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Isolated OpenGL research harness; does NOT launch or modify UZDoom.

Run from any directory: python -I /absolute/path/validate.py --output /output/path
Requires numpy, moderngl and an EGL-capable OpenGL driver.
"""
import argparse
import hashlib
import json
from pathlib import Path
import zipfile

import moderngl
import numpy as np

ROOT = Path(__file__).resolve().parent
VERTEX = '''#version 330 core
out vec2 uv;
void main() {
    vec2 p=vec2((gl_VertexID<<1)&2,gl_VertexID&2);
    uv=p; gl_Position=vec4(p*2.0-1.0,0.0,1.0);
}
'''
MODES = ('cracks', 'marble', 'spindle')


def source(mode):
    common = (ROOT/'shaders/common.glsl').read_text()
    return (ROOT/f'shaders/{mode}.frag').read_text().replace('// COMMON', common)


class Simulation:
    """Prototype ABI: square, periodic RGBA32F, nearest sampling, bounded seed batch.

    Two state targets only. Snapshot stores the current target, not the old one:
    every pass overwrites every texel, so the old target is disposable scratch.
    """
    def __init__(self, ctx, mode, size=256, rate=15):
        if mode not in MODES or not 128 <= size <= 512:
            raise ValueError('unknown mode or resolution outside [128,512]')
        if not np.isfinite(rate) or not 0 < rate <= 35:
            raise ValueError('rate must be finite, positive, and at most 35 Hz')
        self.ctx, self.mode, self.size, self.rate = ctx, mode, size, rate
        self.steps, self.pending, self.paused = 0, [], False
        self.last_visible = -100
        self.credit = 0.0
        self.params = (8.0, .09, 0.0, 0.0) if mode == 'cracks' else (.015, 0., 0., 0.)
        self.program = ctx.program(vertex_shader=VERTEX, fragment_shader=source(mode))
        self.vao = ctx.vertex_array(self.program, [])
        self.textures = [ctx.texture((size,size),4,dtype='f4') for _ in range(2)]
        self.fbos = [ctx.framebuffer(color_attachments=[t]) for t in self.textures]
        for t in self.textures:
            t.filter = (moderngl.NEAREST, moderngl.NEAREST)
            t.repeat_x = t.repeat_y = True
        self.front = 0
        initial = np.zeros((size,size,4),np.float32)
        initial[:,:,3] = 1
        if mode == 'marble':
            y,x = np.mgrid[:size,:size]/size
            initial[:,:,0] = .5+.35*np.sin(2*np.pi*(x*7+y*3))
            initial[:,:,1] = 1-initial[:,:,0]
        elif mode == 'spindle':
            initial[size//2-3:size//2+3,size//4-3:size//4+3,0] = .7
        for t in self.textures:
            t.write(initial.tobytes())

    def seed(self, u, v, radius, channel=0, amount=1):
        if not all(np.isfinite(x) for x in (u,v,radius,amount)):
            raise ValueError('nonfinite seed')
        if not 0 < radius <= .5 or channel not in (0,1) or not -1 <= amount <= 1:
            raise ValueError('invalid seed range')
        if len(self.pending) >= 32:
            return False  # explicit backpressure; never silently overwrite old seeds
        self.pending.append((u%1,v%1,radius,channel,amount))
        return True

    def step(self):
        p = self.program
        if 'previousState' in p: p['previousState'].value = 0
        if 'time' in p: p['time'].value = self.steps/self.rate
        if 'parameters' in p: p['parameters'].value = self.params
        p['seedCount'].value = len(self.pending)
        seeds, channels = np.zeros((32,4),np.float32), np.zeros(32,np.int32)
        for i,(u,v,r,c,a) in enumerate(self.pending):
            seeds[i] = (u,v,r,a)
            channels[i] = c
        p['seeds'].write(seeds.tobytes())
        p['seedChannels'].write(channels.tobytes())
        self.textures[self.front].use(0)
        self.fbos[1-self.front].use()
        self.ctx.viewport = (0,0,self.size,self.size)
        self.vao.render(mode=moderngl.TRIANGLES, vertices=3)
        self.front = 1-self.front
        self.steps += 1
        self.pending.clear()

    def advance(self, dt, frame, visible=False):
        if not np.isfinite(dt) or dt < 0:
            raise ValueError('invalid delta time')
        if visible: self.last_visible = frame
        if self.paused or (not self.pending and frame-self.last_visible > 2):
            self.credit = 0.0
            return 0
        # Drop hitch/hidden time; never issue a catch-up burst. Rendering may run
        # slower than rate, but never drives more than one pass per frame.
        self.credit = min(self.credit+dt,1/self.rate)
        if self.credit+1e-12 < 1/self.rate: return 0
        self.credit = 0.0
        self.step()
        return 1

    def read(self):
        return np.frombuffer(self.textures[self.front].read(),np.float32).reshape(self.size,self.size,4).copy()

    def save(self, path):
        state = self.read()
        meta = dict(version=1, mode=self.mode, size=self.size, rate=self.rate,
                    steps=self.steps, params=self.params, paused=self.paused,
                    pending=self.pending, credit=self.credit,
                    shader=hashlib.sha256(source(self.mode).encode()).hexdigest(),
                    checksum=hashlib.sha256(state.tobytes()).hexdigest())
        np.savez_compressed(path, state=state, metadata=json.dumps(meta))

    @classmethod
    def load(cls, ctx, path):
        with np.load(path,allow_pickle=False) as archive:
            meta = json.loads(str(archive['metadata']))
            state = archive['state']
        if meta['version'] != 1: raise ValueError('snapshot version')
        sim = cls(ctx,meta['mode'],meta['size'],meta['rate'])
        if (state.dtype != np.float32 or state.shape != (sim.size,sim.size,4)
                or not np.isfinite(state).all()
                or hashlib.sha256(state.tobytes()).hexdigest() != meta['checksum']
                or hashlib.sha256(source(sim.mode).encode()).hexdigest() != meta['shader']):
            sim.close()
            raise ValueError('snapshot state or shader mismatch')
        for tex in sim.textures: tex.write(state.tobytes())
        sim.steps,sim.params,sim.paused = meta['steps'],meta['params'],meta['paused']
        sim.pending,sim.credit = meta['pending'],meta['credit']
        return sim

    def close(self):
        for obj in (*self.fbos,*self.textures,self.vao,self.program): obj.release()


def display(ctx, sim, program, vao, target, fbo):
    program['mode'].value = MODES.index(sim.mode)
    program['state'].value = 0
    sim.textures[sim.front].use(0)
    fbo.use()
    ctx.viewport = (0,0,sim.size,sim.size)
    vao.render(mode=moderngl.TRIANGLES,vertices=3)
    return np.frombuffer(target.read(),np.float32).reshape(sim.size,sim.size,4).copy()


def require(condition, message):
    if not condition: raise AssertionError(message)


def validate(ctx, mode, size, out):
    sim = Simulation(ctx,mode,size)
    initial = sim.read()
    control = Simulation(ctx,mode,size)
    program = ctx.program(vertex_shader=VERTEX,fragment_shader=(ROOT/'shaders/display.frag').read_text())
    vao = ctx.vertex_array(program,[])
    target = ctx.texture((size,size),4,dtype='f4')
    fbo = ctx.framebuffer(color_attachments=[target])
    old_display = display(ctx,sim,program,vao,target,fbo)
    require(sim.advance(10,0)==0,'hidden state should not update')
    sim.seed(.35,.5,.08, 1 if mode=='spindle' else 0,1)
    sim.paused = True
    require(sim.advance(1,1)==0 and len(sim.pending)==1,'pause must preserve seeds')
    sim.paused = False
    require(sim.advance(1/1000,2)==0,'pending seed must respect fixed rate')
    require(sim.advance(1/15,3)==1,'pending seed must wake hidden state')
    max_delta, max_mean_delta = 0.,0.
    midpoint = None
    for i in range(150):
        if mode=='marble' and i%5==0: sim.seed(.35+i*.001,.5,.08,0,.8)
        sim.step()
        control.step()
        state = sim.read()
        require(np.isfinite(state).all(),'nonfinite state')
        require(np.min(state)>=0 and np.max(state)<=1.00001,'state out of range')
        if mode=='cracks':
            require(np.all(state[:,:,0]>=initial[:,:,0]),'damage healed')
        current = display(ctx,sim,program,vao,target,fbo)
        luma = np.array([.2126,.7152,.0722])
        delta = np.abs((current[:,:,:3]-old_display[:,:,:3])@luma)
        max_delta = max(max_delta,float(delta.max()))
        max_mean_delta = max(max_mean_delta,float(delta.mean()))
        old_display = current
        if i==74: midpoint=state.copy()
    seed_difference=float(np.max(np.abs(state[:,:,0]-control.read()[:,:,0])))
    require(seed_difference>1e-4,'seed effect indistinguishable from unseeded evolution')
    if mode=='cracks':
        require(np.max(control.read()[:,:,0])==0,'unseeded cracks grew')
    control.close()
    require(np.max(np.abs(state-initial))>1e-4,'state did not evolve')
    if mode=='cracks':
        require(np.array_equal(midpoint[:,:,0],state[:,:,0]),'cracks failed to settle')
        require(np.max(state[:,:,1])==0,'crack front failed to expire')
    require(max_delta<.1 and max_mean_delta<.1,'display luminance step exceeds limit')
    # Preserve a queued event, custom parameters, pause and fractional clock.
    sim.seed(.6,.6,.04,0,.7)
    sim.paused=True
    sim.credit=.013
    snap=out/f'{mode}-{size}-state.npz'
    sim.save(snap)
    restored=Simulation.load(ctx,snap)
    require(np.array_equal(sim.read(),restored.read()),'snapshot differs')
    require(restored.paused and restored.pending==[list(x) for x in sim.pending]
            and restored.params==list(sim.params) and restored.credit==sim.credit,
            'snapshot lost controls')
    sim.paused=restored.paused=False
    for _ in range(12): sim.step(); restored.step()
    require(np.array_equal(sim.read(),restored.read()),'restored continuation differs')
    # Reject corrupt state without accepting a plausible-looking image.
    with np.load(snap,allow_pickle=False) as archive:
        damaged=archive['state'].copy(); metadata=str(archive['metadata'])
    damaged[0,0,0]+=.01
    corrupt=out/f'{mode}-{size}-corrupt.npz'
    np.savez_compressed(corrupt,state=damaged,metadata=metadata)
    try:
        bad=Simulation.load(ctx,corrupt)
    except ValueError: pass
    else:
        bad.close()
        raise AssertionError('corrupt snapshot accepted')
    # Warm up, then elapsed GPU queries (excludes CPU submissions/readback).
    for _ in range(20): sim.step()
    costs=[]
    for _ in range(100):
        with ctx.query(time=True) as query: sim.step()
        costs.append(query.elapsed/1e6)
    seeded_costs=[]
    for _ in range(100):
        for i in range(32):
            sim.seed((i%8+.5)/8,(i//8+.5)/4,.04,0,.5)
        with ctx.query(time=True) as query: sim.step()
        seeded_costs.append(query.elapsed/1e6)
    display_costs=[]
    for _ in range(100):
        with ctx.query(time=True) as query:
            sim.textures[sim.front].use(0); fbo.use()
            vao.render(mode=moderngl.TRIANGLES,vertices=3)
        display_costs.append(query.elapsed/1e6)
    rgb=np.clip(old_display[::-1,:,:3]*255,0,255).astype(np.uint8)
    (out/f'{mode}-{size}.ppm').write_bytes(f'P6\n{size} {size}\n255\n'.encode()+rgb.tobytes())
    result=dict(mode=mode,size=size,steps=sim.steps,
                snapshot_exact=True,continuation_exact=True,corrupt_rejected=True,
                seeded_vs_control_max_difference=seed_difference,
                max_pixel_luma_step=max_delta,max_mean_luma_step=max_mean_delta,
                gpu_step_ms_median=float(np.median(costs)),gpu_step_ms_p95=float(np.percentile(costs,95)),
                gpu_32seed_step_ms_median=float(np.median(seeded_costs)),
                gpu_display_ms_median=float(np.median(display_costs)),
                state_pair_bytes=2*size*size*4*4)
    restored.close(); sim.close()
    for obj in (fbo,target,vao,program): obj.release()
    return result


def scheduler_checks(ctx):
    sim=Simulation(ctx,'cracks',128,35)
    count=sum(sim.advance(1/140,frame,True) for frame in range(140))
    require(count==35,'35 Hz cap or accumulation failed')
    before=sim.steps
    require(sim.advance(100,141,True)==1 and sim.steps==before+1,'hitch burst')
    for _ in range(32): require(sim.seed(.5,.5,.04),'queue rejected early')
    require(not sim.seed(.5,.5,.04),'queue did not apply backpressure')
    for args in ((float('nan'),.5,.1),(.5,.5,0)):
        try: sim.seed(*args)
        except ValueError: pass
        else: raise AssertionError('invalid seed accepted')
    sim.close()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    ctx=moderngl.create_standalone_context(require=330,backend='egl')
    scheduler_checks(ctx)
    results=[validate(ctx,mode,size,args.output) for size in (256,512) for mode in MODES]
    report=dict(renderer=ctx.info['GL_RENDERER'],version=ctx.info['GL_VERSION'],
                status='isolated GPU prototype only; no engine/map/savegame verification',
                scheduler_checks=True,results=results)
    (args.output/'results.json').write_text(json.dumps(report,indent=2)+'\n')
    # Asset kit only: intentionally no GLDEFS, map or unsupported engine syntax.
    with zipfile.ZipFile(args.output/'experimental-shaders.pk3','w',zipfile.ZIP_DEFLATED) as archive:
        for path in sorted((ROOT/'shaders').iterdir()):
            archive.write(path,'shaders/living-surfaces/'+path.name)
        for name in ('README.md','NOTICE.md','COPYING'):
            archive.write(ROOT/name,'living-surfaces/'+name)
    print(json.dumps(report,indent=2))
    ctx.release()


if __name__=='__main__': main()
