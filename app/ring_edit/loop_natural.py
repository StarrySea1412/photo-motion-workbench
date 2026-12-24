"""A four second forward loop with an articulated match at the cupping hand."""
from loop_guides import *
from PIL import Image, ImageDraw, ImageFont
def light(im,x,y,strength):
    # normalise the broad light on the cup, hand and forearm as they enter the same patch of sun
    if abs(strength)<.0001:return im
    u,v=np.mgrid[0:160,0:120].astype('float32')
    dx=v*8+3.5-x;dy=u*8+3.5-y
    d=np.exp(-.5*((dx-23)**2/196**2+(dy-18)**2/189**2))
    cup=np.exp(-.5*((dx-307)**2/183**2+(dy+116)**2/144**2))
    weight=cv.resize(np.float32(d+.47*cup),(960,1280),interpolation=cv.INTER_CUBIC)
    t=im.astype('float32')
    scale=(1.-smoothstep(t.mean(2),200,252)*.94)*smoothstep(t.mean(2),12,66)
    t+=(strength*weight*scale)[:,:,None]*np.float32([.96,.96,1.])
    return np.uint8(np.clip(t+.5,0,255))
def close_loop(a,b,n=20):
    # Spatial key points guide the correspondence even where the two takes have different shadows.
    A,B=knots[:,:2],knots[:,2:]
    phi=A[:,0]; psi=A[:,1]
    region=np.clip((psi-225.)/150.,0.,1.)*np.clip((phi-130.)/210.,0.,1.)*np.clip((1120.-psi)/200.,0.,1.)
    # carry on moving briefly, then settle into the lift. Avoid distorting the ring.
    curveA=np.array([-2.35,5.75])
    curveB=np.array([.13,.54])
    bandA=pb[100];bandB=pa[75]
    for i in range(1,n):
        t=i/n
        j=float(smoothstep(t))
        arc=(curveA*(1-t)-curveB*t)*t*(1-t)*n
        mid=A+(B-A)*j+arc*region[:,None]
        c=bandA*(1.-j)+bandB*j
        c[4:]+=arc
        def guided(img,data,goal):
            delta=tps(mid,goal,.00036)
            # Artwork has a coherent orientation across the two frames.
            x,y=np.rint(c[4:]).astype(int)
            g=grid[y-115:y+115,x-115:x+115]
            jac=data[:4].reshape(2,2)@np.linalg.inv(c[:4].reshape(2,2))
            coords=(g-c[4:])@jac.T+data[4:]
            blend=1-smoothstep(np.hypot(g[:,:,0]-c[4],g[:,:,1]-c[5]),34.,98.)
            roi=delta[y-115:y+115,x-115:x+115]
            roi+=blend[:,:,None]*(coords-g-roi)
            # prevent any drift of generation mark
            delta[1160:,750:]*=(1.-smoothstep(gy[1160:,750:],1160.,1194.)*smoothstep(gx[1160:,750:],750.,767.))[:,:,None]
            return move(img,grid+delta)
        aa=guided(a,bandA,A)
        bb=guided(b,bandB,B)
        weight=float(smoothstep(t,.13,.89))
        # During hand-over, prioritise the sharpest matching fine detail on each side.
        yield cv.addWeighted(aa,1-weight,bb,weight,0.)
def shortloop():
    fx=RingPass()
    for i,im in enumerate(up_take(fx,75)):
        if i<=14:
            im=light(im,*pa[75+i,4:],-5*(1-smoothstep(i,0,14)))
        if not i:first=im
        yield im
    a=im
    downs=down_take(fx,36,101)
    b=next(downs)
    f=motion_pair(a,b,.75)
    for i in range(1,8):
        t=hermite(0.,1.,.031,.014,i,8.)
        yield morph(a,b,t,f)
    yield b
    for i,im in enumerate(downs,37):
        im=light(im,*pb[i,4:],20.*smoothstep(i,55,100))
        yield im
    yield from close_loop(im,first,20)
def compare(old,loop):
    heading=Image.new('RGB',(1448,104),'#F8F5ED'); pen=ImageDraw.Draw(heading)
    font=ImageFont.truetype('msyhbd.ttc',36)
    small=ImageFont.truetype('msyh.ttc',28)
    for dx,n,t,col in [(0,'上一版','抬杯后倒放','#776754'),(728,'这次','抬杯后接放杯续拍','#295338')]:
        pen.rounded_rectangle((dx+26,21,dx+174,82),radius=30,fill=col)
        pen.text((dx+100,47),n,anchor='mm',font=small,fill='white')
        pen.text((dx+201,46),t,anchor='lm',font=font,fill='#223128')
    panel=np.full((1064,1448,3),[237,245,248],np.uint8)
    panel[:104]=cv.cvtColor(np.asarray(heading),cv.COLOR_RGB2BGR)
    for i,(a,b) in enumerate(zip(read(old),read(loop),strict=True)):
        panel[104:,:720]=cv.resize(a,(720,960),interpolation=cv.INTER_AREA)
        panel[104:,728:]=cv.resize(b,(720,960),interpolation=cv.INTER_AREA)
        yield panel
