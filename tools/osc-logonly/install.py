from pathlib import Path
import subprocess,re,os,json,hashlib,resource
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
O=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104/demo-v1-7-rc2');T=O/'trial';B=O/'engine/build/uzdoom';p=T/'fork-runtime/uzdoom'
b=B.read_bytes();dynamic=subprocess.check_output(['readelf','-d',str(B)],text=True);old=re.search(r'Library (?:rpath|runpath): \[(.*?)\]',dynamic)[1].encode()+b'\0';new=b'$ORIGIN/lib\0';assert len(new)<=len(old) and b.count(old)==1;b=b.replace(old,new+b'\0'*(len(old)-len(new)))
q=O/'candidate-binary.stage';q.write_bytes(b);q.chmod(0o755);os.replace(q,O/'candidate-binary')
if not (O/'baseline-binary').exists():os.link(p,O/'baseline-binary')
links=p.stat().st_nlink;q=p.with_name(p.name+'.stage');q.write_bytes(b);q.chmod(0o755);os.replace(q,p)
base=subprocess.check_output(['readelf','-d',str(O/'baseline-binary')],text=True);needs=lambda s:re.findall(r'Shared library: \[(.*?)\]',s);assert needs(base)==needs(dynamic),(needs(base),needs(dynamic))
(O/'INSTALL.json').write_text(json.dumps(dict(baseline_commit='c56b77d',source_patch='OSC-LOG.patch',only_runtime_file_changed='fork-runtime/uzdoom',previous_links=links,rpath='$ORIGIN/lib',needed_libraries_unchanged=needs(dynamic),candidate_sha256=hashlib.sha256(b).hexdigest(),baseline_sha256=hashlib.sha256((O/'baseline-binary').read_bytes()).hexdigest()),indent=2));print('Installed only binary; unchanged NEEDED libs; RPATH $ORIGIN/lib')
