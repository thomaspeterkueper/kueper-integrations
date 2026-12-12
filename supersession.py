"""Explicit operator-approved replacement of queued packages; no remote writes."""
import hashlib
import json
from datetime import datetime, timezone
from patch_validation import validate

def replace(workspace, project, old_id, new_base, patch, paths, *, actor, reason):
    """Preserve old package and evidence; validate replacement against new base.
    This is not an automatic rebase or proof of semantic equivalence.
    Linked ecosystem packages and dependent packages require separate reconciliation.
    """
    if not isinstance(actor,str) or not actor.strip() or not isinstance(reason,str) or not reason.strip():
        raise ValueError('operator and reason required')
    repo,_=workspace.project(project)
    actual=validate(repo,new_base,patch,paths)
    with workspace.coordinator(project) as c:
        db=c.gate.db
        ref=c.store.put(new_base,patch)
        with c.gate.tx():
            db.execute("""CREATE TABLE IF NOT EXISTS package_supersessions(
                old_id TEXT PRIMARY KEY, new_id TEXT NOT NULL, actor TEXT NOT NULL,
                reason TEXT NOT NULL, created_at TEXT NOT NULL)""")
            row=db.execute('SELECT payload,state FROM queue WHERE id=?',(old_id,)).fetchone()
            if not row: raise ValueError('unknown package')
            old=json.loads(row[0])
            payload=dict(old,base_sha=new_base,patch_ref=ref,paths=actual,tests=[])
            raw=json.dumps(payload,sort_keys=True,separators=(',',':'))
            new_id=hashlib.sha256(raw.encode()).hexdigest()
            prior=db.execute('SELECT new_id FROM package_supersessions WHERE old_id=?',(old_id,)).fetchone()
            if prior:
                if prior[0]!=new_id: raise ValueError('replacement already recorded')
                return new_id
            if row[1]!='QUEUED' or new_id==old_id:
                raise ValueError('only changed queued packages may be replaced')
            if old['base_sha']==new_base:
                raise ValueError('new base required')
            if old.get('depends_on'):
                raise ValueError('outgoing dependencies require reconciliation')
            for (items,) in db.execute("SELECT items FROM batches WHERE state IN ('PREPARING','CI_RUNNING','VERIFIED')"):
                if old_id in json.loads(items):
                    raise ValueError('package belongs to active batch')
            for (other,) in db.execute("SELECT payload FROM queue WHERE state='QUEUED' AND id<>?",(old_id,)):
                if old_id in json.loads(other).get('depends_on',[]):
                    raise ValueError('dependent package requires reconciliation')
            if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='ecosystem_links'").fetchone():
                if db.execute('SELECT 1 FROM ecosystem_links WHERE queue_id=?',(old_id,)).fetchone():
                    raise ValueError('ecosystem-linked package requires reconciliation')
            if db.execute('SELECT 1 FROM queue WHERE id=?',(new_id,)).fetchone():
                raise ValueError('replacement already exists independently')
            db.execute('INSERT INTO queue(id,payload) VALUES(?,?)',(new_id,raw))
            db.execute("UPDATE queue SET state='SUPERSEDED' WHERE id=?",(old_id,))
            db.execute('INSERT INTO package_supersessions VALUES(?,?,?,?,?)',(old_id,new_id,actor,reason,datetime.now(timezone.utc).isoformat()))
            return new_id
