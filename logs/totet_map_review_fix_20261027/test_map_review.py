"""Offline checks against actual read-only evidence code. Never import the API app."""
import ast
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
spec = importlib.util.spec_from_file_location('readonly_evidence_under_test', ROOT / 'mobile_app/backend/navigation_evidence.py')
catalog = importlib.util.module_from_spec(spec)
spec.loader.exec_module(catalog)
CAPTURE = json.loads((HERE / 'readonly_runtime.json').read_text())
MAP = CAPTURE['navigation/evidence']['data']['map_sha256']


class MapReviewContract(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        # TEST ONLY documents; never copy these into the production registry.
        fact = self.root / 'TEST_ONLY_fact.json'
        fact.write_text('{"TEST_ONLY": true, "grants_motion": false}')
        record = {'path': str(fact), 'sha256': hashlib.sha256(fact.read_bytes()).hexdigest(),
                  'ready_for_operator_attestation': True}
        self.document = {'version': 1, 'common': {k: dict(record) for k in catalog.KEYS if k != 'map_environment_verified'},
                         'maps': {MAP: {**record, 'map_sha256': MAP}}}
        self.registry = self.root / 'registry.json'

    def read(self):
        self.registry.write_text(json.dumps(self.document))
        return catalog.manifest(MAP, self.registry, self.root)

    def test_actual_current_map_is_partial_by_explicit_registry_decision(self):
        live = catalog.manifest(MAP)
        self.assertEqual(live, CAPTURE['navigation/evidence']['data'])
        record = live['entries']['map_environment_verified']
        self.assertEqual(record['status'], 'PARTIAL')
        self.assertIn('operator loại', record['missing_required_facts'][0])
        registry = json.loads(catalog.REGISTRY.read_text())
        self.assertIs(registry['maps'][MAP]['ready_for_operator_attestation'], False)

    def test_existing_evidence_hashes_are_real(self):
        for record in CAPTURE['navigation/evidence']['data']['entries'].values():
            self.assertEqual(hashlib.sha256(Path(record['path']).read_bytes()).hexdigest(), record['sha256'])

    def test_readers_and_browser_reload_cannot_promote_partial(self):
        self.document['maps'][MAP]['ready_for_operator_attestation'] = False
        for _ in range(3):
            self.assertEqual(self.read()['entries']['map_environment_verified']['status'], 'PARTIAL')

    def test_valid_test_record_is_eligible_but_not_a_grant(self):
        result = self.read()
        self.assertEqual(result['entries']['map_environment_verified']['status'], 'VALID')
        self.assertIs(result['grants_motion'], False)
        self.assertIs(result['grants_approval'], False)
        self.assertIs(result['entries']['map_environment_verified']['requires_operator_confirmation'], True)

    def test_wrong_map_cannot_reuse_old_approval(self):
        self.document['maps'][MAP]['map_sha256'] = '0' * 64
        self.assertEqual(self.read()['entries']['map_environment_verified']['status'], 'MISSING')

    def test_unregistered_map_has_no_fallback(self):
        self.document['maps']['old-map-only'] = self.document['maps'].pop(MAP)
        self.assertEqual(self.read()['entries']['map_environment_verified']['status'], 'MISSING')

    def test_bad_hash_is_missing(self):
        self.document['maps'][MAP]['sha256'] = '0' * 64
        self.assertEqual(self.read()['entries']['map_environment_verified']['status'], 'MISSING')

    def test_missing_file_is_missing(self):
        Path(self.document['maps'][MAP]['path']).unlink()
        self.assertEqual(self.read()['entries']['map_environment_verified']['status'], 'MISSING')

    def test_workspace_escape_is_denied(self):
        self.document['maps'][MAP]['path'] = str(ROOT / 'AGENTS.md')
        self.assertEqual(self.read()['entries']['map_environment_verified']['status'], 'MISSING')

    def test_registry_offers_no_http_write_or_sign_path(self):
        text = (ROOT / 'mobile_app/backend/agv_mobile_api.py').read_text()
        tree = ast.parse(text)
        declarations = []
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                for d in node.decorator_list:
                    if isinstance(d, ast.Call) and isinstance(d.func, ast.Attribute) and d.args and isinstance(d.args[0], ast.Constant):
                        if d.args[0].value == '/api/v1/navigation/evidence':
                            declarations.append(d.func.attr)
        self.assertEqual(declarations, ['get'])

    def test_production_and_protected_sources_unchanged(self):
        before = json.loads((HERE / 'production_before_sha.json').read_text())
        after = {p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest() for p in before}
        self.assertEqual(after, before)


if __name__ == '__main__':
    unittest.main(verbosity=2)
