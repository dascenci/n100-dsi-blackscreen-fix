# Topton P8 (Intel N100) black screen fix for Linux

[Español](README.es.md)

Fixes the internal DSI screen that stays black on Linux until you suspend and resume, and makes automatic
rotation work in tablet mode. No kernel to compile, no BIOS changes, and no `rtcwake` suspend at boot.

> **Tested on one machine only:** a Topton P8 (N100, BIOS 5.25 of 11/06/2023) with Ubuntu 26.04.1, GNOME 50.1 and
> kernel 7.3.0-23. Koosmile P8, Kingnovy and similar 8" laptops may be compatible, but nobody has confirmed it yet.

## Symptoms

- The BIOS logo is visible, then the internal screen goes black when Linux starts. The backlight may stay on.
- An external HDMI monitor works.
- The internal screen comes back after suspend/resume, and may go black again when the display is reconfigured.
- The kernel log shows `hback porch < 16 pixels`. (That message is harmless and still appears with the fix.)
- The screen is sideways, or does not rotate in tablet mode.

## Install

You need Ubuntu (or a similar system with GRUB and `update-grub`). Run it from your desktop session, **without** sudo;
it asks for your password when needed.

```bash
git clone https://github.com/dascenci/n100-dsi-blackscreen-fix.git
cd n100-dsi-blackscreen-fix
bash install.sh
```

Then shut down completely and turn the machine on again.

| Option | Effect |
|---|---|
| `--screen-only` | Only the black screen fix. Use it if you don't use GNOME or don't want the rotation part. |
| `--untested-panel` | Continue on a panel that is not in the tested list. See [Other machines](#other-machines). |
| `--yes` | Don't ask for confirmation. |

If you used the previous version of this repository, the installer removes it (the `rtcwake` services, udev rule, EDID,
GDM and GRUB settings). If you had built its i915 module, it tells you how to go back to Ubuntu's.

## Uninstall

```bash
bash uninstall.sh
```

Reboot afterwards. **If the screen stays black after installing**, use an external monitor or SSH to run it. Or press
Esc during boot, open the advanced options in GRUB and choose a *recovery mode* entry: those entries don't use the fix.

## How it works

**Black screen.** On this machine, once Linux turns the panel off or resets it, it does not come back until a real
suspend (S3). The steps to do that come from a BIOS table called the VBT. The installer reads the VBT *of your own
machine*, removes the steps that blank, sleep, reset and power off the panel, saves the result as
`/lib/firmware/p8-panel/vbt.bin`, and tells the driver to use it with `i915.vbt_firmware=p8-panel/vbt.bin`.
The BIOS itself is not modified.

**Rotation (GNOME).** Three pieces:

- `intel_hid enable_sw_tablet_mode=1`, so the hinge reports tablet mode.
- `video=DSI-1:panel_orientation=right_side_up`, because the panel is mounted sideways.
- A small helper that straightens the screen when you go back to laptop mode, since GNOME returns to the panel's
  native orientation instead of yours. It also runs on the login screen.

What was measured, and what did not work, is in [docs/investigation.md](docs/investigation.md).

## Known limitations

- The panel stays powered while the screen is off. This may use more battery; it has not been measured.
- Kernels other than 7.3.0-23 have not been tested with this fix.
- With an encrypted disk, i915 is usually loaded from the initramfs, where the patched VBT may not be found. Untested;
  the installer warns you.
- `i915.vbt_firmware` is a debugging option, so the kernel marks itself as tainted. Secure Boot is untested.
- If you turn the machine on already folded, tablet mode is not detected until you move the hinge.
- After a BIOS update, uninstall, reboot and install again, so that the new VBT is used.

## Other machines

The installer stops if it does not recognise the panel. To help, open an issue with the output of this command, which
changes nothing and leaves out serial numbers, MAC addresses and disk IDs:

```bash
sudo bash diagnose.sh
```

Run it before installing, so it can read the original panel fingerprint. If you want to try anyway, have an external
monitor or SSH ready and use `bash install.sh --screen-only --untested-panel`. Please report the result, good or bad.

To adapt the fix to another panel or check your own changes, follow the guide in [tests/](tests/README.md).

## Is graphics acceleration working?

This fix does not touch it. Check it with `glxinfo -B` (package `mesa-utils`): the renderer should be
`Mesa Intel(R) Graphics (ADL-N)`. If it says `llvmpipe`, you are on software rendering; the usual reason is booting with
`nomodeset`, which people add to get a picture on this machine. Remove it once the fix is installed.

## Credits

- Research and fix: [dascenci](https://github.com/dascenci), with help from Claude Code.
- **tarxvf** independently reached a very similar diagnosis and wrote i915 kernel patches (August 2026). See
  [the comparison](docs/investigation.md#kernel-patches-by-tarxvf).
- Upstream bug: [drm/i915 #9063](https://gitlab.freedesktop.org/drm/i915/kernel/-/work_items/9063).

[MIT license](LICENSE).
