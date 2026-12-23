#!/usr/bin/python3
"""Read-only. Called by check-rotation.sh."""
import fcntl
import glob
import sys
import time


def read(path):
    with open(path) as f:
        return f.read().strip()


sensor = next((d for d in glob.glob("/sys/bus/iio/devices/iio:device*") if glob.glob(d + "/in_accel_x_raw")), None)
if sensor is None:
    sys.exit("No accelerometer found.")


def tablet_mode():
    for d in glob.glob("/sys/class/input/event*"):
        if int(read(d + "/device/capabilities/sw").split()[-1], 16) & 2:  # SW_TABLET_MODE
            state = bytearray(8)
            with open("/dev/input/" + d.rsplit("/", 1)[1], "rb") as f:
                fcntl.ioctl(f, (2 << 30) | (8 << 16) | (0x45 << 8) | 0x1B, state)  # EVIOCGSW(8)
            return "yes" if state[0] & 2 else "no"
    return "no switch"


def measure(name, text, seconds):
    print(f"\n>>> {text}", flush=True)
    for s in range(seconds, 0, -1):
        if s % 5 == 0 or s <= 3:
            print(f"    {s}...", flush=True)
        time.sleep(1)
    samples = []
    for _ in range(10):
        time.sleep(0.1)
        samples.append([int(read(f"{sensor}/in_accel_{axis}_raw")) for axis in "xyz"])
    print(f"RESULT {name}: xyz={[round(sum(c) / 10) for c in zip(*samples)]} tablet_mode={tablet_mode()}\a", flush=True)


print("Follow each step and keep still until RESULT appears.")
measure("laptop", "Leave it open as a laptop, on the table.", 5)
measure("tablet-flat", "FOLD it completely and leave it on the table, screen up.", 15)
HOLD = "Hold it upright, screen towards you, with the HINGE "
measure("hinge-down", HOLD + "DOWN.", 12)
measure("hinge-left", HOLD + "on your LEFT.", 12)
measure("hinge-up", HOLD + "UP.", 12)
measure("hinge-right", HOLD + "on your RIGHT.", 12)
measure("laptop-again", "Open it again as a laptop, on the table.", 15)
