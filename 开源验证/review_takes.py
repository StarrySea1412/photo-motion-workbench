"""Review three existing fictional ring clips locally. No model, credentials or network."""
from pathlib import Path
import os, sys, csv
sys.path.insert(0,str(Path(__file__).resolve().parent))
from label_test import D,BASE,INPUT,cv,np,video,finish
from PIL import Image,ImageFont,ImageDraw
names=['举杯动作_智谱原片','第二次抬杯_智谱原片','第三次续拍_智谱原片']
def clip(i):
    item=INPUT/('ring%d.mp4'%(i+1))
    if not item.is_file():item=BASE/'示例'/('橙花戒指_'+names[i]+'.mp4')
    c=cv.VideoCapture(str(item))
    assert c.isOpened() and [c.get(j) for j in (3,4,5,7)]==[960,1280,37,189]
    return c
def fit(f,xy):
    # Soft orange chroma weights within a local window, using previous position.
    x,y=np.rint(xy).astype(int)
    l=max(0,x-67); t=max(0,y-67)
    crop=f[t:y+68,l:x+68]
    hue,sat,val=cv.split(cv.cvtColor(crop,cv.COLOR_BGR2HSV))
    w=(hue>=6)&(hue<=24)&(val>94)&(sat>95)
    weight=w*np.clip(sat.astype('float32')-90,0,70)
    m=cv.moments(weight)
    if m['m00']<550:return xy,m['m00']
    coord=np.array([m['m10']/m['m00']+l,m['m01']/m['m00']+t])
    return coord,m['m00']

def track():
    alltr=[]
    for j in range(3):
        cap=clip(j); p=np.array([565,557] if j<2 else [566,232])
        tr=[]
        for k in range(189):
            ok,f=cap.read();assert ok
            p,m=fit(f,p)
            assert m>10000
            tr.append([*p,m])
        cap.release()
        alltr.append(tr)
    a=np.array(alltr)
    assert abs(np.diff(a[:,:,:2],axis=1)).max()<20
    with (D/'戒指位置.csv').open('w',encoding='utf-8-sig',newline='') as fd:
        out=csv.writer(fd)
        out.writerow(['take','frame','t_seconds','orange_x','orange_y','delta_y_from_start','color_mass','near_top'])
        for j in range(3):
            for k,(x,y,m) in enumerate(a[j]):
                out.writerow([j+1,k,round(k/37,4),round(x,2),round(y,2),round(y-a[j,0,1],2),int(m),int(y<70)])
        print('y displacement and vertical range per clip to frame 125:',np.round(a[:,125,1]-a[:,0,1]),np.round(np.ptp(a[:,:126,1],axis=1),1))
    return a
def layout():
    layer=Image.new('RGB',(1200,822),'#f7f5ef')
    dr=ImageDraw.Draw(layer)
    def ty(x,y,line,s,col='#23362f',bold=False,anchor='lm'):
        font=Path('C:/Windows/Fonts')/('msyhbd.ttc' if bold else 'msyh.ttc')
        if not font.is_file():font=os.environ.get('CHINESE_FONT','NotoSansCJK-Regular.ttc')
        dr.text((x,y),line,fill=col,font=ImageFont.truetype(str(font),s),anchor=anchor)
    ty(32,43,'喝到咖啡时，是头在低，还是手在抬？',32,bold=True)
    ty(1167,43,'智谱既有原片    /    同步回看',19,'#70756b',anchor='rm')
    dr.line((32,87,1168,87),fill='#d3d7cb')
    for j,(title,detail) in enumerate(zip(['01    低头靠近杯口','02    抬手送杯','03    从嘴边放下'],['手的高度变化很小','后段戒指接近画面上沿','续拍，起点与前两条不同'])):
        left=32+j*388
        ty(left,120,title,23,'#27634a' if j==1 else '#23362f',True)
        ty(left,654,detail,19)
        dr.rounded_rectangle((left,682,left+360,739),radius=6,fill='#e8eae1')
    ty(32,781,'绿线为橙色花饰的画面高度，圆点是当前帧。只比较动作，越靠上代表花饰越高。',18,'#616e65')
    return np.asarray(layer)[:,:,::-1].copy()
def run():
    tracks=track()
    panel=layout();pos=[]
    for j in range(3):
        x=32+j*388
        pts=np.column_stack([np.linspace(x+9,x+351,189),687+tracks[j,:,1]*47/1280]).round().astype(np.int32)
        pos.append(pts)
        cv.polylines(panel,[pts],False,(191,195,180),2,cv.LINE_AA)
    caps=[clip(j) for j in range(3)]
    path=D/'三次动作同屏.mp4'
    p=video(path,1200,822,37,16)
    try:
        for k in range(189):
            f=panel.copy()
            for j,cap in enumerate(caps):
                ok,raw=cap.read();assert ok
                x=32+j*388
                f[150:630,x:x+360]=cv.resize(raw,(360,480),interpolation=cv.INTER_AREA)
                # Side pointer uses the detected flower's screen height without covering it.
                y=150+round(tracks[j,k,1]*480/1280)
                cv.fillConvexPoly(f,np.int32([[x-13,y-6],[x-4,y],[x-13,y+6]]),(75,109,41),cv.LINE_AA)
                cv.polylines(f,[pos[j][:k+1]],False,(75,109,41),2,cv.LINE_AA)
                cv.circle(f,tuple(pos[j][k]),5,(59,99,35),-1,cv.LINE_AA)
            cv.putText(f,f'{k/37:04.2f} s',(1055,791),cv.FONT_HERSHEY_SIMPLEX,.86,(85,95,80),2,cv.LINE_AA)
            p.stdin.write(f.tobytes())
    finally:
        for c in caps:c.release()
        finish(p)
    out=cv.VideoCapture(str(path));count=0
    while True:
        ok,f=out.read()
        if not ok:break
        if count==125:cv.imencode('.jpg',f,[cv.IMWRITE_JPEG_QUALITY,95])[1].tofile(D/'三次动作抽帧.jpg')
        count+=1
    out.release()
    assert count==189
if __name__=='__main__':run()
