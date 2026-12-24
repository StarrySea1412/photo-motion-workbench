"""Short original cues for the two edits and the project reel. No sampled music."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths import *

import numpy as np, wave
sr=48000
def write(label,duration,chords,notes,accents=()):
    rng=np.random.default_rng(145)
    count=round(sr*duration)
    out=np.zeros((count,2),dtype=np.float64)
    def panput(sig,at,level,side):
        a=round(sr*at);b=min(a+len(sig),count)
        if a<0 or b<=a:return
        out[a:b]+=sig[:b-a,None]*level*np.sqrt([.5-.5*side,.5+.5*side])
    def felt(midi,at,level,side=0,sustain=1.75,bass=False):
        freq=440*2**((midi-69)/12)
        t=np.arange(round(sr*min(4.3,sustain*2.3)))/sr
        phase=2*np.pi*freq*t
        if bass:
            env=(1-np.exp(-120*t))*np.exp(-3.45*t/sustain)
            a=env*(np.sin(phase+.085*np.exp(-4.7*t))+.26*np.sin(2*phase)+.065*np.sin(3*phase))
        else:
            env=(1-np.exp(-260*t))*np.exp(-3.45*t/sustain)
            a=env*(.67*np.sin(phase+.4*np.exp(-6*t)*np.sin(2.001*phase))+.28*np.sin(phase*1.0012)
               +.165*np.sin(2.002*phase+.2)*np.exp(-2.5*t)+.135*np.sin(3.005*phase)*np.exp(-4.2*t))
            a+=rng.normal(0,.012,len(t))*np.exp(-50*t)
        panput(a,at,level,side)
    def breath(at,d,g,pan):
        n=round(sr*d);t=np.arange(n)/sr
        a=np.convolve(rng.standard_normal(n),np.hanning(24)/3,'same')
        b=a-np.convolve(a,np.hanning(68)/33.5,'same')
        panput(b*np.sin(np.pi*t/d)**2,at,g,pan)
    for ix,(pos,low,vs,vel) in enumerate(chords):
        felt(low,pos+.02,.21*vel,-.06,1.67,True)
        for i,v in enumerate(vs):
            felt(v,pos+.014*i+.015*(i%2),(.108-.006*i)*vel,-.48+.275*i,2.3-i*.05)
        if ix%2==0:breath(pos+.20,.67,.009,.16 if ix%4==0 else -.28)
    for j,(k,m,vol) in enumerate(notes):
        felt(m,k,vol,.18+.12*math.sin(j*1.7),1.80 if vol<.065 else 2.03)
    for t in accents:
        x=np.arange(sr)/sr
        a=sum(np.sin(x*2*np.pi*hz)*np.exp(-x*(9+ix*4))*amp for ix,(hz,amp) in enumerate([(1053,.54),(1742,.34),(2577,.24),(3884,.12)]))
        panput(a*(1-np.exp(-x*1800)),t,.028,.28)
    for i,m in enumerate([.019,.047,.078,.128,.198,.256,.328]):
        k=round(sr*m);out[k:]+=out[:-k,::-1]*(.091-i*.009)
    t=np.arange(count)/sr
    out*=np.clip(t/.018,0,1)[:,None]*np.clip((duration-t)/.76,0,1)[:,None]**1.64
    out=.78*out/(np.max(np.abs(out))+1e-9)
    with wave.open(str(W/(label+'.wav')),'wb') as f:
        f.setparams((2,2,sr,count,'NONE','PCM'))
        f.writeframes(np.rint(out*32767).astype('<i2').tobytes())
    print(label,duration,'peak, rms',np.max(abs(out)),np.sqrt((out**2).mean()).round(4))
ring=[(.05,38,[54,57,61,64],.93),(1.29,35,[50,54,57,61],.72),(2.5,40,[52,55,59,62],.88),
 (3.78,33,[49,55,59,64],.60),(4.8,38,[54,57,61,64],.96),(5.98,42,[52,57,61,64],.71),
 (7.00,35,[54,57,61,62],.81),(8.09,40,[50,55,59,64],.60),(8.86,38,[54,57,59,64],.74)]
mel=[(.19,66,.086),(.61,69,.094),(.88,73,.076),(1.59,71,.066),(2.08,69,.062),(2.6,67,.080),(3.06,71,.061),(3.34,74,.062),(4.09,76,.061),(4.94,78,.073),(5.34,76,.052),(5.58,73,.061),(6.38,69,.059),(7.14,66,.084),(7.6,69,.079),(8.21,67,.062),(8.44,64,.053),(8.94,66,.081),(9.15,69,.037)]
oil=[(.03,38,[54,57,59,64],.95),(1.45,35,[54,57,61,62],.75),(2.83,40,[52,55,59,62],.9),(3.65,33,[49,55,57,64],.66),(4.65,38,[54,57,61,64],.81)]
oilmel=[(.24,69,.08),(.69,73,.071),(1.16,76,.056),(1.84,78,.084),(2.31,76,.064),(2.91,74,.076),(3.28,71,.056),(3.86,69,.079),(4.29,64,.041),(4.82,66,.085),(5.03,69,.050)]
if __name__=='__main__':
    write('ring',10,ring,mel,[2.54,4.82])
    write('oil',6,oil,oilmel)
    def shift(seq,s):return [(x[0]+s,*x[1:]) for x in seq]
    write('talk',26,ring+shift(oil,10)+shift(ring,16),mel+shift(oilmel,10)+shift(mel,16),[2.54,4.82,18.54,20.82])
