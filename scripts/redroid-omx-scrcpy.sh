#!/usr/bin/env bash
set -euo pipefail

: "${INNER_ADB:?source lab.env first and set INNER_ADB to the target Guest ADB serial}"
ADB_BIN="${ADB:-adb}"
SCRCPY_BIN="${SCRCPY_BIN:-scrcpy}"
VIDEO_ENCODER="${SCRCPY_VIDEO_ENCODER:-OMX.qcom.video.encoder.avc}"
MAX_FPS="${SCRCPY_MAX_FPS:-20}"
VIDEO_BIT_RATE="${SCRCPY_VIDEO_BIT_RATE:-2M}"
WINDOW_TITLE="${SCRCPY_WINDOW_TITLE:-ReDroid Qualcomm OMX H264}"

fail() {
    echo "ERROR: $*" >&2
    exit 1
}

command -v "$ADB_BIN" >/dev/null 2>&1 || fail "ADB executable not found: $ADB_BIN"
command -v "$SCRCPY_BIN" >/dev/null 2>&1 || fail "scrcpy executable not found: $SCRCPY_BIN"

"$ADB_BIN" -s "$INNER_ADB" get-state >/dev/null 2>&1 || fail "Guest ADB is not online: $INNER_ADB"

boot_completed="$("$ADB_BIN" -s "$INNER_ADB" shell getprop sys.boot_completed | tr -d '\r')"
omx_state="$("$ADB_BIN" -s "$INNER_ADB" shell getprop init.svc.vendor.media.omx | tr -d '\r')"
[ "$boot_completed" = 1 ] || fail "Guest is not boot-complete: $boot_completed"
[ "$omx_state" = running ] || fail "Guest OMX HIDL service is not running: $omx_state"

codec_inventory="$("$ADB_BIN" -s "$INNER_ADB" shell 'dumpsys media.player' 2>/dev/null || true)"
printf '%s' "$codec_inventory" | grep -Fq "$VIDEO_ENCODER" || \
    fail "Guest does not advertise the requested encoder: $VIDEO_ENCODER"

if [ -n "${SCRCPY_HWDEC:-}" ]; then
    HWDEC="$SCRCPY_HWDEC"
elif [ -e /dev/dri/renderD128 ] && command -v ffmpeg >/dev/null 2>&1 && \
    ffmpeg -hide_banner -hwaccels 2>/dev/null | grep -qw vaapi; then
    HWDEC=vaapi
else
    HWDEC=auto
fi

# This path is for legacy Qualcomm OMX HIDL Guests. It deliberately does not
# install or patch /vendor libraries and does not use the SM8475 C2 linear shim.
# Clear custom-server overrides so the installed stock scrcpy server is used.
unset SCRCPY_SERVER_PATH

args=(
    --video-codec=h264
    --video-encoder="$VIDEO_ENCODER"
    --max-fps="$MAX_FPS"
    --video-bit-rate="$VIDEO_BIT_RATE"
    --hwdec="$HWDEC"
    --window-title="$WINDOW_TITLE"
)
if [ "${SCRCPY_AUDIO:-0}" != 1 ]; then
    args+=(--no-audio)
fi

echo "Guest: $INNER_ADB | Encoder: $VIDEO_ENCODER | Client decoder: $HWDEC"
exec "$SCRCPY_BIN" -s "$INNER_ADB" "${args[@]}" "$@"
