# 提示字段、箱线图与地图明细

这些选项均可通过 Python 和同名 MCP 工具使用。下面的例子假设 `e` 已连接包含相应字段的数据源。字段名应替换为实际数据源中的名称。

## 箱线图保留每个标记的明细层级

当每个点代表一名球员时，球员编号放在明细，年龄放在连续轴。箱线图直接使用轴上的年龄值，保留球员编号作为唯一的明细字段。

```python
e.add_worksheet("Players")
e.configure_chart(
    "Players",
    "Circle",
    columns=["Team"],
    rows=["SUM(Age)"],
    detail="Player ID",
)
e.add_reference_line(
    "Players",
    axis_field="SUM(Age)",
    value_field="SUM(Age)",
    scope="per-cell",
    boxplot=True,
)
```

`boxplot=True` 使用标准须线。旧脚本可继续传入 `boxplot_whiskers="standard"`。要将须线延伸至最小值和最大值，传入 `boxplot_whiskers="minmax"`。指定须线类型会直接启用箱线图。常量参考线无法与箱线图合用。普通参考线的明细绑定规则保持原样。

## 提示字段跟随小计

```python
e.add_worksheet("Sales totals")
e.configure_chart(
    "Sales totals", "Text", rows=["Category", "Sub-Category"],
    label="SUM(Profit)", tooltip=["SUM(Sales)"],
)
e.configure_subtotals(
    "Sales totals", measure_fields=["Sales"],
    aggregation="Sum", subtotal_fields=["Category"],
)
e.configure_custom_tooltip(
    "Sales totals", [{"text": "Sales "}, {"field": "SUM(Sales)"}],
)
```

小计和提示可以交换调用顺序。SDK 会复用当前窗格中相同表达式的小计实例。显式传入 `AVG(Sales)` 仍然表示平均值。提示包含多个片段时，任一片段解析失败都会保留原提示、字段依赖及嵌入工作表的筛选设置。

## 让提示跟随地图图层

```python
e.add_worksheet("Locations")
e.configure_chart(
    "Locations", "Map", geographic_field="Point",
    map_layer_mode="native",
    map_layers=[
        {"name": "Coverage", "mark_type": "Multipolygon", "geometry": "Buffer"},
        {
            "name": "Sites", "mark_type": "Circle", "geometry": "Point",
            "detail": "Site ID", "geometry_as_detail": True,
            "tooltip": ["Name"],
        },
    ],
)
e.configure_custom_tooltip(
    "Locations",
    [{"text": "Site "}, {"field": "Name"}],
    layer_name="Sites",
    show_buttons=False,
)
```

给每层设置唯一名称。调整图层顺序后，用同一名称重建提示即可。独立数据源图层按其自身的字段解析。无法唯一定位图层或数据源时会报错。仍可使用 `pane_index` 选择窗格，两种方式只能选一种。省略时使用索引 0，原生分层地图的索引 0 通常是基础窗格。

`geometry_as_detail` 只用于原生地图层。它控制是否自动将显式空间字段放到明细上。

| 选项 | 同时指定业务 ID 时 | 没有显式明细或 map_fields 时 |
|---|---|---|
| 省略 | 仅业务 ID | 自动补充几何字段 |
| `True` | 几何字段和业务 ID 各一次 | 自动补充几何字段 |
| `False` | 仅业务 ID | 不自动补充几何字段 |

显式传入的明细会保留。使用 Tableau 自动地理编码的 `Geometry (generated)` 时，应通过 `map_fields` 提供地理层级。切换几何明细前请核对地图上标记的数目、范围和悬停值。

## 验证范围

专项回归覆盖两种小计调用顺序、错误回滚、横纵轴、标准与最小最大须线、图层调序及不同数据源的同名字段。测试使用合成数据。工作簿 XML 与 XSD 校验覆盖结构，地图缩放和原生四分位数仍需在具体的 Tableau 客户端中核对。

```sh
python -m pytest -q tests/test_tooltip_and_mark_controls.py tests/test_map_sources_selection_web.py
```
