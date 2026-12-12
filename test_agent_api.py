import base64, http.client, json, tempfile, threading, unittest, sys
from pathlib import Path
from agent_api import Server, credentials
from workspace import Workspace
import test_workspace

class TestAPI(unittest.TestCase):
    def setUp(self):
        self.fixture=test_workspace.TestWorkspace();self.fixture.setUp();self.addCleanup(self.fixture.doCleanups)
        self.token='a'*64
        self.server=Server(('127.0.0.1',0),self.fixture.root,{self.token:{'agent':'worker','projects':['noxia']}})
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start();self.addCleanup(self.stop)
        f=self.fixture.a
        self.payload={'base':f.base,'patch':base64.b64encode(f.patch('a','new')).decode(),'source':'issue','paths':['a']}
    def stop(self): self.server.shutdown();self.server.server_close();self.thread.join()
    def request(self,method,path,body=None,token='default'):
        c=http.client.HTTPConnection('127.0.0.1',self.server.server_port,timeout=5)
        headers={'Content-Type':'application/json'}
        if token is not None: headers['Authorization']='Bearer '+(self.token if token=='default' else token)
        try:
            c.request(method,path,json.dumps(body) if body is not None else None,headers);r=c.getresponse();return r.status,json.loads(r.read())
        finally:c.close()
    def test_submit_dedup(self):
        path='/v1/projects/noxia/submit';a=self.request('POST',path,self.payload);b=self.request('POST',path,self.payload)
        self.assertEqual(a,b);self.assertEqual(a[0],200)
        status,data=self.request('GET','/v1/projects/noxia/status');self.assertEqual(status,200);self.assertEqual(len(data['queue']),1)
    def test_no_token(self): self.assertEqual(self.request('GET','/v1/projects/noxia/status',token=None)[0],401)
    def test_bad_token(self): self.assertEqual(self.request('GET','/v1/projects/noxia/status',token='b'*64)[0],401)
    def test_scope(self): self.assertEqual(self.request('GET','/v1/projects/ssf/status')[0],403)
    def test_no_execution(self): self.assertEqual(self.request('POST','/v1/projects/noxia/test',{})[0],404)
    def test_bad_patch(self): self.assertEqual(self.request('POST','/v1/projects/noxia/submit',self.payload|{'patch':'invalid!'})[0],400)
    def test_no_command(self): self.assertEqual(self.request('POST','/v1/projects/noxia/submit',self.payload|{'command':['sh']})[0],400)
    def test_loopback_only(self):
        with self.assertRaises(ValueError):Server(('0.0.0.0',0),self.fixture.root,{})
    def test_private_credentials(self):
        p=Path(self.fixture.root)/'keys.json';p.write_text('{}');p.chmod(0o644)
        with self.assertRaises(ValueError):credentials(p)
