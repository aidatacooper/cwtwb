from cwtwb import TWBEditor, connections


def test_shared_filter_caption_resolves_to_its_source_column(monkeypatch):
    monkeypatch.setattr(connections, "_inspect_hyper_fields", lambda *_: [
        dict(name="region_key", datatype="string", ordinal=0, role="dimension",
             field_type="nominal", semantic_role=""),
    ])
    editor = TWBEditor("")
    editor.set_hyper_connection("test.hyper", field_overrides={"region_key": {"caption": "Region Name"}})
    editor.add_shared_filter("Region Name", all_members=True)
    dep = editor.root.find("./shared-views/shared-view/datasource-dependencies")
    col = dep.find("column")
    assert col.get("name") == "[region_key]"
    assert col.get("caption") == "Region Name"
    instance = dep.find("column-instance")
    assert instance.get("column") == col.get("name")
    assert instance.get("name") == "[none:region_key:nk]"
    assert editor.root.find(".//shared-view/filter/groupfilter").get("level") == instance.get("name")
