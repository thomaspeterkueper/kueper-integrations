# NOXIA integration gate prototype
Python 3, standard library only. Run `python -m unittest -v`.
Use one shared local SQLite file on a single host; do not put WAL SQLite on a network share. Queue payloads reference durable patches, they do not store patch bytes. Exact payload deduplication only. All dispatchers must call acquire and start before launching CI; this prototype does not connect to GitHub or enforce repository rules. CI evidence is supplied by caller, not authenticated. A started batch or verified batch remains locked until explicitly reconciled; manual recovery tooling, access controls, audit of external merge and workflow dispatch integration are still required. No cloud changes. Do not use as production merge authorization.

## v2: read-only evidence adapter
Run `python -m unittest -v`. CLI: `python github_evidence.py OWNER/REPO PR HEAD_SHA BASE_SHA policy.json`. Supply a read-only GitHub token via GITHUB_TOKEN if required. Policy JSON example (illustrative IDs only): `{"checks":[[42,"unit"]],"statuses":[["vercel[bot]","Vercel"]]}`. Obtain actual required check names and trusted app IDs from repository rules before use. The adapter checks both head and base before and after collection, paginates evidence, and fails closed on missing, ambiguous, skipped or failed checks. It is an advisory review report, not a merge authorization. It does not discover branch protection, validate reviews, enforce deployment gates, or integrate with the SQLite state transition yet. The gate's original caller-provided evidence method remains untrusted. No external API tests executed locally. Never store credentials in the database or policy file.

## v3: persistent patch store and consolidation
`PatchStore(path).put(base_sha, git_diff_bytes)` stores patch bytes in SQLite (16 MiB limit), keyed by SHA-256 of base and content. `consolidate(repo, store, base_sha, keys)` applies patches in supplied order to an isolated temporary Git index and returns the combined binary-capable diff, tree SHA and patch digest. It rejects different bases, duplicate IDs, empty results and unappliable patches; it never pushes, commits or changes the actual index/worktree. Git objects may be written locally. Successful application is not semantic compatibility or test success. Use a trusted local repository and trusted patches, protect the database with filesystem permissions and backups; no secrets. Queue linkage, dependency ordering, access control, shared hosting and actual CI dispatch remain unimplemented. Tests use disposable real Git repositories.

## v4: dependency-aware batch planning
`plan(gate, store, repo, base, limit=10)` reads the local queue, orders explicit `depends_on` queue IDs before dependents, postpones missing dependencies, differing bases and incompatible patches, deduplicates identical patch references and returns a combined patch/tree plus reasons for deferral. `isolate: true` requests a separate batch (e.g. a risky migration). `reserve(..., owner, limit=10, ttl=900)` additionally uses the existing atomic SQLite gate to reserve the selected items; a null token does not authorize dispatch. Planning is deterministic by queue ID, greedy rather than optimal, and does not infer semantic dependencies or automatically rebase. Dependencies are immutable queue IDs; already merged IDs are treated as satisfied, subject to caller verification of the current base. All components still require a trusted shared local host. No CI launch, remote write, semantic test or production merge is performed. The caller must persist the resulting candidate, verify actual HEAD/base, and reconcile CI evidence; v2 evidence remains advisory. Run `python -m unittest -v` (31 tests).

## v5: conservative local test evidence cache
`Context` binds the full Git tree SHA and SHA-256 fingerprints of lockfiles, test configuration, runtime, database schema, security policy and suite identity. `TestCache` persists successful local evidence, expires entries within 24 hours, rejects missing fingerprints and invalidates a prior success on a reported failure. `review_plan` deduplicates exact contexts and returns RUN_LOCAL or REUSE_LOCAL. No partial-tree reuse: even documentation changes invalidate the full tree. Fingerprints and actual execution/log evidence are caller supplied, not independently authenticated; a trusted runner must generate them and verify the tested tree, environment and log. No test execution, remote CI substitution, automatic path selection or merge authorization. Cache is for deterministic local tests only; exclude external-state-dependent suites unless their complete inputs can be captured. Keep the local database private and backed up. Run `python -m unittest -v` (39 tests).

## v6: Local coordinator (operator pilot)

Python 3.10+ and Git required. All agents must use the same local database via a trusted operator. This is a CLI, not a network API. Example:

```sh
python coordinator.py --db /private/queue.db submit --base "$BASE" --patch change.diff --source issue-123 --path lib/example.ts
python coordinator.py --db /private/queue.db prepare --repo /srv/noxia --base "$BASE" --owner integration
python coordinator.py --db /private/queue.db status
python coordinator.py --db /private/queue.db test --repo /srv/noxia --token "$TOKEN" -- python -m unittest discover
python coordinator.py --db /private/queue.db abandon "$TOKEN"
python -m unittest discover -v
```

The test command runs against a temporary clone with the exact prepared tree verified before execution. Exit code, output and output digest persist in SQLite. Local success does not mark remote CI verified. The command is chosen by a trusted operator, never from submitted patch metadata. This is **not a security sandbox**: use a disposable isolated VM with no production credentials, restricted network and resource limits, and trusted code only. Do not expose the database or CLI to untrusted users. No automatic dispatch, merge, HTTP API, remote agent authentication, cache reuse in the coordinator, or deployment is implemented. An expired preparation can be recovered; started remote CI requires reconciliation. A crash between reservation and prepared-patch persistence requires expiry or manual abandon. Operator must serialize local test runs and avoid abandoning an active local test. Database backup should use SQLite backup API, not copy a live WAL database. 43 local tests passed, including 4 coordinator tests with actual temporary Git repositories.

## v7 — multi-project workspace (Linux)

`workspace.py` registers operator-owned local repositories and fixed test commands. Each registered project gets its own SQLite ledger, patches, prepared batches and local logs. A shared Linux `flock` serializes test execution for cooperating workspace processes. Project aliases pointing at the same resolved repository path are rejected; distinct clones of the same upstream are not detected. Dependencies are project-local. The existing per-project hourly gate remains unchanged; there is no cross-project remote CI quota or dispatcher.

Example (paths illustrative; run as an unprivileged trusted operator):

```sh
python workspace.py --root /srv/kueper-workspace register noxia /srv/repos/noxiagame '["pnpm","run","test:unit"]'
python workspace.py --root /srv/kueper-workspace register ssf /srv/repos/solarsciencefoundation '["pnpm","test"]'
python workspace.py --root /srv/kueper-workspace status
python workspace.py --root /srv/kueper-workspace submit noxia BASE_SHA change.patch ISSUE_ID --path src/example.ts
python workspace.py --root /srv/kueper-workspace prepare noxia BASE_SHA operator
python workspace.py --root /srv/kueper-workspace test noxia BATCH_TOKEN
```

Use actual base SHA, paths and token. Test dependencies need to be provisioned in the temporary candidate environment; command examples are not verified against real NOXIA/SSF. No remote writes or merge approvals. Do not expose this CLI or workspace files to untrusted agents. The lock is advisory, local, and only applies to workspace callers; a crashed parent may leave child processes running. Test code is not sandboxed. The v6 ledger and cache remain subject to their existing limitations; no automatic migration of v6 ledgers. Back up using SQLite-aware tools rather than copying live database files. Run `python -m unittest discover -v`: 49 tests passed locally, including six new workspace tests using temporary Git repositories. No actual project registered or deployed.

## v8: restricted agent intake HTTP API (local pilot)

Start with `python agent_api.py --root /path/to/workspace --credentials /private/keys.json --port 8765`. Operator must first register projects using workspace.py. The credential file must be mode 0600; its JSON maps independently generated 64-character lowercase hex bearer tokens (generate with `secrets.token_hex(32)`) to objects `{"agent":"worker-name","projects":["noxia"]}`. Never commit credentials. Restart to rotate/revoke tokens. Only 127.0.0.1 is supported. Use an authenticated SSH tunnel or a trusted TLS reverse proxy for remote access; do not expose this development HTTP server directly to the internet.

Endpoints (Authorization: Bearer TOKEN):
- GET /v1/projects/noxia/status: queue IDs/states and batch states/SHAs, no local paths or batch tokens.
- POST /v1/projects/noxia/submit: JSON fields `base` (40-char commit SHA), `patch` (base64 Git diff), `source`, `paths` (array), optional `depends_on` (queue IDs), `isolate` (boolean). Caller identity is prepended to source. Response includes queue ID; identical submissions from same identity and metadata are idempotent. Admission does not attest patch validity or safety. No remote test, register, prepare, merge or command endpoint.

58 local tests passed, including nine new HTTP/authorization tests. Project scope is checked on each request. Request size and socket timeout are bounded, but rate limiting, quotas, paginated status, production-grade HTTP parsing, audit/rotation and independent code execution isolation remain outstanding. Use only with trusted agents; review all submitted patches before execution. A fixed operator test command is not a sandbox: candidate code can execute during tests. No cloud changes or deployments.

## v9 — operator-controlled selective local tests

`python workspace.py --root /path/to/state test-plan PROJECT TOKEN policy.json [--environment-file fingerprints.json]`

Policy example (commands are trusted operator configuration, not agent input):

```json
{"suites":{"docs":["python","-V"],"full":["python","-m","unittest","discover"],"guard":["git","diff","--check"]},"full":["full"],"always":["guard"],"rules":{"docs/":["docs"]}}
```

Example commands are illustrative, not a validated NOXIA policy. Actual paths are obtained from the prepared Git tree relative to its base; unknown paths fall back to full plus always suites. Rename detection is disabled to include both paths. Rules must be reviewed for cross-domain dependencies. Full and always commands must cover the required local checks. The first failing test stops the plan.

Cache is disabled by default. To enable it, provide operator-verified SHA-256 digests for exactly `lockfiles`, `configuration`, `runtime`, `schema`, and `security`. The suite identity includes policy, command, repository and name; the full Git tree is also part of the key. Fingerprints are not independently measured yet. Cache reuse never authorizes remote merging or substitutes for required GitHub checks. Local candidate code still executes as the operator account; use only trusted code until OS/container isolation is established. No remote API exposure for the operator test-plan command.

Regression: `python -m unittest discover -q` — 64 tests passed on 2026-12-12. No GitHub/Vercel operations were performed.

## v10 — Linux installation and offline backups

Pilot target: Debian/Ubuntu with systemd (LoadCredential support), Python 3.10+ and Git. Inspect `deploy/install.sh` then run `sudo sh deploy/install.sh`. It installs root-owned code and an unprivileged loopback-only intake service, but never starts or enables it. Create `/etc/kueper-integration/agents.json` as root, mode 0600, following v8 format. Register trusted repositories using `sudo -u kueper-intake python3 /opt/kueper-integration/workspace.py --root /var/lib/kueper-integration register ...`; initialize each ledger with the status command. Then `sudo systemctl enable --now kueper-intake` and inspect `systemctl status kueper-intake`. Operator CLI commands use the same service account for state access; never execute untrusted candidate code under that account. The service sandbox applies only to intake, not operator tests. Use an isolated disposable VM before testing externally supplied code. Do not expose port 8765 publicly.

Backups: stop the service and all operator/agent writers; verify no jobs are active. Run as the state owner with access to a private backup destination:

```
python3 /opt/kueper-integration/backup.py snapshot /var/lib/kueper-integration /private/backups/snapshot-001 --offline-confirmed
python3 /opt/kueper-integration/backup.py restore /private/backups/snapshot-001 /private/restore-test --offline-confirmed
```

The confirmation flag is an operator assertion, not an enforced lock. Snapshot includes registry and registered project SQLite files (patches, queues, evidence and cache); each is copied using SQLite backup API, integrity checked, hashed and published in a new directory. Restore validates all files and refuses existing destinations. It does not automatically replace live state. Git clones, credential configuration and remote CI state are not included; back those up separately, encrypted where appropriate, and reconcile active batch records before restarting. No scheduled backup yet: cross-database consistency requires quiescing all writers. Backup manifests detect accidental corruption, not malicious tampering. Keep backup directories private and use an independent encrypted copy.

Validation: 68 local tests passed, including four backup tests; shell syntax and systemd unit static verification passed. Installation and actual systemd service startup not performed on target hardware. No cloud calls.

## v11: Global publication admission (operator only)

`python publication.py --root /var/lib/kueper-integration status` lists the durable global ledger. `reserve OWNER/REPO PR HEAD BASE --billing-cleared` reserves a slot before any external action, only after the operator has confirmed billing recovery. All projects must use the same root. One reservation per rolling 60 minutes; unresolved reservations do not expire. `verify TOKEN POLICY.json` reads GitHub checks using the existing evidence adapter (optional read-only GITHUB_TOKEN); successful evidence is advisory, not merge authorization. `reconcile TOKEN 'reason' --terminal-confirmed` closes only after the operator independently confirms all remote activity is terminal and records its disposition. The time limit is measured from reservation, so perform any authorized remote initiation immediately after reserving; do not reuse an old reservation for a new dispatch. No automatic push, PR update, dispatch, merge or deployment. Local queue linkage and mandatory remote enforcement are not implemented. Direct GitHub writers can bypass this ledger. Branch protection, review requirements, trusted policy and live API behavior must be validated before enabling actual publication. Back up publication.sqlite along with the project registry and project databases. Local tests: 75 passed, mocked GitHub responses; Python reported existing unclosed SQLite connection warnings in the suite.

## v12 — local publication budget (operator-only)

The publication reservation and budget reservation now share one SQLite transaction.
No configured current UTC-month budget, missing/zero estimate, insufficient budget,
active publication, or rolling-hour limit means no admission. No provider changes
or automatic push/merge occur. Amounts are integer micro-USD (1 USD = 1,000,000).
Set an explicit monthly ceiling and a non-overlapping baseline of costs not already
recorded as settled reservations. These are operator inputs, not billing telemetry.
Unsettled estimates carry forward across months; settled costs are attributed to the
reservation month. Actual charges can exceed estimates; the ledger cannot cap the
provider invoice. Reconcile against provider invoices before relying on the totals.

Example only, NOT an approved budget:

```sh
python3 cost.py --root "$STATE" configure 20000000 0 --operator-confirmed
python3 cost.py --root "$STATE" status
python3 publication.py --root "$STATE" reserve owner/repo 123 HEAD_SHA BASE_SHA --billing-cleared --estimate-microusd 500000
# After independent terminal verification and publication reconcile:
python3 cost.py --root "$STATE" settle RESERVATION_TOKEN 450000 'invoice reference'
```

Existing v11 reservations remain in the publication ledger; reconcile them and include
untracked charges in the baseline. Do not initialize a fresh budget with a zero
baseline if provider costs already exist. Only operator-controlled local processes
may change budgets or settle costs. This is not a security boundary against an agent
with direct GitHub credentials. Backups now include publication.sqlite if present,
including budget and reservations. Stop all writers before snapshot/restore; keep
credentials, repositories and environment policy backed up separately.

Deployment pilot: use a dedicated Linux host and service identity; start with loopback
intake only. Do not execute agent-supplied code until isolated disposable test workers
are configured. Verify backup/restore, one local trusted patch, then read-only GitHub
checks. Keep cloud writes disabled until billing recovery and required-check policy
are confirmed. Provider cost ingestion, CPU/RAM telemetry, automatic routing and
remote agent enrollment remain future work.
