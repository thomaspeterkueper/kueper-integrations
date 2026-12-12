# Development checkpoint

- v12: 81 tests verified in public GitHub CI.
- v13: 86 tests verified at d52c0cb36ba670457f360220c642474c9f07a5e5.
- v14 through v14.4: worker lease checks, read-only reader, validated handoff, immutable base pins implemented; regression execution pending.
- v14.5: advisory queue review groups packages by base and reports declared path overlaps; regression execution pending. Overlap is not a Git conflict and disjoint paths do not guarantee semantic compatibility. Use existing planner for actual patch compatibility and reservation. No automatic rebase or supersession.
- Live schema metadata checked; existing tasks may lack base_sha. No production task mutations or new resources.
- ECO registration pending (#168); NOXIA pilot #1524 not active.

Next gate: run full suite on exact current commit, then ECO-owned least-privilege reader and isolated private runtime. Shared round-wide base assignment and audited rebase remain open.
