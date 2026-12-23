# Shared by install.sh and uninstall.sh. Run as the desktop user; sudo is called where needed.
GRUB_SCREEN=/etc/default/grub.d/p8-panel.cfg
GRUB_ORIENTATION=/etc/default/grub.d/p8-orientacion.cfg
FIRMWARE=/lib/firmware/p8-panel
HINGE=/etc/modprobe.d/p8-tableta.conf
HELPER=p8-volver-a-portatil
GDM_WANTS="/etc/systemd/user/org.gnome.Shell@gdm.service.wants"
MONITORS="$HOME/.config/monitors.xml"

say() { printf '%s\n' "$*"; }
die() { printf 'ERROR: %s\n' "$*" >&2; exit 1; }

# convert_monitors declared|undeclared : keeps a dated copy of the previous file
convert_monitors() {
    [ -f "$MONITORS" ] || return 0
    local tmp
    tmp=$(mktemp)
    if python3 -I "$DIR/rotation/convert-monitors.py" "$1" "$MONITORS" "$tmp"; then
        cp -a "$MONITORS" "$MONITORS.before-p8-$(date +%Y%m%d-%H%M%S)"
        install -m 644 "$tmp" "$MONITORS"
    else
        say "WARNING: could not adapt $MONITORS; set the screen layout again in GNOME Settings."
    fi
    rm -f "$tmp"
}

remove_fix() {
    systemctl --user disable --now "$HELPER.service" 2>/dev/null || true
    rm -f "$HOME/.config/systemd/user/$HELPER.service" "$HOME/.local/lib/p8/$HELPER.py"
    rmdir "$HOME/.local/lib/p8" 2>/dev/null || true
    systemctl --user daemon-reload || true
    sudo rm -f "$GDM_WANTS/p8-login.service" /etc/systemd/user/p8-login.service \
        "/usr/local/lib/p8/$HELPER.py" "$HINGE" "$GRUB_SCREEN" "$GRUB_ORIENTATION" "$FIRMWARE/vbt.bin"
    sudo rmdir "$GDM_WANTS" /usr/local/lib/p8 "$FIRMWARE" 2>/dev/null || true
}

# Everything the old, rtcwake-based version of this repository installed.
remove_old_version() {
    local f found=no
    for f in dsi-init.service hdmi-dsi-fix.service; do
        [ -e "/etc/systemd/system/$f" ] || continue
        found=yes
        sudo systemctl disable "$f" 2>/dev/null || true
        sudo rm -f "/etc/systemd/system/$f"
    done
    for f in /etc/udev/rules.d/99-hdmi-dsi.rules /usr/local/bin/hdmi-dsi-fix.sh; do
        [ -e "$f" ] || continue
        found=yes
        sudo rm -f "$f"
    done
    # Only if it is still the exact file the old installer copied.
    if [ -f /etc/gdm3/monitors.xml ] && echo "0f8f71d2be3f81bc016fa27783b615814ee4dcd357fffa7952afc23354ff0062  /etc/gdm3/monitors.xml" | sha256sum -c --status 2>/dev/null; then
        found=yes
        sudo rm -f /etc/gdm3/monitors.xml
    fi
    if grep -q 'drm.edid_firmware=DSI-1:edid/p8_panel.bin' /etc/default/grub; then
        found=yes
        sudo cp -a /etc/default/grub "/etc/default/grub.before-p8-$(date +%Y%m%d-%H%M%S)"
        sudo sed -i -e 's# *drm\.edid_firmware=DSI-1:edid/p8_panel\.bin##' \
            -e 's# *video=DSI-1:panel_orientation=right_side_up##' /etc/default/grub
    fi
    if [ -e /lib/firmware/edid/p8_panel.bin ]; then
        found=yes
        sudo rm -f /lib/firmware/edid/p8_panel.bin
        sudo rmdir /lib/firmware/edid 2>/dev/null || true
        sudo update-initramfs -u
    fi
    if [ $found = yes ]; then
        sudo systemctl daemon-reload
        sudo udevadm control --reload-rules
        say "Removed the old rtcwake-based version."
    fi
    # Its build.sh dropped an uncompressed i915.ko next to Ubuntu's own i915.ko.zst.
    for f in /lib/modules/*/kernel/drivers/gpu/drm/i915/i915.ko; do
        [ -e "$f" ] && [ -e "$f.zst" ] || continue
        f=${f#/lib/modules/}; f=${f%%/*}
        say "WARNING: kernel $f still has the i915 module built by the old build.sh. To go back to Ubuntu's:"
        say "  sudo rm /lib/modules/$f/kernel/drivers/gpu/drm/i915/i915.ko && sudo depmod $f && sudo update-initramfs -u -k $f"
    done
}
