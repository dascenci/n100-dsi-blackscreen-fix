#!/bin/bash
# Turns all screens off for 5 seconds and back on, and asks whether the internal one is still visible.
# Run WITHOUT sudo from a GNOME session, with an external monitor connected if possible.
#   bash tests/check-screen.sh            off/on
#   bash tests/check-screen.sh --suspend  suspend instead; wake it up with the power button
#   ... --trace                           also record what i915 writes (asks for sudo)
set -u
SUSPEND=no TRACE=no
for arg in "$@"; do
    case $arg in --suspend) SUSPEND=yes ;; --trace) TRACE=yes ;; *) sed -n '2,6s/^# //p' "$0"; exit 1 ;; esac
done
[ "$EUID" -ne 0 ] || { echo "Run it without sudo."; exit 1; }
OUT="$(cd "$(dirname "$0")" && pwd)/results"
STAMP=$(date +%Y%m%d-%H%M%S)
mkdir -p "$OUT"
T=/sys/kernel/tracing/instances/p8panel
OFF=no
power() { # 0 = on, 3 = off
    busctl --user set-property org.gnome.Mutter.DisplayConfig /org/gnome/Mutter/DisplayConfig \
        org.gnome.Mutter.DisplayConfig PowerSaveMode i "$1"
}
cleanup() {
    [ $OFF = no ] || power 0
    [ $TRACE = no ] || sudo sh -c "[ ! -d $T ] || { echo 0 > $T/tracing_on; echo 0 > $T/events/enable; rmdir $T; }"
}
trap cleanup EXIT
trap 'exit 1' INT TERM
ask() { read -r -p "Is the INTERNAL screen visible now? (yes/no): " REPLY; }

if [ $TRACE = yes ]; then
    sudo -v || exit 1
    sudo sh -c "mkdir -p $T && echo 32768 > $T/buffer_size_kb && echo 1 > $T/events/i915/i915_reg_rw/enable" \
        || echo "WARNING: could not start the trace"
fi
ask; BEFORE=$REPLY
SINCE=$(date +%s)
if [ $SUSPEND = yes ]; then
    TEST=suspend
    echo "Suspending in 3 s. Wait 10 s and press the power button."
    sleep 3
    systemctl suspend
    for _ in $(seq 120); do
        sleep 1
        journalctl -k -b --since "@$SINCE" --no-pager 2>/dev/null | grep -q 'PM: suspend exit' && break
    done
else
    TEST=off-on
    echo "Screens go off for 5 s. Do not touch anything."
    sleep 3
    OFF=yes
    power 3 || { echo "GNOME did not accept the request."; exit 1; }
    sleep 5
    power 0 && OFF=no
fi
sleep 6
if [ $TRACE = yes ]; then
    sudo sh -c "echo 0 > $T/tracing_on; cat $T/trace" > "$OUT/$STAMP-trace.txt"
    journalctl -k -b --since "@$SINCE" --no-pager -o short-monotonic > "$OUT/$STAMP-kernel.txt"
    echo "Trace saved in $OUT. Read it before sharing: it may contain details of your machine."
fi
ask
VBT=$(tr ' ' '\n' < /proc/cmdline | sed -n 's/^i915\.vbt_firmware=//p')
echo "$STAMP kernel=$(uname -r) vbt=${VBT:-BIOS} test=$TEST before=$BEFORE after=$REPLY" | tee -a "$OUT/summary.txt"
