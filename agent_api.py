"""Loopback-only intake API. Remote access requires a trusted TLS proxy or SSH tunnel."""
import argparse, base64, binascii, hmac, json, os, re, socket, sqlite3
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from workspace import Workspace

MAX_BODY = 24 * 1024 * 1024
HEX = re.compile(r'[0-9a-f]{64}')
BASE = re.compile(r'[0-9a-f]{40}')

def credentials(path):
    p = Path(path)
    if p.stat().st_mode & 0o077: raise ValueError('credential file must be private (0600)')
    data = json.loads(p.read_text())
    if not isinstance(data, dict) or not data: raise ValueError('credential map required')
    for key, entry in data.items():
        if not HEX.fullmatch(key) or not isinstance(entry, dict) or set(entry) != {'agent','projects'} or not isinstance(entry['agent'],str) or not entry['agent'] or not isinstance(entry['projects'],list) or not all(isinstance(s,str) and s for s in entry['projects']):
            raise ValueError('invalid credential entry')
    return data

class Server(HTTPServer):
    def __init__(self, address, root, keys):
        if address[0] != '127.0.0.1': raise ValueError('loopback only')
        self.root, self.keys = root, keys
        super().__init__(address, Handler)
    def get_request(self):
        sock, addr = super().get_request(); sock.settimeout(10); return sock, addr

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args): pass # Never log credentials, patch bodies or URLs.
    def reply(self, status, value):
        raw=json.dumps(value,separators=(',',':')).encode()
        self.send_response(status); self.send_header('Content-Type','application/json'); self.send_header('Content-Length',str(len(raw))); self.send_header('Cache-Control','no-store'); self.end_headers(); self.wfile.write(raw)
    def identity(self):
        value=self.headers.get('Authorization','')
        token=value[7:] if value.startswith('Bearer ') else ''
        if not HEX.fullmatch(token): return None
        found=None
        for key,entry in self.server.keys.items():
            if hmac.compare_digest(key,token): found=entry
        return found
    def route(self, method):
        entry=self.identity()
        if not entry: return self.reply(401,{'error':'unauthorized'})
        m=re.fullmatch(r'/v1/projects/([A-Za-z0-9_.-]{1,100})/(status|submit)',self.path)
        if not m: return self.reply(404,{'error':'not found'})
        name,action=m.groups()
        if name not in entry['projects']: return self.reply(403,{'error':'forbidden'})
        if (method,action) not in [('GET','status'),('POST','submit')]: return self.reply(405,{'error':'method not allowed'})
        w=None
        try:
            w=Workspace(self.server.root)
            if action=='status':
                with w.coordinator(name) as c: data=c.status()
                return self.reply(200,{'queue':data['queue'],'batches':[{'state':b['state'],'sha':b['sha']} for b in data['batches']]})
            if self.headers.get('Transfer-Encoding') or self.headers.get_content_type()!='application/json': return self.reply(415,{'error':'JSON required'})
            sizes=self.headers.get_all('Content-Length') or []
            if len(sizes)!=1 or not sizes[0].isdigit(): return self.reply(400,{'error':'invalid length'})
            n=int(sizes[0]);
            if not 0<n<=MAX_BODY: return self.reply(413,{'error':'body too large'})
            raw=self.rfile.read(n)
            if len(raw)!=n: raise ValueError('incomplete')
            d=json.loads(raw)
            if not isinstance(d,dict) or not {'base','patch','source','paths'}<=set(d) or set(d)-{'base','patch','source','paths','depends_on','isolate'}: raise ValueError('invalid fields')
            if not isinstance(d['base'],str) or not BASE.fullmatch(d['base']): raise ValueError('invalid base')
            if not isinstance(d['source'],str) or not 0<len(d['source'])<=500: raise ValueError('invalid source')
            paths=d['paths']; deps=d.get('depends_on',[]); isolate=d.get('isolate',False)
            if not isinstance(paths,list) or len(paths)>1000 or not all(isinstance(p,str) and 0<len(p)<=1000 and not p.startswith('/') and '..' not in p.split('/') and '\x00' not in p for p in paths): raise ValueError('invalid paths')
            if not isinstance(deps,list) or len(deps)>1000 or not all(isinstance(x,str) and HEX.fullmatch(x) for x in deps) or type(isolate)!=bool: raise ValueError('invalid metadata')
            if not isinstance(d['patch'],str): raise ValueError('invalid patch')
            patch=base64.b64decode(d['patch'],validate=True)
            if not patch.startswith(b'diff --git '): raise ValueError('git diff required')
            key=w.submit(name,d['base'],patch,entry['agent']+': '+d['source'],paths,deps,isolate)
            return self.reply(200,{'id':key,'accepted':True})
        except KeyError: return self.reply(404,{'error':'project not found'})
        except (ValueError,TypeError,binascii.Error,UnicodeError,RecursionError): return self.reply(400,{'error':'invalid package'})
        except (sqlite3.Error,OSError): return self.reply(503,{'error':'storage unavailable'})
        finally:
            if w: w.close()
    def do_GET(self): self.route('GET')
    def do_POST(self): self.route('POST')

def main():
    os.umask(0o077)
    p=argparse.ArgumentParser();p.add_argument('--root',required=True);p.add_argument('--credentials',required=True);p.add_argument('--port',type=int,default=8765);a=p.parse_args()
    with Server(('127.0.0.1',a.port),a.root,credentials(a.credentials)) as s: s.serve_forever()
if __name__=='__main__': main()
