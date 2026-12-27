from cwtwb import TWBEditor, connections
from cwtwb.field_registry import FieldRegistry


def test_numeric_dimension_binding_is_consistent_by_physical_name_and_caption(monkeypatch):
    monkeypatch.setattr(connections, "_inspect_hyper_fields", lambda *_: [
        dict(name="period_id", datatype="integer", ordinal=0, role="measure",
             field_type="quantitative", semantic_role=""),
    ])
    editor = TWBEditor("")
    editor.set_hyper_connection("test.hyper", field_overrides={
        "period_id": {"caption": "Period", "role": "dimension", "field_type": "ordinal"}
    })
    for sheet, key in [("Label", "Period"), ("Physical", "period_id")]:
        assert editor.field_registry.get(key).role == 'dimension', key
        editor.add_worksheet(sheet)
        editor.configure_chart(sheet, mark_type="Text", rows=[key])
        rows = editor.root.findtext(f".//worksheet[@name='{sheet}']/table/rows")
        assert "[none:period_id:ok]" in rows
        assert "[sum:period_id:qk]" not in rows
    assert editor.field_registry.get("Period") is editor.field_registry.get("period_id")


def test_existing_unrelated_caption_keeps_its_original_meaning():
    registry = FieldRegistry("synthetic")
    registry.register("Balance", "[amount]", "integer", "measure", "quantitative")
    registry.register("Bucket", "[Balance]", "string", "dimension", "nominal")
    assert registry.get("Balance").local_name == "[amount]"
    assert registry.get("Bucket").local_name == "[Balance]"
