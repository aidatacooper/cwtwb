"""Build a customer selector, proportional treemap and two-column order summary.

Run from a source checkout with cwtwb installed. Uses the default sample
workbook's fields. The independent W50 benchmark uses its own locked Hyper file.
"""

from pathlib import Path

from cwtwb import TWBEditor


def build():
    editor = TWBEditor("")
    customers = ["Aaron Bergman", "Sean Miller"]
    editor.add_parameter(
        "Choose customer",
        datatype="string",
        domain_type="list",
        allowed_values=customers,
        default_value=customers[-1],
    )
    editor.add_calculated_field(
        "Selected customer",
        "IF [Customer Name] = [Parameters].[Choose customer] THEN 'Yes' ELSE 'No' END",
        datatype="string",
        role="dimension",
    )
    filters = [{"column": "Selected customer", "values": ["Yes"]}]
    editor.add_worksheet("Breakdown")
    editor.configure_chart(
        "Breakdown",
        mark_type="Square",
        size="SUM(Sales)",
        color="SUM(Profit)",
        label="Sub-Category",
        filters=filters,
    )
    editor.add_worksheet("Orders")
    editor.configure_chart(
        "Orders",
        mark_type="Text",
        rows=["Order ID"],
        columns=["Measure Names"],
        measure_values=["SUM(Sales)", "SUM(Profit)"],
        filters=filters,
    )
    editor.set_measure_name_aliases(
        "Orders", {"SUM(Sales)": "Order sales", "SUM(Profit)": "Order profit"}
    )
    editor.add_dashboard(
        "Customer",
        800,
        600,
        layout={
            "type": "container",
            "direction": "vertical",
            "children": [
                {
                    "type": "paramctrl",
                    "parameter": "Choose customer",
                    "mode": "compact",
                    "weight": 10,
                },
                {
                    "type": "worksheet",
                    "name": "Breakdown",
                    "fit": "entire",
                    "weight": 45,
                },
                {"type": "worksheet", "name": "Orders", "fit": "width", "weight": 45},
            ],
        },
    )
    editor.set_active_dashboard("Customer")
    return editor


if __name__ == "__main__":
    build().save(Path("customer-orders.twb"))
