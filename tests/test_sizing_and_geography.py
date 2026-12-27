import pytest

from cwtwb import TWBEditor
from cwtwb.connections import _inspect_hyper_fields


def test_auto_size_roundtrip_and_invalid_mode():
    editor = TWBEditor("")
    editor.add_worksheet("Data")
    layout = {"type": "worksheet", "name": "Data"}
    editor.add_dashboard("Canvas", 541, 370, layout=layout)
    xpath = ".//dashboard[@name='Canvas']/size"
    assert editor.root.find(xpath).get("maxwidth") == "541"
    editor.add_dashboard("Canvas", 541, 370, layout={**layout, "sizing_mode": "automatic"})
    assert dict(editor.root.find(xpath).attrib) == {"sizing-mode": "automatic"}
    with pytest.raises(ValueError):
        editor.add_dashboard("Canvas", layout={**layout, "sizing_mode": "invalid"})
    assert dict(editor.root.find(xpath).attrib) == {"sizing-mode": "automatic"}


def test_geography_is_not_text(tmp_path):
    api = pytest.importorskip("tableauhyperapi")
    path = tmp_path / "boundary.hyper"
    with api.HyperProcess(api.Telemetry.DO_NOT_SEND_USAGE_DATA_TO_TABLEAU) as hp:
        with api.Connection(hp.endpoint, str(path), api.CreateMode.CREATE) as db:
            db.execute_command('CREATE SCHEMA "Extract"')
            db.execute_command('CREATE TABLE "Extract"."Extract" ("Area" GEOGRAPHY, "Name" TEXT)')
    geom, text = _inspect_hyper_fields(str(path), "Extract")
    assert (geom["datatype"], geom["role"], geom["field_type"]) == ("spatial", "measure", "nominal")
    assert text["datatype"] == "string"
