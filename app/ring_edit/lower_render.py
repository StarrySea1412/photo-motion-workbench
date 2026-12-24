"""Finish the independent upward and downward shots without reversing the action."""
from lower_grade import *
gy,gx=np.mgrid[:1280,:960].astype('float32')
grid=np.stack([gx,gy],axis=2)
def motion_pair(a,b,scale=.5):
    h=int(a.shape[0]*scale);wi=int(a.shape[1]*scale)
    aa,bb=[cv.resize(cv.cvtColor(q,cv.COLOR_BGR2GRAY),(wi,h),interpolation=cv.INTER_AREA) for q in [a,b]]
    def of(g,h):
        dis=cv.DISOpticalFlow_create(cv.DISOPTICAL_FLOW_PRESET_MEDIUM)
        flow=dis.calc(g,h,None)
        return cv.resize(flow,(a.shape[1],a.shape[0]))/scale
    return of(aa,bb),of(bb,aa)
def morph(a,b,t,flows=None):
    if t<1.e-5:return a
    if t>1-1.e-5:return b
    u,v=flows if flows is not None else motion_pair(a,b)
    def move(src,d,x):
        return cv.remap(src,grid-d*x,None,cv.INTER_LINEAR,borderMode=cv.BORDER_REPLICATE)
    return cv.addWeighted(move(a,u,t),1-t,move(b,v,1-t),t,0.)
def step(frames,u):
    i=int(np.floor(u))
    if u-i<.0001:return frames[i]
    return morph(frames[i],frames[i+1],u-i)
def hermite(a,b,v0,v1,i,n):
    t=i/n
    return a+(b-a)*t*t*(3.-2.*t)+n*t*(1.-t)*(v0*(1.-t)-v1*t)
def up_take(fx,start=65):
    times=list(np.arange(start,116))+[hermite(116,126,1.,.013,i,15) for i in range(16)]
    frames={}; stream=enumerate(read(UP,start,127),start)
    for u in times:
        t=float(np.interp(u,np.arange(len(steady)),steady))
        if abs(t-round(t))<.018:t=float(round(t))
        while int(np.ceil(t)) not in frames:
            i,f=next(stream)
            frames[i]=fx.apply(f,pa,i)
        yield step(frames,t)
        for j in list(frames):
            if j<int(t):del frames[j]
def down_take(fx,start=0,end=189):
    for i,im in enumerate(read(DOWN,start,end),start):
        yield fx.apply(grade(im,i),pb,i,True)
def natural():
    fx=RingPass()
    for a in up_take(fx):
        yield a
    downs=down_take(fx)
    b=next(downs)
    flows=motion_pair(a,b,.75)
    for i in range(1,4):yield morph(a,b,i/4.,flows)
    yield b
    yield from downs
