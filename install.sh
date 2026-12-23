#!/bin/bash
# Fix for the black DSI screen (and the rotation) of the Topton P8 / Intel N100 mini laptops.
# Run WITHOUT sudo, from the desktop session: bash install.sh [options]
#   --screen-only      only the black screen fix; leave rotation alone
#   --untested-panel   continue even if this panel is not in the list of tested ones
#   --yes              do not ask for confirmation
# Undo: bash uninstall.sh
set -eEu
DIR="$(cd "$(dirname "$0")" && pwd)"
. "$DIR/lib/common.sh"

ROTATION=yes PANEL_FLAG='' ASK=yes
for arg in "$@"; do
    case $arg in
        --screen-only) ROTATION=no ;;
        --untested-panel) PANEL_FLAG=--untested-panel ;;
        --yes) ASK=no ;;
        *) sed -n '2,7s/^# //p' "$0"; exit 1 ;;
    esac
done

# --- Checks: nothing is changed here ---
[ "$EUID" -ne 0 ] || die "run it without sudo: bash $0"
for c in python3 sudo; do command -v $c >/dev/null || die "$c is missing"; done
[ -x /usr/sbin/update-grub ] && [ -d /etc/default/grub.d ] || die "only Ubuntu/Debian-style GRUB is supported"
for f in "$GRUB_SCREEN" "$GRUB_ORIENTATION" "$FIRMWARE" "$HINGE"; do
    [ ! -e "$f" ] || die "$f already exists: the fix is already installed. To reinstall: bash uninstall.sh, reboot, bash install.sh"
done
# With an override active, the kernel would hand us the modified VBT instead of the BIOS one.
! grep -q 'i915.vbt_firmware=' /proc/cmdline || die "this boot uses i915.vbt_firmware; remove it and reboot first"

CARD=''
for c in /sys/class/drm/card*-DSI-1; do [ -e "$c" ] && CARD=$c; done
[ -n "$CARD" ] || die "there is no DSI-1 screen on this machine"
[ "$(basename "$(readlink -f "$CARD/device/device/driver")")" = i915 ] || die "the DSI-1 screen is not driven by i915"
if [ $ROTATION = yes ]; then
    if ! command -v gnome-shell >/dev/null; then
        say "GNOME not found: installing only the screen fix."
        ROTATION=no
    elif [ "$(head -1 "$CARD/modes")" != 800x1280 ]; then
        die "the panel is not 800x1280, so the rotation part does not apply. Use --screen-only"
    elif ! python3 -c 'import gi' 2>/dev/null; then
        die "python3-gi is missing: sudo apt install python3-gi (or use --screen-only)"
    fi
fi

say "sudo is needed to read the BIOS display table (VBT) and to install the files."
sudo -v
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
VBT=$(sudo sh -c 'ls /sys/kernel/debug/dri/*/i915_vbt 2>/dev/null | head -1')
[ -n "$VBT" ] || die "the kernel does not expose i915_vbt in debugfs"
sudo cat "$VBT" > "$TMP/bios.bin"
python3 -I "$DIR/lib/patch-vbt.py" "$TMP/bios.bin" "$TMP/vbt.bin" $PANEL_FLAG \
    || die "nothing was changed. If the panel is just untested, read 'Other machines' in README.md"

if sudo lsinitramfs "/boot/initrd.img-$(uname -r)" 2>/dev/null | grep -q '/i915\.ko'; then
    say "WARNING: i915 is loaded from the initramfs here (usual with an encrypted disk). The patched VBT may"
    say "         not be found that early, and the screen would stay as it is now. This case is untested."
fi
case $(uname -r) in 7.3.0-*) ;; *) say "NOTE: tested with kernel 7.3.0-23 only; this one is $(uname -r)." ;; esac
say ""
say "To install: screen fix$([ $ROTATION = no ] || echo ' + rotation'). It also removes the old rtcwake version, if present."
if [ $ASK = yes ]; then
    read -r -p "Continue? [y/N] " answer
    case $answer in [yY]*) ;; *) say "Nothing was changed."; exit 1 ;; esac
fi

# --- Installation ---
undo() {
    trap - ERR
    set +e
    say "Something failed; undoing."
    remove_fix
    [ -z "${MONITORS_DONE:-}" ] || convert_monitors undeclared
    sudo update-grub
    exit 1
}
trap undo ERR

sudo install -d -m 755 "$FIRMWARE"
sudo install -m 644 "$TMP/vbt.bin" "$FIRMWARE/vbt.bin"
echo 'GRUB_CMDLINE_LINUX_DEFAULT="$GRUB_CMDLINE_LINUX_DEFAULT i915.vbt_firmware=p8-panel/vbt.bin"' \
    | sudo tee "$GRUB_SCREEN" >/dev/null

if [ $ROTATION = yes ]; then
    echo 'GRUB_CMDLINE_LINUX_DEFAULT="$GRUB_CMDLINE_LINUX_DEFAULT video=DSI-1:panel_orientation=right_side_up"' \
        | sudo tee "$GRUB_ORIENTATION" >/dev/null
    echo 'options intel_hid enable_sw_tablet_mode=1' | sudo tee "$HINGE" >/dev/null
    sudo install -D -m 755 "$DIR/rotation/$HELPER.py" "/usr/local/lib/p8/$HELPER.py"
    sudo install -D -m 644 "$DIR/rotation/p8-login.service" /etc/systemd/user/p8-login.service
    sudo install -d -m 755 "$GDM_WANTS"
    sudo ln -sfn ../p8-login.service "$GDM_WANTS/p8-login.service"
    install -D -m 755 "$DIR/rotation/$HELPER.py" "$HOME/.local/lib/p8/$HELPER.py"
    install -D -m 644 "$DIR/rotation/$HELPER.service" "$HOME/.config/systemd/user/$HELPER.service"
    systemctl --user daemon-reload
    systemctl --user enable "$HELPER.service"   # starts at the next login
    MONITORS_DONE=yes
    convert_monitors declared
fi

remove_old_version
sudo update-grub
sudo grep -q 'i915.vbt_firmware=p8-panel/vbt.bin' /boot/grub/grub.cfg
trap - ERR

say ""
say "DONE. Shut down completely and turn it on again to test a cold boot."
say "If the screen stays black: use an external monitor or SSH and run  bash uninstall.sh"
