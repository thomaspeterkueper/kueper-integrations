"""Local integration ledger. All writers must use the same local SQLite database."""
import sqlite3, time, uuid, json, hashlib
from contextlib import contextmanager

class Gate:
    def __init__(self, path):
        self.db = sqlite3.connect(path, timeout=15, isolation_level=None)
        self.db.execute('PRAGMA journal_mode=WAL')
        self.db.executescript('''CREATE TABLE IF NOT EXISTS queue(id TEXT PRIMARY KEY, payload TEXT NOT NULL, state TEXT NOT NULL DEFAULT 'QUEUED');
        CREATE TABLE IF NOT EXISTS batches(token TEXT PRIMARY KEY, owner TEXT NOT NULL, acquired REAL NOT NULL, expires REAL NOT NULL, started REAL, state TEXT NOT NULL, sha TEXT, items TEXT NOT NULL, evidence TEXT);''')
    @contextmanager
    def tx(self):
        self.db.execute('BEGIN IMMEDIATE')
        try:
            yield
            self.db.execute('COMMIT')
        except BaseException:
            self.db.execute('ROLLBACK'); raise
    def enqueue(self, payload):
        for k in ('source','base_sha','patch_ref','paths','tests'):
            if k not in payload: raise ValueError('missing '+k)
        raw=json.dumps(payload,sort_keys=True,separators=(',',':'))
        key=hashlib.sha256(raw.encode()).hexdigest()
        with self.tx(): self.db.execute('INSERT OR IGNORE INTO queue(id,payload) VALUES(?,?)',(key,raw))
        return key
    def acquire(self, owner, items, ttl=900):
        if not items or len(set(items))!=len(items) or ttl<=0: raise ValueError('invalid batch')
        now=time.time(); token=uuid.uuid4().hex
        with self.tx():
            # Expired preparation can be recovered; started CI never auto-unlocks.
            self.db.execute("UPDATE batches SET state='EXPIRED' WHERE state='PREPARING' AND expires<=?",(now,))
            if self.db.execute("SELECT 1 FROM batches WHERE state IN ('PREPARING','CI_RUNNING','VERIFIED')").fetchone(): return None
            if self.db.execute('SELECT 1 FROM batches WHERE started>?',(now-3600,)).fetchone(): return None
            for item in items:
                if not self.db.execute("SELECT 1 FROM queue WHERE id=? AND state='QUEUED'",(item,)).fetchone(): raise ValueError('not queued')
            self.db.execute('INSERT INTO batches(token,owner,acquired,expires,started,state,sha,items) VALUES(?,?,?,?,NULL,\'PREPARING\',NULL,?)',(token,owner,now,now+ttl,json.dumps(items)))
        return token
    def start(self, token, sha):
        # Reserve before external dispatch. A crash requires manual reconciliation.
        if len(sha)!=40 or any(c not in '0123456789abcdef' for c in sha): raise ValueError('expected full commit SHA')
        now=time.time()
        with self.tx():
            if self.db.execute('SELECT 1 FROM batches WHERE started>?',(now-3600,)).fetchone(): return False
            return self.db.execute("UPDATE batches SET state='CI_RUNNING',started=?,sha=? WHERE token=? AND state='PREPARING' AND expires>?",(now,sha,token,now)).rowcount==1
    def record_result(self, token, sha, success, evidence):
        # Evidence must be independently validated by caller; this is a ledger, not CI authentication.
        if not evidence: raise ValueError('evidence required')
        with self.tx():
            return self.db.execute("UPDATE batches SET state=?,evidence=? WHERE token=? AND sha=? AND state='CI_RUNNING'",('VERIFIED' if success else 'FAILED',str(evidence),token,sha)).rowcount==1
    def merged(self, token, sha):
        with self.tx():
            row=self.db.execute("SELECT items FROM batches WHERE token=? AND sha=? AND state='VERIFIED'",(token,sha)).fetchone()
            if not row: return False
            for item in json.loads(row[0]): self.db.execute("UPDATE queue SET state='MERGED' WHERE id=?",(item,))
            self.db.execute("UPDATE batches SET state='MERGED' WHERE token=?",(token,)); return True
