"""Prepare local presentation assets and an example dual-input package without inference."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths import *

import shutil, tempfile, zipfile, hashlib
sys.path.insert(0,str(LAB/'app'))
from assets import Library
from reference import make_bundle
from queue_comfy import graphs,pair_manifest
import cv2 as cv,numpy as np
from PIL import Image,ImageOps
gallery=LAB/'展厅'
gallery.mkdir(exist_ok=True)
def photo(path,tag,size=920):
    with Image.open(path) as pic:
        im=ImageOps.exif_transpose(pic).convert('RGB')
        im.thumbnail((size,round(size*4/3)),Image.Resampling.LANCZOS)
        im.save(gallery/(tag+'.jpg'),quality=94,optimize=True)
for src,tag in [(S/'橙花戒指_01_穿搭封面.png','still-ring'),(S/'手持身体油.png','still-oil')]:photo(src,tag,900)
for key,p,positions in [('ring',RING,[0,93,172,294]),('oil',OIL,[0,35,93,155])]:
    shutil.copyfile(p,gallery/(key+'.mp4'))
    for i,n in enumerate(positions):photo(W/(key+str(n)+'.jpg'),key+str(i),290)
    photo(W/(key+('93' if key=='ring' else '155')+'.jpg'),key+'-poster',920)
for p,q in [(R/'三次动作同屏.mp4','takes.mp4'),(R/'身体油_同帧对照.mp4','print.mp4'),(R/'三次动作抽帧.jpg','takes.jpg'),(R/'对照抽帧.jpg','print.jpg')]:
    shutil.copyfile(p,gallery/q)
def produce():
    with tempfile.TemporaryDirectory(dir=W) as td:
        tmp=Path(td).resolve()
        assert tmp.is_relative_to(W)
        lib=Library(tmp)
        a=lib.load_file(S/'橙花戒指_01_穿搭封面.png')
        job=lib.new('橙花举杯')
        cfg=dict(ratio='3:4',start=.25,photos=[dict(id=a['id'])],look='一位穿奶白针织衫的成年女性在窗边。手指佩戴一枚橙色五瓣花戒指，白色小珠花心，橄榄绿色串珠戒圈。自然日光，白色瓷杯。',motion='手握住白瓷杯，短暂停顿后，手腕缓慢上抬，把杯沿送到嘴边。')
        res=make_bundle(lib,job,cfg,S/'橙花戒指_第二次抬杯_智谱原片.mp4')
        assert res['count']==1
        assert 'onnxruntime' not in sys.modules
        print('Warnings',res['warnings'])
        copy=[('动作参考包.zip','example.zip'),('图与动作.jpg','pair.jpg'),('动作与轮廓.mp4','control.mp4')]
        for k,q in copy:shutil.copyfile(job/k,gallery/q)
        with zipfile.ZipFile(gallery/'example.zip') as z:
            assert z.testzip() is None
            dest=tmp/'checked'
            for key in z.namelist():
                assert (dest/key).resolve().is_relative_to(dest)
                z.extract(key,dest)
            manifest=pair_manifest(dest)
            for k in ('05','06'):assert len(list(graphs(dest,k)))==1
            print('Prepared',len(manifest['jobs']),'jobs')
if not (gallery/'example.zip').exists() or '--refresh' in sys.argv:produce()
c=cv.VideoCapture(str(gallery/'control.mp4'));c.set(1,45);ok,f=c.read();c.release();assert ok
cv.imencode('.jpg',f,[cv.IMWRITE_JPEG_QUALITY,95])[1].tofile(gallery/'control.jpg')
print('Gallery',len(list(gallery.iterdir())),sum(p.stat().st_size for p in gallery.iterdir()))
