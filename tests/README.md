# Tests

[Español](README.es.md)

You don't need these to use the fix. They are for adapting it to another panel, or checking a change.

| Test | What it answers | Changes to your system |
|---|---|---|
| `test_patch_vbt.py` | Is the VBT patcher still correct? | None. Works on any computer. |
| `check-screen.sh` | Does the screen survive being turned off, or a suspend? | None |
| `try-vbt.sh` | Which modified VBT works on this panel? | Extra GRUB entries, until you remove them |
| `check-rotation.sh` | Do the accelerometer and the hinge report correctly? | Hinge switch on until the next reboot |

**Before you start:** have an external monitor or SSH ready, because the internal screen can go black. A real
suspend/resume usually brings it back. Run the commands from the repository folder.

## 1. After changing lib/patch-vbt.py

```bash
python3 tests/test_patch_vbt.py
```

It must end with `OK`. It uses a made-up VBT, so it does not prove that a real panel will work.

## 2. Is this the same problem?

Without the fix installed and with the internal screen visible (suspend and resume first if it is black):

```bash
bash tests/check-screen.sh
```

If the screen was visible before and black after, and this brings it back, it behaves like the P8:

```bash
bash tests/check-screen.sh --suspend
```

Results are added to `tests/results/summary.txt`. With `--trace` it also saves what the i915 driver writes to the
hardware; read those files before sharing them.

## 3. Finding a VBT that works

The fix must not be installed. If it is, run `bash uninstall.sh` and reboot first.

1. `sudo bash tests/try-vbt.sh add`
2. Shut down completely. A restart, or a suspend before the test, can hide the problem.
3. Turn on, press Esc to open the GRUB menu, and choose a `P8 test` entry.
4. Note whether the internal screen is visible, then run `bash tests/check-screen.sh`.
5. Repeat from step 2 with the next entry.
6. `sudo bash tests/try-vbt.sh remove`

| Entry | Change | Result on the tested P8 |
|---|---|---|
| `keep-alive` | Never blank, sleep, reset or power off the panel. **This is the fix.** | Works |
| `no-reset` | Same, but the display off and sleep commands are kept | Not tested |
| `extra-reset` | One more reset before the init commands | Still black |
| `soft-reset` | DCS soft reset before the init commands | Not tested |

`no-reset` is the most interesting one to report: if it works, the reset or the power cut is to blame, and the panel
could sleep while the screen is off.

To try another idea, add a function to `VARIANTS` in `lib/patch-vbt.py` and its name to the two lists in
`tests/try-vbt.sh`.

## 4. Rotation

```bash
bash tests/check-rotation.sh
```

Follow the instructions on screen. `tablet_mode` should be `yes` when folded and `no` when open again. On the tested P8,
x is about -450 with the hinge down, and y about +450 with the hinge on the left.

## Adding a panel

If `keep-alive` works on your machine, open an issue with:

- the output of `sudo bash diagnose.sh`, run **without** the fix installed, because it includes the panel fingerprint;
- `tests/results/summary.txt`;
- whether it survives a cold boot, off/on, suspend and HDMI.

With that, the panel can be added to `KNOWN_PANELS` in `lib/patch-vbt.py`.
