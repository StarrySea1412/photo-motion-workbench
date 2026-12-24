"""Prepare example Wan-Move point arrays and evidence video from existing fictional footage. Offline only."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from label_test import D,BASE,cv,np,json,read_take,ref,xform,track_window,video,finish
from PIL import Image,ImageDraw,ImageFont
P=D/'wanmove'
P.mkdir(exist_ok=True)
def font(z):
    import os
    name=Path('C:/Windows/Fonts/msyhbd.ttc')
    return ImageFont.truetype(str(name) if name.is_file() else os.environ.get('CHINESE_FONT','NotoSansCJK-Regular.ttc'),z)
def solve():
    # Derive all points on the same compact printed face. No tracking of separate fingers is assumed.
    poses=np.load(D/'registration.npz',allow_pickle=False)['poses']
    points=np.array([[468.,562.],[615.,582.],[532.,636.],[439.,752.],[589.,773.],[496.,864.]],'float32')
    raw=np.stack([xform(points-track_window,B) for B in poses])
    # Resample the 37 FPS take onto 81 timestamps spanning 5 seconds. Anchor all displacements to the still.
    t=np.arange(81)/16
    steps=t*37; lo=np.floor(steps).astype(int); a=(steps-lo)[:,None,None]
    motion=raw[lo]*(1-a)+raw[lo+1]*a
    tracks=(points+motion-motion[:1]).astype('float32')[None]
    assert tracks.shape==(1,81,6,2)
    assert np.isfinite(tracks).all() and (tracks>=0).all() and (tracks<[960,1280]).all()
    assert np.max(np.linalg.norm(np.diff(tracks,axis=1),axis=-1))<75
    assert np.allclose(tracks[0,0],points,atol=.0001)
    vis=np.ones(tracks.shape[:-1],dtype='bool')
    # No bounding boxes, normalized coordinates or landscape crop. Coordinates use first-frame pixels.
    np.save(P/'tracks.npy',tracks,allow_pickle=False)
    np.save(P/'visibility.npy',vis,allow_pickle=False)
    cv.imencode('.png',ref)[1].tofile(P/'photo.png')
    dynamic=tracks[0,:,2]
    meta=dict(preparation_only=True,model_was_run=False,source="Fictional NOEMA photograph with prior CogVideoX-Flash clip",width=960,height=1280,
              timebase=16,frames=81,point_count=6,anchor="Original photo. Six printed-face points share one fitted affine per frame.",
              track_shape=tracks.shape,visibility_shape=vis.shape,xy_units='pixel',range_xy=np.ptp(dynamic,axis=0).round(1).tolist(),
              max_dist_from_first=float(np.linalg.norm(dynamic-dynamic[:1],axis=1).max().round(1)))
    for name,expected in [('tracks.npy',tracks),('visibility.npy',vis)]:assert np.array_equal(np.load(P/name,allow_pickle=False),expected)
    (P/'input.json').write_text(json.dumps(meta,indent=2),encoding='utf8')
    print(meta)
    bg=Image.new('RGB',(1032,842),'#f7f5ef')
    draw=ImageDraw.Draw(bg)
    def add(x,y,t,z,col='#252d29',anchor='lm'):draw.text((x,y),t,fill=col,font=font(z),anchor=anchor)
    add(24,44,'同一条手腕动作，怎样交给下一个模型？',30)
    add(1008,44,'输入预览  /  未运行 Wan-Move',18,'#8a532e','rm')
    add(24,101,'已有样片  ·  智谱生成',20,'#414f49')
    add(528,101,'输入照片  ·  轨迹点随时间移动',20,'#27634a')
    add(24,809,'六个点跟随瓶身。右侧底图保持静止，轨迹文件可单独用于动作控制测试。',17,'#616a62')
    backdrop=np.asarray(bg)[:,:,::-1].copy()
    out=video(D/'动作轨迹预览.mp4',1032,842,16)
    ix=np.rint(steps).astype(int).tolist()
    cnt=0
    try:
        for i,img in read_take():
            if i not in ix:continue
            k=ix.index(i)
            board=backdrop.copy()
            left=cv.resize(img,(480,640),interpolation=cv.INTER_AREA)
            right=cv.resize(ref,(480,640),interpolation=cv.INTER_AREA)
            for j in range(6):
                col=(53,225,245) if j==2 else (187,238,107)
                coords=np.rint(tracks[0,:k+1,j]/2).astype('int32')
                for pane in (left,right):
                    if pane is right:
                        cv.polylines(pane,[coords],False,(44,57,30),4,cv.LINE_AA)
                        cv.polylines(pane,[coords],False,col,2,cv.LINE_AA)
                    pos=tuple(coords[-1]) if pane is right else tuple(np.rint(raw[i,j]*.5).astype(int))
                    cv.circle(pane,pos,6,(31,42,25),-1,cv.LINE_AA)
                    cv.circle(pane,pos,4,col,-1,cv.LINE_AA)
            board[130:770,24:504]=left;board[130:770,528:1008]=right
            cv.putText(board,f'{k/16:04.2f} s',(920,816),cv.FONT_HERSHEY_SIMPLEX,.65,(83,95,80),1,cv.LINE_AA)
            out.stdin.write(board.tobytes());cnt+=1
    finally:finish(out)
    assert cnt==81
    c=cv.VideoCapture(str(D/'动作轨迹预览.mp4'))
    assert c.get(7)==81 and c.get(5)==16
    for k in range(81):
        ok,tile=c.read(); assert ok
        if k==46: cv.imencode('.jpg',tile,[cv.IMWRITE_JPEG_QUALITY,92])[1].tofile(D/'轨迹抽帧.jpg')
    c.release()
if __name__=='__main__':solve()
