# cwtwb

<p align="center">
  <img src="https://raw.githubusercontent.com/aidatacooper/cwtwb/main/docs/assets/readme/logo.png" alt="Datacooper logo" width="220" />
</p>

> Build editable Tableau workbooks with Python or an MCP client.

<p align="center">
  <img src="https://raw.githubusercontent.com/aidatacooper/cwtwb/main/docs/assets/readme/hero.png" alt="cwtwb hero image" width="1200" />
</p>

[![PyPI Downloads](https://static.pepy.tech/personalized-badge/cwtwb?period=total&units=INTERNATIONAL_SYSTEM&left_color=BLACK&right_color=GREEN&left_text=downloads)](https://pepy.tech/projects/cwtwb)
[![Website](https://img.shields.io/badge/Website-datacooper.com-0A7CFF?style=flat-square)](https://datacooper.com)
[![Source](https://img.shields.io/badge/Source-GitHub-181717?style=flat-square)](https://github.com/aidatacooper/cwtwb)
[![License](https://img.shields.io/badge/License-AGPL--3.0-green?style=flat-square)](https://github.com/aidatacooper/cwtwb/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square)](https://www.python.org/)

[中文](https://github.com/aidatacooper/cwtwb/blob/main/README.zh-CN.md) · [MCP setup](https://github.com/aidatacooper/cwtwb/blob/main/README.md#mcp-setup) · [Guide](https://github.com/aidatacooper/cwtwb/blob/main/docs/guide.md) · [Reference](https://github.com/aidatacooper/cwtwb/blob/main/docs/reference.md) · [54 examples](https://github.com/aidatacooper/wow-tableau-problem-solving/tree/main/benchmarks/modernized/) · [Changelog](https://github.com/aidatacooper/cwtwb/blob/main/CHANGELOG.md)

**cwtwb** turns data and chart specifications into native `.twb` and `.twbx` files. Author worksheets, connect dashboard actions, and validate saved workbooks with Python, the CLI, or an MCP client.

## Build a workbook from two CSV rows

Start in an empty folder with a Python 3.12 virtual environment. This example uses the preview release and writes `orders.csv` and `orders.twb`.

```bash
python -m pip install cwtwb==0.29.0a5
```

```python
from pathlib import Path
from cwtwb import TWBEditor

orders = Path("orders.csv").resolve()
orders.write_text("Item,Note,Units\nA,First,6\nB,Second,9\n", encoding="utf-8")

book = TWBEditor("")
book.set_csv_connection(str(orders))
book.clear_worksheets()
book.add_worksheet("Orders")
book.configure_chart(
    "Orders",
    mark_type="Bar",
    rows=["Item"],
    columns=["SUM(Units)"],
    tooltip=["Note"],
)
book.configure_custom_tooltip("Orders", [{"text": "Order: "}, {"field": "Note"}])
book.set_worksheet_caption("Orders", "Units by item")
book.save("orders.twb")
```

Open `orders.twb` in Tableau Desktop. The `Orders` sheet should show **A = 6** and **B = 9**. Hover over A to check for `Order: First`. The workbook uses the absolute path to `orders.csv`. Reconnect the CSV if you move it.

Inspect the sheet list and validate the XML from the same environment.

```bash
cwtwb inspect orders.twb --json
cwtwb validate orders.twb
```

Local XSD validation checks the file structure. Cloud semantic validation can check formulas. Test tooltips and interactions in Tableau.

## What you can build with 0.29.0a5

| Example source | Result | How it works |
| --- | --- | --- |
| [2024-W10](https://github.com/aidatacooper/wow-tableau-problem-solving/blob/main/benchmarks/modernized/cases/2024-W10/build_replication.py) Wait times | Joining visits to time offsets at query time cut stored rows from 20,047 to 9,221 while preserving all 20,047 output rows. | [Hyper range joins](https://github.com/aidatacooper/cwtwb/blob/main/docs/hyper-joins.md) |
| [2025-W01](https://github.com/aidatacooper/wow-tableau-problem-solving/blob/main/benchmarks/modernized/cases/2025-W01/build_replication.py) Annual trends | An area and a line layer share four year-start markers. Define each marker once for both layers. | [Shared date lines](https://github.com/aidatacooper/cwtwb/blob/main/docs/workbook-controls.md#shared-date-lines) |
| [2025-W40](https://github.com/aidatacooper/wow-tableau-problem-solving/blob/main/benchmarks/modernized/cases/2025-W40/build_replication.py) Customer scatterplot | Selecting six customers zooms both axes. Clearing the selection keeps the range until you click `Reset Axis`. | [Axis parameters](https://github.com/aidatacooper/cwtwb/blob/main/docs/parameter-and-table-controls.md#set-the-visible-range-of-a-quantitative-axis) |
| [2025-W44](https://github.com/aidatacooper/wow-tableau-problem-solving/blob/main/benchmarks/modernized/cases/2025-W44/build_replication.py) Map of Japan | A `path` field controls the drawing order of 2,539 points in spirals across 47 prefectures. | [Ordered map paths](https://github.com/aidatacooper/cwtwb/blob/main/docs/workbook-controls.md#ordered-map-paths) |

## Choose an installation

Pick one command. A fresh install defaults to the stable release. Pin the preview for the examples above.

```bash
python -m pip install cwtwb==0.28.0                # Stable
python -m pip install cwtwb==0.29.0a5             # Preview
python -m pip install "cwtwb[examples]==0.29.0a5" # Preview with Hyper dependencies
python -m pip install "cwtwb[validate]==0.29.0a5" # Preview with Cloud/Server validation
```

## MCP setup

[uvx](https://docs.astral.sh/uv/guides/tools/) runs tools in a separate environment. Upgrading the Python package with `pip` leaves the version launched by your MCP client unchanged. Pin it in the client configuration.

| Release | Command for stdio |
| --- | --- |
| Stable | `uvx --from cwtwb==0.28.0 cwtwb mcp` |
| Preview | `uvx --from cwtwb==0.29.0a5 cwtwb mcp` |

Choose your client below. For stable, replace `0.29.0a5` with `0.28.0`. If you already have a `cwtwb` entry, edit it and reconnect.

### Claude Code

```bash
claude mcp add --transport stdio cwtwb -- uvx --from cwtwb==0.29.0a5 cwtwb mcp
```

### Cursor · `.cursor/mcp.json`

```json
{
  "mcpServers": {
    "cwtwb": {
      "command": "uvx",
      "args": ["--from", "cwtwb==0.29.0a5", "cwtwb", "mcp"]
    }
  }
}
```

### VS Code · `.vscode/mcp.json`

```json
{
  "servers": {
    "cwtwb": {
      "type": "stdio",
      "command": "uvx",
      "args": ["--from", "cwtwb==0.29.0a5", "cwtwb", "mcp"]
    }
  }
}
```

## Examples and verification

- [54 Workout Wednesday examples](https://github.com/aidatacooper/wow-tableau-problem-solving/tree/main/benchmarks/modernized/) include builders and verifiers. Bring authorized inputs matching the recorded hashes. The replay script runs 50 by default. Run the [four reference line comparisons](https://github.com/aidatacooper/wow-tableau-problem-solving/tree/main/benchmarks/modernized/history#native-constant-lines) separately. Native lines removed 14 auxiliary calculations across those four workbooks.
- [351 historical checks](https://github.com/aidatacooper/wow-tableau-problem-solving/tree/main/benchmarks/modernized/history) include 348 standard local results and 3 supplemental checks. Of these cases, 27 appeared in the earlier browser sample and 4 others received browser comparisons. The remaining records document local checks only.
- In the [earlier 133-case review](https://github.com/aidatacooper/wow-tableau-problem-solving/tree/main/benchmarks/wow-133), all 133 passed local checks. Desktop and Cloud review accepted 130 and excluded 3 for platform requirements. These collections overlap.

## Learn more

[CLI](https://github.com/aidatacooper/cwtwb/blob/main/docs/reference.md#command-line) · [Dashboard Gallery](https://github.com/aidatacooper/cwtwb/blob/main/docs/reference.md#dashboard-gallery) · [Architecture](https://github.com/aidatacooper/cwtwb/blob/main/docs/reference.md#architecture) · [Validation](https://github.com/aidatacooper/cwtwb/blob/main/docs/reference.md#validation) · [FAQ](https://github.com/aidatacooper/cwtwb/blob/main/docs/reference.md#faq)

Check a single `.twb` or `.twbx` for free in the [Online Tableau Workbook Checker](https://datacooper.com/en/tools/tableau-workbook-checker?utm_source=github&utm_medium=referral&utm_campaign=checker_validation_20261114), which processes uploads in memory without reading data rows ([security details](https://datacooper.com/en/security)).

Explore the runnable [customer orders script](https://github.com/aidatacooper/cwtwb/blob/main/examples/scripts/customer_orders.py), [all-charts demo](https://github.com/aidatacooper/cwtwb/blob/main/examples/scripts/demo_all_supported_charts.py), [Hyper demo](https://github.com/aidatacooper/cwtwb/blob/main/examples/scripts/demo_hyper_and_new_charts.py), [workbook controls](https://github.com/aidatacooper/cwtwb/blob/main/docs/workbook-controls.md), and [map and web authoring](https://github.com/aidatacooper/cwtwb/blob/main/docs/map-and-web-authoring.md).

<p align="center">
  <img src="https://raw.githubusercontent.com/aidatacooper/cwtwb/main/docs/assets/readme/output_compressed.gif" alt="cwtwb demo GIF" width="1200" />
</p>

## Credits and license

The agent design workflow and `design_advisor` skill are informed by Adam Mico's [adammico-lab Tableau workflow skills](https://github.com/adammico-lab/adammico-lab), especially Tableau Dashboard Blueprint's build-from-a-design-spec approach. cwtwb independently adapts those ideas to reproducible `.twb` and `.twbx` authoring without depending on, bundling or copying adammico-lab code or skill content, and has no affiliation with Adam Mico, Salesforce, or Tableau.

Created by Cooper Wenhua &lt;imgwho@gmail.com&gt; (`cw` in `cwtwb` comes from `Cooper Wenhua`). Licensed under [AGPL-3.0](https://github.com/aidatacooper/cwtwb/blob/main/LICENSE). Visit [datacooper.com](https://datacooper.com).

## Star History

[![Star History Chart](https://api.star-history.com/svg?repos=aidatacooper/cwtwb&type=Date)](https://star-history.com/#aidatacooper/cwtwb&Date)
