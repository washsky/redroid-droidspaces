#!/usr/bin/env bash
set -euo pipefail
mount --make-rprivate /
tools=/home/ubuntu/android-lab/arm64/aosp10-tools
tree=/home/ubuntu/android-lab/arm64/aosp10-r47
task=/home/ubuntu/android-lab/arm64/aosp10-privilege
product=$tree/out/target/product/redroid_arm64
out=$tools/artifacts-hardening
work=$(mktemp -d "$task/pack.XXXXXX")
mkdir -p "$out" "$work/system" "$work/vendor" "$work/rootfs"
trap 'umount "$work/rootfs" 2>/dev/null || true; umount "$work/vendor" 2>/dev/null || true; umount "$work/system" 2>/dev/null || true' EXIT
for part in system vendor; do
 input="$product/$part.img"
 test -s "$input"
 magic=$(od -An -tx4 -N4 "$input" | tr -d ' ')
 if [ "$magic" = ed26ff3a ]; then
  "$tree/out/host/linux-x86/bin/simg2img" "$input" "$work/$part.raw.img"
  input="$work/$part.raw.img"
 fi
 mount -o loop,ro,noload "$input" "$work/$part"
done
test -d "$work/system/system"
img="$out/redroid10-arm64-droidspaces-hardened-candidate.img"
test ! -e "$img"
truncate -s 6G "$img"
mkfs.ext4 -F -L R10HARD "$img"
mount -o loop "$img" "$work/rootfs"
rsync -aHAX --numeric-ids --exclude=/vendor --exclude=/lost+found "$work/system/" "$work/rootfs/"
mkdir -p "$work/rootfs/vendor"
rsync -aHAX --numeric-ids --exclude=/lost+found "$work/vendor/" "$work/rootfs/vendor/"
install -m 0755 "$product/system/bin/init.droidspaces" "$work/rootfs/init.droidspaces"
install -m 0755 "$product/system/bin/init.droidspaces" "$work/rootfs/system/bin/init.droidspaces"
cmp -s "$work/rootfs/init.droidspaces" "$work/rootfs/system/bin/init.droidspaces"
touch "$work/rootfs/system/etc/droidspaces-property-label-relax"
printf 'R10CT1\n' > "$work/rootfs/system/etc/droidspaces-container"
chmod 0644 "$work/rootfs/system/etc/droidspaces-container"
python3 - "$work/rootfs" <<'PY'
import os,sys
r=sys.argv[1]
for source,dest in [('system/bin/init','init.droidspaces'),
 ('system/bin/init','system/bin/init.droidspaces'),
 ('system/etc','system/etc/droidspaces-property-label-relax'),
 ('system/etc','system/etc/droidspaces-container')]:
 src=r+'/'+source; dst=r+'/'+dest
 if 'security.selinux' in os.listxattr(src):
  os.setxattr(dst,'security.selinux',os.getxattr(src,'security.selinux'))
PY
mkdir -p "$work/rootfs/data" "$work/rootfs/dev" "$work/rootfs/proc" "$work/rootfs/sys"
test -z "$(find "$work/rootfs/data" -mindepth 1 -print -quit)"
(cd "$work/rootfs" && sha256sum init.droidspaces system/bin/init.droidspaces) > "$out/WRAPPER_SHA256"
sync
umount "$work/rootfs"
e2fsck -fn "$img"
(cd "$out" && sha256sum "$(basename "$img")" > SHA256SUMS)
zstd -T2 -3 "$img" -o "$img.zst"
(cd "$out" && sha256sum "$(basename "$img.zst")" >> SHA256SUMS)
python3 "$task/export-hardening.py" "$out/build-record"
python3 - "$img" "$out/build-record" <<'PY'
import subprocess,json,sys,pathlib,re
img,out=sys.argv[1:]
checks={}
for name in ['/init.droidspaces','/system/bin/init.droidspaces','/system/etc/droidspaces-container',
             '/system/etc/droidspaces-property-label-relax']:
 s=subprocess.check_output(['debugfs','-R','stat '+name,img],stderr=subprocess.STDOUT,text=True)
 assert 'Type: regular' in s, s
 assert re.search(r'User:\s+0\s+Group:\s+0',s), s
 checks[name]=s
(pathlib.Path(out)/'validation.json').write_text(json.dumps({
 'filesystem_check':'e2fsck -fn passed before compression',
 'rootfs_data':'empty before unmount',
 'checked_files':checks,
 'boot_tested':False,
 'privileged_nocaps_removed_verified':False,
 'user_namespace_isolation_verified':False,
 'device_access':'read-only module/kernel diagnostics only after user permission; no container boot'
},indent=2)+'\n')
PY
sha256sum "$product/system.img" "$product/vendor.img" > "$out/build-record/INPUT_SHA256SUMS"
chown -R ubuntu:ubuntu "$out"
echo "HARDENED_CANDIDATE_PACKED=$img"
