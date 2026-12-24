"""Re-project a small detail of the matching source photograph on its own I2V take.
Suitable for short, lightly moving planar details. No unsupervised whole-product replacement.
"""
from __future__ import annotations
import cv2 as cv
import numpy as np
from pathlib import Path
from contextlib import suppress
import subprocess, os, math, json
from assets import guard, number, json_file
from engine import read_img, resize, write_image, ffmpeg

def features(im,color):
    if color:
        l,a,b=cv.split(cv.cvtColor(im,cv.COLOR_BGR2LAB).astype(np.float32))
        v=(b-144)*1.8-(a-144)-.10*(l-170)
    else:
        v=cv.cvtColor(im,cv.COLOR_BGR2GRAY).astype(np.float32)
        v=v-.52*cv.GaussianBlur(v,(0,0),8.)
    return cv.GaussianBlur(v,(0,0),1.48)

class Detector:
    def __init__(self,photo,x,y,r):
        h,w=photo.shape[:2]
        self.size=h,w
        self.r=r
        self.a=a=max(22,int(round(r*1.54)))
        self.x=x;self.y=y
        guard(a+3<=x<w-a-3 and a+3<=y<h-a-3,'选区离画面边缘太近，请减小半径或换一个细节。')
        small=photo[y-a:y+a,x-a:x+a]
        c=features(small,True)
        self.color=c.std()>8
        self.ref=c if self.color else features(small,False)
        guard(self.ref.std()>=5,'选区内缺少清晰的特征，请把图案和明显边缘一起圈住。')
        self.base=small.astype(np.float32)
        self.base+=.31*(self.base-cv.GaussianBlur(self.base,(0,0),1.15))
        yy,xx=np.mgrid[-a:a,-a:a].astype('float32')
        f=np.clip((1.08-np.hypot(xx,yy)/r)/.32,0.,1.)
        self.mask=f*f*(3-2*f)
        self.last=np.float32([1,0,0,1,x,y])
        self.lost=0
    def find(self,img,k):
        h,w=self.size; a=self.a
        x,y=np.rint(self.last[-2:]).astype(int)
        search=max(18,min(125,round(self.r*(1.9 if k==0 or self.lost else 1.08))))
        x0=max(0,x-search-a);y0=max(0,y-search-a)
        crop=img[y0:min(h,y+a+search),x0:min(w,x+a+search)]
        p=features(crop,self.color)
        if p.shape[0]<2*a or p.shape[1]<2*a:return self.miss()
        vol=cv.matchTemplate(p,self.ref,cv.TM_CCOEFF_NORMED)
        _,corr,_,(u,v)=cv.minMaxLoc(vol)
        if corr<.52:return self.miss()
        target=p[v:v+2*a,u:u+2*a]
        try:
            ecc,M=cv.findTransformECC(self.ref,target,np.eye(2,3,dtype='float32'),cv.MOTION_AFFINE,
                    (cv.TERM_CRITERIA_EPS|cv.TERM_CRITERIA_COUNT,28,1e-5),None,5)
        except cv.error:return self.miss()
        if not np.isfinite(M).all() or not np.isfinite(ecc) or ecc<.70:return self.miss()
        A=M[:,:2]
        values=np.linalg.svd(A,compute_uv=False)
        xx,yy=M@[a,a,1]+np.float32([x0+u,y0+v])
        if values.min()<.69 or values.max()>1.38 or np.linalg.det(A)<.58 or A.trace()<1.4:return self.miss()
        if not(a+1<xx<w-a-1 and a+1<yy<h-a-1):return self.miss()
        distance=math.hypot(xx-x,yy-y)
        if distance>max(16,self.r*(1.35 if k==0 else .80 if self.lost else .58)):return self.miss()
        self.last=np.float32([*A.ravel(),xx,yy])
        self.lost=0
        return [*self.last,ecc]
    def miss(self):
        self.lost+=1
        return [*self.last,0]
    def apply(self,im,pose,velocity=None):
        if pose[6]<.001:return
        a=self.a
        X,Y=np.rint(pose[4:6]).astype(int)
        tile=im[Y-a:Y+a,X-a:X+a]
        A=pose[:4].reshape(2,2)
        B=np.c_[A,np.float32(pose[4:6]-[X,Y]+a-A@[a,a])]
        lift=cv.warpAffine(self.base,B,(2*a,2*a),flags=cv.INTER_CUBIC,borderMode=cv.BORDER_REPLICATE)
        mask=cv.warpAffine(self.mask,B,(2*a,2*a))[:,:,None]
        dst=tile.astype('float32')
        light=cv.GaussianBlur(dst-lift,(0,0),max(3.,.22*self.r))
        chroma=np.mean(light,2,keepdims=True)
        lift+=np.clip(light*.47+chroma*.30,-25,21)
        # Match a fast moving hand with a short exposure of the registered patch only.
        # No extrapolation across an unreliable neighbouring frame.
        if velocity is not None:
            speed=float(np.linalg.norm(velocity))
            if speed>2.5:
                span=min(.29*(speed-2.5),4.0,self.r*.10)
                dx,dy=velocity*(span/speed)
                kernel=np.zeros((7,7),dtype=np.float32)
                for t in np.linspace(-.5,.5,15):
                    x,y=3+dx*t,3+dy*t
                    ix,iy=int(x),int(y)
                    kernel[iy:iy+2,ix:ix+2]+=np.outer([1-y+iy,y-iy],[1-x+ix,x-ix])
                kernel/=kernel.sum()
                alpha=cv.filter2D(mask[:,:,0],-1,kernel)[:,:,None]
                lift=cv.filter2D(lift*mask,-1,kernel)/np.maximum(alpha,1e-5)
                mask=alpha
        tile[:]=np.uint8(np.clip(dst+mask*pose[6]*(lift-dst)+.5,0,255))

def repair(lib,folder,params,source):
    src=lib.path(params.get('photo'))
    center=params.get('center',[])
    guard(isinstance(center,list) and len(center)==2,'请点选要修复的位置。')
    ux,uy=[number(q,.0,1.) for q in center]
    radius=number(params.get('radius'),.014,.105)
    # Accept only ordinary self-contained ISO BMFF clips (MP4/MOV), never playlists or URLs.
    with source.open('rb') as fp:
        head=fp.read(24)
    guard(head[4:8]==b'ftyp','局部修复请使用 H.264 编码的 MP4 或 MOV。')
    cap=cv.VideoCapture(str(source),cv.CAP_FFMPEG)
    out=folder/'跟踪修复.mp4';temp=folder/'rendering.mp4';proc=None
    try:
        guard(cap.isOpened(),'无法读取视频，请先转为常规 MP4。')
        fps=float(cap.get(cv.CAP_PROP_FPS))
        count=int(cap.get(cv.CAP_PROP_FRAME_COUNT))
        guard(8<=fps<=60.1 and 8<=count<=486 and count/fps<=8.1,'请选择不超过 8 秒的单镜头，帧率为 8 至 60 fps。')
        width,height=int(cap.get(cv.CAP_PROP_FRAME_WIDTH)),int(cap.get(cv.CAP_PROP_FRAME_HEIGHT))
        guard(min(width,height)>=200 and max(width,height)<=2048 and not(width%2 or height%2),'请用最长边 2048 像素以内、宽高均为偶数的短片。')
        photo=read_img(src)
        guard(abs((photo.shape[1]/photo.shape[0])/(width/height)-1)<.023,'请使用与视频画幅相同的原始首帧图，不能有额外裁切。')
        x,y=round(ux*width),round(uy*height)
        r=round(radius*min(width,height))
        aligned=resize(photo,width,height)
        det=Detector(aligned,x,y,r)
        pattern=cv.cvtColor(resize(aligned,72,72),cv.COLOR_BGR2GRAY)
        tracks=[]
        prev=None
        for k in range(count):
            ok,im=cap.read()
            if not ok:break
            guard(im.shape[:2]==(height,width),'解码后画幅改变，请转为普通 MP4。')
            thumb=resize(im,60,60)
            if k==0:
                target=cv.cvtColor(resize(im,72,72),cv.COLOR_BGR2GRAY)
                agree=cv.matchTemplate(target,pattern,cv.TM_CCOEFF_NORMED)[0,0]
                guard(agree>.66,'整幅画面与首帧差异较大。请提供生成这条视频时实际使用的照片。')
            if prev is not None:guard(cv.absdiff(thumb,prev).mean()<33,'发现明显切镜，请拆成同一镜头再处理。')
            prev=thumb
            tracks.append(det.find(im,k))
            if k==0:guard(tracks[-1][-1]>.7,'首帧没有匹配上。请核对同一张照片、细节位置和半径。')
        guard(len(tracks)==count and not cap.read()[0],'帧数不稳定，请转成固定帧率 MP4。')
        tr=np.float32(tracks)
        valid=tr[:,6]>.69
        guard(np.mean(valid)>=.85,'遮挡、转动或形变过大，可靠匹配不足 85%。请缩短镜头或换一处特征。')
        confidence=tr[:,6].copy()
        tr[:,:4]=cv.GaussianBlur(tr[:,:4],(1,11),0,sigmaY=2.2,borderType=cv.BORDER_REPLICATE)
        tr[:,4:6]=cv.GaussianBlur(tr[:,4:6],(1,5),0,sigmaY=.7,borderType=cv.BORDER_REPLICATE)
        tr[:,6]=np.minimum(.94,np.clip((confidence-.70)/.15,0,1))
        # Reduce the contribution near a dropout. Never paint predicted positions onto failed frames.
        tr[:,6]=np.minimum(tr[:,6],cv.GaussianBlur(tr[:,6,None],(1,7),0,sigmaY=1.3).ravel())
        cap.release()
        cap=cv.VideoCapture(str(source),cv.CAP_FFMPEG)
        proc=subprocess.Popen([ffmpeg(),'-loglevel','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s',f'{width}x{height}',
               '-r',f'{fps:.8f}','-i','pipe:0','-an','-c:v','libx264','-preset','fast','-threads','4','-crf','14',
               '-pix_fmt','yuv420p','-movflags','+faststart',str(temp)],stdin=subprocess.PIPE,
               stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        samples=[]
        for k,pose in enumerate(tr):
            ok,im=cap.read()
            guard(ok,'二次读取失败，请检查视频。')
            X,Y=np.rint(pose[4:6]).astype(int);a=det.a
            if k in {0,count//2,count-1}:prior=im[Y-a:Y+a,X-a:X+a].copy()
            velocity=None
            if 0<k<count-1 and valid[k-1:k+2].all():
                velocity=(tr[k+1,4:6]-tr[k-1,4:6])*.5
            det.apply(im,pose,velocity)
            if k in {0,count//2,count-1}:samples.append(resize(np.hstack((prior,im[Y-a:Y+a,X-a:X+a])),600,300))
            proc.stdin.write(im.tobytes())
        proc.stdin.close()
        guard(proc.wait(timeout=60)==0 and temp.stat().st_size>200,'本机编码没有完成。')
        temp.replace(out)
        write_image(folder/'局部对比.jpg',np.vstack(samples))
        info={'frames':count,'tracked':int(np.sum(valid)),'center':[float(ux),float(uy)],'radius':float(radius),
              'fps':fps,'unmatched':[int(k) for k in np.flatnonzero(~valid)]}
        json_file(folder/'跟踪记录.json',info)
        return {'id':folder.name,'files':['跟踪修复.mp4','局部对比.jpg'],**info}
    finally:
        cap.release()
        if proc is not None and proc.poll() is None:
            with suppress(Exception):proc.kill();proc.wait(timeout=5)
        temp.unlink(missing_ok=True)
