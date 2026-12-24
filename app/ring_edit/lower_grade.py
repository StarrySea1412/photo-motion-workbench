"""Tools used only for finishing the approved AI clips, with a tracked jewellery pass."""
from pathlib import Path
import cv2 as cv, numpy as np,sys,subprocess,json
HERE=Path(__file__).resolve().parent
BASE=HERE.parents[1]
sys.path.insert(0,str(BASE/'app'))
from engine import ffmpeg, gif
s=BASE/'示例'
UP=s/'橙花戒指_第二次抬杯_智谱原片.mp4'
DOWN=s/'橙花戒指_第三次续拍_智谱原片.mp4'
with np.load(HERE/'calibration.npz',allow_pickle=False) as cal:
    pa,pb,lut,steady=(cal[k] for k in ('up','down','lut','timing'))
cv.setNumThreads(4)
def smoothstep(k,a=0.,b=1.):
    t=np.clip((k-a)/(b-a),0,1)
    return t*t*(3-2*t)
def grade(im,k):
    # Match the evening light between the two independently generated takes.
    z=np.arange(256,dtype=np.float32)[:,None]
    gain=(smoothstep(k,7,92)*np.array([5.5,6.,2.5]))[None,:]
    val=lut+gain*smoothstep(z,6,68)*(1-smoothstep(z,184,250))
    return cv.LUT(im,np.uint8(np.clip(val+.5,0,255)).reshape(256,1,3))
class RingPass:
    def __init__(self):
        from strands import Strand
        self.strand=Strand()
        full=cv.resize(cv.imdecode(np.fromfile(s/'橙花戒指_01_穿搭封面.png',dtype=np.uint8),1),(960,1280),interpolation=cv.INTER_AREA)
        self.plate=full[477:637,484:644].astype(np.float32)
        # Only the ornament and adjoining beads are sampled. Never bring over a disk of skin.
        self.petals=np.zeros((160,160),np.float32)
        pts=np.int32([[541,533],[551,529],[564,536],[570,530],[582,529],[589,536],[588,547],[585,551],[595,555],[597,563],[592,575],[584,579],[576,577],[573,588],[561,592],[550,588],[549,578],[536,577],[530,569],[531,555],[541,549],[538,541]])-[484,477]
        cv.fillPoly(self.petals,[pts.astype('int32')],1.)
        self.beads=np.zeros_like(self.petals)
        cv.polylines(self.beads,[np.int32([[516,533],[524,533],[535,538],[545,543]])-[484,477]],False,1.,14)
        cv.polylines(self.beads,[np.int32([[582,572],[593,580],[601,591],[604,600]])-[484,477]],False,1.,14)
        yy,xx=np.mgrid[-80:80,-80:80].astype('float32')
        self.core=np.exp(-(xx*xx+yy*yy)/100.)
        self.Y,self.X=yy,xx
        self.petals=cv.GaussianBlur(cv.dilate(self.petals,np.ones((5,5),np.uint8)),(0,0),2.4)
        contour=np.zeros_like(self.petals)
        pts=np.int32([[58,58],[63,55],[68,55],[74,60],[78,64],[84,56],[90,53],[97,54],[101,59],[101,66],[95,75],[102,77],[108,82],[109,89],[105,97],[99,99],[91,96],[88,103],[84,110],[78,112],[71,110],[68,106],[67,96],[62,98],[55,95],[51,90],[52,84],[56,79],[64,75],[58,70],[57,62]])
        cv.fillPoly(contour,[pts],1.)
        self.tight=cv.GaussianBlur(contour,(0,0),.88)
        self.beads=cv.GaussianBlur(self.beads,(0,0),2.3)
    def apply(self,im,data,k,lower=False,strength=1.):
        pose=data[k]
        px,py=np.rint(pose[4:]).astype(int)
        mat=pose[:4].reshape(2,2)
        M=np.c_[mat,np.float32(pose[4:]-[px,py]+80-mat@[80,80])]
        def warp(src):return cv.warpAffine(src,M,(160,160),flags=cv.INTER_LINEAR,borderMode=cv.BORDER_REPLICATE)
        ad=(data[min(len(data)-1,k+1),4:]-data[max(k-1,0),4:])*.5
        speed=float(np.linalg.norm(ad))
        if lower and self.strand:self.strand(im,pose,k,speed)
        tile=im[py-80:py+80,px-80:px+80]
        raw=tile.astype(np.float32)
        plate=warp(self.plate)
        petal=warp(self.petals)
        core=warp(self.core)
        band=warp(self.beads)
        # Transfer broad scene light, leaving glints, moving shadows and skin in the video.
        turn=float(smoothstep(k,54,105)) if lower else 0.
        shine=float(smoothstep(k,140,161)) if lower else 0.
        facing=float(smoothstep(k,126,154)) if lower else 0.
        if facing>0:
            petal=petal*(1.-facing)+warp(self.tight)*facing
        delta=cv.GaussianBlur(raw-plate,(0,0),11.5)
        lum=delta.mean(2,keepdims=True)
        lit=plate+np.clip(delta*.47+lum*.42,-59,23)
        lit[:,:,0]-=(6*turn-2*shine)*petal
        lit[:,:,1]-=(2*shine)*petal
        lit[:,:,2]+=turn*7*petal
        # Retain the actual moving highlights and shadows of the original footage.
        glint=raw.mean(2)-cv.GaussianBlur(raw.mean(2),(0,0),3.6)
        lit+=np.clip(glint,-16,23)[:,:,None]*(.26-.14*shine)
        base=raw
        if facing>0:
            # Remove only orange spill outside the tracked five-petal silhouette.
            L,A,B=cv.split(cv.cvtColor(tile,cv.COLOR_BGR2Lab).astype('float32'))
            chroma=B-128-.34*(A-128)
            rad=np.hypot(self.X,self.Y)
            spill=(chroma>16.0)&(rad<39.)&(raw[:,:,2]>155)&((raw[:,:,2]-raw[:,:,0])>74)
            spill=cv.dilate(spill.astype('uint8'),np.ones((5,5),'uint8'))
            opaque=(petal>.22).astype('uint8')
            neutral=cv.inpaint(tile,cv.bitwise_or(spill,opaque),4,cv.INPAINT_NS)
            neutral=cv.GaussianBlur(neutral.astype('float32'),(0,0),1.1)
            spill=cv.GaussianBlur(spill.astype('float32'),(0,0),1.1)
            base=raw+facing*spill[:,:,None]*(neutral-raw)
            # Contact shadow on the finger, cast away from the window.
            shadow=cv.GaussianBlur(np.roll(petal,(2,3),axis=(0,1)),(0,0),3.0)
            base*=1.-(shadow*facing*.22)[:,:,None]
            # Pass the broad glow through the petals, preserving the occlusion of the band.
            side=np.clip(.41-self.X/38.+self.Y/130.,0,1)
            lit+=shine*side[:,:,None]*np.array([-4,10,11],dtype='float32')
            lit+=shine*(1.-side[:,:,None])*np.array([-7,-7,-4],dtype='float32')
            edge=petal*(1.-cv.GaussianBlur(petal,(0,0),1.8))
            lit+=(edge*shine*(53+47*side))[:,:,None]
            lit-=(core*shine)[:,:,None]*np.float32([-13,-6,0])
            lit+=shine*cv.GaussianBlur(np.clip(glint,0,36),(0,0),2.5)[:,:,None]*.9
        # Realistic local exposure of the ornament while the hand moves.
        sig=.48+.15*turn+.36*min(1.,speed/9.)-.18*shine
        lit=cv.GaussianBlur(lit,(0,0),sig)
        if speed>2.2:
            x,y=ad*min(.41,4.7/(speed+1.e-5))
            ker=np.zeros((9,9),np.float32)
            for t in np.linspace(-.5,.5,19):
                xx,yy=4+t*x,4+t*y;i,j=int(xx),int(yy)
                ker[j:j+2,i:i+2]+=np.outer([1-yy+j,yy-j],[1-xx+i,xx-i])
            lit=cv.filter2D(lit,-1,ker/ker.sum())
        band_factor=.66*(1.-float(smoothstep(k,46,85))) if lower else .76
        amount=(.78+.08*turn+.128*facing if lower else .825)
        alpha=np.maximum(band*band_factor,petal*amount+core*(.95-amount))
        tile[:]=np.uint8(np.clip(base+alpha[:,:,None]*strength*(lit-base)+.5,0,255))
        return im
def video(out,frames,fps=37,crf=14):
    proc=None
    try:
        for k,f in enumerate(frames):
            if not k:
                h,wi=f.shape[:2]
                proc=subprocess.Popen([ffmpeg(),'-loglevel','error','-nostdin','-y','-f','rawvideo','-pix_fmt','bgr24','-s',f'{wi}x{h}','-r',str(fps),'-i','pipe:0','-an','-c:v','libx264','-preset','fast','-threads','5','-crf',str(crf),'-pix_fmt','yuv420p','-movflags','+faststart',str(out)],stdin=subprocess.PIPE)
            assert f.shape==(h,wi,3) and f.dtype==np.uint8
            proc.stdin.write(f.tobytes())
        proc.stdin.close()
        assert proc.wait(timeout=90)==0
        print(out.name,k+1,'frames',out.stat().st_size,flush=True)
    finally:
        if proc and proc.poll() is None:proc.kill();proc.wait()
def read(src,start=0,stop=None):
    cap=cv.VideoCapture(str(src))
    try:
        count=int(cap.get(7))
        if start:cap.set(1,start)
        for i in range(start,stop or count):
            ok,im=cap.read();assert ok
            yield im
    finally:cap.release()
