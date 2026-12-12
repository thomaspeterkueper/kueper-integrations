"""Conservative local test evidence cache. Never substitutes for required remote CI."""
import hashlib, json, sqlite3, time, re
from dataclasses import dataclass, asdict

@dataclass(frozen=True)
class Context:
    tree: str
    lockfiles: str
    configuration: str
    runtime: str
    schema: str
    security: str
    suite: str
    def key(self):
        if not re.fullmatch(r'[0-9a-f]{40}', self.tree):
            raise ValueError('full Git tree SHA required')
        for k,v in asdict(self).items():
            if k != 'tree' and not re.fullmatch(r'[0-9a-f]{64}', v):
                raise ValueError('missing or invalid fingerprint: '+k)
        return hashlib.sha256(json.dumps(asdict(self),sort_keys=True).encode()).hexdigest()

class TestCache:
    def __init__(self,path):
        self.db=sqlite3.connect(path,timeout=15)
        self.db.execute('CREATE TABLE IF NOT EXISTS local_test_cache (key TEXT PRIMARY KEY, created REAL NOT NULL, evidence TEXT NOT NULL)')
        self.db.commit()
    def record(self,context,exit_code,evidence):
        key=context.key()
        if type(exit_code) is not int or exit_code != 0:
            with self.db: self.db.execute('DELETE FROM local_test_cache WHERE key=?',(key,))
            return False
        if not isinstance(evidence,dict) or evidence.get('executed') is not True or not re.fullmatch(r'[0-9a-f]{64}',str(evidence.get('log_sha256',''))):
            raise ValueError('actual local execution evidence required')
        with self.db:
            self.db.execute('INSERT OR REPLACE INTO local_test_cache VALUES (?,?,?)',(key,time.time(),json.dumps(evidence,sort_keys=True)))
        return True
    def lookup(self,context,max_age=86400):
        if not 0 < max_age <= 86400: raise ValueError('invalid cache lifetime')
        row=self.db.execute('SELECT created,evidence FROM local_test_cache WHERE key=?',(context.key(),)).fetchone()
        if not row or not 0 <= time.time()-row[0] <= max_age: return None
        try:
            evidence=json.loads(row[1])
            if evidence.get('executed') is not True or not re.fullmatch(r'[0-9a-f]{64}',str(evidence.get('log_sha256',''))): return None
        except (ValueError,AttributeError): return None
        return {'scope':'local-only','created':row[0],'evidence':evidence}
    def close(self): self.db.close()

def review_plan(contexts,cache):
    """Deduplicate identical requested checks; unknown context must be resolved, not skipped."""
    result=[]; seen=set()
    for ctx in contexts:
        key=ctx.key()
        if key in seen: continue
        seen.add(key)
        hit=cache.lookup(ctx)
        result.append({'key':key,'suite':ctx.suite,'action':'REUSE_LOCAL' if hit else 'RUN_LOCAL','evidence':hit})
    return result
