"""Independent live UDP fixture for the single-file monitor, including forwarding."""
import importlib.util
import json
import pathlib
import socket
import struct
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('monitor', ROOT/'tools/nr_osc_monitor.py')
monitor = importlib.util.module_from_spec(spec)
spec.loader.exec_module(monitor)

def pad(s):
    b = s.encode()+b'\0'
    return b+b'\0'*(-len(b)%4)

def packet(a, tags, args):
    return pad(a)+pad(','+tags)+b''.join(pad(v) if t=='s' else struct.pack('>'+t,v) for t,v in zip(tags,args))

assert monitor.decode(b'garbage') is None
assert monitor.decode(pad('/x')+pad(',f')+bytes.fromhex('7fc00000')) is None
with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as engine, socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as forwarded:
    engine.bind(('127.0.0.1',0));forwarded.bind(('127.0.0.1',0));engine.settimeout(2);forwarded.settimeout(2)
    proc = subprocess.Popen([sys.executable,str(ROOT/'tools/nr_osc_monitor.py'),'--port',str(engine.getsockname()[1]),'--forward-port',str(forwarded.getsockname()[1]),'--duration','1','--events','63'],stdout=subprocess.PIPE,text=True)
    seen=[];sent=[];deadline=time.monotonic()+2
    while proc.poll() is None and time.monotonic()<deadline:
        data,peer=engine.recvfrom(2048);m=monitor.decode(data);assert m;seen.append(m[0])
        if m[0]=='/nr/hello':
            reply=packet('/nr/hello_ack','iis',[2,123,'UZDoom 5.0.3']);engine.sendto(reply,peer);sent.append(reply)
            reply=packet('/nr/game/kill','si',['DoomImp',7]);engine.sendto(reply,peer);sent.append(reply)
        if m[0]=='/nr/status':
            reply=packet('/nr/status','iiiiiiiff',[10,0,0,0,0,20,15,123.25,90.]);engine.sendto(reply,peer);sent.append(reply)
        if m[0]=='/nr/unsubscribe':break
    out=proc.communicate(timeout=3)[0];assert proc.returncode==0
    rows=[json.loads(x) for x in out.splitlines()]
    assert any(x.get('clock',{}).get('beat')==123.25 for x in rows)
    assert any(x.get('address')=='/nr/game/kill' and x['args']==['DoomImp',7] for x in rows)
    assert all(name in seen for name in ['/nr/hello','/nr/subscribe','/nr/cvar/nr_osc_events','/nr/status','/nr/unsubscribe'])
    assert [forwarded.recvfrom(2048)[0] for _ in sent]==sent
print('Monitor: real ephemeral UDP handshake, live clock/event JSON, byte-exact forwarding, clean unsubscribe PASS')
