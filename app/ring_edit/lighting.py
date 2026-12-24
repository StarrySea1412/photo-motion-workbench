"""Hand, light, ceramic. Non-generative assembly of two photographed stills and a generated action take."""
from pathlib import Path
import cv2 as cv, numpy as np, math,sys,subprocess,shutil
from PIL import Image,ImageFont,ImageDraw,ImageFilter
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'app'))
from engine import Projection,rot,read_img,resize,estimate,ffmpeg,font as system_font
P=ROOT/'示例'
w,h=960,1280
def alpha(text,size,ai=False):
    font=system_font(size,not ai)
    bw=208 if ai else 694; bh=100
    layer=Image.new("RGBA",(bw,bh))
    f=ImageDraw.Draw(layer)
    if ai:f.rounded_rectangle((11,12,201,89),radius=37,fill=(24,23,24,112))
    else:
        f.text((bw//2+1,54),text,anchor='mm',font=font,fill=(31,22,12,245),stroke_width=4,stroke_fill=(36,26,12,230))
        layer=layer.filter(ImageFilter.GaussianBlur(6))
        f=ImageDraw.Draw(layer)
    f.text((bw//2,48),text,anchor='mm',font=font,fill=(255,255,254,215 if ai else 255),stroke_width=0 if ai else 1,stroke_fill=(86,63,39,100))
    return np.asarray(layer,dtype='float32')
ai=alpha('AI生成',40,True)
def put(bb,pic,y,x,p=1):
    dst=bb[y:y+pic.shape[0],x:x+pic.shape[1]]
    m=pic[:,:,3:]*np.float32(p/255)
    dst[:]=np.uint8(dst+(pic[:,:,2::-1]-dst)*m+.5)
def smooth(t):
    t=np.clip(t,0,1)
    return t*t*(3-2*t)
class Light:
    def __init__(self,file,focus,radii,idx,*,gentle=False,layered=True):
        cam=self.cam=Projection(w,h); self.idx=idx
        self.gentle=gentle
        im=file if isinstance(file,np.ndarray) else read_img(file)
        self.im=resize(im,w,h)
        self.u,self.v=cam.x/w,cam.y/h
        x,y=focus
        fall=smooth((np.hypot((self.u-x)/radii[0],(self.v-y)/radii[1])-.88)/.57)
        if layered:
            dep=cam.depth(estimate(im))
            n=dep[int(y*cam.sh),int(x*cam.sw)]
            self.z=np.float32(1+.29*cv.GaussianBlur(dep-n,(0,0),1.5)*fall)
        else:
            # Keep the source geometry on a single plane without depth inference.
            self.z=np.ones_like(self.u)
        self.point=cam.point(x,y)
        self.spec=cv.cvtColor(self.im,cv.COLOR_BGR2GRAY).astype(np.float32)
        self.spec=np.maximum(self.spec-cv.GaussianBlur(self.spec,(0,0),3.3)-12,0)
        self.spec*=cv.resize(1-fall,(w,h))
    def frame(self,t):
        cam=self.cam; ease=t*.57+.43*smooth(t); k=ease-.5
        if self.idx==0: tx,ty,roll,dol=.104*k,-.021*k,-1.4*k,.102+.119*ease
        else:tx,ty,roll,dol=.070*k,.015*k,-1.1*k,.198-.126*ease
        if self.gentle:tx,ty,roll,dol=tx*.54,ty*.54,roll*.46,dol*.58
        d=np.array([tx,ty,0.])
        R=rot(math.degrees(ty*.68),-math.degrees(tx*.68),roll)
        a,b=cam.rays(R,d-dol*self.point,1.,self.z)
        if min(a.min(),b.min(),w-1-a.max(),h-1-b.max())<=0:
            a=np.clip(a,0,w-1);b=np.clip(b,0,h-1)
        # Soft daylight through a moving window shadow. Map to the estimated depth surface.
        proj=self.u-.45*self.v+(self.z-1)*.63
        v=self.v
        beam=.52-.41*ease if self.idx==0 else .55-.37*ease
        penumbra=.081+v*.045
        shade=np.exp(-((proj-beam)/penumbra)**2)
        edge=smooth((proj-.54+.16*ease)*4.)
        light=1.-.125*shade-.043*edge+.028*smooth(ease*1.36)
        glint=np.exp(-((proj-beam-.15)/.062)**2)*1.25
        l=cv.resize(light,(w,h),interpolation=cv.INTER_CUBIC)
        sc=cv.resize(glint,(w,h),interpolation=cv.INTER_CUBIC)*self.spec
        im=self.im.astype(np.float32)
        im*=l[:,:,None]
        im+=sc[:,:,None]
        im[:,:,0]+=np.maximum(1.-l,0)*26
        return cv.remap(np.uint8(np.clip(im+.5,0,255)),a,b,cv.INTER_CUBIC,borderMode=cv.BORDER_REPLICATE)
