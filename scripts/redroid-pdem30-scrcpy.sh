#!/usr/bin/env bash
set -euo pipefail

# OPPO PDEM30 / SM8250 / Adreno 650 -> the Android 13 GPU650 candidate.
# Set INNER_ADB to the phone's forwarded guest ADB endpoint (port 15622).
# Never point this launcher at the PDEM30 host ADB endpoint (normally :5555).
INNER_ADB="${INNER_ADB:?Set INNER_ADB=<PDEM30-LAN-IP>:15622}"
ADB_BIN="${ADB_BIN:-adb}"
SCRCPY_BIN="${SCRCPY_BIN:-scrcpy}"
ADB_WAIT_SECONDS="${ADB_WAIT_SECONDS:-45}"

command -v "$ADB_BIN" >/dev/null 2>&1 || { echo "adb not found: $ADB_BIN" >&2; exit 127; }
command -v "$SCRCPY_BIN" >/dev/null 2>&1 || { echo "scrcpy not found: $SCRCPY_BIN" >&2; exit 127; }
ready=0
for ((i = 0; i < ADB_WAIT_SECONDS; i++)); do
    state=$("$ADB_BIN" -s "$INNER_ADB" get-state 2>/dev/null || true)
    if [[ "$state" == device ]]; then
        boot=$("$ADB_BIN" -s "$INNER_ADB" shell getprop sys.boot_completed 2>/dev/null | tr -d '\r' || true)
        if [[ "$boot" == 1 ]]; then
            ready=1
            break
        fi
    else
        # Reconnect only to the candidate's forwarded ADB endpoint.
        "$ADB_BIN" connect "$INNER_ADB" >/dev/null 2>&1 || true
    fi
    sleep 1
done
if (( ! ready )); then
    echo "Target Redroid did not reach sys.boot_completed=1: $INNER_ADB" >&2
    echo "Do not substitute the PDEM30 host ADB port :5555." >&2
    exit 1
fi

guest_release=$("$ADB_BIN" -s "$INNER_ADB" shell getprop ro.build.version.release | tr -d '\r')
guest_sdk=$("$ADB_BIN" -s "$INNER_ADB" shell getprop ro.build.version.sdk | tr -d '\r')
guest_device=$("$ADB_BIN" -s "$INNER_ADB" shell getprop ro.product.device | tr -d '\r')
if [[ "$guest_release" != 13 || "$guest_sdk" != 33 || "$guest_device" != redroid_arm64_only ]]; then
    echo "Unexpected guest identity: release=$guest_release sdk=$guest_sdk device=$guest_device" >&2
    exit 1
fi

args=(
    -s "$INNER_ADB"
    --no-audio
    --video-codec=h264
    --video-encoder=c2.qti.avc.encoder
    --video-codec-options=vendor.qti-ext-enc-linear-color-format.value:int=1
    --max-fps=20
    --video-bit-rate=2M
    --keyboard=sdk
    --mouse=sdk
    --window-title="PDEM30 Redroid 13 - SM8250 / Adreno 650"
)

# The tested workstation used VA-API. Set SCRCPY_HWDEC empty for auto mode.
if [[ -n "${SCRCPY_HWDEC-vaapi}" ]]; then
    args+=(--hwdec="${SCRCPY_HWDEC-vaapi}")
fi

# Force the installed stock server; do not inherit a historical custom server.
exec env -u SCRCPY_SERVER_PATH "$SCRCPY_BIN" "${args[@]}" "$@"
