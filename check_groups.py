"""Advisory grouping of explicitly reviewed, stateless checks."""
import re
from check_registry import plan

def group(registry,event,changed_paths=None,*,branch=None):
    selected=plan(registry,event,changed_paths,branch=branch)
    groups={}
    policies={c['id']:c for c in registry['checks']}
    for c in selected['checks']:
        policy=policies[c['id']]
        setup=c['setup']
        if not isinstance(setup,str) or not setup.strip():
            raise ValueError('setup identity required')
        # Labels alone are not authorization to share a mutable environment.
        shared=policy.get('share_setup') is True
        dedup=shared and policy.get('deduplicate') is True
        key=(setup,None if shared else c['id'])
        g=groups.setdefault(key,dict(setup=setup,shared=shared,commands=[],checks=[]))
        g['checks'].append(c['id'])
        argv=c['argv']
        if not isinstance(argv,list):
            raise ValueError('argv must be a list')
        match=next((x for x in g['commands'] if dedup and x['deduplicable'] and x['argv']==argv),None)
        if match is None:
            match=dict(argv=list(argv),check_ids=[],legacy_contexts=[],deduplicable=dedup)
            g['commands'].append(match)
        match['check_ids'].append(c['id'])
        match['legacy_contexts'].append(c['legacy_context'])
    result=list(groups.values())
    commands=sum(len(g['commands']) for g in result)
    count=len(selected['checks'])
    return dict(groups=result,selected_checks=count,planned_setups=len(result),
                planned_commands=commands,avoided_setups=count-len(result),
                avoided_commands=count-commands,
                conservative_fallback=selected['conservative_fallback'],
                scope='advisory-only',publication_authorized=False)
