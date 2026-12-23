#!/usr/bin/python3
"""Patch this machine's own VBT so that i915 never blanks, sleeps, resets or powers off the DSI panel.

Usage: patch-vbt.py INPUT OUTPUT [--untested-panel] [--variant=NAME]
       patch-vbt.py INPUT --fingerprint

Only the sequences of panel 0 in BDB block 53 (MIPI sequence block, v3) are changed:
  DISPLAY_OFF, ASSERT_RESET, POWER_OFF -> emptied
  DEASSERT_RESET                       -> only its last step (reset line released), without the low pulse
Everything else, including the panel init commands, is kept byte for byte.
That is the "keep-alive" variant, the one that is installed. The others are only for tests/try-vbt.sh.
"""
import hashlib
import struct
import sys

DEASSERT_RESET, INIT, DISPLAY_OFF, ASSERT_RESET, POWER_OFF = 1, 2, 4, 5, 11
OP_GPIO = 3
END = b"\0"
# SHA-256 of the original panel 0 sequences -> where the fix was confirmed to work.
KNOWN_PANELS = {
    "ae816a84e813b1affa0dc0d9cd1f4ede3235f1598e97f83f3324e15af441ff1e": "Topton P8 (N100), BIOS 5.25 11/06/2023",
}


class Unsupported(Exception):
    pass


def need(condition, message):
    if not condition:
        raise Unsupported(message)


def u16(data, offset):
    return struct.unpack_from("<H", data, offset)[0]


def u32(data, offset):
    return struct.unpack_from("<I", data, offset)[0]


def find_blocks(vbt):
    """Offsets of every BDB block: {id: offset of its 3-byte header}."""
    need(vbt[:4] == b"$VBT", "not a VBT")
    bdb = u32(vbt, 28)
    need(vbt[bdb:bdb + 15] == b"BIOS_DATA_BLOCK", "no BIOS data block")
    offset, end, blocks = bdb + u16(vbt, bdb + 18), bdb + u16(vbt, bdb + 20), {}
    need(end <= len(vbt), "truncated VBT")
    while offset + 3 <= end:
        blocks.setdefault(vbt[offset], offset)
        # A v3 sequence block keeps its real size in a 32-bit field of its own.
        size = u16(vbt, offset + 1)
        if vbt[offset] == 53 and vbt[offset + 3] >= 3:
            size = u32(vbt, offset + 4)
        offset += 3 + size
    return bdb, blocks


def read_panel(vbt):
    """Return (bdb, block offset, block size, panel data size, sequences, tail)."""
    bdb, blocks = find_blocks(vbt)
    need(53 in blocks and 40 in blocks, "no MIPI sequence block (53) or LFP options block (40)")
    need(vbt[blocks[40] + 3] == 0, f"the active panel is {vbt[blocks[40] + 3]}, only panel 0 is supported")
    # Block 41 holds offsets into block 42: resizing 53 is only safe if 42 comes first.
    need(blocks.get(42, 0) < blocks[53], "unexpected block order")
    start = blocks[53] + 3
    need(vbt[start] == 3, f"sequence block version {vbt[start]}, only v3 is supported")
    total = u32(vbt, start + 1)
    need(vbt[start + 5] == 0, "the first sequence set is not for panel 0")
    size = u32(vbt, start + 6)
    data = vbt[start + 10:start + 10 + size]
    need(len(data) == size and 10 + size <= total, "truncated sequence block")
    sequences, i = [], 0
    while data[i]:
        n = u32(data, i + 1)
        need(i + 5 + n < size, "truncated sequence")
        sequences.append((data[i], data[i + 5:i + 5 + n]))
        i += 5 + n
    return bdb, start, total, size, sequences, data[i:]


def fingerprint(sequences):
    return hashlib.sha256(b"".join(bytes([k]) + struct.pack("<I", len(v)) + v for k, v in sequences)).hexdigest()


def last_gpio(sequence):
    """Last GPIO step of a v3 sequence (each step is: opcode, payload size, payload)."""
    i, found = 0, None
    while sequence[i]:
        step = sequence[i:i + 2 + sequence[i + 1]]
        if step[0] == OP_GPIO:
            found = step
        i += len(step)
    need(found is not None, "the reset sequence does not use a GPIO")
    return found


def keep_panel_alive(kind, sequence):
    if kind in (DISPLAY_OFF, ASSERT_RESET, POWER_OFF):
        return END
    if kind == DEASSERT_RESET:
        return last_gpio(sequence) + END
    return sequence


def no_reset(kind, sequence):
    """Like keep_panel_alive, but the panel still gets its display off and sleep commands."""
    return sequence if kind == DISPLAY_OFF else keep_panel_alive(kind, sequence)


def delay(ms):
    return b"\x02\x04" + struct.pack("<I", ms * 1000)


def extra_reset(kind, sequence):
    """Reset the panel again, with the DSI lanes already active, right before the init commands."""
    if kind != INIT:
        return sequence
    low, high = bytes([OP_GPIO, 3, 0, 0, 0]), bytes([OP_GPIO, 3, 0, 0, 1])
    return delay(10) + low + delay(20) + high + delay(120) + sequence


def soft_reset(kind, sequence):
    """Send DCS soft reset (0x01) on page 0 before the init commands."""
    if kind != INIT:
        return sequence
    return bytes([1, 6, 0, 0x15, 2, 0, 0xE0, 0, 1, 5, 0, 5, 1, 0, 1]) + delay(120) + sequence


VARIANTS = {"keep-alive": keep_panel_alive, "no-reset": no_reset,
            "extra-reset": extra_reset, "soft-reset": soft_reset}


def rebuild(vbt, change):
    bdb, start, total, size, sequences, tail = read_panel(vbt)
    data = b"".join(bytes([k]) + struct.pack("<I", len(new)) + new
                    for k, new in ((k, change(k, v)) for k, v in sequences)) + tail
    delta = len(data) - size
    block = (vbt[start:start + 1] + struct.pack("<I", total + delta) + vbt[start + 5:start + 6]
             + struct.pack("<I", len(data)) + data + vbt[start + 10 + size:start + total])
    out = bytearray(vbt[:start] + block + vbt[start + total:])
    if u16(vbt, start - 2) == total:
        struct.pack_into("<H", out, start - 2, total + delta)
    struct.pack_into("<H", out, 24, u16(vbt, 24) + delta)
    struct.pack_into("<H", out, bdb + 20, u16(vbt, bdb + 20) + delta)
    return bytes(out)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    flags = {a for a in sys.argv[1:] if a.startswith("--")}
    variant = next((f[10:] for f in flags if f.startswith("--variant=")), "keep-alive")
    flags = {f for f in flags if not f.startswith("--variant=")}
    if variant not in VARIANTS:
        sys.exit(f"patch-vbt: unknown variant {variant}; use one of: {', '.join(VARIANTS)}")
    if len(args) != (1 if "--fingerprint" in flags else 2) or flags - {"--fingerprint", "--untested-panel"}:
        sys.exit(__doc__)
    with open(args[0], "rb") as f:
        vbt = f.read()
    try:
        sequences = read_panel(vbt)[4]
        fp = fingerprint(sequences)
        if "--fingerprint" in flags:
            print(fp, KNOWN_PANELS.get(fp, "(unknown panel)"))
            return
        need(rebuild(vbt, lambda k, v: v) == vbt, "self-check failed: cannot rebuild this VBT unchanged")
        missing = {DEASSERT_RESET, DISPLAY_OFF, ASSERT_RESET, POWER_OFF} - {k for k, _ in sequences}
        need(not missing, f"expected sequences are missing: {sorted(missing)}")
        need(fp in KNOWN_PANELS or "--untested-panel" in flags,
             f"this panel has not been tested (fingerprint {fp})")
        patched = rebuild(vbt, VARIANTS[variant])
        need(patched != vbt, "nothing to change: is this VBT already patched?")
    except Unsupported as e:
        sys.exit(f"patch-vbt: {e}")
    except (IndexError, struct.error):
        sys.exit("patch-vbt: malformed VBT")
    with open(args[1], "wb") as f:
        f.write(patched)
    print("Panel:", KNOWN_PANELS.get(fp, f"UNTESTED, fingerprint {fp}"))


if __name__ == "__main__":
    main()
