"""Regression checks for the customer selector and both native views."""

from pathlib import Path
from runpy import run_path

from cwtwb.validator import load_workbook_root, validate_against_schema


def test_customer_orders_example(tmp_path):
    script = Path(__file__).resolve().parents[1] / "examples/scripts/customer_orders.py"
    editor = run_path(str(script))["build"]()
    path = tmp_path / "orders.twb"
    editor.save(path)
    root = load_workbook_root(path)
    validation = validate_against_schema(root)
    assert validation.schema_available and not validation.errors
    control = root.find('.//zone[@type-v2="paramctrl"]')
    assert control.get("mode") == "compact"
    assert control.get("h") == "10000"
    for sheet in ("Breakdown", "Orders"):
        table = root.find(f"./worksheets/worksheet[@name='{sheet}']/table")
        assert table.find("view/filter") is not None
        assert any(
            control.get("param") in calc.get("formula", "")
            for calc in table.iter("calculation")
        )
    breakdown = root.find("./worksheets/worksheet[@name='Breakdown']/table")
    assert breakdown.find(".//mark").get("class") == "Square"
    assert "sum:Sales" in breakdown.find(".//encodings/size").get("column")
    assert "sum:Profit" in breakdown.find(".//encodings/color").get("column")
    assert "Measure Names" in table.findtext("cols")
    captions = {
        a.get("value")
        for a in root.findall(".//column[@name='[:Measure Names]']/aliases/alias")
    }
    assert {"Order sales", "Order profit"} <= captions
