# Working with the new workbook controls

These examples target the source revision containing these changes. Check your installed build before using them. The Python editor and workbook MCP tools share the option names. For a complete working example of an extension manifest, see [the packaging tests](../tests/test_worksheet_viz_extensions.py).

## Choosing an API

| Goal | Where to start |
| --- | --- |
| Date windows, live lists, default values, manual order, total placement, filter initialization | [Parameters and table controls](parameter-and-table-controls.md) |
| Time intervals spanning two tables or multiple comparisons | [Physical Hyper joins](hyper-joins.md) |
| Subtotal-aware tooltips, box plots, named map layers and geometry detail | [Tooltips and marks](tooltip-and-mark-controls.md) |
| Source map controls a second map | Bind the viewport to a spatial parameter |
| Separate phone and desktop text | Override the phone layout |
| Animate one sheet, leave other sheets static | Configure each worksheet's animation settings |
| Add a chart extension inside a worksheet | Declare a worksheet extension and bind its slots |

## A working example with no external data

The sample creates a text table with a field-backed title. The mobile heading has its own label. A misspelled parameter or an unsupported control mode raises a validation error before the existing dashboard is replaced.

~~~python
from cwtwb import TWBEditor

e = TWBEditor("")
e.add_parameter("Period", "string", "A", domain_type="list", allowed_values=["A", "B"])
e.add_worksheet("Sales")
e.configure_chart("Sales", mark_type="Text", rows=["Category"], label="SUM(Sales)")
e.set_worksheet_rich_title("Sales", [{"text": "Total "}, {"field": "SUM(Sales)", "bold": True}])
e.configure_worksheet_style("Sales", animation_enabled=True, animation_duration=2)
e.add_dashboard("Board", layout={"type": "container", "children": [
    {"type": "text", "text": "Weekly performance"},
    {"type": "worksheet", "name": "Sales", "show_title": True},
    {"type": "paramctrl", "parameter": "Period", "mode": "compact"},
]})
e.enable_automatic_phone_layout(
    "Board", worksheet_heights={"Sales": 315},
    text_replacements={"Weekly performance": "Week"}, titled_worksheets=["Sales"],
)
e.save("board.twb")
~~~

Animation duration is in seconds. Disable an auxiliary worksheet's animation with `animation_enabled=False`. The field in a title must already occur on that sheet in the active data source. Dashboard text zones support static text and parameter runs. Put aggregate fields in the worksheet title. A text replacement needs an exact match in a single-run text zone. A height of `None` omits the sheet from the phone layout.

## Drive a second map from the current viewport

1. Create the parameter with `e.add_parameter("Bounds", "spatial", "POLYGON EMPTY", domain_type="any")`. Supply WKT for the intended initial view when the first state matters.
2. Configure a map worksheet named `District` and a second sheet that uses `[Parameters].[Bounds]` in a spatial calculation. Add the filter to the second sheet.
3. Place both sheets on `Board` and call `e.bind_map_viewport_parameter("Board", "District", "Bounds")`. A parameter has one writer. The editor checks that the source map belongs to this dashboard.

Configure the dashboard before binding its viewport. If the dashboard is removed and rebuilt, bind again. The [viewport tests](../tests/test_map_viewport.py) exercise replacement and reopening.

## Other controls

- Use `e.set_field_image_role("Photo", "url")` for a string dimension containing image URLs. An empty role clears the setting. Tableau needs access to the image host at display time.
- Use `e.set_shape_palette("Status", {"NULL": ":filled/circle"}, null_shape=":filled/diamond")` to keep a literal category distinct from the native missing value. PNG paths are supported too.
- Set a matching Pages shelf on every target sheet. Add a layout child such as `{"type": "currpage", "worksheets": ["Sales", "Profit"], "loop": True, "initial_page": 1}`. This creates one shared page control.
- Call `e.add_worksheet_extension(sheet, manifest, bindings, settings)` on a configured, single-pane sheet. The manifest accepts up to four custom slots and each binding is an ordered list of expressions already used by the worksheet. The editor validates the declared count, data and role constraints. Packaging a manifest does not grant a license, install an extension, or authorize its HTTPS origin on a Tableau site.

## Declarative builds

In a run-spec, put `image_role` on field properties, `null_shape` in a shape palette, and animation options inside the worksheet's `style`. Worksheets also accept `title_runs` and `viz_extension` (manifest, bindings and optional settings). On a dashboard, use `map_viewports` with a list of objects containing `worksheet_name` and `parameter_name`, and pass phone overrides in `automatic_phone_layout`. The same validation runs as for the Python methods.

## Dashboard starting state and downloads

After building a dashboard, select marks by their actual shelf fields and
the ordered values of bound columns. The saved selection belongs to one
dashboard viewpoint. Repeating the call replaces it. Use an empty list for
`values` to clear it. Use the same datasource that configured the sheet.

```python
e.add_worksheet("Sales")
e.configure_chart("Sales", columns=["Category"], rows=["SUM(Sales)"])
e.add_dashboard("Overview", worksheet_names=["Sales"])
e.set_dashboard_mark_selection(
    "Overview", "Sales", x_fields=["Category"], y_fields=[],
    columns=["Category"], values=[["Furniture"], ["Technology"]],
)
```

The workbook MCP tool has the same name. In a build specification, use
`mark_selections` on a dashboard and supply `worksheet_name` and the four lists
above. Use JSON scalar values and one item per column. Selection values must
match the data. The builder checks field bindings but does not query Tableau.

For a native download button, place this child in a dashboard layout.

```python
button = {
    "type": "download_button", "format": "pdf", "fixed_size": 55,
    "image_path": "icons/pdf.png", "tooltip": "Download PDF",
}
```

Formats are `image`, `pdf` and `powerpoint`. Supply a PNG as `image_path` or
inline `data_base64`. The icon travels with the TWBX. Export permissions and
the resulting download depend on the Tableau deployment.

For a spatial parameter action, pass `aggregation="collect"`,
`source_field="COLLECT(Geometry)"` and a spatial `target_parameter` to
`add_dashboard_action`. Bind the geometry on the source worksheet first.
The writer declares the target dependency even on a sheet that uses no
formula referencing the parameter. A clear value, if supplied, must be a
serialized geography.

## Pages slider

On a `currpage` layout node, use `show_slider=True` to allow scrubbing
through pages or `False` to hide the slider. Omit the key for Tableau's
default. This setting is independent of `loop` and `initial_page`.

## Ordered map paths

With `map_layer_mode="native"`, a Line or Polygon layer can bind an ordering
field in addition to geometry. For a route, use
`{"mark_type": "Line", "geometry": "Location", "detail": "Route", "path": "Stop number"}`.
Declare the stop number as an ordinal field. Other layers keep their own encodings.

## Shared date lines

When a chart has several layers on one continuous date axis, add each
year boundary once. This Python example uses the bundled sample fields.

```python
from cwtwb import TWBEditor

e = TWBEditor("")
month = "MONTHTRUNC(Order Date)"
e.add_worksheet("Trend")
e.configure_layered_chart(
    "Trend", columns=[month], rows=["SUM(Sales)", "SUM(Profit)"],
    panes=[{"axis": "SUM(Sales)", "mark_type": "Area"},
           {"axis": "SUM(Profit)", "mark_type": "Line"}],
    fold_axes=False,
)
e.add_reference_line(
    "Trend", axis_field=month, value_field=month,
    date_constant="2024-01-01", shared=True, label_type="custom", label="2024",
)
e.save("trend.twb")
```

Finish configuring the mark layers before adding shared lines. Tableau
stores the shared references in a leading pane without a mark layer ID.
The date uses the existing continuous shelf, so adding a boundary preserves
the level of detail. For one layer leave out `shared` and set `pane_index`.
The MCP tool `add_reference_line` accepts the same parameters. Provide
a calendar date in YYYY-MM-DD format or a numeric `constant` on its own
axis. Only constants can be shared.
