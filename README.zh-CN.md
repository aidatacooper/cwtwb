# cwtwb

<p align="center">
  <img src="https://raw.githubusercontent.com/aidatacooper/cwtwb/main/docs/assets/readme/logo.png" alt="Datacooper logo" width="220" />
</p>

> 用 Python 或 MCP 客户端生成可在 Tableau Desktop 中继续编辑的工作簿。

<p align="center">
  <img src="https://raw.githubusercontent.com/aidatacooper/cwtwb/main/docs/assets/readme/hero.png" alt="cwtwb hero image" width="1200" />
</p>

[![PyPI Downloads](https://static.pepy.tech/personalized-badge/cwtwb?period=total&units=INTERNATIONAL_SYSTEM&left_color=BLACK&right_color=GREEN&left_text=downloads)](https://pepy.tech/projects/cwtwb)
[![Website](https://img.shields.io/badge/Website-datacooper.com-0A7CFF?style=flat-square)](https://datacooper.com)
[![Source](https://img.shields.io/badge/Source-GitHub-181717?style=flat-square)](https://github.com/aidatacooper/cwtwb)
[![License](https://img.shields.io/badge/License-AGPL--3.0-green?style=flat-square)](https://github.com/aidatacooper/cwtwb/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square)](https://www.python.org/)

[English](README.md) · [MCP 配置](#mcp-配置) · [中文指南](docs/guide.zh-CN.md) · [技术参考](docs/reference.zh-CN.md) · [54 份案例源码](https://github.com/aidatacooper/wow-tableau-problem-solving/tree/main/benchmarks/modernized/) · [更新日志](CHANGELOG.md)

**cwtwb** 将数据与图表配置写入原生 `.twb` 和 `.twbx` 文件，支持通过 Python、命令行或 MCP 客户端创建工作表、配置仪表板联动并校验保存结果。

## 从两行 CSV 生成工作簿

在空目录中使用 Python 3.12 虚拟环境。下面的示例使用预发布版，会写入 `orders.csv` 和 `orders.twb`。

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

在 Tableau Desktop 中打开 `orders.twb`。`Orders` 工作表应显示 两根条形，分别对应 **A = 6** 和 **B = 9**，悬停 A 时应看到 `Order: First`。工作簿按绝对路径引用 `orders.csv`，移动 CSV 后需要重新连接。

用同一环境中的命令行查看工作表并检查 XML 结构。

```bash
cwtwb inspect orders.twb --json
cwtwb validate orders.twb
```

本地 XSD 校验检查文件结构。云端语义校验可以检查公式。要确认提示和交互效果，还需在 Tableau 中实际操作。

## 0.29.0a5 能做什么

| 案例源码 | 实际效果 | 用法 |
| --- | --- | --- |
| [2024-W10](https://github.com/aidatacooper/wow-tableau-problem-solving/blob/main/benchmarks/modernized/cases/2024-W10/build_replication.py) 候诊分析 | 就诊记录与时间偏移表在查询时匹配，存储行数从 20,047 降到 9,221，仍返回全部 20,047 行。 | [Hyper 区间连接](docs/hyper-joins.md) |
| [2025-W01](https://github.com/aidatacooper/wow-tableau-problem-solving/blob/main/benchmarks/modernized/cases/2025-W01/build_replication.py) 年度趋势 | 面积图和折线图共用 4 条年初参考线，每条线只需设置一次。 | [共用日期参考线](docs/workbook-controls.md#shared-date-lines) |
| [2025-W40](https://github.com/aidatacooper/wow-tableau-problem-solving/blob/main/benchmarks/modernized/cases/2025-W40/build_replication.py) 客户散点图 | 框选 6 位客户后两条坐标轴一起缩放。清空选择仍保留范围，点击 `Reset Axis` 恢复。 | [参数控制坐标轴](docs/parameter-and-table-controls.md#set-the-visible-range-of-a-quantitative-axis) |
| [2025-W44](https://github.com/aidatacooper/wow-tableau-problem-solving/blob/main/benchmarks/modernized/cases/2025-W44/build_replication.py) 日本地图 | 用 `path` 指定 2,539 个点的连接顺序，在日本 47 个都道府县画出螺旋线。 | [地图路径顺序](docs/workbook-controls.md#ordered-map-paths) |

## 安装与版本选择

根据用途选择一行。普通安装在新环境中默认使用稳定版。运行上面的示例时，请指定预发布版。

```bash
python -m pip install cwtwb==0.28.0                # 稳定版
python -m pip install cwtwb==0.29.0a5             # 预发布版
python -m pip install "cwtwb[examples]==0.29.0a5" # 含 Hyper 示例依赖
python -m pip install "cwtwb[validate]==0.29.0a5" # 含 Tableau Cloud/Server 验证依赖
```

## MCP 配置

[uvx](https://docs.astral.sh/uv/guides/tools/) 使用独立环境。用 `pip` 升级 Python 包不会改变客户端启动的版本。请在 MCP 配置里指定版本。

| 版本 | stdio 启动命令 |
| --- | --- |
| 稳定版 | `uvx --from cwtwb==0.28.0 cwtwb mcp` |
| 预发布版 | `uvx --from cwtwb==0.29.0a5 cwtwb mcp` |

以下配置任选一种。要用稳定版，把 `0.29.0a5` 换成 `0.28.0`。如果已经配置了 `cwtwb`，更新原条目并重新连接。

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

## 案例与验证范围

- [54 份 WOW 案例源码](https://github.com/aidatacooper/wow-tableau-problem-solving/tree/main/benchmarks/modernized/)包含构建和验证脚本。复现时需自备符合校验值的授权数据。默认运行 50 题，另 4 题按[参考线对照说明](https://github.com/aidatacooper/wow-tableau-problem-solving/tree/main/benchmarks/modernized/history#native-constant-lines)单独运行。后 4 题改用原生参考线后，共减少 14 个辅助计算字段。
- [351 题历史复核记录](https://github.com/aidatacooper/wow-tableau-problem-solving/tree/main/benchmarks/modernized/history)包括 348 项常规本地检查和 3 项补充检查。其中 27 题在此前的浏览器抽样中，另有 4 题做了网页对照。其余记录仅说明本地检查结果。
- [早期 133 题专项复核](https://github.com/aidatacooper/wow-tableau-problem-solving/tree/main/benchmarks/wow-133)中，133 题通过本地检查，130 题通过 Desktop 与 Cloud 验收，另外 3 题因平台要求排除。各批次有重叠，题数不能相加。

## 继续阅读

[命令行](docs/reference.zh-CN.md#命令行) · [仪表板布局模板](docs/reference.zh-CN.md#布局模板) · [架构图](docs/reference.zh-CN.md#架构) · [验证方式](docs/reference.zh-CN.md#验证) · [常见问题](docs/reference.zh-CN.md#faq)

使用免费的[在线 Tableau 工作簿体检器](https://datacooper.com/zh-CN/tools/tableau-workbook-checker?utm_source=github&utm_medium=referral&utm_campaign=checker_validation_20261114)可检查单个 `.twb` 或 `.twbx`，上传内容仅在内存中处理且不读取数据行（详见[安全说明](https://datacooper.com/zh-CN/security)）。

更多示例可查看[客户订单脚本](examples/scripts/customer_orders.py)、[全图表演示](examples/scripts/demo_all_supported_charts.py)、[Hyper 演示](examples/scripts/demo_hyper_and_new_charts.py)、[工作簿控件指南](docs/workbook-controls.md)与[地图及网页嵌入指南](docs/map-and-web-authoring.md)。

<p align="center">
  <img src="https://raw.githubusercontent.com/aidatacooper/cwtwb/main/docs/assets/readme/output_compressed.gif" alt="cwtwb demo GIF" width="1200" />
</p>

## 致谢与协议

Agent 设计工作流与 `design_advisor` skill 参考了 Adam Mico 的 [adammico-lab Tableau workflow skills](https://github.com/adammico-lab/adammico-lab)，尤其是 Tableau Dashboard Blueprint 从设计规格出发的构建思路。cwtwb 将这些理念独立适配为可复现的 `.twb` 与 `.twbx` 编写方式，没有依赖、打包或复制 adammico-lab 的代码与 skill 内容，且与 Adam Mico、Salesforce、Tableau 均无隶属关系。

作者 Cooper Wenhua &lt;imgwho@gmail.com&gt;（`cwtwb` 中的 `cw` 来自 `Cooper Wenhua`），项目采用 [AGPL-3.0](LICENSE) 协议，官网见 [datacooper.com](https://datacooper.com)。

## Star History

[![Star History Chart](https://api.star-history.com/svg?repos=aidatacooper/cwtwb&type=Date)](https://star-history.com/#aidatacooper/cwtwb&Date)
