"""Movable soft light on annotated cylindrical and ellipsoidal surfaces for video.
No segmentation, learned weights, generated textures, or geometry edits.
"""
from __future__ import annotations
import math
import numpy as np

class Reflection:
    def __init__(self,im,kind,coords):
        h,w=im.shape[:2]
        cx,cy,rx,ry,deg=coords
        a=math.radians(deg)
        c,s=math.cos(a),math.sin(a)
        dx,dy=rx*w,ry*h
        wx,wy=abs(c*dx)+abs(s*dy),abs(s*dx)+abs(c*dy)
        self.x=slice(max(0,int(cx*w-wx-2)),min(w,math.ceil(cx*w+wx+2)))
        self.y=slice(max(0,int(cy*h-wy-2)),min(h,math.ceil(cy*h+wy+2)))
        r,t=np.mgrid[self.y,self.x].astype('float32')
        X=t-cx*w;Y=r-cy*h
        u=(c*X+s*Y)/dx;v=(-s*X+c*Y)/dy
        self.metal=kind=='metal'
        # Surface normals in camera space; a cylindrical wall does not curve along v.
        q=u*u if self.metal else u*u+v*v
        feather=np.minimum(1-q,1-abs(v)) if self.metal else 1-q
        m=np.clip(feather*6,0,1)
        self.mask=m*m*(3-2*m)
        self.nx=u*c if self.metal else u*c-v*s
        self.ny=u*s if self.metal else u*s+v*c
        self.nz=np.sqrt(np.clip(1-q,0,1))
        self.base=im[self.y,self.x].astype('float32')/255
        self.tone=np.float32([.64,.88,1.0]) if self.metal else np.float32([.86,.96,1])
        self.phase=(cx-.5)*2.7+(.5-cy)*.81
    def draw(self,im,phase):
        # A moving stripbox reflected by metal, or a small window reflected by glass.
        angle=phase+self.phase
        if self.metal:
            hx=-.12+.56*math.sin(angle-.96)
            hy=.15*hx
        else:
            hx=.40*math.sin(angle-.78)
            hy=-.36+.11*math.sin(angle+.15)
        hz=math.sqrt(1-hx*hx-hy*hy)
        d=np.clip(self.nx*hx+self.ny*hy+self.nz*hz,0,1)
        pulse=.6+.4*math.cos(angle-.28)
        if self.metal:
            gloss=.11*d**13+.235*d**92
        else:
            gloss=.10*d**16+.58*d**165
        out=self.base+(1-self.base)*self.tone*(self.mask*gloss*pulse)[:,:,None]
        dst=im[self.y,self.x]
        np.maximum(dst,np.uint8(out*255+.5),out=dst)
