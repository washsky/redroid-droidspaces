#!/usr/bin/env bash
set -eo pipefail
task=/home/ubuntu/android-lab/arm64/aosp10-privilege
tools=/home/ubuntu/android-lab/arm64/aosp10-tools
tree=/home/ubuntu/android-lab/arm64/aosp10-r47
exec 8>"$tools/build.lock"
flock -x 8
trap 'rc=$?; echo "$rc" > "$task/finish.exit"; date -Is; echo HARDENED_FINISH_EXIT=$rc' EXIT
test "$(cat "$task/build.exit")" = 0
export PATH="$tools/bin:/home/ubuntu/bin:$PATH"
cd "$tree"
source build/envsetup.sh
lunch redroid_arm64-userdebug
# Refresh partition images after the explicit native test/wrapper build and
# include any reviewed source adjustment made during the first increment.
m -j4 systemimage vendorimage init.droidspaces libcutils_test
# The first build already pinned the same project heads after its successful build.
test -s "$task/manifest-hardened.xml"
sudo -n unshare --mount bash "$task/pack-hardened.sh"
