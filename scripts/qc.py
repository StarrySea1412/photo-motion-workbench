import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths import *

import cv2 as cv,numpy as np
def check(v,n,dims,fname,cutlists,count=5):
    raw=sp.check_output([str(PROBE),'-v','error','-count_frames','-show_streams','-show_format','-of','json',str(v)])
    probe=json.loads(raw); a,b=probe['streams']
    assert (a['width'],a['height'])==dims and a['pix_fmt']=='yuv420p' and a['codec_name']=='h264' and a['avg_frame_rate']=='30/1'
    assert a['color_space']=='bt709' and a['color_transfer']=='bt709' and a['color_primaries']=='bt709'
    assert int(a['nb_read_frames'])==n and b['codec_name']=='aac' and int(b['sample_rate'])==48000 and b['channels']==2
    assert abs(float(a['duration'])-n/30)<.01 and abs(float(b['duration'])-n/30)<.03
    buf=v.read_bytes();assert 0<buf.find(b'moov')<buf.find(b'mdat')
    audio=np.frombuffer(sp.check_output([str(F),'-v','error','-i',str(v),'-map','0:a:0','-ac','2','-ar','48000','-f','f32le','-']),dtype='<f4').reshape(-1,2)
    def db(sample):return round(10*np.log10((sample**2).mean()+1e-12),1).item()
    stats={'name':v.name,'width':dims[0],'height':dims[1],'duration':round(n/30,2),'frames':n,'fps':30,'video':'H.264, BT.709','audio':'AAC, 48 kHz, stereo','rms_dbfs':db(audio),'tail_100ms_dbfs':db(audio[-4800:]),'peak':round(float(np.abs(audio).max()),3)}
    assert stats['tail_100ms_dbfs']< -52 and stats['peak']<1 and -31<stats['rms_dbfs']<-12
    print(stats,flush=True)
    vcap=cv.VideoCapture(str(v)); table=[];mini=[];prev=None;diff=[];posters={}
    want={0,n-1,*range(0,n,30),*cutlists}; ww=226 if dims[0]<dims[1] else 376;hh=round(ww*dims[1]/dims[0])
    for j in range(n):
        ok,im=vcap.read()
        assert ok
        sm=cv.resize(im,(96,96),interpolation=cv.INTER_AREA)
        assert sm.std()>5 and 7<sm.mean()<251
        diff.append(0 if prev is None else cv.absdiff(prev,sm).mean())
        prev=sm
        if j in want:
            m=cv.resize(im,(ww,hh),interpolation=cv.INTER_AREA)
            for thick,col in [(3,(5,5,5)),(1,(252,252,252))]:
                cv.putText(m,str(j),(6,hh-10),cv.FONT_HERSHEY_SIMPLEX,.5,col,thick,cv.LINE_AA)
            table.append(m)
        if j in [0,18,35,50,60,93,121,155,172,177,268,294,n-1]:
            cv.imencode('.jpg',im,[cv.IMWRITE_JPEG_QUALITY,96])[1].tofile(W/f'{fname}{j}.jpg')
    assert not vcap.read()[0];vcap.release()
    stats['visual_breaks']=[i for i,val in enumerate(diff) if val>14]
    print('cuts',stats['visual_breaks'][:20],flush=True)
    while len(table)%count:table.append(np.full_like(table[0],244))
    grid=np.vstack([np.hstack(table[j:j+count]) for j in range(0,len(table),count)])
    cv.imencode('.jpg',grid,[cv.IMWRITE_JPEG_QUALITY,96])[1].tofile(W/(fname+'-checked.jpg'))
    (W/(fname+'-qc.json')).write_text(json.dumps(stats,ensure_ascii=False,indent=2),encoding='utf8')
if __name__=='__main__':
    if len(sys.argv)==1:
        check(RING,300,(960,1280),'ring',[74,75,143,144,209,210],6)
        check(OIL,180,(960,1280),'oil',[22,89,147],5)
    else:check(DEMO,780,(1600,900),'demo',[74,75,143,144,209,210,299,300,479,480,629,630],4)
