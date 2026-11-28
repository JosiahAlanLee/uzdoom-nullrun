"""Inspect link counts before writing; replace only via private staged files."""
from pathlib import Path
import os,tempfile,hashlib,shutil,json
AUDIT=[]
def fingerprint(p):
 p=Path(p)
 if not p.exists():return None
 s=p.stat();return dict(path=str(p),dev=s.st_dev,inode=s.st_ino,links=s.st_nlink,size=s.st_size,mtime_ns=s.st_mtime_ns)
def digest(p):
 with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def atomic_copy(source,dest):
 source=Path(source);dest=Path(dest);dest.parent.mkdir(parents=True,exist_ok=True)
 before=fingerprint(dest);source_before=fingerprint(source);wanted=digest(source)
 fd,name=tempfile.mkstemp(prefix='.'+dest.name+'.staged-',dir=dest.parent);tmp=Path(name)
 try:
  assert os.fstat(fd).st_nlink==1
  with os.fdopen(fd,'wb') as out,source.open('rb') as inp:
   shutil.copyfileobj(inp,out,1024*1024);out.flush();os.fsync(out.fileno())
  assert fingerprint(source)==source_before,'source changed during copy'
  assert digest(tmp)==wanted==digest(source)
  shutil.copymode(source,tmp)
  os.replace(tmp,dest)
  directory=os.open(dest.parent,os.O_DIRECTORY)
  try:os.fsync(directory)
  finally:os.close(directory)
  assert dest.stat().st_nlink==1 and digest(dest)==wanted
  AUDIT.append(dict(operation='staged-copy-and-rename',source=source_before,before=before,after=fingerprint(dest),sha256=wanted))
 finally:
  if tmp.exists():tmp.unlink()
def atomic_text(dest,text):
 dest=Path(dest);dest.parent.mkdir(parents=True,exist_ok=True);before=fingerprint(dest)
 fd,name=tempfile.mkstemp(prefix='.'+dest.name+'.staged-',dir=dest.parent);tmp=Path(name)
 try:
  assert os.fstat(fd).st_nlink==1
  with os.fdopen(fd,'w') as out:out.write(text);out.flush();os.fsync(out.fileno())
  os.replace(tmp,dest);AUDIT.append(dict(operation='staged-text-and-rename',before=before,after=fingerprint(dest)))
 finally:
  if tmp.exists():tmp.unlink()
