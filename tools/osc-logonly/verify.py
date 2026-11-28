from pathlib import Path
import subprocess,os,json,re,hashlib
O=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104/demo-v1-7-rc2');T=O/'trial';B=O.parent/'demo-v1-7-rc1/trial'
a=subprocess.check_output(['git','show','c56b77d:src/nr_bus.cpp'],text=True);b=(O/'engine-src/src/nr_bus.cpp').read_text();assert b.count('Printf(nr_osc_debug ? PRINT_HIGH : PRINT_LOG,')==7
assert b.replace('#include "c_console.h"\n','').replace('Printf(nr_osc_debug ? PRINT_HIGH : PRINT_LOG,','Printf(')==a
assert Path('src/nr_bus.cpp').read_text()==b
assert 'CVAR(Bool,nr_osc_debug,false,CVAR_ARCHIVE)' in a
for p in B.glob('*.pk3'):assert os.path.samefile(p,T/p.name),p
assert all(os.path.samefile(p,T/p.relative_to(B)) for p in (B/'bank').rglob('*') if p.is_file())
for folder in ['fork-runtime','runtime-binary','stock-lib']:
 for p in (B/folder).rglob('*'):
  if not p.is_file() or (folder=='fork-runtime' and p.name=='uzdoom'):continue
  assert os.path.samefile(p,T/p.relative_to(B)),p
for n in ['fork.ini','player.ini','load-order.json']:assert (B/n).read_bytes()==(T/n).read_bytes()
for p in B.glob('*.sh'):assert (T/p.name).read_text().replace(str(O),str(B.parent))==p.read_text(),p
installed=json.loads((O/'INSTALL.json').read_text());assert hashlib.file_digest((T/'fork-runtime/uzdoom').open('rb'),'sha256').hexdigest()==installed['candidate_sha256']
(O/'PRESERVATION.json').write_text(json.dumps(dict(engine_base='c56b77d',warning_sites=7,message_counter_protocol_throttle_code_exact=True,existing_debug_default=0,only_runtime_file_changed='fork-runtime/uzdoom',all_runtime_resources_libraries_unchanged=True,game_packages_bank_hardlinked=True,configs_load_lists_unchanged=True,launchers_path_rebase_only=True,features_absent=[]),indent=2));print('PASS seven severity-only print changes; counters/strings/protocol exact; only runtime binary replaced')
