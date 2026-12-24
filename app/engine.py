"""Photo motion renderer. All image processing happens locally, using CPU inference."""
from __future__ import annotations
import hashlib, json, math, os, shutil, subprocess, threading, time, uuid
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import cv2 as cv
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps
try:
    from pillow_heif import register_heif_opener
    register_heif_opener()
except ImportError:
    pass

ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / "模型" / "depth-small-int8.onnx"
MODEL_HASH = "fcf51f1b230362b28690bb9d1809bf0431f29cad20534e3f589bd7285547f20d"
MODES = {"push":"整图轻推", "slide":"分层横移", "wrist":"手持微摆"}
ASPECTS = {"3:4":.75, "9:16":9/16, "1:1":1., "16:9":16/9}
EXT = {".png",".jpg",".jpeg",".webp",".heic",".heif",".tif",".tiff",".bmp",".avif"}
cv.setNumThreads(min(4,os.cpu_count() or 2))
MAX_PX = 65_000_000
Image.MAX_IMAGE_PIXELS = MAX_PX
_guard = threading.Lock()
_ort = None

def ffmpeg():
    bundled = list((ROOT/"runtime/Lib/site-packages/imageio_ffmpeg/binaries").glob("ffmpeg-*.exe"))
    if bundled:
        return str(bundled[0])
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        p = shutil.which("ffmpeg")
        if p: return p
        raise RuntimeError("需要安装 imageio-ffmpeg 或将 FFmpeg 放入 PATH。")

def read_img(source):
    """EXIF corrected BGR with transparency composited on neutral ivory. No GPS exported."""
    with Image.open(source) as im:
        if im.width*im.height>MAX_PX or max(im.size)>18000 or min(im.size)<48:
            raise ValueError("建议使用边长 48 到 18000 像素、总像素不超过 6500 万的图片。")
        im.draft("RGB",(2600,2600))
        im=ImageOps.exif_transpose(im)
        im.thumbnail((3000,3000), Image.Resampling.LANCZOS)
        if "A" in im.getbands() or "transparency" in im.info:
            im=im.convert("RGBA")
            im=Image.alpha_composite(Image.new("RGBA",im.size,(245,243,237,255)),im)
        return cv.cvtColor(np.asarray(im.convert("RGB")),cv.COLOR_RGB2BGR)

def write_image(path, im, quality=96):
    dest=Path(path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    ext=dest.suffix.lower()
    ok,raw=cv.imencode(ext, im, [cv.IMWRITE_JPEG_QUALITY,quality] if ext==".jpg" else [])
    if not ok: raise ValueError("保存图片失败")
    dest.write_bytes(raw.tobytes())

def resize(im,width,height):
    return cv.resize(im,(int(width),int(height)),interpolation=cv.INTER_AREA if width<im.shape[1] else cv.INTER_CUBIC)

def resize_long(im,cap):
    h,w=im.shape[:2]
    r=min(1.,cap/max(w,h))
    return resize(im,max(1,round(w*r)),max(1,round(h*r))) if r<1 else im.copy()

def get_session():
    if os.environ.get('PHOTO_MOTION_DISABLE_INFERENCE')=='1':
        raise RuntimeError('离线验收不运行深度模型。可以使用整图轻推或动作参考功能。')
    global _ort
    with _guard:
        if _ort is None:
            import onnxruntime as ort
            raw=MODEL.read_bytes()
            if hashlib.sha256(raw).hexdigest()!=MODEL_HASH: raise RuntimeError("深度模型校验不符，请修复模型文件。")
            opts=ort.SessionOptions()
            opts.log_severity_level=3
            opts.intra_op_num_threads=min(5,os.cpu_count() or 2)
            opts.inter_op_num_threads=1
            opts.add_session_config_entry("session.intra_op.allow_spinning","0")
            _ort=ort.InferenceSession(raw,sess_options=opts,providers=["CPUExecutionProvider"])
        return _ort

def estimate(im):
    h,w=im.shape[:2]
    sample=cv.resize(im,(120,120),interpolation=cv.INTER_AREA)
    if max(cv.meanStdDev(sample)[1].ravel())<2.0:
        return np.zeros((h,w),np.float32)
    shape=tuple(max(14*10,round(k*42/max(h,w))*14) for k in (w,h))
    a=cv.resize(im,shape,interpolation=cv.INTER_AREA)[:,:,::-1].astype(np.float32)/255
    a=(a-np.float32([.485,.456,.406]))/np.float32([.229,.224,.225])
    s=get_session()
    d=s.run(None,{s.get_inputs()[0].name:np.ascontiguousarray(a.transpose(2,0,1)[None])})[0].squeeze()
    lo,hi=np.percentile(d,[.6,99.6])
    if not np.isfinite(hi-lo) or hi-lo<1e-5: return np.zeros((h,w),np.float32)
    return cv.resize(np.float32((d-lo)/(hi-lo)),(w,h),interpolation=cv.INTER_CUBIC).clip(0,1)

def threshold(d):
    t,_=cv.threshold(np.uint8(d*255),0,255,cv.THRESH_BINARY|cv.THRESH_OTSU)
    return int(np.clip(round(t*100/255),12,87))

def radius(r):
    return cv.getStructuringElement(cv.MORPH_ELLIPSE,(2*r+1,2*r+1))

def selection(im,d,level=None,strokes=None,refine=True):
    """Otsu depth grouping, local colour refinement, and optional normalised manual strokes."""
    if level is None: level=threshold(d)
    h,w=d.shape
    raw=np.uint8(d>=level/100)*255
    m=cv.morphologyEx(raw,cv.MORPH_CLOSE,radius(max(1,round(.0025*min(w,h)))))
    if refine and .015<np.mean(m)/255<.975:
        # Narrow uncertain band. GrabCut uses local edge colours, not a semantic wrist model.
        scale=min(1,840/max(h,w))
        size=(max(4,round(w*scale)),max(4,round(h*scale)))
        sm=cv.resize(m,size,interpolation=cv.INTER_NEAREST)
        rgb=resize(im,*size)
        k=radius(max(3,round(min(size)*.011)))
        seed=np.where(sm>0,cv.GC_PR_FGD,cv.GC_PR_BGD).astype(np.uint8)
        seed[cv.dilate(sm,k)==0]=cv.GC_BGD
        seed[cv.erode(sm,k)>0]=cv.GC_FGD
        if (seed==0).any() and (seed==1).any():
            try:
                cv.setRNGSeed(871)
                cv.grabCut(rgb,seed,None,np.zeros((1,65),np.float64),np.zeros((1,65),np.float64),2,cv.GC_INIT_WITH_MASK)
                v=np.uint8((seed==1)|(seed==3))*255
                v=cv.medianBlur(v,3)
                v=cv.resize(v,(w,h),interpolation=cv.INTER_LINEAR)
                m[v>127]=255
                m[v<=127]=0
            except cv.error:
                pass
    for stroke in (strokes or []):
        pts=np.array([(round(x*(w-1)),round(y*(h-1))) for x,y in stroke.get("p",[])],np.int32)
        if len(pts):
            size=max(1,round(float(stroke.get("r",.015))*min(w,h)))
            colour=255 if stroke.get("add",True) else 0
            cv.polylines(m,[pts],False,colour,2*size)
            cv.circle(m,tuple(pts[0]),size,colour,-1)
            cv.circle(m,tuple(pts[-1]),size,colour,-1)
    return m

def mask_diagnostics(mask,d):
    frac=(mask>127).mean()
    if frac<.025 or frac>.955: return "选区太小或占满画面，已改用整图轻推。"
    fg,bg=d[mask>127],d[mask<=127]
    if len(fg) and len(bg) and np.mean(fg)-np.mean(bg)<.13:
        return "前后景深度相近，已改用整图轻推。"
    return ""

def fill_hidden(im,mask,d):
    """Extrapolate only the background hidden behind foreground using nearest border + inpainting."""
    h,w=mask.shape
    s=min(1,680/max(h,w))
    W,H=max(16,round(w*s)),max(16,round(h*s))
    small=resize(im,W,H)
    low=cv.resize(d,(W,H),interpolation=cv.INTER_AREA)
    m=cv.dilate(cv.resize(mask,(W,H),interpolation=cv.INTER_NEAREST),radius(3))
    if m.min()==255:raise ValueError("没有可用背景，请降低选区面积。")
    _,labels=cv.distanceTransformWithLabels(m,cv.DIST_L2,5,labelType=cv.DIST_LABEL_PIXEL)
    idx=np.maximum(labels-1,0)
    nearest=small[m==0][idx]
    farther=low[m==0][idx]
    # Smooth only the concealed area, avoiding the dark ghost left by dissolving to the source.
    near=cv.GaussianBlur(nearest,(0,0),max(1.8,min(H,W)/125))
    inner=cv.erode(m,radius(min(36,max(8,round(W*.073)))))
    base=small.copy()
    base[m>0]=near[m>0]
    ring=cv.subtract(m,inner)
    restored=cv.inpaint(base,ring,3,cv.INPAINT_NS)
    concealed=cv.addWeighted(restored,.54,near,.46,0)
    concealed=cv.GaussianBlur(concealed,(0,0),1.65)
    alpha=cv.GaussianBlur(cv.dilate(mask,radius(max(2,round(w*.0025)))),(0,0),max(.9,w*.0015))
    a3=cv.cvtColor(alpha,cv.COLOR_GRAY2BGR)
    bg=cv.add(cv.multiply(resize(concealed,w,h),a3,scale=1/255.),cv.multiply(im,255-a3,scale=1/255.))
    far=cv.GaussianBlur(farther,(0,0),3.5)
    return bg,cv.resize(far,(w,h),interpolation=cv.INTER_LINEAR)

def output_size(im,aspect,width):
    h,w=im.shape[:2]
    ratio=ASPECTS[aspect] if aspect in ASPECTS else w/h
    if aspect=="original": ratio=max(.25,min(4,ratio))
    sw=int(width)
    if ratio>=1: h0,w0=sw,int(round(sw*ratio/2))*2
    else: w0,h0=sw,int(round(sw/ratio/2))*2
    if max(w0,h0)>2560:
        r=2560/max(w0,h0)
        w0,h0=(int(round(z*r/2))*2 for z in (w0,h0))
    return (max(2,w0),max(2,h0))

def frame_crop(im,d,mask,out,focus=(.5,.5)):
    h,w=im.shape[:2]; ow,oh=out
    r=min(w/ow,h/oh)
    W,H=min(w,round(ow*r)),min(h,round(oh*r))
    x=int(np.clip(round(focus[0]*w-W/2),0,w-W))
    y=int(np.clip(round(focus[1]*h-H/2),0,h-H))
    def crop(a):
        if a is None:return None
        return resize(a[y:y+H,x:x+W],ow,oh)
    return crop(im),crop(d),crop(mask),((focus[0]*w-x)/W,(focus[1]*h-y)/H)

def rot(ax,ay,az):
    u,v,b=np.deg2rad([ax,ay,az]); x,y,z=np.cos([u,v,b]);a,c,e=np.sin([u,v,b])
    return np.float64([[z,-e,0],[e,z,0],[0,0,1]])@np.float64([[y,0,c],[0,1,0],[-c,0,y]])@np.float64([[1,0,0],[0,x,-a],[0,a,x]])

class Projection:
    """Back-project camera rays to a depth surface, then reproject after a rigid 3D pose change.

    Solves K^-1 p = R^-1((K'^-1 q) z' - t) / z by fixed point iteration
    on inverse depth. Uniform depth has the exact perspective-plane solution.
    """
    def __init__(self,w,h):
        self.w,self.h=w,h
        self.f=max(w,h)*1.18
        self.cx,self.cy=(w-1)/2,(h-1)/2
        self.sw,self.sh=max(28,math.ceil(w/5)),max(28,math.ceil(h/5))
        self.sx,self.sy=w/self.sw,h/self.sh
        self.x,self.y=np.meshgrid((np.arange(self.sw,dtype=np.float32)+.5)*self.sx-.5,(np.arange(self.sh,dtype=np.float32)+.5)*self.sy-.5)
    def rays(self,R,t,zoom,inv):
        x=(self.x-self.cx)/(self.f*zoom)
        y=(self.y-self.cy)/(self.f*zoom)
        a=R.T.astype(np.float32)
        tx,ty,tz=a@np.float32(t)
        z=a[2,0]*x+a[2,1]*y+a[2,2]
        u=(a[0,0]*x+a[0,1]*y+a[0,2])/z
        v=(a[1,0]*x+a[1,1]*y+a[1,2])/z
        u0=self.f*u+self.cx
        v0=self.f*v+self.cy
        ux=self.f*(u*tz-tx)
        vy=self.f*(v*tz-ty)
        di=inv
        for _ in range(2):
            px=(u0+di*ux+.5)/self.sx-.5
            py=(v0+di*vy+.5)/self.sy-.5
            di=cv.remap(inv,px,py,cv.INTER_LINEAR,borderMode=cv.BORDER_REPLICATE)
        # Upsample only displacement to avoid clamping the last input rows to the same ray.
        mx=cv.resize(u0+di*ux-self.x,(self.w,self.h),interpolation=cv.INTER_LINEAR)
        my=cv.resize(v0+di*vy-self.y,(self.w,self.h),interpolation=cv.INTER_LINEAR)
        mx+=np.arange(self.w,dtype=np.float32)
        my+=np.arange(self.h,dtype=np.float32)[:,None]
        return mx,my
    def point(self,x,y):
        return np.float64([(x*self.w-self.cx)/self.f,(y*self.h-self.cy)/self.f,1])
    def depth(self,a):
        return cv.GaussianBlur(cv.resize(np.float32(a),(self.sw,self.sh),interpolation=cv.INTER_AREA),(0,0),1.4)

def composite(fg,bg):
    a=cv.cvtColor(fg[:,:,3],cv.COLOR_GRAY2BGR)
    return cv.add(cv.multiply(fg[:,:,:3],a,scale=1/255.),cv.multiply(bg,255-a,scale=1/255.))

@dataclass
class Settings:
    aspect:str="3:4"
    width:int=720
    fps:int=24
    seconds:float=3
    amplitude:float=1
    focus:tuple=(.5,.5)
    loop:bool=True
    fit:bool=False

class Scene:
    def __init__(self,im,settings:Settings,layered=True,depth=None,mask=None,level=None,strokes=None):
        self.s=settings
        self.reason=""
        self.mask=None
        self.rect=None
        out=self.out=output_size(im,settings.aspect,settings.width)
        if settings.fit and abs(im.shape[1]/im.shape[0]-out[0]/out[1])>.005:
            ow,oh=out
            srcw,srch=im.shape[1],im.shape[0]
            q=min(ow/srcw,oh/srch)
            fw,fh=max(2,round(srcw*q)),max(2,round(srch*q))
            self.rect=((ow-fw)//2,(oh-fh)//2,fw,fh)
            bg=frame_crop(im,None,None,out,settings.focus)[0]
            self.backdrop=np.uint8(cv.GaussianBlur(bg,(0,0),max(12,ow*.039))*.64)
            out=(fw,fh)
        if layered:
            if depth is None: depth=estimate(im)
            if mask is None: mask=selection(im,depth,level,strokes)
        self.im,self.depth,self.mask,self.focus=frame_crop(im,depth,mask,out,settings.focus)
        self.w,self.h=w,h=out
        self.cam=Projection(w,h)
        self.full=self.cam.depth(np.ones((self.cam.sh,self.cam.sw),np.float32))
        if layered:
            self.reason=mask_diagnostics(self.mask,self.depth)
            if not self.reason: self.divide()
    def divide(self):
        w,h=self.w,self.h
        d=self.depth; m=self.mask
        self.bg,bg_d=fill_hidden(self.im,m,d)
        a=cv.GaussianBlur(m,(0,0),max(.72,min(w,h)/880))
        self.fg=cv.merge((*cv.split(self.im),a))
        self.far=self.cam.depth(.27+.42*np.clip(bg_d,0,1))
        # Compress foreground depth variations to preserve package printing and the grip.
        mm=m>127
        center=float(np.median(d[mm]))
        soft=cv.GaussianBlur(np.where(mm,d,center).astype(np.float32),(0,0),max(3,w/48))
        self.near=self.cam.depth(1+.16*np.clip(soft-center,-.32,.42))
        yy,xx=np.where(mm)
        xx2=xx[yy>=np.percentile(yy,90)]
        px=float(np.median(xx2)/w)
        py=float(np.clip(np.percentile(yy,97)/h,.48,.97))
        self.pivot=self.cam.point(px,py)
    def frame(self,mode,progress):
        if self.reason:mode="push"
        A=self.s.amplitude
        tau=progress*2*math.pi
        p=.5-.5*math.cos(tau if self.s.loop else tau*.5)
        # Position and first derivative join across the loop. There is no endpoint frame duplication.
        swing=math.sin(tau)*(.86+.14*math.cos(tau)) if self.s.loop else 2*p-1
        lift=(1-math.cos(tau))/2 if self.s.loop else math.sin(math.pi*p)
        cam=self.cam
        fx,fy=self.focus
        def sample(src,R,T,z,D,solid=False):
            a,b=cam.rays(R,T,z,D)
            return cv.remap(src,a,b,cv.INTER_CUBIC if self.w>=500 else cv.INTER_LINEAR,borderMode=cv.BORDER_REPLICATE if solid else cv.BORDER_REFLECT_101)
        if mode=='push':
            anchor=cam.point(fx,fy)
            ans=sample(self.im,np.eye(3),anchor*(-.065*A*p),1.,self.full,True)
        elif mode=='slide':
            # Aim slightly behind the subject and translate along a short camera track.
            delta=A*np.array([.050*cam.w/cam.f*swing,.018*cam.h/cam.f*lift,-.032*lift])
            R=rot(.54*A*lift,-1.68*swing*A*cam.w/cam.h if cam.w<cam.h else -1.68*swing*A,0)
            z=1+.062*A
            bg=sample(self.bg,R,delta,z,self.far)
            fg=sample(self.fg,R,delta,z,self.near,True)
            ans=composite(fg,bg)
        elif mode=='wrist':
            # Hand and product turn together about the contact point, no new fingers or letters.
            q=(math.sin(tau-.4)*.82+.18*math.sin(2*tau+.1)) if self.s.loop else swing
            R=rot(-.32*A*lift,.15*A*swing,-.19*A*swing)
            T=A*np.array([.009*swing*cam.w/cam.f,.012*lift*cam.h/cam.f,-.003*lift])
            z=1+.039*A
            bg=sample(self.bg,R,T,z,self.far)
            pose=rot(-1.9*A*lift,5.4*A*q,3.05*A*q)
            pivot=self.pivot
            axis=R@(pivot-pose@pivot+np.array([.005*q*A,-.009*A*lift,-.028*A*lift]))
            fg=sample(self.fg,R@pose,T+axis,z,self.near,True)
            ans=composite(fg,bg)
        else:raise ValueError("未找到动作")
        if self.rect:
            x,y,w,h=self.rect
            b=self.backdrop.copy()
            b[y:y+h,x:x+w]=ans
            return b
        return ans

class Cancelled(Exception):pass

def encode(scene,mode,path,progress=None,caption=None,callback=None):
    path=Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    fps=scene.s.fps
    count=int(round(scene.s.seconds*fps))
    W,H=scene.out
    partial=path.with_name("."+path.stem+'.'+uuid.uuid4().hex[:8]+'.part.mp4')
    opts=[ffmpeg(),'-nostdin','-v','error','-f','rawvideo','-pix_fmt','bgr24','-s:v',f'{W}x{H}','-r',str(fps),'-i','pipe:0','-an','-vf','scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p','-c:v','libx264','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-preset','veryfast','-crf','16','-threads','4','-movflags','+faststart','-y',str(partial)]
    p=subprocess.Popen(opts,stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    try:
        for i in range(count):
            fr=scene.frame(mode,i/(count if scene.s.loop else max(1,count-1)))
            if callback: callback(i,fr)
            if caption: fr=add_caption(fr,caption)
            p.stdin.write(fr.tobytes())
            if progress:progress(i+1,count)
        p.stdin.close()
        err=p.stderr.read().decode("utf8","replace")
        if p.wait()!=0:raise RuntimeError('视频编码失败 '+err[:260])
        if not partial.exists() or partial.stat().st_size<300:raise RuntimeError('生成文件为空。')
        os.replace(partial,path)
    finally:
        if p.poll() is None:
            p.kill()
            p.wait()
        p.stderr.close()
        partial.unlink(missing_ok=True)

@lru_cache(maxsize=24)
def font(size,bold=True):
    for f in (Path(os.getenv("WINDIR","C:/Windows"))/"Fonts"/("msyhbd.ttc" if bold else "msyh.ttc"),
              Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"),
              Path("/System/Library/Fonts/PingFang.ttc")):
        if f.is_file():return ImageFont.truetype(str(f),size=size)
    return ImageFont.load_default(size=size)

def add_caption(frame,caption):
    """Fixed captions are applied after projection. They are not model prompts."""
    h,w=frame.shape[:2]
    line=caption.strip().splitlines()[:3]
    size=round(w*.047)
    while size>12:
        f=font(size)
        if max(f.getlength(txt) for txt in line)<w*.89:break
        size-=1
    rect=frame[0:min(h,round(h*.1+len(line)*size*1.65)),:]
    im=Image.fromarray(cv.cvtColor(rect,cv.COLOR_BGR2RGB)); dr=ImageDraw.Draw(im)
    for i,txt in enumerate(line):
        dr.text((round(.052*w),round(.055*h+i*size*1.4)),txt,font=f,fill="#fffaf1",stroke_width=max(1,size//20),stroke_fill="#2d241c",anchor="lt")
    frame[:rect.shape[0]]=cv.cvtColor(np.asarray(im),cv.COLOR_RGB2BGR)
    return frame

def gif(src,dest):
    out=Path(dest)
    temp=out.with_name("."+uuid.uuid4().hex[:10]+".gif")
    try:
        filt="fps=12,scale='if(gt(iw,ih),-2,360)':'if(gt(iw,ih),360,-2)':flags=lanczos,split[s0][s1];[s0]palettegen=stats_mode=full:max_colors=224[p];[s1][p]paletteuse=dither=bayer:bayer_scale=4"
        r=subprocess.run([ffmpeg(),'-loglevel','error','-nostdin','-i',str(src),'-vf',filt,'-loop','0','-y',str(temp)],capture_output=True,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0),timeout=120)
        if r.returncode:raise RuntimeError('GIF 导出失败')
        os.replace(temp,out)
    finally:
        temp.unlink(missing_ok=True)
