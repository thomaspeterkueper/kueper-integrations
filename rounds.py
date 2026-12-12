"""Operator-controlled shared development rounds. No CI or remote writes."""
import uuid
import re
from datetime import datetime, timezone
from base_resolver import _project, _git, _table

def _schema(db):
    _table(db)
    db.execute("""CREATE TABLE IF NOT EXISTS integration_rounds(
        id TEXT PRIMARY KEY, repository TEXT NOT NULL, source_ref TEXT NOT NULL,
        base_sha TEXT NOT NULL, opened_at TEXT NOT NULL, closed_at TEXT)""")
    db.execute("CREATE UNIQUE INDEX IF NOT EXISTS one_open_round ON integration_rounds(repository) WHERE closed_at IS NULL")
    db.execute("""CREATE TABLE IF NOT EXISTS round_members(
        task_id TEXT PRIMARY KEY, round_id TEXT NOT NULL REFERENCES integration_rounds(id))""")

def open_round(workspace,registry,project,repository,ref):
    _,repo=_project(workspace,registry,dict(target_project=project,repository=repository))
    if not isinstance(ref,str) or not ref.startswith('refs/remotes/origin/') or ref.endswith('/HEAD'):
        raise ValueError('explicit remote ref required')
    _git(repo,'check-ref-format',ref)
    with workspace.coordinator(project) as c:
        with c.gate.tx():
            db=c.gate.db; _schema(db)
            row=db.execute("SELECT id,source_ref,base_sha FROM integration_rounds WHERE repository=? AND closed_at IS NULL",(repository,)).fetchone()
            if row:
                if row[1]!=ref: raise ValueError('active round uses different ref')
                return dict(id=row[0],base_sha=row[2])
            sha=_git(repo,'rev-parse','--verify',ref)
            if not re.fullmatch('[0-9a-f]{40}',sha) or _git(repo,'cat-file','-t',sha)!='commit':
                raise ValueError('invalid base')
            ident=str(uuid.uuid4())
            db.execute("INSERT INTO integration_rounds VALUES(?,?,?,?,?,NULL)",(ident,repository,ref,sha,datetime.now(timezone.utc).isoformat()))
            return dict(id=ident,base_sha=sha)

def join_round(workspace,registry,task,round_id):
    """Trusted operator must verify live lease before calling."""
    identity=str(uuid.UUID(task['id']))
    if task['status']!='running' or task.get('requires_owner_decision') is not False or task.get('payload',{}).get('allow_repository_changes') is not True:
        raise ValueError('task not eligible')
    project,repo=_project(workspace,registry,task)
    with workspace.coordinator(project) as c:
        with c.gate.tx():
            db=c.gate.db; _schema(db)
            row=db.execute("SELECT repository,source_ref,base_sha,closed_at FROM integration_rounds WHERE id=?",(round_id,)).fetchone()
            if not row or row[0]!=task['repository'] or row[3] is not None:
                raise ValueError('no matching active round')
            repository,ref,sha,_=row
            if task.get('base_sha') not in (None,sha): raise ValueError('declared base conflict')
            if _git(repo,'cat-file','-t',sha)!='commit': raise ValueError('base unavailable')
            pin=db.execute("SELECT repository,base_sha,source_ref FROM ecosystem_base_pins WHERE task_id=?",(identity,)).fetchone()
            if pin and pin!=(repository,sha,ref): raise ValueError('existing pin conflict')
            membership=db.execute("SELECT round_id FROM round_members WHERE task_id=?",(identity,)).fetchone()
            if membership and membership[0]!=round_id: raise ValueError('task already assigned')
            db.execute("INSERT OR IGNORE INTO ecosystem_base_pins VALUES(?,?,?,?,?)",(identity,repository,sha,ref,datetime.now(timezone.utc).isoformat()))
            db.execute("INSERT OR IGNORE INTO round_members VALUES(?,?)",(identity,round_id))
            return sha

def close_round(workspace,project,round_id):
    """Stops new assignments, preserves pins and queued work; not CI completion."""
    with workspace.coordinator(project) as c:
        with c.gate.tx():
            _schema(c.gate.db)
            return c.gate.db.execute("UPDATE integration_rounds SET closed_at=? WHERE id=? AND closed_at IS NULL",(datetime.now(timezone.utc).isoformat(),round_id)).rowcount==1
