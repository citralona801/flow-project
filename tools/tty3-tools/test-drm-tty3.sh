#!/bin/bash
set -Eeuo pipefail

readonly test_tty="tty3"
readonly return_tty="tty7"
readonly return_session="$(/usr/bin/loginctl list-sessions --no-legend --no-pager | awk '$5 == "tty7" {print $1; exit}')"
readonly compositor="/home/mrflow/Downloads/DESKTOP-AGENT/core/engine/flowork-compositor/target/release/flowork-compositor"
readonly shell="/home/mrflow/Downloads/DESKTOP-AGENT/core/engine/flowork-slint-preview/target/release/flowork-slint-preview"
readonly probe="/home/mrflow/Downloads/DESKTOP-AGENT/core/engine/flowork-compositor/target/release/flowork-drm-probe"
readonly log_dir="/home/mrflow/Downloads/tty3-evidence"
readonly unit="flowork-tty3-return-$(date +%s)-$$"
readonly run_id="$(date +%Y%m%d-%H%M%S)-$$"
timer_armed=0

if [[ -z "$return_session" ]]; then
    printf 'Could not find the active desktop session on %s.\n' "$return_tty" >&2
    exit 1
fi

return_to_desktop() {
    local status=$?
    trap - EXIT INT TERM HUP

    if (( timer_armed )); then
        sudo -n systemctl stop "${unit}.timer" "${unit}.service" >/dev/null 2>&1 || true
        if ! sudo -n /usr/bin/loginctl activate "$return_session"; then
            printf 'Could not activate the desktop session on %s. Use Ctrl+Alt+F7.\n' \
                "$return_tty" >&2
        fi
    fi

    exit "$status"
}

trap return_to_desktop EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
trap 'exit 129' HUP

if [[ "$(tty 2>/dev/null || true)" != "/dev/$test_tty" ]]; then
    printf 'Run this directly from /dev/%s, not a terminal emulator.\n' "$test_tty" >&2
    exit 1
fi

if [[ "$(cat /sys/class/tty/tty0/active)" != "$test_tty" ]]; then
    printf 'Switch to active %s before running the test.\n' "$test_tty" >&2
    exit 1
fi

if (( EUID == 0 )); then
    printf 'Do not run this script as root; log in as mrflow on %s.\n' "$test_tty" >&2
    exit 1
fi

if [[ ! -x "$probe" || ! -x "$compositor" || ! -x "$shell" ]]; then
    printf 'DRM test binaries or Slint shell are missing. Rebuild before switching to TTY3.\n' >&2
    exit 1
fi

probe_log="$log_dir/preflight-$run_id.log"
printf 'Running non-modesetting DRM preflight; log: %s\n' "$probe_log"
if ! "$probe" 2>&1 | tee "$probe_log"; then
    printf 'Preflight failed; compositor test will not run.\n' >&2
    exit 1
fi

printf '\nA previous test reported that the compositor could not become DRM master.\n'
printf 'Cleanup now completes without SessionLost, but the DRM-master warning remains unresolved.\n'
printf 'Continue only if you accept this risk and are ready for a brief display takeover.\n'
read -r -p 'Type TEST to continue with the 60-second bounded DRM test: ' confirmation
if [[ "$confirmation" != "TEST" ]]; then
    printf 'DRM test cancelled; returning to tty%s.\n' "$return_tty"
    exit 0
fi

sudo -n true
sudo -n systemd-run --quiet --collect --unit="$unit" --on-active=75s \
    /usr/bin/loginctl activate "$return_session"
timer_armed=1
printf 'Safety timer armed: display will return to %s within 75 seconds.\n' "$return_tty"

drm_log="$log_dir/drm-$run_id.log"
printf 'Starting compositor test with a 60-second hard limit; log: %s\n' "$drm_log"
set +e
timeout --signal=INT --kill-after=5s 60s \
    env FLOWORK_SHELL_EXECUTABLE="$shell" \
    "$compositor" --backend drm --timeout-seconds 60 2>&1 | tee "$drm_log"
test_status=${PIPESTATUS[0]}
set -e

if (( test_status == 124 )); then
    printf 'The 60-second safety limit expired.\n'
elif (( test_status != 0 )); then
    printf 'Compositor exited with status %s; inspect %s.\n' "$test_status" "$drm_log" >&2
fi
