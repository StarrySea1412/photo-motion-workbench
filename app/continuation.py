"""Offline, forward-only matching of an I2V continuation to its parent shot."""
from __future__ import annotations
import math, os, subprocess
from contextlib import contextmanager, suppress
from pathlib import Path

import cv2 as cv
import numpy as np
from assets import guard, number, json_file
from engine import ffmpeg, write_image

SUFFIXES={'.mp4','.mov','.m4v'}

@contextmanager
def movie(path):
    guard(path.suffix.lower() in SUFFIXES,'请使用 MP4、MOV 或 M4V 短片。')
    with path.open('rb') as f:
        guard(f.read(12)[4:8]==b'ftyp','请先将短片转成普通 H.264 MP4，不能使用播放列表。')
    cap=cv.VideoCapture(str(path),cv.CAP_FFMPEG)
    try:
        guard(cap.isOpened(),'无法读取短片，建议先转为 H.264 MP4。')
        fps=cap.get(cv.CAP_PROP_FPS)
        count=int(cap.get(cv.CAP_PROP_FRAME_COUNT))
        w,h=(int(cap.get(n)) for n in (cv.CAP_PROP_FRAME_WIDTH,cv.CAP_PROP_FRAME_HEIGHT))
        guard(8<=fps<=60.1 and 5<=count<=724 and count/fps<=12.04,'每段需为 12 秒内的短片，帧率 8 至 60 fps。')
        guard(min(w,h)>=144 and max(w,h)<=2048 and not(w%2 or h%2),'最长边需在 2048 像素内，宽高需为偶数。')
        yield cap,(w,h),fps,count
    finally:
        cap.release()

def frame(cap,size):
    ok,im=cap.read()
    guard(ok and im is not None and im.shape[1::-1]==size,'短片尺寸或帧数发生变化，建议先转成固定帧率 MP4。')
    return im

def descriptor(im):
    gray=cv.cvtColor(cv.resize(im,(120,160),interpolation=cv.INTER_AREA),cv.COLOR_BGR2GRAY)
    g=gray[3:-12,3:-3].astype('float32')
    g-=np.mean(g)
    return g/max(2,float(np.std(g)))

def match(first,size,fps,count,reference,cut):
    # Seek manually selected frames with a sequential decode as some MOV seek tables are imprecise.
    chosen=None if cut is None else min(count-1,math.floor(number(cut,0,12.05)*fps+.0001))
    target=descriptor(reference)
    kmin=max(2,round(.15*fps))
    best=None
    for i in range((chosen+1) if chosen is not None else count):
        im=frame(first,size)
        if i<kmin or (chosen is not None and i!=chosen):continue
        z=descriptor(im)
        # Compare the whole composition and the central action. Discard the bottom label area.
        err=(z-target)**2
        loss=float(.4*err.mean()+.6*err[8:124,17:106].mean())
        if best is None or loss<best[0]:best=(loss,i,im)
    guard(best is not None,'请把衔接点往后移，至少保留第一段开头的 0.2 秒。')
    guard(best[0]<.32,'两段的构图差异较大。请确认续拍用的是前段的某一帧，或改选自动寻找接点。')
    return best

def color_fit(a,b):
    # Robust median offset for each channel. Keep black and white markings in range.
    def small(im):
        return cv.resize(im,(120,160),interpolation=cv.INTER_AREA)[3:-12,3:-3].astype('float32')
    x,y=small(a),small(b)
    good=(x.mean(2)>25)&(x.mean(2)<232)&(y.mean(2)>25)&(y.mean(2)<232)
    d=(x-y)[good]
    offset=np.clip(np.median(d,axis=0),-23.,23.) if len(d)>40 else np.zeros(3)
    z=np.arange(256,dtype='float32')[:,None]
    limit=np.minimum(np.clip((z-6)/40.,0.,1.),np.clip((250-z)/29.,0.,1.))
    lut=np.uint8(np.clip(z+limit*offset+.5,0,255)).reshape(256,1,3)
    return lut,[int(round(v)) for v in offset]

def bridge(a,b,count):
    h,w=a.shape[:2]
    sw=max(64,w//2);sh=max(64,h//2)
    A,B=[cv.cvtColor(cv.resize(im,(sw,sh),interpolation=cv.INTER_AREA),cv.COLOR_BGR2GRAY) for im in (a,b)]
    def flow(x,y):
        dis=cv.DISOpticalFlow_create(cv.DISOPTICAL_FLOW_PRESET_MEDIUM)
        f=dis.calc(x,y,None)
        return cv.resize(f,(w,h))*np.float32([w/sw,h/sh])
    u,v=flow(A,B),flow(B,A)
    y,x=np.mgrid[:h,:w].astype('float32')
    base=np.stack([x,y],axis=2)
    def move(im,d,t):
        return cv.remap(im,base-d*t,None,cv.INTER_LINEAR,borderMode=cv.BORDER_REPLICATE)
    for i in range(1,count+1):
        t=i/(count+1.)
        yield cv.addWeighted(move(a,u,t),1.-t,move(b,v,1.-t),t,0.)

def join(lib,folder,params,source):
    """Trim the first take to its matching frame and append the second take, keeping shot order."""
    first,second=source
    cut=params.get('cut')
    with movie(first) as (ca,sa,fa,na), movie(second) as (cb,sb,fb,nb):
        guard(abs((sa[0]*sb[1])/(sb[0]*sa[1])-1.)<=.018,'请选两段画幅比例相同的短片。拼接不会自动裁掉画面边缘。')
        def conform(im):return im if sb==sa else cv.resize(im,sa,interpolation=cv.INTER_AREA if sb[0]>sa[0] else cv.INTER_CUBIC)
        b=conform(frame(cb,sb))
        loss,k,a=match(ca,sa,fa,na,b,cut)
        lut,offset=color_fit(a,b)
        nbout=max(1,round(nb*fa/fb))
        h,w=sa[1],sa[0]
        blend=max(1,round(fa*.09))
        aligned=cv.LUT(b,lut)
        out='正向拼接.mp4'
        files=[out,'衔接对比.jpg','续拍首帧.jpg']
        warn=[]
        if loss>.065:warn.append('接点有姿态偏差，请回看片中手势和商品的衔接。')
        if max(abs(x) for x in offset)>=20:warn.append('两段曝光差异较大，已限制校色幅度。')
        if abs(fa-fb)>.1:warn.append('已按前段帧率重采样续拍，保留原动作时长。')
        tmp=folder/'processing.mp4'
        cmd=[ffmpeg(),'-nostdin','-v','error','-y','-f','rawvideo','-pix_fmt','bgr24',
             '-s',f'{w}x{h}','-r',f'{fa:.8f}','-i','pipe:0','-an','-map_metadata','-1',
             '-c:v','libx264','-preset','veryfast','-threads','4','-crf','15','-pix_fmt','yuv420p',
             '-movflags','+faststart',str(tmp)]
        p=None
        try:
            p=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                               creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            def put(im):p.stdin.write(im.tobytes())
            with movie(first) as (infilm,_,_,_):
                for _ in range(k+1):put(frame(infilm,sa))
            for im in bridge(a,aligned,blend):put(im)
            srcindex=0
            for i in range(nbout):
                wanted=min(nb-1,round(i*fb/fa))
                while srcindex<wanted:
                    aligned=cv.LUT(conform(frame(cb,sb)),lut)
                    srcindex+=1
                put(aligned)
            p.stdin.close()
            guard(p.wait(timeout=70)==0 and tmp.is_file() and tmp.stat().st_size>250,'拼接编码失败。请检查磁盘空间。')
            middle=cv.LUT(b,lut)
            sz=(max(128,round(400*w/max(w,h))),max(128,round(400*h/max(w,h))))
            thumbs=[cv.resize(im,sz,interpolation=cv.INTER_AREA) for im in (a,b,middle)]
            write_image(folder/files[1],np.hstack(thumbs),94)
            write_image(folder/files[2],a,97)
            total=k+1+blend+nbout
            data=dict(firstIndex=k,seconds=round(k/fa,4),auto=cut is None,fps=fa,frames=total,
                      duration=round(total/fa,3),transition=blend,offsetBGR=offset,difference=round(loss,6),
                      warnings=warn)
            if 'pairLabel' in params:data['pairLabel']=params['pairLabel']
            json_file(folder/'接片记录.json',data)
            tmp.replace(folder/out)
            return dict(id=folder.name,files=files,**data)
        finally:
            if p is not None and p.poll() is None:
                with suppress(Exception):p.kill();p.wait(timeout=6)
            tmp.unlink(missing_ok=True)
