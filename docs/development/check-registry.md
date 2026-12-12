# Advisory check registry v15.5-pre

Schema 1 lists check id, events, paths, argv, setup identity and legacy_context. The selector only produces a plan; it never runs commands, removes legacy jobs, or grants merge permission. Unknown paths or unavailable diffs select all registered candidates. Only a restricted glob subset is supported; no negative patterns, brace expansion, or full GitHub filter semantics. Main push and pull request are the only optimized events. Complete changed paths including rename source paths must come from a trusted source. The registry must be from trusted base configuration, not candidate code.

A registry is necessarily partial until all workflows are mapped; unregistered workflows remain authoritative. Setup labels are not evidence of equivalent toolchains. Required check names, event coverage and runtime equivalence must be independently verified before migration. Private project manifests belong in their own repository, not this public integration repository.

Last verified regression baseline: 132 tests, commit c7c5449f8021a1d2d4bf3fec002d5fc41176068d, run 48981996600. Eight new selector tests pending CI. No automated dispatch.
