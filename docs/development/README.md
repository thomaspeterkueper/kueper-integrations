# Development checkpoint

- v12: 81 tests verified in public GitHub CI.
- v13: 86 tests verified at d52c0cb36ba670457f360220c642474c9f07a5e5.
- v14 through v14.5: 109 tests verified at 86d19357d981f9d427edb71957178a5c166d882c, run 48956430483. Worker bridge, reader, patch validation, base pins and queue review.
- v15.1: operator-controlled shared rounds, one active round per repository in the project database, immutable membership and base pins. Six new tests not yet executed. Closing a round prevents new assignments but does not publish or complete tasks. Operator must independently verify leases and remote freshness.
- Live schema metadata checked; no production task mutations or new resources. ECO registration pending (#168); NOXIA pilot #1524 not active.

Next: audited supersession, execution isolation, private worker transport. No automatic rebase or production admission yet.
