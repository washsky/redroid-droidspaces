#!/usr/bin/env bash
set -euo pipefail

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
HELPER=${1:?Usage: ADB_SERIAL=<PDEM30-serial> $0 /path/to/binderfs_create_pdem30}
ADB_SERIAL=${ADB_SERIAL:?Set ADB_SERIAL to the PDEM30 ADB serial}
EXPECTED_SHA256=181c7faed6c75da26b350513180fa53339a64d9825ab9fea30d6f6f82bfcc403

command -v adb >/dev/null 2>&1 || { echo 'adb not found' >&2; exit 127; }
[[ -f "$HELPER" ]] || { echo "helper not found: $HELPER" >&2; exit 1; }
ACTUAL_SHA256=$(sha256sum "$HELPER" | awk '{print $1}')
[[ "$ACTUAL_SHA256" == "$EXPECTED_SHA256" ]] || {
    echo "Unexpected helper SHA256: $ACTUAL_SHA256" >&2
    exit 1
}

adb -s "$ADB_SERIAL" get-state | grep -qx device
MODEL=$(adb -s "$ADB_SERIAL" shell getprop ro.product.model | tr -d '\r')
PLATFORM=$(adb -s "$ADB_SERIAL" shell getprop ro.board.platform | tr -d '\r')
KERNEL=$(adb -s "$ADB_SERIAL" shell uname -r | tr -d '\r')
[[ "$MODEL" == PDEM30 && "$PLATFORM" == kona && "$KERNEL" == 4.19.157-perf+ ]] || {
    echo "Refusing non-PDEM30 target: model=$MODEL platform=$PLATFORM kernel=$KERNEL" >&2
    exit 1
}
adb -s "$ADB_SERIAL" push "$HELPER" /data/local/tmp/arm13-binderfs-add-pdem30
adb -s "$ADB_SERIAL" push "$ROOT/scripts/pdem30-binderfs-service.sh" /data/local/tmp/pdem30-binderfs-service.sh

adb -s "$ADB_SERIAL" shell "su -c 'cp /data/local/tmp/arm13-binderfs-add-pdem30 /data/adb/arm13-binderfs-add-pdem30 && cp /data/local/tmp/pdem30-binderfs-service.sh /data/adb/service.d/pdem30-binderfs-service.sh && chown 0:0 /data/adb/arm13-binderfs-add-pdem30 /data/adb/service.d/pdem30-binderfs-service.sh && chmod 0700 /data/adb/arm13-binderfs-add-pdem30 && chmod 0755 /data/adb/service.d/pdem30-binderfs-service.sh && chcon u:object_r:adb_data_file:s0 /data/adb/arm13-binderfs-add-pdem30 /data/adb/service.d/pdem30-binderfs-service.sh && /data/adb/service.d/pdem30-binderfs-service.sh'"

adb -s "$ADB_SERIAL" shell "su -c 'sha256sum /data/adb/arm13-binderfs-add-pdem30; ls -lZ /data/adb/arm13-binderfs-add-pdem30 /data/adb/service.d/pdem30-binderfs-service.sh; tail -80 /data/adb/pdem30-binderfs-service.log'"
