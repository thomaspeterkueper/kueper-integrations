"""Deterministic dependency-aware planner for the shared local ledger.
No network calls, dispatch or merge. All writers must use the same database.
"""
import json
from patch_store import consolidate


def plan(gate, store, repo, base, limit=10):
    if not isinstance(limit, int) or limit < 1:
        raise ValueError('positive package limit required')
    rows = {k: (json.loads(p), s) for k,p,s in gate.db.execute('SELECT id,payload,state FROM queue ORDER BY id')}
    chosen, deferred, visiting = [], {}, set()
    def visit(k):
        if k in chosen: return True
        if k in deferred: return False
        if k not in rows: return False
        p,s = rows[k]
        if s == 'MERGED': return True
        if s != 'QUEUED': deferred[k]='not queued'; return False
        if k in visiting: deferred[k]='dependency cycle'; return False
        if p['base_sha'] != base: deferred[k]='different base'; return False
        deps = p.get('depends_on', [])
        if not isinstance(deps,list) or any(not isinstance(d,str) for d in deps):
            deferred[k]='invalid dependencies'; return False
        visiting.add(k)
        try:
            for d in sorted(set(deps)):
                if not visit(d): deferred.setdefault(k,'blocked dependency '+d); return False
            if len(chosen)>=limit: deferred[k]='batch limit'; return False
            if p.get('isolate') or any(rows[i][0].get('isolate') for i in chosen):
                if chosen: deferred[k]='isolated change'; return False
            refs=[rows[i][0]['patch_ref'] for i in chosen]+[p['patch_ref']]
            # Different queue entries may reference identical patch bytes. Apply once.
            try: consolidate(repo,store,base,list(dict.fromkeys(refs)))
            except (ValueError, KeyError) as e: deferred[k]='patch unavailable or incompatible: '+str(e); return False
            chosen.append(k); return True
        finally: visiting.remove(k)
    for k in rows:
        if rows[k][1]=='QUEUED': visit(k)
    refs=list(dict.fromkeys(rows[i][0]['patch_ref'] for i in chosen))
    combined=consolidate(repo,store,base,refs) if refs else None
    return {'items':chosen,'deferred':deferred,'combined':combined}


def reserve(gate, store, repo, base, owner, limit=10, ttl=900):
    # Queue entries are immutable; acquire rechecks queued state and global lock
    # atomically. A concurrent planner can compute, but cannot reserve twice.
    result=plan(gate,store,repo,base,limit)
    if not result['items']: return dict(result,token=None)
    try: token=gate.acquire(owner,result['items'],ttl)
    except ValueError: token=None  # stale snapshot: next planning cycle re-reads queue
    return dict(result,token=token)
