#!/usr/bin/env python3
"""Compute comparable occupancy-grid metrics without modifying the map."""

import argparse
from collections import deque
import math
from pathlib import Path
import re
import struct
import zlib

import yaml


def read_token(stream):
    token = bytearray()
    while True:
        byte = stream.read(1)
        if not byte:
            raise ValueError('unexpected end of PGM header')
        if byte == b'#':
            stream.readline()
            continue
        if not byte.isspace():
            token.extend(byte)
            break
    while True:
        byte = stream.read(1)
        if not byte or byte.isspace():
            return bytes(token)
        token.extend(byte)


def read_pgm(path):
    with path.open('rb') as stream:
        magic = read_token(stream)
        width = int(read_token(stream))
        height = int(read_token(stream))
        maximum = int(read_token(stream))
        count = width * height
        if magic == b'P5':
            if maximum > 255:
                raw = stream.read(count * 2)
                if len(raw) != count * 2:
                    raise ValueError('truncated 16-bit PGM data')
                values = [value * 255 // maximum for value in struct.unpack(f'>{count}H', raw)]
            else:
                raw = stream.read(count)
                if len(raw) != count:
                    raise ValueError('truncated PGM data')
                values = list(raw)
        elif magic == b'P2':
            values = [int(read_token(stream)) * 255 // maximum for _ in range(count)]
        else:
            raise ValueError(f'unsupported PGM magic {magic!r}')
    return width, height, values


def classify(values, negate, occupied_threshold, free_threshold):
    classes = []
    for value in values:
        probability = value / 255.0 if negate else (255 - value) / 255.0
        if probability > occupied_threshold:
            classes.append(2)
        elif probability < free_threshold:
            classes.append(0)
        else:
            classes.append(1)
    return classes


def occupied_components(classes, width, height):
    seen = bytearray(width * height)
    components = []
    for start, cell in enumerate(classes):
        if cell != 2 or seen[start]:
            continue
        queue = deque([start])
        seen[start] = 1
        pixels = []
        min_x = max_x = start % width
        min_y = max_y = start // width
        while queue:
            index = queue.popleft()
            pixels.append(index)
            x, y = index % width, index // width
            min_x, max_x = min(min_x, x), max(max_x, x)
            min_y, max_y = min(min_y, y), max(max_y, y)
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    if dx == 0 and dy == 0:
                        continue
                    nx, ny = x + dx, y + dy
                    if 0 <= nx < width and 0 <= ny < height:
                        neighbor = ny * width + nx
                        if classes[neighbor] == 2 and not seen[neighbor]:
                            seen[neighbor] = 1
                            queue.append(neighbor)
        components.append({
            'pixels': pixels,
            'size': len(pixels),
            'width': max_x - min_x + 1,
            'height': max_y - min_y + 1,
        })
    return components


def png_chunk(kind, data):
    return struct.pack('>I', len(data)) + kind + data + struct.pack(
        '>I', zlib.crc32(kind + data) & 0xffffffff
    )


def write_debug_png(path, classes, width, height, small_pixels):
    rows = []
    for y in range(height):
        row = bytearray([0])
        for x in range(width):
            index = y * width + x
            if index in small_pixels:
                color = (255, 0, 0)
            elif classes[index] == 2:
                color = (0, 0, 0)
            elif classes[index] == 0:
                color = (255, 255, 255)
            else:
                color = (128, 128, 128)
            row.extend(color)
        rows.append(bytes(row))
    header = struct.pack('>IIBBBBB', width, height, 8, 2, 0, 0, 0)
    payload = b''.join(rows)
    with path.open('wb') as stream:
        stream.write(b'\x89PNG\r\n\x1a\n')
        stream.write(png_chunk(b'IHDR', header))
        stream.write(png_chunk(b'IDAT', zlib.compress(payload, 9)))
        stream.write(png_chunk(b'IEND', b''))


def analyze(label, yaml_path, debug_dir):
    with yaml_path.open() as stream:
        metadata = yaml.safe_load(stream)
    image_path = Path(metadata['image'])
    if not image_path.is_absolute():
        image_path = yaml_path.parent / image_path
    width, height, values = read_pgm(image_path)
    resolution = float(metadata['resolution'])
    classes = classify(
        values,
        bool(metadata.get('negate', 0)),
        float(metadata['occupied_thresh']),
        float(metadata['free_thresh']),
    )
    free = classes.count(0)
    unknown = classes.count(1)
    occupied = classes.count(2)
    known = free + occupied
    components = occupied_components(classes, width, height)
    sizes = sorted(component['size'] for component in components)
    isolated = sum(size == 1 for size in sizes)
    small = [component for component in components if component['size'] <= 5]
    small_pixels = {pixel for component in small for pixel in component['pixels']}
    wall_components = [
        component for component in components
        if component['size'] >= 10
        and max(component['width'], component['height']) * resolution >= 0.50
    ]
    wall_pixels = sum(component['size'] for component in wall_components)

    print(f'\n{label}')
    print(f'map_yaml={yaml_path}')
    print(f'image={image_path}')
    print(f'width={width}')
    print(f'height={height}')
    print(f'resolution_m_per_cell={resolution:.6f}')
    print(f'total_cells={width * height}')
    print(f'known_cells={known}')
    print(f'unknown_cells={unknown}')
    print(f'occupied_cells={occupied}')
    print(f'free_cells={free}')
    print(f'known_ratio={known / (width * height):.6f}')
    print(f'occupied_ratio_total={occupied / (width * height):.6f}')
    print(f'occupied_ratio_known={occupied / known if known else 0.0:.6f}')
    print(f'occupied_components_8_connected={len(components)}')
    print(f'isolated_occupied_components_size_1={isolated}')
    print(f'small_speckle_components_size_le_5={len(small)}')
    print(f'small_speckle_cells={len(small_pixels)}')
    print(f'largest_occupied_component_cells={max(sizes) if sizes else 0}')
    print(f'median_occupied_component_cells={sizes[len(sizes)//2] if sizes else 0}')
    print(f'wall_like_components={len(wall_components)}')
    print(f'wall_like_cells={wall_pixels}')
    print(f'wall_like_share_of_occupied={wall_pixels / occupied if occupied else 0.0:.6f}')
    if components:
        largest = max(components, key=lambda component: component['size'])
        print(f'largest_component_span_m={max(largest["width"], largest["height"]) * resolution:.3f}')

    if debug_dir is not None:
        debug_dir.mkdir(parents=True, exist_ok=True)
        safe_label = re.sub(r'[^A-Za-z0-9_.-]+', '_', label.lower()).strip('_')
        output = debug_dir / f'{safe_label}_map_quality.png'
        write_debug_png(output, classes, width, height, small_pixels)
        print(f'debug_png={output}')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('maps', nargs='+', type=Path, help='map YAML files')
    parser.add_argument('--labels', nargs='+')
    parser.add_argument('--debug-dir', type=Path)
    args = parser.parse_args()
    if args.labels is not None and len(args.labels) != len(args.maps):
        parser.error('--labels count must match map count')
    labels = args.labels or [path.stem.upper() for path in args.maps]
    for label, yaml_path in zip(labels, args.maps):
        analyze(label, yaml_path.resolve(), args.debug_dir)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
