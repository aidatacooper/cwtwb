# Dynamic parameters and table controls

The Python methods below have matching workbook MCP tools. A declarative build can use the same options through `cwtwb run workflow.json`. The examples assume an editor named `e` with the indicated columns in its active datasource.

## Refresh the choices and opening value

Use an existing source column for the list of choices and a single-valued calculation for the opening value. Define these fields before creating the parameter. Create the worksheets next so their parameter dependencies include the complete definitions.

```python
e.add_calculated_field(
    "Last sales date", "{ FIXED : MAX([Order Date]) }",
    datatype="date", role="dimension", field_type="ordinal",
)
e.add_parameter(
    "As of", datatype="date", default_value="#2025-01-01#",
    domain_type="list", source_field="Order Date",
    default_value_field="Last sales date",
)
```

- `source_field` refreshes a list or a numeric or date range from the active datasource. For a range, change `domain_type` to `"range"`. Leave static members, member aliases, minimum, maximum, granularity and calendar increments unset.
- `default_value_field` can also be used independently with an unrestricted, static list or static range parameter. Use a field that returns one value for the entire datasource. The SDK checks the registered datatype. Tableau evaluates the calculation and the values when the workbook opens.
- Both fields must match the parameter datatype. Supply column names, including calculated column names. Cross-datasource references, sets and table calculations are unsupported.
- `default_value` is the saved current value. Set it to a valid member and keep the source available to the Tableau user. A live list stores a qualified `source-field` reference and no fixed member list.

## Order discrete members and position totals

```python
e.add_worksheet("Revenue")
e.configure_chart(
    "Revenue", "Text", rows=["Category"], columns=["Region"], label="SUM(Sales)",
)
e.set_manual_sort("Revenue", "Region", ["West", "East", "Central", "South"])
e.configure_worksheet_style("Revenue", show_row_totals=True, show_column_totals=True)
e.set_total_position("Revenue", rows="top", columns="left")
```

Use a nonempty list of unique values of the field's type. A literal string, an empty string and `None` are distinct members. Use ISO strings for exact dates. Date parts such as `YEAR(Order Date)` take integer members. The optional `direction` defaults to `"ASC"` and also accepts `"DESC"`.

Configure the chart first. `set_manual_sort` and `set_computed_sort` replace the previous sort for the same dimension and preserve other dimensions' sorts. The SDK records native member buckets with the worksheet field's actual instance.

`set_total_position` controls placement independently of visibility. Use `rows="top"` or `"bottom"` and `columns="left"` or `"right"`. Omit either axis to preserve its setting.

## Keep weeks on a continuous date axis

```python
e.set_date_options(start_of_week="monday")
e.add_worksheet("Trend")
e.configure_chart("Trend", "Line", columns=["WEEKTRUNC(Order Date)"], rows=["SUM(Sales)"])
```

`WEEKTRUNC` emits a continuous week-start date (`Week-Trunc`, `twk`) across year boundaries. `WEEK` returns the week number. `DISCRETE(WEEKTRUNC(Order Date))` creates a discrete week-start date. The datasource's week origin determines the start day.

## Initialize dashboard filter actions

Create the dashboard and its filter action with explicit target fields first. Choose one of the following initial states. Later actions can replace the initial selection.

```python
# Include every member, including missing regions.
e.initialize_dashboard_filter_action("Report", "Choose region", mode="all")

# Select no members.
e.initialize_dashboard_filter_action("Report", "Choose region", mode="empty")

# Include West, database NULL, and empty text.
e.initialize_dashboard_filter_action(
    "Report", "Choose region", {"Region": ["West", None, ""]},
)
```

The default mode is `"members"`. Supply a nonempty list for each explicit target field. In JSON, use `null` for NULL. The string `"%null%"` remains literal text. The modes `"empty"` and `"all"` infer fields from the action. Omit the members argument in these modes. Multi-field actions use the target link's field order.

## Declarative build

Place calculated fields required by parameters in `parameter_fields`. Ordinary `calculated_fields` may depend on parameters and run later. The following example uses the default sample template.

```json
{
  "output": "sales.twb",
  "parameter_fields": [{
    "name": "Last sales date",
    "formula": "{ FIXED : MAX([Order Date]) }",
    "datatype": "date", "role": "dimension", "field_type": "ordinal"
  }],
  "parameters": [{
    "name": "As of", "datatype": "date", "domain_type": "list",
    "default_value": "#2025-01-01#", "source_field": "Order Date",
    "default_value_field": "Last sales date"
  }],
  "worksheets": [
    {
      "name": "Choose", "mark": "Bar",
      "rows": ["Region"], "columns": ["SUM(Sales)"],
      "manual_sorts": [{"field": "Region", "members": ["West", "East", "Central", "South"]}],
      "style": {"show_row_totals": true}, "total_position": {"rows": "top"}
    },
    {
      "name": "Trend", "mark": "Line",
      "columns": ["WEEKTRUNC(Order Date)"], "rows": ["Region", "SUM(Sales)"]
    }
  ],
  "dashboard": {
    "name": "Report", "worksheets": ["Choose", "Trend"],
    "actions": [{
      "action_type": "filter", "source_sheet": "Choose", "target_sheet": "Trend",
      "caption": "Choose region", "fields": ["Region"]
    }],
    "filter_action_initializations": [{"action_name": "Choose region", "mode": "all"}]
  }
}
```

## Verification

Run `python -m pytest tests/test_parameter_and_table_controls.py` for synthetic builds and saved-workbook schema checks. Runtime checks require Tableau. Reopen a workbook after adding a later source date and verify the choices and selected date. Review a week spanning New Year, check total placement, and test selecting and clearing a region against rows with and without region values.

## Set the visible range of a quantitative axis

Use a parameter action to change the bounds when a user selects a mark.
The bounds can also come from parameter controls. Specify a finite, ordered
fixed range as a fallback and supply one or both parameter names.

```python
e.add_parameter("Lower limit", "real", "0")
e.add_parameter("Upper limit", "real", "100")
e.add_worksheet("Detail")
e.configure_chart("Detail", columns=["SUM(Sales)"], rows=["SUM(Profit)"])
e.configure_worksheet_style("Detail", axis_style={"encodings": [{
    "field": "SUM(Sales)", "scope": "cols", "range_type": "fixed",
    "min": 0, "max": 100,
    "min_parameter": "Lower limit", "max_parameter": "Upper limit",
}]})
```

Use `rows` for a vertical axis. Numeric parameters can be integers or reals.
Reassigning the same endpoint replaces its binding. Axis titles can use a
separate parameter. The worksheet styling command and MCP tool accept the
same dictionary.
