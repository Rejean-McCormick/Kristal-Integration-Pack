# Private V11 graph subsets — integration candidate

`tools/v11_projection.py` extends the existing pinned V11 reader. It selects
already-known KA identifiers; it does not replace Skope selection or Kompiler
ranking. It creates native graph, registry and crosswalk documents, with new
*artifact* IDs but unchanged namespace-qualified semantic IDs. The Framework
schemas and validators are unchanged. No state or authority is minted.

Two entry points:

- `project_documents(registry=..., graph=..., crosswalk=..., assertion_ids=...,
  validator=...)`: one source namespace, exact subset with dependency closure.
  Load the validator through `v11_integration.load_framework`.
- `project_fragments(fragments, framework=...)`: bounded, already selected reader
  fragments with `identity` (namespace_id, semantic_id), `assertion`,
  `identities`, `mappings`. Separate documents per namespace. The fragment
  envelopes are derived observations, not the original registry/graph envelopes.

The caller must keep original artifact/state references, provenance, source
records, evidence, dictionaries, applicability/qualification/Arketype artifacts
and coverage separately. The adapter checks native schemas and referential
closure for its three documents only. It cannot certify evidence availability,
review, complete semantic coverage, distribution rights, or a self-contained
Kristal state. Unqualified documentary proposals are not converted into KA.
Do not register output as canon or use it as a state pin. Derived artifact IDs
are physical fingerprints, not V9 logical commitments. No new exchange format.

Run the focused tests with the exact existing Framework pin:

```
KRISTAL_FRAMEWORK_ROOT=/path/to/Kristal-Framework python -m pytest -q tests/test_v11_projection.py tests/test_v11_integration.py
```

The downstream consumer must preserve missing/unavailable source state and
lexical coverage explicitly. BoKristal's demo reader is not a V11 consumer;
production distribution remains governed by its proposed exchange contract and
ADR 0005. This change does not adopt that contract or authorize publication.
