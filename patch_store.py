"""Durable content-addressed patches and isolated Git index validation."""
import hashlib, json, os, re, sqlite3, subprocess, tempfile

class PatchStore:
    def __init__(self, path):
        self.db = sqlite3.connect(path, timeout=15)
        self.db.execute('CREATE TABLE IF NOT EXISTS patches(id TEXT PRIMARY KEY, base TEXT NOT NULL, content BLOB NOT NULL)')
        self.db.commit()
    def put(self, base, content):
        if not re.fullmatch('[0-9a-f]{40}', base): raise ValueError('full base SHA required')
        if not isinstance(content, bytes) or not content or len(content)>16*1024*1024: raise ValueError('invalid patch size/type')
        key=hashlib.sha256(base.encode()+b'\0'+content).hexdigest()
        with self.db:
            self.db.execute('INSERT OR IGNORE INTO patches VALUES(?,?,?)',(key,base,content))
        return key
    def get(self,key):
        row=self.db.execute('SELECT base,content FROM patches WHERE id=?',(key,)).fetchone()
        if not row: raise KeyError(key)
        base,content=row
        if hashlib.sha256(base.encode()+b'\0'+content).hexdigest()!=key: raise ValueError('patch integrity failure')
        return base,content
    def close(self): self.db.close()

def consolidate(repo, store, base, keys):
    """Return combined patch and tree SHA; never update worktree, branch or real index."""
    if not re.fullmatch('[0-9a-f]{40}',base) or not keys or len(set(keys))!=len(keys): raise ValueError('invalid batch')
    with tempfile.TemporaryDirectory() as tmp:
        env=dict(os.environ,GIT_INDEX_FILE=os.path.join(tmp,'index'),GIT_NO_REPLACE_OBJECTS='1')
        def git(*args,data=None):
            p=subprocess.run(['git','-C',str(repo),'-c','core.hooksPath=/dev/null',*args],input=data,stdout=subprocess.PIPE,stderr=subprocess.PIPE,env=env,timeout=60)
            if p.returncode: raise ValueError('git '+args[0]+': '+p.stderr.decode(errors='replace')[:2000])
            return p.stdout
        git('read-tree',base)
        for key in keys:
            patch_base,patch=store.get(key)
            if patch_base!=base: raise ValueError('different base: rebase and revalidate separately')
            git('apply','--cached','--check','--whitespace=nowarn','-',data=patch)
            git('apply','--cached','--whitespace=nowarn','-',data=patch)
        combined=git('diff','--cached','--binary','--full-index','--no-ext-diff','--no-textconv',base,'--')
        if not combined: raise ValueError('empty combined change')
        tree=git('write-tree').decode().strip()
        return {'base':base,'items':list(keys),'tree':tree,'patch':combined,'patch_sha256':hashlib.sha256(combined).hexdigest()}
