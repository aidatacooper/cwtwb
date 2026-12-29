"""Native download controls use the containing dashboard id and packaged icons."""

import base64
import hashlib
from zipfile import ZipFile

import pytest
from lxml import etree

from cwtwb import TWBEditor
from cwtwb.validator import validate_against_schema

PNG = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
FORMATS = ("image", "pdf", "powerpoint")


def test_download_formats_and_document_identity(tmp_path):
    editor = TWBEditor("")
    raw = base64.b64decode(PNG)
    icon = tmp_path / "download.png"
    icon.write_bytes(raw)
    buttons = [
        {
            "type": "download_button",
            "format": fmt,
            "image_path": str(icon),
            "tooltip": f"Download {fmt}",
            "fixed_size": 40,
        }
        for fmt in FORMATS
    ]
    editor.add_dashboard("Main", layout={"type": "horizontal", "children": buttons})
    editor.add_dashboard(
        "Second",
        layout={
            "type": "floating",
            "children": [
                {
                    "type": "download_button",
                    "format": "pdf",
                    "data_base64": PNG,
                    "tooltip_text": "Download pdf",
                    "absolute": {"x": 500, "y": 100, "w": 10000, "h": 10000},
                }
            ],
        },
    )
    # Rendering snapshots the PNG. Packaging must not reopen a local path.
    icon.unlink()
    assert buttons[0]["image_path"] == str(icon)
    output = tmp_path / "export.twbx"
    editor.save(output, validate=False)
    with ZipFile(output) as package:
        assert package.testzip() is None
        asset = f"Image/{hashlib.sha256(raw).hexdigest()}.png"
        assert package.namelist().count(asset) == 1
        assert package.read(asset) == raw
        root = etree.fromstring(
            package.read(next(n for n in package.namelist() if n.endswith(".twb")))
        )

    result = validate_against_schema(root)
    assert result.schema_available and not result.errors, result.errors
    for feature in ("BasicButtonObject", "DashboardExportButton"):
        assert len(root.findall(f"document-format-change-manifest/{feature}")) == 1
    ids = set()
    for name, formats in (("Main", FORMATS), ("Second", ("pdf",))):
        dashboard = root.find(f"dashboards/dashboard[@name='{name}']")
        uuid = dashboard.find("simple-id").get("uuid")
        assert uuid and uuid not in ids
        ids.add(uuid)
        exports = dashboard.findall(".//zone[@type-v2='dashboard-object']/button")
        assert [node.get("button-click-action-metadata") for node in exports] == list(
            formats
        )
        for button, fmt in zip(exports, formats):
            assert button.get("action") == ""
            assert button.findtext("export-button-action") == (
                f'tabdoc:abstract-dashboard-button-export-wrapper dashboard-button-export-type="{fmt}" '
                f'dashboarddoc-id="{uuid}"'
            )
            visual = button.find("button-visual-state")
            assert visual.findtext("image-path") == asset
            assert visual.findtext("tooltip-text") == f"Download {fmt}"


@pytest.mark.parametrize(
    "options",
    [
        {"format": value, "data_base64": PNG}
        for value in ("csv", "Image", "pptx", "", None, [])
    ]
    + [
        {"format": "pdf"},
        {"format": "pdf", "image_path": "missing.png"},
        {"format": "pdf", "image_path": "missing.png", "data_base64": PNG},
        {"format": "image", "data_base64": "AAAA"},
        {"format": "image", "data_base64": PNG, "tooltip": 12},
        {
            "format": "image",
            "data_base64": PNG,
            "tooltip": "one",
            "tooltip_text": "two",
        },
    ],
)
def test_invalid_download_does_not_replace_dashboard(options):
    editor = TWBEditor("")
    editor.add_dashboard("Main", layout={"type": "text", "text": "Keep me"})
    before = etree.tostring(editor.root)
    with pytest.raises(ValueError):
        editor.add_dashboard("Main", layout={"type": "download_button", **options})
    assert etree.tostring(editor.root) == before


def test_invalid_file_and_unpacked_save(tmp_path):
    editor = TWBEditor("")
    icon = tmp_path / "invalid.png"
    icon.write_bytes(b"not an image")
    with pytest.raises(ValueError, match="PNG"):
        editor.add_dashboard(
            "Main",
            layout={"type": "download_button", "format": "pdf", "image_path": icon},
        )
    editor.add_dashboard(
        "Main",
        layout={"type": "download_button", "format": "image", "data_base64": PNG},
    )
    with pytest.raises(ValueError, match=".twbx"):
        editor.save(tmp_path / "export.twb", validate=False)
