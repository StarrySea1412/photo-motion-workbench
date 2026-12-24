"""Offline reproducibility and negative tests. Run from any directory with the app's Python environment."""
from pathlib import Path
import tempfile, sys, zipfile, json, copy, unittest, contextlib, shutil
from unittest.mock import patch
home=Path(__file__).resolve().parent
lab=home.parent
sys.path.insert(0,str(lab/'app'))
import reference,queue_comfy
from assets import Library
import cv2 as cv
class Checks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        cls.root=Path(cls.tmp.name).resolve()
        lib=Library(cls.root)
        x=lib.load_file(lab/'示例'/'橙花戒指_01_穿搭封面.png')
        y=lib.load_file(lab/'示例'/'橙花戒指_02_手部近景.png')
        dest=lib.new('两图一动作')
        cfg=dict(ratio='3:4',start=.25,look='奶白色针织衫，橙花戒指，一颗白珠，窗边自然光。',motion='慢慢抬手将白瓷杯送到嘴边，轻轻停住。',photos=[dict(id=x['id']),dict(id=y['id'])])
        with patch('engine.get_session',side_effect=AssertionError('unexpected inference')),patch('queue_comfy.call',side_effect=AssertionError('unexpected service')):
            info=reference.make_bundle(lib,dest,cfg,lab/'示例'/'橙花戒指_第二次抬杯_智谱原片.mp4')
        assert info['count']==2 and 'onnxruntime' not in sys.modules
        cls.d=cls.root/'test'
        cls.z=dest/'动作参考包.zip'
        with zipfile.ZipFile(cls.z) as z:
            assert z.testzip() is None
            for x in z.namelist():
                assert (cls.d/x).resolve().is_relative_to(cls.d)
                z.extract(x,cls.d)
        cls.m=queue_comfy.read(cls.d/'motion_inputs.json')
    @classmethod
    def tearDownClass(cls):cls.tmp.cleanup()
    def test_01_batch(self):
        self.assertEqual(self.m,queue_comfy.pair_manifest(self.d))
        self.assertEqual(len(self.m['jobs']),4)
        for k in ('05','06'):
            a=list(queue_comfy.graphs(self.d,k))
            self.assertEqual(len(a),2)
            rows=[x for x in self.m['jobs'] if x['route']==k]
            self.assertEqual(len({x['reference_image'] for x in rows}),2)
            self.assertEqual(len({x['reference_video'] for x in rows}),1)
    def test_02_media(self):
        for d in self.m['jobs'][:2]:
            cap=cv.VideoCapture(str(self.d/d['reference_video']))
            self.assertEqual((cap.get(3),cap.get(4),cap.get(5)),(480,640,d['fps']))
            n=0
            while cap.read()[0]:n+=1
            self.assertEqual(n,d['frames'])
            cap.release()
    def test_03_photo_is_not_a_video(self):
        for kind in ['05','06']:
            g=queue_comfy.read(self.d/'api'/(kind+'_001.json'))
            source=next(k for k,x in g.items() if x['class_type']=='LoadImage')
            n=next(n for n in g.values() if n['class_type'] in ('WanAnimate2ToVideo','WanVaceToVideo'))
            n['inputs']['pose_video' if kind=='05' else 'control_video']=[source,0]
            self.assertRaises(ValueError,queue_comfy.validate_pair,g,kind,1)
    def test_04_wrong_batch_or_mode(self):
        for kind in ['05','06']:
            g=queue_comfy.read(self.d/'api'/(kind+'_001.json'))
            entry=next(x for x in g.values() if x['class_type']=='LoadVideo')['inputs']
            entry['file']=entry['file'].replace('drive','edges') if kind=='05' else entry['file'].replace('edges','drive')
            self.assertRaises(ValueError,queue_comfy.validate_pair,g,kind,1)
            self.assertRaises(ValueError,queue_comfy.validate_pair,g,kind,2)
    def test_05_edited_input(self):
        key=self.d/self.m['jobs'][0]['reference_image']
        data=key.read_bytes()
        try:
            key.write_bytes(data+b'changed')
            with self.assertRaises(ValueError):list(queue_comfy.graphs(self.d,'05'))
        finally:key.write_bytes(data)
    def test_06_missing_item(self):
        key=self.d/'batch.json'
        data=key.read_bytes()
        try:
            key.write_text(json.dumps(json.loads(data)[:2]),encoding='utf8')
            with self.assertRaises(ValueError):list(queue_comfy.graphs(self.d,'06'))
        finally:key.write_bytes(data)
    def test_07_invalid_rate(self):
        g=queue_comfy.read(self.d/'api'/'05_001.json')
        next(x['inputs'] for x in g.values() if x['class_type']=='CreateVideo')['fps']=16
        self.assertRaises(ValueError,queue_comfy.validate_pair,g,'05',1)
    def test_08_wrong_image(self):
        g=queue_comfy.read(self.d/'api'/'06_001.json')
        self.assertRaises(ValueError,queue_comfy.validate_pair,g,'06',2)
if __name__=='__main__':unittest.main(verbosity=2)
