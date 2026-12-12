"""Validate proposed patch against a trusted local Git repository."""
import re
import subprocess
import tempfile
import os

def validate(repo, base, patch, paths):
    if not isinstance(base,str) or not re.fullmatch('[0-9a-f]{40}',base):
        raise ValueError('full base required')
    if not isinstance(patch,bytes) or not 0<len(patch)<=16*1024*1024:
        raise ValueError('invalid patch')
    if not isinstance(paths,list) or not paths or not all(isinstance(p,str) for p in paths):
        raise ValueError('declared paths required')
    with tempfile.TemporaryDirectory() as tmp:
        env=dict(os.environ,GIT_INDEX_FILE=os.path.join(tmp,'index'),GIT_NO_REPLACE_OBJECTS='1')
        def git(*args,data=None):
            p=subprocess.run(['git','-C',str(repo),'-c','core.hooksPath=/dev/null',*args],
                input=data,stdout=subprocess.PIPE,stderr=subprocess.PIPE,env=env,timeout=60)
            if p.returncode: raise ValueError('git validation failed: '+args[0])
            return p.stdout
        if git('cat-file','-t',base).strip()!=b'commit':
            raise ValueError('base must be commit')
        git('read-tree',base)
        git('apply','--cached','--check','-',data=patch)
        git('apply','--cached','-',data=patch)
        raw=git('diff','--cached','--name-only','--no-renames','-z',base,'--')
        actual={p.decode('utf-8','strict') for p in raw.split(b'\0') if p}
        if not actual or actual!=set(paths):
            raise ValueError('declared paths differ from actual patch')
        return sorted(actual)
