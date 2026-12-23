#!/bin/bash
# Read-only report to paste in an issue. It leaves out serial numbers, MAC addresses and disk UUIDs.
DIR="$(cd "$(dirname "$0")" && pwd)"
[ "$EUID" -eq 0 ] || { echo "Run: sudo bash $0"; exit 1; }
. /etc/os-release
echo "System:  $PRETTY_NAME, kernel $(uname -r)"
echo "BIOS:    $(cat /sys/class/dmi/id/bios_version) $(cat /sys/class/dmi/id/bios_date), product: $(cat /sys/class/dmi/id/product_name)"
echo "CPU:     $(sed -n 's/^model name[^:]*: //p' /proc/cpuinfo | head -1)"
echo "Options: $(tr ' ' '\n' < /proc/cmdline | grep -E '^(i915|xe|video|drm)[.=]' | tr '\n' ' ')"
for c in /sys/class/drm/card*-*; do
    [ -e "$c/status" ] && echo "Screen:  $(basename "$c") $(cat "$c/status") $(head -1 "$c/modes")"
done
VBT=$(ls /sys/kernel/debug/dri/*/i915_vbt 2>/dev/null | head -1)
if grep -q 'i915.vbt_firmware=' /proc/cmdline; then
    echo "Panel:   (patched VBT in use, so the original fingerprint is not available)"
elif [ -n "$VBT" ]; then
    T=$(mktemp); cat "$VBT" > "$T"
    echo "Panel:   $(python3 -I "$DIR/lib/patch-vbt.py" "$T" --fingerprint 2>&1)"
    rm -f "$T"
else
    echo "Panel:   i915_vbt not available"
fi
echo "Hinge:   enable_sw_tablet_mode=$(cat /sys/module/intel_hid/parameters/enable_sw_tablet_mode 2>/dev/null || echo '?')"
echo "Suspends in this boot: $(journalctl -b -k --no-pager 2>/dev/null | grep -c 'PM: suspend entry')"
echo "Kernel messages:"
journalctl -b -k --no-pager -o cat 2>/dev/null | grep -iE 'vbt|hback porch|dsi' | grep -v 'ommand line' | sort | uniq -c
