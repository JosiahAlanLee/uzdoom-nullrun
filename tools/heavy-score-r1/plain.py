"""Standalone launchers: passive SDL input/capture, no extra game package/ini.

The optional preload observes swaps and injects ordinary SDL keyboard/window
close events. No game clock override, cheats, observer actor or fixture loads.
Audio is private OpenAL wave output; all physical endpoints are blocked.
"""
from pathlib import Path
import fcntl, hashlib, json, mmap, os, resource, shutil, signal, struct, subprocess, sys, time
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
import numpy as np
from PIL import Image
out=Path(sys.argv[1]);trial=out/'trial';wanted=sys.argv[2:] or ['fork','stock'];results=[r for r in json.loads((out/('LONG-AUDIO.json' if os.environ.get('HEAVY_LONG') else 'PLAIN-AUDIO.json')).read_text()) if r['runtime'] not in wanted] if (out/('LONG-AUDIO.json' if os.environ.get('HEAVY_LONG') else 'PLAIN-AUDIO.json')).exists() else []
for runtime,launcher in [('fork','run-fork.sh'),('stock','run.sh')]:
 if runtime not in wanted:continue
 dest=out/'evidence'/(('long-' if os.environ.get('HEAVY_LONG') else 'plain-')+runtime);dest.mkdir(parents=True,exist_ok=True)
 home=dest/'home';home.mkdir(exist_ok=True);wav=dest/'native.wav';frame=dest/'frame';frame.unlink(missing_ok=True)
 conf=home/'.alsoftrc';conf.write_text('[general]\ndrivers=wave\nfrequency=48000\n[wave]\nfile='+str(wav)+'\n')
 name='arms-r4-plain-'+runtime+'-'+str(time.time_ns());game_log=trial/('log-'+name+'.txt')
 env=dict(os.environ,HOME=str(home),SDL_VIDEODRIVER='offscreen',ALSOFT_DRIVERS='wave',ALSOFT_CONF=str(conf),PULSE_SERVER='unix:/nonexistent',ALSA_CONFIG_PATH='/nonexistent',NR_X='61',NULLRUN_FRAME=str(frame),LD_PRELOAD='/home/echevarian/dev/shared/codex/nullrun-cistern-v9-2-20261103/capture-next.so',__GL_SHADER_DISK_CACHE='1',__GL_SHADER_DISK_CACHE_PATH=str(out/'graphics-cache'))
 for key in ['C71_TIC_LOCK','C71_FAST_SAMPLE','C71_LOGFILE']:env.pop(key,None)
 with open('/home/echevarian/dev/shared/GPU-HEAVY.lock','a') as lock:
  while True:
   while Path('/home/echevarian/dev/shared/PLAYTEST-IN-PROGRESS').exists():time.sleep(60)
   fcntl.flock(lock,fcntl.LOCK_EX)
   if not Path('/home/echevarian/dev/shared/PLAYTEST-IN-PROGRESS').exists():break
   fcntl.flock(lock,fcntl.LOCK_UN)
  env['OSC_GPU_LOCK_FD']=str(lock.fileno())
  command=[str(trial/launcher),'-stdout','-window','+vid_vsync','false','+i_pauseinbackground','false','+cl_capfps','false','+vid_maxfps','60','+logfile',name]
  with (dest/'engine.log').open('w') as log:
   p=subprocess.Popen(command,cwd=trial,env=env,pass_fds=(lock.fileno(),),stdin=subprocess.PIPE,start_new_session=True,stdout=log,stderr=log)
   result=dict(runtime=runtime,launcher=launcher,command=command,no_gameplay_helper=True,extra_config=False,extra_game_package=False,passive_sdl_instrumentation=True,game_clock_override=False,native_fallback=True,weapon_overlay_sha256=hashlib.file_digest((trial/'magmace-lit.pk3').open('rb'),'sha256').hexdigest())
   try:
    deadline=time.monotonic()+240
    while 'DQ_RENDER_READY' not in (dest/'engine.log').read_text(errors='replace'):
     if p.poll() is not None or time.monotonic()>deadline:raise RuntimeError('No rendered scene: '+runtime)
     time.sleep(.2)
    deadline=time.monotonic()+90
    while not frame.exists():
     if p.poll() is not None or time.monotonic()>deadline:raise RuntimeError('No native swap: '+runtime)
     time.sleep(.1)
    time.sleep(2)
    def send(text):p.stdin.write((text+'\n').encode());p.stdin.flush()
    send('KEY 1 1073742048');time.sleep(.3);send('KEY 0 1073742048')
    send('KEY 1 119');time.sleep(1);send('KEY 0 119');time.sleep(float(os.environ.get('HEAVY_HOLD_SECONDS','5')) if runtime=='fork' else 5)
    result.update(alive=p.poll() is None,limits=(Path('/proc')/str(p.pid)/'limits').read_text())
    with frame.open('r+b') as f:
     mem=mmap.mmap(f.fileno(),0);w,h=struct.unpack_from('<II',mem,4)
     for attempt in range(1000):
      before=struct.unpack_from('<Q',mem,32)[0]
      if before&1:time.sleep(.001);continue
      pixels=bytes(mem[64:64+w*h*4])
      if before==struct.unpack_from('<Q',mem,32)[0]:break
     Image.frombytes('RGBA',(w,h),pixels).transpose(Image.Transpose.FLIP_TOP_BOTTOM).save(dest/'plain-player-view.png');mem.close()
    if runtime=='fork':
     send('KEY 1 96');time.sleep(.1);send('KEY 0 96');send('TEXT nr_heavy_stats');send('KEY 1 13');time.sleep(.1);send('KEY 0 13');time.sleep(.2)
    send('QUIT')
    try:p.wait(timeout=15);result['exit_method']='SDL window close'
    except subprocess.TimeoutExpired:result['exit_method']='signal fallback'
   finally:
    if p.poll() is None:
     os.killpg(p.pid,signal.SIGTERM)
     try:p.wait(timeout=5)
     except subprocess.TimeoutExpired:os.killpg(p.pid,signal.SIGKILL);p.wait(timeout=5)
  result['exit_code']=p.returncode
 shutil.copyfile(game_log,dest/'game.log');game_log.unlink()
 text=(dest/'engine.log').read_text(errors='replace')+(dest/'game.log').read_text(errors='replace')
 raw=subprocess.check_output(['ffmpeg','-v','error','-i',str(wav),'-ac','1','-ar','48000','-f','f32le','pipe:1']);samples=np.frombuffer(raw,dtype='<f4')
 result.update(audio_seconds=len(samples)/48000,audio_rms=float(np.sqrt(np.mean(samples**2))),wave_writer='Opened device Wave File Writer' in text,score_lines=[line for line in text.splitlines() if 'NRSCORE' in line or 'NR_HEAVY_' in line][-5:],shots=text.count('LOOP SHOT'),tails=text.count('DEMO_GUN_TAIL'),current_score=('NR_HEAVY_START ok=1' in text if runtime=='fork' else 'file=music/field61-' in text),heavy_stats=[line for line in text.splitlines() if 'NR_HEAVY_STATS' in line],heavy_started=text.count('NR_HEAVY_START ok=1'),script_error=any(x in text for x in ['Script error','VM execution aborted']))
 results.append(result);(out/('LONG-AUDIO.json' if os.environ.get('HEAVY_LONG') else 'PLAIN-AUDIO.json')).write_text(json.dumps(results,indent=2));print(runtime,result,flush=True)
 assert result['wave_writer'] and result['audio_rms']>.0001 and result['current_score'] and result['shots']>0 and not result['script_error']
