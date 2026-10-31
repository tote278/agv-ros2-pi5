"""Managed real map files and API, integrated into the existing mobile server."""
import asyncio
import base64
import hashlib
import importlib.util
import io
import json
import math
from pathlib import Path
import re
import secrets
import time

from fastapi import Header, HTTPException, Request
from fastapi.responses import Response
from PIL import Image
import yaml

WS = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('agv_existing_map_selection', WS/'tools/map_selection.py')
selection = importlib.util.module_from_spec(spec)
spec.loader.exec_module(selection)
MAX_UPLOAD = 12 * 1024 * 1024


class MapLibrary:
    def __init__(self, root):
        self.root = Path(root).resolve()

    def resolve(self, name):
        p = (self.root / name).resolve()
        if not p.is_relative_to(self.root) or p.suffix.lower() not in ('.yaml', '.yml'):
            raise ValueError('Đường dẫn bản đồ không hợp lệ')
        return p

    def inspect(self, name):
        p = self.resolve(name)
        info = selection.inspect_map(p)
        if not Path(info['image']).is_relative_to(self.root):
            raise ValueError('Ảnh phải nằm trong thư mục quản lý bản đồ')
        config = yaml.safe_load(p.read_text())
        if (not math.isfinite(info['resolution']) or info['resolution'] <= 0
                or not all(math.isfinite(v) for v in info['origin'])
                or len(config['origin']) != 3 or info['width']*info['height'] > 16_000_000):
            raise ValueError('Metadata bản đồ không hợp lệ hoặc quá lớn')
        for k in ('free_thresh', 'occupied_thresh'):
            if not isinstance(config.get(k), (int, float)) or not 0 <= config[k] <= 1:
                raise ValueError('Ngưỡng occupancy không hợp lệ')
        if config['free_thresh'] >= config['occupied_thresh'] or config.get('negate') not in (0, 1):
            raise ValueError('Ngưỡng hoặc negate không hợp lệ')
        if config.get('mode', 'trinary') not in ('trinary', 'scale', 'raw'):
            raise ValueError('Chế độ bản đồ không hỗ trợ')
        info.update(id=p.relative_to(self.root).as_posix(), name=p.stem, valid=True)
        return info

    def listing(self, selected):
        result = []
        for p in sorted(self.root.rglob('*.yaml'))[:300]:
            try:
                info = self.inspect(p.relative_to(self.root).as_posix())
                info['selected'] = info['yaml'] == selected
                result.append(info)
            except (ValueError, OSError, selection.MapSelectionError, yaml.YAMLError):
                continue
        return result

    def upload(self, data):
        names = [data['yaml_name'], data['image_name']]
        if any(not re.fullmatch(r'[A-Za-z0-9_.-]{1,100}', n) or n in ('.', '..') for n in names):
            raise ValueError('Tên file chỉ được chứa chữ, số, dấu chấm, gạch dưới/gạch ngang')
        if Path(names[0]).suffix.lower() not in ('.yaml', '.yml') or Path(names[1]).suffix.lower() not in ('.pgm', '.png'):
            raise ValueError('Cần cặp YAML và PGM/PNG')
        raw = base64.b64decode(data['image_base64'], validate=True)
        if len(raw) > 8*1024*1024 or len(data['yaml_text'].encode()) > 65536:
            raise ValueError('File quá lớn (ảnh tối đa 8 MiB, YAML 64 KiB)')
        config = yaml.safe_load(data['yaml_text'])
        if not isinstance(config, dict) or config.get('image') != names[1]:
            raise ValueError('image trong YAML phải khớp tên ảnh được tải lên, không chứa đường dẫn')
        with Image.open(io.BytesIO(raw)) as image:
            if image.format not in ('PPM', 'PNG') or image.width*image.height > 16_000_000:
                raise ValueError('Ảnh không đúng PGM/PNG hoặc kích thước quá lớn')
            image.verify()
        # Validate all metadata before committing any files.
        resolution = float(config['resolution'])
        origin = [float(v) for v in config['origin']]
        if not math.isfinite(resolution) or resolution <= 0 or len(origin) != 3 or not all(map(math.isfinite, origin)):
            raise ValueError('Resolution/origin không hợp lệ')
        if (config.get('negate') not in (0,1) or not 0 <= float(config['free_thresh']) < float(config['occupied_thresh']) <= 1
                or config.get('mode','trinary') not in ('trinary','scale','raw')):
            raise ValueError('Ngưỡng/negate/mode không hợp lệ')
        dest = self.root/'uploads'/(time.strftime('%Y%m%d_%H%M%S')+'_'+secrets.token_hex(4))
        dest.mkdir(parents=True, exist_ok=False)
        (dest/names[1]).write_bytes(raw)
        (dest/names[0]).write_text(yaml.safe_dump(config, sort_keys=False))
        return self.inspect((dest/names[0]).relative_to(self.root).as_posix())


def attach_maps(app, runtime, require_auth):
    library = MapLibrary(runtime.config.get('maps', {}).get('root', str(WS/'maps')))
    runtime.map_library = library
    runtime.map_loading = False
    runtime.map_load_status = {'state': 'IDLE'}

    @app.get('/api/v1/maps')
    def maps():
        return {'maps': library.listing(runtime.selection().get('yaml')),
                'load': runtime.map_load_status}

    @app.get('/api/v1/maps/preview')
    def map_preview(id: str):
        try:
            info = library.inspect(id)
            with Image.open(info['image']) as image:
                image.thumbnail((320, 320))
                output = io.BytesIO(); image.save(output, format='PNG')
            return Response(output.getvalue(), media_type='image/png')
        except Exception as error:
            raise HTTPException(422, detail=str(error))

    @app.post('/api/v1/maps/upload')
    async def upload(request: Request, x_agv_token: str | None = Header(default=None)):
        require_auth(x_agv_token)
        raw = bytearray()
        async for chunk in request.stream():
            raw.extend(chunk)
            if len(raw) > MAX_UPLOAD:
                raise HTTPException(413, detail='Upload quá lớn')
        try:
            info = await asyncio.to_thread(library.upload, json.loads(raw))
            runtime.events.add('INFO', 'MAP', 'Map uploaded: '+info['id'])
            return {'ok': True, 'map': info, 'loaded': False, 'validated_for_navigation': False}
        except Exception as error:
            raise HTTPException(422, detail=str(error))

    @app.post('/api/v1/maps/load')
    async def load(request: Request, x_agv_token: str | None = Header(default=None)):
        require_auth(x_agv_token)
        try:
            body = await request.json()
            if body.get('confirmed') is not True:
                raise HTTPException(409, detail='Cần xác nhận nạp bản đồ')
            info = await asyncio.to_thread(library.inspect, body['id'])
        except HTTPException:
            raise
        except Exception as error:
            raise HTTPException(422, detail=str(error))
        with runtime.command_lock:
            s = runtime.status()
            if (runtime.map_loading or runtime.sequence or runtime.bridge.teleop.active
                    or s['nav_state'] in ('NAVIGATING','SENDING','CANCELING','UNKNOWN')
                    or s.get('cancel_pending') or s.get('active_goal')):
                raise HTTPException(409, detail='Hủy hành trình và chờ dừng trước khi đổi bản đồ')
            if s.get('lifecycle_states', {}).get('map_server') != 'active' or s.get('mode') != 'NAVIGATION':
                raise HTTPException(503, detail='Map Server phải active trong navigation mode')
            if not runtime.mock:
                for key in ('rpm_left', 'rpm_right'):
                    v = s.get('esp32',{}).get('telemetry',{}).get(key,{})
                    if not v.get('available') or abs(v.get('value',1)) > .1:
                        raise HTTPException(409, detail='Chưa xác nhận bánh xe đã dừng')
            runtime.map_loading = True
            runtime.map_load_status = {'state':'LOADING', 'yaml':info['yaml']}
            runtime.previews.clear(); runtime.command_epoch += 1
            epoch = runtime.command_epoch
            runtime._goal_gate_pass_time = 0
            runtime.bridge.require_relocalization()
        try:
            # Never hold command_lock while waiting for ROS: STOP remains available.
            if runtime.mock and not hasattr(runtime.bridge, 'load_map'):
                raise HTTPException(503, detail='Mock map loading requires injected service fixture')
            future = runtime.bridge.load_map(info['yaml'])
            deadline = time.monotonic()+12
            while not future.done():
                if time.monotonic() > deadline:
                    # Keep block latched: service may still load the map later.
                    runtime.map_load_status = {'state':'UNKNOWN','message':'LoadMap timeout; kiểm tra Map Server trước khi thử lại'}
                    raise HTTPException(504, detail=runtime.map_load_status['message'])
                await asyncio.sleep(.05)
            response = future.result()
            if response.result != 0:
                raise HTTPException(422, detail=f'Map Server từ chối bản đồ, result={response.result}')
            runtime.loaded_map_yaml = info['yaml']
            expected = hashlib.sha256(bytes(v+1 for v in response.map.data)).hexdigest()
            while (runtime.map_cache.snapshot()[0] or {}).get('grid_digest') != expected:
                if time.monotonic() > deadline:
                    runtime.map_load_status = {'state':'UNKNOWN','message':'Map Server đã trả thành công nhưng /map chưa khớp; điều hướng bị khóa'}
                    raise HTTPException(504, detail='Chưa xác nhận OccupancyGrid /map khớp LoadMap')
                await asyncio.sleep(.05)
            with runtime.command_lock:
                if runtime.command_epoch != epoch:
                    raise HTTPException(409, detail='STOP xảy ra khi nạp map; không lưu lựa chọn, phải kiểm tra lại')
                selection.store_selection(info['yaml'])
                runtime.map_yaml = None
                runtime._selection_cache_time = 0
                runtime.map_load_status = {'state':'LOADED','yaml':info['yaml'],'localization':'WAITING_FOR_INITIAL_POSE'}
                runtime.events.add('INFO','MAP','Map loaded and selected: '+info['id'])
            return {'ok':True,'map':info,'localization':'WAITING_FOR_INITIAL_POSE'}
        except HTTPException:
            raise
        except Exception as error:
            raise HTTPException(503, detail=str(error))
        finally:
            if runtime.map_load_status.get('state') != 'UNKNOWN':
                runtime.map_loading = False
                if runtime.map_load_status.get('state') == 'LOADING':
                    runtime.map_load_status = {'state':'FAILED','yaml':info['yaml']}
