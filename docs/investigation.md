# Investigation notes

Everything here comes from one Topton P8 (N100, BIOS 5.25 of 11/06/2023, 800x1280 DSI panel), December 2026.

## What was measured

- Turning the display off and on for 5 seconds is enough to make a working panel go black. It is not only a boot problem.
- The i915 registers that were compared (power, reset, DSI, PWM) are identical with a picture and with a black screen.
- i915 sends the same DSI commands and the same power/reset sequence when it fails and when it works after S3.
- A real S3 suspend brings the panel back. `pm_test=platform`, which re-initialises the combo PHY without entering S3,
  does not.

So the difference is in the state of the panel itself, not in what the driver writes.

## What fixed it

Three modified VBTs were prepared and loaded with `i915.vbt_firmware`:

| Variant | Result on a cold boot |
|---|---|
| A: extra reset with the DSI lanes already active | Still black |
| **B: never blank, sleep, reset or power off the panel** | **Works** |
| C: DCS software reset before init | Not tested |

B also survived switching the display off and on, S3, and connecting HDMI. In detail, for panel 0 in VBT block 53:

| Sequence | Original | Patched |
|---|---|---|
| 1 `DEASSERT_RESET` | reset high, low, high | reset high |
| 4 `DISPLAY_OFF` | DCS 0x10, 0x28 | empty |
| 5 `ASSERT_RESET` | reset low | empty |
| 11 `POWER_OFF` | panel power off | empty |

B removes all of these at once, so the test does not tell which one is responsible.

In [tests/](../tests/README.md), A is `extra-reset`, B is `keep-alive` and C is `soft-reset`.

## What did not fix it

- Kernel 7.3 without the modified VBT, although it stops forcing DSI blanking packets that this VBT does not ask for.
- The previous version of this repository: its three i915 patches still needed `rtcwake`. It is in the git history.

Two corrections to the old README: VBT block 42 (640x480) is generic filler that i915 does not use here, as the mode
comes from block 58; and the DMC, CDCLK and power cycle delay explanations were never confirmed.

## Kernel patches by tarxvf

tarxvf wrote four patches for the same family of machines (dated 11 August 2026). They were read, not tested here:

| Patch | Compared with this repository |
|---|---|
| 1. Program the VBT trail/post D-PHY timings | Not done here. This machine works without it; others might need it. |
| 2. Do not run `ASSERT_RESET` and `POWER_OFF` on disable | Same idea as emptying sequences 5 and 11. |
| 3. Skip the reset pulse unless the panel really lost power | Similar, but smarter: here the pulse is always skipped. |
| 4. Declare the panel orientation through a DMI quirk | Same effect as `video=DSI-1:panel_orientation=right_side_up`. |

- Those patches keep `DISPLAY_OFF`. If they work as described, the reset and the power cut are the likely culprits,
  not the sleep commands.
- According to patch 3, a panel that really lost power needs the reset pulse. Here the panel came back from S3 without
  it, but another machine might not.
- A driver fix is the better long-term solution, because it needs no modified VBT. It does require building the kernel
  until something like it is merged. The approach here works with the stock Ubuntu kernel.

## Rotation

- Without a tablet mode switch, GNOME does not rotate while a mouse or touchpad is present. `intel_hid` can report the
  hinge, but only with `enable_sw_tablet_mode=1`.
- In mutter 50.1, `handle_initial_orientation_change` applies the accelerometer at startup if the panel is portrait,
  overriding `monitors.xml`. Declaring the panel orientation avoids that.
- In mutter 50.1, `update_panel_orientation_managed` goes back to the panel's native orientation when leaving tablet
  mode, not to the saved one. The helper in `rotation/` works around it.
- The accelerometer axes were right in all the positions tested. No hwdb change is needed.
