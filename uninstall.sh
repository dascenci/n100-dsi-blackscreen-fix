#!/bin/bash
# Removes the fix and anything left by the old rtcwake-based version of this repository.
# Run WITHOUT sudo: bash uninstall.sh
set -eu
DIR="$(cd "$(dirname "$0")" && pwd)"
. "$DIR/lib/common.sh"
[ "$EUID" -ne 0 ] || die "run it without sudo: bash $0"
sudo -v
DECLARED=no
if [ -e "$GRUB_ORIENTATION" ] || grep -q 'panel_orientation=right_side_up' /etc/default/grub; then DECLARED=yes; fi
remove_fix
remove_old_version
[ $DECLARED = no ] || grep -q 'panel_orientation=right_side_up' /etc/default/grub || convert_monitors undeclared
sudo update-grub
say "DONE. Reboot to go back to the original behaviour."
