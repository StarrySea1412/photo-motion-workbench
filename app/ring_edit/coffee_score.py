"""Original miniature arrangement, stereo, 48 kHz. Notes numbered as MIDI pitches."""
import numpy as np,wave
from pathlib import Path
def render(out,*,short=False):
    sr=48000
    dur=6.0 if short else 11.0
    length=round(sr*dur)
    mix=np.zeros((length,2),np.float64)
    rng=np.random.default_rng(716)
    def put(x,t,gain,pan=0):
        start=round(sr*t)
        if start>=length:return
        if short:
            # Ring through the repeat point so the end of the second bar leads into the first.
            stereo=x[:,None]*gain*np.sqrt([.5-pan*.5,.5+pan*.5])
            n=min(len(x),length-start)
            mix[start:start+n]+=stereo[:n]
            if n<len(x):mix[:len(x)-n]+=stereo[n:]
            return
        x=x[:min(len(x),length-start)]*gain
        mix[start:start+len(x)] += x[:,None]*np.sqrt([.5-pan*.5,.5+pan*.5])
    def key(m,t,g,pan=0,warm=0):
        s=np.arange(0,3*sr)/sr
        p=(2*np.pi*440*2**((m-69)/12))*s
        h=np.exp(-s*4.5)
        k=np.exp(-s*(1.9+warm*.6))
        z=np.sin(p+(.39+.31*h)*np.sin(2.003*p+.22)+.18*np.sin(3.0009*p)*h)
        m= .84*z+.12*np.sin(2*p+.1)+.12*h*np.sin(5.002*p+.8)+.14*np.sin(p*1.002+.01)
        snd=(1-np.exp(-s*270))*k*m*(1+.04*np.sin(s*2*np.pi*3.8))
        put(snd,t,g,pan)
    def bass(m,t,g):
        s=np.arange(0,sr*2)/sr
        p=2*np.pi*440*2**((m-69)/12)*(s+.0003*(1-np.exp(-s*55)))
        v=np.exp(-s*2.4)*(1-np.exp(-s*120))*(np.sin(p)+.18*np.sin(p*2+.3)+.06*np.sin(3*p+.6)*np.exp(-s*4))
        put(v,t,g)
    def brush(t,g,pan,speed=1.):
        s=np.arange(int(sr*.24))/sr
        v=rng.normal(size=len(s))
        v=np.convolve(v,[.14,.31,.26,.09,-.06,-.12,-.26,-.22,-.14],'same')
        v*=np.exp(-s*speed*29)*(1-np.exp(-s*260))
        put(v,t,g,pan)
    def ceramic(t,g):
        s=np.arange(sr)/sr
        for j,(f,w) in enumerate([(1124,.43),(1739,.6),(2444,.31),(3712,.11),(4589,.08)]):
            v=np.sin(np.pi*2*f*s)*w*np.exp(-s*(7+j*4.8))*(1-np.exp(-s*4000))
            put(v,t,g,.25)
        brush(t,g*.31,.3,1.4)
    # Original music for an 11-second cut. Leave space for the hand to drop.
    harm=[(.04,[52,57,61,66,69],38), (1.36,[49,56,59,62,65],37),
          (2.43,[49,56,59,64,68],30), (3.64,[51,57,61,66],35),
          (4.65,[50,55,59,64,66],40), (5.92,[49,55,59,64,66],33),
          (6.68,[50,57,61,64,66],38), (8.05,[47,54,57,61,64],35),
          (8.86,[45,52,55,59,62],33), (9.50,[50,57,59,64,66],38)]
    if short:
        # Two bars at 80 BPM. Leave room for the sip on the third beat.
        harm=[(.014,[50,57,61,64,66],38),(1.50,[49,56,59,64],42),
              (3.005,[50,55,59,62,66],31),(4.5,[49,55,59,64,66],33)]
    for i,(ts,chord,root) in enumerate(harm):
        vel=[.9,.68,1.04,.86,.94,.74,.88,.58,.62,.96][i]
        for j,p in enumerate(chord):
            key(p,ts+.012+j*(.028 if i in (0,2,4,9) else .011), (.084-.003*j)*vel, -.34+j*.13,.26)
        bass(root,ts+.026,.162*vel)
        if short:
            bass(root+7,ts+.936,.055)
            brush(ts+.003,.021,-.18,.93)
            brush(ts+.755,.017,.22,.82)
            brush(ts+1.142,.011,.31,1.24)
            continue
        if i in (0,2,4,6):bass(root+7,ts+1.03,.055)
        if i not in (7,8,9):
            brush(ts+.012,.018,-.22,.64)
            brush(ts+.647,.016,.22,1.06)
            brush(ts+.84,.008,.29,1.91)
    melody=[(.21,69,.070),(.52,73,.081),(.82,76,.073),(1.54,77,.067),(2.15,73,.045),
         (2.57,80,.062),(3.02,76,.068),(3.39,73,.048),(3.89,71,.068),(4.14,69,.047),
         (4.78,67,.067),(5.29,71,.059),(5.58,74,.065),(6.12,76,.058),
         (6.88,73,.065),(7.56,69,.064),(8.21,66,.051),(8.95,64,.049),(9.61,66,.07),
         (9.78,69,.047),(9.98,76,.04)]
    if short:
        melody=[(.163,69,.067),(.568,73,.086),(.792,76,.067),(1.533,73,.071),
                (2.284,69,.062),(2.848,71,.048),(3.04,74,.064),(3.56,78,.081),
                (3.802,76,.073),(4.55,73,.057),(5.092,71,.065),(5.32,69,.047)]
    for i,(t,m,g) in enumerate(melody):
        key(m,t,g,.15+.16*np.sin(i))
    if short:
        ceramic(3.012,.014);ceramic(4.527,.010)
    else:
        ceramic(2.439,.020);ceramic(9.503,.013)
    # Very quiet cloth movements. No sampled speech or recorded music.
    for start,d,amp,pan in [(.37,.91,.009,-.23),(7.13,1.62,.011,-.18)]:
        t=np.arange(round(d*sr))/sr
        x=np.convolve(rng.normal(size=len(t)),np.ones(16)/4.,'same')
        z=np.convolve(x,np.ones(58)/58.,'same')
        put((x-z)*np.sin(np.pi*t/d)**2, start, amp,pan)
    # soft early reflections, wide room
    for a,d in enumerate([.031,.046,.069,.114,.161,.218,.314]):
        k=round(sr*d)
        if short:mix+=np.roll(mix[:,::-1],k,axis=0)*(.091-a*.009)
        else:mix[k:]+=mix[:-k,::-1]*(.091-a*.009)
    s=np.arange(length)/sr
    if short:
        mix*=np.minimum(np.clip(s/.006,0,1),np.clip((dur-s)/.006,0,1))[:,None]
    else:mix*=np.clip(s/.016,0,1)[:,None]*np.minimum(1.,(dur-s)/.79)[:,None]**1.7
    mix=0.79*mix/np.max(abs(mix))
    with wave.open(str(out),'wb') as f:
        f.setparams((2,2,sr,length,'NONE','not compressed'))
        f.writeframes(np.int16(mix*32767).tobytes())
    if not short:print('RMS',np.mean(mix**2)**.5,'Tail',np.mean(mix[-4800:]**2)**.5)
