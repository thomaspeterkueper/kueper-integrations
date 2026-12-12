"""Operator-only global publication ledger; no GitHub write credentials required."""
import argparse, json, os, re, sqlite3, time, uuid
from pathlib import Path
from github_evidence import GitHub, Policy, assess

class Publication:
    def __init__(self, root):
        root=Path(root); root.mkdir(parents=True,exist_ok=True,mode=0o700)
        self.db=sqlite3.connect(root/'publication.sqlite',timeout=15,isolation_level=None)
        self.db.execute('PRAGMA journal_mode=WAL')
        self.db.execute('''CREATE TABLE IF NOT EXISTS publications(id TEXT PRIMARY KEY,repo TEXT,pr INTEGER,head TEXT,base TEXT,started REAL,state TEXT,evidence TEXT)''')
        from cost import init
        init(self.db)
        self.db.execute('CREATE TABLE IF NOT EXISTS billing_hold (id INTEGER PRIMARY KEY CHECK(id=1), held INTEGER NOT NULL CHECK(held IN (0,1)), reason TEXT NOT NULL)')
        self.db.execute("INSERT OR IGNORE INTO billing_hold VALUES(1,1,'Explicit operator release required')")
    def close(self): self.db.close()
    def reserve(self,repo,pr,head,base,*,approved=False,estimate=None):
        if approved is not True: raise ValueError('explicit operator billing clearance required')
        if not re.fullmatch(r'[\w.-]+/[\w.-]+',repo) or type(pr)!=int or pr<1 or not all(re.fullmatch('[0-9a-f]{40}',x) for x in (head,base)): raise ValueError('invalid candidate')
        self.db.execute('BEGIN IMMEDIATE')
        try:
            if self.billing_status()['held']: return None
            now=time.time()
            if self.db.execute("SELECT 1 FROM publications WHERE state IN ('RESERVED','VERIFIED') OR started>?",(now-3600,)).fetchone(): return None
            token=uuid.uuid4().hex
            from cost import admit
            if estimate is None or not admit(self.db,token,estimate): return None
            self.db.execute('INSERT INTO publications VALUES(?,?,?,?,?,?,?,NULL)',(token,repo.lower(),pr,head,base,now,'RESERVED'))
            return token
        except BaseException:
            self.db.rollback(); raise
        finally:
            if self.db.in_transaction: self.db.commit()
    def billing_status(self):
        held,reason=self.db.execute('SELECT held,reason FROM billing_hold WHERE id=1').fetchone()
        return {'held':bool(held),'reason':reason}
    def set_billing_hold(self,held,reason,*,operator_confirmed=False):
        if operator_confirmed is not True or type(held) is not bool or not isinstance(reason,str) or not reason.strip():
            raise ValueError('explicit operator confirmation and reason required')
        self.db.execute('UPDATE billing_hold SET held=?,reason=? WHERE id=1',(int(held),reason))
        return self.billing_status()
    def candidate(self,token):
        row=self.db.execute('SELECT repo,pr,head,base,state FROM publications WHERE id=?',(token,)).fetchone()
        if not row: raise KeyError(token)
        return row
    def verify(self,token,policy,client_factory=GitHub):
        repo,pr,head,base,state=self.candidate(token)
        if state not in ('RESERVED','VERIFIED'): raise ValueError('inactive reservation')
        result=assess(client_factory(repo).collect(pr,head),head,base,policy)
        # Failure never releases the reservation automatically: remote jobs may still be running.
        changed=self.db.execute("UPDATE publications SET state=?,evidence=? WHERE id=? AND state IN ('RESERVED','VERIFIED')",('VERIFIED' if result['eligible_for_review'] else 'RESERVED',json.dumps(result),token)).rowcount
        if changed!=1: raise RuntimeError('reservation changed')
        return result
    def reconcile(self,token,*,operator_confirmed_terminal=False,reason=''):
        if operator_confirmed_terminal is not True or not reason.strip(): raise ValueError('manual reconciliation with reason required')
        return self.db.execute("UPDATE publications SET state='CLOSED',evidence=? WHERE id=? AND state IN ('RESERVED','VERIFIED')",(json.dumps({'operator_note':reason}),token)).rowcount==1
    def status(self):
        return [dict(zip(('id','repo','pr','head','base','started','state'),r)) for r in self.db.execute('SELECT id,repo,pr,head,base,started,state FROM publications ORDER BY started')]

def main():
    os.umask(0o077)
    p=argparse.ArgumentParser();p.add_argument('--root',required=True);s=p.add_subparsers(dest='action',required=True)
    a=s.add_parser('reserve');a.add_argument('repo');a.add_argument('pr',type=int);a.add_argument('head');a.add_argument('base');a.add_argument('--billing-cleared',action='store_true');a.add_argument('--estimate-microusd',type=int,required=True)
    a=s.add_parser('verify');a.add_argument('token');a.add_argument('policy');a=s.add_parser('reconcile');a.add_argument('token');a.add_argument('reason');a.add_argument('--terminal-confirmed',action='store_true');s.add_parser('status');s.add_parser('billing-status')
    for action in ('hold','release'):
        a=s.add_parser(action);a.add_argument('reason');a.add_argument('--operator-confirmed',action='store_true',required=True)
    a=p.parse_args();pub=Publication(a.root)
    try:
        if a.action=='reserve': result={'reservation':pub.reserve(a.repo,a.pr,a.head,a.base,approved=a.billing_cleared,estimate=a.estimate_microusd)}
        elif a.action=='verify':
            raw=json.loads(Path(a.policy).read_text());policy=Policy(tuple(map(tuple,raw['checks'])),tuple(map(tuple,raw.get('statuses',[]))))
            result=pub.verify(a.token,policy,lambda repo:GitHub(repo,os.environ.get('GITHUB_TOKEN')))
        elif a.action=='reconcile': result={'closed':pub.reconcile(a.token,operator_confirmed_terminal=a.terminal_confirmed,reason=a.reason)}
        elif a.action=='billing-status': result=pub.billing_status()
        elif a.action in ('hold','release'): result=pub.set_billing_hold(a.action=='hold',a.reason,operator_confirmed=a.operator_confirmed)
        else: result=pub.status()
        print(json.dumps(result,indent=2))
    finally: pub.close()
if __name__=='__main__': main()
