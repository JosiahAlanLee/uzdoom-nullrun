from pathlib import Path
import resource,json
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
import numpy as np
from scipy.io import wavfile
from scipy.signal import stft
O=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104/heavy-score-r1');sr,pd=wavfile.read(O/'pd-reference/reference.wav');pd=pd.astype(np.float32)/32768;hv=np.fromfile(O/'heavy60.f32',dtype=np.float32).reshape(-1,2);assert sr==48000 and len(pd)>=60*sr and len(hv)==60*sr
rows=[]
for at in range(0,60,10):
 vals=[]
 for a in [pd,hv]:
  x=a[at*sr:(at+10)*sr].mean(axis=1);rms=float(np.sqrt(np.mean(x*x)));f,t,s=stft(x,sr,nperseg=4096,noverlap=2048,boundary=None);mag=np.abs(s).mean(axis=1);centroid=float((f*mag).sum()/mag.sum());vals.append(dict(rms=rms,centroid=centroid))
 delta=20*np.log10(vals[1]['rms']/vals[0]['rms']);c=abs(vals[1]['centroid']/vals[0]['centroid']-1);rows.append(dict(start=at,pd=vals[0],heavy=vals[1],rms_delta_db=float(delta),centroid_error_fraction=c,pass_=abs(delta)<=1 and c<=.1))
cent=[]
for a in [pd[:60*sr],hv]:
 f,t,z=stft(a.mean(axis=1),sr,nperseg=4096,noverlap=2048,boundary=None);mag=np.abs(z).mean(axis=1);cent.append(float((f*mag).sum()/mag.sum()))
ce=abs(cent[1]/cent[0]-1)
r=dict(pass_=all(abs(x['rms_delta_db'])<=1 for x in rows) and ce<=.1,centroid_60s=dict(pd=cent[0],heavy=cent[1],error_fraction=ce),strict_centroid_every10s_pass=all(x['pass_'] for x in rows),rows=rows,metric='mono RMS and mean-magnitude 4096-point Hann STFT centroid over the60s render; per10s centroid diagnostics also retained, no gain normalization');(O/'COMPARISON.json').write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
