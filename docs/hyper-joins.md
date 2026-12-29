# Hyper joins and relationships

Use `set_hyper_join_connection` to form a single row set from two tables in
the `Extract` schema of one local Hyper file. Install `tableauhyperapi` for
schema inspection. A physical match can repeat rows and inflate totals.
Check the intended row grain before aggregating.

## Employee days

```python
from cwtwb import TWBEditor

editor = TWBEditor("")
editor.set_hyper_join_connection(
    "roster.hyper",
    left="Staff",
    right="Calendar",
    conditions=[
        {"left": "team", "op": "=", "right": "team"},
        {"left": "hire", "op": "<=", "right": "day"},
        {"left": "term", "op": ">=", "right": "day", "left_if_null": "today"},
    ],
)
editor.add_worksheet("Headcount")
editor.configure_chart("Headcount", mark_type="Bar", columns=["day"], rows=["COUNTD(id)"])
editor.save("headcount.twbx")
```

The join includes both boundary dates. Tableau evaluates
`IFNULL([Staff].[term], TODAY())` for an open employment interval.
The packaged workbook retains the original Hyper file. The builder does
not generate a prejoined extract.

- Use `join_type="inner"` (default) or `"left"` to retain unmatched left rows.
- Each condition compares two physical fields using `=`, `<>`, `<`, `<=`,
  `>` or `>=`. Conditions combine with AND. Types must match. Spatial
  comparisons are unsupported and booleans allow only `=` or `<>`.
- `left_if_null` and `right_if_null` accept `"today"` on date fields only.
  Omit the option for normal null semantics. Arbitrary SQL is unsupported.
- For a self-join, supply distinct `left_alias` and `right_alias`. A repeated
  field such as `team` on the right becomes `team (Calendar)` in worksheets.
  Use `field_overrides={"Calendar.team": {"caption": "Schedule team"}}`
  to customize the display name. Physical field names stay unchanged.

## Automation

The MCP tool `set_hyper_join_connection` accepts the same arguments as Python.
For run-spec use `type: "hyper_join"` and `path` in the connection object.

```json
{
  "connection": {
    "type": "hyper_join",
    "path": "sales.hyper",
    "left": "Orders",
    "right": "Products",
    "join_type": "left",
    "conditions": [{"left": "product_id", "op": "=", "right": "id"}]
  }
}
```

## Logical relationships

To preserve independent grains use `set_hyper_connection(..., tables=...,
relationships=...)` or run-spec `type: "hyper"`. Each table has a `name`
and optional physical `table`. Each relationship requires `left`, `right`
and a nonempty `keys` list of physical field pairs. An explicit
`"operator": "="` is optional. Unsupported operators and unknown relationship
options raise `ValueError` before the workbook changes.
