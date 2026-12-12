"""Local USD micro-unit budget ledger. Estimates are not provider invoices."""
import argparse, json, sqlite3, time
from datetime import datetime, timezone
from publication import Publication

MAX=10**12

def amount(n):
    if type(n) is not int or not 0<=n<=MAX: raise ValueError('invalid USD micro-unit amount')
    return n

def month(): return datetime.now(timezone.utc).strftime('%Y-%m')

def init(db):
    db.execute('CREATE TABLE IF NOT EXISTS budgets(period TEXT PRIMARY KEY, ceiling INTEGER NOT NULL, baseline INTEGER NOT NULL)')
    db.execute('CREATE TABLE IF NOT EXISTS cost_reservations(id TEXT PRIMARY KEY, period TEXT NOT NULL, estimate INTEGER NOT NULL, actual INTEGER, note TEXT)')

def configure(db,ceiling,baseline):
    amount(ceiling); amount(baseline)
    db.execute('BEGIN IMMEDIATE')
    try:
        db.execute('INSERT INTO budgets VALUES(?,?,?) ON CONFLICT(period) DO UPDATE SET ceiling=excluded.ceiling,baseline=excluded.baseline',(month(),ceiling,baseline))
        db.commit()
    except BaseException: db.rollback(); raise

def status(db):
    period=month(); row=db.execute('SELECT ceiling,baseline FROM budgets WHERE period=?',(period,)).fetchone()
    settled=db.execute('SELECT COALESCE(SUM(actual),0) FROM cost_reservations WHERE period=?',(period,)).fetchone()[0]
    pending=db.execute('SELECT COALESCE(SUM(estimate),0) FROM cost_reservations WHERE actual IS NULL').fetchone()[0]
    return dict(period=period,ceiling=row[0] if row else None,baseline=row[1] if row else None,settled=settled,pending=pending,available=row[0]-row[1]-settled-pending if row else None)

def admit(db,token,estimate):
    amount(estimate)
    if estimate==0: raise ValueError('positive conservative estimate required')
    s=status(db)
    if s['available'] is None or s['available']<estimate: return False
    db.execute('INSERT INTO cost_reservations VALUES(?,?,?,NULL,NULL)',(token,s['period'],estimate)); return True

def settle(db,token,actual,note):
    amount(actual)
    if not isinstance(note,str) or not note.strip(): raise ValueError('billing evidence note required')
    db.execute('BEGIN IMMEDIATE')
    try:
        if db.execute('SELECT state FROM publications WHERE id=?',(token,)).fetchone()!=('CLOSED',): raise ValueError('terminal reconciliation required')
        if db.execute('UPDATE cost_reservations SET actual=?,note=? WHERE id=? AND actual IS NULL',(actual,note,token)).rowcount!=1: raise ValueError('unknown or already settled reservation')
        db.commit()
    except BaseException: db.rollback(); raise

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',required=True);s=p.add_subparsers(dest='action',required=True)
    a=s.add_parser('configure');a.add_argument('ceiling',type=int);a.add_argument('baseline',type=int);a.add_argument('--operator-confirmed',action='store_true',required=True)
    a=s.add_parser('settle');a.add_argument('token');a.add_argument('actual',type=int);a.add_argument('note');s.add_parser('status')
    a=p.parse_args();pub=Publication(a.root)
    try:
        if a.action=='configure': configure(pub.db,a.ceiling,a.baseline)
        elif a.action=='settle': settle(pub.db,a.token,a.actual,a.note)
        print(json.dumps(status(pub.db),indent=2))
    finally: pub.close()
if __name__=='__main__': main()
