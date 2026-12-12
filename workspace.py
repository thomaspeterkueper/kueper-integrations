"""Operator-only multi-project registry. Local test resource serialization; no remote writes."""
import argparse, contextlib, hashlib, json, os, pathlib, sqlite3, subprocess
from coordinator import Coordinator

class Workspace:
    def __init__(self, root):
        self.root=pathlib.Path(root).resolve(); self.root.mkdir(mode=0o700,parents=True,exist_ok=True)
        self.db=sqlite3.connect(self.root/'registry.sqlite',timeout=15,isolation_level=None)
        self.db.execute('CREATE TABLE IF NOT EXISTS projects(name TEXT PRIMARY KEY, repo TEXT UNIQUE NOT NULL, command TEXT NOT NULL)')
    def close(self): self.db.close()
    def register(self,name,repo,command):
        if not isinstance(name,str) or not name.strip() or len(name)>200: raise ValueError('invalid project')
        if not isinstance(command,list) or not command or not all(isinstance(x,str) and x for x in command): raise ValueError('invalid command')
        repo=str(pathlib.Path(repo).resolve())
        top=subprocess.check_output(['git','-C',repo,'rev-parse','--show-toplevel'],timeout=15,text=True).strip()
        if pathlib.Path(top).resolve()!=pathlib.Path(repo): raise ValueError('repository root required')
        self.db.execute('INSERT INTO projects VALUES(?,?,?)',(name,repo,json.dumps(command)))
    def project(self,name):
        row=self.db.execute('SELECT repo,command FROM projects WHERE name=?',(name,)).fetchone()
        if row is None: raise KeyError(name)
        return row[0],json.loads(row[1])
    @contextlib.contextmanager
    def coordinator(self,name):
        self.project(name)
        c=Coordinator(self.root/(hashlib.sha256(name.encode()).hexdigest()+'.sqlite'))
        try: yield c
        finally: c.close()
    @contextlib.contextmanager
    def compute_slot(self):
        # OS-held lock releases on normal exit or process death; Linux only.
        import fcntl
        with open(self.root/'compute.lock','a') as f:
            try: fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError: raise RuntimeError('compute slot busy') from None
            try: yield
            finally: fcntl.flock(f,fcntl.LOCK_UN)
    def submit(self,name,*args,**kwargs):
        with self.coordinator(name) as c: return c.submit(*args,**kwargs)
    def prepare(self,name,base,owner,limit=10):
        repo,_=self.project(name)
        with self.coordinator(name) as c: return c.prepare(repo,base,owner,limit)
    def test(self,name,token,timeout=600):
        repo,command=self.project(name)
        with self.compute_slot(),self.coordinator(name) as c: return c.test(repo,token,command,timeout)
    def test_plan(self,name,token,policy,environment=None,timeout=600):
        from test_policy import run_plan
        repo,_=self.project(name)
        with self.compute_slot(),self.coordinator(name) as c: return run_plan(c,repo,token,policy,environment,timeout)
    def status(self):
        result={}
        for (name,) in self.db.execute('SELECT name FROM projects ORDER BY name'):
            with self.coordinator(name) as c: result[name]=c.status()
        return result

def main():
    os.umask(0o077)
    p=argparse.ArgumentParser();p.add_argument('--root',required=True);s=p.add_subparsers(dest='action',required=True)
    a=s.add_parser('register');a.add_argument('name');a.add_argument('repo');a.add_argument('command_json')
    a=s.add_parser('submit');a.add_argument('name');a.add_argument('base');a.add_argument('patch');a.add_argument('source');a.add_argument('--path',action='append',default=[]);a.add_argument('--depends-on',action='append',default=[]);a.add_argument('--isolate',action='store_true')
    a=s.add_parser('prepare');a.add_argument('name');a.add_argument('base');a.add_argument('owner');a.add_argument('--limit',type=int,default=10)
    a=s.add_parser('test');a.add_argument('name');a.add_argument('token');a.add_argument('--timeout',type=int,default=600)
    a=s.add_parser('test-plan');a.add_argument('name');a.add_argument('token');a.add_argument('policy_file');a.add_argument('--environment-file');a.add_argument('--timeout',type=int,default=600)
    s.add_parser('status');a=s.add_parser('abandon');a.add_argument('name');a.add_argument('token')
    a=p.parse_args();w=Workspace(a.root)
    try:
        if a.action=='register': w.register(a.name,a.repo,json.loads(a.command_json));r={'registered':a.name}
        elif a.action=='submit': r=w.submit(a.name,a.base,pathlib.Path(a.patch).read_bytes(),a.source,a.path,a.depends_on,a.isolate)
        elif a.action=='prepare': r=w.prepare(a.name,a.base,a.owner,a.limit)
        elif a.action=='test': r=w.test(a.name,a.token,a.timeout)
        elif a.action=='test-plan': r=w.test_plan(a.name,a.token,json.loads(pathlib.Path(a.policy_file).read_text()),json.loads(pathlib.Path(a.environment_file).read_text()) if a.environment_file else None,a.timeout)
        elif a.action=='abandon':
            with w.coordinator(a.name) as c: r=c.abandon(a.token)
        else: r=w.status()
        print(json.dumps(r,indent=2))
    finally: w.close()
if __name__=='__main__': main()
