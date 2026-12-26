# KUEPER Media Engine | offline production proof of concept

Version 0.1.0 · First draft and last revision: 2026-12-26 · Review-only.

Extension of [Semantic Media Engine #171](https://github.com/thomaspeterkueper/kueper-ecosystem/issues/171)
and [production concept PR #192](https://github.com/thomaspeterkueper/kueper-ecosystem/pull/192).
That PR and its project requests are still drafts, not accepted governance. The owner
requested this local proof of concept. `kueper-integrations/experiments/media-production/`
is a proposed incubation location, **not** a new production host, media authority or
canonical SME implementation. The existing `cost.py`, `gate.py` and `publication.py`
govern Git/CI, not media invoices or social publication; they are not modified.
The test-only simulated EUR ledger is not a second production budget. Before real paid
jobs, review the shared authority, billing hold, cross-provider reconciliation and deployment.

## Run locally

Requires Python 3.11+ with zoneinfo (Europe/Berlin), local FFmpeg/ffprobe with
libx264/drawtext/zoompan, and DejaVu Sans fonts at the paths in the script.
Verified against the installed Debian FFmpeg 7.1.6 and Python 3.12.16; no installs.
Use only reviewed binaries and an operator-owned local directory (not a network share).
No network transports, dynamic provider import, external media, paid API, credentials,
music, package downloads, background workers, uploads or deployment.

```sh
cd experiments/media-production
python3 -m unittest -v
python3 media_prototype.py quote
python3 media_prototype.py render ./pilot-output
python3 media_prototype.py sim-budget ./simulation-only.sqlite
```

Output folder must not exist. The fixed, locally generated fixture is a silent 20 s
fictional concept animatic: three original geometric shots, **not actual game footage**,
not canonical world design and not advertising ready. No user-provided files or
unpublished material are consumed. Final MP4 H.264 / 1080x1920 / 30 fps, VTT captions,
poster, source storyboard, shot PPMs/text and SHA-256 manifest. The render uses fixed
FFmpeg argument lists (no shell), generated local filenames, file-only input protocol,
controlled duration and codec, and unexpanded text. The demo has no network code;
this is not an operating-system sandbox for hostile binaries or files.

`quote` returns the only implemented provider, the offline procedural fixture (0 cents).
No remote adapter is implemented. No real provider/fallback can be enabled by config.
The manifest reports synthetic fixture rights and restricted/pending review, never a new
MED:L3 ID. The operator owns the private output directory and should not edit it while
reviewing. Failing renders leave an incomplete directory; never use it as a valid release.

## Review and cost gates

`review-intent` tests explicit local approval, artifact identity and channel/caption binding
using the current manifest and video SHA-256. It writes one exclusive review-intent file
and always returns `publication_allowed=false`; rights are pending and this is not an
authenticated signature, publish permission or moderation check. No publishing API exists.

```sh
python3 media_prototype.py review-intent ./pilot-output \
  --manifest-sha <sha256-of-manifest.json> --video-sha <sha256-of-preview.mp4> \
  --channel instagram --caption 'Fiktive Konzeptstudie' --confirmed
```

The Python `SimulationLedger` tests a single SQLite database (one trusted host):
3,000 EUR cents per Europe/Berlin month; integer conservative quotes; atomic admission,
pending reservations across months, idempotent lookups, conflict detection, explicit
terminal reconciliation, uncertainty hold, and overcharge reporting. All numbers are
fictional; actual API expenditure stays zero. Reserving does not authorize dispatch.
It neither connects to any provider nor exposes reservation/reconciliation CLI actions.
An overcharge after dispatch cannot be prevented by accounting alone; this is why
production needs hard provider limits and real invoice/rate verification. Multi-host
authentication, tamper-proof approvals, operator identity and real billing remain out
of scope. No automatic release on elapsed time. The existing Git/CI billing hold remains
untouched.

## Local validation

- 15 unittest cases pass: fixed fixture, timeline, provenance and input validation, zero
  external capability, parallel admission, duplicate and conflict handling, uncertainty
  hold, overcharge, confirmation and tamper checks.
- FFmpeg rendered full 20-second silent MP4; ffprobe checked one video stream, dimensions,
  codec, frame rate and duration. VTT and poster emitted; artifact hashes reread.
- Two local renders with identical fixture produced the same MP4 SHA-256 on this host
  (ledger-only code changed between runs; no cross-build reproducibility claim).
- Committed source only; generated preview and private output excluded from Git.
- No manual CI dispatch or remote paid-media call; standard repository checks may run.

Next review: decide the host for the shared SME production adapter; add read-only snapshot
adapters and authentic rights approval against existing KG MED:L3, before any real inputs.
No new work on NOXIA renderers or game data is required for this pilot. Publication remains
blocked and a separate human release decision is required.
