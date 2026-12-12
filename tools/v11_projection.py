#!/usr/bin/env python3
"""Native V11 graph-subset adapter (derived, private, read-only).

Input is already-selected namespace-qualified fragments, not an acquisition
engine or a replacement for canonical source states. Reuse the pinned validator.
No identity creation, mapping acceptance, state commitment or publication.
"""
from __future__ import annotations

from collections import defaultdict
from copy import deepcopy
import hashlib
import json

from v11_integration import IntegrationError, load_framework


def require(condition, message):
    if not condition:
        raise IntegrationError(message)


def serialized(value):
    """Deterministic physical serialization, explicitly NOT a logical commitment."""
    return (json.dumps(value, ensure_ascii=False, sort_keys=True,
                       separators=(',', ':'), allow_nan=False) + '\n').encode('utf-8')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def put(index, key, value):
    if key in index:
        require(index[key] == value, 'Conflicting source occurrence: ' + str(key))
    else:
        index[key] = deepcopy(value)


def dependencies(assertion):
    entities = {assertion['subject']}
    properties = {assertion['predicate']}
    for item in [assertion, *assertion.get('qualifiers', [])]:
        obj = item['object']
        if obj['kind'] == 'entity':
            entities.add(obj['id'])
        properties.add(item['predicate'])
    return entities, properties, set(assertion['sources'])


def project_documents(*, registry, graph, crosswalk, assertion_ids, validator):
    """Select exact KA occurrences from one V11 namespace, close registry refs.

    Inputs must already represent the source material; their validation does not
    establish semantic truth. Output has distinct artifact IDs, original semantic
    IDs and statuses, and no new canonical authority. Caller retains evidence and
    source artifact/snapshot pins outside these native documents.
    """
    validator.validate_documents(registry=registry, graph=graph,
                                 crosswalk=crosswalk, lexicons=[])
    ns = graph['namespace_id']
    index = {a['id']: a for a in graph['assertions']}
    selected = list(assertion_ids)
    require(bool(selected) and len(set(selected)) == len(selected), 'Empty or duplicate selection')
    require(set(selected) <= set(index), 'Selected KA unavailable in source graph')
    assertions = [deepcopy(index[k]) for k in sorted(selected)]
    entities, properties, sources = set(), set(), set()
    for a in assertions:
        e, p, s = dependencies(a)
        entities.update(e); properties.update(p); sources.update(s)
    identities = {r['id']: r for r in registry['identities']}
    needed = set(selected) | entities | properties | sources
    # Preserve all mapping decisions for each selected semantic identity. A
    # reviewed mapping must keep its referenced KS records (also registry closure).
    mappings = [deepcopy(m) for m in crosswalk['mappings']
                if m['local_ref']['id'] in entities | properties]
    for m in mappings:
        require(m['local_ref']['namespace_id'] == ns, 'Crosswalk namespace mismatch')
        needed.update(m.get('review', {}).get('evidence_refs', []))
    pending = list(needed)
    while pending:
        ident = pending.pop()
        require(ident in identities, 'Unresolved registry dependency: ' + ident)
        row = identities[ident]
        for ref in row.get('source_refs', []):
            require(ref in identities and identities[ref]['kind'] == 'source',
                    'Registry source dependency must be a declared KS: ' + ref)
        for ref in row.get('replaces', []) + row.get('source_refs', []):
            if ref not in needed:
                needed.add(ref); pending.append(ref)
    # IDs below identify derived files, not new KQ/KP/KA/KS identities. Hash is
    # a physical source fingerprint and selection recipe, never a state pin.
    fingerprint = sha(serialized({'registry': registry, 'graph': graph,
                                  'crosswalk': crosswalk, 'selection': sorted(selected)}))
    prefix = 'derived-projection-sha256:' + fingerprint
    result = {
        'graph': {'schema_version': '11.0', 'artifact_type': 'kristal_semantic_graph',
                  'namespace_id': ns, 'graph_id': prefix + ':graph',
                  'entities': sorted(entities), 'properties': sorted(properties),
                  'sources': sorted(sources), 'assertions': assertions},
        'registry': {'schema_version': '11.0', 'artifact_type': 'kristal_identity_registry',
                     'namespace_id': ns, 'registry_id': prefix + ':registry',
                     'identities': [deepcopy(identities[k]) for k in sorted(needed)]},
        'crosswalk': {**deepcopy(crosswalk), 'crosswalk_id': prefix + ':crosswalk',
                      'mappings': sorted(mappings, key=lambda m: m['mapping_id'])},
    }
    validator.validate_documents(registry=result['registry'], graph=result['graph'],
                                 crosswalk=result['crosswalk'], lexicons=[])
    return result


def project_fragments(fragments, *, framework):
    """Adapt bounded reader occurrences into native graph subsets per namespace.

    Each fragment carries `identity`, `assertion`, `identities`, `mappings`.
    No inference across namespaces, no external IDs as native identities. This
    function cannot recover omitted canonical metadata or source state pins.
    Conflicts, missing dependency records and duplicate occurrences fail closed.
    """
    validator, _, _ = load_framework(framework)
    groups = defaultdict(lambda: ({}, {}, {}))
    for row in fragments:
        ns = row['identity']['namespace_id']
        a = row['assertion']
        require(isinstance(ns, str) and bool(ns), 'Missing namespace')
        require(row['identity']['semantic_id'] == a['id'], 'KA identity mismatch')
        ass, ids, maps = groups[ns]
        require(a['id'] not in ass, 'Duplicate namespace-qualified assertion occurrence')
        put(ass, a['id'], a)
        for r in row['identities']:
            put(ids, r['id'], r)
        for m in row['mappings']:
            require(m['local_ref']['namespace_id'] == ns, 'Cross-namespace mapping')
            put(maps, m['mapping_id'], m)
    require(bool(groups), 'No native assertion fragments')
    result = {}
    for ns, (ass, ids, maps) in sorted(groups.items()):
        e, p, s = set(), set(), set()
        for a in ass.values():
            ae, ap, az = dependencies(a)
            e.update(ae); p.update(ap); s.update(az)
        # Local artifact envelopes describe the observed fragments ONLY. Never
        # pretend these are the original graph/registry/crosswalk envelopes.
        local = 'observed-fragments-sha256:' + sha(serialized({'namespace': ns, 'assertions': ass, 'identities': ids, 'mappings': maps}))
        graph = {'schema_version':'11.0', 'artifact_type':'kristal_semantic_graph',
                 'namespace_id':ns, 'graph_id':local+':graph', 'entities':sorted(e),
                 'properties':sorted(p), 'sources':sorted(s),
                 'assertions':[ass[k] for k in sorted(ass)]}
        registry = {'schema_version':'11.0', 'artifact_type':'kristal_identity_registry',
                    'namespace_id':ns, 'registry_id':local+':registry',
                    'identities':[ids[k] for k in sorted(ids)]}
        crosswalk = {'schema_version':'11.0', 'artifact_type':'kristal_external_crosswalk',
                     'crosswalk_id':local+':crosswalk', 'mappings':[maps[k] for k in sorted(maps)]}
        result[ns] = project_documents(registry=registry, graph=graph,
            crosswalk=crosswalk, assertion_ids=list(ass), validator=validator)
    return result
