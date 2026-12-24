"""Acceptance tests. Exercise real local HTTP and media, with services and model loading disabled."""
import sys, os, tempfile, threading, json, unittest, urllib.request, urllib.error, zipfile, io, time
from pathlib import Path
from unittest.mock import patch
home=Path(__file__).resolve().parent
lab=home.parent
sys.path.insert(0,str(lab/'app'))
from server import Workbench,EXHIBIT,SAMPLES
import engine
class Acceptance(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root=tempfile.TemporaryDirectory()
        cls.h=Workbench(('127.0.0.1',0),cls.root.name,offline=True)
        cls.thread=threading.Thread(target=cls.h.serve_forever,args=(.05,),daemon=True)
        cls.thread.start()
        cls.client=urllib.request.build_opener(urllib.request.ProxyHandler({}))
        cls.prefix='http://'+cls.h.address
        cls.blockers=[patch('server.bridge',side_effect=AssertionError('remote call')),patch('jobs.bridge',side_effect=AssertionError('remote call')),patch.dict(os.environ,{'PHOTO_MOTION_DISABLE_INFERENCE':'1'})]
        for b in cls.blockers:b.start()
    @classmethod
    def tearDownClass(cls):
        cls.h.shutdown();cls.thread.join();cls.h.server_close()
        for b in cls.blockers:b.stop()
        cls.root.cleanup()
    def get(self,route,h=None):
        r=urllib.request.Request(self.prefix+route,headers=h or {})
        with self.client.open(r,timeout=45) as resp:return resp.status,resp.read(),resp.headers
    def post(self,route,data):
        asdict=isinstance(data,dict)
        h={'X-Local-Token':self.h.token,'Content-Type':'application/json' if asdict else 'application/octet-stream'}
        r=urllib.request.Request(self.prefix+'/api/'+route,data=json.dumps(data).encode() if asdict else data,headers=h)
        with self.client.open(r,timeout=75) as resp:return json.load(resp)
    def test_01_gallery(self):
        for f in ['/showcase','/showcase.css','/showcase.js','/','/director']:
            self.assertEqual(self.get(f)[0],200)
        self.assertIn('/showcase',self.get('/director')[1].decode('utf8'))
        self.assertEqual(set(EXHIBIT),{p.name for p in (lab/'展厅').iterdir() if p.is_file()})
        for f in EXHIBIT:
            code,data,meta=self.get('/show-assets/'+f)
            self.assertEqual(code,200)
            self.assertEqual(data,(lab/'展厅'/f).read_bytes())
        for f in SAMPLES.values():self.assertTrue((lab/'示例'/f).is_file(),f)
    def test_02_ranges(self):
        code,buf,h=self.get('/show-assets/ring.mp4',{'Range':'bytes=100-199'})
        self.assertEqual((code,len(buf)),(206,100))
        self.assertEqual(buf,(lab/'展厅/ring.mp4').read_bytes()[100:200])
        for path,headers,status in [('/show-assets/missing.mp4',{},404),('/show-assets/ring.mp4',{'Range':'bytes=999999999-'},416),('/showcase',{'Origin':'https://example.com'},403)]:
            with self.assertRaises(urllib.error.HTTPError) as ctx:self.get(path,headers)
            self.assertEqual(ctx.exception.code,status);ctx.exception.close()
    def test_03_disabled(self):
        for key,data in [('studio',{}),('submit',{'plan':'demo'})]:
            with self.assertRaises(urllib.error.HTTPError) as ctx:self.post(key,data)
            self.assertEqual(ctx.exception.code,400)
            self.assertIn('离线验收',json.loads(ctx.exception.read())['error']);ctx.exception.close()
        self.assertRaises(RuntimeError,engine.get_session)
        self.assertNotIn('onnxruntime',sys.modules)
    def test_04_reference(self):
        pic=self.post('ring-sample',{'key':'ring-cover'})
        cfg={'task':'reference','sample':True,'look':'Ivory cardigan. Orange flower ring.','motion':'Move the cup to her lips.','photos':[{'id':pic['id']}]}
        body=json.dumps(cfg).encode()
        out=self.post('reference',len(body).to_bytes(4,'big')+body)
        self.assertEqual(out['pairs'],2)
        from urllib.parse import quote
        def fetch(name):return self.get('/media/'+quote(out['id'])+'/'+quote(name))[1]
        with zipfile.ZipFile(io.BytesIO(fetch('动作参考包.zip'))) as z:
            self.assertEqual(z.read('motion_inputs.json'),fetch('motion_inputs.json'))
            self.assertIsNone(z.testzip())
    def test_05_local_cut(self):
        pic=self.post('demo',{})
        task=self.post('submit',{'photos':[{'id':pic['id']}],'modes':['push'],'seconds':2,'fps':24,'width':480,'gif':False,'mark':True})
        end=time.monotonic()+45
        while task['state']=='running' and time.monotonic()<end:
            time.sleep(.1); task=self.post('job',{'id':task['id']})
        self.assertFalse(task['errors'],task.get('errors'))
        self.assertEqual(task['done'],1)
        self.assertTrue(any(f.endswith('.mp4') for f in task['files']))
        self.assertNotIn('onnxruntime',sys.modules)
    def test_06_no_model_controls(self):
        self.assertIn(b'<meta name="layered" content="no">',self.get('/')[1])
        for route,data in [('mask',{}),('preview',{'modes':['wrist']}),('submit',{'modes':['slide']})]:
            with self.assertRaises(urllib.error.HTTPError) as ctx:self.post(route,data)
            self.assertEqual(ctx.exception.code,400)
            self.assertIn('整图轻推',json.loads(ctx.exception.read())['error'])
            ctx.exception.close()
    def test_07_offline_three_photos(self):
        body=json.dumps(dict(task='reel',variant='photos',mode='wrist',sample=True,music=True,gif=False)).encode()
        with patch('engine.estimate',side_effect=AssertionError('unexpected depth inference')), \
             patch('ring_edit.lighting.estimate',side_effect=AssertionError('unexpected lighting inference')):
            result=self.post('reference',len(body).to_bytes(4,'big')+body)
        self.assertEqual((result['mode'],result['frames'],result['fps']),('push',180,30))
        self.assertTrue(result['music'])
        self.assertNotIn('onnxruntime',sys.modules)
if __name__=='__main__':unittest.main(verbosity=2)
