"""Local trusted-worker handoff; no task-bus calls or lifecycle mutations."""
import hashlib
import json
import re
import uuid


def submit(workspace, registry, task, patch, paths, *, dependencies=(), isolate=False):
    """Accept an operator-supplied snapshot and patch, not a claim or authorization."""
    task_id = str(uuid.UUID(task['id']))
    project = task['target_project']
    matches = [p for p in registry['projects'] if p['id'] == project and p.get('enabled', True)]
    if len(matches) != 1 or matches[0]['repository'] != task['repository']:
        raise ValueError('project mismatch')
    if task['status'] != 'running' or task.get('requires_owner_decision') is not False:
        raise ValueError('task not eligible for handoff')
    base = task['base_sha']
    if not re.fullmatch(r'[0-9a-f]{40}', base):
        raise ValueError('full base required')
    if not isinstance(patch, bytes) or not patch.startswith(b'diff --git '):
        raise ValueError('git patch required')
    if not isinstance(paths, list) or not paths or not all(isinstance(p,str) and p and not p.startswith('/') and '\\' not in p and '..' not in p.split('/') and '\x00' not in p for p in paths):
        raise ValueError('invalid paths')
    if type(isolate) is not bool or not all(isinstance(d,str) and re.fullmatch(r'[0-9a-f]{64}',d) for d in dependencies):
        raise ValueError('invalid technical dependencies')
    paths, dependencies = sorted(set(paths)), sorted(set(dependencies))
    with workspace.coordinator(project) as c:
        ref = c.store.put(base, patch)
        payload = dict(source='ecosystem-handoff',base_sha=base,patch_ref=ref,paths=paths,tests=[],depends_on=dependencies,isolate=isolate)
        raw = json.dumps(payload,sort_keys=True,separators=(',',':'))
        key = hashlib.sha256(raw.encode()).hexdigest()
        with c.gate.tx():
            c.gate.db.execute('CREATE TABLE IF NOT EXISTS ecosystem_links(task_id TEXT NOT NULL, queue_id TEXT NOT NULL REFERENCES queue(id), PRIMARY KEY(task_id,queue_id))')
            c.gate.db.execute('INSERT OR IGNORE INTO queue(id,payload) VALUES(?,?)',(key,raw))
            c.gate.db.execute('INSERT OR IGNORE INTO ecosystem_links VALUES(?,?)',(task_id,key))
        return {'task_id':task_id,'project':project,'queue_id':key,'patch_ref':ref}
