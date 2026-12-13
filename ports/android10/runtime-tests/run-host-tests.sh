#!/usr/bin/env bash
set -euo pipefail
runtime_source=${1:?Provide the patched Droidspaces source directory}
test_dir=$(cd -- "$(dirname -- "$0")" && pwd)
test_build=$(mktemp -d)
trap 'rm -rf "$test_build"' EXIT
"${CAPTEST_CC:-cc}" -static -O2 -I"$runtime_source/src/include" -I"$runtime_source/src" \
 -Dprctl=capture_prctl -Dsyscall=capture_syscall "$test_dir/test-caps.c" -o "$test_build/test-caps"
"$test_build/test-caps"
for scenario in getfail setfail dropfail; do
 if "$test_build/test-caps" "$scenario"; then
  echo "FAIL: expected rejection for $scenario" >&2
  exit 1
 else
  test "$?" = 77
 fi
done
python3 "$test_dir/test-policy.py"
echo HOST_CHECKS_PASSED
