"""Offline video test for the existing fictional NOEMA take, all coordinates at 960x1280.
No model, install, credentials, network or generated replacements. Only source-photo lettering.
"""
from pathlib import Path
import subprocess as sp, json, shutil, sys, os
import cv2 as cv, numpy as np
D=Path(__file__).resolve().parent
BASE=D.parent
INPUT=D/'input'
PHOTO=INPUT/'photo.png' if (INPUT/'photo.png').exists() else BASE/'示例'/'手持身体油.png'
CLIP=INPUT/'take.mp4' if (INPUT/'take.mp4').exists() else BASE/'示例'/'04_云端手腕动作_原片.mp4'
F=Path(os.environ.get("FFMPEG") or 'ffmpeg')
if not F.is_file(): F=shutil.which("ffmpeg")
W,H=960,1280
cv.setNumThreads(3)
ref=cv.resize(cv.imdecode(np.fromfile(PHOTO,np.uint8),cv.IMREAD_COLOR),(W,H),interpolation=cv.INTER_AREA)
# The first two lines set the registration. Exclude the volume line from the fit.
quads=np.int32([[[447,605],[621,630],[617,669],[441,641]],
                [[446,808],[569,823],[566,852],[442,835]],
                [[470,848],[533,857],[529,879],[466,869]]])
x0,y0,w,h=398,581,260,330
src=ref[y0:y0+h,x0:x0+w].copy()
q=quads-[x0,y0]
fitmask=cv.fillPoly(np.zeros((h,w),np.uint8),np.int32(q[:2]),255)
allmask=cv.fillPoly(np.zeros((h,w),np.uint8),np.int32(q),255)
track_window=np.float32([x0,y0])
def signal(tile):
    # Light yellow characters on translucent brown. Suppress low-frequency reflections.
    b,g,r=cv.split(tile.astype(np.float32))
    lum=.46*b+.4*g+.14*r
    return cv.GaussianBlur(np.maximum(lum-cv.GaussianBlur(lum,(0,0),3.2),0),(0,0),1.)
fixed_signal=signal(src)*np.float32(fitmask>0)
def lift(M):
    return np.vstack([M,[0,0,1]]).astype(np.float32)
def xform(x,A):
    return np.asarray(x)@A[:2,:2].T+A[:2,2]
def register(frame,prev):
    # Rectify using the previous frame. A fresh fit against the original avoids unbounded drift.
    warped=cv.warpAffine(frame,prev[:2],(w,h),flags=cv.INTER_LINEAR|cv.WARP_INVERSE_MAP)
    moving=signal(warped)
    valid=cv.dilate(fitmask,cv.getStructuringElement(cv.MORPH_ELLIPSE,(21,21)))
    # Gradient steps are subpixel. Keep a wider search area on the first pass.
    A=np.eye(2,3,dtype='float32')
    for blur,its in [(9,24),(3,22)]:
        cc,A=cv.findTransformECC(fixed_signal,moving,A,cv.MOTION_AFFINE,
            (cv.TERM_CRITERIA_COUNT|cv.TERM_CRITERIA_EPS,its,1e-5),valid,blur)
    B=prev@lift(A)
    assert (np.isfinite(B).all() and cc>=.53 and .67<np.linalg.det(B[:2,:2])<1.69), (cc,B)
    return B,float(cc)
def read_take():
    cap=cv.VideoCapture(str(CLIP))
    if not cap.isOpened(): raise RuntimeError('Cannot read the example video')
    try:
        assert round(cap.get(cv.CAP_PROP_FRAME_WIDTH))==W and round(cap.get(cv.CAP_PROP_FRAME_HEIGHT))==H
        assert cap.get(cv.CAP_PROP_FPS)==37 and cap.get(cv.CAP_PROP_FRAME_COUNT)==189
        for k in range(189):
            ok,im=cap.read()
            if not ok:raise RuntimeError(k)
            yield k,im
    finally:cap.release()
def fit():
    ss=[];cs=[];B=np.eye(3,dtype='float32');B[:2,2]=track_window
    for k,im in read_take():
        try:B,c=register(im,B)
        except Exception:
            print('failed registration',k);raise
        ss.append(B);cs.append(c)
    mats=np.stack(ss)
    print('Matches',len(mats),'ECC',np.round(np.percentile(cs,[0,10,50,100]),3))
    print('Range of scale, rotation',mats.min(0),mats.max(0))
    center=np.float32([533-x0,636-y0])
    xf=np.array([xform(center,B) for B in mats])
    mats[:,:2,:2]=cv.GaussianBlur(mats[:,:2,:2].reshape(-1,4),(1,9),0,sigmaY=1.4,borderType=cv.BORDER_REPLICATE).reshape(-1,2,2)
    # Do not damp real translational accelerations.
    mats[:,:2,2]=xf-np.einsum('ijk,k->ij',mats[:,:2,:2],center)
    return mats,cs
def recover(frame,B):
    return cv.warpAffine(frame,B[:2],(w,h),flags=cv.INTER_CUBIC|cv.WARP_INVERSE_MAP)

def brush(n):
    return cv.getStructuringElement(cv.MORPH_ELLIPSE,(n,n))
def bare(im,margin):
    # Remove glyphs only within the three print zones. Fill their narrow strokes from neighboring glass.
    f=cv.GaussianBlur(im,(3,3),.52)
    base=cv.morphologyEx(f,cv.MORPH_OPEN,brush(11))
    hits=((f[:,:,1].astype('float32')-base[:,:,1]>13)&(cv.dilate(allmask,brush(5))>0))
    mask=cv.dilate(hits.astype('uint8')*255,brush(2*margin+1))
    cleaned=cv.inpaint(im,mask,3,cv.INPAINT_NS)
    return cv.GaussianBlur(cleaned,(0,0),1.45).astype('float32')
oldglass=bare(src,2)
ink=np.clip(src.astype('float32')-oldglass,0,255)
ink*=np.clip((ink[:,:,1:2]-3)/11,0,1)*(allmask[:,:,None].astype('float32')/255)
alpha=cv.GaussianBlur(cv.dilate(allmask,brush(9)).astype('float32')/255,(0,0),1.75)
def restore(frame,aligned,B):
    current=bare(aligned,3)
    delta=current-oldglass
    # Preserve soft changes in transmitted light and the moving reflection on the glass.
    gain=np.clip(.976+.0012*cv.GaussianBlur(delta[:,:,1],(0,0),10.),.88,1.09)
    new=np.clip(current+ink*gain[:,:,None]-np.maximum(0,delta)*np.clip(ink[:,:,1:2]/165,0,1)*.6,0,255)
    data=np.dstack([new*alpha[:,:,None],alpha])
    bound=xform([[0,0],[w,0],[w,h],[0,h]],B)
    x,y=np.maximum(0,np.floor(bound.min(0)-4).astype(int))
    x2,y2=np.minimum([W,H],np.ceil(bound.max(0)+4).astype(int))
    A=B[:2].copy();A[:,2]-=np.float32([x,y])
    over=cv.warpAffine(data,A,(x2-x,y2-y),flags=cv.INTER_CUBIC)
    buf=frame.copy(); patch=buf[y:y2,x:x2]
    patch[:]=np.clip(patch*(1-over[:,:,3:4])+over[:,:,:3]+.5,0,255).astype('uint8')
    return buf
def video(file,width,height,rate=37,quality=15):
    if not F:raise RuntimeError('ffmpeg missing')
    return sp.Popen([str(F),'-loglevel','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s',f'{width}x{height}','-r',str(rate),'-i','pipe:0','-an','-c:v','libx264','-threads','4','-preset','fast','-crf',str(quality),'-pix_fmt','yuv420p','-movflags','+faststart',str(file)],stdin=sp.PIPE)
def finish(p):
    p.stdin.close()
    if p.wait()!=0:raise RuntimeError('encoder failed')
def comparison():
    from PIL import Image,ImageDraw,ImageFont
    canvas=Image.new('RGB',(1200,848),'#f7f5ef')
    draw=ImageDraw.Draw(canvas)
    def typ(x,y,s,size,col='#252d29',strong=False,anchor='lm'):
        path=Path('C:/Windows/Fonts')/('msyhbd.ttc' if strong else 'msyh.ttc')
        if not path.is_file():path=os.environ.get('CHINESE_FONT','NotoSansCJK-Regular.ttc')
        draw.text((x,y),s,font=ImageFont.truetype(str(path),size),fill=col,anchor=anchor)
    typ(38,54,'瓶身小字能留住吗？',36,strong=True)
    typ(1160,54,'OPENCV    /    01     +     同帧对照',19,'#70736a',anchor='rm')
    draw.line((40,102,1160,102),fill='#cecfc7',width=1)
    typ(40,138,'修复后  ·  完整画面',23,strong=True)
    typ(534,138,'智谱原片',23,strong=True)
    typ(1160,138,'追踪放大  /  生成时字形发生变化',18,'#74776e',anchor='rm')
    typ(534,465,'原图回贴',23,'#27634a',strong=True)
    typ(1160,465,'同一动作  /  只替换瓶身字样',18,'#547361',anchor='rm')
    typ(40,808,'虚构商品     /     AI 生成动作     /     OpenCV 跟踪合成',18,'#666e64')
    return np.asarray(canvas)[:,:,::-1].copy()
def magnify(crop):
    return cv.resize(crop[214:300,32:242],(626,256),interpolation=cv.INTER_CUBIC)
def make():
    mats,cc=fit()
    np.savez(D/'registration.npz',poses=mats,cc=cc)
    export=video(D/'瓶身字样修复.mp4',W,H,quality=13)
    side=video(D/'身体油_同帧对照.mp4',1200,848)
    template=comparison()
    try:
        for i,frame in read_take():
            before=recover(frame,mats[i])
            after=restore(frame,before,mats[i])
            # Watermark and hand outside the text patch are left untouched before encoding.
            assert np.array_equal(after[1150:,735:],frame[1150:,735:])
            export.stdin.write(after.tobytes())
            row=template.copy()
            row[167:775,40:496]=cv.resize(after,(456,608),interpolation=cv.INTER_AREA)
            row[167:423,534:1160]=magnify(before)
            row[495:751,534:1160]=magnify(recover(after,mats[i]))
            cv.line(row,(534,807),(1027,807),(212,214,209),3,cv.LINE_AA)
            cv.line(row,(534,807),(534+round(493*i/188),807),(74,99,39),3,cv.LINE_AA)
            cv.putText(row,f'{i/37:04.2f} s',(1050,815),cv.FONT_HERSHEY_SIMPLEX,.71,(83,95,80),1,cv.LINE_AA)
            side.stdin.write(row.tobytes())
    finally:
        finish(export);finish(side)
    print('Rendered 189 frames in each video.')
if __name__=="__main__":make()
