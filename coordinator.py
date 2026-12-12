"""Trusted local operator interface. No remote writes or CI dispatch."""
import argparse, hashlib, json, os, pathlib, subprocess, tempfile
from gate import Gate
from patch_store import PatchStore, consolidate
from planner import reserve

class Coordinator:
    def __init__(self, path):
        self.db_path=path; self.gate=Gate(path); self.store=PatchStore(path)
        self.gate.db.execute('CREATE TABLE IF NOT EXISTS prepared(token TEXT PRIMARY KEY, tree TEXT NOT NULL, patch BLOB NOT NULL, base TEXT NOT NULL)')
    def close(self):
        self.store.close(); self.gate.db.close()
    def submit(self, base, patch, source, paths, depends_on=(), isolate=False):
        ref=self.store.put(base,patch)
        return self.gate.enqueue(dict(source=source,base_sha=base,patch_ref=ref,paths=paths,tests=[],depends_on=list(depends_on),isolate=isolate))
    def prepare(self,repo,base,owner,limit=10,ttl=900):
        result=reserve(self.gate,self.store,repo,base,owner,limit,ttl)
        token=result['token']
        if token:
            c=result['combined']
            with self.gate.tx():
                self.gate.db.execute('INSERT INTO prepared VALUES(?,?,?,?)',(token,c['tree'],c['patch'],base))
        return {k:v for k,v in result.items() if k!='combined'} | {'tree':result['combined']['tree'] if result['combined'] else None}
    def status(self):
        return {'queue':[dict(id=k,state=s) for k,s in self.gate.db.execute('SELECT id,state FROM queue ORDER BY id')], 'batches':[dict(token=t,state=s,sha=h) for t,s,h in self.gate.db.execute('SELECT token,state,sha FROM batches ORDER BY acquired')]}
    def abandon(self,token):
        with self.gate.tx():
            return self.gate.db.execute("UPDATE batches SET state='ABANDONED' WHERE token=? AND state='PREPARING'",(token,)).rowcount==1
    def test(self,repo,token,command,timeout=600):
        # Operator only: candidate code executes with local user privileges.
        import time
        row=self.gate.db.execute("SELECT p.tree,p.patch,p.base FROM prepared p JOIN batches b ON b.token=p.token WHERE p.token=? AND b.state='PREPARING' AND b.expires>?",(token,time.time())).fetchone()
        if not row: raise ValueError('no active prepared batch')
        tree,patch,base=row
        if not command or not all(isinstance(s,str) and s for s in command): raise ValueError('operator command required')
        with tempfile.TemporaryDirectory() as tmp:
            dest=pathlib.Path(tmp)/'candidate'
            def git(*args,data=None):
                return subprocess.run(['git',*args],input=data,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True,timeout=60).stdout
            git('clone','--quiet','--no-local','--no-checkout','--',str(pathlib.Path(repo).resolve()),str(dest))
            git('-C',str(dest),'-c','core.hooksPath=/dev/null','checkout','--detach',base)
            git('-C',str(dest),'apply','--index','-',data=patch)
            if git('-C',str(dest),'write-tree').decode().strip()!=tree: raise ValueError('candidate tree mismatch')
            try:
                p=subprocess.run(command,cwd=dest,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=timeout,env={'PATH':os.environ.get('PATH','/usr/bin:/bin'),'HOME':tmp,'LANG':'C.UTF-8','GIT_CONFIG_NOSYSTEM':'1'})
                code,log=p.returncode,p.stdout
            except subprocess.TimeoutExpired as e: code,log=124,e.stdout or b''
            evidence={'tree':tree,'exit_code':code,'log_sha256':hashlib.sha256(log).hexdigest(),'scope':'local-only','executed':True}
            # Never grant remote merge approval from local execution.
            with self.gate.tx():
                self.gate.db.execute('CREATE TABLE IF NOT EXISTS local_runs(token TEXT, evidence TEXT, log BLOB)')
                self.gate.db.execute('INSERT INTO local_runs VALUES(?,?,?)',(token,json.dumps(evidence),log))
            return evidence

def main():
    p=argparse.ArgumentParser(); p.add_argument('--db',required=True); sub=p.add_subparsers(dest='action',required=True)
    s=sub.add_parser('submit'); s.add_argument('--base',required=True);s.add_argument('--patch',required=True);s.add_argument('--source',required=True);s.add_argument('--path',action='append',default=[]);s.add_argument('--depends-on',action='append',default=[]);s.add_argument('--isolate',action='store_true')
    s=sub.add_parser('prepare');s.add_argument('--repo',required=True);s.add_argument('--base',required=True);s.add_argument('--owner',required=True);s.add_argument('--limit',type=int,default=10)
    sub.add_parser('status');s=sub.add_parser('abandon');s.add_argument('token');s=sub.add_parser('test');s.add_argument('--repo',required=True);s.add_argument('--token',required=True);s.add_argument('command',nargs=argparse.REMAINDER)
    a=p.parse_args();os.umask(0o077);c=Coordinator(a.db)
    try:
        if a.action=='submit': r=c.submit(a.base,pathlib.Path(a.patch).read_bytes(),a.source,a.path,a.depends_on,a.isolate)
        elif a.action=='prepare': r=c.prepare(a.repo,a.base,a.owner,a.limit)
        elif a.action=='status': r=c.status()
        elif a.action=='abandon': r=c.abandon(a.token)
        else: r=c.test(a.repo,a.token,a.command[1:] if a.command[:1]==['--'] else a.command)
        print(json.dumps(r,indent=2))
    finally: c.close()
if __name__=='__main__': main()
