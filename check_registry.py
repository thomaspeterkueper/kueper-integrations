"""Advisory shared-runner planning. No execution, dispatch or merge authorization."""
import re

def _glob(pattern):
    """Restricted GitHub-style subset: literal characters, * and ** only."""
    if not isinstance(pattern,str) or not re.fullmatch(r'[A-Za-z0-9_./*-]+',pattern) or pattern.startswith('/') or '..' in pattern.split('/'):
        raise ValueError('unsupported path pattern')
    pieces=re.split(r'(\*\*|\*)',pattern)
    return re.compile('^'+''.join('.*' if p=='**' else '[^/]*' if p=='*' else re.escape(p) for p in pieces)+'$')

def plan(registry, event, changed_paths=None, *, branch=None):
    """Unknown paths, event or incomplete diff select all candidate checks.
    Caller must supply a complete diff including old names of renamed files.
    The manifest is trusted operator input; never use PR-provided policy.
    """
    if registry.get('schema')!=1 or not registry.get('checks'):
        raise ValueError('invalid registry')
    checks=registry['checks']
    ids=set()
    compiled=[]
    for c in checks:
        if not isinstance(c['id'],str) or not c['id'] or c['id'] in ids:
            raise ValueError('duplicate or invalid id')
        ids.add(c['id'])
        if not c['events'] or not c['argv'] or not all(isinstance(a,str) and a and '\x00' not in a for a in c['argv']):
            raise ValueError('invalid check')
        if not c['paths']: raise ValueError('missing trigger paths')
        compiled.append((c,[_glob(p) for p in c['paths']]))
    known=event in ('pull_request','push') and (event!='push' or branch=='main')
    complete=isinstance(changed_paths,list) and bool(changed_paths) and all(isinstance(p,str) and p and not p.startswith('/') and '\\' not in p and '..' not in p.split('/') for p in changed_paths)
    fallback=not known or not complete
    if not fallback:
        fallback=any(not any(g.fullmatch(p) for _,gs in compiled for g in gs) for p in changed_paths)
    selected=[]
    for c,gs in compiled:
        if fallback or (event in c['events'] and any(g.fullmatch(p) for p in changed_paths for g in gs)):
            selected.append(dict(id=c['id'],argv=c['argv'],setup=c['setup'],legacy_context=c['legacy_context']))
    return dict(checks=selected,conservative_fallback=fallback,publication_authorized=False,scope='advisory-only')
