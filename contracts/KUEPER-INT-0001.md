# KUEPER-INT-0001 — Ecosystem Integration Contract (proposal)

Ecosystem owns project identity, governance, policies and cross-repository task format. Integration owns technical intake, patch storage, batching, test evidence, resource admission and publication coordination. Project repositories retain ownership of their domain code and data.

Exchange: stable project ID, external task ID, repository reference, base SHA, patch digest, explicit dependencies, policy version and status. Return candidate SHA/tree, evidence references, disposition and resource usage. Separate verified, merged, deployed and observed states. Do not copy private patches, secrets, budget figures or live operational logs to public repositories. Use authenticated private transport for runtime payloads. External task lifecycle follows the existing Ecosystem contract; this proposal creates no competing canonical registry.

Admission: fail closed on missing policy or billing clearance; no direct publication without exact-head required checks. Public CI tests generic synthetic fixtures only. Do not use private runners or production credentials for public jobs. Registration and actual runtime connectivity require separate acceptance. This document is a proposal, not an active integration.

## Local handoff implementation (proposal)
A trusted worker supplies a running task snapshot, registry snapshot, patch and explicit technical dependencies. The local adapter checks project/repository consistency and stores task UUID to queue ID links in the project database. Identical technical payloads share a queue entry. The adapter does not validate live leases, resolve task-bus dependencies, read or mutate Supabase, or authorize publication. A worker must independently verify its current claim before handoff and completion. Private state stays on the trusted host.

## Trusted worker bridge (proposal)
The bridge accepts an injected fresh authoritative reader and checks lease owner, token, expiration and explicit change permission. Local advisory reports expose linked queue states, never completion authority. Remote read and local write are not atomic; publication and completion require fresh independent validation. No live reader or remote lifecycle mutation is enabled. See docs/development/worker-bridge.md.
