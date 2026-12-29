# cwtwb 技术参考

[返回首页](../README.zh-CN.md) · [中文指南](guide.zh-CN.md) · [English](reference.md)

[命令行](#命令行) · [仪表板布局](#仪表板布局) · [架构](#架构) · [验证](#验证) · [常见问题](#faq)

## 亮点

| 领域 | 能力 |
|---|---|
| Workbook authoring | 从模板或从零生成 `.twb` / `.twbx`，支持 hierarchy、set、富文本动态标题和参数占位符 |
| Chart building | 构建 bar、line、pie、map、KPI、dual-axis、layered 和有序多列表格等工作簿 |
| Table calculations | 编写 table calculation addressing、domain completion、subtotal 和嵌套 table calculation 依赖 |
| Dashboard actions | 通过 Python 或 MCP 添加 filter、highlight、URL、navigation、parameter、set action |
| Safety | 保存前验证结构、Tableau XSD（2026.1/2026.2）和 REST API 语义 |
| Cloud validation | REST API 语法/语义验证，上传到 Tableau Cloud/Server，并可截图 |
| Migration | 以明确步骤把现有 workbook 迁移到新数据源 |
| MCP support | 从 Claude、Cursor、VSCode 或其他 MCP 客户端驱动 workbook 工作流 |

## 命令行

同一个包也提供面向人工、脚本、CI 和 Agent 的命令行工作流，适合需要直接操作文件而不是 MCP 工具调用的场景。

```bash
cwtwb --help
cwtwb doctor
cwtwb status --json
cwtwb inspect workbook.twb --json
cwtwb validate workbook.twb
cwtwb analyze workbook.twb --json
cwtwb run examples/specs/basic_cli.yaml
```

常见写入命令默认要求显式输出路径：

```bash
cwtwb create --out output/base.twb
cwtwb chart add output/base.twb --worksheet "Sales by Category" --mark Bar --rows Category --columns "SUM(Sales)" --out output/chart.twb
cwtwb dashboard add output/chart.twb --name Overview --worksheets "Sales by Category" --out output/dashboard.twb
```

只有当你明确想覆盖输入工作簿时才使用 `--in-place`；只有在确认要替换已有输出文件时才使用 `--force`。

## TWB / TWBX / YAML / JSON 互转

统一入口根据文件后缀识别格式，不依赖 Gallery、模板或当前编辑器会话：

```bash
cwtwb convert input.twbx --out workbook.yaml
cwtwb convert workbook.yaml --out workbook.json
cwtwb convert workbook.json --out rebuilt.twbx
cwtwb convert input.twbx --out unpacked.twb
```

也可以使用 `cwtwb export input.twb --out workbook.yaml`，以及
`cwtwb run workbook.yaml --out rebuilt.twb`。旧自动化 YAML 保持原有执行方式。
覆盖已有输出需加 `--force`，不能覆盖输入文件。

Python 提供 `from cwtwb import convert_workbook`；MCP 提供无状态工具
`convert_workbook(input_path, output_path, force=False)`，不会改变当前编辑会话。

第一版使用带版本的 `cwtwb-native` **原生 XML 树格式**：`document.root` 中保存
`tag`、`attributes`、`text`、有序 `children` 和 `tail`，同时保留命名空间、注释、
处理指令、缩略图和未知节点。公式可编辑 `calculation` 节点的 `attributes.formula`，
布局可编辑 zone 属性；XML 属性值必须保持字符串。这是完整结构的可编辑表达，
**尚不是简化的业务语义模型，也不表示所有 Tableau 功能均已理解或任意编辑均安全**。
转换不经过编辑器清理，也不添加生成注释；不承诺 XML 声明、CDATA 写法、命名空间
前缀和 ZIP 元数据逐字节一致。未知节点会保留，不会解释或省略。

二进制资源放在 `<输出文件名>.assets/`，定义中记录相对路径和 SHA-256。
移动定义时请一起移动资源目录。转成独立 TWB 时，还会生成
`<输出文件名>.resources.json`，供下次打包时保留未直接引用的资源。
必要时自动重定位文件引用；远程数据库连接仍为远程连接。独立 TWB 的外部文件发现
目前覆盖 Hyper/CSV/Excel 连接和 bitmap 区域，不自动发现自定义扩展中的任意外部文件。
TWBX 则保留包内所有资源文件，包括未知扩展文件。

已知外部资源缺失时，文本导出明确警告，生成 TWBX 会报错。重复键、未知属性或版本、
资源缺失或哈希不符、不安全的包内路径、含多个 TWB 的包和带 DTD 的 XML 均明确拒绝。
主动修改资源后需更新记录的哈希。覆盖输出不会自动清理旧资源目录。

转换只检查 XML 语法和资源完整性，不代替公式与引用语义、Desktop 加载、渲染和交互
验证。请另行使用现有验证工具及 Tableau。原生定义不接受 `run --validate`，避免把转换
误认为已经完成这些验收。

## MCP 客户端稳定性

当 cwtwb 作为 MCP server 连接时，Agent 应该通过客户端暴露的 MCP 工具直接调用。不要运行 `mcp call cwtwb ...`、`mcp list-tools cwtwb`、`gh api .../mcp/...` 之类 shell 命令；这些命令不属于 cwtwb，在正常 Claude、Codex、Cursor 或 VSCode 环境里通常不可用。

如果 Agent 看不到 `create_workbook`、`add_worksheet`、`save_workbook` 等工具，应重启或重新连接 MCP 客户端，并检查 server 配置。清理 `uv` 缓存只会刷新安装包，不会修复客户端里过期的工具列表。

当 Agent 使用已有 `.twb` 作为视觉参考时，不要把 Tableau XML 里的 column-instance token 当作 chart 输入字段。`[sum:Sales:qk]`、`[none:Category:nk]`、`[mn:Order Date:ok]`、`[federated.xxx].[sum:Profit:qk]` 这类值是生成后的内部引用。应传入面向用户的表达式，例如 `Sales`、`SUM(Sales)`、`Category` 或 `MONTH(Order Date)`。

对 Agent 有用的资源：

```text
cwtwb://tool-surface
cwtwb://skills/index
cwtwb://skills/dashboard_designer
file://docs/tableau_all_functions.json
```

也提供了兼容别名，例如 `cwtwb://docs/manual-editing`。新 prompt 应优先使用 `cwtwb://tool-surface` 和 `cwtwb://skills/index`。

完整参考见 [中文指南](guide.zh-CN.md) 或 [英文指南](https://github.com/aidatacooper/cwtwb/blob/main/docs/guide.md)。

## 仪表板布局

自定义 dashboard layout 可以用 JSON 或 YAML 编写，两者使用同一套声明式 DSL。Agent 工作流中建议先生成 layout 文件，再把文件路径传给 `add_dashboard(layout=...)`。

```text
generate_layout_json("output/layout.json", layout_tree, ascii_preview)
generate_layout_yaml("output/layout.yaml", layout_tree, ascii_preview)
```

两种格式都支持同样的 wrapper：

- `layout_schema`：规范的 dashboard layout tree
- `_ascii_layout_preview`：可选的人类/Agent 审阅辅助信息

## 布局模板

Dashboard Gallery 提供七套布局模板。`recommend_gallery_templates` 根据你提供的分析目标、图表类型和数量给模板打分，列出推荐理由与扣分项。

```python
from cwtwb import DashboardRequirements, recommend_gallery_templates

recommendations = recommend_gallery_templates(
    DashboardRequirements(
        primary_intent="trend",
        has_temporal_data=True,
        kpi_count=2,
        chart_count=3,
        chart_types=("Line", "Bar"),
    )
)
```

先用 `list_worksheets` 查看准确的工作表名。调用 Python 的 `materialize_gallery_layout(...)` 或 MCP 工具 `generate_gallery_layout`，把工作表绑定到布局中，再将结果传给 `add_dashboard`。

## 计算字段检查

`add_calculated_field` 在写入 XML 前检查函数名。例如，遇到 `CHR(10)` 会建议改用 `CHAR(10)`。完整的公式语义需要在 Tableau 中验证。

如果新版 Tableau 增加了当前函数清单中缺失的函数，可用 `validate_formula=False` 跳过这一项检查。用 `audit_calculated_fields()` 可检查已有工作簿。修复操作默认使用 `dry_run=True` 预览更改。

## 架构

```text
                            Interfaces
  ┌───────────────────────────────────────────────────────────────┐
  │  ┌──────────────────────────┐  ┌───────────────────────────┐  │
  │  │        MCP Server        │  │      Python Library       │  │
  │  │  tools_workbook          │  │  from cwtwb.twb_editor    │  │
  │  │  tools_validate          │  │  import TWBEditor         │  │
  │  │                          │  │                           │  │
  │  │                          │  │  editor.add_...()         │  │
  │  │                          │  │  editor.configure_...()   │  │
  │  │                          │  │  editor.validate_schema() │  │
  │  │  (Claude / Cursor /      │  │  editor.save(...)         │  │
  │  │   VSCode / Claude Code)  │  │                           │  │
  │  └─────────────┬────────────┘  └──────────────┬────────────┘  │
  │                └──────────────┬────────────────┘               │
  └─────────────────────────────  ┼  ─────────────────────────────┘
                                  ▼
  ┌───────────────────────────────────────────────────────────────┐
  │                          TWBEditor                            │
  │       ParametersMixin  ·  ConnectionsMixin                    │
  │       ChartsMixin      ·  DashboardsMixin                     │
  │       validate_schema()  ·  save()                            │
  └──────────┬──────────────────┬──────────────────┬─────────────┘
             ▼                  ▼                  ▼
  ┌──────────────────┐  ┌──────────────┐  ┌──────────────────────┐
  │  Chart Builders  │  │  Dashboard   │  │  Analysis &          │
  │                  │  │  System      │  │  Migration           │
  │  Basic  DualAxis │  │              │  │                      │
  │  Pie    Text     │  │  layouts     │  │  migration.py        │
  │  Map    Recipes  │  │  actions     │  │  twb_analyzer.py     │
  │                  │  │  dependencies│  │  capability_registry │
  └────────┬─────────┘  └──────┬───────┘  └──────────┬───────────┘
           └───────────────────┼──────────────────────┘
                               ▼
  ┌───────────────────────────────────────────────────────────────┐
  │                    Packaged References                        │
  │    empty_template.twb  ·  Superstore XLS/Hyper                │
  │    tableau_all_functions.json  ·  dataset profiles            │
  │    vendored Tableau TWB XSD schemas (2026.1 / 2026.2)         │
  └───────────────────────────────┬───────────────────────────────┘
                                  ▼
  ┌───────────────────────────────────────────────────────────────┐
  │                     XML Engine  (lxml)                        │
  │    template.twb/.twbx  →  patch  →  validate  →  save        │
  └───────────────────────────────┬───────────────────────────────┘
                                  ▼
                      output.twb  /  output.twbx
                                  ▼
  ┌───────────────────────────────────────────────────────────────┐
  │               Cloud Validation (optional)                    │
  │    validate_workbook_api → REST API semantic validation      │
  │    upload_workbook       → Tableau Cloud/Server publish      │
  │    screenshot_workbook   → capture view for visual check     │
  └───────────────────────────────────────────────────────────────┘
```

Mermaid 视图：

```mermaid
flowchart TD
    subgraph Interfaces
        MCP["MCP Server<br/>tools_workbook<br/>tools_validate"]
        PY["Python Library<br/>TWBEditor API"]
    end

    subgraph Editor["Core Editor"]
        TWB["TWBEditor<br/>parameters · connections<br/>charts · dashboards<br/>validate_schema · save"]
    end

    subgraph Builders["Workbook Systems"]
        CHARTS["Chart Builders<br/>basic · dual-axis<br/>pie · text · map · recipes"]
        DASH["Dashboard System<br/>layouts · actions<br/>dependencies"]
        ANALYSIS["Analysis & Migration<br/>migration.py<br/>twb_analyzer.py<br/>capability_registry"]
    end

    subgraph References["Packaged References"]
        REFS["empty_template.twb<br/>Superstore XLS/Hyper<br/>Tableau functions<br/>TWB XSD schemas"]
    end

    subgraph Engine["XML Engine"]
        XML["lxml patch pipeline<br/>template.twb/.twbx → patch → validate → save"]
    end

    subgraph Outputs
        OUT["output.twb / output.twbx"]
        CLOUD["Cloud Validation<br/>REST semantic validation<br/>upload · screenshot"]
    end

    MCP --> TWB
    PY --> TWB
    TWB --> CHARTS
    TWB --> DASH
    TWB --> ANALYSIS
    CHARTS --> XML
    DASH --> XML
    ANALYSIS --> XML
    REFS --> TWB
    REFS --> XML
    XML --> OUT
    OUT --> CLOUD
```

Reference 层随库一起打包，因此 Agent 和脚本可以从已知可用的 workbook 资产开始，解析 Tableau 计算语法，运行 Hyper 示例，并在不依赖源码仓库的情况下使用本地 XSD schema 验证。

## Agent 架构

cwtwb 面向工具调用型 Agent，而不只是直接 Python 调用。MCP server 提供小而有状态的 workbook 编辑界面；skill resources 在每组工具调用前提供阶段化 Tableau 指导。

```text
Human or agent prompt
        |
        v
MCP server instructions
        |
        v
Skill resources
calculation_builder -> chart_builder -> dashboard_designer -> formatting -> validation
        |
        v
Workbook tools
create/open -> list_fields -> add/configure -> layout -> save -> validate/upload
        |
        v
TWB/TWBX artifact + validation evidence
```

Prompt 说明要构建什么；Skills 说明如何高质量构建；工具调用让 workbook 变更可检查、可复现。

## 能力边界

cwtwb 刻意保持较小的公开能力面：

| Level | Meaning |
|---|---|
| Core | 稳定基础能力，适合 SDK 文档、示例和 MCP 工作流 |
| Advanced | 支持但更复杂的组合能力和交互模式 |
| Recipe | 通过 `configure_chart_recipe` 暴露的展示型模式，而不是每种图一个工具 |

当 Agent 需要判断某个图表或 workbook 功能是否属于稳定能力面时，使用 `list_capabilities` 或 `describe_capability`。

## 设计决策

- MCP server 使用有状态 session：打开或创建 workbook，通过显式工具修改，然后调用 `save_workbook`。
- Skills 是阶段化操作指南，不是泛泛的 prompt stuffing。
- `save_workbook`、`validate_workbook`、`validate_workbook_api`、`upload_workbook` 职责分离，避免 Agent 混淆写入、本地检查、语义验证和发布。
- capability registry 让产品边界保持明确，避免 showcase 示例变成意外的 API 承诺。

## 验证

cwtwb 提供四层 workbook 验证：

| Level | Description | Requires |
|---|---|---|
| **1. Local XSD** | 使用官方 Tableau TWB XSD schema 验证，支持 2026.1/2026.2 | 无（内置） |
| **2. REST API Syntactic** | 通过 Tableau Cloud REST API 验证 XML 语法 | Tableau 凭据 + Tableau Cloud 2026.2+ |
| **3. REST API Semantic** | 不发布 workbook 的完整语义验证，是 `.twb` 默认云端检查方式 | Tableau 凭据 + Tableau Cloud 2026.2+ |
| **4. Upload + Screenshot** | 发布到 Tableau Cloud/Server 并截图 | Tableau 凭据 + `python -m pip install "cwtwb[validate]==0.29.0a5"` |

```python
# Level 1 — Local XSD (in-memory, no save required)
result = editor.validate_schema()
print(result.to_text())

# Level 3 — REST API semantic validation
from cwtwb.validate.uploader import TableauUploader
uploader = TableauUploader(env_path="project/.env")
result = uploader.validate("output.twb", validation_level="semantic")

# Save with local XSD validation; REST API semantic validation also runs when .env is configured
editor.save("output.twb")
```

```bash
# MCP tools
validate_workbook(file_path="output.twb")
validate_workbook_api(twb_path="output.twb", validation_level="semantic")
validate_workbook_api(twb_path="output.twb", env_path="project/.env")
upload_workbook(twb_path="output.twb")
screenshot_workbook(workbook_id="...", view_name="Sheet 1")
```

## FAQ

### `.twb` 和 `.twbx` 有什么区别？

`.twb` 是 workbook XML。`.twbx` 是打包版本，会把 workbook 和 extract、图片等资源一起打包。

### `validate_workbook` 会保存文件吗？

不会。`validate_workbook()` 只验证当前内存中的 workbook 或已有 `.twb` / `.twbx` 文件。真正写文件的是 `save_workbook()`。

### `save()` 会做什么验证？

`save()` 在替换最终输出文件前自动运行本地 XSD 验证。对于 `.twb` 输出，如果已配置 Tableau 凭据且服务器支持，也会运行 REST API 语义验证。需要直接请求云端语义验证时，使用 `validate_workbook_api(..., validation_level="semantic")`。

### `upload_workbook` 用来做什么？

`upload_workbook` 会把 `.twb` 或 `.twbx` 发布到 Tableau Cloud/Server。只有当你明确需要发布/可打开性证据、截图所需 workbook ID，或 `.twbx` 包验证时才使用它。默认 `.twb` 云端语义检查建议优先使用 `validate_workbook_api`，因为它不会发布或存储 workbook。

### 如何设置 Tableau Cloud/Server 验证？

1. 安装：`python -m pip install "cwtwb[validate]==0.29.0a5"`
2. 复制 `.env.example` 为 `.env`
3. 填写 Tableau Cloud/Server PAT 凭据
4. 调用 `save_workbook` 写出 `.twb` 或 `.twbx`
5. 调用 `validate_workbook_api` 做默认 REST API 语义验证；只有需要发布/截图/`.twbx` 验证时才调用 `upload_workbook`

凭据查找顺序为：显式 `env_path`、环境变量、`TABLEAU_ENV_FILE`、workbook 同目录 `.env`、当前工作目录 `.env`、cwtwb 项目 `.env`、用户 home `.env`。一次性 MCP 调用建议传 `env_path`，不要为了切换凭据修改 MCP server 配置并重启。

### 如何选择 MCP 启动环境？

使用 `uvx --from cwtwb==0.29.0a5 cwtwb mcp` 可固定预发布版。需要稳定版时，将版本换成 `0.28.0`。要使用当前 Python 环境中的安装包，运行 `python -m cwtwb.mcp_server`。在客户端调用 `get_mcp_status` 可以核对实际运行的版本。

通过 `uvx` 启动时，如需云端验证，请把 `--from` 后的包名改为 `"cwtwb[validate]==0.29.0a5"`，然后重新连接客户端。

### 完整指南在哪里？

见 [中文指南](guide.zh-CN.md) 或 [英文在线指南](https://github.com/aidatacooper/cwtwb/blob/main/docs/guide.md)。

## 原生地图图层的形状编码

在同一张地图上，可用不同符号区分类别。内置符号可以与本地 PNG 混用。
下面的例子假定工作表 `Places` 已创建，并有国家和分类两个维度。

```python
editor.set_shape_palette("Category", {
    "A": ":filled/asterisk", "B": ":filled/times", "C": ":filled/circle",
})
editor.configure_chart(
    "Places", "Map", geographic_field="Country/Region", map_layer_mode="native",
    map_layers=[{"mark_type": "Shape", "detail": "Country/Region", "shape": "Category"}],
)
```

## 合并 Excel 工作表

使用 `editor.set_excel_connection("sales.xlsx", union_sheets=["2024", "2025"])`
将同一份文件内至少两张不同的工作表按行合并。各表的列名和顺序须一致。
Tableau 执行原生 UNION ALL，保留来源工作表和表名。MCP 工具和 Excel 运行配置也支持该选项。
