"""Native dynamic parameter references and worksheet ordering controls."""

from __future__ import annotations

import copy
import json
import math
from datetime import date, datetime

from lxml import etree


def parameter_bindings(
    editor, datatype, domain_type, source_field, default_value_field
):
    """Resolve real datasource columns, never aggregated worksheet instances."""
    if source_field is not None and domain_type not in {"list", "range"}:
        raise ValueError("source_field requires a list or range domain")
    if (
        source_field is not None
        and domain_type == "range"
        and datatype not in {"integer", "real", "date", "datetime"}
    ):
        raise ValueError("A dynamic range needs a numeric or date field")
    registry = copy.copy(editor.field_registry)
    registry.set_unknown_field_policy(allow_unknown_fields=False)
    bindings = {}
    for key, field in (
        ("source-field", source_field),
        ("default-value-field", default_value_field),
    ):
        if field is None:
            continue
        if not isinstance(field, str) or not field.strip() or "].[" in field:
            raise ValueError(f"{key} must name a column of the active datasource")
        try:
            info = registry._find_field(field)
        except KeyError as exc:
            raise ValueError(f"Unknown {key} column {field!r}") from exc
        if info.datatype != datatype:
            raise ValueError(f"{key} datatype must match the parameter ({datatype})")
        if info.is_table_calculation or info.calculation_class == "set":
            raise ValueError(f"{key} cannot refer to a set or a table calculation")
        bindings[key] = registry.resolve_full_reference(info.local_name)
    return bindings


def member_literal(value, datatype):
    """Encode a scalar as a Tableau member, keeping NULL distinct from empty text."""
    if value is None:
        return "%null%"
    if datatype == "string":
        if not isinstance(value, str):
            raise TypeError("String field members must be strings")
        return json.dumps(value, ensure_ascii=False)
    if datatype == "boolean":
        if not isinstance(value, bool):
            raise TypeError("Boolean field members must be booleans")
        return "true" if value else "false"
    if datatype in {"integer", "real"}:
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
        ):
            raise ValueError("Numeric members must be finite numbers")
        if datatype == "integer" and int(value) != value:
            raise ValueError("Integer members cannot be fractional")
        return str(int(value)) if value == int(value) else str(value)
    if datatype in {"date", "datetime"}:
        if not isinstance(value, str):
            raise TypeError("Date members must be ISO strings")
        if datatype == "date":
            return f"#{date.fromisoformat(value).isoformat()}#"
        parsed = datetime.fromisoformat(value)
        if parsed.tzinfo is not None:
            raise ValueError("Use a timezone-free Tableau datetime")
        return f"#{parsed.isoformat(sep=' ')}#"
    raise ValueError(f"Unsupported member datatype: {datatype}")


def replace_sort(view, column, tag):
    """Replace only this dimension's existing shelf or field sort."""
    for parent in list(view.findall("shelf-sorts")):
        for old in list(parent):
            if old.get("dimension-to-sort") == column:
                parent.remove(old)
        if not len(parent):
            view.remove(parent)
    for old in list(view):
        if old.tag in {"manual-sort", "computed-sort"} and old.get("column") == column:
            view.remove(old)
    anchor = next((v for v in view if v.tag in ("slices", "aggregation")), None)
    if anchor is None:
        view.append(tag)
    else:
        anchor.addprevious(tag)


def set_manual_sort(editor, worksheet_name, field, members, direction):
    if direction not in ("ASC", "DESC"):
        raise ValueError("Sort direction must be ASC or DESC")
    if not isinstance(members, list) or not members:
        raise ValueError("members must be a nonempty ordered list")
    if not isinstance(field, str) or not field.strip():
        raise ValueError("field must be a worksheet expression")
    view = editor._find_worksheet(worksheet_name).find("table/view")
    registry = copy.copy(editor.field_registry)
    registry.set_unknown_field_policy(allow_unknown_fields=False)
    try:
        ci = registry.parse_expression(field)
        info = registry._find_field(ci.column_local_name)
    except KeyError as exc:
        raise ValueError("Unknown manual sort field") from exc
    if ci.ci_type not in {"nominal", "ordinal"} or view is None:
        raise ValueError(
            "Manual sorting requires a discrete field on a configured sheet"
        )
    if not any(
        instance.get("name") == ci.instance_name
        for dep in view.findall("datasource-dependencies")
        if dep.get("datasource") == editor._datasource.get("name")
        for instance in dep.findall("column-instance")
    ):
        raise ValueError("Sort field must already be in this view")
    column = registry.resolve_full_reference(ci.instance_name)
    tag = etree.Element("manual-sort", column=column, direction=direction)
    dictionary = etree.SubElement(tag, "dictionary")
    from .field_registry import _TEMPORAL_DERIVATIONS

    datatype = "integer" if ci.derivation in _TEMPORAL_DERIVATIONS else info.datatype
    encoded = [member_literal(value, datatype) for value in members]
    if len(set(encoded)) != len(encoded):
        raise ValueError("Manual sort members must be unique")
    for value in encoded:
        etree.SubElement(dictionary, "bucket").text = value
    editor._ensure_manifest_entry("SortTagCleanup")
    replace_sort(view, column, tag)
    return f"Sorted {field} by {len(encoded)} members on {worksheet_name}"


def set_total_position(editor, worksheet_name, rows, columns):
    if rows is None and columns is None:
        raise ValueError("Supply rows or columns")
    if rows not in (None, "top", "bottom") or columns not in (None, "left", "right"):
        raise ValueError("rows must be top or bottom and columns must be left or right")
    table = editor._find_worksheet(worksheet_name).find("table")
    if table is None or table.find("rows") is None or table.find("cols") is None:
        raise ValueError("Configure the worksheet before positioning totals")
    if rows is not None:
        table.find("rows").set("onTop", str(rows == "top").lower())
    if columns is not None:
        table.find("cols").set("onLeft", str(columns == "left").lower())
    return f"Positioned worksheet totals on {worksheet_name}"


def set_dashboard_mark_selection(editor, dashboard_name, worksheet_name, x_fields, y_fields, columns, values):
    """Set initial mark tuples on a dashboard viewpoint, using existing instances."""
    window = editor._find_window(dashboard_name, window_class="dashboard")
    viewpoint = next((node for node in window.findall("viewpoints/viewpoint")
                      if node.get("name") == worksheet_name), None) if window is not None else None
    if viewpoint is None:
        raise ValueError("Worksheet is not a viewpoint on this dashboard")
    sheet = editor._find_worksheet(worksheet_name)
    table = sheet.find("table")
    registry = copy.copy(editor.field_registry)
    registry.allow_unknown_fields = False
    available = {
        f"[{dep.get('datasource')}].{ci.get('name')}"
        for dep in table.findall("view/datasource-dependencies")
        for ci in dep.findall("column-instance")
    }

    def fields(expressions, shelf=None):
        if not isinstance(expressions, list):
            raise ValueError("Selection fields must be lists")
        refs = []
        for field in expressions:
            if not isinstance(field, str) or not field.strip():
                raise ValueError("Selection fields must be nonempty expressions")
            ci = registry.parse_expression(field)
            ref = registry.resolve_full_reference(ci.instance_name)
            if ref not in available or (shelf and ref not in (table.findtext(shelf) or "")):
                raise ValueError(f"Field is not bound to this view or shelf: {field}")
            if ref in refs:
                raise ValueError(f"Duplicate field in selection: {field}")
            refs.append(ref)
        return refs

    xs = fields(x_fields, "cols")
    ys = fields(y_fields, "rows")
    keys = fields(columns)
    if not keys or not isinstance(values, list):
        raise ValueError("Supply nonempty columns and a list of tuples")
    collection = etree.Element("selection-collection")
    tuples = etree.SubElement(collection, "tuple-selection")
    seen = set()
    for row in values:
        if not isinstance(row, (list, tuple)) or len(row) != len(keys):
            raise ValueError("Each selection row must match the column count")
        if any(value is not None and type(value) not in (str, int, float, bool) for value in row):
            raise ValueError("Selection values must be JSON scalars")
        encoded = tuple(json.dumps(value, ensure_ascii=False, allow_nan=False) for value in row)
        if encoded in seen:
            raise ValueError("Duplicate selection row")
        seen.add(encoded)
        record = etree.SubElement(tuples, "tuple-reference")
        desc = etree.SubElement(record, "tuple-descriptor")
        pane = etree.SubElement(desc, "pane-descriptor")
        for parent, name, refs in [(pane, "x-fields", xs), (pane, "y-fields", ys),
                                   (desc, "columns", keys)]:
            group = etree.SubElement(parent, name)
            for ref in refs:
                etree.SubElement(group, "field").text = ref
        data = etree.SubElement(record, "tuple")
        for value in encoded:
            etree.SubElement(data, "value").text = value
    old = viewpoint.find("selection-collection")
    if old is not None:
        viewpoint.remove(old)
    if values:
        viewpoint.append(collection)
    return f"Saved {len(values)} initial marks on {worksheet_name}"
