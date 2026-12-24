"""Decode the finished video, rectify using the saved transforms, and measure template similarity.
The volume line is excluded from motion fitting. Its score measures pixel-level reproduction only.
"""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from label_test import *
import csv
def values(tile):
    gray=cv.cvtColor(tile,cv.COLOR_BGR2GRAY).astype('float32')
    hp=gray-cv.GaussianBlur(gray,(0,0),2.)
    window=cv.fillPoly(np.zeros((h,w),np.uint8),[np.int32(q[2])],1)>0
    return np.maximum(hp[window],0)
def score(x,y):
    return float(np.corrcoef(x,y)[0,1])
def test():
    data=np.load(D/'registration.npz',allow_pickle=False);poses=data['poses']
    take=cv.VideoCapture(str(D/'瓶身字样修复.mp4'))
    comparison=cv.VideoCapture(str(D/'身体油_同帧对照.mp4'))
    assert take.get(5)==comparison.get(5)==37 and take.get(7)==comparison.get(7)==189
    refvals=values(src); results=[]; tiles=[]
    for i,raw in read_take():
        ok,new=take.read();assert ok and raw.shape==new.shape
        ok,demo=comparison.read();assert ok and demo.shape==(848,1200,3)
        a,b=recover(raw,poses[i]),recover(new,poses[i])
        if i in (0,27,59,95,108,144,166,188):
            tiles.append(np.hstack([a[208:304,21:207],b[208:304,21:207]]))
        if i==27: cv.imencode('.jpg',demo,[cv.IMWRITE_JPEG_QUALITY,96])[1].tofile(D/'对照抽帧.jpg')
        results.append([i,round(i/37,5),round(data['cc'][i],5),round(score(values(a),refvals),5),round(score(values(b),refvals),5)])
    assert not take.read()[0] and not comparison.read()[0]
    comparison.release();take.release()
    with (D/'跟踪记录.csv').open('w',encoding='utf-8-sig',newline='') as out:
        wri=csv.writer(out);wri.writerow(['frame_zero_based','time_s','fit_ecc','volume_ncc_before','volume_ncc_after']);wri.writerows(results)
    arr=np.array(results)
    print('min/median/max',np.percentile(arr[:,2:],[0,50,100],axis=0).round(4),'improved',np.sum(arr[:,4]>arr[:,3]))
    print('worst',arr[np.argmin(arr[:,-1])])
    cv.imencode('.jpg',np.vstack([np.hstack(tiles[i:i+2]) for i in (0,2,4,6)]),[cv.IMWRITE_JPEG_QUALITY,96])[1].tofile(D/'小字抽检.jpg')
if __name__=='__main__':test()
