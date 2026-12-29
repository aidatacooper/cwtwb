"""Automatic phone layouts derived entirely from the default dashboard."""

from __future__ import annotations

import copy
from lxml import etree


def copy_default_device_layout(editor, dashboard_name, device_name="Phone"):
    """Keep default geometry and identities in a custom Phone or Tablet layout."""
    if device_name not in {"Phone", "Tablet"}:
        raise ValueError("device_name must be Phone or Tablet")
    dashboard = editor.root.find(f"dashboards/dashboard[@name='{dashboard_name}']")
    if dashboard is None:
        raise ValueError("Dashboard does not exist")
    zones = dashboard.find("zones")
    if zones is None or not zones.findall("zone"):
        raise ValueError("A device layout requires a populated default dashboard")
    layouts = dashboard.find("devicelayouts")
    if layouts is None:
        layouts = etree.SubElement(dashboard, "devicelayouts")
    previous = layouts.find(f"devicelayout[@name='{device_name}']")
    if previous is not None:
        layouts.remove(previous)
    device = etree.SubElement(layouts, "devicelayout", name=device_name)
    # A custom device layout without its own size inherits the default canvas.
    # IDs remain shared with dashboard actions, toggle buttons and visibility.
    device.append(copy.deepcopy(zones))
    return f"Copied default layout to '{device_name}' for '{dashboard_name}'"


def enable_automatic_phone_layout(
    editor, dashboard_name, worksheet_height=280, worksheet_heights=None, *,
    text_replacements=None, titled_worksheets=None
):
    """Stack dashboard leaves. A null height omits only that worksheet on Phone."""
    if (
        isinstance(worksheet_height, bool)
        or not isinstance(worksheet_height, int)
        or worksheet_height <= 0
    ):
        raise ValueError("worksheet_height must be a positive integer")
    dashboard = editor.root.find(f"dashboards/dashboard[@name='{dashboard_name}']")
    if dashboard is None:
        raise ValueError("Dashboard does not exist")
    default_height = int(dashboard.find("size").get("maxheight", "800"))
    leaves = [
        zone for zone in dashboard.findall("zones//zone") if zone.find("zone") is None
    ]
    leaves.sort(key=lambda zone: (int(zone.get("y", 0)), int(zone.get("x", 0))))
    if not leaves:
        raise ValueError(
            "An automatic phone layout requires a populated default dashboard"
        )
    def is_worksheet(node):
        kind = node.get("type-v2", node.get("type", ""))
        return bool(node.get("name")) and kind in {"NONE", "", "worksheet"}

    overrides = {} if worksheet_heights is None else worksheet_heights
    if not isinstance(overrides, dict):
        raise ValueError("worksheet_heights must be a mapping of sheet names to heights")
    present = {node.get("name") for node in leaves if is_worksheet(node)}
    for name, height in overrides.items():
        if not isinstance(name, str) or name not in present:
            raise ValueError(f"Unknown worksheet in dashboard: {name!r}")
        if height is not None and (
            isinstance(height, bool) or not isinstance(height, int) or height <= 0
        ):
            raise ValueError("Each worksheet height must be a positive integer or None")

    if text_replacements is not None and (
        not isinstance(text_replacements, dict)
        or not all(isinstance(k, str) and isinstance(v, str) for k, v in text_replacements.items())
    ):
        raise ValueError("text_replacements requires string keys and values")
    if titled_worksheets is not None and (
        not isinstance(titled_worksheets, list) or not all(isinstance(n, str) for n in titled_worksheets)
    ):
        raise ValueError("titled_worksheets must be a list of worksheet names")
    replacements = text_replacements or {}
    titles = set(titled_worksheets or ())
    matched_text, matched_titles = set(), set()
    children = []
    for original in leaves:
        clone = copy.deepcopy(original)
        if is_worksheet(clone):
            height = overrides.get(clone.get("name"), worksheet_height)
            if height is None:
                continue
            if clone.get("name") in titles:
                clone.attrib.pop("show-title", None)
                matched_titles.add(clone.get("name"))
        else:
            if clone.get("type-v2", clone.get("type")) == "text":
                runs = clone.findall("formatted-text/run")
                if len(runs) == 1 and runs[0].text in replacements:
                    matched_text.add(runs[0].text)
                    runs[0].text = replacements[runs[0].text]
            height = max(24, round(default_height * int(clone.get("h", 0)) / 100000))
        clone.set("fixed-size", str(height))
        clone.set("is-fixed", "true")
        children.append((clone, height))
    if missing := (titles - matched_titles) | (replacements.keys() - matched_text):
        raise ValueError(f"Phone overrides match no default object: {sorted(missing)}")
    if not children:
        raise ValueError("At least one object must remain on the phone layout")
    height = sum(size for _, size in children) + 16
    layouts = dashboard.find("devicelayouts")
    if layouts is None:
        layouts = etree.SubElement(dashboard, "devicelayouts")
    previous = layouts.find("devicelayout[@name='Phone']")
    if previous is not None:
        layouts.remove(previous)
    phone = etree.SubElement(
        layouts, "devicelayout", name="Phone", **{"auto-generated": "true"}
    )
    etree.SubElement(
        phone,
        "size",
        maxheight=str(height),
        minheight=str(height),
        **{"sizing-mode": "vscroll"},
    )
    zones = etree.SubElement(phone, "zones")
    used_ids = [
        int(zone.get("id"))
        for zone in dashboard.findall("zones//zone")
        if zone.get("id", "").isdigit()
    ]
    first_id = max(used_ids, default=0) + 1
    basic = etree.SubElement(
        zones,
        "zone",
        id=str(first_id),
        x="0",
        y="0",
        w="100000",
        h="100000",
        **{"type-v2": "layout-basic"},
    )
    flow = etree.SubElement(
        basic,
        "zone",
        id=str(first_id + 1),
        x="0",
        y="0",
        w="100000",
        h="100000",
        param="vert",
        **{"type-v2": "layout-flow"},
    )
    offset = 8
    for clone, size in children:
        clone.attrib.update(
            {
                "x": "0",
                "y": str(round(offset / height * 100000)),
                "w": "100000",
                "h": str(round(size / height * 100000)),
            }
        )
        flow.append(clone)
        offset += size
    return f"Enabled automatic phone layout for '{dashboard_name}' from {len(children)} default objects"
