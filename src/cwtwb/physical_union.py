"""Physical UNION ALL for same-schema sheets in a local Excel workbook."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from copy import deepcopy
from pathlib import Path
from typing import TYPE_CHECKING

from lxml import etree

from .connections import (
    _excel_grid_origin,
    _infer_excel_datatype,
    _list_excel_sheet_names,
    _read_excel_column_formats,
    _read_excel_sheet_rows,
)

if TYPE_CHECKING:
    from .twb_editor import TWBEditor


def set_excel_union_connection(
    editor: TWBEditor,
    filepath: str | Path,
    sheets: Sequence[str],
    *,
    name: str = "Union",
    datatypes: Mapping[str, str] | None = None,
) -> str:
    """Bind the active datasource to an Excel UNION ALL before adding views.

    Sheets must have identical, non-empty column names in the same order.
    Tableau supplies the Sheet and Table Name fields for row provenance.
    Use datatypes to override inference for ambiguous Excel values.
    """
    if isinstance(sheets, str) or len(sheets) < 2 or len(set(sheets)) != len(sheets):
        raise ValueError("Specify at least two distinct Excel sheets")
    if not name.strip() or any(ch in name for ch in "[]") or name in sheets:
        raise ValueError("Choose a nonempty, distinct union name without brackets")
    filename = str(Path(filepath).resolve(strict=True))
    available = _list_excel_sheet_names(filename)
    if any(not sheet or sheet not in available for sheet in sheets):
        raise ValueError("Unknown Excel sheet in union")

    grids = []
    headers = []
    values = []
    for sheet in sheets:
        _, rows = _read_excel_sheet_rows(filename, sheet)
        if not rows or any(not isinstance(h, str) or not h.strip() for h in rows[0]):
            raise ValueError(f"Missing column name in sheet {sheet!r}")
        if not headers:
            headers = list(rows[0])
            folded = {h.casefold() for h in headers}
            if len(folded) != len(headers) or folded & {"sheet", "table name"}:
                raise ValueError("Duplicate or reserved union column name")
            if any(h.strip() != h or "[" in h or "]" in h for h in headers):
                raise ValueError("Column names cannot contain brackets or outer spaces")
            values = [[] for _ in headers]
        elif list(rows[0]) != headers:
            raise ValueError(f"Header mismatch in sheet {sheet!r}")
        for row in rows[1:]:
            for index, value in enumerate(row):
                if value is not None:
                    values[index].append(value)
        grids.append(_excel_grid_origin(rows))

    overrides = dict(datatypes or {})
    if set(overrides) - set(headers) or set(overrides.values()) - {
        "string",
        "integer",
        "real",
        "boolean",
        "date",
        "datetime",
    }:
        raise ValueError("Unknown column or datatype in Excel union")
    formats = _read_excel_column_formats(filename, sheets[0])
    fields = [
        {
            "name": header,
            "datatype": overrides.get(header)
            or _infer_excel_datatype(header, values[i], formats.get(i, "")),
        }
        for i, header in enumerate(headers)
    ]
    schema = fields + [
        {"name": h, "datatype": "string"} for h in ("Sheet", "Table Name")
    ]
    editor.set_excel_connection(filename, sheet_name=name, fields=schema)
    source = editor._datasource
    # Store directory separately so the TWBX serializer removes the local path.
    excel = source.find("connection/named-connections/named-connection/connection")
    excel.set("directory", Path(filename).parent.as_posix())
    excel.set("filename", Path(filename).name)
    relation = source.find("connection[@class='federated']/relation")
    connection = relation.get("connection")
    union = etree.Element("relation", name=name, type="union", all="true")
    columns = etree.SubElement(union, "columns", header="yes", outcome="2")
    for field in schema:
        etree.SubElement(columns, "column", **field)
    for sheet, grid in zip(sheets, grids):
        escaped = sheet.replace("'", "''")
        table = etree.SubElement(
            union,
            "relation",
            connection=connection,
            name=sheet,
            table=f"['{escaped}$']",
            type="table",
        )
        columns = etree.SubElement(
            table, "columns", gridOrigin=grid, header="yes", outcome="2"
        )
        for ordinal, field in enumerate(fields):
            etree.SubElement(columns, "column", ordinal=str(ordinal), **field)

    relation.getparent().replace(relation, union)
    for mirror in source.findall("object-graph/objects/object/properties/relation"):
        mirror.getparent().replace(mirror, deepcopy(union))
    editor._reinit_fields()
    return f"Configured Excel union {name!r} over {len(sheets)} sheets"
