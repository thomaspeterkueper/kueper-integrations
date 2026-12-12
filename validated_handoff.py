"""Pilot entrypoint; validates actual patch before trusted lease handoff."""
from patch_validation import validate
from worker_bridge import handoff

def submit_validated(workspace, registry, task_id, worker_id, lease_token,
                     read_task, patch, paths, **kwargs):
    def checked_read(identity):
        task=read_task(identity)
        if not isinstance(task,dict) or task.get('id')!=identity:
            raise ValueError('task identity mismatch')
        repo,_=workspace.project(task['target_project'])
        validate(repo,task['base_sha'],patch,paths)
        # Re-read after Git work; reject any change relevant to admission.
        fresh=read_task(identity)
        if fresh!=task:
            raise ValueError('task changed during validation')
        return fresh
    return handoff(workspace,registry,task_id,worker_id,lease_token,
                   checked_read,patch,paths,**kwargs)
