#!/usr/bin/env python3
"""Canonical stdlib OSC client. One ephemeral socket sends and receives.
Example: python3 client.py --port PORT /nr/hello
         python3 client.py --port PORT /nr/clock/tempo f:120
"""
import argparse,math,socket,struct,time,json

def string(s):
    b=s.encode('ascii')+b'\0'
    return b+b'\0'*(-len(b)%4)
def encode(address,*args):
    return string(address)+string(','+''.join(t for t,v in args))+b''.join(string(v) if t=='s' else struct.pack('>'+t,v) for t,v in args)
def decode(b):
    def text(p):
        z=b.index(0,p);s=b[p:z].decode('ascii');end=p+((z-p+4)//4)*4
        if end>len(b) or any(b[z:end]):raise ValueError('padding')
        return s,end
    try:
        a,p=text(0);tags,p=text(p)
        if not a.startswith('/') or not tags.startswith(','):return None
        args=[]
        for t in tags[1:]:
            if t=='s':v,p=text(p)
            elif t in 'if':v=struct.unpack_from('>'+t,b,p)[0];p+=4
            else:return None
            args.append(v)
        return (a,tags[1:],args) if p==len(b) else None
    except (ValueError,UnicodeError,struct.error):return None
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--port',required=True,type=int);p.add_argument('--seconds',type=float,default=2);p.add_argument('address');p.add_argument('args',nargs='*');a=p.parse_args()
    args=[]
    for token in a.args:
        t,v=token.split(':',1);args.append((t,{'i':int,'f':float,'s':str}[t](v)))
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as s:
        s.bind(('127.0.0.1',0));s.settimeout(.1);s.sendto(encode(a.address,*args),('127.0.0.1',a.port));end=time.monotonic()+a.seconds
        while time.monotonic()<end:
            try:b,_=s.recvfrom(65535)
            except socket.timeout:continue
            print(json.dumps({'time':time.monotonic(),'message':decode(b),'hex':b.hex()}),flush=True)
