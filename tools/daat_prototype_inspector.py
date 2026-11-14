#!/usr/bin/env python3
"""Strict reader-only inspection of DaAT 0.4.3 local proposal prototype.

This is NOT an owner-adopted importer or IK profile. It does not authenticate
reviewers, check source rights, run Kit, or assert KQ/KP/KA/KS mappings.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

FORMAT = 'daat.kristal-review-handoff/0.1.0-prototype'
RESULT = 'kristal.integration.daat-prototype-inspection/0.1.0-local'
STATE = 'offline_noncanonical_review_transfer_not_approved_ingress'
KEYS = {
    'format', 'state', 'source', 'preview_sha256', 'review_sha256',
    'reviewer_assertion_unverified', 'purpose', 'submitted_candidates',
    'submitted_count', 'unreviewed_count', 'rejected_or_deferred_count',
    'source_data_copied', 'recipient_roles', 'prohibited_effects',
    'required_admissions', 'owner_contract', 'owner_approval',
    'ik_ingress_approved', 'publication_authorized', 'handoff_sha256',
}
CANDIDATE_KEYS = {
    'candidate_id', 'evidence_id', 'source_anchor', 'source_sha256',
    'record_type', 'proposed_arketypes', 'external_identifiers_unreviewed',
    'review_reason', 'semantic_identity',
}
ROLES = [
    'Kristalizer (review proposal)',
    'diK (lexical/crosswalk proposals)',
    'Kristal Authoring Kit (separate approved admission)',
]
FORBIDDEN = ['mint_KQ_KP_KA_KS', 'activate', 'publish', 'write_owner_workspace']
ADMISSIONS = [
    'source_custody_permission', 'authenticated_reviewer',
    'reviewed_semantic_mapping', 'owner_adopted_versioned_contract',
    'exact_framework_and_kit_pins', 'receiving_owner_validation',
]
SHA = re.compile(r'[a-f0-9]{64}\Z')
ARK = re.compile(r'ARK-[0-9]{2}\Z')


class PrototypeRefused(ValueError):
    pass


def _pairs(items):
    result = {}
    for key, value in items:
        if key in result:
            raise PrototypeRefused('duplicate_json_key')
        result[key] = value
    return result


def load_json(path: Path, max_bytes: int = 1_048_576):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > max_bytes:
        raise PrototypeRefused('missing_linked_or_oversized_input')
    try:
        return json.loads(path.read_text(encoding='utf-8'), object_pairs_hook=_pairs,
                          parse_constant=lambda _: (_ for _ in ()).throw(PrototypeRefused('invalid_number')))
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise PrototypeRefused('invalid_json') from exc


def digest(obj) -> str:
    """DaAT-local JSON digest; NOT Kristal/JCS canonical commitment."""
    payload = json.dumps(obj, sort_keys=True, ensure_ascii=False,
                         separators=(',', ':'), allow_nan=False).encode('utf-8')
    return hashlib.sha256(payload).hexdigest()


def _assert_sha(value, name):
    if not isinstance(value, str) or not SHA.fullmatch(value):
        raise PrototypeRefused('invalid_' + name)


def inspect(packet: dict, *, expected_preview: str | None = None,
            expected_review: str | None = None) -> dict:
    if not isinstance(packet, dict) or set(packet) != KEYS:
        raise PrototypeRefused('unsupported_or_incomplete_prototype')
    if packet['format'] != FORMAT or packet['state'] != STATE:
        raise PrototypeRefused('wrong_profile_or_state')
    if (packet['owner_contract'] is not None or packet['owner_approval'] is not None or
            packet['ik_ingress_approved'] is not False or
            packet['publication_authorized'] is not False):
        raise PrototypeRefused('authority_claim_in_prototype')
    if packet['recipient_roles'] != ROLES or packet['prohibited_effects'] != FORBIDDEN or packet['required_admissions'] != ADMISSIONS:
        raise PrototypeRefused('required_boundary_guard_missing')
    if type(packet['source_data_copied']) is not bool:
        raise PrototypeRefused('invalid_source_data_flag')
    if packet['source_data_copied']:
        # Deliberately stricter than DaAT: this reader has NO source-byte rights grant.
        raise PrototypeRefused('raw_source_bytes_need_separate_custody_permission')
    if not isinstance(packet['source'], dict) or not {'kind','family_id','local_ref','manifest_sha256','rights'} <= set(packet['source']):
        raise PrototypeRefused('invalid_source_reference')
    _assert_sha(packet['source']['manifest_sha256'], 'source_manifest_sha256')
    for field in ('preview_sha256', 'review_sha256', 'handoff_sha256'):
        _assert_sha(packet[field], field)
    if (expected_preview is not None and packet['preview_sha256'] != expected_preview or
            expected_review is not None and packet['review_sha256'] != expected_review):
        raise PrototypeRefused('external_digest_pin_mismatch')
    if (not isinstance(packet['reviewer_assertion_unverified'], str) or
            not packet['reviewer_assertion_unverified'] or
            not isinstance(packet['purpose'], str) or not packet['purpose']):
        raise PrototypeRefused('missing_review_metadata')
    for field in ('submitted_count', 'unreviewed_count', 'rejected_or_deferred_count'):
        if type(packet[field]) is not int or packet[field] < 0:
            raise PrototypeRefused('invalid_count:' + field)
    offered = packet['submitted_candidates']
    if not isinstance(offered, list) or len(offered) != packet['submitted_count']:
        raise PrototypeRefused('candidate_count_mismatch')
    ids = set()
    for item in offered:
        if not isinstance(item, dict) or set(item) != CANDIDATE_KEYS or item['semantic_identity'] is not None:
            raise PrototypeRefused('canonical_or_undeclared_candidate_fields')
        if (not isinstance(item['candidate_id'], str) or not re.fullmatch(r'cand-[a-f0-9]{64}', item['candidate_id']) or
                not isinstance(item['evidence_id'], str) or not re.fullmatch(r'ev-[a-f0-9]{64}', item['evidence_id'])):
            raise PrototypeRefused('invalid_candidate_identity')
        _assert_sha(item['source_sha256'], 'candidate_source_sha256')
        if item['candidate_id'] in ids:
            raise PrototypeRefused('duplicate_candidate')
        ids.add(item['candidate_id'])
        if (not isinstance(item['source_anchor'], dict) or
                not {'kind', 'location'} <= item['source_anchor'].keys() or
                not isinstance(item['record_type'], str) or not item['record_type'] or
                not isinstance(item['proposed_arketypes'], list) or
                not all(isinstance(a, str) and ARK.fullmatch(a) for a in item['proposed_arketypes']) or
                not isinstance(item['external_identifiers_unreviewed'], dict) or
                not isinstance(item['review_reason'], str) or
                not 5 <= len(item['review_reason'].strip()) <= 1000):
            raise PrototypeRefused('invalid_candidate_source_or_review')
    body = {key: value for key, value in packet.items() if key != 'handoff_sha256'}
    if packet['handoff_sha256'] != digest(body):
        raise PrototypeRefused('handoff_sha256_mismatch')
    return {
        'schema': RESULT, 'status': 'local_shape_and_digest_checked_noncanonical',
        'format_seen': FORMAT, 'handoff_sha256': packet['handoff_sha256'],
        'candidate_count': len(ids), 'preview_sha256': packet['preview_sha256'],
        'review_sha256': packet['review_sha256'],
        'reviewer_authenticated': False, 'source_rights_verified': False,
        'owner_contract_adopted': False, 'kit_admission_approved': False,
        'canonical_kristal_created': False, 'published': False, 'activated': False,
        'network_used': False, 'owner_effects_executed': False,
        'blocks': ['requires_exact_preparation_and_review_verification',
                   'requires_authenticated_review_and_custody_permission',
                   'requires_owner_adopted_receiving_contract_and_bilateral_tests',
                   'requires_separate_kit_semantic_validation'],
    }


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('handoff', type=Path)
    p.add_argument('--expected-preview-sha', help='Independently pinned DaAT preview digest')
    p.add_argument('--expected-review-sha', help='Independently pinned review digest')
    args = p.parse_args(argv)
    try:
        for flag in (args.expected_preview_sha, args.expected_review_sha):
            if flag is not None:
                _assert_sha(flag, 'expected_digest')
        report = inspect(load_json(args.handoff), expected_preview=args.expected_preview_sha,
                         expected_review=args.expected_review_sha)
    except (PrototypeRefused, OSError, TypeError, KeyError, ValueError) as exc:
        p.exit(2, 'DaAT prototype REFUSED: ' + str(exc) + '\n')
    print(json.dumps(report, indent=2, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == '__main__':
    sys.exit(main())
