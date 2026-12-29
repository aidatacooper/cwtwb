# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.29.0a5] - 2026-12-29

### Added

- Draw a constant line at an ISO date on a continuous date axis, or share
  one numeric or date reference line across the layers of a worksheet.
- Combine matching Excel worksheets with a native union and keep the source
  sheet name available to calculations.

### Workbook authoring

- Bind path order on native line and polygon map layers.
- Show or hide the slider on a Pages control.
- Save dashboard mark selections, embed image/PDF/PowerPoint export buttons and collect geometry into a spatial parameter.
- Declare an ordered diverging palette for custom colors with `palette_type`.
- Control either endpoint of a quantitative axis with a numeric parameter.
- Set `color_style["symmetric"]` to control whether a diverging color scale extends equally on both sides of its center.
- Bind a map viewport to a spatial parameter, declare worksheet Viz Extensions, render URL image roles and share a Pages control.
- Customize phone labels, mark animations, missing-value symbols, worksheet titles and layer-specific tooltips.
- Refresh parameter domains and defaults on open, apply manual sorting and total position, and use continuous weeks.
- Join two Hyper tables with several comparisons and explicit null handling. Reject unknown relationship operators and invalid control references.
- Preserve tooltip state on failed replacement, maintain subtotal bindings, keep box plot mark detail and distinguish blank filter members from empty selections.

### Worksheet and dashboard support

- Native worksheet captions, field label styles, computed sorts, area annotations,
  shared filters and custom tooltip runs in the editor and workbook MCP tools.
- Dashboard image and navigation assets, automatic phone layouts, geographic
  layers, background images and density palettes.

### Fixed

- Bind custom tooltip fields to their actual pane instances. Preserve field
  identity when filters and overrides share names across data sources.
- Keep map configuration, date periods and native sort settings consistent
  during workbook generation. Regression tests use small synthetic inputs.

## [0.29.0a4] - 2026-11-14

### Fixed

- Workbooks using `mark-line-pattern` now automatically declare
  `PatternedLineMarks` when opened or saved. This covers layered chart mark
  styles, worksheet pane styles, and existing page-trail attributes, addressing
  the reported Tableau Desktop 2026.2 enumeration error `D2E8DA72`.
- Layered pane tooltips retain explicitly requested measures that are bound
  only to another pane's axis. Same-pane axes, shared shelf fields and existing
  mark encodings still avoid duplicate tooltip bindings.

### Validation and scope

- SDK regression suite: 1176 passed, 25 skipped, including 21 synthetic
  patterned-line regressions and four pane-local tooltip regressions using no
  author workbooks.
- The release coordinator confirmed that WW2025-02 loaded in Tableau Desktop
  2026.2 with the fix. Fifty corpus workbooks were rebuilt with the fix; their
  new Desktop load checks remain pending and are not covered by the a3 results.
- WW2023 runtime hover acceptance for the pane-local tooltip fix remains pending.
- Continues the 0.29 alpha channel. Install explicitly with
  `pip install --upgrade cwtwb==0.29.0a4`.

## [0.29.0a3] - 2026-11-14

### Added

- `configure_map_selection()` configures the native Drive Time tool on a map
  worksheet and its current or subsequently created dashboard viewpoints.
- Native map layers accept an independent `datasource` name or unique caption.
  Geometry, details, tooltip fields, palettes and Measure Names dependencies
  resolve against each layer's source without joining unrelated extracts.
- Dashboard layouts support named Web Page nodes with tiled or floating bounds.
  URL actions accept `target_web_zone` to navigate a named page on the same
  dashboard through Python and MCP, without hardcoding generated zone IDs.
- Layered charts support independent Measure Names ordering.

### Fixed

- Named Web Page actions emit `SpecificWebTargetsForActions`, required for
  Tableau Desktop to load their native target configuration.
- Native map layers resolve same-named table-calculation dependencies by source.
- Text-chart table-calculation overrides and extra labels are forwarded through
  public authoring and run-spec entry points.
- Rich labels retain native set and newly referenced calculation dependencies.
- Ordering expressions are normalized before duplicate validation.

### Validation and scope

- SDK regression suite: 1151 passed, 25 skipped. Fifty historical case workbooks
  were rebuilt and loaded in Tableau Desktop 2026.2; three feature cases also loaded.
- Drive Time gestures, story-step interaction and embedded-page navigation have
  not completed live acceptance. Loading and XSD checks do not establish those behaviors.
- Continues the 0.29 alpha channel, including the native-conversion preview.
  Install explicitly with `pip install --upgrade cwtwb==0.29.0a3`.

## [0.29.0a2] - 2026-10-24

### Added

- Native intersections for same-grain dynamic sets through
  `add_combined_set(..., operator="intersection")`.
- Per-pane `wedge_size` bindings for layered Pie charts, including native
  Measure Values wedges.
- Discrete aggregate pills such as `DISCRETE(SUM(Sales))`, preserving the
  aggregate derivation while emitting an ordinal header.
- Hyper `field_overrides` for physical captions, roles and field types, with
  qualified field names for logical relationship data sources.

### Fixed

- Text charts now apply the requested `color_map` instead of silently dropping it.
- Invalid table-calculation addressing, table-calculation computed sorts and
  `EXACTDATE(...)` custom-tooltip fields now fail with actionable errors before
  they can produce empty Cloud views.
- Optional shared Tableau credential paths that are unreadable in a sandbox are
  skipped, so offline workbook construction and validation can continue.
- Worksheet refactors now reuse captioned target fields by physical identity and
  remove duplicate target column instances.

Install this alpha explicitly with `pip install cwtwb==0.29.0a2`.

## [0.29.0a1] - 2026-10-11

### Added

- Preview native TWB/TWBX/YAML/JSON conversion through `cwtwb convert`,
  `cwtwb export`, native-definition `cwtwb run`, the Python API, and the
  stateless MCP `convert_workbook` tool.
- Versioned editable XML-tree definitions retain unknown nodes, namespaces,
  comments, processing instructions, thumbnails, and bundled resource bytes.
- Adjacent resource files, SHA-256 integrity checks, and an unpacked-TWB
  resource manifest support moving definitions and repacking assets.
- Explicit rejection of ambiguous versions, duplicate keys, unsafe archive
  paths, missing resources during packaging, DTDs, and multiple-TWB archives.

### Preview limitations

- Definitions expose detailed native XML, not a simplified semantic model.
- Conversion validates XML syntax and resources, not Tableau calculations,
  Desktop loading, rendering, or interactive behavior.
- Standalone TWB discovery covers Hyper/CSV/Excel connections and bitmap
  zones; arbitrary external extension files are not discovered automatically.
- Includes all 0.28.0 changes. Install explicitly with `pip install cwtwb==0.29.0a1`.

## [0.28.0] - 2026-10-11

This release consolidates the changes since PyPI 0.27.0, including the
previously prepared but unpublished 0.27.1 changes below. Native workbook
format conversion is not included; it is released separately as a preview.

### Release highlights

- Canonical Tableau XSD element ordering and feature manifests for sorts,
  device layouts, text buttons, and dashboard extensions improve Desktop loading.
- Month-year filter members are serialized without incorrect quotes; chart
  color palettes retain their table-calculation context.
- Native percentage distribution bands are available through the SDK.
- Validation can read the operator-shared Tableau credentials file.
- Case-driven authoring adds layered maps and charts, table-calculation contexts,
  logical Hyper relationships, dynamic controls, device layouts, richer labels,
  independent color domains, and dashboard interactions.

### Fixed

- Virtual Measure Names resolves to the native `[:Measure Names]` field instead
  of registering a physical column, so a Measure Names color encoding renders
  (2021 WW10).

- `configure_chart` honors `measure_values` on Bar/Line/Circle/Square marks by
  binding the requested measures to the dimension-free shelf with a native
  Measure Names color, instead of silently dropping the request and rendering an
  empty view (2021 WW10).

- Categorical filters serialize null members as the native null token instead
  of a string (2021 WW07).

- Categorical exclusion filters retain their exclusive selection mode when
  overridden through Tableau REST (2021 WW08).

### Added

- Native map layers preserve independent geography and support geographic pies
  using Measure Names, Measure Values, per-layer palettes and inert marks (2021 WW09).

- Native dashboard extensions accept structured manifests, localized resources,
  JSON-compatible settings and normalized bounds (2021 WW07/08).
- `configure_worksheet_time_series` extends continuous date shelves and controls
  calculations on future densified marks (2021 WW05).
- Map layers accept independent `inert` flags, and quantitative size styles
  accept native `centersize` encoding (2021 WW04).

- Reference bands accept quantitative field endpoints and independent min/max
  aggregations, preserving native table-calculation dependencies (2021 WW03).
- Filter actions support a destination dashboard and explicit clear behavior;
  native show/hide buttons can target parameter-control containers (2021 WW03).

- Native set controls accept `checkdropdown` for multiple selection and boolean
  `show_apply` for an explicit Apply button (2020 WW49). Both modes preserve
  worksheet card bindings, and invalid requests fail before mutation.

- Native categorical size styles (`size_style.type='catsize'`) support virtual
  Measure Names, retaining categorical order and validating before style mutation
  (2020 WW50).

- Dynamic all-members sets (`add_set(use_all=True)`), compound categorical color
  palettes and native constant reference bands, with Python, MCP and run-spec
  support (2020 WW47, WW49 and WW50).

- `configure_custom_label` adds rich literal/field mark-label runs to existing
  panes, preserving table-calculation context and tooltips, with Python, MCP
  and run-spec support (2020 WW42).

- Explicit table-calculation column/instance reference selectors distinguish
  address levels and ordered fields while retaining string compatibility (2020 WW42).

- Independent Measure Values color domains for Text/Square charts and layered
  panes, with virtual field binding retained through Python, MCP and run-spec
  (2020 WW45). Filter layout nodes accept boolean `show_slider` (2020 WW42).
- Explicit `DISCRETE(DAYTRUNC(Date))` and month/quarter/year equivalents retain
  native ordinal date truncation and domain completion (2020 WW44).
- Explicit layered chart `sort_mode` selects computed member sorting before
  table calculations or shelf sorting, with existing routing retained by default
  (2020 WW40). Declarative run-spec worksheets also accept `layered` options.
- Explicit worksheet table calculation contexts consistently bind mark encodings,
  label range fields, styles and dashboard legends to native local instances (2020 WW36).
- Native set membership dropdowns, compound viz-in-tooltip filters with optional
  context filtering, and positive-integer stepped color palettes (2020 WW31/WW36/WW38).
- Custom Phone/Tablet layouts preserving default zone geometry and identities,
  plus continuous month/quarter/year date grains (2020 WW39/WW41).

- Embedded PNG shape palettes and native field fiscal-year metadata (2020 WW25/WW26).
- Native filter action initialization with overridable target membership (2020 WW25).
- Typed Hyper logical relationships with explicit composite equality keys,
  independent table grains and atomic validation (2020 WW28).

- Native worksheet datasource blending with aggregate proxies, dynamic same-grain
  set unions, and automatic scrolling Phone layouts (2020 WW16/WW17/WW21).
- Full discrete date range completion, temporal set members, Automatic subtotal
  aggregation, and reference lines on virtual Measure Values axes (2020 WW15–WW19).
- Measure Names aliases bound to actual worksheet calculation instances (2020 WW18).
- Native set add/remove action feature flags and numeric date-part color palettes
  (2020 WW20/WW22/WW23).

- Emit independently positioned floating containers as dashboard peers, preserving
  native legend/control body heights instead of clipping them in a tiled root
  (2020 WW10).

- Worksheet `legend_style` controls native legend font formatting so compact
  size legends retain all scale labels (2020 WW10).

- Native dashboard size legends and custom color/size legend captions with
  explicit pane bindings (2020 WW10).

- Scoped worksheet `table_formats` with attribute/scope upserts preserving the
  background, enabling hierarchical grouped row bands (2020 WW11).

- Independent Hyper datasource authoring/selection, filtered worksheet tooltip
  embedding and native container show/hide buttons (2020 WW10/WW12).
- Layered pane breakdown, virtual Measure Names palettes, categorical shapes,
  axis-unit mark sizing and continuous palette reversal (2020 WW07/WW09/WW12).
- Layered native Measure Names size bindings for overlaid bars (2020 WW07).
- Resolve table calculation level-address field captions for Cloud parsing (2020 WW09).
- Keep repeated ordinary layered axes distinct and mixed set/filter action names unique
  (2020 WW09/WW12); declare the native single-select set-action feature.
- Emit the native categorical shape encoding type for layered shapes (2020 WW09).

- Native per-pane trendline model and style dictionaries in layered charts,
  including validated fit options and excluded factors (2020 WW03).

- Independent layered measure panes with `fold_axes=False`, and optional native
  worksheet sort-control visibility via `hide_sort_controls` (2020 WW01).

- Generated geography, explicit set members and set action selection options;
  multi-source and multi-target dashboard filter/highlight actions.
- Dynamic zone visibility, linked worksheet filters, parameter text runs and
  rounded dashboard corners.
- Explicit geographic roles and lookup context, custom continuous palettes,
  map layer visibility, and ordered rich Measure Values KPI labels.

- Layered pane path and additional color bindings, ordered Measure Names, repeated
  Measure Values axis folding and descending row sorting (2026 WW09, 2019 WW48).
- Categorical groups can omit their fallback with `default_value=None` (2019 WW46).

### Fixed

- Declare compound tooltip filter members and recursive calculated dependencies
  on both source and target worksheets, without duplicating bindings (2020 WW45).

- Complete source date domains when the worksheet uses datepart or Attribute
  instances; expression filter controls retain derived dashboard dependencies
  (2020 WW42/WW44).
- Blended Attribute fields use `ATTR`, preserve nominal string measures, and
  expose Count/CountD results as integer measures (2020 WW46).
- Preserve native temporal grains in table-calculation addresses and use
  datasource columns for ordinary dimension ordering fields (2020 WW41).
- Exclude qualified custom parameter references from physical datasource
  dependency scanning, including arbitrary public internal IDs (2020 WW41).
- Reject malformed chart filter dictionaries before replacing a worksheet,
  preventing silently omitted requested filters (2020 WW30–33).
- Resolve label min/max range fields to native qualified instances in worksheet
  and layered-pane styles instead of emitting captions rejected by Cloud (2020 WW41).

- Dashboard worksheet width/height fitting emits native viewpoint zoom,
  preventing clipped and overlapping table columns (2020 WW18/WW24).

- Bottom-N sets select the lower tail of a descending ranking; set tooltips keep
  native In/Out instances instead of inventing physical ATTR fields (2020 WW20/WW21).
- Axis-unit bar alignment accepts native left/right values (2020 WW23).
- Discrete date-part filters and pane palettes use numeric domain members,
  avoiding rejected quoted year filters on Cloud (2020 WW21).

- Parameter control layout zones honor `show_title=False` (2020 WW02).

- Table-scoped LOD expressions preserve row-level outer semantics, including
  boolean filters, while outer aggregates retain their derivation (2020 WW03).

- Layered virtual/supplemental mark encodings precede customized labels and styles,
  preserving selector and KPI formatting in Tableau Cloud (2020 WW04).

- Parameter actions bind virtual Measure Names directly rather than inventing a
  physical field (2020 WW01 clickable sort headers).

- Layered table calculations use shared ordered/nested addressing; attribute
  aggregations preserve nominal/ordinal field domains (2026 WW09).
- Virtual Measure Names/Values fields bind directly in worksheet styles without
  creating physical fields. Shelf sorting targets the inner dimension (2026 WW07).
- Numeric palettes serialize unquoted numbers (2019 WW48). Categorical-bin members
  use Tableau backslash escaping for quotes, backslashes, # and % (2019 WW46).

## [0.27.1] - 2026-10-02 (unpublished; included in 0.28.0)

### Added

- Quantitative mark-size range styles and navigation text-button feature declarations.

- Public field display formats, floating navigation placement, and parameter-driven
  axis-title expression graphs, with synthetic MCP regression coverage.

- Structured dual-axis table-calculation addressing, including ordered dimensions,
  nested calculations, level breaks, and aggregate sorting.
- Mapped filter actions, independent and fixed axis encodings, map styles,
  continuous color palette settings, pane formats, and datasource week origins.
- Custom parameter/filter captions and horizontal legends in the dashboard layout DSL.

### Fixed

- Dual-axis dimensions now cross measure unions; distinct column axes share
  the correct overlay class.
- Layered categorical palettes preserve nested table-calculation context, and
  layered rich labels use the shared label builder.
- Spatial overlays fold repeated longitude axes without enabling modern layer
  metadata; categorical palettes bind local datasource instances.
- Average subtotals enable their dimensions, bind visual-total instances, and
  preserve subtotal-only formatting selectors.

Case provenance and public API examples are in
[`docs/case-driven-enhancements.md`](docs/case-driven-enhancements.md).

## [0.27.0] - 2026-08-12

### Added

- **Calculation function safety**: validate called function names against the
  packaged Tableau catalog before calculated fields mutate the workbook, with
  structured diagnostics, close-match suggestions, and an explicit bypass for
  newer functions not yet present in the catalog.
- **Calculated-field semantic audit**: detect string-like calculated fields
  incorrectly declared as measures, preview exact metadata changes by default,
  and apply narrowly scoped repairs only when explicitly requested.
- **Explainable dashboard Gallery**: rank seven packaged layout templates from
  explicit dashboard requirements, report matching and penalty reasons, and
  bind exact worksheet names into the existing canonical dashboard layout DSL.

### Changed

- **MCP authoring workflow**: expose formula validation, calculated-field
  audit/repair, Gallery recommendation, Gallery layout generation, and Gallery
  resources through the stable MCP server surface.

## [0.26.0] - 2026-08-04

### Added

- **Advanced worksheet semantics**: create Tableau hierarchies, top-N or
  action-target sets, domain-completion `INDEX()` calculations, and average
  subtotals through the Python API, declarative specs, and MCP tools.
- **Interactive dashboards**: author native parameter and set actions in
  addition to filter, highlight, URL, and navigation actions. Dashboard
  analysis now detects those actions and navigation zones.
- **Layered and table chart builders**: build explicit multi-pane worksheets,
  including three-or-more-layer compositions and ordered multi-column formatted
  tables, without relying on fragile Measure Values ordering.
- **Richer chart primitives**: add field-backed reference lines, partitioned
  spatial map layers, dual-axis folding and Measure Names coloring. Workbook
  analysis recognizes step-area and formatted-table recipes.
- **Rich worksheet titles**: author visible plain-text titles or styled title
  runs with parameter placeholders that resolve to Tableau internal names.

### Fixed

- **Workbook editing and packaging**: preserve worksheet shelves during
  in-place edits, normalize Tableau `Attribute` derivations, and remove stale
  actions or duplicate assets when workbooks are rebuilt or packaged.
- **Connections and validation**: retry Tableau sign-in, bypass stale HTTP
  cache entries during validation, and report clearer upload HTTP failures.
- **Rich title serialization**: retain text in title runs and correctly replace
  parameter placeholders instead of producing empty Tableau `<run>` elements.

## [0.25.0] - 2026-07-30

### Added

- **Field-backed reference lines**: author Tableau reference lines whose values
  come from workbook fields, enabling month-level order benchmarks.
- **Native dashboard navigation**: create go-to-sheet actions and navigation
  buttons for multi-dashboard KPI experiences.
- **Spatial map authoring**: build point, line, and partitioned geometry layers
  for hub-and-spoke maps while preserving categorical field semantics.
- **Recipe detection**: workbook analysis and the capability registry now
  identify step-area charts and high-pane formatted-table constructions.

### Fixed

- **Bounded date filters**: serialize exact dates for authored date ranges.
- **Packaged workbook integrity**: deduplicate packaged assets and clear stale
  actions when dashboard views are replaced.

## [0.24.0] - 2026-07-28

### Added

- **Hierarchy authoring**: create ordered datasource drill paths through the
  Python, MCP, and declarative spec surfaces.
- **Domain completion**: add a worksheet-level `INDEX()` detail table
  calculation that enables Tableau densification for missing combinations.
- **Average subtotals**: configure measure visual totals and per-dimension
  subtotal labels, including Donna Coles' null-safe average pattern.
- **Semantic detection**: workbook analysis now recognizes hierarchies, domain
  completion, and subtotals as explicit advanced capabilities.

## [0.23.1] - 2026-07-28

### Added

- **Table-calculation authoring**: calculated fields accept string or structured
  `table_calc` metadata, including Tableau ordering and partition attributes.
  Metadata is propagated to worksheet column instances and nested
  table-calculation dependencies.
- **Parameter dashboard actions**: `add_dashboard_action` now supports native
  parameter actions with source fields, target parameters, aggregation, and
  clear-selection behavior through both the Python and MCP surfaces.
- **Donna Coles pilot showcase**: added a reproducible packaged-workbook example
  combining a selectable category parameter action with a dynamic moving
  average.

### Fixed

- **Table-calculation direction**: worksheet instances no longer hard-code
  `ordering-type="Columns"` when the authored calculation specifies another
  direction.
- **Parameter-action schema declaration**: generated workbooks automatically
  enable `ParameterAction` and `ParameterActionClearSelection` in the document
  format manifest so Tableau Desktop accepts `edit-parameter-action` nodes.

### Changed

- **Repository asset boundary**: removed root-level `scripts/` and `templates/`
  assets from the GitHub tree. Runtime workbook references now live under
  `src/cwtwb/references/`, while heavier migration examples stay under
  `examples/`.
- **Tests no longer depend on root templates**: test fixtures now use bundled
  references, `tests/fixtures`, or `examples/migrate_workflow` instead of
  repository-level `templates/...` paths.

## [0.23.0] - 2026-07-19

### Added

- **Expanded agent skill architecture**: the MCP skill resource surface now
  includes `data_quality`, `governance`, `synthetic_data`, `design_advisor`,
  `metric_blueprint`, `quality_review`, and `documentation` alongside the
  existing calculation, chart, dashboard, formatting, and validation guidance.
- **Schema and sample-data planning skills**: agents can now perform a local
  field-schema triage and define a safe sample-data contract before workbook
  authoring, without claiming unavailable row-level profiling or synthetic-data
  generation capabilities.
- **Metric, review, and handoff guidance**: added metric contracts, a
  seven-domain evidence-aware quality review, and brief/detailed workbook
  documentation structures for reproducible handoff.

### Changed

- **Design workflow strengthened**: `design_advisor` now produces a reviewable
  design specification covering audience constraints, question priority,
  chart/field mapping, KPI hierarchy, filters, interactions, layout, color,
  implementation sequence, and pre-build risks.
- **Calculation and governance guidance strengthened**: non-trivial
  calculations now use an explicit design contract; local governance now
  distinguishes evidence-backed authoring gaps from site-level governance.
- **Workflow attribution clarified**: the README and skills documentation note
  that the workflow independently adapts concepts from Adam Mico's public
  adammico-lab Tableau workflow skills. cwtwb does not bundle or copy their code
  or skill content.

## [0.22.9] - 2026-07-17

### Fixed

- **Agent field-reference guardrail**: chart field parsing now rejects generated Tableau column-instance names such as `[sum:Sales:qk]`, `[none:Category:nk]`, `[mn:Order Date:ok]`, and datasource-qualified variants copied from reference `.twb` files. Agents must pass user-facing field expressions such as `Sales`, `SUM(Sales)`, or `MONTH(Order Date)` instead of reusing internal XML tokens.

### Changed

- **Agent documentation hardened**: README, guide, MCP tool-surface resource, and chart-builder skill now explicitly warn agents not to treat `.twb` column-instance names as raw fields when using existing workbooks as references.

## [0.22.8] - 2026-07-14

### Added

- **MCP runtime diagnostics**: `get_mcp_status()` now reports the active Python executable and `tableauserverclient` availability/version without exposing credentials.

### Fixed

- **Validation dependency errors**: Tableau client import failures now identify the actual MCP runtime and provide an exact installation command, distinguishing missing dependencies from broken transitive imports.

## [0.22.7] - 2026-07-08

### Fixed

- **Help aliases avoid MCP hangs**: `cwtwb -help`, `cwtwb help`, `cwtwb -?`, and `cwtwb /?` now print CLI help instead of falling through to MCP stdio startup. The compatibility `cwtwb.mcp_server` entrypoint also honors these help aliases so stale console wrappers do not appear to hang.

## [0.22.6] - 2026-07-07

### Added

- **First-class CLI**: added the `cwtwb` command-line interface with smart TTY-aware startup, explicit `cwtwb mcp`, `doctor`, `status`, read-only workbook inspection commands, declaration-driven `run`, and common write commands for create, connection, chart, dashboard, layout, and migration workflows.
- **CLI automation spec**: added `examples/specs/basic_cli.yaml` as a minimal reproducible workbook generation example.

### Changed

- **MCP startup compatibility preserved**: `uvx cwtwb` still starts MCP when launched by a stdio MCP client, while interactive no-argument terminal usage now prints help instead of appearing to hang.
- **Release script credential lookup**: `scripts/publish_from_env.ps1` now falls back to `.env.pypi` for PyPI credentials when `.env` is reserved for Tableau runtime credentials.

## [0.22.5] - 2026-07-07

### Added

- **MCP status guardrail tool**: added `get_mcp_status()` so AI clients can inspect cwtwb MCP version, active workbook state, Tableau credential source names, and safe usage guidance without exposing secret values.

### Changed

- **Cloud validation priority clarified**: MCP instructions, validation skill docs, README, and guide now direct agents to prefer `validate_workbook_api(env_path=...)` for default `.twb` semantic validation because it does not publish or store the workbook.
- **Upload workflow narrowed to explicit publish scenarios**: `upload_workbook()` is now documented as the tool for publish/openability evidence, `.twbx` package validation, workbook IDs, and screenshots rather than the default validation path.
- **Runtime credential selection hardened**: explicit `env_path` now takes priority over MCP process environment variables for Tableau validation/upload/screenshot calls, preventing stale server config from overriding per-call credentials.
- **MCP tool surface consistency improved**: exported `configure_worksheet_style`, documented `screenshot_workbook(env_path=...)`, clarified Tableau Server datasource connection boundaries, and refreshed compatibility resource exports for older callers.

### Fixed

- **Schema documentation accuracy**: removed stale 2026.1-only wording in guide/tool docs and described local XSD validation as version-aware for 2026.1/2026.2.

## [0.22.4] - 2026-07-04

### Added

- **Runtime Tableau credential file selection**: `validate_workbook_api` and `upload_workbook` now accept `env_path`, allowing MCP callers to point at a project-specific `.env` file during a chat session without restarting the MCP server.

### Changed

- **Tableau validation config now follows workbook context**: when no explicit `env_path` is provided, Tableau validation falls back to process environment variables, `TABLEAU_ENV_FILE`, the workbook's sibling `.env`, the current working directory `.env`, the cwtwb project `.env`, and the user's home `.env`.

## [0.22.3] - 2026-07-03

### Added

- **Explicit YAML layout generation**: added `generate_layout_yaml()` as a first-class MCP/Python entrypoint for writing dashboard layout files in YAML, including automatic `.yaml` suffix normalization when callers omit the extension.

### Changed

- **Dashboard layout files now support JSON and YAML end-to-end**: `add_dashboard(layout=...)` accepts `.json`, `.yaml`, and `.yml` layout files, while the existing `generate_layout_json()` helper now writes JSON or YAML based on the requested output suffix.
- **Layout DSL documentation refreshed for AI workflows**: updated MCP guidance, regression tests, and backup design notes so agent prompts and local specs consistently describe layout files as JSON-or-YAML artifacts instead of JSON-only inputs.

## [0.22.2] - 2026-06-27

### Changed

- **Guided authoring implementation removed from the package**: deleted the dormant datasource-first guided authoring runtime, prompts, contracts, dedicated tests, and example assets so the shipped surface stays focused on stable workbook engineering workflows.
- **Guided authoring rebuild notes moved to backup**: preserved the future reconstruction plan as a non-runtime artifact under `backup/guided-authoring-rebuild.md` instead of shipping it in the active docs tree.

### Fixed

- **Connection regression tests no longer depend on removed guided examples**: Excel connection tests now read their checked-in sample workbook from `tests/fixtures/`, keeping the stable test path independent from deleted guided-authoring assets.

## [0.22.1] - 2026-06-26

### Added

- **Canonical MCP module entrypoint**: added `cwtwb.mcp_server` as the single source of truth for launching the MCP server. `cwtwb`, `cwtwb-mcp`, `python -m cwtwb.mcp_server`, and older compatibility entrypoints now converge on the same tool-registration path.
- **Backward-compatible resource shim**: restored `cwtwb.mcp.resources` imports for older tests and external callers while keeping resources implemented in `cwtwb.mcp.app`.

### Fixed

- **Calculated field removal now clears all registry aliases**: `remove_calculated_field()` now removes both the display-name and internal-name registry entries, so deleted calculated fields no longer appear in `list_fields()` after removal.
- **Compatibility exports for legacy MCP callers**: `cwtwb.server` once again re-exports older migration and MCP helper symbols expected by existing tests and integrations.

## [0.22.0] - 2026-06-26

### Added

- **REST API semantic validation**: 3 Tableau Cloud REST API v3.29 validation endpoints — `validate`, `validate_and_upload`, and `validate_uploaded`. Provides semantic validation that guarantees a workbook will open in Tableau (not just XML conformance). Requires Tableau Cloud June 2026+ or Server 2026.2+.
- **`validate_workbook_api` MCP tool**: new MCP tool that validates `.twb` files via the Tableau Cloud REST API without publishing. Supports both syntactic and semantic validation levels. Renamed from `validate_workbook` to avoid conflict with the existing local XSD validation tool.
- **Version-aware XSD schema selection**: the local XSD validator now auto-detects the TWB version attribute and selects the matching schema (2026.1 or 2026.2). Legacy versions (18.0, 18.1) are mapped to 2026.1.
- **`save()` enforces REST API validation**: when `.env` is configured and the server supports it (Tableau Cloud 2026.2+), `save()` automatically runs REST API semantic validation after local XSD validation passes. If validation fails, `TWBValidationError` is raised before the file is written. If `.env` is not configured, only local XSD validation runs.
- **2026.2 XSD schema**: vendored `twb_2026.2.0.xsd` (7830 lines) from the official `tableau-document-schemas` repository.

### Changed

- **`validate_workbook_api` MCP tool now calls REST API**: the tool was previously a wrapper around local XSD validation; it now validates via the Tableau Cloud REST API for semantic correctness.
- **`SchemaValidationResult` includes schema version**: the result object now has a `schema_version` field indicating which XSD schema was used (e.g. "2026.1", "2026.2").
- **Vendored XSD schemas bundled in wheel**: `tableau-document-schemas` XSD files are now included in the built wheel under `cwtwb/vendor/`, ensuring `uvx cwtwb` and other packaged installs can run XSD validation without a repository checkout.

### Fixed

- **Date fields incorrectly registered as measures in `_init_fields`**: date fields from Excel/CSV connections were sometimes registered as measures instead of dimensions, causing incorrect default chart bindings. Fixed field type detection to properly classify date columns.
- **Sheet-name suffix leaked into field names for single-sheet Excel connections**: when connecting a single-sheet Excel workbook, field names incorrectly included the sheet name suffix (e.g. `Sheet1$Field` instead of `Field`). Fixed to strip the suffix for single-sheet workbooks.

## [0.21.0] - 2026-06-23

### Added

- **Skill references in MCP tool responses**: AI agents are now guided to read the relevant skill file (`calculation_builder`, `chart_builder`, `formatting`, `dashboard_designer`) before using key tools. Skill hints appear in both tool docstrings (via `read_resource` instructions) and return values (via `📖 For best practices, read: ...`).
  - Affected tools: `add_calculated_field`, `configure_chart`, `configure_dual_axis`, `configure_chart_recipe`, `configure_worksheet_style`, `add_dashboard`
  - Expected to improve chart configuration accuracy for AI agents by surfacing best practices at the point of use.

### Changed

- **Default dashboard layout is now `"auto"`**: `add_dashboard` defaults to `layout="auto"` instead of `"vertical"`. The `"auto"` layout currently falls back to a simple vertical stack and is the recommended starting point; pass explicit layout dicts or JSON files for mixed layouts.

### Fixed

- **Date fields no longer get automatic aggregation**: `_default_aggregation()` returns `None` for date/datetime types instead of `"Year"`. This prevents Tableau from auto-creating a `"yymmdd"` date hierarchy on date fields imported via `set_excel_connection` or `set_csv_connection`. Date fields are now treated as dimensions without automatic hierarchy creation.
- **Datasource caption matches Excel filename**: `set_excel_connection` now updates the datasource `caption` attribute to the Excel filename (without extension) instead of keeping the template's default caption (e.g. `"Superstore"`).
- **Field duplication on `set_excel_connection`**: old `metadata-records` are now cleaned before rebuilding external datasource metadata, preventing fields from appearing twice after calling `set_excel_connection`.
- **README**: corrected "Tableau Cloud" references to "Tableau Cloud/Server" throughout.

## [0.20.0] - 2026-06-18

### Added

- **Cloud validation module (`cwtwb.validate`)**: upload generated `.twb` to Tableau Cloud/Server to verify structural validity, with optional screenshot for human review.
  - `upload_workbook` MCP tool: packages `.twb` + data into `.twbx` and uploads to Tableau Cloud/Server. Upload success confirms the workbook is structurally valid.
  - `screenshot_workbook` MCP tool: captures a view image from a published workbook for visual inspection.
  - Optional dependency: `pip install "cwtwb[validate]"` to install `tableauserverclient`.
  - Configuration via `.env` file (see `.env.example`).

## [0.19.0] - 2026-06-13

### Added

- **TWBX packaging bundles external data on save**: added automatic detection and embedding of local CSV or Excel files referenced by the workbook datasource directly into the output packaged workbook (.twbx).
- **Rich-text tooltips and label aggregation enhancements**:
  - Combined TextChartBuilder and builder loops to parse and merge consecutive `label_runs`.
  - Added support for multiple tooltip measures and custom expressions under SUM/ATTR aggregations to ensure consistent tooltip resolution.
  - Enabled support for `label_extra` on the text shelf inside `TextChartBuilder`.

### Changed

- **Consolidated modules for AI-friendly codebase**: restructured internal codebase to reduce files from 44 to 24 by grouping related logic, improving context limits for AI agents without affecting public API signatures.

### Fixed

- **Tableau workbook publishing and schema validation compatibility**:
  - Replaced incorrect mark classes at the SDK layer (e.g. "Scatter" normalized to "Circle") so generated workbooks conform to Tableau 18.1 strict DTD schemas.
  - Resolved viewpoint element structural violations in worksheet and dashboard windows.
  - Filtered numeric literals (such as size dimensions in BAN maps) so they are no longer misidentified as field names.

## [0.18.9] - 2026-05-16

### Changed

- **Release refresh for a republish**: bumped the package version so the project can be published again after the previous `0.18.8` artifacts already existed on PyPI.

## [0.18.8] - 2026-05-11

### Fixed

- **Date and time fields no longer fall through to `SUM(...)` defaults**: the shared measure-intent helpers now keep date-like fields on `MONTH(...)`/date bindings while preserving explicit expressions such as `YEAR(Order Date)` and keeping raw numeric measures on `SUM(...)`.
- **Regression coverage for date-like measure intent**: added tests so raw date fields, explicit date expressions, and standard numeric measures all keep the intended view bindings.

## [0.18.7] - 2026-05-08

### Added

- **Shared measure-intent normalization across SDK and MCP authoring**: bare, non-calculated measures now default to `SUM(...)` through a shared helper so direct chart building, showcase recipes, and guided execution plans all resolve raw measures the same way.
- **Recipe entrypoints now canonicalize measure args before dispatch**: `configure_chart_recipe(...)` normalizes lollipop, donut, and butterfly measure arguments so callers can pass raw fields while the generated workbook still uses aggregated view bindings.
- **Regression coverage for raw-measure recipe generation**: added tests and tmp workbook samples covering raw-measure lollipop, donut, and butterfly recipes plus direct chart generation.

### Changed

- **Tableau workbook generation now keeps SDK and MCP behavior aligned**: field registry view bindings and guided execution plan defaults now share the same measure-intent rule set, reducing divergence between direct SDK calls and authoring flows.

## [0.18.6] - 2026-05-06

### Added

- **Guided authoring now supports CSV datasources end-to-end**: datasource intake accepts `.csv`, infers delimiter and UTF-8-SIG schema samples, and can generate execution plans that call `set_csv_connection`.
- **CSV connection introspection in core connections mixin**: local CSV files can be sampled and normalized into Tableau field metadata when explicit field payloads are omitted.

### Changed

- **Datasource metadata rebuild path is generalized for tabular sources**: external metadata rebuild now supports both sheet-like and file-like source objects with configurable relation/capability overrides, improving consistency across Excel/CSV flows.
- **MCP/server authoring surfaces expose CSV connection execution**: authoring tool whitelist and MCP wrappers include `set_csv_connection` so guided runs can apply CSV-backed plans directly.

### Fixed

- **Regression coverage for CSV authoring + connection behavior**: expanded tests across connection handling and MCP tools to validate CSV schema inference, planning, and execution wrappers.

## [0.18.5] - 2026-04-28

### Added

- **Dashboard capability catalog now includes `Text` and `Empty` zones**: `list_capabilities`/`describe_capability`/`analyze_twb` now classify `type-v2='text'` and `type-v2='empty'` as declared `dashboard_zone` support instead of `unknown`.
- **Template-fit regression coverage for layout-only dashboards**: added analyzer coverage against `examples/superstore_recreated/Exec Overview Recreated.twb` to ensure text/empty zones stay recognized in future releases.

### Changed

- **Declarative text zones support multi-run rich text**: dashboard layout nodes of `type="text"` now accept `runs=[...]` so generated TWB XML can emit multiple `<formatted-text><run ...>` segments (for title/KPI placeholders and mixed formatting) while preserving backward compatibility with single-run `text` payloads.

## [0.18.4] - 2026-04-23

### Fixed

- **`generate_layout_json` now fails fast for invalid dashboard schemas**: the MCP layout generator now validates and normalizes `layout_tree` with the same declarative DSL used by `add_dashboard` before writing JSON. Invalid roots such as `type="dashboard"` or unsupported nodes (for example `zone`, `header`, and absolute-position payloads) now return a clear failure message and do not write a misleading layout file.
- **Layout generation regression coverage**: added a test that passes a non-DSL `layout_tree` and asserts `generate_layout_json` fails with an explicit schema error and leaves no output file behind.

## [0.18.3] - 2026-04-22

### Fixed

- **Packaged MCP installs can now run XSD validation**: the Tableau TWB XSD schema is included in the built wheel under `cwtwb/vendor/...`, and the validator now resolves the schema from either the installed package or a source checkout. This fixes `uvx cwtwb` returning `XSD schema not available — vendor/tableau-document-schemas not found` when agents call `validate_workbook`.
- **Agent-facing save guidance is clearer**: default MCP instructions and tool descriptions now state that `save_workbook` is the only default MCP tool that writes the active in-memory workbook to disk, while `validate_workbook` only validates and `analyze_twb` requires an existing saved file.

## [0.18.2] - 2026-04-22

### Changed

- **Default MCP entrypoint now hides guided authoring**: the `cwtwb` MCP server no longer registers the datasource-first guided authoring tools, guided prompts, guided contract resource, or `authoring_workflow` skill by default. The underlying Python modules remain in the package and can be re-registered from a future dedicated entrypoint, but the default MCP surface now stays focused on direct workbook engineering tools.
- **Default MCP instructions now describe only the explicit workbook-editing path**: server instructions now point agents to `create_workbook` / `open_workbook`, worksheet/chart/dashboard tools, datasource connection tools, validation, and `save_workbook`, without embedding a long guided workflow that can pull agents into the wrong mode.
- **Migration MCP surface is explicit by default**: `migrate_twb_guided` remains available as a Python convenience wrapper, but it is no longer registered as a default MCP tool. MCP clients should use `inspect_target_schema`, `profile_twb_for_migration`, `propose_field_mapping`, `preview_twb_migration`, and `apply_twb_migration`.
- **Save-time validation is now fail-closed on strict serialized workbook errors**: `TWBEditor.save()` writes to a temporary `.twb`/`.twbx`, parses the saved file back from disk, runs structural validation and strict Tableau XSD validation, and only replaces the final output after validation passes. Known Tableau compatibility warnings remain non-fatal.

### Fixed

- **Invalid serialized workbook XML no longer reaches the final output path**: strict XSD failures now raise `TWBValidationError` before the temporary file is promoted.
- **Datasource calculated fields are inserted in XSD-safe order**: new calculated fields now appear before later datasource sections such as `column-instance`, `group`, `extract`, `layout`, and `style`, avoiding invalid XML in existing TWBX workbooks.
- **Declarative layout background aliases now emit valid Tableau style attributes**: `bg_color` / `bg-color` are normalized to the XSD-valid `background-color`.
- **`analyze_twb` ignores XML comments during feature scanning**: generated watermark comments no longer cause QName parsing errors.

## [0.18.1] - 2026-04-21

### Fixed

- **Nested dashboard layout objects no longer render as empty dashboards**: `add_dashboard` now recursively normalizes legacy container aliases such as `{"type": "horizontal"}` and `{"type": "vertical"}` into the canonical `{"type": "container", "direction": ...}` layout model before XML generation.
- **Invalid dashboard layout nodes now fail loudly**: unknown layout node types raise a `ValueError` with the offending tree path instead of returning `"Created dashboard"` while producing an empty root `<zone>`.
- **MCP-generated layout JSON is safer for complex dashboards**: object layouts produced by `generate_layout_json` or passed directly through the MCP `add_dashboard` tool now preserve deeply nested worksheet zones instead of silently dropping child containers.

### Changed

- **Dashboard layout documentation now uses the canonical schema**: README, MCP layout helper docs, SDK docstrings, and the dashboard designer skill now recommend `type="container"` plus `direction="horizontal" | "vertical"` while documenting recursive compatibility for legacy aliases.
- **Dashboard layout regression coverage**: added a three-level nested legacy-layout test mirroring real MCP output (`horizontal -> vertical -> horizontal/vertical`) and asserting that `list_dashboards()` reports all worksheet zones.
- **Release tooling**: added `scripts/publish_from_env.ps1` so Windows releases can build and upload only the active package version from `.env` credentials without printing tokens.

## [0.18.0] - 2026-04-17

### Added

- **Worksheet clone and local refactor workflow**: added SDK and MCP/server support for duplicating an existing worksheet and rewriting only the cloned worksheet's field and calculation references.
  - New APIs and tools: `clone_worksheet`, `preview_worksheet_refactor`, and `apply_worksheet_refactor`
  - New worksheet visibility helper: `set_worksheet_hidden`
  - Worksheet refactor previews now report renamed local columns, rewritten formulas, cloned datasource-level calculations, and worksheet-local reference rewrites
- **Worksheet clone/refactor MCP prompt**: added the built-in `worksheet_clone_refactor` prompt for guiding an `open -> clone -> preview -> apply -> unhide -> save` workflow through the workbook tool surface.
- **Worksheet refactor example**: added `examples/worksheet_refactor_kpi_profit/` with a local source workbook copy, a runnable `generate_example.py`, and an output workbook containing a visible `1. KPI Profit` worksheet cloned from `1. KPI`.
- **Prompt example for worksheet refactor**: added `examples/prompts/demo_worksheet_refactor_kpi_profit_prompt.md` in the same style as the existing natural-language MCP prompt examples.
- **Regression coverage for worksheet clone/refactor**: added `tests/test_worksheet_refactor.py` covering both direct `TWBEditor` usage and `server.py` wrappers against the real `5 KPI Design Ideas (2).twb` workbook.
- **Regression coverage for MCP wrappers and prompt registration**: added targeted tests for worksheet clone/refactor MCP wrappers, worksheet visibility updates, and `worksheet_clone_refactor` prompt registration.

### Fixed

- **Cloned hidden KPI sheets remained invisible in Tableau Desktop**: cloned worksheet windows can now be explicitly unhidden so the generated worksheet appears in visible sheet tabs when opened in Tableau.
- **Worksheet refactor display labels could fall back to the old metric after clone + replace**: `apply_worksheet_refactor()` now performs a worksheet-local identity-normalization pass for generic `Calculation_*` fields, renames target-metric calculations to stable semantic names, rewrites worksheet references to those new identities, and returns `post_process` evidence (`renamed`, `rewrite_map`) through both the SDK and MCP layers.

## [0.18.0] - 2026-03-31

### Changed

- Routine package release with latest source updates since `0.17.0`.

## [0.17.0] - 2026-03-21

### Added

- **Guided MCP authoring runs**: added a datasource-first, human-in-the-loop workflow that starts from a real local Excel or Hyper file and writes versioned artifacts to `tmp/agentic_run/{run_id}/`.
  - New run lifecycle MCP tools: `start_authoring_run`, `list_authoring_runs`, `get_run_status`, `resume_authoring_run`
  - New guided authoring MCP tools: `intake_datasource_schema`, `draft_authoring_contract`, `review_authoring_contract_for_run`, `finalize_authoring_contract`, `confirm_authoring_stage`, `build_execution_plan`, `generate_workbook_from_run`
  - New `authoring_run.py` runtime with run manifests, confirmation gates, artifact versioning, execution-plan generation, and failure-state tracking
- **Datasource-first MCP prompts**: added `guided_dashboard_authoring`, `dashboard_brief_to_contract`, `light_elicitation`, and `authoring_execution_plan` to guide natural-language requests through schema intake, contract review, execution planning, and workbook generation.
- **Excel datasource connection support**: added `set_excel_connection` to the SDK/MCP surface so guided runs can repoint the workbook datasource to a local Excel file selected during schema intake.
- **New dashboard action types**: `add_dashboard_action` now supports `url` and `go-to-sheet` in addition to the existing `filter` and `highlight` behaviors.
- **Worksheet captions**: added `set_worksheet_caption` to the SDK/MCP surface for plain-text worksheet captions.
- **Authoring contract template update**: added `workbook_template` to the contract schema so guided runs can carry a template decision from contract finalization into execution planning.
- **Regression coverage for guided runs**: added `tests/test_agentic_authoring_v1.py` covering prompt registration, run lifecycle, Excel/Hyper schema intake, contract rewrite-after-rejection, end-to-end workbook generation, and failure-state handling.
- **Agent-first analysis guardrails**: guided authoring now enforces 2-4 candidate analysis directions before contract authoring can proceed, and the human-chosen `selected_direction_id` must be confirmed as part of the default guided path.
- **Regression coverage for agent-first contract execution**: added targeted tests for worksheet shorthand normalization, executive overview layout aliases, multi-direction analysis validation, and dual-axis execution planning for time-series combo charts.

### Changed

- **Examples and docs**: replaced the old pre-baked `agentic_mcp_authoring` demo artifacts with a runtime-oriented walkthrough that starts from a datasource file and lets the MCP workflow generate artifacts dynamically.
- **Guided prompt defaults**: the default human-facing checkpoints are now `schema`, `analysis`, `contract`, and `wireframe`. `execution_plan` is still persisted, but it is treated as an internal read-only artifact unless the human explicitly asks to inspect it.
- **Skill guidance**: updated the skills documentation and authoring workflow skill to recommend a gated flow of `datasource -> schema -> analysis -> contract -> wireframe -> generation`.
- **Profile-aware contract review**: the contract review flow remains generic while using external dataset profiles as hints during normalization and defaulting.

### Fixed

- **Hyper schema inspection robustness**: Hyper inspection now uses project `tmp/` paths, falls back more safely when temporary copies are unavailable, and raises clearer runtime errors when the local Hyper environment cannot inspect the datasource.
- **Workbook generation failure visibility**: guided runs now record `workbook_generation_failed` with the failed tool step and last error in the manifest, making interrupted runs resumable and diagnosable.
- **Worksheet shorthand loss during contract normalization**: top-level worksheet fields such as `rows`, `columns`, `measure_values`, `tooltip`, `color`, `label`, `detail`, `size`, `wedge_size`, and `geographic_field` are now promoted into canonical `encodings` so contract-finalized charts do not silently lose color, tooltip, or shelf mappings during execution.
- **Executive overview layout alias fallback**: layout patterns such as `top-kpis + trend-row + breakdown-row` now resolve to the canonical executive overview layout instead of falling back to a plain vertical stack.
- **Dual-axis combo planning for time-series trends**: `build_execution_plan(...)` now detects `Sales bar + Profit line`-style requests and emits `configure_dual_axis` instead of routing them through the single-mark `configure_chart` path; semantic validation was updated to assert both pane mark classes are present.

## [0.16.0] - 2026-03-19

### Fixed

- **`FieldRegistry.remove()` missing**: `TWBEditor.remove_calculated_field()` and its `remove_calculated_field` MCP tool called `self.field_registry.remove()`, but `FieldRegistry` only defined `unregister()`. Added the missing `remove()` method; the MCP tool now works correctly instead of raising `AttributeError`.
- **Dual-axis pane secondary ID mismatch**: `DualAxisChartBuilder` wrote `id="3"` for the secondary pane in both horizontal and vertical configurations, while all test assertions and internal lookups expected `id="2"`. Changed pane_2 id to `"2"` in both the same-measure (lollipop/donut) and different-measure (combo) branches.
- **`format_capability_catalog()` missing `level_filter` parameter**: The function signature accepted no arguments, but the capability registry design and test suite expected an optional `level_filter: str` parameter to restrict output to a single level (e.g. `"core"`). Added the parameter; calling without it preserves the existing full-catalog behavior.
- **`inspect_target_schema` crashes on non-Excel paths**: The MCP tool passed any path directly to `xlrd.open_workbook()`, raising `FileNotFoundError` or `XLRDError` for `.csv`, non-existent files, or unsupported formats. Added an extension check up-front and a `try/except` fallback; both now return a readable `"Unsupported…"` string instead of an exception.
- **`analyze_twb` missing Capability gap section**: `analyze_twb` returned only `report.to_text()`, omitting the decision-oriented gap summary that `diff_template_gap` produces separately. The tool now appends `report.to_gap_text()` so a single `analyze_twb` call includes both the capability catalog and the gap triage.

## [0.15.0] - 2026-03-18

### Added

- **XSD schema validation** against the official Tableau TWB XSD (2026.1), vendored at `vendor/tableau-document-schemas/`:
  - `TWBEditor.validate_schema()` — validates the in-memory workbook without saving first; returns a `SchemaValidationResult` with `valid`, `errors`, `schema_available`, and `to_text()` summary.
  - `validate_workbook` MCP tool — validates the current open workbook (in memory) or any `.twb`/`.twbx` file on disk by path. Errors are reported as informational; Tableau itself occasionally generates workbooks that deviate from the schema.
  - `validate_against_schema(root)` — public SDK function in `cwtwb.validator`, accepts an lxml `_Element` and returns `SchemaValidationResult`.
  - `SchemaValidationResult` exported from the top-level `cwtwb` package.
  - Two missing XSD imports (`http://www.tableausoftware.com/xml/user` and `http://www.w3.org/XML/1998/namespace`) resolved via local stub XSD files written to `vendor/tableau-document-schemas/schemas/2026_1/` at first use; schema is loaded once and cached for the process lifetime.

## [0.14.0] - 2026-03-17

### Added

- **`.twbx` (Packaged Workbook) support**: `TWBEditor` now reads and writes Tableau Packaged Workbook files transparently.
  - **Open**: `TWBEditor("file.twbx")` and `TWBEditor.open_existing("file.twbx")` unzip the archive, locate the embedded `.twb`, and parse it in-memory. The source ZIP path and inner filename are recorded for later re-packing.
  - **Save as `.twbx`**: `editor.save("output.twbx")` serializes the updated XML and re-packs it into a new ZIP, carrying over all bundled assets (`.hyper` data extracts, images, etc.) from the source `.twbx` automatically.
  - **Save as `.twb` from a `.twbx` source**: `editor.save("output.twb")` extracts just the workbook XML, discarding the packaging.
  - **Plain `.twb` → `.twbx`**: any `.twb`-sourced workbook can be packaged by saving with a `.twbx` extension; the result is a single-entry ZIP containing the workbook XML.
  - MCP tools `create_workbook`, `open_workbook`, and `save_workbook` all support `.twbx` paths with no changes to call signatures.
- **`tests/test_twbx_support.py`**: 25 pytest cases covering open, round-trip save, extract/image preservation, plain-TWB-to-TWBX conversion, modify-and-resave, and MCP tool integration.

## [0.13.0] - 2026-03-17

### Added

- **Rich-text `label_runs` in `configure_chart`**: Multi-style labels built from a list of run dicts. Each run supports `text` (literal string), `field` (field expression → `<field_ref>` CDATA), `prefix`, and per-run font attributes (`fontname`, `fontsize`, `fontcolor`, `bold`, `fontalignment`). Use `"\n"` as text to insert a paragraph separator. Pass `"fontalignment": None` to suppress the default alignment attribute. Enables KPI cards with two-line labels, dynamic titles with inline field values, and branded separators.
- **14 new `configure_worksheet_style` options**:
  - `hide_col_field_labels` / `hide_row_field_labels` — hide column and row field label headers in table/cross-tab views
  - `hide_droplines` — remove drop lines from mark tooltips
  - `hide_table_dividers` — remove row/column divider lines in cross-tab views
  - `hide_reflines` — hide reference lines
  - `disable_tooltip` — disable tooltip entirely (`tooltip-mode='none'`)
  - `pane_cell_style: dict` — pane-level cell text alignment, e.g. `{"text-align": "center", "vertical-align": "center"}`
  - `pane_datalabel_style: dict` — pane-level data label font family, size, and color
  - `pane_mark_style: dict` — pane-level mark color, stroke, transparency, and size (0.0–1.0 scale via `"size"` key)
  - `pane_trendline_hidden: bool` — hide trendline in pane style
  - `label_formats: list[dict]` — per-field label style (font, color, orientation, display toggle)
  - `cell_formats: list[dict]` — per-field table cell style
  - `header_formats: list[dict]` — per-field header height/width
  - `axis_style: dict` — global tick color plus per-field axis display and height control
- **`mark_color_1` in `configure_dual_axis`**: Explicit hex color for primary-axis marks, symmetric with the existing `mark_color_2`. Useful for pairing a gray bar (`mark_color_1`) against a blue target GanttBar (`mark_color_2`).
- **`color_map_1` in `configure_dual_axis`**: Datasource-level palette mapping for the primary-axis `color_1` field, using the same mechanism as `configure_chart(color_map=...)`.
- **`default_format` in `add_calculated_field`**: Optional Tableau number format string written as `default-format` on the column XML, e.g. `'c"$"#,##0,.0K'`.
- **`color_map` in `configure_dual_axis(extra_axes=[...])`**: Custom palette for `:Measure Names` when used as `"color"` on an extra axis. Each bucket is mapped to a hex color via a datasource-level `<encoding>` element.
- **`show_title` in dashboard layout nodes**: Pass `show_title: false` in a layout zone dict to suppress the worksheet title bar inside a dashboard zone.
- **Expanded test suite — 7 new test modules**:
  - `test_worksheet_style.py` — all 18 `configure_worksheet_style` options (hide flags, background, pane styles, per-field formats, axis style)
  - `test_label_runs.py` — text runs, field-ref runs, newline separator, font styling, prefix, fontalignment suppression, KPI card and dynamic title patterns
  - `test_dual_axis_basic.py` — horizontal/vertical dual-axis combos, shared axis, color encoding, filters
  - `test_dual_axis_advanced.py` — `mark_color_1/2`, `color_map_1`, `reverse_axis_1`, `hide_zeroline`, synchronized axis, `show_labels`, `size_value_1/2`
  - `test_dashboard_action_types.py` — highlight action (`tsc:brush`), field-captions param, multiple coexisting actions, error handling (unsupported type, unknown dashboard)
  - `test_mcp_tools.py` — `remove_calculated_field` (add/remove/re-add cycle), connection MCP wrappers, `inspect_target_schema`, `list_capabilities`, `analyze_twb`
  - `test_template_datasource_structure.py` — Superstore template structural sanity: column count, connection class, datasource-dependencies
- **`tests/README.md`**: Full test suite documentation — run instructions, file index grouped by coverage area, function-to-test mapping table, known gaps.

### Changed

- **Examples reorganized**: Scripts moved from `examples/` root into `examples/scripts/` with consistent `demo_` prefix naming. `examples/README.md` updated with a new 7-script progression table and expanded Showcase Projects section.
- **Exec Overview example refined**: Dashboard header updated to 2023, KPI cards use `pane_cell_style` for center alignment, `show_title: false` on Sales by Sub-Category worksheet, spacer zone added for axis alignment.

## [0.12.0] - 2026-03-13

### Added
- **Bundled Hyper Extracts**: `Sample - EU Superstore.hyper` and `Sample _ Superstore.hyper` are now included in `src/cwtwb/references/` and distributed with the wheel. `hyper_and_new_charts.py` and `build_exec_overview.py` no longer require a cloned repository.
- **Progressive Examples**: All scripts in `examples/scripts/` (5 steps, Beginner → Advanced) and prompts in `examples/prompts/` (10 steps, Beginner → Advanced) now carry explicit step numbers and difficulty labels. `examples/README.md` rewritten with a Quick Start section and full progression tables.

### Fixed
- **Packaging**: Removed redundant `artifacts` declarations from `pyproject.toml`. All non-Python files under `src/cwtwb/` are git-tracked and included in the wheel automatically via `packages = ["src/cwtwb"]`.
- **`.gitignore`**: Added `!src/cwtwb/references/*.hyper` exception so bundled Hyper files are tracked by git and always present at wheel build time.
- **Examples — zero external dependencies**: All scripts in `examples/scripts/` and prompts in `examples/prompts/` updated to use `TWBEditor("")` / `create_workbook("")` (built-in default template) instead of hard-coded paths to `src/cwtwb/references/empty_template.twb`. All work after a plain `pip install cwtwb`.

## [0.11.0] - 2026-03-13

### Added
- **Table Calculation Fields**: `add_calculated_field` now accepts a `table_calc` parameter (e.g. `table_calc="Rows"`) that writes a `<table-calc ordering-type="..."/>` child inside the `<calculation>` element, enabling `RANK_DENSE`, `RUNNING_SUM`, `WINDOW_AVG`, and all other Tableau table calculation functions to work correctly in the generated workbook.
- **Table Calc Column Instances**: `_setup_datasource_dependencies` in `builder_base` now automatically propagates a `<table-calc ordering-type="Columns"/>` element to any `<column-instance>` whose source column contains a table-calc calculation, matching the pattern Tableau uses for rank and running calculations.
- **Multi-field Label Support**: `configure_chart` now accepts `label_extra: list[str]` to bind multiple `<text>` encodings to a single mark, enabling combined text labels such as a sales figure plus a state name in one cell.
- **Row Dimension Label Hiding**: `configure_worksheet_style` now accepts `hide_row_label: str` to suppress the header column that Tableau renders for a rows-shelf dimension (adds `<style-rule element="label"><format attr="display" ... value="false"/></style-rule>`).
- **Donut Chart via `extra_axes`**: Pie panes in `configure_dual_axis(extra_axes=[...])` now automatically receive a `<size column="[Multiple Values]"/>` encoding when `measure_values` is present, completing the standard Tableau donut chart pattern without manual intervention.
- **Non-traditional Pie Mark via `BasicChartBuilder`**: `configure_chart(mark_type="Pie")` without `color` or `wedge_size` now routes through `BasicChartBuilder` instead of `PieChartBuilder`, allowing a Pie mark to display a label (e.g. a rank number) on a dimension-shelved view while retaining full rows/sort/filter support.
- **`selection-relaxation-disallow` on single-pane charts**: All charts built by `BasicChartBuilder` now set `selection-relaxation-option="selection-relaxation-disallow"` on the `<pane>` element, matching Tableau's default for filtered single-view worksheets and preventing click-interaction from relaxing Top N or categorical filters.

### Fixed
- **Measure Names filter ordering**: In `configure_dual_axis` with `extra_axes` containing `measure_values`, the Measure Names `<filter>` is now inserted into the `<view>` before Top N filters, matching the element order Tableau produces when creating these worksheets interactively.

### Example
- **Exec Overview Recreated** (`examples/superstore_recreated/`): Added `Rank CY` table calculation field; corrected `Top 5 Locations` to use Pie mark with Rank CY label; corrected `Top 5 Locations text` and `Sales by Sub-Category` to match reference workbook (donut size encoding, label style rules, filter order).

## [0.10.0] - 2026-03-11

### Fixed
- **XML Schema Conformity**: Fixed strict DTD validation errors related to `<pane>` child element ordering (e.g., `<customized-label>` must precede `<style>`) and `<datasource>` element ordering.
- **Customized Labels**: Fixed `<customized-label>` generation to correctly wrap dynamic template variables with physical `<` and `>` runs within the XML `<formatted-text>` nodes, complying with strict formatting limits.
- **Object-Graph Relationship Wiping**: Completely rewrote the `set_hyper_connection` logic for multi-table connections. It now preserves table-level relational links by surgically updating individual pre-existing `<object-graph>/<relation>` attributes correctly matching object definitions instead of flattening them into an unmapped collection.

### Added
- **Charting Capabilities**: Added parameters `axis_fixed_range` to configure exact visual bounds on measures, `color_map` for granular dataset-level color palette assignments, `mark_sizing_off` to disable auto scaling, `customized_label` for rich template texts, and `text_format` for rapid formatting adjustments.
- **Dashboard Enhancements**: Added support for explicit `"empty"` layout model objects acting as blank spacers within absolute sizing layouts.
- **MCP Server Capabilities**: Exposed `configure_worksheet_style` tool expressly to cleanly edit gridlines and aesthetics independently of core configuration.

## [0.9.0] - 2026-03-10

### Added
- **Unified Recipe Chart API**: Added `configure_chart_recipe` as the single MCP/server entrypoint for showcase recipes, covering `lollipop`, `donut`, `butterfly`, and `calendar` via one registry-driven dispatcher.
- **Recipe Validation Coverage**: Added regression tests for unknown recipe rejection, required-argument validation, automatic prerequisite field creation, and full `all_supported_charts` showcase reconstruction through the unified recipe API.

### Changed
- **Recipe Tool Surface**: Replaced the old recipe-specific MCP tools with one `configure_chart_recipe` interface to keep the public API compact as more showcase patterns are added.
- **Recipe Defaults**: Donut and Calendar recipes now auto-create their standard helper calculations (`min 0` and `Sales Over 400`) when those defaults are used and the fields are missing.
- **Examples and Prompts**: Updated README, examples, skill docs, and the showcase MCP prompt to teach the unified recipe workflow instead of enumerating one tool per recipe chart.

### Removed
- **Recipe-Specific MCP Tools**: Removed `configure_lollipop_chart`, `configure_donut_chart`, `configure_butterfly_chart`, `configure_calendar_chart`, and `apply_calendar_chart_layout` from the public MCP/server API.

## [0.8.0] - 2026-03-09

### Added
- **Capability Registry**: Added a shared capability catalog that classifies chart, encoding, dashboard, action, connection, and feature support into `core`, `advanced`, `recipe`, and `unsupported` tiers.
- **TWB Gap Analysis**: Added `twb_analyzer.py` plus MCP tools `list_capabilities`, `describe_capability`, `analyze_twb`, and `diff_template_gap` so templates can be evaluated against the declared product boundary before implementation work begins.
- **Hyper Example Coverage**: Added `tests/test_hyper_example.py` to lock in the Advent Calendar Hyper example's physical `Orders_*` table resolution via Tableau Hyper API.

### Changed
- **Product Positioning**: Updated the root README and example READMEs to describe `cwtwb` as a workbook engineering toolkit rather than a conversational analysis competitor.
- **Chart Architecture**: Refactored chart handling into focused modules under `src/cwtwb/charts/`, including dispatcher, pattern mapping, routing policy, helpers, and a dedicated text builder while keeping the public `configure_chart` API stable.
- **Dashboard Architecture**: Split dashboard orchestration, layout resolution, datasource dependency generation, and action creation into dedicated modules while keeping `DashboardsMixin` as a thin compatibility facade.
- **Layout Architecture**: Split declarative layout computation and XML rendering into `layout_model.py` and `layout_rendering.py`, leaving `layout.py` as a compatibility export layer.
- **MCP Architecture**: Split the MCP server implementation into `mcp/app.py`, `mcp/state.py`, `mcp/resources.py`, `mcp/tools_support.py`, `mcp/tools_layout.py`, and `mcp/tools_workbook.py`, with `server.py` now acting as a thin compatibility entry point.
- **Advanced Hyper Example**: Updated `examples/hyper_and_new_charts.py` to prefer the Tableau Advent Calendar `Sample - EU Superstore.hyper` extract and resolve the physical `Orders_*` table name automatically.

### Fixed
- **Hyper Extract Selection**: The advanced Hyper example no longer picks the first bundled `.hyper` file opportunistically and instead targets the intended Superstore extract.
- **Hyper Table Resolution**: The advanced Hyper example now resolves the real physical `Orders_*` table name instead of using an incorrect generic table name.

## [0.7.0] - 2026-03-06

### Added
- **Agent Skills Workflow System**: Introduced 4 specialized skill files that provide expert-level guidance to AI agents during dashboard creation, inspired by Jeffrey Shaffer (Tableau Visionary Hall of Fame).
  - `calculation_builder.md` — Phase 1: Parameters, calculated fields, LOD expressions
  - `chart_builder.md` — Phase 2: Chart type selection, encodings, filter strategy
  - `dashboard_designer.md` — Phase 3: Layout design, filter panels, interaction actions
  - `formatting.md` — Phase 4: Number formats, color strategy, sorting, tooltips
- **Skills MCP Resources**: Skills are exposed via MCP protocol as `cwtwb://skills/index` and `cwtwb://skills/{skill_name}`, allowing AI agents to load domain expertise on demand.
- **Updated MCP Server Instructions**: Server instructions now prompt AI agents to read skills before each phase for professional-quality output.

### Changed
- **ROADMAP**: Updated `docs/ROADMAP.md` — marked completed P0 items (module refactor ✅, version sync ✅), added new Skills workflow section.
- **Package Build**: Added `artifacts` config in `pyproject.toml` to ensure `.md` skill files are distributed with the PyPI wheel.

## [0.6.0] - 2026-03-06

### Added
- **Runtime TWB Validator**: `save()` now automatically validates TWB XML structure before writing to disk. Fatal errors (missing `<workbook>`, `<datasources>`, `<table>`) raise `TWBValidationError` and block saving; non-fatal warnings are logged. Validation can be disabled via `save(path, validate=False)`.
- **`map_fields` Parameter**: New parameter for `configure_chart(mark_type="Map", ...)` allowing users to specify additional geographic LOD fields (e.g. `map_fields=["Country/Region", "City"]`).
- **TWBAssert DSL**: Chainable assertion API (`tests/twb_assert.py`) for structural TWB validation in tests, with 20+ assertion methods covering worksheets, encodings, filters, parameters, calculated fields, dashboards, and maps.
- **Shared Test Fixtures**: Added `tests/conftest.py` with `editor` and `editor_superstore` pytest fixtures.
- **Structure Test Suite**: 19 new tests in `tests/test_twb_structure.py` covering Bar, Line, Pie, Area, Map, KPI, Parameters, Calculated Fields, Dashboards, and Filters.
- **Project Roadmap**: Added `docs/ROADMAP.md` with P0–P3 priority issues and feature plans.

### Changed
- **Module Architecture**: Refactored `twb_editor.py` (2083→375 lines) into Mixin classes:
  - `charts.py` (ChartsMixin) — `configure_chart` and 9 chart helper methods
  - `dashboards.py` (DashboardsMixin) — `add_dashboard` and dashboard actions
  - `connections.py` (ConnectionsMixin) — MySQL and Tableau Server connections
  - `parameters.py` (ParametersMixin) — parameter management
  - `config.py` — shared constants and `_generate_uuid`
- **Version Management**: `__init__.py` now dynamically reads the version from `pyproject.toml` via `importlib.metadata` instead of hardcoding it.
- **API Exports**: `__init__.py` now exports `TWBEditor`, `FieldRegistry`, and `TWBValidationError`.
- **Worksheet XML Structure**: Improved `add_worksheet` to generate proper `<panes>/<pane>/<view>` hierarchy, `<style>` element, and `<simple-id>` placement per Tableau XSD schema.

### Fixed
- **Error Handling**: Replaced 6 instances of `except Exception: pass` with specific exception types (`KeyError`, `ValueError`) and proper `logging` output across `twb_editor.py`, `layout.py`.
- **Circular Import**: Extracted `REFERENCES_DIR` and path constants to `config.py`, eliminating circular imports between `twb_editor.py` and `server.py`.
- **Redundant Imports**: Removed 4 function-level `import` statements (`re`, `copy`, `dataclasses.replace`) by consolidating them at module level.

### Breaking Changes
- **Map Charts**: `configure_chart(mark_type="Map")` no longer automatically adds `Country/Region` as an LOD field. Users must now explicitly pass `map_fields=["Country/Region"]` if needed.

## [0.5.3] - 2026-03-05

### Fixed
- **Calculated Field Parsing**: Improved parameter replacement regex to safely handle both `[ParamName]` and `[Parameters].[ParamName]` formats, preventing double-prefixing and broken expressions.

## [0.5.2] - 2026-03-05

### Added
- **Business Profitability Overview Prompt**: Added `examples/prompts/overview_business_demo.md` to demonstrate creating an interactive what-if profitability dashboard with parameters and dashboard actions.

### Fixed
- **Packaging Issues**: Pinned `hatchling<1.27.0` to workaround a `twine` metadata validation error related to `license-files` and fixed Windows encoding issues during package build.

## [0.5.1] - 2026-03-04

### Changed
- **License**: Updated project license from MIT to AGPL-3.0-or-later.

## [0.5.0] - 2026-03-02

### Added
- **Zero-Config Blank Templates**: The SDK and MCP server now come with a built-in `empty_template.twb` and a minimal `Sample - Superstore - simple.xls` dataset.
- **Dynamic Connection Resolution**: When initializing `TWBEditor` without a `template_path`, it automatically resolves and rewrites the internal Excel connection to the runtime absolute path of the bundled sample dataset.
- **Always-Valid Workbooks**: `clear_worksheets()` now guarantees the creation of at least one default worksheet (`Sheet 1`), ensuring generated TWB files are completely valid and openable in Tableau Desktop immediately upon creation.

### Changed
- **MCP Tool `create_workbook`**: The `template_path` parameter is now optional. When omitted, it boots up the zero-config blank template.
- **XML Element Ordering Fix**: `add_worksheet` and `add_dashboard` now strictly enforce the Tableau XSD schema by smartly inserting XML nodes *before* `<windows>`, `<thumbnails>`, and `<external>` tags instead of appending them at the end.

## [0.4.0] - 2026-02-28

### Fixed
- **Dashboard Sizing Bug**: Added `sizing-mode="fixed"` to the dashboard `<size>` element. This ensures that custom dimensions (width/height) specified in `add_dashboard` are correctly enforced by Tableau Desktop.

### Added
- **New Showcase Prompt**: Added `examples/prompts/demo_auto_layout4_prompt.md` in English, demonstrating complex nested layouts with fixed headers and KPIs.
- **Enhanced Testing**: Added assertions to verify `sizing-mode` in `test_declarative_dashboards.py`.

## [0.3.0] - 2026-02-28

### Added

- **Agentic UX Tool: `generate_layout_json`**:
  - Introduced a dedicated MCP tool tailored for Language Models to handle complex dashboard layouts gracefully avoiding `EOF` (End of File) payload oversize crashes.
  - Automatically wraps standard nested `layout` dicts inside the payload with a human-readable `_ascii_layout_preview`, persisting an easy-to-review design draft to local disk.
  - Generates perfectly calculated XML `<zone>` absolute coordinates (in Tableau's 100,000 scale) for both relative weighting (`weight`) and exact sizes (`fixed_size`).
- `TWBEditor.add_dashboard()` intelligent parsing:
  - If given a file path, it now smartly unpacks the layout JSON, automatically extracting `"layout_schema"` and safely discarding extraneous metadata (like the ASCII diagram).
- **Prompt Strategies (`demo_simple.md`)**:
  - Updated the golden prompt strategy guide showing models how to seamlessly split reasoning logic: Step 1 (Tool: write layout to disk) -> Step 2 (Tool: pass file path to build dashboard).

## [0.2.0] - 2026-02-28

### Added

- **Database Connections**:
  - `TWBEditor.set_mysql_connection`: Configure TWB to load data from a Local MySQL database.
  - `TWBEditor.set_tableauserver_connection`: Configure TWB for a Tableau Server hosted datasource.
  - Automatically clears template-included dashboards, worksheets, metadata, and column aliases during config to prevent phantom "ghost" fields.
- **Dynamic Field Registration**:
  - The `field_registry` will now automatically infer the field type natively via naming heuristics when initializing `configure_chart` on strictly offline unknown schemas.
- **Declarative JSON Dashboard Layouts**:
  - `add_dashboard` now accepts a deeply nested dictionary (JSON-friendly) `layout` schema, allowing complex, FlexBox-like hierarchical layouts.
  - `add_dashboard` `layout` parameter also directly accepts a file path (string) to a `.json` file, easing the payload size for MCP LLM calls.
  - Generates perfectly calculated XML `<zone>` absolute coordinates (in Tableau's 100,000 scale) for both relative weighting (`weight`) and exact sizes (`fixed_size`).
  - Added `demo_declarative_layout.py` showcasing the JSON engine.
- **MCP Server Tools**:
  - Exposed `set_mysql_connection` and `set_tableauserver_connection` to the MCP Server.
  - Upgraded `add_dashboard` MCP tool to accept JSON-based dictionaries and JSON file paths for the `layout` schema.
- **Examples & Documentation**:
  - Reorganized the `examples/` directory into `scripts/` (for Python demos) and `prompts/` (for natural language MCP prompts).
  - Extracted test workflows into runnable demos (`demo_e2e_mcp_workflow.py` and `demo_connections.py`).

## [0.1.0] - 2026-02-27

### Added

- **Core library** (`cwtwb`):
  - `FieldRegistry`: Field name ↔ TWB internal reference mapping with expression parsing (SUM, AVG, COUNT, YEAR, etc.)
  - `TWBEditor`: lxml-based TWB XML editor supporting:
    - Template loading and field initialization
    - Calculated field management (add/remove)
    - Worksheet creation with configurable chart types (Bar, Line, Pie, Area, Circle, Text, Automatic)
    - Color, size, label, detail, and wedge-size encodings
    - Dashboard creation with layout-flow zone structure (vertical, horizontal, grid-2x2)
    - Valid TWB output compatible with Tableau Desktop

- **MCP Server** (`server.py`):
  - 8 atomic tools: `create_workbook`, `list_fields`, `add_calculated_field`, `remove_calculated_field`, `add_worksheet`, `configure_chart`, `add_dashboard`, `save_workbook`
  - FastMCP-based stdio transport

- **Dashboard layouts**:
  - Verified against Tableau Dashboard Layout Templates (c.2 (2) reference)
  - Dashboard windows use `<viewpoints>` + `<active>` structure (not `<cards>`)
  - Zone structure uses `layout-flow` with `param='vert'/'horz'`

- **Tests**:
  - `test_debug.py`: Step-by-step debug test generating intermediate TWB files
  - `test_e2e.py`: End-to-end integration test covering all MCP tools
  - `test_c2_replica.py`: Full replica of c.2 (2) dashboard layout with 8 worksheets

- **Package configuration**:
  - `pyproject.toml` with hatchling build backend
  - `cwtwb` CLI entry point
