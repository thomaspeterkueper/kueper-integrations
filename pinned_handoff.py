"""Opt-in pilot path for tasks with a previously pinned Git base."""
from base_resolver import resolve_pinned
from validated_handoff import submit_validated

def submit_pinned(workspace,registry,task_id,worker_id,lease_token,read_task,patch,paths,**kwargs):
    def read(identity):
        task=read_task(identity)
        if not isinstance(task,dict) or task.get('id')!=identity:
            raise ValueError('task identity mismatch')
        return dict(task,base_sha=resolve_pinned(workspace,registry,task))
    return submit_validated(workspace,registry,task_id,worker_id,lease_token,read,patch,paths,**kwargs)
