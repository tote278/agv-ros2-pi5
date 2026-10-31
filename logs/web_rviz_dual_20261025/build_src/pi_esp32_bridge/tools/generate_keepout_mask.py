#!/usr/bin/env python3
"""Generate a Nav2 keepout mask without modifying the source occupancy map."""
import argparse
import math
from pathlib import Path

from PIL import Image, ImageDraw
import yaml


def map_to_pixel(point, origin, resolution, height):
    dx, dy = float(point[0]) - origin[0], float(point[1]) - origin[1]
    yaw = origin[2]
    gx = (math.cos(yaw) * dx + math.sin(yaw) * dy) / resolution
    gy = (-math.sin(yaw) * dx + math.cos(yaw) * dy) / resolution
    return round(gx), height - 1 - round(gy)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--map', required=True, dest='map_yaml')
    parser.add_argument('--zones', required=True)
    parser.add_argument('--output-base', required=True)
    args = parser.parse_args()

    map_path = Path(args.map_yaml).resolve()
    zones_path = Path(args.zones).resolve()
    output = Path(args.output_base).resolve()
    pgm_path, yaml_path = output.with_suffix('.pgm'), output.with_suffix('.yaml')
    if pgm_path.exists() or yaml_path.exists():
        raise SystemExit(f'REFUSING TO OVERWRITE: {pgm_path} or {yaml_path}')
    map_cfg = yaml.safe_load(map_path.read_text())
    zones_cfg = yaml.safe_load(zones_path.read_text()) or {}
    if not zones_cfg.get('enabled', False):
        raise SystemExit('KEEPOUT DISABLED: set enabled: true after adding measured polygons')
    zones = zones_cfg.get('zones', [])
    if not zones:
        raise SystemExit('KEEPOUT DISABLED: no zones configured')
    source_image = Path(map_cfg['image'])
    if not source_image.is_absolute():
        source_image = map_path.parent / source_image
    with Image.open(source_image) as source:
        width, height = source.size
    resolution = float(map_cfg['resolution'])
    origin = [float(value) for value in map_cfg['origin']]
    mask = Image.new('L', (width, height), 254)
    draw = ImageDraw.Draw(mask)
    for zone in zones:
        points = zone.get('points', [])
        if len(points) < 3:
            raise SystemExit(f'Zone {zone.get("name", "unnamed")} needs at least 3 points')
        pixels = [map_to_pixel(point, origin, resolution, height) for point in points]
        if any(x < 0 or y < 0 or x >= width or y >= height for x, y in pixels):
            raise SystemExit(f'Zone {zone.get("name", "unnamed")} extends outside map')
        draw.polygon(pixels, fill=0)
    pgm_path.parent.mkdir(parents=True, exist_ok=True)
    mask.save(pgm_path, format='PPM')
    yaml_path.write_text(
        f'image: {pgm_path.name}\nmode: trinary\nresolution: {resolution}\n'
        f'origin: [{origin[0]}, {origin[1]}, {origin[2]}]\n'
        'negate: 0\noccupied_thresh: 0.65\nfree_thresh: 0.196\n')
    print(f'KEEP-OUT MASK: {width}x{height} resolution={resolution}')
    print(pgm_path)
    print(yaml_path)


if __name__ == '__main__':
    main()
