"""Trusted local checkout executor and measured timing ledger. No cloud dispatch."""
import hashlib
import json
import sqlite3
import subprocess
import time
from pathlib import Path
from check_groups import group

def fingerprint(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':')).encode()).hexdigest()

class Timings:
    def __init__(self,path):
        self.db=sqlite3.connect(path)
        self.db.execute('CREATE TABLE IF NOT EXISTS check_timings(profile TEXT, kind TEXT, command TEXT, milliseconds INTEGER, exit_code INTEGER)')
    def close(self): self.db.close()
    def record(self,profile,kind,argv,ms,code):
        with self.db:
            self.db.execute('INSERT INTO check_timings VALUES(?,?,?,?,?)',(profile,kind,fingerprint(argv),ms,code))
    def estimate(self,profile,kind,argv):
        rows=self.db.execute('SELECT milliseconds FROM check_timings WHERE profile=? AND kind=? AND command=? AND exit_code=0 ORDER BY rowid DESC LIMIT 20',(profile,kind,fingerprint(argv))).fetchall()
        return max((r[0] for r in rows),default=None)

def estimate(plan,profiles,timings):
    """Unknown measurements remain unknown, not zero. No test dropping."""
    grouped=[]; separate=[]
    for g in plan['groups']:
        p=profiles[g['setup']]
        key=fingerprint(p)
        setup=timings.estimate(key,'setup',p['setup_argv']) if p['setup_argv'] else 0
        grouped.append(setup)
        for c in g['commands']:
            ms=timings.estimate(key,'check',c['argv'])
            grouped.append(ms)
            for _ in c['check_ids']: separate.extend([setup,ms])
    def total(xs): return sum(xs) if all(x is not None for x in xs) else None
    return dict(grouped_ms=total(grouped),separate_ms=total(separate),unknown_measurements=sum(x is None for x in grouped),publication_authorized=False)

def execute(registry,profiles,event,paths,checkout,timings,*,trusted=False,branch=None,timeout=600):
    """Run explicitly authorized trusted code only in an operator-owned disposable checkout.
    No sandbox: never run agent code or untrusted PRs here. No shell interpolation.
    """
    if trusted is not True: raise ValueError('trusted local checkout required')
    if type(timeout) is not int or not 1<=timeout<=1800: raise ValueError('invalid timeout')
    root=Path(checkout).resolve(strict=True)
    if not root.is_dir(): raise ValueError('checkout directory required')
    selected=group(registry,event,paths,branch=branch)
    # Validate all profiles before any execution.
    for g in selected['groups']:
        p=profiles[g['setup']]
        if p.get('trusted_local') is not True or not isinstance(p.get('environment_id'),str) or not p['environment_id']:
            raise ValueError('operator profile required')
        allowed=p['allowed_argv']
        for argv in [p['setup_argv']]+[c['argv'] for c in g['commands']]:
            if not isinstance(argv,list) or not all(isinstance(a,str) and a and '\x00' not in a for a in argv) or (argv and argv not in allowed):
                raise ValueError('command not in operator allowlist')
    results=[]
    def invoke(profile,kind,argv):
        start=time.monotonic()
        try:
            proc=subprocess.run(argv,cwd=root,stdin=subprocess.DEVNULL,timeout=timeout,check=False)
            code=proc.returncode
        except subprocess.TimeoutExpired: code=124
        except OSError: code=127
        ms=max(0,round((time.monotonic()-start)*1000))
        timings.record(fingerprint(profile),kind,argv,ms,code)
        return code,ms
    for g in selected['groups']:
        p=profiles[g['setup']]
        setup_code=invoke(p,'setup',p['setup_argv'])[0] if p['setup_argv'] else 0
        for c in g['commands']:
            code,ms=invoke(p,'check',c['argv']) if setup_code==0 else (None,None)
            results.append(dict(check_ids=c['check_ids'],legacy_contexts=c['legacy_contexts'],exit_code=code,elapsed_ms=ms,executed=code is not None))
    return dict(results=results,success=all(r['exit_code']==0 for r in results),publication_authorized=False,scope='trusted-local-only')
