"""All-sheet filters need the same type and expression as their shelf pills."""
import pytest
from cwtwb import TWBEditor, connections


def source(monkeypatch):
    monkeypatch.setattr(connections, "_inspect_hyper_fields", lambda *_: [
        dict(name="happened", datatype="date", ordinal=0, role="dimension",
             field_type="ordinal", semantic_role=""),
        dict(name="batch", datatype="integer", ordinal=1, role="measure",
             field_type="quantitative", semantic_role=""),
    ])
    e = TWBEditor("")
    e.set_hyper_connection("synthetic.hyper", field_overrides={
        "batch": {"caption": "Batch number", "role": "dimension", "field_type": "ordinal"}})
    return e


def test_discrete_month_members(monkeypatch):
    e = source(monkeypatch)
    e.add_shared_filter("MY(happened)", ["202412", "202501"])
    view = e.root.find(".//shared-view")
    assert view.find(".//column").get("datatype") == "date"
    ci = view.find(".//column-instance")
    assert (ci.get("name"), ci.get("derivation"), ci.get("type")) == ("[my:happened:ok]", "MY", "ordinal")
    assert [g.get("member") for g in view.findall("filter/groupfilter/groupfilter")] == ["202412", "202501"]


def test_ordinal_integer_member(monkeypatch):
    e = source(monkeypatch)
    e.add_shared_filter("Batch number", ["-4"])
    view = e.root.find(".//shared-view")
    assert view.find(".//column").get("datatype") == "integer"
    assert view.find(".//column-instance").get("name") == "[none:batch:ok]"
    assert view.find("filter/groupfilter").get("member") == "-4"


def test_calculated_month_and_sheet(monkeypatch):
    e = source(monkeypatch)
    e.add_calculated_field("Start", "DATE([happened])", datatype="date", role="dimension")
    e.add_shared_filter("MY(Start)", ["202009"])
    view = e.root.find(".//shared-view")
    col = view.find("datasource-dependencies/column")
    assert col.get("caption") == "Start"
    assert col.get("datatype") == "date"
    assert col.find("calculation").get("formula") == "DATE([happened])"
    assert view.find("filter/groupfilter").get("member") == "202009"
    assert view.find("filter/groupfilter").get("level") == view.find(".//column-instance").get("name")


@pytest.mark.parametrize("field,member", [("MY(happened)", "202400"), ("MY(happened)", "202413"),
                                         ("MY(happened)", "20249"), ("batch", "4.5")])
def test_bad_calendar_or_integer_member_is_atomic(monkeypatch, field, member):
    e = source(monkeypatch)
    with pytest.raises(ValueError):
        e.add_shared_filter(field, [member])
    assert e.root.find("./shared-views/shared-view") is None
