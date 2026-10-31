"""Metadata-only tests. No robot, ROS, serial or production document writes."""
import importlib.util
from datetime import datetime, timezone
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location('context_audit', Path(__file__).parents[1] / 'agv_context_audit.py')
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


def test_inventory_hidden_backup_cache_and_symlink_file(tmp_path):
    for name in ['AGENTS.md', 'docs/current.md', 'backup/old.md',
                 '.venv/site-packages/license.md', 'build/doc.md']:
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('# Full document\nBody\n')
    (tmp_path / 'docs/alias.md').symlink_to(tmp_path / 'docs/current.md')
    (tmp_path / 'cycle').symlink_to(tmp_path, target_is_directory=True)
    records, aliases = audit.inventory(tmp_path)
    assert len(records) == 6 and len(aliases) == 1
    assert len([r for r in records if not r['excluded_reason']]) == 4
    assert next(r for r in records if r['path'] == 'backup/old.md')['category'] == 'BACKUP'
    assert all(r['lines'] == 2 and len(r['sha256']) == 64 for r in records)


def record():
    return {'path': 'docs/current.md', 'sha256': 'observed', 'excluded_reason': None}


def test_inventory_does_not_auto_ack_read():
    result = audit.check([record()], {'reads': {}}, datetime(2026, 10, 11, 8, tzinfo=timezone.utc))
    assert not result['ready'] and result['fully_read'] == 0


def test_same_day_unchanged_vs_changed():
    ledger = {'reads': {'docs/current.md': {'sha256': 'observed', 'day_vn': '2026-10-11'}}}
    now = datetime(2026, 10, 11, 8, tzinfo=timezone.utc)
    assert audit.check([record()], ledger, now)['ready']
    changed = {**record(), 'sha256': 'new'}
    result = audit.check([changed], ledger, now)
    assert result['required'][0]['read_reason'] == 'CHANGED_OR_UNREAD'


def test_vietnam_midnight_requires_full_reread():
    ledger = {'reads': {'docs/current.md': {'sha256': 'observed', 'day_vn': '2026-10-11'}}}
    assert audit.check([record()], ledger, datetime(2026, 10, 11, 16, 59, tzinfo=timezone.utc))['ready']
    result = audit.check([record()], ledger, datetime(2026, 10, 11, 17, tzinfo=timezone.utc))
    assert result['date_vn'] == '2026-10-12' and result['required'][0]['read_reason'] == 'NEW_DAY'


def test_exclusions_explicit_and_read_error_not_skipped():
    excluded = {'path': 'build/doc.md', 'excluded_reason': 'generated'}
    missing = {**record(), 'error': 'Unreadable file'}
    result = audit.check([excluded, missing], {'reads': {}}, datetime.now(timezone.utc))
    assert not result['ready'] and len(result['excluded']) == 1 and len(result['required']) == 1


def test_naive_time_rejected():
    with pytest.raises(ValueError):
        audit.check([], {}, datetime(2026, 10, 11))


@pytest.mark.parametrize('arguments', [
    ['ack', 'docs/current.md'],
    ['ack', 'docs/current.md', '--complete', '--sha256', 'wrong'],
])
def test_ack_requires_explicit_full_read_and_matching_hash(tmp_path, monkeypatch, arguments):
    path = tmp_path / 'docs/current.md'
    path.parent.mkdir()
    path.write_text('# current\n')
    monkeypatch.setattr(audit, 'ROOT', tmp_path)
    monkeypatch.setattr(audit, 'LEDGER', tmp_path / 'docs/receipts.json')
    original_inventory = audit.inventory
    monkeypatch.setattr(audit, 'inventory', lambda: original_inventory(tmp_path))
    monkeypatch.setattr('sys.argv', ['audit'] + arguments)
    with pytest.raises(SystemExit) as raised:
        audit.main()
    assert raised.value.code == 2 and not audit.LEDGER.exists()
