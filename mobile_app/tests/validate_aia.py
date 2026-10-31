#!/usr/bin/env python3
"""Structural validator for the importable MIT App Inventor archive."""

import json
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET
import zipfile


archive = Path(sys.argv[1] if len(sys.argv) > 1 else
               Path(__file__).parents[1] / "mit_app" / "TOTE_AGV_Controller.aia")
required = {
    "youngandroidproject/project.properties",
    "src/appinventor/ai_nhomtote/TOTE_AGV_Controller/Screen1.scm",
    "src/appinventor/ai_nhomtote/TOTE_AGV_Controller/Screen1.bky",
}

with zipfile.ZipFile(archive) as bundle:
    names = set(bundle.namelist())
    missing = required - names
    assert not missing, f"missing archive paths: {sorted(missing)}"
    assert bundle.testzip() is None, "archive CRC failure"
    scm_name = next(name for name in names if name.endswith("/Screen1.scm"))
    bky_name = next(name for name in names if name.endswith("/Screen1.bky"))
    scm_text = bundle.read(scm_name).decode("utf-8")
    match = re.search(r"\$JSON\s*(\{.*\})\s*\|#", scm_text, re.S)
    assert match, "SCM JSON wrapper missing"
    designer = json.loads(match.group(1))
    blocks = ET.fromstring(bundle.read(bky_name))

    components = {"Screen1"}
    assets = set()
    def walk(items):
        for item in items:
            components.add(item["$Name"])
            for key in ("Image", "Picture", "Icon", "BackgroundImage"):
                if item.get(key):
                    assets.add(item[key])
            walk(item.get("$Components", []))
    walk(designer["Properties"].get("$Components", []))
    if designer["Properties"].get("Icon"):
        assets.add(designer["Properties"]["Icon"])

    references = {
        element.get("instance_name") for element in blocks.iter()
        if element.tag.endswith("mutation") and element.get("instance_name")
    }
    assert not references - components, (
        f"undefined component references: {sorted(references-components)}")
    assert all(f"assets/{asset}" in names for asset in assets), "asset missing"
    block_ids = [element.get("id") for element in blocks.iter()
                 if element.tag.endswith("block") and element.get("id")]
    assert len(block_ids) == len(set(block_ids)), "duplicate block IDs"
    block_text = bundle.read(bky_name).decode("utf-8")
    for required_text in (
        "TouchDown", "TouchUp", "SendTeleop", "StopDrive", "PostPose",
        "WebViewStringChange", "ClockWebBridge", "TinyDB", "BtnStop",
    ):
        assert required_text in block_text, f"missing behavior: {required_text}"

print(f"AIA_STRUCTURE: PASS ({archive}, {len(block_ids)} blocks, "
      f"{len(components)} components, {len(assets)} referenced assets)")
