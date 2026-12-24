"""Animate the two sections of beadwork along the turning finger.
Only the moving clip is rendered. The macro shot supplies the bead material."""
import cv2 as cv, numpy as np
from pathlib import Path

# Paths in the flower's moving coordinate frame. Invisible ends are clipped by the finger.
keys=np.float32([
# time     upper strand from setting to finger seam                 lower strand
 [44,  -21,-12, -31,-17, -40,-18, -46,-15,-49,-12,   20,13, 27,18, 36,21, 41,25,45,30],
 [58,  -22,-13, -33,-21, -40,-22, -46,-22,-48,-20,   20,14, 27,19, 34,23, 39,28,42,31],
 [65,  -24,-15, -33,-21, -40,-23, -45,-23,-48,-22,   20,14, 27,19, 33,23, 37,26,41,29],
 [74,  -23,-17, -32,-26, -39,-30, -45,-31,-50,-31,   20,17, 26,20, 31,23, 34,25,36,27],
 [83,  -22,-19, -31,-28, -38,-35, -43,-39,-48,-40,   21,17, 25,21, 30,23, 34,25,36,26],
 [90,  -21,-21, -29,-32, -34,-40, -37,-44,-39,-45,   21,17, 25,21, 30,23, 34,25,37,26],
 [100, -20,-23, -27,-34, -31,-43, -33,-49,-36,-54,   22,17, 26,20, 30,21, 33,22,36,22],
 [109, -20,-24, -26,-36, -29,-47, -33,-53,-36,-56,   23,16, 27,19, 31,20, 35,21,39,20],
 [121, -17,-25, -23,-38, -26,-49, -27,-57,-28,-61,   24,15, 30,18, 36,19, 42,18,46,16],
 [129, -15,-26, -20,-43, -21,-54, -20,-64,-18,-70,   25,14, 32,16, 39,15, 47,13,54,11],
 [142, -9,-28,  -14,-44, -17,-59, -15,-71,-11,-78,   26,11, 35,13, 46,13, 57,10,68,5],
 [149, -6,-29,  -10,-50, -12,-67, -8,-78, -3,-83,    27,10, 38,12, 52,12, 63,10,77,4],
 [158, -3,-31,  -7,-52,  -5,-72,  0,-83,  6,-87,     28,8,  42,11, 58,11, 75,7,90,0],
 [164,  1,-31,  -2,-53,  -3,-73,  1,-84,  12,-88,    28,8,  43,11, 59,11, 77,6,96,-2],
 [172, 1,-31,    0,-54,  -1,-73,  5,-82,  17,-87,    28,8,  44,11, 62,11, 80,6,100,-3],
 [181, 1,-32,    0,-55,   1,-74,  8,-83,  22,-87,    28,8,  44,12, 65,11, 84,6,102,-2],
 [188, 2,-32,    1,-55,   2,-73,  9,-83,  23,-87,    28,8,  46,12, 66,11, 85,6,102,-2]
])
def smooth(x,lo,hi):
    t=np.clip((x-lo)/(hi-lo),0,1);return t*t*(3-2*t)

class Strand:
    def __init__(self):
        path=Path(__file__).resolve().parents[2]/'示例'/'橙花戒指_02_手部近景.png'
        self.ref=cv.imdecode(np.fromfile(path,dtype='uint8'),cv.IMREAD_COLOR).astype('float32')
        self.paths=cv.GaussianBlur(np.float32([np.interp(np.arange(189),keys[:,0],col) for col in keys[:,1:].T]).T,(1,15),0,sigmaY=2.,borderType=cv.BORDER_REPLICATE).reshape(-1,2,5,2)
        self.y,self.x=np.mgrid[-13:14,-13:14].astype('float32')

    def __call__(self,im,pose,k,speed):
        if k<=46:return
        strength=float(smooth(k,46,80))
        brightness=float(smooth(k,135,165))
        x,y=np.rint(pose[4:]).astype(int)
        src=im[y-115:y+115,x-115:x+115].astype('float32')
        guide=src.copy()
        alpha=np.zeros((230,230),np.float32)
        color=np.zeros_like(src)
        for side,path in enumerate(self.paths[k]):
            path=np.vstack([np.zeros((1,2),np.float32),path])
            arclen=np.r_[0,np.cumsum(np.linalg.norm(np.diff(path,axis=0),axis=1))]
            end=arclen[-1]
            def point(length):
                return np.float32([np.interp(length,arclen,axis) for axis in path.T])
            # The elevation of the glass balls above the band is constant. Pitch contracts at the far edge.
            for j,d in reversed(list(enumerate([22.,36.0,49.8,63.1,75.8,86.9,96.1,103.8,110.4]))):
                amt=float(smooth(end-d,-1,10))
                if amt<.01:continue
                p=point(d)
                vec=point(d+4)-point(d-4)
                angle=np.arctan2(vec[1],vec[0])
                if not side:angle+=np.pi
                foreshorten=1.-.20*float(smooth(d/end,.56,1.))
                size=(7.2+1.05*float(smooth(k,91,153)))*(.97 if side else 1.08)
                u,v=p+(pose[4:]-[x,y])
                xi,yi=round(u),round(v)
                rr=np.s_[yi+102:yi+129,xi+102:xi+129]
                X,Y=self.x+xi-u,self.y+yi-v
                tx=(X*np.cos(angle)+Y*np.sin(angle))/(size*foreshorten)
                ty=(Y*np.cos(angle)-X*np.sin(angle))/size
                a=(1.-smooth(tx*tx+ty*ty,.64,1.22))*amt
                # Sample one of the actual translucent beads from the supplied close-up.
                if not side and j%3==1:ox,oy,theta=294.3,353.7,.28
                elif (j+side)%2==0:ox,oy,theta=384.2,416.1,.78
                else:ox,oy,theta=397.8,427.2,.73
                mx=np.float32(ox+(tx*np.cos(theta)-ty*np.sin(theta))*10.6)
                my=np.float32(oy+(ty*np.cos(theta)+tx*np.sin(theta))*10.8)
                tex=cv.remap(self.ref,mx,my,cv.INTER_CUBIC)
                # Transmitted light, with a warmer edge and a highlight facing the window.
                trans=.65+.13*foreshorten+.085*brightness+.047*np.sin(.063*k+j*2)
                tex=tex*trans+np.float32([5.,6.,3.])
                gloss=np.exp(-((tx-.22-.19*np.sin(.039*k+j))**2+(ty+.55)**2)/.048)
                tex+=gloss[:,:,None]*(54.+52*brightness)
                tex+=np.clip(guide[rr]-np.float32([86,115,149]),-50,70)*.18
                color[rr]=color[rr]*(1.-a[:,:,None])+tex*a[:,:,None]
                alpha[rr]+=a*(1.-alpha[rr])
        sig=.77+min(1.,float(speed)/8.)*.59-.15*brightness
        if brightness>0.:
            # Quiet the fine chain pattern left outside the silhouette by the generator.
            # Preserve the groove between the fingers and leave skin highlights intact.
            gy,gx=np.mgrid[-115:115,-115:115].astype('float32')
            collar=cv.GaussianBlur(cv.dilate(alpha,np.ones((9,9),'uint8')),(0,0),1.65)
            shade=cv.GaussianBlur(src,(0,0),3.8)
            weight=collar*smooth(-gy,32,43)*(1.-smooth(-gy,77,89))
            src+=(shade-src)*(weight*brightness*.85)[:,:,None]
        shadow=cv.GaussianBlur(np.roll(alpha,(2,1),axis=(0,1)),(0,0),2.5)
        alpha=cv.GaussianBlur(alpha,(0,0),sig)
        color=cv.GaussianBlur(color,(0,0),sig)
        blend=strength*(.72+.14*brightness)
        src=src*(1.-shadow*blend*.11)[:,:,None]
        mixed=src*(1.-alpha*blend)[:,:,None]+color*blend
        im[y-115:y+115,x-115:x+115]=np.uint8(np.clip(mixed+.5,0,255))
