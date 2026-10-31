"""TEST ONLY: all writes stay in TemporaryDirectory, no live API/ROS calls."""
import copy
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import stat
import tempfile
import time
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class ProvisioningTests(unittest.TestCase):
    def setUp(self):
        self.assertTrue((HERE/'provision_map23.py').exists(), 'Missing interactive provisioning implementation')
        self.m = load(HERE/'provision_map23.py', 'provision_under_test')
        self.cat = load(ROOT/'mobile_app/backend/navigation_evidence.py', 'catalog_under_test')
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name); self.out = self.root/'logs/provisioning'; self.out.mkdir(parents=True)
        (self.root/'config').mkdir()
        selected = self.root/self.m.MAP_REL; selected.parent.mkdir(parents=True)
        for suffix in ('.yaml', '.pgm'):
            shutil.copyfile((ROOT/self.m.MAP_REL).with_suffix(suffix), selected.with_suffix(suffix))
        (self.root/'config/final_map_path.txt').write_text(str(selected))
        fact = self.root/'TEST_ONLY_fact.json'; fact.write_text('{"TEST_ONLY":true}')
        record = {'path': str(fact), 'sha256': hashlib.sha256(fact.read_bytes()).hexdigest(), 'ready_for_operator_attestation': True}
        self.doc = {'version': 1, 'policy_id': 'NAV2_010_FUNCTIONAL_STOP_20261024',
                    'common': {k: dict(record) for k in self.cat.KEYS if k != 'map_environment_verified'},
                    'maps': {'OTHER_TEST_MAP': {**record, 'map_sha256': 'OTHER_TEST_MAP'},
                             self.m.MAP_SHA: {**record, 'map_sha256': self.m.MAP_SHA,
                                             'ready_for_operator_attestation': False,
                                             'missing_required_facts': ['TEST_ONLY previous location excluded']}}}
        self.registry = self.root/'config/nav2_evidence_registry.json'
        # Deliberately noncanonical whitespace: rollback must preserve exact bytes.
        self.original = (json.dumps(self.doc, ensure_ascii=False, indent=4)+'\n').encode()
        self.registry.write_bytes(self.original)
        self.now = time.time()
        self.status = {'navigation_ready': True, 'nav2_active': True, 'localization_state': 'LOCALIZED',
                       'nav_state': 'IDLE', 'active_goal': None, 'cancel_pending': False,
                       'last_update_ms': self.now*1000,
                       'selected_map': {'valid': True, 'yaml': str(selected)},
                       'lifecycle_states': {k: 'active' for k in self.m.NODES},
                       'pose': {'available': True, 'frame': 'map', 'source': 'TF map->base_link',
                                'x': 1., 'y': 2., 'yaw_deg': 3., 'timestamp': self.now-.05},
                       'velocity': {'available': True, 'linear': 0., 'angular': 0.},
                       'control': {'armed': False, 'command_epoch': 7},
                       'esp32': {'telemetry': {k: {'available': True, 'age_sec': .05, 'value': 0.}
                                              for k in ('pwm_left','pwm_right','rpm_left','rpm_right')}}}
        self.meta = {'available': True, 'source': 'live', 'width': 464, 'height': 259,
                     'resolution': .05, 'backend_id': 'TEST_ONLY_API_BOOT'}
        self.fail_api_after = False

        def get(endpoint):
            if endpoint == 'status': return copy.deepcopy(self.status)
            if endpoint == 'map/meta': return copy.deepcopy(self.meta)
            if endpoint == 'navigation/evidence':
                if self.fail_api_after and self.registry.read_bytes()!=self.original:
                    raise OSError('TEST_ONLY API unavailable after commit')
                return self.cat.manifest(self.m.MAP_SHA, self.registry, self.root)
            raise AssertionError('Unexpected API route '+endpoint)

        self.p = self.m.Provisioner(self.root, self.out, self.cat, get, lambda: self.now)

    def confirmation(self, kind='apply'):
        return {'kind': kind, 'operator': 'totet', 'input_method': 'foreground_terminal',
                'phrase': self.m.APPLY_PHRASE if kind=='apply' else self.m.ROLLBACK_PHRASE,
                'confirmed_at_unix': self.now, 'confirmed_at_utc': 'TEST_ONLY_TIMESTAMP',
                'uid': os.getuid(), 'tty': 'TEST_ONLY_TTY'}

    def test_readonly_inspect_does_not_change_registry(self):
        result = self.p.inspect()
        self.assertEqual(result['manifest']['entries']['map_environment_verified']['status'], 'PARTIAL')
        self.assertEqual(self.registry.read_bytes(), self.original)

    def test_no_confirmation_no_write(self):
        before = self.p.inspect()
        with self.assertRaises(ValueError): self.p.apply(before, {})
        self.assertEqual(self.registry.read_bytes(), self.original)

    def test_non_terminal_rejected(self):
        with patch.object(self.m.sys, 'stdin', io.StringIO(self.m.APPLY_PHRASE+'\n')):
            with self.assertRaises(ValueError): self.m.confirm_terminal('apply')

    def test_foreground_terminal_records_exact_direct_confirmation(self):
        class Terminal(io.StringIO):
            def isatty(self): return True
            def fileno(self): return 0
        reader=Terminal(self.m.APPLY_PHRASE+'\n'); writer=Terminal()
        with patch.object(self.m.sys,'stdin',reader),patch.object(self.m.sys,'stdout',writer),\
                patch.object(self.m.os,'tcgetpgrp',return_value=os.getpgrp()),\
                patch.object(self.m.os,'ttyname',return_value='TEST_ONLY_TTY'):
            confirmation=self.m.confirm_terminal('apply')
        self.assertEqual(confirmation['phrase'],self.m.APPLY_PHRASE)
        self.assertEqual(confirmation['input_method'],'foreground_terminal')
        self.assertIn(self.m.MAP_SHA,writer.getvalue())
        self.assertEqual(self.registry.read_bytes(),self.original)

    def test_expired_confirmation_or_new_goal_prevents_commit(self):
        before=self.p.inspect(); confirmation=self.confirmation(); confirmation['confirmed_at_unix']-=61
        with self.assertRaises(ValueError): self.p.apply(before,confirmation)
        self.status['active_goal']={'TEST_ONLY_NEW_GOAL':True}
        with self.assertRaises(ValueError): self.p.apply(before,self.confirmation())
        self.assertEqual(self.registry.read_bytes(),self.original)

    def test_wrong_phrase_no_write(self):
        before = self.p.inspect(); confirmation = self.confirmation(); confirmation['phrase'] = 'yes'
        with self.assertRaises(ValueError): self.p.apply(before, confirmation)
        self.assertEqual(self.registry.read_bytes(), self.original)

    def test_changed_registry_after_confirmation_is_rejected(self):
        before = self.p.inspect(); self.doc['policy_id'] = 'TEST_CONCURRENT_EDIT'
        self.registry.write_text(json.dumps(self.doc)); current = self.registry.read_bytes()
        with self.assertRaises(ValueError): self.p.apply(before, self.confirmation())
        self.assertEqual(self.registry.read_bytes(), current)

    def test_active_goal_or_motion_or_stale_tf_is_rejected(self):
        for change in ('goal', 'velocity', 'tf', 'pwm', 'amcl'):
            with self.subTest(change=change):
                old = copy.deepcopy(self.status)
                if change=='goal': self.status['active_goal']={'TEST_ONLY':True}
                if change=='velocity': self.status['velocity']['linear']=.01
                if change=='tf': self.status['pose']['timestamp']=self.now-2
                if change=='pwm': self.status['esp32']['telemetry']['pwm_left']['value']=1
                if change=='amcl': self.status['localization_state']='WAITING_FOR_INITIAL_POSE'
                with self.assertRaises(ValueError): self.p.inspect()
                self.status=old

    def test_map_fingerprint_mismatch_is_rejected(self):
        path=(self.root/self.m.MAP_REL).with_suffix('.pgm'); path.write_bytes(path.read_bytes()+b'changed')
        with self.assertRaises(ValueError): self.p.inspect()

    def test_bad_existing_evidence_sha_is_rejected(self):
        self.doc['common']['odometry_validated']['sha256']='0'*64
        self.registry.write_text(json.dumps(self.doc))
        with self.assertRaises(ValueError): self.p.inspect()

    def test_apply_updates_one_map_only_preserves_history_and_verifies_six(self):
        before=self.p.inspect(); run=self.p.apply(before,self.confirmation())
        after=json.loads(self.registry.read_text())
        self.assertEqual(after['common'],self.doc['common'])
        self.assertEqual(after['maps']['OTHER_TEST_MAP'],self.doc['maps']['OTHER_TEST_MAP'])
        self.assertEqual((run/'registry.before.json').read_bytes(),self.original)
        proof=json.loads((run/'operator_map_reacceptance.json').read_text())
        self.assertEqual(proof['operator_confirmation'],self.confirmation())
        self.assertEqual(proof['previous_decision']['record'],self.doc['maps'][self.m.MAP_SHA])
        self.assertFalse(proof['grants_motion']); self.assertFalse(proof['grants_approval'])
        record=after['maps'][self.m.MAP_SHA]
        self.assertEqual(record['sha256'],hashlib.sha256((run/'operator_map_reacceptance.json').read_bytes()).hexdigest())
        result=json.loads((run/'result.json').read_text())
        self.assertEqual(result['status'],'COMMITTED_VERIFIED_6_OF_6')

    def test_atomic_failure_before_replace_keeps_original(self):
        before=self.p.inspect()
        original_replace=os.replace
        def fail_registry(src,dst):
            if Path(dst)==self.registry: raise OSError('TEST_ONLY atomic failure')
            return original_replace(src,dst)
        with patch.object(self.cat.os,'replace',fail_registry):
            with self.assertRaises(OSError): self.p.apply(before,self.confirmation())
        self.assertEqual(self.registry.read_bytes(),self.original)

    def test_post_commit_api_failure_is_not_reported_as_success(self):
        before=self.p.inspect(); self.fail_api_after=True
        with self.assertRaises(RuntimeError): self.p.apply(before,self.confirmation())
        runs=list(self.out.glob('apply_*')); self.assertEqual(len(runs),1)
        result=json.loads((runs[0]/'result.json').read_text())
        self.assertEqual(result['status'],'COMMITTED_API_NOT_VERIFIED')
        self.assertNotEqual(self.registry.read_bytes(),self.original)

    def test_directory_fsync_error_after_replace_reports_write_uncertainty(self):
        before=self.p.inspect(); original_fsync=os.fsync
        def fail_config_directory(fd):
            if stat.S_ISDIR(os.fstat(fd).st_mode) and Path(os.readlink('/proc/self/fd/'+str(fd)))==self.registry.parent:
                raise OSError('TEST_ONLY directory fsync after replace')
            return original_fsync(fd)
        with patch.object(self.cat.os,'fsync',fail_config_directory):
            with self.assertRaises(OSError): self.p.apply(before,self.confirmation())
        run=next(self.out.glob('apply_*')); result=json.loads((run/'result.json').read_text())
        self.assertEqual(result['status'],'WRITE_ERROR_VERIFY_DISK')
        self.assertEqual(result['observed_registry_sha256'],result['expected_after_sha256'])
        self.assertEqual((run/'registry.before.json').read_bytes(),self.original)

    def test_rollback_restores_exact_bytes_and_retains_new_proof(self):
        run=self.p.apply(self.p.inspect(),self.confirmation())
        self.p.rollback(run,self.confirmation('rollback'))
        self.assertEqual(self.registry.read_bytes(),self.original)
        self.assertTrue((run/'operator_map_reacceptance.json').exists())

    def test_rollback_rejects_later_registry_change(self):
        run=self.p.apply(self.p.inspect(),self.confirmation())
        changed=self.registry.read_bytes()+b'\n'; self.registry.write_bytes(changed)
        with self.assertRaises(ValueError): self.p.rollback(run,self.confirmation('rollback'))
        self.assertEqual(self.registry.read_bytes(),changed)


if __name__=='__main__': unittest.main(verbosity=2)
