"""Trusted local worker bridge. No network, claim, completion or publication."""
from datetime import datetime, timezone
import hmac
import uuid
from ecosystem_adapter import submit

def handoff(workspace, registry, task_id, worker_id, lease_token, read_task,
            patch, paths, *, dependencies=(), isolate=False, clock=None):
    """read_task must fetch authoritative current state, not a cached snapshot.
    The trusted worker owns credentials. This check is not atomic with the
    remote lease; queued patches remain proposals, never publication authority.
    """
    task_id = str(uuid.UUID(task_id))
    token = str(uuid.UUID(lease_token))
    if not isinstance(worker_id, str) or not worker_id.strip():
        raise ValueError('worker identity required')
    task = read_task(task_id)
    if not isinstance(task, dict) or str(task.get('id')) != task_id:
        raise ValueError('task identity mismatch')
    if task.get('lease_owner') != worker_id or not hmac.compare_digest(
            str(task.get('lease_token', '')), token):
        raise ValueError('lease mismatch')
    expiry = datetime.fromisoformat(task['lease_expires_at'].replace('Z', '+00:00'))
    now = (clock or (lambda: datetime.now(timezone.utc)))()
    if expiry.tzinfo is None or now.tzinfo is None or expiry <= now:
        raise ValueError('expired or invalid lease')
    payload = task.get('payload')
    if not isinstance(payload, dict) or payload.get('allow_repository_changes') is not True:
        raise ValueError('repository changes not allowed')
    return submit(workspace, registry, task, patch, paths,
                  dependencies=dependencies, isolate=isolate)

def task_report(workspace, project, task_id):
    """Local advisory queue states only; never infer task completion."""
    task_id = str(uuid.UUID(task_id))
    with workspace.coordinator(project) as c:
        db = c.gate.db
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='ecosystem_links'").fetchone():
            rows = []
        else:
            rows = db.execute("SELECT q.id,q.state FROM ecosystem_links l JOIN queue q ON q.id=l.queue_id WHERE l.task_id=? ORDER BY q.id",(task_id,)).fetchall()
        return {'task_id':task_id,'project':project,
                'packages':[{'queue_id':k,'state':s} for k,s in rows],
                'scope':'local-advisory','completion_authorized':False}
