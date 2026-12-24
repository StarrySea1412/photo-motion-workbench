"""Final customer cuts. Recuts existing fictional footage, no inference."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths import *

import cv2 as cv,numpy as np
from PIL import Image,ImageDraw,ImageFont
cv.setNumThreads(3)
def writer(path,audio,w,h,crf=15):
    command=[F,'-hide_banner','-loglevel','error','-nostdin','-y','-f','rawvideo','-pix_fmt','bgr24','-s',f'{w}x{h}','-r','30','-i','pipe:0','-i',W/(audio+'.wav'),'-map','0:v:0','-map','1:a:0','-map_metadata','-1','-vf','scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,setsar=1','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-color_range','tv','-c:v','libx264','-threads','4','-preset','fast','-profile:v','high','-crf',str(crf),'-g','60','-bsf:v','h264_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1:video_full_range_flag=0','-movflags','+faststart','-c:a','aac','-b:a','192k','-ar','48000','-ac','2',path]
    return sp.Popen([str(x) for x in command],stdin=sp.PIPE)
def finish(p):
    p.stdin.close()
    if p.wait(timeout=100)!=0:raise ValueError('Encoding failed')
def take(path,a,b,wh=(960,1280)):
    cap=cv.VideoCapture(str(path));assert cap.isOpened(),path.name
    cap.set(cv.CAP_PROP_POS_FRAMES,a)
    try:
        for i in range(a,b):
            ok,f=cap.read();assert ok,(path.name,i)
            if f.shape[:2]!=(wh[1],wh[0]):f=cv.resize(f,wh,interpolation=cv.INTER_AREA)
            yield f
    finally:cap.release()
def curves(family):
    # Gentle roll-off in warm whites, stronger separation in the midtones.
    z=np.arange(256,dtype=float)/255.
    color=1 if family=='ring' else .7
    l=z+(.018*color)*np.sin(2*np.pi*(z-.50))+.009*np.cos(np.pi*z)
    shadow=np.power(1-z,3)
    return np.rint(np.clip(np.stack([l+.008*shadow,l,l-.003*shadow],axis=1),0,1)*255).astype(np.uint8).reshape(256,1,3)
def mark():
    p=Image.new('RGBA',(208,100))
    dr=ImageDraw.Draw(p);dr.rounded_rectangle((11,12,201,89),radius=37,fill=(24,23,24,112))
    dr.text((104,48),'AI生成',anchor='mm',font=ImageFont.truetype(str(FONT/'msyh.ttc'),40),fill=(255,255,254,215))
    return np.array(p,dtype=np.float32)
def give_mark(f,tag):
    block=f[1180:1280,743:951]; alpha=tag[:,:,3:]/255.
    block[:]=np.uint8(.5+block+(tag[:,:,2::-1]-block)*alpha)
def ringframes():
    m=S/'橙花戒指_自然抬放.mp4'
    yield from take(m,0,75)
    yield from take(S/'橙花戒指_窗边一口咖啡.mp4',174,243)
    tag=mark()
    for f in take(S/'橙花戒指_三镜头微动.mp4',155,221):
        give_mark(f,tag)
        yield f
    yield from take(m,100,190)
def encode(name,path,seq,n):
    p=writer(path,name,960,1280,14)
    lut=curves(name); i=-1
    try:
        for i,f in enumerate(seq):
            out=cv.LUT(f,lut)
            assert out.shape==(1280,960,3)
            p.stdin.write(out.tobytes())
    finally:finish(p)
    assert i+1==n
    print(name,n,path.stat().st_size,flush=True)
if __name__=='__main__':
    encode('ring',RING,ringframes(),300)
    encode('oil',OIL,take(R/'瓶身字样修复.mp4',5,185),180)
