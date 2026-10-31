#!/usr/bin/env python3
"""Validate and persist the map explicitly selected for TOTE AGV Nav2."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
from typing import Any

from PIL import Image
import yaml


WORKSPACE = Path(__file__).resolve().parents[1]
SELECTION_FILE = WORKSPACE / "config" / "final_map_path.txt"


class MapSelectionError(RuntimeError):
    pass


def _absolute(path: str | Path) -> Path:
    return Path(path).expanduser().resolve()


def inspect_map(path: str | Path) -> dict[str, Any]:
    yaml_path = _absolute(path)
    if not yaml_path.is_file():
        raise MapSelectionError(f"map YAML does not exist: {yaml_path}")
    try:
        data = yaml.safe_load(yaml_path.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError) as error:
        raise MapSelectionError(f"cannot parse map YAML: {error}") from error
    try:
        image_value = str(data["image"]).strip()
        resolution = float(data["resolution"])
        origin = [float(value) for value in data["origin"]]
    except (KeyError, TypeError, ValueError) as error:
        raise MapSelectionError(
            "map YAML must contain valid image, resolution, and origin") from error
    if not image_value or resolution <= 0.0 or len(origin) < 3:
        raise MapSelectionError("map metadata is invalid")
    image_path = Path(image_value).expanduser()
    if not image_path.is_absolute():
        image_path = (yaml_path.parent / image_path).resolve()
    else:
        image_path = image_path.resolve()
    if not image_path.is_file():
        raise MapSelectionError(f"map image does not exist: {image_path}")
    try:
        with Image.open(image_path) as image:
            width, height = image.size
    except (OSError, ValueError) as error:
        raise MapSelectionError(f"cannot read map image: {error}") from error
    digest = hashlib.sha256()
    for file_path in (yaml_path, image_path):
        with file_path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
    return {
        "selected": True,
        "yaml": str(yaml_path),
        "image": str(image_path),
        "resolution": resolution,
        "width": int(width),
        "height": int(height),
        "origin": origin[:3],
        "mtime": yaml_path.stat().st_mtime,
        "sha256_yaml_and_image": digest.hexdigest(),
    }


def selected_path() -> Path:
    if not SELECTION_FILE.is_file():
        raise MapSelectionError(
            f"no final map selected; run: agv-set-map /absolute/path/to/map.yaml")
    value = SELECTION_FILE.read_text(encoding="utf-8").strip()
    if not value:
        raise MapSelectionError(f"selection file is empty: {SELECTION_FILE}")
    return _absolute(value)


def selected_info() -> dict[str, Any]:
    info = inspect_map(selected_path())
    info["selection_file"] = str(SELECTION_FILE)
    return info


def store_selection(path: str | Path) -> dict[str, Any]:
    info = inspect_map(path)
    SELECTION_FILE.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(
        prefix=".final_map_path.", dir=SELECTION_FILE.parent, text=True)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            stream.write(info["yaml"] + "\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, SELECTION_FILE)
    finally:
        try:
            os.unlink(temporary)
        except FileNotFoundError:
            pass
    info["selection_file"] = str(SELECTION_FILE)
    return info


def unavailable_status(error: Exception) -> dict[str, Any]:
    return {
        "selected": False,
        "valid": False,
        "selection_file": str(SELECTION_FILE),
        "error": str(error),
    }


def print_human(info: dict[str, Any]) -> None:
    print(f"selected yaml : {info['yaml']}")
    print(f"image         : {info['image']}")
    print(f"resolution    : {info['resolution']}")
    print(f"size          : {info['width']} x {info['height']}")
    print(f"origin        : {info['origin']}")
    print(f"mtime epoch   : {info['mtime']:.6f}")
    print(f"sha256        : {info['sha256_yaml_and_image']}")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Validate/select the exact occupancy map used by agv-nav")
    subparsers = parser.add_subparsers(dest="command", required=True)
    select_parser = subparsers.add_parser("select")
    select_parser.add_argument("map_yaml")
    validate_parser = subparsers.add_parser("validate")
    validate_parser.add_argument("map_yaml")
    subparsers.add_parser("show")
    subparsers.add_parser("path")
    status_parser = subparsers.add_parser("status")
    status_parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    try:
        if args.command == "select":
            info = store_selection(args.map_yaml)
            print("FINAL NAV2 MAP SELECTED")
            print_human(info)
        elif args.command == "validate":
            print_human(inspect_map(args.map_yaml))
        elif args.command == "show":
            print_human(selected_info())
        elif args.command == "path":
            print(selected_info()["yaml"])
        elif args.command == "status":
            info = selected_info()
            info["valid"] = True
            print(json.dumps(info) if args.json else "VALID")
        return 0
    except MapSelectionError as error:
        if args.command == "status" and args.json:
            print(json.dumps(unavailable_status(error)))
        else:
            print(f"[ERROR] {error}", file=sys.stderr)
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
