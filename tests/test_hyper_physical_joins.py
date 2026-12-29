"""A real Hyper row oracle plus physical join, metadata and API contracts."""

from datetime import date, timedelta
from zipfile import ZipFile

import pytest
from lxml import etree

from cwtwb import TWBEditor
from cwtwb.capability_registry import get_capability
from cwtwb.commands.run_spec import _apply_connection
from cwtwb.mcp import tools_workbook
from cwtwb.validator import validate_against_schema

RANGE = [
    {"left": "team", "op": "=", "right": "team"},
    {"left": "hire", "op": "<=", "right": "day"},
    {"left": "term", "op": ">=", "right": "day", "left_if_null": "today"},
]


@pytest.fixture(scope="module")
def fixture_path(tmp_path_factory):
    h = pytest.importorskip("tableauhyperapi")
    path = tmp_path_factory.mktemp("join") / "roster.hyper"
    first = date(2020, 1, 1)
    staff = h.TableName("Extract", "Staff")
    calendar = h.TableName("Extract", "Calendar")
    with (
        h.HyperProcess(
            h.Telemetry.DO_NOT_SEND_USAGE_DATA_TO_TABLEAU, parameters={"log_config": ""}
        ) as process,
        h.Connection(
            process.endpoint, str(path), h.CreateMode.CREATE_AND_REPLACE
        ) as db,
    ):
        db.catalog.create_schema("Extract")
        column = h.TableDefinition.Column
        db.catalog.create_table(
            h.TableDefinition(
                staff,
                [
                    column("id", h.SqlType.int()),
                    column("team", h.SqlType.text()),
                    column("hire", h.SqlType.date()),
                    column("term", h.SqlType.date()),
                ],
            )
        )
        db.catalog.create_table(
            h.TableDefinition(
                calendar,
                [
                    column("team", h.SqlType.text()),
                    column("day", h.SqlType.date()),
                    column("weight", h.SqlType.double()),
                ],
            )
        )
        with h.Inserter(db, staff) as data:
            data.add_rows(
                [
                    (1, "A", first, first + timedelta(days=1)),
                    (2, "A", first + timedelta(days=1), None),
                    (3, "C", first, None),
                ]
            )
            data.execute()
        with h.Inserter(db, calendar) as data:
            data.add_rows(
                [("A", first + timedelta(days=i), float(i + 1)) for i in range(3)]
                + [("B", first, 50.0), ("A", date(9999, 1, 1), 99.0)]
            )
            data.execute()
        # Independent row oracle. Include both boundaries, exclude a future
        # calendar value and preserve an unmatched row only in the left join.
        for join, expected in [
            ("INNER", [[1, 1.0], [1, 2.0], [2, 2.0], [2, 3.0]]),
            ("LEFT", [[1, 1.0], [1, 2.0], [2, 2.0], [2, 3.0], [3, None]]),
        ]:
            values = db.execute_list_query(f"""
                SELECT s."id", c."weight" FROM {staff} s {join} JOIN {calendar} c
                ON s."team" = c."team" AND s."hire" <= c."day"
                AND COALESCE(s."term", CURRENT_DATE) >= c."day"
                ORDER BY 1,2""")
            assert values == expected
    return path


def assert_range(root, kind):
    source = root.find("datasources/datasource")
    direct = source.find("connection/relation")
    graph = source.find("object-graph")
    assert len(graph.findall("objects/object")) == 1
    assert not graph.findall("relationships/relationship")
    mirror = graph.find("objects/object/properties/relation")
    assert etree.tostring(direct, with_tail=False) == etree.tostring(
        mirror, with_tail=False
    )
    assert direct.attrib == {"type": "join", "join": kind}
    assert direct.xpath("relation/@table") == [
        "[Extract].[Staff]",
        "[Extract].[Calendar]",
    ]
    name = source.find("connection/named-connections/named-connection").get("name")
    assert direct.xpath("relation/@connection") == [name, name]
    clause = direct.find("clause[@type='join']/expression[@op='AND']")
    predicates = [(term.get("op"), term.xpath("expression/@op")) for term in clause]
    assert predicates == [
        ("=", ["[Staff].[team]", "[Calendar].[team]"]),
        ("<=", ["[Staff].[hire]", "[Calendar].[day]"]),
        (">=", ["IFNULL([Staff].[term], TODAY())", "[Calendar].[day]"]),
    ]
    object_id = graph.find("objects/object").get("id")
    assert (
        source.xpath(
            "connection/metadata-records/metadata-record[@class='column']/object-id/text()"
        )
        == [f"[{object_id}]"] * 7
    )
    assert source.xpath("connection/cols/map[@key='[team (Calendar)]']/@value") == [
        "[Calendar].[team]"
    ]
    assert source.xpath("column[@name='[id]']/@datatype") == ["integer"]
    assert source.xpath("column[@name='[day]']/@datatype") == ["date"]
    assert not source.xpath("column[@hidden='true']")
    assert len(source.xpath("column[@datatype='table']")) == 1


@pytest.mark.parametrize("kind", ["inner", "left"])
def test_native_range_join_xsd_and_bundled_data(fixture_path, tmp_path, kind):
    editor = TWBEditor("")
    editor.set_hyper_join_connection(
        str(fixture_path),
        "Staff",
        "Calendar",
        RANGE,
        join_type=kind,
        field_overrides={"Calendar.team": {"caption": "Schedule team"}},
    )
    assert (
        editor.field_registry._find_field("Schedule team").local_name
        == "[team (Calendar)]"
    )
    assert editor.field_registry._find_field("weight").datatype == "real"
    editor.add_worksheet("Weights")
    editor.configure_chart(
        "Weights", mark_type="Bar", columns=["Schedule team"], rows=["SUM(weight)"]
    )
    output = tmp_path / "join.twbx"
    editor.save(output)
    with ZipFile(output) as pkg:
        assert pkg.read("roster.hyper") == fixture_path.read_bytes()
        assert len([name for name in pkg.namelist() if name.endswith(".hyper")]) == 1
        root = etree.fromstring(pkg.read("join.twb"))
    result = validate_against_schema(root)
    assert result.schema_available and not result.errors, result.to_text()
    assert_range(root, kind)
    assert root.xpath(".//connection[@class='hyper']/@dbname") == ["roster.hyper"]


def test_real_self_join_qualified_aliases(fixture_path):
    editor = TWBEditor("")
    editor.set_hyper_join_connection(
        str(fixture_path),
        "Staff",
        "Staff",
        [{"left": "id", "op": "<", "right": "id"}],
        left_alias="Earlier",
        right_alias="Later",
    )
    join = editor.root.find(".//relation[@type='join']")
    assert join.xpath("relation/@table") == ["[Extract].[Staff]"] * 2
    assert join.xpath("relation/@name") == ["Earlier", "Later"]
    assert join.xpath("clause/expression/@op") == ["<"]
    assert join.xpath("clause/expression/expression/@op") == [
        "[Earlier].[id]",
        "[Later].[id]",
    ]
    assert editor.field_registry._find_field("id (Later)").datatype == "integer"


def test_public_routes(fixture_path, monkeypatch):
    assert (
        get_capability("connection", "hyper_join").canonical
        == "set_hyper_join_connection"
    )
    spec = TWBEditor("")
    mcp = TWBEditor("")
    options = {
        "left": "Staff",
        "right": "Calendar",
        "conditions": RANGE,
        "join_type": "left",
    }
    _apply_connection(spec, dict(type="hyper_join", path=str(fixture_path), **options))
    monkeypatch.setattr(tools_workbook, "get_editor", lambda: mcp)
    tools_workbook.set_hyper_join_connection(str(fixture_path), **options)
    for editor in (spec, mcp):
        assert_range(editor.root, "left")


@pytest.fixture
def mock_schema(monkeypatch):
    from cwtwb import hyper_joins

    def inspect(path, name):
        return (
            []
            if name == "unknown"
            else [
                {"name": "hire", "datatype": "date"},
                {"name": "team", "datatype": "string"},
                {"name": "when", "datatype": "date"},
            ]
        )

    monkeypatch.setattr(hyper_joins, "_inspect_hyper_fields", inspect)


@pytest.mark.parametrize(
    "changes",
    [
        {"conditions": []},
        {"conditions": [{"left": "team", "right": "team"}]},
        {"conditions": [{"left": "team", "right": "team", "op": "LIKE"}]},
        {"conditions": [{"left": "team", "right": "team", "op": "=", "extra": True}]},
        {"conditions": [{"left": "unknown", "right": "team", "op": "="}]},
        {"conditions": [{"left": "team", "right": "hire", "op": ">"}]},
        {
            "conditions": [
                {"left": "team", "right": "team", "op": "=", "right_if_null": "today"}
            ]
        },
        {
            "conditions": [
                {"left": "hire", "right": "when", "op": "=", "left_if_null": "NOW()"}
            ]
        },
        {
            "conditions": [
                {"left": "hire", "right": "when", "op": "=", "left_if_null": None}
            ]
        },
        {"field_overrides": {"team": {"caption": "ambiguous"}}},
        {"field_overrides": {"Staff.hire": {"caption": "team"}}},
        {"join_type": "cross"},
        {"left": "unknown"},
        {"left_alias": "Calendar"},
        {"right_alias": "X].[Column"},
    ],
)
def test_invalid_joins_are_atomic(mock_schema, changes):
    editor = TWBEditor("")
    original = etree.tostring(editor.root)
    options = {
        "filepath": "dummy.hyper",
        "left": "Staff",
        "right": "Calendar",
        "conditions": [RANGE[0]],
    }
    with pytest.raises(ValueError):
        editor.set_hyper_join_connection(**{**options, **changes})
    assert etree.tostring(editor.root) == original


@pytest.mark.parametrize(
    "kind,wrong", [("hyper", {"join": "left"}), ("hyper_join", {"relationships": []})]
)
def test_specs_never_downgrade_to_another_connection(kind, wrong):
    with pytest.raises(ValueError, match="Unsupported Hyper"):
        _apply_connection(
            TWBEditor(""), {"type": kind, "path": "unused.hyper", **wrong}
        )


def test_reversed_open_range_and_not_equal(fixture_path):
    editor = TWBEditor("")
    editor.set_hyper_join_connection(
        str(fixture_path),
        "Calendar",
        "Staff",
        [
            {"left": "team", "op": "<>", "right": "team"},
            {"left": "day", "op": "<", "right": "term", "right_if_null": "today"},
        ],
    )
    clause = editor.root.find("datasources/datasource/connection/relation/clause")
    assert clause.xpath("expression/expression/@op") == ["<>", "<"]
    assert clause.xpath("expression/expression[2]/expression/@op") == [
        "[Calendar].[day]",
        "IFNULL([Staff].[term], TODAY())",
    ]
