"""Embedded PNG shape assets and native categorical shape palettes."""

import base64
import copy
import json
import math
import struct
from pathlib import Path

from lxml import etree


def set_shape_palette(
    editor, field: str, shapes: dict[str, str], palette: str = "Custom", *, null_shape: str | None = None
) -> str:
    """Map categories or measures to built-in symbols and embedded PNG files."""
    if (
        not isinstance(palette, str)
        or not palette.strip()
        or any(c in palette for c in "/\\")
    ):
        raise ValueError("palette must be a nonempty name without path separators")
    if not isinstance(shapes, dict) or (not shapes and null_shape is None):
        raise ValueError("shapes must be a nonempty category-to-PNG-path dictionary")
    from .native_encodings import _instance, _instance_element
    registry = copy.deepcopy(editor.field_registry)
    registry.set_unknown_field_policy(allow_unknown_fields=False)
    members = {}
    measure_mode = field == "Measure Names"
    info = None if measure_mode else registry._find_field(field)
    if info is not None and (info.role != "dimension" or info.field_type not in {"nominal", "ordinal"}):
        raise ValueError("Shape palettes require categorical dimension fields")
    assets = {}
    mappings = []
    entries = list(shapes.items())
    if null_shape is not None:
        if measure_mode:
            raise ValueError("Measure Names cannot contain a null member")
        entries.append((None, null_shape))
    for pos, (value, filename) in enumerate(entries):
        if (pos < len(shapes) and not isinstance(value, str)) or not isinstance(filename, str):
            raise TypeError("Shape category keys and file paths must be strings")
        if pos == len(shapes):
            bucket = "%null%"
        elif measure_mode:
            try:
                measure = _instance(registry, value)
            except KeyError as exc:
                raise ValueError(f"Unrecognized measure {value!r}") from exc
            if measure.ci_type != "quantitative":
                raise ValueError("Measure Names shape members must resolve to measures")
            if measure.instance_name in members:
                raise ValueError("Duplicate measure in shape palette")
            members[measure.instance_name] = measure
            bucket = json.dumps(registry.resolve_full_reference(measure.instance_name))
        elif info.datatype == "string":
            bucket = json.dumps(value, ensure_ascii=False)
        elif info.datatype == "boolean":
            if value.lower() not in {"true", "false"}:
                raise ValueError("Boolean shape categories must be true or false")
            bucket = value.lower()
        elif info.datatype in {"integer", "real"}:
            number = float(value)
            if not math.isfinite(number) or (
                info.datatype == "integer" and not number.is_integer()
            ):
                raise ValueError("Numeric shape categories must be finite")
            bucket = str(int(number)) if info.datatype == "integer" else str(number)
        else:
            raise ValueError("Unsupported shape category datatype")
        if filename in {
            ":filled/circle", ":filled/square", ":filled/diamond",
            ":filled/asterisk", ":filled/times", "plus",
        }:
            mappings.append((bucket, filename))
            continue
        path = Path(filename)
        data = path.read_bytes()
        if (
            len(data) < 45
            or data[:8] != b"\x89PNG\r\n\x1a\n"
            or data[12:16] != b"IHDR"
            or data[-8:-4] != b"IEND"
        ):
            raise ValueError("Shape files must contain complete PNG images")
        width, height = struct.unpack(">II", data[16:24])
        if not width or not height:
            raise ValueError("PNG dimensions must be positive")
        name = f"{palette}/{path.name}"
        if name in assets and assets[name] != data:
            raise ValueError("Distinct PNG assets must have distinct file names")
        assets[name] = data
        mappings.append((bucket, name))
    field_name = "[:Measure Names]" if measure_mode else registry.parse_expression(field).instance_name
    datasource = editor._datasource
    external = editor.root.find("external")
    if external is None:
        external = etree.SubElement(editor.root, "external")
    embedded = external.find("shapes")
    if embedded is None:
        embedded = etree.SubElement(external, "shapes")
    # Reject ambiguous global asset names before altering any XML.
    for name, data in assets.items():
        prior = next(
            (n for n in embedded.findall("shape") if n.get("name") == name), None
        )
        if prior is not None and base64.b64decode(prior.text or "") != data:
            raise ValueError(f"An embedded shape already uses '{name}'")
    for name, data in assets.items():
        if not any(n.get("name") == name for n in embedded.findall("shape")):
            etree.SubElement(embedded, "shape", name=name).text = base64.b64encode(
                data
            ).decode("ascii")
    if not measure_mode:
        members[field_name] = registry.parse_expression(field)
    for ci in members.values():
        if not datasource.xpath("./column-instance[@name=$name]", name=ci.instance_name):
            anchor = next((datasource.find(tag) for tag in
                           ("group", "layout", "style", "semantic-values", "date-options", "object-graph")
                           if datasource.find(tag) is not None), None)
            node = _instance_element(ci)
            if anchor is None:
                datasource.append(node)
            else:
                anchor.addprevious(node)
    style = datasource.find("style")
    if style is None:
        style = etree.Element("style")
        anchor = next(
            (
                datasource.find(tag)
                for tag in ("semantic-values", "date-options", "object-graph")
                if datasource.find(tag) is not None
            ),
            None,
        )
        if anchor is None:
            datasource.append(style)
        else:
            anchor.addprevious(style)
    rule = style.find("style-rule[@element='mark']")
    if rule is None:
        rule = etree.SubElement(style, "style-rule", element="mark")
    for existing in list(rule.findall("encoding")):
        if (
            existing.get("attr") == "shape"
            and existing.get("field") == field_name
        ):
            rule.remove(existing)
    encoding = etree.SubElement(
        rule,
        "encoding",
        attr="shape",
        field=field_name,
        type="shape",
    )
    for value, name in mappings:
        mapping = etree.SubElement(encoding, "map", to=name)
        etree.SubElement(mapping, "bucket").text = value
    return f"Configured {len(mappings)} shapes for '{field}'"
