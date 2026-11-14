# DaAT 0.4.3 prototype fixture (synthetic only)

This metadata-only example is generated from DaAT 0.4.3 local `prepare_handoff` with synthetic source selection, evidence and review. No original source bytes, KQ/KP identities, owner signatures, permissions or canonical Kristals are included. It is **not** an adopted receiving contract.

Read-only local check from the Integration Pack root:

```bash
python tools/daat_prototype_inspector.py examples/daat/metadata-only-proposal.example.json
```

Expected `status`: `local_shape_and_digest_checked_noncanonical`. All owner gates remain blocked.
