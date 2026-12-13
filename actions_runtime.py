"""Read-only Actions runtime audit. Rounded wall time is not a provider invoice."""
import argparse, json, os
from collections import defaultdict
from datetime import datetime
from github_evidence import GitHub

def instant(value):
    if not isinstance(value, str): raise ValueError('missing timestamp')
    t = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if t.utcoffset() is None: raise ValueError('timezone required')
    return t

def summarize(jobs):
    groups = defaultdict(lambda: dict(jobs=0, minutes=0, unknown=0, not_started=0))
    seen = set()
    for workflow, job in jobs:
        jid = job.get('id')
        if type(jid) is not int or jid < 1: raise ValueError('missing job identity')
        if jid in seen: raise ValueError('duplicate job identity')
        seen.add(jid)
        labels = job.get('labels') or []
        key = (workflow, ','.join(sorted(labels)) or 'unknown')
        row = groups[key]
        row['jobs'] += 1
        if job.get('status') != 'completed':
            row['unknown'] += 1
            continue
        if job.get('conclusion') == 'skipped':
            row['not_started'] += 1
            continue
        # A zero-step failure alone does not establish zero billed compute.
        if not job.get('runner_name'):
            row['unknown'] += 1
            continue
        try:
            delta = instant(job.get('completed_at')) - instant(job.get('started_at'))
            micros = (delta.days * 86400 + delta.seconds) * 1000000 + delta.microseconds
            if micros < 0: raise ValueError('negative duration')
        except (ValueError, TypeError, OverflowError):
            row['unknown'] += 1
            continue
        row['minutes'] += (micros + 59999999) // 60000000
    return [dict(workflow=w, labels=l, **v) for (w,l),v in
            sorted(groups.items(), key=lambda item: (-item[1]['minutes'], item[0]))]

def collect(client, run_ids):
    if len(set(run_ids)) != len(run_ids): raise ValueError('duplicate run ID')
    jobs = []
    for rid in run_ids:
        if type(rid) is not int or rid < 1: raise ValueError('invalid run ID')
        run = client.get(f'/actions/runs/{rid}')
        attempt = run.get('run_attempt')
        if type(attempt) is not int or not 1 <= attempt <= 100:
            raise ValueError('unknown attempt count')
        for n in range(1, attempt+1):
            for job in client.pages(f'/actions/runs/{rid}/attempts/{n}/jobs','jobs'):
                jobs.append((run.get('name') or str(rid), job))
        # Abort instead of silently missing a newly initiated retry.
        if client.get(f'/actions/runs/{rid}').get('run_attempt') != attempt:
            raise RuntimeError('attempt changed during collection')
    return summarize(jobs)

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('repo'); p.add_argument('run_ids', type=int, nargs='+')
    a = p.parse_args()
    print(json.dumps(collect(GitHub(a.repo, os.environ.get('GITHUB_TOKEN')), a.run_ids), indent=2))
if __name__ == '__main__': main()
