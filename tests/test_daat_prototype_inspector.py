"""A DaAT prototype can be inspected locally but never promoted into Kit authority."""
import copy
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest


SRC = Path(__file__).resolve().parents[1] / 'tools/daat_prototype_inspector.py'
SPEC = importlib.util.spec_from_file_location('daat_prototype_inspector', SRC)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def packet():
    p = {
        'format': MODULE.FORMAT,
        'state': MODULE.STATE,
        'source': {'kind': 'csv', 'family_id': 'generic_tabular', 'local_ref': 'source-001',
                   'manifest_sha256': 'a'*64, 'rights': {'status': 'needs_review'}},
        'preview_sha256': 'b'*64,
        'review_sha256': 'c'*64,
        'reviewer_assertion_unverified': 'reviewer-local-1',
        'purpose': 'Offline review of staged research candidates',
        'submitted_candidates': [{
            'candidate_id': 'cand-' + 'd'*64, 'evidence_id': 'ev-' + 'e'*64,
            'source_anchor': {'kind': 'row', 'location': '42'},
            'source_sha256': 'f'*64, 'record_type': 'person',
            'proposed_arketypes': ['ARK-01'],
            'external_identifiers_unreviewed': {'qid': 'Q42'},
            'review_reason': 'Candidate needs owner evaluation', 'semantic_identity': None,
        }],
        'submitted_count': 1, 'unreviewed_count': 0, 'rejected_or_deferred_count': 0,
        'source_data_copied': False, 'recipient_roles': MODULE.ROLES,
        'prohibited_effects': MODULE.FORBIDDEN,
        'required_admissions': MODULE.ADMISSIONS,
        'owner_contract': None, 'owner_approval': None,
        'ik_ingress_approved': False, 'publication_authorized': False,
    }
    p['handoff_sha256'] = MODULE.digest(p)
    return p


def reseal(p):
    p['handoff_sha256'] = MODULE.digest({k:v for k,v in p.items() if k != 'handoff_sha256'})


class DaATPrototypeTests(unittest.TestCase):
    def test_real_daat_043_generated_example_stays_compatible(self):
        source = Path(__file__).resolve().parents[1] / 'examples/daat/metadata-only-proposal.example.json'
        checked = MODULE.inspect(MODULE.load_json(source))
        self.assertEqual(checked['candidate_count'], 1)
        self.assertFalse(checked['kit_admission_approved'])
        self.assertFalse(checked['source_rights_verified'])

    def test_local_candidate_passes_without_owner_authority(self):
        r = MODULE.inspect(packet())
        self.assertEqual(r['candidate_count'], 1)
        self.assertFalse(r['owner_contract_adopted'])
        self.assertFalse(r['canonical_kristal_created'])
        self.assertFalse(r['published'])
        self.assertGreater(len(r['blocks']), 0)

    def test_pin_mismatch_refused(self):
        with self.assertRaisesRegex(MODULE.PrototypeRefused, 'external_digest_pin_mismatch'):
            MODULE.inspect(packet(), expected_review='f'*64)

    def test_changed_bytes_refused(self):
        p=packet();p['purpose']='Modified after review'
        with self.assertRaisesRegex(MODULE.PrototypeRefused, 'sha256_mismatch'):
            MODULE.inspect(p)

    def test_resealed_fake_approval_refused(self):
        p=packet();p['owner_approval']={'signed': True};reseal(p)
        with self.assertRaisesRegex(MODULE.PrototypeRefused, 'authority_claim'):
            MODULE.inspect(p)

    def test_resealed_semantic_identity_refused(self):
        p=packet();p['submitted_candidates'][0]['semantic_identity']='KQ1001';reseal(p)
        with self.assertRaisesRegex(MODULE.PrototypeRefused, 'canonical_or_undeclared'):
            MODULE.inspect(p)

    def test_raw_source_data_refused(self):
        p=packet();p['source_data_copied']=True;p['submitted_candidates'][0]['source_record_data_unverified']={'value': 'private'};reseal(p)
        with self.assertRaisesRegex(MODULE.PrototypeRefused, 'raw_source_bytes'):
            MODULE.inspect(p)

    def test_resealed_bad_arketype_and_duplicate_refused(self):
        p=packet();p['submitted_candidates'][0]['proposed_arketypes']=['KQ42'];reseal(p)
        with self.assertRaisesRegex(MODULE.PrototypeRefused, 'candidate_source_or_review'):
            MODULE.inspect(p)
        p=packet();p['submitted_candidates'].append(copy.deepcopy(p['submitted_candidates'][0]));p['submitted_count']=2;reseal(p)
        with self.assertRaisesRegex(MODULE.PrototypeRefused, 'duplicate_candidate'):
            MODULE.inspect(p)

    def test_duplicate_json_key_and_nan_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/'d.json'
            path.write_text('{"foo":1,"foo":2}',encoding='utf-8')
            with self.assertRaisesRegex(MODULE.PrototypeRefused, 'duplicate_json_key'):
                MODULE.load_json(path)
            path.write_text('{"x":NaN}',encoding='utf-8')
            with self.assertRaisesRegex(MODULE.PrototypeRefused, 'invalid_number'):
                MODULE.load_json(path)

    def test_reader_does_not_write_or_expose_source_record(self):
        p=packet()
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/'candidate.json'
            path.write_text(json.dumps(p),encoding='utf-8')
            before=set(Path(td).iterdir())
            r=MODULE.inspect(MODULE.load_json(path))
            self.assertEqual(before,set(Path(td).iterdir()))
            self.assertNotIn('source_anchor',json.dumps(r))
            self.assertNotIn('external_identifiers_unreviewed',json.dumps(r))


if __name__ == '__main__':
    unittest.main()
