# Review: `docs/unit-openapi.yaml` and the status API

**Does the PR touch `docs/unit-openapi.yaml`?** Run
`tools/openapi-example-check.py --repo src` and compare the failing-label set
against the base commit's, not just the count. The 7 known `/config`
failures are pre-existing; any other FAIL is a new example that violates its
own schema. Add `--required-hints` to also flag property descriptions that
imply always-present ("always present"/"is always"/"every response"/etc.)
while the property is missing from `required` (informational only; add
`--strict-hints` to fail the run on a hit). Needs PyYAML + jsonschema
(`python3 -c 'import yaml, jsonschema'`; if missing, `uv pip install pyyaml
jsonschema`).

## API width audits: read the emitter, not the struct

When checking OpenAPI integer widths against the server, trace each emitted member to its
expression in the emitter (`src/nxt_status.c` `nxt_conf_set_member_integer(...)` calls), not to a
same-named struct field: `connections.active` is `accepted - closed - idle` over `uint64_t` fields,
while the similarly named `active_requests` is `uint32_t` and feeds a different member. A name match
gave a wrong width on 2026-08-29 (#237 review); the expression audit found 7 × 64-bit, 4 × 32-bit.
