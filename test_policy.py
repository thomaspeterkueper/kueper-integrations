"""Operator-controlled local test planning. Remote gates remain mandatory."""
import hashlib,json,re,subprocess,time
from test_cache import Context,TestCache

def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True).encode()).hexdigest()

def changed_paths(repo,base,tree):
    # Disable rename detection so both old and new paths are accounted for.
    raw=subprocess.check_output(['git','-C',str(repo),'diff','--no-renames','--name-only','-z',base,tree,'--'],timeout=60)
    return [p.decode('utf-8','strict') for p in raw.split(b'\0') if p]

def select(paths,policy):
    suites=policy['suites']; full=policy['full']; always=policy.get('always',[])
    if not full or any(s not in suites for s in full+always): raise ValueError('invalid full/always suites')
    chosen=set(always)
    for path in paths:
        hits=[]
        for prefix, names in policy.get('rules',{}).items():
            if not prefix.endswith('/') or prefix.startswith('/') or '..' in prefix.split('/') or not names or any(n not in suites for n in names): raise ValueError('invalid rule')
            if path.startswith(prefix): hits.extend(names)
        if not hits: return sorted(set(full+always))
        chosen.update(hits)
    return sorted(chosen or set(full))

def run_plan(coordinator,repo,token,policy,environment=None,timeout=600):
    row=coordinator.gate.db.execute("SELECT p.tree,p.base FROM prepared p JOIN batches b ON b.token=p.token WHERE p.token=? AND b.state='PREPARING' AND b.expires>?",(token,time.time())).fetchone()
    if not row: raise ValueError('no active prepared batch')
    tree,base=row
    paths=changed_paths(repo,base,tree)
    # No caching unless operator explicitly supplies all external context digests.
    fields=('lockfiles','configuration','runtime','schema','security')
    if environment is not None and (set(environment)!=set(fields) or any(not isinstance(v,str) or not re.fullmatch('[0-9a-f]{64}',v) for v in environment.values())): raise ValueError('complete environment fingerprints required')
    cache=TestCache(coordinator.db_path)
    results=[]
    try:
        for name in select(paths,policy):
            command=policy['suites'][name]
            ctx=Context(tree=tree, suite=digest([name,command,policy,str(repo)]), **environment) if environment is not None else None
            hit=cache.lookup(ctx) if ctx else None
            if hit:
                results.append({'suite':name,'action':'REUSE_LOCAL','evidence':hit['evidence']})
                continue
            ev=coordinator.test(repo,token,command,timeout)
            if ctx: cache.record(ctx,ev['exit_code'],ev)
            results.append({'suite':name,'action':'RUN_LOCAL','evidence':ev})
            if ev['exit_code']!=0: break
        return {'tree':tree,'paths':paths,'results':results,'scope':'local-only','passed':all(x['evidence']['exit_code']==0 for x in results)}
    finally: cache.close()
