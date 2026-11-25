# Integration Pack — diK derived-view decision handoff `/0.2`

**Read-only coordination note, 24 November 2026.** The Pack continues to
use its exact Framework `11.0.0-draft.4` pin. Do not weaken
`verify_framework`, invoke Authoring Kit registration, or infer source
authority from `dik-job.json` integrity.

diK V5.11 source revisions may all be present without an authoritative
active revision. A reviewed *derived* selection now requires the profile
`dik.canonical-selection-decisions/0.2` and hashes for the state index,
registry, crosswalk, **inspected graph** and catalog. Older `/0.1` files
cannot be used for newly built derived selections. Do not infer a KQ/KP
from Wikidata Q/P or lexical text; keep `(namespace_id, id)` intact.

The Pack's `read-view` remains **derived** and the existing `tools/v11_handoff.py`
continues as a verification-only adapter; it does not ingest diK selection
files as a new normative input. Do not modify Kompiler, Konstellation,
historical overlays, immutable artifacts or release gates as a side effect.
