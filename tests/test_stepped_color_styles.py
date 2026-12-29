"""Stepped interpolation uses the same native field-bound color encoding."""

import pytest

from cwtwb import TWBEditor


@pytest.mark.parametrize("key", ["num_steps", "num-steps"])
def test_custom_and_named_palettes_support_steps(key):
    e = TWBEditor("")
    e.add_calculated_field("Value", "1.0")
    e.add_worksheet("Plot")
    e.configure_chart("Plot", mark_type="Square", color="SUM(Value)")
    for palette in [{"colors": ["#ffffff", "#006633"]}, {"palette": "green_10_0"}]:
        e.configure_worksheet_style(
            "Plot", color_style={"field": "SUM(Value)", key: 4, **palette}
        )
        encodings = e.root.findall(
            "worksheets/worksheet/table/style/style-rule/encoding[@attr='color']"
        )
        assert len(encodings) == 1 and encodings[0].get("num-steps") == "4"
        assert "sum:" in encodings[0].get("field")


@pytest.mark.parametrize("invalid", [0, -1, True, 2.5, "4", None])
def test_invalid_steps_do_not_write_encoding(invalid):
    e = TWBEditor("")
    e.add_calculated_field("Value", "1.0")
    e.add_worksheet("Plot")
    with pytest.raises(ValueError, match="num_steps"):
        e.configure_worksheet_style(
            "Plot",
            color_style={
                "field": "SUM(Value)",
                "palette": "green_10_0",
                "num_steps": invalid,
            },
        )
    assert not e.root.findall("worksheets/worksheet/table/style/style-rule/encoding")


@pytest.mark.parametrize("symmetric", [False, True])
def test_explicit_symmetry_round_trips_and_is_optional(symmetric):
    e = TWBEditor("")
    e.add_calculated_field("Delta", "1.0")
    e.add_worksheet("Plot")
    e.configure_chart("Plot", mark_type="Square", color="SUM(Delta)")
    path = "worksheets/worksheet/table/style/style-rule/encoding[@attr='color']"
    style = {"field": "SUM(Delta)", "palette": "red_green_10_0", "center": 0}
    e.configure_worksheet_style("Plot", color_style={**style, "symmetric": symmetric})
    encoding, = e.root.findall(path)
    assert encoding.get("symmetric") == str(symmetric).lower()
    assert encoding.get("center") == "0"
    for invalid in [0, 1, "false", None]:
        with pytest.raises(ValueError, match="symmetric must be boolean"):
            e.configure_worksheet_style("Plot", color_style={**style, "symmetric": invalid})
        assert e.root.findall(path) == [encoding]
    e.configure_worksheet_style("Plot", color_style=style)
    updated, = e.root.findall(path)
    assert "symmetric" not in updated.attrib


def test_diverging_palette_type_is_on_palette_only():
    e = TWBEditor("")
    e.add_calculated_field("Delta", "1.0")
    e.add_worksheet("Plot")
    e.configure_chart("Plot", mark_type="Square", color="SUM(Delta)")
    path = "worksheets/worksheet/table/style/style-rule/encoding[@attr='color']"
    style = {"field": "SUM(Delta)", "colors": ["#cc4444", "#ffffff", "#112233"]}
    for kind in ["ordered-diverging", "ordered-sequential", None]:
        opts = {"palette_type": kind} if kind else {}
        e.configure_worksheet_style("Plot", color_style={**style, **opts})
        encoding, = e.root.findall(path)
        assert encoding.find("color-palette").get("type") == (kind or "ordered-sequential")
        assert "palette-type" not in encoding.attrib
    for invalid in [dict(style, palette_type="unknown"),
                    {"field": "SUM(Delta)", "palette": "named", "palette_type": "ordered-diverging"}]:
        with pytest.raises(ValueError, match="palette_type"):
            e.configure_worksheet_style("Plot", color_style=invalid)
