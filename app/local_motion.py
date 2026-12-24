"""Local cinematography for one photograph. All coordinates refer to the fitted canvas."""
from __future__ import annotations
import math
import cv2 as cv
import numpy as np
from assets import guard

TAU = math.tau
sin, cos = math.sin, math.cos

def checked_motion(raw):
    """Only allow finite, bounded shot instructions. No scripting or arbitrary file inputs."""
    guard(isinstance(raw,dict),'局部动作应该是 JSON 对象。')
    kind=raw.get('kind')
    guard(kind in ('pendant','facets','flame','steam'),'未知的局部动作。')
    def num(x,a,b):
        guard(type(x) in (float,int) and math.isfinite(x) and a<=x<=b,'局部动作参数越界。')
        return x
    def vec(v,count=2):
        guard(isinstance(v,list) and len(v)==count,'局部动作坐标需要成对填写。')
        return [num(z,0,1) for z in v]
    result=dict(kind=kind,at=vec(raw.get('at')))
    if kind=='facets':
        result['second']=vec(raw.get('second'))
        guard(math.dist(result['at'],result['second'])>.04,'请选择两个不同的焦点。')
    else:
        lo,hi={'flame':(.022,.32),'steam':(.12,.78),'pendant':(.009,.21)}[kind]
        result['height']=num(raw.get('height'),lo,hi)
    if kind in ('facets','pendant'):
        cues=raw.get('cues',[])
        guard(isinstance(cues,list) and len(cues)<=20,'每个镜头最多可标注 20 个反光点。')
        result['cues']=[vec(p,3) for p in cues]
    guard(set(raw)<=set(result),'此动作不支持这些额外参数。')
    return result

def f32(x):
    return np.asarray(x,dtype='float32')

def smooth(x):
    x=np.clip(x,0,1)
    return x*x*(3-2*x)

def to8(im):
    return np.uint8(np.clip(im+.5,0,255))

def mix(a,b,alpha):
    return cv.blendLinear(a,b,1-alpha,alpha)

def light(im,mask,color):
    """Modulate incident light, including the shoulders of the camera response."""
    src=im.astype('float32')
    power=1+mask[:,:,None]*f32(color)
    return to8(src*power/np.maximum(.36,1+(power-1)*src*(.81/255)))

class Effect:
    def __init__(self,im,data,n):
        self.im=im
        self.h,self.w=im.shape[:2]
        self.data=data
        self.n=n
        self.x,self.y=float(data['at'][0]*self.w),float(data['at'][1]*self.h)
        self.length=data.get('height',0)*self.h
        self.tiny=(self.w//4,self.h//4)
        self.xx,self.yy=np.meshgrid(np.arange(self.tiny[0],dtype='float32')*4+1.5,
                                    np.arange(self.tiny[1],dtype='float32')*4+1.5)
    def full(self,a):
        return cv.resize(f32(a),(self.w,self.h),interpolation=cv.INTER_CUBIC)
    def sparkle(self,frame,p,metal):
        # Bright directions are chosen by hand on the real facets, never random stars.
        for ix,(x,y,turn) in enumerate(self.data['cues']):
            moment=math.remainder(p-turn*TAU,TAU)
            if abs(moment)>.61:continue
            pulse=math.exp(-(moment/.103)**2)
            shimmer=math.exp(-(moment/.26)**2)
            u,v=x*self.w,y*self.h
            r=43 if metal else 64
            x0=max(0,int(u)-r);x1=min(self.w,int(u)+r+1)
            y0=max(0,int(v)-r);y1=min(self.h,int(v)+r+1)
            area=frame[y0:y1,x0:x1]
            dy,dx=np.mgrid[y0:y1,x0:x1].astype('float32')
            dx-=u;dy-=v
            a=.22+.1*sin(p)
            s,c=sin(a),cos(a)
            du,dv=c*dx-s*dy,s*dx+c*dy
            radius2=dx*dx+dy*dy
            ray=22 if metal else 35
            halo=(np.exp(-radius2/(.20*r*r))*.16+np.exp(-radius2/(.018*r*r))*.55)
            diffraction=np.exp(-np.abs(du)*1.32-(dv/ray)**2)+np.exp(-np.abs(dv)*1.04-(du/ray)**2)
            energy=halo*shimmer+(.54*diffraction+.87*np.exp(-radius2/13))*pulse
            rgb=f32([.68,.94,1.]) if metal else f32([1,.98,.91])
            area[:]=to8(255-(255-f32(area))*np.exp(-energy[:,:,None]*rgb*1.92))

class Flame(Effect):
    """Anchor at the wick. Re-project the light emitted by the flame above the rim."""
    def __init__(self,im,data,n):
        super().__init__(im,data,n)
        x,y,L=self.x,self.y,self.length
        x0=max(0,int(x-.75*L));x1=min(self.w,math.ceil(x+.75*L))
        y0=max(0,int(y-1.4*L));y1=min(self.h,math.ceil(y)+1)
        self.roi=(slice(y0,y1),slice(x0,x1))
        patch=f32(im[self.roi])
        yy,xx=np.indices(patch.shape[:2],dtype='float32')
        self.u=xx;self.v=yy
        self.height=(y-y0-yy)/L
        self.xlocal=x-x0
        # Infer the wax and glass behind the emission from either side of the plume.
        axis=x-x0+L*.032*self.height
        radius=(.29-.15*np.clip(self.height,0,1))*L
        left=cv.remap(patch,axis-radius,yy,cv.INTER_LINEAR,borderMode=cv.BORDER_REPLICATE)
        right=cv.remap(patch,axis+radius,yy,cv.INTER_LINEAR,borderMode=cv.BORDER_REPLICATE)
        background=left+(right-left)*smooth(.5+.5*(xx-axis)/radius)[:,:,None]
        hull=smooth((1.067-self.height)*26)*smooth((1-abs(xx-axis)/radius)*3.4)*smooth(self.height*15)
        self.base=patch+hull[:,:,None]*(background-patch)
        self.energy=patch-self.base
        self.power=np.exp(-((self.xx-x)**2+1.1*(self.yy-y+L*.31)**2)/(12.7*L*L))
        self.glow=np.exp(-((self.xx-x)**2+(self.yy-y+L*.46)**2)/(.88*L*L))
    def draw(self,p,k):
        # Brief drafts interrupt the steadier high-frequency flame fluctuations.
        draft=math.exp(-(math.remainder(p-1.72,TAU)/.36)**2)-.7*math.exp(-(math.remainder(p-4.66,TAU)/.48)**2)
        lean=.177*draft+.056*sin(4*p)+.032*sin(7*p+.37)+.013*sin(15*p+1)
        lift=.070*sin(5*p+.15)+.034*sin(13*p)+.020*sin(23*p+.22)-.091*abs(draft)
        z=np.maximum(self.height,0)
        bend=lean*z**1.42+.045*z*np.sin(9*p-z*5)+.012*z*np.sin(21*p-z*8)
        width=1-.31*lift-.19*abs(lean)*z+.025*z*np.sin(11*p-3*z)
        sx=(self.u-self.xlocal-self.length*bend)/np.maximum(.74,width)+self.xlocal
        sy=self.v+self.length*z*lift/(1+lift)
        emission=cv.remap(self.energy,f32(sx),f32(sy),cv.INTER_LINEAR,borderMode=cv.BORDER_CONSTANT)
        image=self.im.copy()
        image[self.roi]=to8(self.base+emission)
        intensity=.96*lift-.38*abs(lean)+.021*sin(17*p+.7)+.010*sin(31*p)
        level=self.power*(.09+intensity*1.15)+self.glow*(.046+intensity*.23)
        return light(image,self.full(level),[.53,.89,1.13])

class Steam(Effect):
    """A buoyant, dissipating vapour field advected by a time-varying curl field."""
    def __init__(self,im,data,n):
        super().__init__(im,data,n)
        self.step=0
        self.fade=max(3,round(.24*n))
        self.start=[]
        self.x0=max(0,int(self.x-self.length*.75));self.x1=min(self.w,math.ceil(self.x+self.length*.75))
        self.y0=max(0,int(self.y-self.length));self.y1=min(self.h,math.ceil(self.y)+1)
        size=256
        self.density=np.zeros((size,384),np.float32)
        self.Y,self.X=np.indices(self.density.shape,dtype='float32')
        self.z=(size-1-self.Y)/(size-1)
        self.ax=self.X-191.5
        self.falloff=smooth(self.z*12)*smooth((1-self.z)*2.3)*smooth((188-abs(self.ax))/50)
        self.vx=np.zeros_like(self.X);self.vy=np.zeros_like(self.X)
        self.noise=np.random.default_rng(42).normal(0,1,(3,26,30)).astype('float32')
        for j in range(92): self.advance()
        for j in range(self.fade): self.start.append(self.advance())
    def advance(self):
        t=self.step/30
        self.step+=1
        X,Y,A,Z=self.X,self.Y,self.ax,self.z
        # Stream function gradients keep the billows rotating as they ascend.
        field=self.noise[0]*cos(t*1.35)+self.noise[1]*sin(t*1.35)+self.noise[2]*.33
        stream=cv.remap(field,X*.047+t*.51,Y*.047+t*3.26,cv.INTER_CUBIC,borderMode=cv.BORDER_WRAP)
        curlx=cv.Sobel(stream,-1,0,1,ksize=3,scale=1.05)
        curly=-cv.Sobel(stream,-1,1,0,ksize=3,scale=1.05)
        wind=.42+.85*np.sin(2.9*t-9.8*Z)+.75*np.sin(4.3*Z-.92*t)
        wx=wind*(.48+.68*Z)+.24*np.sin(Y*.15+7.4*t+X*.04)
        drift=.38+Z*.81
        # Semi-Lagrangian co-transport. The upward acceleration depends on local density.
        vx=.82*self.vx+.18*(wx+curlx*drift)
        vy=.85*self.vy+.15*(2.61+1.32*Z+1.42*self.density+curly*drift)
        self.vx=cv.GaussianBlur(vx,(3,3),.61)
        self.vy=cv.GaussianBlur(vy,(3,3),.61)
        den=cv.remap(self.density,X-self.vx,Y+self.vy,cv.INTER_LINEAR,borderMode=cv.BORDER_CONSTANT)
        den=cv.GaussianBlur(den,(3,3),.38)*.979
        for ix,offset in enumerate((-48,-20,6,37,55)):
            v=.55+.32*sin(4.2*t+ix*2.45)+.10*sin(t*8.1+ix*.82)
            x=offset+7*sin(2.24*t+ix)+4*sin(4.37*t+ix*2)
            den[-19:]+=np.exp(-((A[-19:]-x)/(5.3+ix*.45))**2-((Y[-19:]-246)/7)**2)*(.25*v)
        self.density=den
        return self.falloff*den
    def draw(self,p,k):
        den=self.advance()
        i=k-self.n+self.fade
        if i>=0:
            a=(1-cos(math.pi*(i+1)/(self.fade+1)))*.5
            den=den*(1-a)+self.start[i]*a
        blur=cv.GaussianBlur(den,(0,0),.85)
        soft=cv.GaussianBlur(den,(0,0),5.1)
        alpha=1-np.exp(-(.66*blur+.065*soft))
        size=round(self.length*1.5),round(self.length)
        opacity=cv.resize(alpha,size,interpolation=cv.INTER_CUBIC)
        x1=self.x0-round(self.x-.75*self.length)
        y1=self.y0-round(self.y-self.length)
        x1=max(0,x1);y1=max(0,y1)
        width=min(size[0]-x1,self.x1-self.x0);height=min(size[1]-y1,self.y1-self.y0)
        out=self.im.copy()
        part=out[self.y0:self.y0+height,self.x0:self.x0+width]
        cover=opacity[y1:y1+height,x1:x1+width,None]
        part[:]=to8(f32(part)+(f32([230,246,255])-f32(part))*cover)
        return out

class Pendant(Effect):
    """A small rigid pendant hinged at an annotated jump ring. Keep the chain fixed."""
    def __init__(self,im,data,n):
        super().__init__(im,data,n)
        L=self.length
        x,y=self.x,self.y
        x0=max(0,int(x-L));x1=min(self.w,int(x+L))
        y0=max(0,int(y-.25*L));y1=min(self.h,int(y+1.55*L))
        self.roi=(slice(y0,y1),slice(x0,x1))
        sy,sx=np.mgrid[y0:y1,x0:x1].astype('float32')
        self.u=sx-x;self.v=sy-y
        self.origin=x-x0,y-y0
        self.blend=smooth((1.37-self.v/L)*5)*smooth((.79-abs(self.u)/L)*4)*smooth(self.v/L*12)
        base=im[self.roi]
        self.row=cv.cvtColor(base,cv.COLOR_BGR2GRAY).astype('float32')
        self.metal=smooth((self.row-154)/65)*smooth((.44-abs(self.u)/L)*8)*smooth((1.05-self.v/L)*12)
        # A gentle key crosses the clavicle diagonally. Anatomical features stay untouched.
        self.diagonal=(self.xx-x)*.0012+(self.yy-y)*.00061
        self.base=cv.resize(im,self.tiny,interpolation=cv.INTER_AREA)
        self.base=to8(self.full(cv.GaussianBlur(self.base,(0,0),1.55)))
        self.radial=np.hypot((self.xx-x)*.00098,(self.yy-y)*.00126)
    def draw(self,p,k):
        source=self.im.copy()
        self.sparkle(source,p,True)
        L=self.length
        # Damped pendular response to two movements. The same pose recurs at the loop.
        impulse=math.exp(-(math.remainder(p-1.14,TAU)/.94)**2)
        second=math.exp(-(math.remainder(p-4.29,TAU)/.81)**2)
        a=(.039*sin(3*p-.4)+(.102*impulse+.076*second)*sin(8*p-.84)+.037*sin(p+.16))
        s,c=sin(a),cos(a)
        u=self.u*c+self.v*s
        v=self.v*c-self.u*s
        sx,sy=self.origin
        patch=source[self.roi]
        shifted=cv.remap(patch,u+sx,v+sy,cv.INTER_CUBIC,borderMode=cv.BORDER_REFLECT_101)
        metal=cv.remap(self.metal,u+sx,v+sy,cv.INTER_LINEAR,borderMode=cv.BORDER_CONSTANT)
        spec=np.exp(-((u/L-.29*sin(2*p+.77)-a*1.2)/.148)**2)*metal
        shifted=to8(shifted+(255-shifted)*spec[:,:,None]*.87)
        patch[:]=mix(patch,shifted,self.blend)
        pos=cos(p-.32)*.59
        window=.29*np.exp(-((self.diagonal-pos)/.31)**2)-.092
        out=light(source,self.full(window),[.78,.98,1.05])
        dof=.37*smooth((self.radial-.31)/.54)*(.63+.37*cos(p))
        return mix(out,self.base,np.clip(self.full(dof),0,1))

class Facets(Effect):
    """Move the focal plane between two physical points. Optics never change the stones' outline."""
    def __init__(self,im,data,n):
        super().__init__(im,data,n)
        b=data['second'];dx=b[0]*self.w-self.x;dy=b[1]*self.h-self.y
        self.z=((self.xx-self.x)*dx+(self.yy-self.y)*dy)/(dx*dx+dy*dy)
        small=cv.resize(im,(self.w//2,self.h//2),interpolation=cv.INTER_AREA)
        self.soft=cv.resize(cv.GaussianBlur(small,(0,0),1.35),(self.w,self.h),interpolation=cv.INTER_LINEAR)
        self.blur=to8(self.full(cv.GaussianBlur(cv.resize(im,self.tiny,interpolation=cv.INTER_AREA),(0,0),1.8)))
        self.shadow=self.xx*.00107+self.yy*.00068
        self.tint=f32([.73,.91,1.]);self.diam=[]
        # Select only saturated parts of the two annotated gems. Preserve every bead and prong.
        for x,y in [(self.x,self.y),(b[0]*self.w,b[1]*self.h)]:
            r=max(15,min(112,int(math.hypot(dx,dy)*.32)))
            x0=max(0,int(x)-r);x1=min(self.w,int(x)+r)
            y0=max(0,int(y)-r);y1=min(self.h,int(y)+r)
            roi=(slice(y0,y1),slice(x0,x1))
            v,u=np.mgrid[y0:y1,x0:x1].astype('float32')
            tile=f32(im[roi])
            sat=smooth((tile.max(2)-tile.min(2)-31)/57)
            sat*=smooth((1-np.hypot(v-y,u-x)/r)*3.8)
            self.diam.append((roi,sat,(u-x+(v-y)*.49)/r))
    def draw(self,p,k):
        focus=smooth(.5-.63*cos(p-.24))
        d=np.abs(self.z-focus)
        a=.82*smooth((d-.18)*1.51)
        b=.85*smooth((d-.59)*1.7)
        image=mix(self.im,self.soft,np.clip(self.full(a),0,1))
        image=mix(image,self.blur,np.clip(self.full(b),0,1))
        # Two defocused leaves between the set and a low, warm sun.
        center=.97-.44*cos(p-.16)
        s=self.shadow-center+.043*np.sin(self.yy*.0083+sin(p+.57))
        mask=-.44*np.exp(-((s+.4)/.138)**2)-.37*np.exp(-((s-.29)/.113)**2)+.29*np.exp(-(s/.21)**2)-.012
        image=light(image,self.full(mask),self.tint)
        for i,(roi,sat,uv) in enumerate(self.diam):
            pos=.96*sin(p*2+i*1.6-.4)
            ray=sat*np.exp(-((uv-pos)/.19)**2)
            zone=image[roi]
            flash=ray[:,:,None]*f32([.53,.31,.12])*(1-abs(i-focus)*.92)
            zone[:]=to8(zone+(255-zone)*flash)
        self.sparkle(image,p,False)
        return image

def prepare(im,shot):
    motion=shot.get('motion')
    if not motion:return None
    cls={'pendant':Pendant,'facets':Facets,'steam':Steam,'flame':Flame}[motion['kind']]
    return cls(im,motion,shot['frames'])
