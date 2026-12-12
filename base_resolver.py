"""Immutable local task base pins. Trusted operator must refresh the remote first."""
import re
import subprocess
import uuid
from datetime import datetime, timezone

def _git(repo,*args):
    return subprocess.check_output(['git','-C',str(repo),*args],timeout=30,text=True).strip()

def _project(workspace,registry,task):
    project=task['target_project']
    matches=[p for p in registry['projects'] if p['id']==project and p.get('enabled',True)]
    if len(matches)!=1 or matches[0]['repository']!=task['repository']:
        raise ValueError('project mismatch')
    repo,_=workspace.project(project)
    expected=task['repository']
    if not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+',expected):
        raise ValueError('invalid repository')
    remote=_git(repo,'config','--get','remote.origin.url')
    allowed={f'https://github.com/{expected}',f'https://github.com/{expected}.git',
             f'git@github.com:{expected}.git',f'ssh://git@github.com/{expected}.git'}
    if remote not in allowed:
        raise ValueError('origin mismatch')
    return project,repo

def _table(db):
    db.execute("""CREATE TABLE IF NOT EXISTS ecosystem_base_pins(
        task_id TEXT PRIMARY KEY, repository TEXT NOT NULL, base_sha TEXT NOT NULL,
        source_ref TEXT NOT NULL, pinned_at TEXT NOT NULL)""")

def pin_base(workspace,registry,task,ref):
    """Call before development, using an independently authorized fresh task.
    Never silently replace a pin. No fetch, remote write or task mutation.
    """
    identity=str(uuid.UUID(task['id']))
    if task['status']!='running' or task.get('requires_owner_decision') is not False:
        raise ValueError('task not eligible')
    if task.get('payload',{}).get('allow_repository_changes') is not True:
        raise ValueError('repository changes not allowed')
    project,repo=_project(workspace,registry,task)
    if not isinstance(ref,str) or not ref.startswith('refs/remotes/origin/') or ref.endswith('/HEAD'):
        raise ValueError('explicit remote tracking ref required')
    _git(repo,'check-ref-format',ref)
    declared=task.get('base_sha')
    if declared is not None and not re.fullmatch('[0-9a-f]{40}',declared):
        raise ValueError('invalid declared base')
    with workspace.coordinator(project) as c:
        with c.gate.tx():
            db=c.gate.db
            _table(db)
            row=db.execute('SELECT repository,base_sha,source_ref FROM ecosystem_base_pins WHERE task_id=?',(identity,)).fetchone()
            if row:
                if row[0]!=task['repository'] or row[2]!=ref or (declared and row[1]!=declared):
                    raise ValueError('existing pin conflict')
                sha=row[1]
            else:
                sha=declared or _git(repo,'rev-parse','--verify',ref)
                if not re.fullmatch('[0-9a-f]{40}',sha) or _git(repo,'cat-file','-t',sha)!='commit':
                    raise ValueError('invalid commit')
                subprocess.run(['git','-C',str(repo),'merge-base','--is-ancestor',sha,ref],check=True,timeout=30)
                db.execute('INSERT INTO ecosystem_base_pins VALUES(?,?,?,?,?)',(identity,task['repository'],sha,ref,datetime.now(timezone.utc).isoformat()))
            if _git(repo,'cat-file','-t',sha)!='commit':
                raise ValueError('pinned commit unavailable')
    return sha

def resolve_pinned(workspace,registry,task):
    """Read only: admission never creates a late pin."""
    project,repo=_project(workspace,registry,task)
    identity=str(uuid.UUID(task['id']))
    with workspace.coordinator(project) as c:
        db=c.gate.db
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='ecosystem_base_pins'").fetchone():
            raise ValueError('base not pinned before development')
        row=db.execute('SELECT repository,base_sha FROM ecosystem_base_pins WHERE task_id=?',(identity,)).fetchone()
    if not row or row[0]!=task['repository']:
        raise ValueError('base not pinned before development')
    if task.get('base_sha') not in (None,row[1]):
        raise ValueError('declared base conflicts with pin')
    if _git(repo,'cat-file','-t',row[1])!='commit':
        raise ValueError('pinned commit unavailable')
    return row[1]
