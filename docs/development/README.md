# Development checkpoint

- v12: 81 tests verified in public GitHub CI.
- v13: 86 tests verified at d52c0cb36ba670457f360220c642474c9f07a5e5.
- v14 through v14.5: 109 tests verified at 86d19357d981f9d427edb71957178a5c166d882c, run 48956430483.
- v15.1: shared rounds, immutable membership and base pins.
- v15.2: explicit queued package supersession, preserving history; linked tasks/dependencies require reconciliation.
- v15.3: trusted local round controller, advisory inspection, explicit trusted-code test gate. 18 new tests since v14.5, not yet executed.
- Live schema metadata checked; no production task mutations or new resources. ECO registration pending (#168); NOXIA pilot #1524 not active.

Next: isolated execution and membership-enforced authenticated intake; shared base selection does not yet enforce a round boundary on legacy queue submissions. No automatic rebase or production admission.
