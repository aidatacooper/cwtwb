from __future__ import annotations

"""Canonical capability catalog for cwtwb.

This module defines the project's explicit capability boundary so the SDK,
MCP tools, docs, and tests can reference the same source of truth.
"""

from dataclasses import dataclass
from typing import Literal, Optional


CapabilityLevel = Literal["core", "advanced", "recipe", "unsupported"]
CapabilityKind = Literal[
    "chart",
    "encoding",
    "dashboard_zone",
    "action",
    "connection",
    "feature",
]


@dataclass(frozen=True)
class CapabilitySpec:
    """A single declared capability in cwtwb."""

    key: str
    kind: CapabilityKind
    level: CapabilityLevel
    canonical: str
    aliases: tuple[str, ...] = ()
    rationale: str = ""
    notes: str = ""


CAPABILITY_SPECS: tuple[CapabilitySpec, ...] = (
    CapabilitySpec(key="range-sizing", kind="feature", level="advanced", canonical="add_dashboard", rationale="Use min_width and min_height with sizing_mode=range for bounded responsive dashboards."),
    CapabilitySpec(key="dynamic-parameters", kind="feature", level="advanced", canonical="add_parameter", aliases=("source_field", "default_value_field"), rationale="Refresh candidate values or the opening value from datasource fields when Tableau opens a workbook."),
    CapabilitySpec(key="calendar-parameter", kind="feature", level="advanced", canonical="add_parameter", rationale="Date range parameters can advance by calendar intervals with period_type."),
    CapabilitySpec(key="box-plot", kind="feature", level="advanced", canonical="add_reference_line", rationale="Display quartiles and median without adding an existing axis measure to Detail.", notes="Pass boxplot=True for standard whiskers or boxplot_whiskers='standard' or 'minmax'. The style helper selects the Tableau box-plot style."),
    CapabilitySpec(key="mapped-image", kind="feature", level="advanced", canonical="add_background_image", rationale="Align a packaged background image with numeric X and Y fields and explicit limits."),
    CapabilitySpec(key="density-palette", kind="feature", level="advanced", canonical="configure_density_palette", rationale="Select independent native heat density palettes on layered Heatmap marks."),
    CapabilitySpec(key="bitmap", kind="dashboard_zone", level="core", canonical="add_dashboard", rationale="Package a local PNG or JPEG as a scaled native dashboard image.", notes="Use data_base64 in a bitmap layout node with a .twbx output."),
    CapabilitySpec(key="rich-worksheet-caption", kind="feature", level="advanced", canonical="set_worksheet_caption", rationale="Format a worksheet caption and display it directly in its dashboard viewport.", notes="Provide literal runs and set show_caption=True on the worksheet layout node."),
    CapabilitySpec(key="drive-time-selection", kind="feature", level="advanced", canonical="configure_map_selection", rationale="Persist native Drive Time or rectangle selection, toolbar visibility and optional navigation lock.", notes="Requires a Tableau client supporting Drive Time."),
    CapabilitySpec(key="independent-map-datasources", kind="feature", level="advanced", canonical="configure_chart", rationale="Resolve native map layer fields against independent existing datasources without a blend or join.", notes="map_layer_mode='native'; each map_layers entry may specify datasource by name or unique caption."),
    CapabilitySpec(key="web", kind="dashboard_zone", level="core", canonical="add_dashboard", aliases=("web-page",), rationale="Embed a native Web Page object through a layout node with type='web' and url."),
    CapabilitySpec(key="native-map-layers", kind="feature", level="advanced", canonical="configure_chart", rationale="Build independently partitioned native map layers, including multi-measure Pie wedges, on one geographic canvas.", notes="Use map_layer_mode='native' and optionally geometry_as_detail=True to retain spatial Detail alongside an ID. Overlay behavior is unchanged."),
    CapabilitySpec(key="map-viewport-parameter", kind="feature", level="advanced", canonical="bind_map_viewport_parameter", rationale="Bind a dashboard map viewport to a spatial parameter through native datagraph ports.", notes="Create an unrestricted spatial parameter with a WKT default; other worksheets can use it in INTERSECTS filters."),
    CapabilitySpec(key="dynamic-axis-range", kind="feature", level="advanced", canonical="configure_worksheet_style", rationale="Bind one or both ends of a fixed quantitative axis to numeric workbook parameters."),
    CapabilitySpec(key="worksheet-animation", kind="feature", level="advanced", canonical="configure_worksheet_style", rationale="Set native mark animation duration in seconds or override animation on an individual worksheet."),
    CapabilitySpec(key="field-image-role", kind="feature", level="advanced", canonical="set_field_image_role", aliases=("image role",), rationale="Assign or clear Tableau's URL Image Role on a string dimension and its worksheet dependencies."),
    CapabilitySpec(key="worksheet-title-fields", kind="feature", level="advanced", canonical="set_worksheet_rich_title", rationale="Reference an aggregate already present in this worksheet from a formatted title run."),
    CapabilitySpec(key="worksheet-viz-extension", kind="feature", level="advanced", canonical="add_worksheet_extension", rationale="Bind a worksheet to a Viz Extension manifest and ordered custom encoding slots."),
    CapabilitySpec(key="shared-pages-control", kind="dashboard_zone", level="advanced", canonical="add_dashboard", rationale="Expose a shared currpage control on worksheets with matching Pages fields."),
    CapabilitySpec(key="dashboard-extension", kind="dashboard_zone", level="advanced", canonical="add_dashboard_extension", rationale="Declare native extension manifests, localized resources, settings and dashboard bounds without a workbook template."),
    CapabilitySpec(key="extended-time-series", kind="feature", level="advanced", canonical="configure_worksheet_time_series", rationale="Extend continuous date shelves into future periods with native calculations on densified marks."),
    CapabilitySpec(key="centered-size-style", kind="encoding", level="advanced", canonical="configure_worksheet_style", aliases=("centersize",), rationale="Render quantitative mark sizes centered on zero while retaining signed field values."),
    CapabilitySpec(key="inert-map-layer", kind="feature", level="advanced", canonical="configure_chart", rationale="Disable mark interaction independently for a background map layer."),
    CapabilitySpec(key="categorical-size-style", kind="encoding", level="advanced", canonical="configure_worksheet_style", aliases=("catsize",), rationale="Configure native categorical size intervals, including virtual Measure Names, without replacing measure order."),
    CapabilitySpec(key="field-label-style", kind="feature", level="advanced", canonical="set_field_label_style", rationale="Set typography and alignment for field labels independently of header values."),
    CapabilitySpec(key="native-area-annotation", kind="feature", level="advanced", canonical="add_area_annotation", rationale="Rich text attached to a quantitative rectangle on a worksheet."),
    CapabilitySpec(key="shared-period-filter", kind="feature", level="advanced", canonical="add_shared_filter", rationale="Share a discrete MY date or ordinal integer filter across a data source."),
    CapabilitySpec(key="shared-excluded-members", kind="feature", level="advanced", canonical="add_shared_filter", rationale="Exclude categorical members across a datasource, including newly added sheets."),
    CapabilitySpec(key="native-named-colors", kind="encoding", level="advanced", canonical="set_named_color_palette", rationale="Apply a named categorical palette with no manual member assignments."),
    CapabilitySpec(key="independent-computed-sort", kind="feature", level="advanced", canonical="set_computed_sort", rationale="Retain independent native measure sorts at each hierarchy level."),
    CapabilitySpec(key="compound-color-palettes", kind="encoding", level="advanced", canonical="set_compound_color_palette", rationale="Map ordered categorical tuples, including Measure Names and boolean members, to a native multibucket color palette."),
    CapabilitySpec(key="reference-band", kind="feature", level="advanced", canonical="add_reference_band", aliases=("reference band",), rationale="Pair constant or field-backed reference lines on an existing quantitative axis with native fill and independent endpoint labels."),
    CapabilitySpec(key="percentage-band", kind="feature", level="advanced", canonical="add_percentage_band", aliases=("percentage band", "distribution band"), rationale="Native percentage distribution band on an existing quantitative axis; participates in the axis range even with a transparent fill."),
    CapabilitySpec(key="custom-mark-labels", kind="feature", level="advanced", canonical="configure_custom_label", rationale="Author rich literal/field label runs on an existing pane, retaining native table-calculation instances and tooltip content."),
    CapabilitySpec(key="preserved-device-layout", kind="dashboard_zone", level="advanced", canonical="copy_default_device_layout", rationale="Keep default canvas geometry, hidden groups and shared object identities in a custom Phone or Tablet layout."),
    CapabilitySpec(key="continuous-date-grains", kind="feature", level="advanced", canonical="configure_layered_chart", aliases=("WEEKTRUNC", "QUARTERTRUNC", "MONTHTRUNC", "YEARTRUNC"), rationale="Native continuous date truncations preserve week, month, quarter and year axis grains across years."),
    CapabilitySpec(key="label-range-fields", kind="feature", level="advanced", canonical="configure_worksheet_style", aliases=("mark-labels-range-field",), rationale="Resolve public min/max label field expressions to qualified worksheet instances in layered and pane mark styles."),
    CapabilitySpec(key="measure-names-order", kind="feature", level="advanced", canonical="configure_layered_chart", aliases=("measure_names_order",), rationale="Order Measure Names independently of Measure Values filter membership, including order-only dependencies."),
    CapabilitySpec(key="layered-sort-modes", kind="feature", level="advanced", canonical="configure_layered_chart", aliases=("computed-sort", "sort_mode"), rationale="Select native member sorting before table calculations or shelf sorting while preserving automatic routing by default."),
    CapabilitySpec(key="worksheet-table-calc-context", kind="feature", level="advanced", canonical="configure_layered_chart", aliases=("table_calc_context",), rationale="Declare local native table calculation instances for explicit addressing, shared consistently by marks, styles and dashboard legends."),
    CapabilitySpec(key="set-membership-control", kind="dashboard_zone", level="advanced", canonical="set_control", aliases=("setMembership",), rationale="Render a native set-membership dropdown or multiple-selection checkdropdown and matching worksheet card for an existing set."),
    CapabilitySpec(key="manual-member-sort", kind="feature", level="advanced", canonical="set_manual_sort", rationale="Order discrete members with a typed native sort dictionary."),
    CapabilitySpec(key="dashboard-mark-selection", kind="feature", level="advanced", canonical="set_dashboard_mark_selection", rationale="Save or clear the selected marks on a dashboard viewpoint."),
    CapabilitySpec(key="total-position", kind="feature", level="advanced", canonical="set_total_position", rationale="Choose top or bottom rows and left or right columns for worksheet totals."),
    CapabilitySpec(key="initial-filter-action-members", kind="action", level="advanced", canonical="initialize_dashboard_filter_action", rationale="Initialize existing action targets with all members, an empty selection, or explicit members including NULL."),
    CapabilitySpec(key="custom-shape-assets", kind="encoding", level="advanced", canonical="set_shape_palette", rationale="Map categories or Measure Names to native symbols or PNGs. Use null_shape for missing dimension values."),
    CapabilitySpec(key="field-geographic-role", kind="feature", level="advanced", canonical="set_field_geographic_role", aliases=("latitude role", "longitude role"), rationale="Assign or clear native geographic roles, including latitude and longitude, on datasource and worksheet dependency columns."),
    CapabilitySpec(key="extract-geographic-role-inference", kind="connection", level="advanced", canonical="set_hyper_connection", rationale="Infer native geographic roles for latitude/longitude extract columns so a lat/lon map can bind them without a MAKEPOINT calculation."),
    CapabilitySpec(key="custom-geographic-role", kind="feature", level="advanced", canonical="set_field_aggregate_role_from", aliases=("aggregate-role-from", "derived geographic role"), rationale="Derive a custom geographic role for a calculated field from another field's geographic role."),
    CapabilitySpec(key="field-fiscal-year", kind="feature", level="advanced", canonical="set_field_fiscal_year_start", rationale="Set native date-field fiscal metadata on the datasource and worksheet dependencies."),
    CapabilitySpec(key="hyper-physical-join", kind="connection", level="advanced", canonical="set_hyper_join_connection", aliases=("hyper_join",), rationale="Join two tables from one Hyper file into one physical row set using explicit inner or left joins, composite comparisons and open date ranges."),
    CapabilitySpec(key="hyper-logical-relationships", kind="connection", level="advanced", canonical="set_hyper_connection", rationale="Inspect typed Hyper tables and relate independent logical grains using explicit composite equality keys, without physical fact joins."),
    CapabilitySpec(key="measure-name-aliases", kind="feature", level="advanced", canonical="set_measure_name_aliases", rationale="Alias actual worksheet measure instances, preserving table calculation identities and native headers."),
    CapabilitySpec(key="native-source-blending", kind="connection", level="advanced", canonical="configure_datasource_blend", aliases=("import_blended_field",), rationale="Link independently aggregated extracted sources at the worksheet grain without joining their fact rows."),
    CapabilitySpec(key="dynamic-set-union", kind="feature", level="advanced", canonical="add_combined_set", rationale="Union existing same-grain native sets while preserving their dynamic membership."),
    CapabilitySpec(key="dynamic-set-intersection", kind="feature", level="advanced", canonical="add_combined_set", rationale="Intersect existing same-grain native sets while preserving their dynamic membership."),
    CapabilitySpec(key="discrete-aggregate-pill", kind="feature", level="advanced", canonical="configure_chart", aliases=("DISCRETE",), rationale="Expose an aggregate as an ordinal Tableau pill while retaining its native aggregation derivation."),
    CapabilitySpec(key="automatic-phone-layout", kind="dashboard_zone", level="advanced", canonical="enable_automatic_phone_layout", rationale="Stack default objects on Phone with optional text replacements, visible worksheet titles, heights and omissions."),
    CapabilitySpec(key="independent-hyper-datasources", kind="connection", level="advanced", canonical="add_hyper_datasource", rationale="Author independent extracted sources and switch the active field registry without replacing existing worksheets."),
    CapabilitySpec(key="source-field-metadata-overrides", kind="connection", level="advanced", canonical="set_hyper_connection", aliases=("field_overrides",), rationale="Override physical Hyper field captions and Tableau roles without duplicating fields as pass-through calculations."),
    CapabilitySpec(key="map-layer-tooltip", kind="feature", level="advanced", canonical="configure_custom_tooltip", rationale="Attach tooltips to a named native map layer using its own datasource.", notes="Choose a unique layer_name instead of pane_index. Tooltip fields retain visual totals and invalid runs leave earlier settings untouched."),
    CapabilitySpec(key="viz-in-tooltip", kind="feature", level="advanced", canonical="configure_custom_tooltip", rationale="Embed worksheets in formatted tooltips with explicit compound source-field filtering and optional context target action filters."),
    CapabilitySpec(key="parameter-panel-toggle", kind="dashboard_zone", level="advanced", canonical="add_dashboard_toggle_button", rationale="Native show/hide events can target a dedicated parameter control container."),
    CapabilitySpec(key="cross-dashboard-filter", kind="action", level="advanced", canonical="add_dashboard_action", rationale="Native filter events target another dashboard with explicit clearing behavior."),
    CapabilitySpec(key="toggle-button", kind="dashboard_zone", level="advanced", canonical="add_dashboard_toggle_button", rationale="Native show/hide buttons with text or standard menu and close icons target a dedicated floating layout container."),
    CapabilitySpec(key="axis-unit-mark-sizing", kind="encoding", level="advanced", canonical="mark_sizing", rationale="Layered panes support native axis-unit sizing, scaling and alignment."),
    CapabilitySpec(
        key="bar",
        kind="chart",
        level="core",
        canonical="Bar",
        aliases=("bar chart",),
        rationale="High-frequency categorical comparison with stable field mapping.",
    ),
    CapabilitySpec(
        key="line",
        kind="chart",
        level="core",
        canonical="Line",
        aliases=("line chart",),
        rationale="High-frequency time-series primitive with stable semantics.",
        notes="Layered line panes support path, color_extra and repeated Multiple Values axes for parallel coordinates.",
    ),
    CapabilitySpec(
        key="area",
        kind="chart",
        level="core",
        canonical="Area",
        aliases=("area chart",),
        rationale="Common trend + composition primitive built directly from native marks.",
    ),
    CapabilitySpec(
        key="step-area",
        kind="chart",
        level="advanced",
        canonical="Step Area",
        aliases=("step area chart", "stepped area"),
        rationale=(
            "Multi-pane Area and Line composition supported through "
            "configure_layered_chart and explicit table-calculation addressing."
        ),
    ),
    CapabilitySpec(
        key="formatted-table",
        kind="chart",
        level="recipe",
        canonical="Formatted Table",
        aliases=("formatted table", "table formatting"),
        rationale="Multi-pane axis-and-label recipe with scoped header and table band formatting.",
    ),
    CapabilitySpec(
        key="gantt-bar",
        kind="chart",
        level="advanced",
        canonical="GanttBar",
        aliases=("gantt", "gantt bar"),
        rationale="Native Gantt mark supported through configure_chart encodings.",
    ),
    CapabilitySpec(
        key="pie",
        kind="chart",
        level="core",
        canonical="Pie",
        aliases=("pie chart",),
        rationale="Simple part-to-whole chart with explicit wedge-size encoding.",
    ),
    CapabilitySpec(
        key="map",
        kind="chart",
        level="core",
        canonical="Map",
        aliases=("map chart", "multipolygon"),
        rationale="Stable geographic primitive with dedicated builder support.",
        notes='Generated geography supports explicit lookup context and field roles; map_style.layers controls background layers.',
    ),
    CapabilitySpec(
        key="text",
        kind="chart",
        level="core",
        canonical="Text",
        aliases=("text table", "kpi", "kpi card"),
        rationale="Required for KPI and text-table workflows in practical dashboards.",
        notes="Measure-values Text/Square charts support virtual color and separate_measure_domains; layered panes accept the same independent-domain option.",
    ),
    CapabilitySpec(
        key="scatterplot",
        kind="chart",
        level="advanced",
        canonical="Scatterplot",
        aliases=("scatter plot", "circle pattern"),
        rationale="Useful analytical pattern, but implemented as a mapped Circle mode.",
    ),
    CapabilitySpec(
        key="heatmap",
        kind="chart",
        level="advanced",
        canonical="Heatmap",
        aliases=("heat map", "square pattern"),
        rationale="Useful pattern, but implemented as a Square mode plus encoding conventions.",
    ),
    CapabilitySpec(
        key="tree-map",
        kind="chart",
        level="advanced",
        canonical="Tree Map",
        aliases=("treemap", "square pattern"),
        rationale="Valuable chart family, but currently a higher-level Square pattern.",
    ),
    CapabilitySpec(
        key="bubble-chart",
        kind="chart",
        level="advanced",
        canonical="Bubble Chart",
        aliases=("bubble", "circle pattern"),
        rationale="Valuable chart family, but currently a higher-level Circle pattern.",
    ),
    CapabilitySpec(
        key="circle-mark",
        kind="chart",
        level="advanced",
        canonical="Circle Mark",
        aliases=("circle",),
        rationale="Native mark primitive used by advanced circle-based patterns.",
        notes="Tracked for analysis so circle-backed templates are not reported as unknown.",
    ),
    CapabilitySpec(
        key="square-mark",
        kind="chart",
        level="advanced",
        canonical="Square Mark",
        aliases=("square",),
        rationale="Native mark primitive used by advanced square-based patterns.",
        notes="Tracked for analysis so square-backed templates are not reported as unknown.",
    ),
    CapabilitySpec(
        key="dual-axis",
        kind="chart",
        level="advanced",
        canonical="Dual Axis",
        aliases=("combo chart",),
        rationale="Important higher-order composition primitive with dedicated builder support.",
        notes="configure_dual_axis supports table_calc_overrides with ordered fields, sort measures, level breaks, and nested calculation addressing.",
    ),
    CapabilitySpec(
        key="donut",
        kind="chart",
        level="recipe",
        canonical="Donut",
        aliases=("donut chart",),
        rationale="Recipe-level pattern built on dual-axis and layout tricks.",
    ),
    CapabilitySpec(
        key="lollipop",
        kind="chart",
        level="recipe",
        canonical="Lollipop",
        aliases=("lollipop chart",),
        rationale="Recipe-level dual-axis styling pattern rather than a first-class primitive.",
    ),
    CapabilitySpec(
        key="bullet",
        kind="chart",
        level="recipe",
        canonical="Bullet",
        aliases=("bullet chart",),
        rationale="Useful showcase pattern, but not a stable first-class primitive yet.",
    ),
    CapabilitySpec(
        key="bump",
        kind="chart",
        level="recipe",
        canonical="Bump",
        aliases=("bump chart",),
        rationale="Recipe-level ranking pattern with higher semantic and validation complexity.",
    ),
    CapabilitySpec(
        key="butterfly",
        kind="chart",
        level="recipe",
        canonical="Butterfly",
        aliases=("butterfly chart",),
        rationale="Recipe-level mirrored-bar pattern rather than a base primitive.",
    ),
    CapabilitySpec(
        key="calendar",
        kind="chart",
        level="recipe",
        canonical="Calendar",
        aliases=("calendar chart",),
        rationale="Recipe-level pattern with date-grid semantics beyond base marks.",
    ),
    CapabilitySpec(
        key="color",
        kind="encoding",
        level="core",
        canonical="Color",
        aliases=("color encoding",),
        rationale="Standard visual encoding across base charts.",
    ),
    CapabilitySpec(
        key="size",
        kind="encoding",
        level="core",
        canonical="Size",
        aliases=("size encoding",),
        rationale="Standard visual encoding across base charts.",
    ),
    CapabilitySpec(
        key="text-encoding",
        kind="encoding",
        level="core",
        canonical="Text",
        aliases=("label", "text encoding"),
        rationale="Needed for KPI cards and text tables.",
    ),
    CapabilitySpec(
        key="tooltip",
        kind="encoding",
        level="core",
        canonical="Tooltip",
        aliases=("tooltip encoding",),
        rationale="Common and stable supplemental encoding.",
    ),
    CapabilitySpec(
        key="geometry",
        kind="encoding",
        level="core",
        canonical="Geometry",
        aliases=("geometry encoding",),
        rationale="Required for geographic map rendering.",
    ),
    CapabilitySpec(
        key="spatial-layer-partition",
        kind="encoding",
        level="advanced",
        canonical="Spatial Layer Partition",
        aliases=("map partition", "spatial small multiples"),
        rationale="Partitions repeated spatial geometry axes by a dimension.",
    ),
    CapabilitySpec(
        key="lod",
        kind="encoding",
        level="advanced",
        canonical="LOD",
        aliases=("level of detail",),
        rationale="Advanced encoding/pane behavior used in map and advanced patterns.",
    ),
    CapabilitySpec(
        key="wedge-size",
        kind="encoding",
        level="advanced",
        canonical="Wedge Size",
        aliases=("wedge size", "wedge size encoding"),
        rationale="Specialized encoding mainly for pie-like patterns.",
    ),
    CapabilitySpec(
        key="worksheet-zone",
        kind="dashboard_zone",
        level="core",
        canonical="Worksheet",
        aliases=("worksheet zone",),
        rationale="Base dashboard composition primitive.",
    ),
    CapabilitySpec(
        key="layout-container",
        kind="dashboard_zone",
        level="core",
        canonical="Layout Container",
        aliases=("layout-flow", "layout container"),
        rationale="Base dashboard layout primitive used to arrange worksheet zones.",
        notes='Advanced layouts support boolean field-driven visibility and finite corner_radius with native feature declarations.',
    ),
    CapabilitySpec(
        key="text-zone",
        kind="dashboard_zone",
        level="advanced",
        canonical="Text",
        aliases=("text zone", "text"),
        rationale="Supports dashboard annotation and KPI placeholder composition.",
        notes='Formatted runs may reference parameters; Measure Values chart labels support virtual values and names.',
    ),
    CapabilitySpec(
        key="navigation-button",
        kind="dashboard_zone",
        level="advanced",
        canonical="Navigation Button",
        aliases=("dashboard-object", "navigation_button", "nav button"),
        rationale="Text and packaged image buttons can navigate to another dashboard window.",
        notes="Use target_dashboard and optionally data_base64 plus tooltip_text for native image navigation in TWBX.",
    ),
    CapabilitySpec(
        key="empty-zone",
        kind="dashboard_zone",
        level="advanced",
        canonical="Empty",
        aliases=("empty zone", "empty"),
        rationale="Supports spacer and divider blocks used for precise dashboard layout.",
    ),
    CapabilitySpec(
        key="filter-zone",
        kind="dashboard_zone",
        level="advanced",
        canonical="Filter",
        aliases=("filter zone",),
        rationale="Interactive dashboard control above base sheet placement.",
        notes='Controls support relevant values, show_all=False and show_slider=False; expression filters retain base-column and derived-instance dashboard dependencies.',
    ),
    CapabilitySpec(
        key="paramctrl-zone",
        kind="dashboard_zone",
        level="advanced",
        canonical="ParamCtrl",
        aliases=("parameter control", "paramctrl zone"),
        rationale="Interactive dashboard control above base sheet placement.",
    ),
    CapabilitySpec(
        key="color-zone",
        kind="dashboard_zone",
        level="advanced",
        canonical="Color Legend",
        aliases=("color zone", "legend"),
        rationale="Dashboard legend placement is above the base worksheet primitive.",
    ),
    CapabilitySpec(
        key="size-zone",
        kind="dashboard_zone",
        level="advanced",
        canonical="Size Legend",
        aliases=("size zone", "size legend"),
        rationale="Native mark-size legend with caption and pane binding; configure_worksheet_style legend_style controls native legend text formatting.",
    ),
    CapabilitySpec(
        key="filter-action",
        kind="action",
        level="advanced",
        canonical="Filter Action",
        aliases=("tsc:tsl-filter",),
        rationale="Important interaction primitive beyond base chart creation.",
        notes="add_dashboard_action accepts field_mappings for source-to-target filter expressions, including self-filter deselection buttons. Set single_select for a single-mark filter and action_scope for worksheet or datasource activation.",
    ),
    CapabilitySpec(
        key="highlight-action",
        kind="action",
        level="advanced",
        canonical="Highlight Action",
        aliases=("tsc:brush",),
        rationale="Important interaction primitive beyond base chart creation.",
    ),
    CapabilitySpec(
        key="url-action",
        kind="action",
        level="advanced",
        canonical="URL Action",
        aliases=("url",),
        rationale="Links marks to URLs, optionally routing to a named native Web Page zone via target_web_zone.",
    ),
    CapabilitySpec(
        key="go-to-sheet-action",
        kind="action",
        level="advanced",
        canonical="Go-To-Sheet Action",
        aliases=("tabdoc:goto-sheet", "nav-action", "go-to-sheet"),
        rationale="Important authoring primitive for drill-down navigation inside a workbook.",
    ),
    CapabilitySpec(
        key="parameter-action",
        kind="action",
        level="advanced",
        canonical="Parameter Action",
        aliases=("edit-parameter-action",),
        rationale="Supports mark-driven parameter updates for interactive calculations and controls.",
        notes=(
            "Use add_dashboard_action(action_type='parameter', source_field=..., "
            "target_parameter=..., clear_value=...)."
        ),
    ),
    CapabilitySpec(
        key="excel-direct",
        kind="connection",
        level="core",
        canonical="excel-direct",
        aliases=("excel",),
        rationale="Single sheet or native UNION ALL across matching workbook sheets.",
    ),
    CapabilitySpec(
        key="hyper",
        kind="connection",
        level="core",
        canonical="hyper",
        rationale="Supported extract connection type.",
    ),
    CapabilitySpec(
        key="federated",
        kind="connection",
        level="core",
        canonical="federated",
        rationale="Common Tableau logical-wrapper connection that contains supported physical connections.",
        notes="Tracked as core infrastructure so generated workbooks are not penalized for Tableau's wrapper node.",
    ),
    CapabilitySpec(
        key="mysql",
        kind="connection",
        level="core",
        canonical="mysql",
        rationale="Supported local relational connection type.",
    ),
    CapabilitySpec(
        key="sqlproxy",
        kind="connection",
        level="core",
        canonical="sqlproxy",
        aliases=("tableau server",),
        rationale="Supported Tableau Server-style connection type.",
    ),
    CapabilitySpec(
        key="running-percent",
        kind="feature", level="advanced", canonical="Running percent of total",
        aliases=("RUNNINGPERCENT", "cumulative percentage"),
        rationale="Chain the native cumulative total and percent-of-total quick calculations.",
        notes="RUNNINGPERCENT(SUM(Sales), Category) requires an addressing dimension bound to the view.",
    ),
    CapabilitySpec(
        key="reference-line",
        kind="feature",
        level="advanced",
        canonical="Reference Line",
        aliases=("reference line",),
        rationale="add_reference_line supports fields, numbers, ISO date constants and shared lines across layers.",
        notes="Supports explicit axis/value fields, scope, formula, label, tooltip, and pane selection.",
    ),
    CapabilitySpec(
        key="trend-line",
        kind="feature",
        level="advanced",
        canonical="Trend Line",
        aliases=("trend line",),
        rationale="Native per-pane statistical fits are supported by layered charts.",
        notes="Pane trendline dictionaries configure fit, confidence bands, intercept, color partitioning, excluded factors and styling.",
    ),
    CapabilitySpec(
        key="table-calculation",
        kind="feature",
        level="advanced",
        canonical="Table Calculation",
        aliases=("table calc",),
        rationale="Supports authored table-calculation metadata and worksheet-instance propagation.",
        notes=(
            "Use add_calculated_field(table_calc=...) to set ordering metadata. "
            "Use configure_layered_chart(table_calc_overrides=...) when nested "
            "calculation dependencies need instance-specific addressing. Final "
            "view partitioning still requires case-level semantic validation."
        ),
    ),
    CapabilitySpec(
        key="hierarchy",
        kind="feature",
        level="advanced",
        canonical="Hierarchy",
        aliases=("drill-path", "drill path"),
        rationale="Supports ordered Tableau datasource drill paths.",
        notes=("Use add_hierarchy(name, fields) with bare dimension fields.",),
    ),
    CapabilitySpec(
        key="domain-completion",
        kind="feature",
        level="advanced",
        canonical="Domain Completion",
        aliases=("densification", "data densification"),
        rationale="Supports INDEX()-driven mark densification for missing combinations.",
        notes=(
            "Use enable_domain_completion after configuring the worksheet; "
            "the view grain must still provide the combinations to densify.",
        ),
    ),
    CapabilitySpec(
        key="domain-range",
        kind="feature",
        level="advanced",
        canonical="Full Date Domain Range",
        aliases=("show-full-range", "missing dates"),
        rationale="Supports native date-range completion including wholly absent date columns.",
        notes=("Use configure_worksheet_domain_range with discrete exact-date fields present in the view.",),
    ),
    CapabilitySpec(
        key="subtotal",
        kind="feature",
        level="advanced",
        canonical="Subtotal",
        aliases=("subtotals", "visual totals", "average subtotal"),
        rationale="Supports Tableau visual totals and custom subtotal labels.",
        notes=(
            "Use configure_subtotals with measures already present in the worksheet.",
        ),
    ),
    CapabilitySpec(
        key="pages-shelf",
        kind="feature",
        level="advanced",
        canonical="Pages",
        aliases=("pages shelf", "page control", "animated pager"),
        rationale="Binds discrete dimensions to the native Pages shelf for stepping through members.",
        notes=(
            "Use set_pages_shelf with a discrete dimension already present in the worksheet.",
        ),
    ),
    CapabilitySpec(
        key="bin",
        kind="feature",
        level="advanced",
        canonical="Bin",
        aliases=("bins", "categorical-bin", "group", "groups"),
        rationale=(
            "Supports categorical member grouping through TWBEditor.add_group "
            "and the add_group MCP tool."
        ),
    ),
    CapabilitySpec(
        key="set",
        kind="feature",
        level="advanced",
        canonical="Set",
        aliases=("sets",),
        rationale=(
            "Supports datasource set definitions through TWBEditor.add_set, "
            "including top-N sets ranked by an aggregation and empty-level sets "
            "used as Set Action targets."
        ),
        notes=(
            "Use add_set(name, dimension_field, basis_field=..., top_n=...) for "
            "top-N sets and add_set(name, dimension_field) for an empty set. "
            "Sets serialize as <group user:ui-builder='filter-group'> nodes."
            ' members initializes explicit typed membership; use_all=True selects the live dimension domain. Explicit, all-members and ranking modes are mutually exclusive.'
        ),
    ),
    CapabilitySpec(
        key="set-action",
        kind="action",
        level="advanced",
        canonical="Set Action",
        aliases=("edit-group-action", "set-action"),
        rationale=(
            "Supports hover/select driven set membership via "
            "add_dashboard_set_action (edit-group-action)."
        ),
        notes=(
            "Use add_dashboard_set_action(dashboard_name, source_sheet, "
            "target_set, event_type='on-hover', clear_option='exclude-all')."
            ' single_select and selection_mode support assignment/add/remove; clear may retain membership via do-nothing.'
        ),
    ),
)


def _normalize_name(value: str) -> str:
    """Normalize free-form capability names for case-insensitive lookup keys."""
    return " ".join(value.strip().casefold().replace("_", " ").replace("-", " ").split())


_LOOKUP: dict[tuple[CapabilityKind, str], CapabilitySpec] = {}
for _spec in CAPABILITY_SPECS:
    for _name in (_spec.key, _spec.canonical, *_spec.aliases):
        _LOOKUP[(_spec.kind, _normalize_name(_name))] = _spec


def get_capability(kind: CapabilityKind, name: str) -> CapabilitySpec | None:
    """Resolve a capability spec by kind and raw name."""

    return _LOOKUP.get((kind, _normalize_name(name)))


def list_capabilities(
    *,
    kind: CapabilityKind | None = None,
    level: CapabilityLevel | None = None,
) -> list[CapabilitySpec]:
    """Return declared capabilities, optionally filtered by kind and/or level."""

    items = [
        spec
        for spec in CAPABILITY_SPECS
        if (kind is None or spec.kind == kind)
        and (level is None or spec.level == level)
    ]
    return sorted(items, key=lambda spec: (spec.kind, spec.level, spec.canonical))


def get_level_summary() -> dict[CapabilityLevel, int]:
    """Return counts of declared capabilities by level."""

    summary: dict[CapabilityLevel, int] = {
        "core": 0,
        "advanced": 0,
        "recipe": 0,
        "unsupported": 0,
    }
    for spec in CAPABILITY_SPECS:
        summary[spec.level] += 1
    return summary


def format_capability_detail(kind: CapabilityKind, name: str) -> str:
    """Render one capability with tier guidance and rationale."""

    spec = get_capability(kind, name)
    if spec is None:
        return (
            f"No declared capability matched kind='{kind}' name='{name}'. "
            "Use list_capabilities() to inspect the current support boundary."
        )

    lines = [f"{spec.kind}: {spec.canonical}", f"Level: {spec.level}"]
    if spec.aliases:
        lines.append(f"Aliases: {', '.join(spec.aliases)}")
    if spec.rationale:
        lines.append(f"Rationale: {spec.rationale}")
    if spec.notes:
        lines.append(f"Notes: {spec.notes}")

    recommendation = {
        "core": "Recommendation: Safe default for SDK docs, examples, and the MCP happy path.",
        "advanced": "Recommendation: Supported, but keep behind explicit APIs and document it as an advanced pattern.",
        "recipe": "Recommendation: Treat as a recipe or showcase pattern, not a first-class SDK promise.",
        "unsupported": "Recommendation: Do not expose this as supported generation surface yet.",
    }[spec.level]
    lines.append(recommendation)
    return "\n".join(lines)


def format_capability_catalog(level_filter: Optional[str] = None) -> str:
    """Render the registry as a concise human-readable summary.

    Args:
        level_filter: If provided, only include capabilities of this level
                      (e.g. "core", "advanced", "recipe", "unsupported").
    """
    lines = ["cwtwb capability catalog", ""]
    summary = get_level_summary()
    lines.append(
        "Levels: "
        f"core={summary['core']}, "
        f"advanced={summary['advanced']}, "
        f"recipe={summary['recipe']}, "
        f"unsupported={summary['unsupported']}"
    )
    levels = (level_filter,) if level_filter else ("core", "advanced", "recipe", "unsupported")
    for level in levels:
        lines.append("")
        lines.append(f"[{level}]")
        level_items = list_capabilities(level=level)
        for spec in level_items:
            lines.append(f"- {spec.kind}: {spec.canonical}")
    return "\n".join(lines)
