#!/system/bin/sh
# Magisk service.d hook: restore per-container BinderFS nodes after host boot.
# The host init owns the BinderFS mount; this script only creates missing
# named devices for the retained PDEM30 containers.

PATH=/system/bin:/system/xbin
export PATH
umask 077

HELPER=/data/adb/arm13-binderfs-add-pdem30
LOG=/data/adb/pdem30-binderfs-service.log
exec >>"$LOG" 2>&1

echo "[$(date '+%F %T')] PDEM30 BinderFS ensure: begin"

if [ ! -x "$HELPER" ]; then
    echo "ERROR: missing executable helper: $HELPER"
    exit 1
fi

# This exact helper was built against the target kernel's __u8 BinderFS UAPI.
EXPECTED_SHA256=181c7faed6c75da26b350513180fa53339a64d9825ab9fea30d6f6f82bfcc403
ACTUAL_SHA256=$(sha256sum "$HELPER" | awk '{print $1}')
if [ "$ACTUAL_SHA256" != "$EXPECTED_SHA256" ]; then
    echo "ERROR: helper hash mismatch: $ACTUAL_SHA256"
    exit 1
fi

# BinderFS is mounted by the host init. Never mount a second BinderFS instance.
tries=0
while [ "$tries" -lt 90 ]; do
    if grep -q ' /dev/binderfs binder ' /proc/mounts &&
       [ -c /dev/binderfs/binder-control ]; then
        break
    fi
    tries=$((tries + 1))
    sleep 1
done

if ! grep -q ' /dev/binderfs binder ' /proc/mounts ||
   [ ! -c /dev/binderfs/binder-control ]; then
    echo "ERROR: BinderFS mount/control not ready after ${tries}s"
    exit 1
fi

ensure_node() {
    name=$1
    node="/dev/binderfs/$name"

    if [ -L "$node" ]; then
        echo "ERROR: unexpected symlink at $node"
        return 1
    fi
    if [ -c "$node" ]; then
        chmod 0666 "$node" || return 1
        echo "EXISTS $node"
        return 0
    fi
    if [ -e "$node" ]; then
        echo "ERROR: non-character path already exists: $node"
        return 1
    fi

    "$HELPER" "$name" || return 1
    [ -c "$node" ] || {
        echo "ERROR: helper returned without creating $node"
        return 1
    }
    chmod 0666 "$node" || return 1
    echo "VERIFIED $node"
}

# Stable base container and the active Adreno 650 candidate use separate
# Binder contexts. The deleted DIO/older GPU experiments are intentionally
# not recreated.
ensure_node pdem30-binder || exit 1
ensure_node pdem30-hwbinder || exit 1
ensure_node pdem30-vndbinder || exit 1
ensure_node pdem30-gpu650-binder || exit 1
ensure_node pdem30-gpu650-hwbinder || exit 1
ensure_node pdem30-gpu650-vndbinder || exit 1
ensure_node pdem30-gpu650-clone-binder || exit 1
ensure_node pdem30-gpu650-clone-hwbinder || exit 1
ensure_node pdem30-gpu650-clone-vndbinder || exit 1

echo "[$(date '+%F %T')] PDEM30 BinderFS ensure: success"
exit 0
