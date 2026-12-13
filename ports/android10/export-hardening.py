#!/usr/bin/env python3
from pathlib import Path
import xml.etree.ElementTree as ET
import subprocess,json,hashlib,shutil,sys
tools=Path('/home/ubuntu/android-lab/arm64/aosp10-tools')
task=tools.parent/'aosp10-privilege'
tree=tools.parent/'aosp10-r47'
port=tools/'references/redroid-droidspaces/ports/android10'
out=Path(sys.argv[1]); out.mkdir(parents=True,exist_ok=True)
def projects(file):
 return {p.get('path',p.get('name')):p.get('revision') for p in ET.parse(file).getroot().findall('project')}
baseline=projects(tools/'manifest-synced.xml')
built=projects(task/'manifest-hardened.xml')
changes=[]
extra=json.loads((port/'applied-plan.json').read_text())
for rel,rev in built.items():
 old=baseline.get(rel)
 if not old or (old==rev and rel not in extra['base_heads']): continue
 repo=tree/rel
 patch=subprocess.check_output(['git','-C',str(repo),'diff','--binary',old])
 for name,info in extra['files'].items():
  if info['base_sha256'] is not None or not name.startswith(rel+'/'): continue
  name=name[len(rel)+1:]
  tracked=subprocess.run(['git','-C',str(repo),'ls-files','--error-unmatch',name],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
  if tracked.returncode:
   result=subprocess.run(['git','diff','--no-index','--binary','--','/dev/null',name],cwd=repo,stdout=subprocess.PIPE)
   if result.returncode!=1: raise RuntimeError('untracked diff failed: '+name)
   patch+=result.stdout
 if not patch: continue
 p=out/(rel.replace('/','__')+'.patch'); p.write_bytes(patch)
 changes.append({'project':rel,'base':old,'committed_head':rev,
                 'contains_uncommitted_build_changes':rel in extra['base_heads'],
                 'patch':p.name,'sha256':hashlib.sha256(patch).hexdigest()})
# Record exact final source bytes, including any reviewed post-adapter adjustment.
for name,info in extra['files'].items():
 info['final_sha256']=hashlib.sha256((tree/name).read_bytes()).hexdigest()
(out/'source-changes.json').write_text(json.dumps(changes,indent=2)+'\n')
(out/'hardening-source-files.json').write_text(json.dumps(extra,indent=2)+'\n')
for p in [tools/'manifest-synced.xml',task/'manifest-hardened.xml',
          task/'build-hardened.sh',task/'finish-hardened.sh',task/'pack-hardened.sh',
          task/'export-hardening.py']:
 shutil.copyfile(p,out/p.name)
shutil.copytree(port,out/'port',ignore=shutil.ignore_patterns('__pycache__'),dirs_exist_ok=True)
shutil.copyfile(tree/'.repo/local_manifests/container-only.xml',out/'container-only.xml')
print('Exported full-source deltas for',len(changes),'projects')
