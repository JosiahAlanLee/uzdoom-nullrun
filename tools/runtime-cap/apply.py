"""Set only the game limit; usage: apply.py ARTIFACT_ROOT [...]."""
from pathlib import Path
import os,sys,tempfile,stat

def replace(path,text):
    before=path.stat()  # Inspect nlink before every replacement, including hardlinked files.
    fd,name=tempfile.mkstemp(prefix='.'+path.name+'.stage-',dir=path.parent)
    try:
        assert os.fstat(fd).st_nlink==1
        with os.fdopen(fd,'w') as out:
            out.write(text);out.flush();os.fsync(out.fileno())
        os.chmod(name,stat.S_IMODE(before.st_mode));os.replace(name,path)
        print(path,'previous links',before.st_nlink,'engine cap 12 GiB')
    finally:
        if os.path.exists(name):os.unlink(name)

for arg in sys.argv[1:]:
    root=Path(arg);path=root/'live/chain.py';text=path.read_text()
    desired='preexec_fn=(lambda:resource.setrlimit(resource.RLIMIT_AS,(12*1024**3,12*1024**3))) if name=="game" else None,'
    prior='preexec_fn=(lambda:resource.setrlimit(resource.RLIMIT_AS,(resource.RLIM_INFINITY,resource.RLIM_INFINITY))) if name=="game" else None,'
    if desired not in text:
        if prior in text:text=text.replace(prior,desired)
        elif 'preexec_fn=' not in text:text=text.replace('subprocess.Popen(cmd,cwd=', 'subprocess.Popen(cmd,'+desired+'cwd=')
        else:raise RuntimeError('Unexpected spawn limit in '+str(path))
        assert desired in text
        replace(path,text)
    for name in ['run.sh','run-fork.sh']:
        path=root/'trial'/name;text=path.read_text()
        if 'ulimit -v 12582912' not in text:
            text=text.replace('exec stdbuf -oL -eL ./','# Engine only: explicit 12 GiB address-space cap; Python helpers stay at 8 GiB.\nulimit -v 12582912\nexec stdbuf -oL -eL ./')
            assert 'ulimit -v 12582912' in text
            replace(path,text)

    # Existing artifact diagnostics must not reintroduce an unlimited engine spawn.
    for name in ['native.py','quick.py','verify_models.py','audio-plain.py','tests/mobs/capture_run.py']:
        path=root/name
        if path.exists():
            text=path.read_text();updated=text.replace('(resource.RLIM_INFINITY,resource.RLIM_INFINITY)','(12*1024**3,12*1024**3)')
            if updated!=text:replace(path,updated)
    path=root/'script_check.py'
    if path.exists():
        text=path.read_text()
        if 'r=subprocess.run(cmd,cwd=root,env=env,' in text:
            replace(path,text.replace('r=subprocess.run(cmd,cwd=root,env=env,','r=subprocess.run(cmd,preexec_fn=lambda:resource.setrlimit(resource.RLIMIT_AS,(12*1024**3,12*1024**3)),cwd=root,env=env,'))
