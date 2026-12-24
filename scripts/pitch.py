"""Silent-friendly 26 second landscape demonstration with existing footage."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths import *

from film import writer,finish,take
from PIL import Image,ImageDraw,ImageFont
import numpy as np, cv2 as cv
from functools import lru_cache
G=LAB/'展厅'
ink='#203c32';green='#275e4c';terra='#9c4c29';cream='#f7f5ee';gray='#5e675e';rule='#c9cdc1'
@lru_cache(None)
def ft(z,style='sans'):
    f={'sans':'msyh.ttc','bold':'msyhbd.ttc','song':'STSONG.TTF','num':'georgia.ttf','caps':'bahnschrift.ttf'}[style]
    return ImageFont.truetype(str(FONT/f),z)
def ty(d,x,y,v,z,c=ink,s='sans',a='lm',span=None):
    p=ft(z,s)
    if span:assert d.textlength(v,font=p)<=span,(v,d.textlength(v,font=p),span)
    d.text((x,y),v,fill=c,font=p,anchor=a,stroke_width=1 if s=='song' else 0,stroke_fill=c)
def bg(i):
    sheet=Image.new('RGB',(1600,900),cream);d=ImageDraw.Draw(sheet)
    ty(d,73,53,'微动工坊',27,ink,'bold')
    ty(d,245,55,'商品照片与短片',22,gray)
    ty(d,1527,52,['01    /    饰品','02    /    护理','03    /    复核','04    /    批量'][i],24,green,'bold','rm')
    d.line((73,91,1527,91),fill=rule,width=2)
    return sheet,d
def photo(sheet,file,x,y,w,h):
    pic=Image.open(G/file).convert('RGB').resize((w,h),Image.Resampling.LANCZOS)
    sheet.paste(pic,(x,y))
def base0(j):
    sh,d=bg(j); ring=j==0;key='ring' if ring else 'oil'
    ty(d,73,162,'窗边的橙花' if ring else '树影里的身体油',68,ink,'song')
    ty(d,76,235,'戒指佩戴    /    10 秒    /    4 个镜头' if ring else '手持身体油    /    6 秒    /    连续镜头',27,gray)
    photo(sh,'still-'+key+'.jpg',76,317,327,436)
    ty(d,76,792,'输入照片',23,gray,'bold')
    d.line((451,500,842,500),fill=rule,width=2)
    ty(d,453,356,'取舍',22,terra,'bold')
    for l,t in enumerate(['让手带着杯子移动，','在花饰出画前切镜。'] if ring else ['保留玻璃上的反光，','按瓶身位置修复字样。']):
        ty(d,452,411+l*48,t,31,ink,'sans',span=413)
    ty(d,453,562,'对照原图',22,terra,'bold')
    for l,t in enumerate(['五片花瓣和白色花心，','戒圈只戴在一根手指上。'] if ring else ['按三行文字分别检查，','重点看容量 50 mL。']):
        ty(d,452,614+l*48,t,31,ink,'sans',span=408)
    ty(d,1522,818,'成片',21,green,'bold','rm')
    return np.asarray(sh)[:,:,::-1].copy()
def proof():
    sh,d=bg(2)
    ty(d,75,178,'同一帧，把容量看清楚',57,ink,'song')
    ty(d,76,249,'用上方两行文字定位，按原照片修复瓶身字样。',28,gray)
    ty(d,76,371,'修复前',26,terra,'bold')
    ty(d,76,636,'修复后',26,green,'bold')
    ty(d,1195,146,'修复后的完整画面',24,green,'bold','mm')
    ty(d,1525,818,'单瓶样例，跟踪与回贴由 OpenCV 完成。',21,gray,'sans','rm')
    return np.asarray(sh)[:,:,::-1].copy()
def close():
    sh,d=bg(3)
    ty(d,73,172,'让多张佩戴图共用一段动作',53,ink,'song')
    ty(d,76,264,'01    选择佩戴照片和动作短片',28,ink,'bold')
    ty(d,76,326,'相近的构图放在同一批。',24,gray)
    ty(d,76,412,'02    准备两种输入',28,ink,'bold')
    ty(d,76,474,'彩色视频给 Wan-Animate-2，',23,gray)
    ty(d,76,517,'轮廓视频给 Wan VACE。',23,gray)
    ty(d,76,601,'03    先验一条，再做整批',28,ink,'bold')
    ty(d,76,662,'检查手指、饰品和裁切范围。',24,gray)
    ty(d,76,780,'已验证动作包和配对关系，尚未用以上两款模型出片。',23,terra,'bold')
    ty(d,732,803,'示例动作     /     同步轮廓',21,gray)
    return np.asarray(sh)[:,:,::-1].copy()
def decorate(p,i,txt):
    pos=73+round(1454*i/779)
    cv.line(p,(73,855),(1527,855),(193,205,201),2)
    cv.line(p,(73,855),(pos,855),(78,90,31),4)
    return p
def content():
    for j,(path,n) in enumerate([(RING,300),(OIL,180)]):
        still=base0(j)
        for f in take(path,0,n,(534,712)):
            fr=still.copy()
            fr[121:833,928:1462]=f
            yield fr
    still=proof()
    for j,f in enumerate(take(G/'print.mp4',0,150,(1200,848))):
        fr=still.copy()
        fr[304:532,215:773]=cv.resize(f[167:423,534:1160],(558,228),interpolation=cv.INTER_AREA)
        fr[568:796,215:773]=cv.resize(f[495:751,534:1160],(558,228),interpolation=cv.INTER_AREA)
        fr[176:784,967:1423]=f[167:775,40:496]
        yield fr
    still=close();seq=list(take(G/'control.mp4',0,53,(792,528)))
    for j in range(150):
        fr=still.copy()
        fr[245:773,732:1524]=seq[min(52,(max(0,j-5)*53)//145)]
        yield fr
def run_pitch():
    out=writer(DEMO,'talk',1600,900,16)
    try:
        for i,frame in enumerate(content()):
            frame=decorate(frame,i,None)
            out.stdin.write(frame.tobytes())
        assert i==779
    finally:finish(out)
    print('Pitch',DEMO.stat().st_size)
if __name__=='__main__':run_pitch()
