#!/bin/bash
# Reads the accelerometer and the tablet mode switch in each position. Run WITHOUT sudo from a GNOME session.
# If the hinge switch is not enabled, it is enabled until the next reboot. Nothing is installed.
set -eu
[ "$EUID" -ne 0 ] || { echo "Run it without sudo."; exit 1; }
DIR="$(cd "$(dirname "$0")" && pwd)"
sudo -v
KEY="org.gnome.settings-daemon.peripherals.touchscreen orientation-lock"
BEFORE=$(gsettings get $KEY)
trap 'gsettings set $KEY "$BEFORE"' EXIT
gsettings set $KEY true   # keep the picture still while measuring
case $(cat /sys/module/intel_hid/parameters/enable_sw_tablet_mode 2>/dev/null) in
    1) ;;
    *) sudo modprobe -r intel_hid; sudo modprobe intel_hid enable_sw_tablet_mode=1 ;;
esac
mkdir -p "$DIR/results"
sudo python3 -I "$DIR/measure-rotation.py" | tee "$DIR/results/$(date +%Y%m%d-%H%M%S)-rotation.txt"
