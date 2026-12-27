from cwtwb import TWBEditor, connections
import pytest


@pytest.mark.parametrize("with_roles,swap", [(False,False), (True, False), (True, True)])
def test_layered_coordinates_require_a_map_only_with_both_roles(monkeypatch, with_roles,swap):
    monkeypatch.setattr(connections, "_inspect_hyper_fields", lambda *_: [
        dict(name=n, datatype="real", ordinal=i, role="measure",
             field_type="quantitative", semantic_role=("[Geographical].[Longitude]" if i==0 else "[Geographical].[Latitude]") if with_roles else "")
        for i, n in enumerate(("east", "north"))
    ])
    e=TWBEditor("")
    e.set_hyper_connection("points.hyper")
    if with_roles:
        e.set_field_geographic_role("east", "latitude" if swap else "longitude")
        e.set_field_geographic_role("north", "longitude" if swap else "latitude")
    e.add_worksheet("Positions")
    e.configure_layered_chart("Positions", columns=["AVG(east)"], rows=["AVG(north)", "AVG(north)"],
        panes=[dict(axis="AVG(north)",mark_type="Line"),dict(axis="AVG(north)",mark_type="Circle")])
    ws=e.root.find(".//worksheet[@name='Positions']")
    assert len(ws.findall("table/view/mapsources/mapsource[@name='Tableau']"))==int(with_roles and not swap)
    assert len(e.root.findall("./mapsources/mapsource[@name='Tableau']"))==int(with_roles and not swap)
    if with_roles and not swap:
        e.configure_worksheet_style("Positions",map_style={"map_style":"dark"})
        e.configure_map_selection("Positions",tool="rectangle",lock_navigation=True)
        assert ws.find(".//format[@attr='map-style']").get("value")=="dark"
        assert e.root.find("./document-format-change-manifest/MapboxVectorStylesAndLayers") is not None
