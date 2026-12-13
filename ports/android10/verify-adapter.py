#!/usr/bin/env python3
"""Replay the Android 10 adapter on pinned file fixtures without editing AOSP."""
from pathlib import Path
import argparse,subprocess,shutil,tempfile,json,hashlib
ap=argparse.ArgumentParser()
ap.add_argument('--aosp',required=True)
args=ap.parse_args()
root=Path(args.aosp).resolve()
port=Path(__file__).resolve().parent
receipt=json.loads((port/'applied-plan.json').read_text())
with tempfile.TemporaryDirectory(prefix='android10-adapter-check-') as directory:
 tmp=Path(directory)
 fixture=tmp/'aosp';tool=tmp/'tool';tool.mkdir()
 for rel,info in receipt['files'].items():
  if info['base_sha256'] is None: continue
  project=next(p for p in receipt['base_heads'] if rel.startswith(p+'/'))
  name=rel[len(project)+1:];head=receipt['base_heads'][project]
  contents=subprocess.check_output(['git','-C',str(root/project),'show',head+':'+name])
  assert hashlib.sha256(contents).hexdigest()==info['base_sha256'],rel
  mode=subprocess.check_output(['git','-C',str(root/project),'ls-tree',head,name],text=True).split()[0]
  p=fixture/rel;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(contents);p.chmod(int(mode,8)&0o777)
 for rel in receipt['base_heads']:
  cwd=fixture/rel
  subprocess.run(['git','init','-q'],cwd=cwd,check=True)
  subprocess.run(['git','add','.'],cwd=cwd,check=True)
  subprocess.run(['git','-c','user.name=Codex','-c','user.email=codex@local','commit','-q','-m','adapter validation fixture'],cwd=cwd,check=True)
  subprocess.run(['git','apply','--check',str(port/'patches'/(rel.replace('/','-')+'.patch'))],cwd=cwd,check=True)
 for name in ['apply-hardening.py','init-droidspaces-hardened.c']:
  shutil.copyfile(port/name,tool/name)
 subprocess.run(['python3',str(tool/'apply-hardening.py'),'--aosp',str(fixture),'--apply'],stdout=subprocess.PIPE,check=True)
 mismatches=[name for name in receipt['files'] if (fixture/name).read_bytes()!=(root/name).read_bytes()]
 assert not mismatches,mismatches
 report={'passed':True,'files_compared':len(receipt['files']),'base_heads':receipt['base_heads'],
         'wrapper_sha256':hashlib.sha256((port/'init-droidspaces-hardened.c').read_bytes()).hexdigest(),
         'checks':['baseline bytes match receipt','incremental patches apply cleanly',
                   'adapter applies to clean pinned baseline','all generated source bytes match build tree']}
 (port/'adapter-validation.json').write_text(json.dumps(report,indent=2)+'\n')
 print(json.dumps(report,indent=2))
