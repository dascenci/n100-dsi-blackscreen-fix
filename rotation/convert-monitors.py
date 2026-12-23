#!/usr/bin/python3
"""Adapt GNOME's monitors.xml when the kernel starts (or stops) declaring that the DSI-1 panel is mounted sideways.

Usage: convert-monitors.py declared|undeclared INPUT OUTPUT
  declared:   800x1280 + "right" becomes 1280x800 without rotation
  undeclared: the opposite
Scale, position and external monitors are kept. Entries already in the wanted form are not touched.
"""
import sys
import xml.etree.ElementTree as ET

ROTATIONS = ["normal", "left", "upside_down", "right"]
MOUNTING = 3

if len(sys.argv) != 4 or sys.argv[1] not in ("declared", "undeclared"):
    sys.exit(__doc__)
declared = sys.argv[1] == "declared"
tree = ET.parse(sys.argv[2])
for logical in tree.getroot().iter("logicalmonitor"):
    if [c.text for c in logical.findall("monitor/monitorspec/connector")] != ["DSI-1"]:
        continue
    width, height = logical.find("monitor/mode/width"), logical.find("monitor/mode/height")
    transform = logical.find("transform")
    if (int(width.text) > int(height.text)) == declared:
        continue
    if transform is not None and transform.findtext("flipped") == "yes":
        continue
    width.text, height.text = height.text, width.text
    old = transform.findtext("rotation", "normal") if transform is not None else "normal"
    new = ROTATIONS[(ROTATIONS.index(old) + (-MOUNTING if declared else MOUNTING)) % 4]
    if new == "normal":
        if transform is not None:
            logical.remove(transform)
        continue
    if transform is None:
        transform = ET.Element("transform")
        logical.insert(list(logical).index(logical.find("monitor")), transform)
        ET.SubElement(transform, "rotation")
        ET.SubElement(transform, "flipped").text = "no"
    transform.find("rotation").text = new
ET.indent(tree)
tree.write(sys.argv[3], encoding="unicode")
with open(sys.argv[3], "a") as f:
    f.write("\n")
