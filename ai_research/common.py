"""Artifact provenance and fail-closed scan conventions."""
import hashlib
import json
from pathlib import Path
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parent
BINS = 144
SECTORS = 12
MAX_RANGE = 4.0
RISK_DISTANCE = 0.35  # Research label, NOT a production safety threshold.


def sha256(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def save_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + '\n')


def new_run(kind):
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S_%fZ')
    path = ROOT / 'runs' / f'{stamp}_{kind}'
    path.mkdir(parents=True, exist_ok=False)
    return path


def registry(run, name, files, metadata):
    manifest = {'name': name, 'version': run.name, 'created_utc': datetime.now(timezone.utc).isoformat(),
                'research_only': True, 'deployment_approved': False,
                'research_source_sha256':{p.name:sha256(p) for p in sorted(ROOT.glob('*.py'))},
                'artifacts': {str(Path(p).relative_to(run)): sha256(p) for p in files}, **metadata}
    save_json(run / 'manifest.json', manifest)
    return manifest
