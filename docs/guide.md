# cwtwb Guide

This page collects the detailed documentation that does not belong in the README.

## Python API

### From two CSV rows to an editable workbook

Use a fresh virtual environment with Python 3.12 and Git. This pins the source used for the WOW benchmark. Run the example in an empty folder because it writes `orders.csv` and `orders.twb`.

```sh
python -m pip install "git+https://github.com/aidatacooper/cwtwb.git@e4328dee326d842ef9b12fc2f1a0f682ad97578f"
```

```python
from pathlib import Path
from cwtwb import TWBEditor

orders = Path("orders.csv").resolve()
orders.write_text("Item,Note,Units\nA,First,6\nB,Second,9\n", encoding="utf-8")

book = TWBEditor("")
book.clear_worksheets()
book.set_csv_connection(str(orders))
book.add_worksheet("Orders")
book.configure_chart("Orders", mark_type="Bar", rows=["Item"],
                     columns=["SUM(Units)"], tooltip=["Note"])
book.configure_custom_tooltip("Orders", [{"text": "Order: "}, {"field": "Note"}])
book.set_worksheet_caption("Orders", "Units by item")
book.save("orders.twb")
```

Open the **Orders** worksheet in Tableau Desktop. Expect A = 6 and B = 9. Hover over A to check for **Order: First**. The TWB references the CSV by absolute path. If you move the files, reconnect the CSV. Local schema checks cannot confirm a rendered tooltip.

### Native workbook controls

The following Python methods also have matching MCP tools. In an MCP session, configure the workbook first and pass the named arguments without the Python editor object.

| Method | When to use it |
| --- | --- |
| `configure_custom_tooltip` | Add the field to the tooltip shelf first. Use the bare field name in a run and set `pane_index` for layered marks. |
| `set_worksheet_caption` · `set_field_label_style` | Use `runs` for formatted captions. Field labels have their own font, color and alignment. |
| `add_shared_filter` · `set_computed_sort` | Share a filter across views or rank a dimension by a measure. Check both selection and reset. |
| `add_area_annotation` | Identify the axes and specify bounds in data coordinates. |
| `add_background_image` · `configure_density_palette` | Match image edges to the X and Y ranges. Check a known point before interpreting density. |
| `enable_automatic_phone_layout` | Set a default sheet height and override individual sheets with `worksheet_heights`. Preview on a narrow screen. |

The [tooltip regression test](../tests/test_custom_tooltip_instance.py) checks that the tooltip run references the correct field in the pane. See the [MCP implementations](../src/cwtwb/mcp/tools_workbook.py) for parameter defaults.

### Dynamic sets, compound colors and native reference bands

`add_set("Selected", "Dynamic dimension", use_all=True)` selects the live
dimension domain, including values introduced by parameter changes. It cannot
be combined with explicit `members` or top-N ranking.

```python
editor.set_compound_color_palette(
    ["Measure Names", "AGG(Is Positive)"],
    [{"values": ["SUM(Value)", True], "color": "#245c36"},
     {"values": ["SUM(Value)", False], "color": "#84394a"}],
)
editor.configure_worksheet_style(
    "Plot", size_style={"type": "catsize", "field": "Measure Names",
                       "min_size": 0.8, "max_size": 1},
)
editor.add_reference_band(
    "Plot", axis_field="SUM(Value)", lower_value=10, upper_value=20,
    fill_color="#f5f5f5", upper_label="High range",
)
```

Compound mappings use ordered typed tuples. Measure Names members are public
measure expressions, boolean members are booleans, and categorical strings are
escaped as Tableau literals. Reference bands use an already configured
quantitative axis; scope, pane, fill and endpoint labels are explicit. Categorical
size ranges preserve measure ordering; `rangesize` remains the default.
MCP exposes the same public APIs. Run-spec accepts top-level `sets` and
`compound_color_palettes`, plus worksheet `reference_bands`; worksheet style
entries accept the same `size_style` dictionary.

### As Python Library

Use `TWBEditor(...)` to start from a template and rebuild workbook content. Use `TWBEditor.open_existing(...)` when you want to keep existing worksheets and dashboards and reconfigure a sheet in place.

```python
from cwtwb.twb_editor import TWBEditor

editor = TWBEditor("")  # "" uses the built-in Superstore template
editor.clear_worksheets()
editor.add_calculated_field("Profit Ratio", "SUM([Profit])/SUM([Sales])")

editor.add_worksheet("Sales by Category")
editor.configure_chart(
    worksheet_name="Sales by Category",
    mark_type="Bar",
    rows=["Category"],
    columns=["SUM(Sales)"],
)

editor.add_worksheet("Segment Pie")
editor.configure_chart(
    worksheet_name="Segment Pie",
    mark_type="Pie",
    color="Segment",
    wedge_size="SUM(Sales)",
)

editor.add_dashboard(
    dashboard_name="Overview",
    worksheet_names=["Sales by Category", "Segment Pie"],
    layout="horizontal",
)

editor.save("output/my_workbook.twb")
```

### Advanced Authoring API

The same editor surface supports Tableau semantics that normally require
multiple manual Desktop steps. Use `add_hierarchy`, `add_set`,
`enable_domain_completion`, and `configure_subtotals` for datasource and
table-calculation semantics; use `add_reference_line`,
`configure_layered_chart`, and `configure_multi_column_table` for advanced
worksheet construction. Dashboard interactions use `add_dashboard_action`
for filter, highlight, URL, navigation, and parameter actions, and
`add_dashboard_set_action` for set actions.

Advanced datasource and encoding primitives include native intersections of
same-grain dynamic sets, discrete aggregate headers, per-pane Pie wedges, and
physical Hyper field metadata overrides:

```python
editor.add_combined_set(
    "Profitable Top Products",
    ["Profitable Products", "Top Products"],
    operator="intersection",
)
editor.configure_chart(
    "Headers",
    mark_type="Text",
    rows=["DISCRETE(SUM(Sales))"],
)
editor.set_hyper_connection(
    "data.hyper",
    field_overrides={
        "Week": {"role": "dimension", "field_type": "ordinal"},
        "Tasks.created_at": {"caption": "Created At"},
    },
)
```

Layered Pie panes accept `wedge_size` as a field expression or as
`"Multiple Values"` together with pane-local `measure_values`. Text charts
also honor `color_map`.

Each operation is also available to MCP clients. Before using a composition,
agents can call `list_capabilities` or `describe_capability` to confirm its
support level and read `cwtwb://skills/chart_builder` or
`cwtwb://skills/dashboard_designer` for the expected authoring sequence.

### Rich Labels on Existing Panes

`configure_custom_label(worksheet_name, runs, *, pane_index=0)` sets formatted
mark labels after a chart has been configured. Every run defines either literal
`text` or a public `field` expression. Supported native rich attributes are
`fontsize`, `fontname`, `fontcolor`, `fontalignment`, `bold`, `italic`, and
`underline`; field runs also accept a literal `prefix`. A separate newline run
uses Tableau's paragraph separator. Existing pane table-calculation instances,
including explicit addressing contexts, and existing tooltips are preserved.
The active datasource must match the worksheet. Pane indices count every pane
from zero, including a native dual-axis default pane; its first visible axis is
therefore normally index 1.

```python
editor.configure_custom_label(
    "Monthly Calendar",
    [
        {"field": "Month Name", "fontsize": 16, "fontcolor": "#898989"},
        {"text": "\n"},
        {"field": "Monthly Hours", "fontsize": 16},
        {"text": "\n"},
        {"text": "HOURS", "fontsize": 9},
    ],
    pane_index=1,
)
```

MCP exposes the same operation. A run-spec worksheet accepts `custom_labels`
entries containing `runs` and optional `pane_index`, applied after its chart and
blend configuration. Invalid runs, unknown fields and invalid pane indices
leave the worksheet unchanged.

### Clone and Refactor an Existing Worksheet

Use worksheet clone/refactor when you want to duplicate an existing visual module and rebind only the cloned worksheet to a different core measure. This is especially useful for KPI cards such as turning a Sales KPI worksheet into an independent Profit KPI worksheet while preserving the original sheet.

```python
from cwtwb.twb_editor import TWBEditor

editor = TWBEditor.open_existing("examples/worksheet_refactor_kpi_profit/5 KPI Design Ideas (2).twb")

editor.clone_worksheet("1. KPI", "1. KPI Profit")
editor.apply_worksheet_refactor("1. KPI Profit", {"Sales": "Profit"})
editor.set_worksheet_hidden("1. KPI Profit", hidden=False)

editor.save("output/kpi_profit_clone.twb")
```

Available worksheet-refactor helpers:

- `clone_worksheet(source_worksheet, target_worksheet)`
- `preview_worksheet_refactor(worksheet_name, replacements)`
- `apply_worksheet_refactor(worksheet_name, replacements)`
- `set_worksheet_hidden(worksheet_name, hidden=True)`

`apply_worksheet_refactor(...)` now also performs a worksheet-local identity normalization pass for generic Tableau `Calculation_*` fields. This stabilizes pill labels after clone-and-replace workflows and returns `post_process` evidence describing renamed calculation identities and worksheet-local rewrite maps.

### Cloud Validation

After saving a workbook, prefer `validate_workbook_api` for Tableau Cloud/Server REST API validation without publishing. Use `upload_workbook` only when you explicitly need publish/openability evidence, `.twbx` package validation, a workbook ID, or a screenshot.

**Setup:**

```bash
pip install "cwtwb[validate]"
cp .env.example .env  # Fill in your Tableau Cloud PAT credentials
```

Credentials can also be selected at runtime with `env_path`, `TABLEAU_ENV_FILE`,
or a `.env` file next to the workbook being validated. Explicit `env_path`
has the highest priority for one-off validation calls, so MCP users do not
need to edit server configuration or restart the server to switch credentials.

**Python API:**

```python
from cwtwb.validate import TableauUploader

uploader = TableauUploader(env_path="project/.env")

# REST API semantic validation without publishing
result = uploader.validate("output/my_workbook.twb", validation_level="semantic")
print(result.success, result.valid)

# Publish only when you need openability evidence, TWBX validation, or screenshots
result = uploader.upload("output/my_workbook.twb", data_path="data.xlsx")
print(result.success, result.workbook_url)

# Optional: screenshot for human review
if result.success:
    screenshot = uploader.screenshot(result.workbook_id, output_dir="output/validation")
    print(screenshot.path)
```

**MCP Tools:**

```
validate_workbook_api(twb_path="output/my.twb", validation_level="semantic")
validate_workbook_api(twb_path="output/my.twb", env_path="project/.env")
upload_workbook(twb_path="output/my.twb", data_path="data.xlsx")
screenshot_workbook(workbook_id="xxx", output_dir="output/validation", env_path="project/.env")
```

### Working with Packaged Workbooks (.twbx)

`.twbx` files are ZIP archives that bundle the workbook XML together with data extracts (`.hyper`) and image assets. cwtwb reads and writes them transparently:

```python
from cwtwb.twb_editor import TWBEditor

# Open a packaged workbook — extracts and images are preserved automatically
editor = TWBEditor.open_existing("workbooks/MyDashboard.twbx")

# Make changes as usual
editor.add_calculated_field("Profit Ratio", "SUM([Profit])/SUM([Sales])")

# Save as .twbx — re-bundles the updated .twb with the original extracts/images
editor.save("output/MyDashboard_v2.twbx")

# Or extract just the XML when the packaged format isn't needed
editor.save("output/MyDashboard_v2.twb")
```

A plain `.twb` can also be packaged:

```python
editor = TWBEditor("src/cwtwb/references/empty_template.twb")
# ...
editor.save("output/superstore.twbx")  # produces a single-entry ZIP with the .twb inside
```

## MCP Reference

### Stable Agent Contract

The cwtwb MCP server is designed for direct tool calls through the connected MCP client. Agents should not try to invoke cwtwb through ad-hoc terminal commands such as:

```bash
mcp list-tools cwtwb
mcp call cwtwb create_workbook '{"name": "Example"}'
gh api /orgs/.../mcp/servers/cwtwb/tools
```

Those commands are not part of cwtwb, and most user machines do not have an `mcp` CLI installed. If a client cannot see tools such as `create_workbook`, `list_fields`, `add_worksheet`, or `save_workbook`, the correct fix is to reconnect/restart the MCP client and verify the server config, not to invent a shell command.

Recommended diagnostic order:

1. Confirm the server starts: `uvx cwtwb` or `uvx --from cwtwb cwtwb-mcp`
2. Confirm the MCP client config points to the same command
3. Fully restart the client so it reloads the tool surface
4. Ask the client to list available MCP tools/resources from its own MCP UI or tool interface
5. Read `cwtwb://tool-surface` and `cwtwb://skills/index`

`uv cache clean` only clears package artifacts. It can help when an old wheel is being reused, but it does not repair a stale Claude/Cursor/VSCode MCP tool registry.

### Field Expression Inputs

Chart and dashboard field inputs expect user-facing field names or Tableau expressions, not generated XML references copied from another workbook. Use `Sales`, `SUM(Sales)`, `Category`, or `MONTH(Order Date)`.

Do not pass Tableau column-instance names such as `[sum:Sales:qk]`, `[avg:Calculation_ABC:qk]`, `[none:Category:nk]`, `[mn:Order Date:ok]`, `[sum:Sales:qk:1]`, or datasource-qualified variants like `[federated.xxx].[sum:Profit:qk]`. Those are output tokens created inside a `.twb`; cwtwb rejects them so agents cannot accidentally double-wrap or re-register internal fields when using reference workbooks.

### MCP Resources

| Resource | Purpose |
|---|---|
| `cwtwb://tool-surface` | Stable tool call order, save semantics, and client usage rules |
| `cwtwb://skills/index` | Lists phase-specific cwtwb authoring skills |
| `cwtwb://skills/data_quality` | Local schema triage and field-fit guidance before authoring |
| `cwtwb://skills/governance` | Local naming and metadata conventions |
| `cwtwb://skills/synthetic_data` | Safe sample-data strategy and connection guidance |
| `cwtwb://skills/design_advisor` | Audience-aware dashboard design specification guidance |
| `cwtwb://skills/metric_blueprint` | Decision-ready metric contract guidance |
| `cwtwb://skills/calculation_builder` | Tableau calculation syntax and calculated-field guidance |
| `cwtwb://skills/chart_builder` | Chart selection and encoding guidance |
| `cwtwb://skills/dashboard_designer` | Dashboard layout and composition guidance |
| `cwtwb://skills/formatting` | Formatting and styling guidance |
| `cwtwb://skills/validation` | Validation workflow guidance |
| `cwtwb://skills/quality_review` | Evidence-aware design and maintainability review guidance |
| `cwtwb://skills/documentation` | Workbook handoff and metric documentation guidance |
| `file://docs/tableau_all_functions.json` | Tableau calculation function reference |
| `cwtwb://profiles/index` | Dataset profile index, when profiles are configured |

Compatibility aliases are provided for common guessed resource names:

```text
cwtwb://docs/manual-editing
cwtwb://docs/tool-surface
```

These aliases exist to keep less disciplined clients from stopping on an `Unknown resource` error. New documentation and prompts should use the canonical resources above.

### MCP Tools

| Tool | Description |
|---|---|
| `create_workbook` | Load a `.twb` or `.twbx` template and initialize a rebuild-from-template workspace |
| `open_workbook` | Open an existing `.twb` or `.twbx` and keep its worksheets and dashboards for editing |
| `list_fields` | List all available dimensions and measures |
| `list_worksheets` | List worksheet names in the active workbook |
| `list_dashboards` | List dashboards and the worksheet zones they reference |
| `add_parameter` | Add an interactive parameter for what-if analysis |
| `add_calculated_field` | Add a calculated field with Tableau formula |
| `remove_calculated_field` | Remove a previously added calculated field |
| `clone_worksheet` | Clone an existing worksheet and its worksheet window |
| `preview_worksheet_refactor` | Preview worksheet-scoped field rewrites before mutating the workbook |
| `apply_worksheet_refactor` | Apply worksheet-scoped field rewrites while preserving the original worksheet |
| `add_worksheet` | Add a new blank worksheet |
| `configure_chart` | Configure chart type and field mappings |
| `configure_map_selection` | Configure the Drive Time tool on a map worksheet and its dashboard viewpoints |
| `configure_layered_chart` | Configure independent mark panes, including pane-local Pie `wedge_size` and Measure Values |
| `add_combined_set` | Combine same-grain native sets with `union` or `intersection` |
| `configure_worksheet_style` | Apply worksheet-level styling: background color, axis/grid/border visibility |
| `configure_dual_axis` | Configure a dual-axis chart composition |
| `configure_chart_recipe` | Configure a showcase recipe chart such as `lollipop`, `donut`, `butterfly`, or `calendar` |
| `add_dashboard` | Create a dashboard combining worksheets, text and named Web Page layout nodes |
| `add_dashboard_action` | Add dashboard actions; URL actions accept a named `target_web_zone` |
| `set_worksheet_caption` | Set or clear a worksheet caption using plain text |
| `set_worksheet_hidden` | Hide or unhide a worksheet by updating its worksheet window metadata |
| `generate_layout_json` | Build and validate an interactive structured dashboard flexbox layout JSON before writing it |
| `list_capabilities` | Show cwtwb's declared support boundary |
| `describe_capability` | Explain whether a chart or feature is core, advanced, recipe, or unsupported |
| `analyze_twb` | Analyze a `.twb` file against the capability catalog; output includes both the full capability breakdown and the capability gap triage summary |
| `diff_template_gap` | Summarize the non-core gap of a template |
| `validate_workbook` | Validate a workbook against the official Tableau TWB XSD schema (version-aware 2026.1/2026.2) |
| `validate_workbook_api` | Validate a `.twb` via Tableau Cloud/Server REST API without publishing (requires `cwtwb[validate]`) |
| `set_excel_connection` | Configure the datasource to use a local Excel workbook and register fields from the selected sheet |
| `set_mysql_connection` | Configure the datasource to use a local MySQL connection |
| `set_tableauserver_connection` | Configure connection to an online Tableau Server |
| `set_hyper_connection` | Configure a local Hyper extract, with optional physical-field caption, role, and field-type overrides |
| `save_workbook` | Save the workbook as `.twb` (plain XML) or `.twbx` (ZIP with bundled extracts and images) |
| `upload_workbook` | Publish `.twb`/`.twbx` to Tableau Cloud for explicit openability evidence, `.twbx` validation, or screenshots (requires `cwtwb[validate]`) |
| `screenshot_workbook` | Capture a view image from a workbook published by `upload_workbook` (requires `cwtwb[validate]`) |

For independent map data sources, Drive Time settings and embedded-page routing,
see [Map and Web Page authoring](map-and-web-authoring.md), available since 0.29.0a3.

In 0.29.0a4, layered pane `mark_style={"mark-line-pattern": "dashed"}` and
worksheet `pane_mark_style` automatically receive the `PatternedLineMarks`
document declaration on save. `solid` and `dotted` also receive the declaration.
Opening an existing workbook reconciles this feature declaration too.
Layered pane `tooltip` fields are deduplicated against that pane's axis and
shared shelf fields. A measure used only by another pane's axis still receives
an explicit tooltip binding in the requesting pane.

Important save semantics for agents:

- `save_workbook(output_path=...)` is the only default MCP tool that writes the active in-memory workbook to disk.
- `validate_workbook()` validates the active in-memory workbook or an existing file, but it does not save or export anything.
- `validate_workbook_api()` performs Tableau Cloud/Server REST API syntactic or semantic validation without publishing. Prefer it for default `.twb` cloud validation.
- `upload_workbook()` publishes the workbook; use it only for explicit publish/openability evidence, `.twbx` validation, or screenshots.
- `analyze_twb(file_path=...)` requires an existing `.twb` or `.twbx` path. For a newly generated workbook, call `save_workbook` first, then call `analyze_twb` on the saved path.
- Migration tools are for repointing existing workbooks to new datasources; they are not a substitute for saving the active workbook.

### MCP Prompts

The default MCP entrypoint currently registers no prompts. This is intentional: the default server is optimized for direct tool calling through the workbook engineering surface.

## Capability Model

### Core primitives

These are the stable building blocks the project should continue to promise:

- **Bar**
- **Line**
- **Area**
- **Pie**
- **Map**
- **Text** / KPI cards
- Parameters and calculated fields
- Basic dashboard composition

### Advanced patterns

These are supported, but they are higher-level compositions or interaction features rather than the default surface area:

- **Scatterplot**
- **Heatmap**
- **Tree Map**
- **Bubble Chart**
- **Dual Axis** — `mark_color_1/2`, `color_map_1`, `reverse_axis_1`, `hide_zeroline`, `synchronized`
- **Table Calculations** — `RANK_DENSE`, `RUNNING_SUM`, `WINDOW_SUM` via `add_calculated_field(table_calc="Rows")`
- **KPI Difference badges** — `MIN(1)` dummy axis + `axis_fixed_range` + `color_map` + `customized_label`
- **Donut (via extra_axes)** — multi-pane Pie + white circle using `configure_dual_axis(extra_axes=[...])`; supports `color_map` for `:Measure Names` palette
- **Rich-text labels** — `configure_chart(label_runs=[...])` for multi-style KPI cards and dynamic titles with inline field values
- **Advanced worksheet styling** — `configure_worksheet_style` supports pane-level cell/datalabel/mark styles, per-field label/cell/header formats, axis tick control, tooltip disabling, and all Tableau visual noise suppressions
- **Row dimension header suppression** — `configure_worksheet_style(hide_row_label="FieldName")`
- Dashboard zone primitives beyond worksheet/layout: **Text**, **Empty**, **Filter**, **ParamCtrl**, **Color Legend**
- Declarative text zones with multi-run rich text (`runs=[...]`) for title/KPI placeholder layouts
- Dashboard filter, highlight, URL, and go-to-sheet actions
- Worksheet captions
- Declarative JSON layout workflows
- Dashboard zone title control via `show_title: false` in layout dicts

### Recipes and showcase patterns

These can be generated today, but they should be treated as recipes or examples rather than first-class promises:

- **Donut**
- **Lollipop**
- **Bullet**
- **Bump**
- **Butterfly**
- **Calendar**

Recipe charts are intentionally exposed through a single `configure_chart_recipe` tool so the public MCP surface does not grow one tool at a time for every showcase pattern.

This distinction matters because `cwtwb` is not trying to become a chart zoo or compete with Tableau's own conversational analysis tooling. The project is strongest when it provides a reliable, automatable workbook generation layer.

### Capability-first workflow

When you are not sure whether something belongs in the stable SDK surface:

1. Use `list_capabilities` to inspect the declared boundary
2. Use `describe_capability` to check a specific chart, encoding, or feature
3. Use `analyze_twb` or `diff_template_gap` before chasing a showcase template

This keeps new feature work aligned with the project's real product boundary instead of with whatever happens to appear in a sample workbook.

## Validation and Layouts

### Built-in Validation

#### Structural validation

`save()` automatically validates the TWB XML before publishing the final file:

- **Fatal errors** such as missing `<workbook>` or `<datasources>` raise `TWBValidationError`
- **Warnings** such as missing `<view>` or `<panes>` are logged but do not block saving
- The workbook is first written to a same-directory temporary file, then parsed back from disk
- The saved `.twb` or packaged `.twbx` is checked against the Tableau TWB XSD when the vendored schema is available
- For `.twb` output, Tableau Cloud/Server REST API semantic validation also runs when `.env` credentials are configured and the server supports it
- Strict XSD errors raise `TWBValidationError`; known Tableau compatibility warnings remain non-fatal
- The final output path is replaced only after the temporary file passes validation
- Validation can be disabled with `editor.save("output.twb", validate=False)` or `editor.save("output.twbx", validate=False)`

#### XSD schema validation

`TWBEditor.validate_schema()` checks the workbook against the official Tableau TWB XSD schema with version-aware 2026.1/2026.2 support. Source checkouts use `vendor/tableau-document-schemas/`; installed packages, including `uvx cwtwb`, use the packaged copy under `cwtwb/vendor/`:

```python
result = editor.validate_schema()
print(result.to_text())
# PASS  Workbook is valid against Tableau TWB XSD schema
# — or —
# FAIL  Schema validation failed (2 error(s)):
#   * Element 'workbook': Missing child element(s)...

result.valid          # bool
result.errors         # list[str] — lxml error messages
result.schema_available  # False only if neither the packaged nor source schema is available
```

The same check is available as an MCP tool:

```text
validate_workbook()                       # validate current open workbook in memory
validate_workbook(file_path="out.twb")    # validate a file on disk (.twb or .twbx)
```

When called directly, `validate_workbook` still returns a PASS/WARN/FAIL text summary. During `save()`, strict XSD errors are fail-closed and block the final output file; known Tableau compatibility warnings are reported but do not block saving.

### Dashboard Layouts

| Layout | Description |
|---|---|
| `vertical` | Stack worksheets top to bottom |
| `horizontal` | Place worksheets side by side |
| `grid-2x2` | 2x2 grid layout for up to four worksheets |
| `dict` or `.json` path | Declarative custom layouts for more complex dashboards |

Custom layouts can be built programmatically using a nested `layout` dictionary or via `generate_layout_json` for MCP workflows.

Use the canonical layout tree shape for nested dashboards:

```json
{
  "type": "container",
  "direction": "horizontal",
  "children": [
    {"type": "worksheet", "name": "Sidebar", "fixed_size": 160},
    {
      "type": "container",
      "direction": "vertical",
      "children": [
        {"type": "worksheet", "name": "Header", "fixed_size": 80},
        {"type": "worksheet", "name": "Main Chart", "weight": 1}
      ]
    }
  ]
}
```

For compatibility with older MCP prompts and generated JSON files, `add_dashboard` also accepts legacy container aliases and normalizes them recursively: `{"type": "horizontal", "children": [...]}` and `{"type": "vertical", "children": [...]}`. Unknown layout node types now raise a clear error instead of silently creating an empty dashboard zone.

### Hyper-Backed Example

The `examples/hyper_and_new_charts.py` example uses the `Sample - EU Superstore.hyper` extract bundled directly in the package (`src/cwtwb/references/`) and resolves the physical `Orders_*` table via Tableau Hyper API before switching the workbook connection. No repository clone is needed — install with `pip install "cwtwb[examples]"` and run directly.

## Workbook Migration

cwtwb includes a migration subsystem for switching an existing `.twb` to a new datasource — for example, repointing a workbook built on one Excel file to a different Excel with a different schema, or migrating between language variants of the same dataset.

### How It Works

Migration is a multi-step workflow. Each explicit step is available as both an MCP tool and a Python function:

```text
1. inspect_target_schema   →  Scan the target Excel and list its columns
2. profile_twb_for_migration  →  Inventory which fields the workbook uses
3. propose_field_mapping   →  Match source fields to target columns (fuzzy)
4. preview_twb_migration   →  Dry-run: show what would change, blockers/warnings
5. apply_twb_migration     →  Write the migrated .twb + JSON reports
```

`migrate_twb_guided` remains available as a Python convenience wrapper that runs steps 2-5 in sequence and pauses automatically when only low-confidence field matches remain, returning a `warning_review_bundle` for human review before proceeding. It is not registered as a default MCP tool, keeping the MCP surface explicit and predictable.

### Python Example

```python
from cwtwb.migration import migrate_twb_guided_json
import json

# One-call guided migration
result = migrate_twb_guided_json(
    file_path="workbooks/SalesDashboard.twb",
    target_source="data/new_data_source.xlsx",
    output_path="output/SalesDashboard_migrated.twb",
)
bundle = json.loads(result)

if bundle["status"] == "warning_review_required":
    # Inspect low-confidence matches and confirm or override them
    print(bundle["warning_review_bundle"])
    # Re-run with confirmed mappings
    result = migrate_twb_guided_json(
        file_path="workbooks/SalesDashboard.twb",
        target_source="data/new_data_source.xlsx",
        output_path="output/SalesDashboard_migrated.twb",
        mapping_overrides={"Old Field Name": "New Column Name"},
    )
```

### MCP Tool Example

When using cwtwb as an MCP server, an AI agent can run the explicit workflow:

```text
inspect_target_schema(target_source="data/new_data_source.xlsx")
→ returns column list and data types

profile_twb_for_migration(
    file_path="workbooks/SalesDashboard.twb",
    target_source="data/new_data_source.xlsx"
)
→ inventories source fields and workbook scope

propose_field_mapping(
    file_path="workbooks/SalesDashboard.twb",
    target_source="data/new_data_source.xlsx"
)
→ proposes source-to-target field mappings

preview_twb_migration(
    file_path="workbooks/SalesDashboard.twb",
    target_source="data/new_data_source.xlsx"
)
→ returns blockers, warnings, and planned rewrites

apply_twb_migration(
    file_path="workbooks/SalesDashboard.twb",
    target_source="data/new_data_source.xlsx",
    output_path="output/SalesDashboard_migrated.twb"
)
→ writes the migrated workbook and reports
```

### Output Files

A completed migration writes three files:

| File | Contents |
|---|---|
| `<output>.twb` | Migrated workbook with rewritten field references |
| `migration_report.json` | Per-field status: mapped / warning / blocked |
| `field_mapping.json` | Final source→target field mapping for audit |

### Scope Parameter

`scope="workbook"` migrates all worksheets. Pass a worksheet name to limit migration to a single sheet.

### Self-Contained Example

`examples/migrate_workflow/` contains a template `.twb`, the original Superstore Excel, a target Chinese-locale Superstore Excel, and a runnable script:

```bash
python examples/migrate_workflow/test_migration_workflow.py
```

## Development

### Project Structure

```text
cwtwb/
|-- src/cwtwb/
|   |-- __init__.py
|   |-- capability_registry.py
|   |-- config.py
|   |-- charts/
|   |-- connections.py
|   |-- dashboard_actions.py
|   |-- dashboard_dependencies.py
|   |-- dashboard_layouts.py
|   |-- dashboards.py
|   |-- field_registry.py
|   |-- layout.py
|   |-- layout_model.py
|   |-- layout_rendering.py
|   |-- mcp/
|   |-- parameters.py
|   |-- skills/
|   |-- twb_analyzer.py
|   |-- twb_editor.py
|   |-- validate/          # Cloud validation (upload + screenshot)
|   |-- validator.py
|   `-- server.py
|-- tests/
|-- examples/
|-- docs/
|-- pyproject.toml
`-- README.md
```

### Development

```bash
# Install in editable mode
pip install -e .

# Run test suite
pytest --basetemp=output/pytest_tmp

# Run the mixed showcase example
python examples/scripts/demo_all_supported_charts.py

# Run the advanced Hyper-backed example
python examples/scripts/demo_hyper_and_new_charts.py

# Run the guided migration example
python examples/migrate_workflow/test_migration_workflow.py

# Start MCP server
cwtwb
```

Set membership layout nodes support `mode="dropdown"` (the default) and
`mode="checkdropdown"` for multiple selection. The chosen mode is emitted on
both the dashboard zone and matching worksheet card.
Set control `show_apply=True` enables its native Apply button; `False` hides it.
Omitting the option preserves Tableau defaults. Non-boolean values are rejected.

Dynamic reference bands use `add_reference_band("Chart", axis_field="SUM(Value)",
lower_field="AGG(LowerLimit)", upper_field="AGG(UpperLimit)")`. Endpoint
aggregations default to min/max; a constant and a field may be combined, but
one endpoint cannot specify both. Configure the worksheet's table-calculation
partitioning before adding its field-backed band.
Cross-dashboard filter actions use `target_dashboard="Detail"` and
`clear_behavior="show-none"` (or show-all / keep-current). Native control-panel
buttons use `target_parameters=["Metric", "Deviation"]`; the targets must identify
every parameter control in their shared layout container.

Future continuous date periods can be declared with
`configure_worksheet_time_series("Trend", "YEARTRUNC(Date)", periods=5,
period_type="year")`. This extends Tableau's native date domain and enables
calculations on densified marks; it does not create synthetic fact rows.

Map layers accept `inert=True` for noninteractive background marks; another
layer can retain normal selection and tooltips. Quantitative mark sizing can use
`size_style={"type": "centersize", "field": "SUM(Profit)", "min_size": 0,
"max_size": 1}` to preserve native zero-centered sizing.

`add_dashboard_extension("Dashboard", manifest, settings, x=0, y=0,
width=25000, height=100000)` declares a native extension object in normalized
0..100000 dashboard coordinates. The structured manifest includes `id`,
`version`, `url`, `name`, `description` and `author` metadata. Optional
`name_resource_id` and `resources={"name": {"en_US": "Extension name"}}`
retain localized resources; `icon` is base64 text. Settings strings remain
unchanged and other JSON-compatible values are serialized. This authoring API
does not execute extensions or change Tableau site policies. The same APIs are
available through MCP; declarative worksheet specifications accept `time_series`
and dashboard specifications accept an `extensions` list.
