"""Offline workspace snapshots with SQLite backup API. Stop all writers first."""
from contextlib import closing
import argparse, hashlib, json, os, pathlib, re, shutil, sqlite3, tempfile

NAME=re.compile(r'(?:registry|publication|[a-f0-9]{64})\.sqlite')
def digest(p):
    with p.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest() if hasattr(hashlib,'file_digest') else hashlib.sha256(f.read()).hexdigest()
def check(p):
    with closing(sqlite3.connect(p.resolve().as_uri()+'?mode=ro',uri=True)) as db:
        if db.execute('PRAGMA integrity_check').fetchall()!=[('ok',)]: raise ValueError('invalid database')
def names(root):
    with closing(sqlite3.connect((root/'registry.sqlite').resolve().as_uri()+'?mode=ro',uri=True)) as db:
        return {'registry.sqlite'}|({'publication.sqlite'} if (root/'publication.sqlite').exists() else set())|{hashlib.sha256(n.encode()).hexdigest()+'.sqlite' for n, in db.execute('SELECT name FROM projects')}
def snapshot(root,dest):
    root,dest=pathlib.Path(root).resolve(),pathlib.Path(dest).resolve()
    if dest.exists() or dest.is_relative_to(root): raise ValueError('destination must be new and outside workspace')
    expected=names(root); dest.parent.mkdir(parents=True,exist_ok=True)
    stage=pathlib.Path(tempfile.mkdtemp(dir=dest.parent)); manifest={}
    try:
        for name in sorted(expected):
            src=root/name; out=stage/name
            if src.is_symlink() or not src.is_file(): raise ValueError('missing or unsafe database: '+name)
            with closing(sqlite3.connect(src.as_uri()+'?mode=ro',uri=True)) as a, closing(sqlite3.connect(out)) as b: a.backup(b)
            out.chmod(0o600); check(out); manifest[name]=digest(out)
        (stage/'manifest.json').write_text(json.dumps(manifest,sort_keys=True)); (stage/'manifest.json').chmod(0o600)
        stage.rename(dest)
    finally:
        if stage.exists(): shutil.rmtree(stage)
def restore(src,dest):
    src,dest=pathlib.Path(src).resolve(),pathlib.Path(dest).resolve()
    if dest.exists(): raise ValueError('restore destination must not exist')
    manifest=json.loads((src/'manifest.json').read_text())
    if not isinstance(manifest,dict) or not all(NAME.fullmatch(n) for n in manifest) or 'registry.sqlite' not in manifest: raise ValueError('invalid manifest')
    for n,h in manifest.items():
        p=src/n
        if p.is_symlink() or not p.is_file() or digest(p)!=h: raise ValueError('checksum mismatch')
        check(p)
    if set(manifest)!=names(src): raise ValueError('incomplete snapshot')
    dest.parent.mkdir(parents=True,exist_ok=True); stage=pathlib.Path(tempfile.mkdtemp(dir=dest.parent))
    try:
        for n in manifest: shutil.copyfile(src/n,stage/n); (stage/n).chmod(0o600)
        stage.rename(dest)
    finally:
        if stage.exists(): shutil.rmtree(stage)
if __name__=='__main__':
    os.umask(0o077); p=argparse.ArgumentParser(description=__doc__); p.add_argument('action',choices=['snapshot','restore']); p.add_argument('source'); p.add_argument('destination'); p.add_argument('--offline-confirmed',action='store_true',required=True); a=p.parse_args(); (snapshot if a.action=='snapshot' else restore)(a.source,a.destination)
