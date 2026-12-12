"""Local operator orchestration; never publishes or executes untrusted code."""
import json
from queue_review import review
from rounds import close_round

def prepare_round(workspace, project, round_id, owner, limit=10):
    """Seal intake and prepare compatible packages on the round base.

    Legacy intake can still submit independently; this is a trusted-operator
    pilot, not an enforcement boundary. A sealed round may be retried.
    """
    if not isinstance(owner,str) or not owner.strip():
        raise ValueError('operator required')
    with workspace.coordinator(project) as c:
        db=c.gate.db
        row=db.execute('SELECT base_sha,closed_at FROM integration_rounds WHERE id=?',(round_id,)).fetchone()
        if not row: raise ValueError('unknown round')
        base,closed=row
    if closed is None:
        close_round(workspace,project,round_id)
    result=workspace.prepare(project,base,owner,limit)
    return dict(round_id=round_id,base_sha=base,**result,
                publication_authorized=False,scope='local-only')

def inspect(workspace,project,round_id):
    """Expose durable local state for operator recovery, never a lease token."""
    with workspace.coordinator(project) as c:
        db=c.gate.db
        row=db.execute('SELECT base_sha,closed_at FROM integration_rounds WHERE id=?',(round_id,)).fetchone()
        if not row: raise ValueError('unknown round')
        members=db.execute('SELECT count(*) FROM round_members WHERE round_id=?',(round_id,)).fetchone()[0]
        batches=[dict(state=s,tree=t) for s,t in db.execute(
            'SELECT b.state,p.tree FROM batches b JOIN prepared p ON p.token=b.token WHERE p.base=? ORDER BY b.acquired',(row[0],))]
    return dict(round_id=round_id,base_sha=row[0],sealed=row[1] is not None,
                members=members,batches_on_base=batches,queue=review(workspace,project),
                publication_authorized=False)

def test_prepared(workspace,project,token,*,trusted_candidate=False,timeout=600):
    """Explicit opt-in for trusted code ONLY; existing runner is not sandboxed."""
    if trusted_candidate is not True:
        raise ValueError('isolated execution required for untrusted candidate')
    evidence=workspace.test(project,token,timeout)
    return dict(evidence=evidence,publication_authorized=False)
