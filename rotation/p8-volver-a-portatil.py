#!/usr/bin/python3
"""After login or when leaving tablet mode, GNOME may leave the panel in its native (portrait) orientation.
This helper restores the rotation saved in monitors.xml and the laptop-mode layout. It does nothing in tablet mode.
Usage: no arguments = keep watching; --now = straighten the screen once and exit."""
import os
import sys
import xml.etree.ElementTree as ET
from gi.repository import Gio, GLib

NAME, PATH = "org.gnome.Mutter.DisplayConfig", "/org/gnome/Mutter/DisplayConfig"

def read_cmdline():
    with open("/proc/cmdline") as f:
        return f.read()

# The panel is mounted sideways (270 degrees = 3). If the kernel already declares it, GNOME counts from there.
MOUNTING = 3
DECLARED = MOUNTING if "panel_orientation=right_side_up" in read_cmdline() else 0
LAPTOP = (MOUNTING - DECLARED) % 4   # rotation GNOME must use in laptop mode if none is saved
TEMPORARY = 1       # does not write monitors.xml
RETRY_MS = 700    # between retries, and to catch late changes made by GNOME
LEAVE_MS = 50     # leaving tablet mode: GNOME has already applied its rotation when the signal arrives
STARTUP_MS = 15000  # after login, also fix late changes made by GNOME
ROTATIONS = {"normal": 0, "left": 1, "upside_down": 2, "right": 3}


def chosen_rotation(connectors, builtin):
    """Panel rotation saved by the user in GNOME for this set of monitors; LAPTOP if there is none."""
    try:
        root = ET.parse(os.path.join(GLib.get_user_config_dir(), "monitors.xml")).getroot()
    except (OSError, ET.ParseError):
        return LAPTOP
    for conf in root.findall("configuration"):
        if {c.text for c in conf.findall("logicalmonitor/monitor/monitorspec/connector")} != set(connectors):
            continue
        for l in conf.findall("logicalmonitor"):
            if builtin in [c.text for c in l.findall("monitor/monitorspec/connector")]:
                g = ROTATIONS.get(l.findtext("transform/rotation", "normal"), 0)
                if l.findtext("transform/flipped") == "yes":
                    return g + 4
                # A landscape mode (1280x800) was saved with the mounting declared; a portrait one, without it.
                width = int(l.findtext("monitor/mode/width", "0"))
                height = int(l.findtext("monitor/mode/height", "0"))
                return (g + (MOUNTING if width > height else 0) - DECLARED) % 4
    return LAPTOP


def current_rotation(layout, builtin):
    return next((l[3] for l in layout if any(c == builtin for c, _ in l[5])), None)


def wanted_rotation(layout, builtin):
    return chosen_rotation([c for l in layout for c, _ in l[5]], builtin)


class Helper:
    def __init__(self):
        self.p = Gio.DBusProxy.new_for_bus_sync(Gio.BusType.SESSION, 0, None, NAME, PATH, NAME, None)
        self.saved = None
        self.pending = 0
        self.starting = False
        self.tablet = self.managed()

    def managed(self):
        v = self.p.get_cached_property("PanelOrientationManaged")
        return bool(v and v.unpack())

    def state(self):
        serial, monitors, logical, props = self.p.call_sync("GetCurrentState", None, 0, 5000, None).unpack()
        modes, builtin, color = {}, None, {}
        for (con, *_), mode_list, mp in monitors:
            modes[con] = next((m[0] for m in mode_list if m[6].get("is-current")), None)
            color[con] = mp.get("color-mode")
            if mp.get("is-builtin"):
                builtin = con
        layout = [(x, y, scale, rotation, primary, tuple((m[0], modes[m[0]]) for m in mons))
                for x, y, scale, rotation, primary, mons, _ in logical]
        return serial, layout, builtin, props, color

    def save(self):
        if self.tablet or self.pending:
            return
        _, layout, builtin, _, _ = self.state()
        rotation = current_rotation(layout, builtin)
        if rotation is None:
            return
        if rotation == wanted_rotation(layout, builtin):
            self.saved = layout
        elif self.starting:
            self.pending = GLib.timeout_add(RETRY_MS, self.attempt, 3)

    def end_startup(self):
        self.starting = False
        return False

    def restore(self):
        serial, layout, builtin, props, color = self.state()
        if current_rotation(layout, builtin) is None:
            return  # internal screen is off
        monitors = lambda d: sorted(m for l in d for m in l[5])
        if self.saved and monitors(self.saved) == monitors(layout):
            new = self.saved
        else:
            g = wanted_rotation(layout, builtin)
            new = [(*l[:3], g, *l[4:]) if any(c == builtin for c, _ in l[5]) else l for l in layout]
        if new == layout:
            return
        def mprops(c):
            return {} if color.get(c) is None else {"color-mode": GLib.Variant("u", color[c])}
        logical = [(x, y, e, g, pr, [(c, m, mprops(c)) for c, m in ms]) for x, y, e, g, pr, ms in new]
        op = {"layout-mode": GLib.Variant("u", props["layout-mode"])} if props.get("supports-changing-layout-mode") else {}
        self.p.call_sync("ApplyMonitorsConfig",
                         GLib.Variant("(uua(iiduba(ssa{sv}))a{sv})", (serial, TEMPORARY, logical, op)), 0, 5000, None)
        print("Screen restored to laptop orientation.", flush=True)

    def leave_tablet(self):
        self.attempt(0)
        self.pending = GLib.timeout_add(RETRY_MS, self.attempt, 3)  # second pass in case GNOME changes something later
        return False

    def attempt(self, left):
        self.pending = 0
        if self.tablet:
            return False
        try:
            self.restore()
        except GLib.Error as e:
            print(f"Failed ({left} retries left): {e.message}", file=sys.stderr, flush=True)
            if left:
                self.pending = GLib.timeout_add(RETRY_MS, self.attempt, left - 1)
        return False

    def on_properties(self, _p, _changed, _inv):
        now = self.managed()
        if now == self.tablet:
            return
        self.tablet = now
        if self.pending:
            GLib.source_remove(self.pending)
            self.pending = 0
        if not now:
            self.pending = GLib.timeout_add(LEAVE_MS, self.leave_tablet)

    def on_signal(self, _p, _sender, name, _args):
        if name == "MonitorsChanged":
            try:
                self.save()
            except GLib.Error as e:
                print(e.message, file=sys.stderr, flush=True)


a = Helper()
if "--now" in sys.argv:
    a.restore()
else:
    a.starting = True
    GLib.timeout_add(STARTUP_MS, a.end_startup)
    try:
        a.save()
    except GLib.Error as e:
        print(e.message, file=sys.stderr, flush=True)
    a.p.connect("g-properties-changed", a.on_properties)
    a.p.connect("g-signal", a.on_signal)
    GLib.MainLoop().run()
