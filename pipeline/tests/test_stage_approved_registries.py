import copy
import json
import hashlib
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stage_approved_registries import prepare


class RegistryReviewTests(unittest.TestCase):
    def setUp(self):
        self.base = {
            'type': 'FeatureCollection', 'metadata': {'offsetsdb_date': '2026-06-01'},
            'features': [{'type': 'Feature', 'geometry': None, 'properties': {
                'id': 'OLD1', 'registry': 'Existing', 'precision': 'none', 'type': 'other'}}],
        }
        self.batch = [{'registry': 'Plan Vivo', 'id': 'EX1', 'title': 'Synthetic',
                       'country': 'Example country', 'status': 'Example status',
                       'source_url': 'https://www.planvivo.org/synthetic-example'}]
        self.digest = hashlib.sha256(json.dumps(self.batch).encode()).hexdigest()
        self.manifest = {'schema': 1, 'sha256': self.digest, 'approvals': {'Plan Vivo': {
            'allow_republication': True, 'approval_reference': 'synthetic-only'}}}

    def test_adds_unplaced_record_only_and_preserves_base(self):
        prior = copy.deepcopy(self.base)
        result, counts = prepare(self.base, self.batch, self.manifest, self.digest)
        self.assertEqual(self.base, prior)
        self.assertEqual(counts, {'Plan Vivo': 1})
        self.assertEqual(result['metadata']['projects'], 2)
        self.assertEqual(result['metadata']['unplaced'], 2)
        feature = result['features'][1]
        self.assertIsNone(feature['geometry'])
        self.assertEqual(feature['properties']['id'], 'PV:EX1')
        self.assertNotIn('issued', feature['properties'])

    def test_rejects_mismatched_batch_or_missing_clearance(self):
        with self.assertRaisesRegex(ValueError, 'mismatch'):
            prepare(self.base, self.batch, self.manifest, 'other')
        self.manifest['approvals']['Plan Vivo']['allow_republication'] = False
        with self.assertRaisesRegex(ValueError, 'approval'):
            prepare(self.base, self.batch, self.manifest, self.digest)

    def test_rejects_extra_fields_untrusted_links_and_duplicate_ids(self):
        row = self.batch[0]
        row['lat'] = 1
        with self.assertRaisesRegex(ValueError, 'fields'):
            prepare(self.base, self.batch, self.manifest, self.digest)
        del row['lat']
        official = row['source_url']
        for invalid in ['javascript:alert(1)', 'https://www.planvivo.org.evil.example/project',
                        'https://www.planvivo.org/a?q=private']:
            row['source_url'] = invalid
            with self.assertRaisesRegex(ValueError, 'provenance'):
                prepare(self.base, self.batch, self.manifest, self.digest)
        row['source_url'] = official
        with self.assertRaisesRegex(ValueError, 'duplicate'):
            prepare(self.base, self.batch * 2, self.manifest, self.digest)

    def test_cli_default_does_not_write_and_output_is_exclusive(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, data in [('base', self.base), ('batch', self.batch), ('permit', self.manifest)]:
                (root/name).write_text(json.dumps(data), encoding='utf-8')
            cmd = [sys.executable, str(Path(__file__).resolve().parents[1] / 'stage_approved_registries.py'),
                   '--base', str(root/'base'), '--approved-batch', str(root/'batch'),
                   '--permission-manifest', str(root/'permit')]
            r = subprocess.run(cmd, capture_output=True, text=True, check=True)
            self.assertNotIn('Synthetic', r.stdout)
            self.assertEqual(len(list(root.iterdir())), 3)
            with_out = cmd + ['--review-output', str(root/'new.review.json')]
            subprocess.run(with_out, capture_output=True, check=True)
            self.assertEqual((root/'new.review.json').stat().st_mode & 0o777, 0o600)
            self.assertNotEqual(subprocess.run(with_out, capture_output=True).returncode, 0)
            public = root/'public'
            public.mkdir()
            self.assertNotEqual(subprocess.run(cmd + ['--review-output', str(public/'new.review.json')],
                                               capture_output=True).returncode, 0)
