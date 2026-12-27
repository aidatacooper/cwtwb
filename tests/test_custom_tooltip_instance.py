"""A bare dimension should follow the tooltip shelf in its own pane."""
import pytest
from cwtwb import TWBEditor


@pytest.mark.parametrize("expression", ["Note", "ATTR(Note)", "[Note]"])
def test_dimension_tooltip_instance(tmp_path, expression):
    data = tmp_path / "tiny.csv"
    data.write_text("Item,Note,Units\nA,First,1\nB,Second,2\n", encoding="utf-8")
    editor = TWBEditor("")
    editor.set_csv_connection(str(data))
    editor.add_worksheet("Orders")
    editor.configure_chart("Orders", mark_type="Text", rows=["Item"],
                           label="SUM(Units)", tooltip=["Note"])
    editor.configure_custom_tooltip("Orders", [{"field": expression}])
    pane = editor.root.find(".//worksheet[@name='Orders']/table/panes/pane")
    bound = pane.find("encodings/tooltip").get("column")
    run = pane.find("customized-tooltip/formatted-text/run").text
    assert bound.endswith("[attr:Note:nk]")
    if expression == "[Note]":
        assert run.endswith("[none:Note:nk]>")
    else:
        assert run == f"<{bound}>"
