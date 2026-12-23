#!/bin/bash
# Adds GRUB menu entries that boot with a modified VBT. The normal boot entry does not change.
#   sudo bash tests/try-vbt.sh add      create one "P8 test" entry per variant
#   sudo bash tests/try-vbt.sh remove   delete them
set -eu
DIR="$(cd "$(dirname "$0")/.." && pwd)"
CFG=/boot/grub/custom.cfg
FW=/lib/firmware/p8-test
MARK='# n100-dsi-blackscreen-fix tests'
die() { echo "ERROR: $*" >&2; exit 1; }
case "${1:-}" in add|remove) ;; *) sed -n '2,4s/^# //p' "$0"; exit 1 ;; esac
[ "$EUID" -eq 0 ] || die "run it with sudo"

if [ "$1" = remove ]; then
    if [ -f $CFG ] && [ "$(head -1 $CFG)" = "$MARK" ]; then rm -f $CFG; fi
    rm -rf $FW
    echo "DONE: test entries removed."
    exit 0
fi

[ ! -e $CFG ] || die "$CFG already exists (run 'remove' first, or it is yours)"
[ ! -e $FW ] || die "$FW already exists; run 'remove' first"
! grep -q 'i915.vbt_firmware=' /proc/cmdline || die "this boot uses a modified VBT. Uninstall the fix (or choose the normal entry), reboot and retry"
K=$(uname -r)
[ -e "/boot/vmlinuz-$K" ] && [ -e "/boot/initrd.img-$K" ] || die "kernel files for $K not found in /boot"
UUID=$(findmnt -no UUID /)
[ -n "$UUID" ] && [ "$UUID" = "$(findmnt -no UUID -T /boot)" ] && [ "$(findmnt -no FSTYPE /)" = ext4 ] \
    || die "only a plain ext4 root with /boot inside it is supported"
VBT=$(ls /sys/kernel/debug/dri/*/i915_vbt 2>/dev/null | head -1)
[ -n "$VBT" ] || die "the kernel does not expose i915_vbt in debugfs"

T=$(mktemp -d)
trap 'rm -rf "$T"' EXIT
cat "$VBT" > "$T/bios.bin"
echo "$MARK" > "$T/custom.cfg"
for v in keep-alive no-reset extra-reset soft-reset; do
    python3 -I "$DIR/lib/patch-vbt.py" "$T/bios.bin" "$T/$v.bin" --untested-panel "--variant=$v"
    cat >> "$T/custom.cfg" <<END
menuentry "P8 test: $v" {
  insmod part_gpt
  insmod ext2
  insmod gzio
  search --no-floppy --fs-uuid --set=root $UUID
  linux /boot/vmlinuz-$K root=UUID=$UUID ro quiet splash i915.vbt_firmware=p8-test/$v.bin
  initrd /boot/initrd.img-$K
}
END
done
grub-script-check "$T/custom.cfg"
install -d -m 755 $FW
install -m 644 "$T"/{keep-alive,no-reset,extra-reset,soft-reset}.bin $FW/
install -m 644 "$T/custom.cfg" $CFG
echo "DONE. Shut down, turn on, press Esc to open the GRUB menu and choose a 'P8 test' entry."
