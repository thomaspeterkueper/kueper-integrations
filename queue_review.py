"""Read-only operator review of queued work; never grants publication rights."""
import json
from itertools import combinations

def review(workspace, project):
    with workspace.coordinator(project) as c:
        rows=[(k,json.loads(p)) for k,p in c.gate.db.execute(
            "SELECT id,payload FROM queue WHERE state='QUEUED' ORDER BY id")]
    groups={}
    overlaps=[]
    for key,p in rows:
        groups.setdefault(p['base_sha'],[]).append(key)
    for (a,p),(b,q) in combinations(rows,2):
        paths=sorted(set(p['paths']) & set(q['paths']))
        if paths:
            overlaps.append(dict(left=a,right=b,paths=paths,
                same_base=p['base_sha']==q['base_sha'],
                identical_patch=p['patch_ref']==q['patch_ref']))
    return dict(project=project,groups=groups,overlaps=overlaps,
                scope='local-advisory',publication_authorized=False)
