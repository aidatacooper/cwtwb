"""Resolve field bindings in the context of one configured Tableau pane."""

from __future__ import annotations

from ..blending import _source


def tooltip_target(editor, worksheet, pane_index, layer_name):
    """Resolve a named native map layer by title and the source of its encodings."""
    panes = worksheet.findall("table/panes/pane")
    if layer_name is None:
        if pane_index is None:
            pane_index = 0
        if type(pane_index) is not int or pane_index < 0:
            raise ValueError("pane_index must be zero or greater")
        if pane_index >= len(panes):
            raise ValueError(
                f"Worksheet '{worksheet.get('name')}' has {len(panes)} pane(s); "
                f"pane_index={pane_index} is out of range."
            )
        return panes[pane_index], editor._datasource

    if pane_index is not None:
        raise ValueError("Specify either layer_name or pane_index, not both")
    if not isinstance(layer_name, str) or not layer_name.strip():
        raise ValueError("layer_name must be a nonempty native map layer name")
    group = worksheet.find("table/panes")
    if group is None or group.get("customization-axis") != "layer":
        raise ValueError("layer_name requires a native map")
    matches = [p for p in panes if p.get("generated-title") == layer_name]
    if len(matches) != 1:
        raise ValueError(f"Expected exactly one native map layer named {layer_name!r}")
    pane = matches[0]
    sources = {
        ref[1:].split("].[", 1)[0]
        for ref in pane.xpath("encodings/*/@column")
        if ref.startswith("[") and "].[" in ref and not ref.startswith("[Parameters].")
    }
    if not sources:
        # A constant-only mark has no field encodings. An independent map
        # cannot safely infer its data source from the active editor source.
        sources = {
            ref for ref in worksheet.xpath("table/view/datasource-dependencies/@datasource")
            if ref != "Parameters"
        }
    if len(sources) != 1:
        raise ValueError(f"Cannot resolve a unique datasource for layer {layer_name!r}")
    return pane, _source(editor, sources.pop())


def subtotal_reference(registry, binding, pane, ci):
    """Use the visual-total variant of this exact expression on the current pane."""
    head, separator, suffix = ci.instance_name.rpartition(":")
    if not separator:
        return None
    for node in binding.findall("column-instance"):
        total = node.get("visual-totals")
        if not total or node.get("column") != ci.column_local_name:
            continue
        # Do not confuse SUM with AVG, or ordinary measures with table calcs.
        if node.get("name") != f"{head}:vt{total.lower()}:{suffix}":
            continue
        ref = registry.resolve_full_reference(node.get("name"))
        if any(item.get("column") == ref for item in pane.findall("encodings/*")):
            return ref
        if ref in (pane.get("x-axis-name"), pane.get("y-axis-name")):
            return ref
        table = pane.getparent().getparent()
        if any(ref in (table.findtext(key) or "") for key in ("rows", "cols")):
            return ref
    return None
