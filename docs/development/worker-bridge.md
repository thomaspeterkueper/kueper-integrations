# Worker bridge — proposed pilot, not active

The trusted ECO worker supplies a fresh authoritative task reader, its current lease identity, a private patch and the registry snapshot. The bridge checks identity, owner, token, expiry and explicit repository-change permission before invoking the local handoff. No token is persisted by the bridge. The caller must enforce lease validity again before publication and completion; remote read and local write are not atomic. The reader is an injected interface, not a deployed database client.

The advisory report maps the task UUID to local queue states. It never completes a task, claims a lease, dispatches CI or authorizes a merge. Missing or unavailable authoritative state must prevent handoff. Production still requires an ECO-owned private reader, authenticated transport, actual Git base/path validation, isolation of candidate execution, revocation/reconciliation policy and exact-head publication checks.

Pilot: NOXIA #1524. Start with a synthetic task and patch; do not copy private repository payloads into public CI. A real pilot is blocked until ECO registration, private runtime and billing/required-check clearance are verified. No new cloud resources.
