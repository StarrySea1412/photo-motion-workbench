"""Contact sheets, literal source cuts and camera moves. No inference or network calls."""
from __future__ import annotations
from pathlib import Path
import math
import cv2 as cv
import numpy as np
from assets import guard
from engine import read_img, write_image, resize_long
from reference import fit
from continuation import movie, frame
from reel import W, H, contain, footage, mux, render_score
from ring_edit import lighting
from reflection import Reflection
from local_motion import checked_motion, prepare

FPS=30
LENGTH=6*FPS

def numeric(x,lo,hi):
    guard(type(x) in (float,int) and math.isfinite(x) and lo<=x<=hi,'分镜的时间、位置或放大倍数超出范围。')
    return x

def sheet(out,entries,cols=3):
    """Render a timestamped reading copy. Sources are never redrawn or labelled in place."""
    n=len(entries)
    tw,th=336,418
    canvas=np.full((((n+cols-1)//cols)*(th+39),cols*(tw+8),3),28,np.uint8)
    for k,(label,image) in enumerate(entries):
        x=(k%cols)*(tw+8)+4
        y=(k//cols)*(th+39)+4
        canvas[y:y+th,x:x+tw]=fit(image,tw,th)
        cv.putText(canvas,label,(x+7,y+th+23),cv.FONT_HERSHEY_SIMPLEX,.57,(240,243,234),1,cv.LINE_AA)
    write_image(out,canvas,93)

def storyboard(path,target,cuts=None):
    with movie(path) as (cam,sz,fps,n):
        if cuts:
            guard(sz==(W,H) and n==LENGTH and abs(fps-FPS)<.01,'输出的画幅或长度不符。')
        marks={int(round(i)) for i in np.linspace(0,n-1,12)}
        if cuts:marks.update(i for t in cuts for i in (t-1,t) if 0<=i<n)
        selected=[]
        for i in range(n):
            im=frame(cam,sz)
            if i in marks:selected.append((f'{i/fps:.2f}s   F{i:03d}',resize_long(im,560)))
    sheet(target,selected,4)
    return {'seconds':round(n/fps,4),'fps':round(fps,4),'frames':n,'w':sz[0],'h':sz[1]}

def photo_sheets(folder,photos):
    boards=[]
    for i in range(0,len(photos),6):
        items=photos[i:i+6]
        target=f'board-{i//6+1:02d}.jpg'
        sheet(folder/target,[(p['key']+'   '+str(p['w'])+' x '+str(p['h']),read_img(folder/p['preview'])) for p in items],min(len(items),3))
        boards.append(target)
    return boards

def photo_move(path,shot):
    """Camera moves and optional surface lighting, never articulates fingers."""
    im=contain(read_img(path))
    x,y=shot['focus']
    za,zb=shot['zoom']
    lights=[Reflection(im,s[0],s[1:]) for s in shot.get('shine',[])]
    local=prepare(im,shot)
    for k in range(shot['frames']):
        phase=math.tau*k/shot['frames']
        t=k/max(1,shot['frames']-1)
        t=(1-math.cos(phase))*.5 if shot.get('loop') else .55*t+.45*t*t*(3-2*t)
        zoom=za+(zb-za)*t
        source=local.draw(phase,k) if local else (im.copy() if lights else im)
        for light in lights:light.draw(source,phase)
        if abs(zoom-1)<1e-6:yield source.copy()
        else:
            transform=np.array([[zoom,0,x*W*(1-zoom)],[0,zoom,y*H*(1-zoom)]],dtype=np.float32)
            yield cv.warpAffine(source,transform,(W,H),flags=cv.INTER_CUBIC,borderMode=cv.BORDER_REPLICATE)

def label_frames(frames,mark):
    for im in frames:
        if mark:lighting.put(im,lighting.ai,1180,743)
        yield im

def clean_text(value,limit):
    guard(isinstance(value,str) and value.strip() and len(value)<=limit and '\x00' not in value,'分镜说明为空或过长。')
    return value.strip()

def plan_for(task,item,payload):
    guard(isinstance(payload,dict),'请提交分镜 JSON。')
    result={k:clean_text(payload.get(k),size) for k,size in
            [('title',40),('observed',750),('direction',600)]}
    if task.get('ref'):result['reference']=clean_text(payload.get('reference'),600)
    if 'prompt' in payload:result['prompt']=clean_text(payload['prompt'],3200)
    shots=payload.get('shots')
    guard(isinstance(shots,list) and 1<=len(shots)<=8,'每条成片需要 1 至 8 个镜头。')
    sources={p['key'] for p in item['photos']}
    if item.get('generated'):sources.add('NEW')
    if task.get('clip'):sources.add('MOV')
    guard(not task['generate'] or item.get('generated'),'缺少穿搭新图。请先用 cover 登记，生成失败请用 hold 标记。')
    out=[]
    for shot in shots:
        guard(isinstance(shot,dict) and isinstance(shot.get('src'),str) and shot['src'] in sources,
              '分镜素材必须来自本组。参考视频不能剪入成片。')
        n=shot.get('frames')
        guard(type(n) is int and 9<=n<=LENGTH,'镜头帧数需为 9 至 180 之间的整数。')
        row={'src':shot['src'],'frames':n,'note':clean_text(shot.get('note'),180)}
        if row['src']=='MOV':
            row['start']=numeric(shot.get('start',0),0,12)
            c=task['clip']
            guard(round(row['start']*c['fps'])+round((n-1)*c['fps']/FPS)<c['frames'],'动作镜头超出了原片，请调整起点或时长。')
            guard(set(shot)<={'src','frames','note','start'},'动作镜头只支持按原速度取段。')
        else:
            guard(set(shot)<={'src','frames','note','zoom','focus','loop','shine','motion'},'照片镜头包含未知选项。')
            if 'motion' in shot:
                guard(n>=60,'局部动作至少需要 2 秒。')
                guard(not shot.get('shine'),'局部动作不能和静态反光叠加，请单独指定反光点。')
                row['motion']=checked_motion(shot['motion'])
            guard(type(shot.get('loop',False)) is bool,'循环参数应为布尔值。')
            row['loop']=shot.get('loop',False)
            lights=shot.get('shine',[])
            guard(isinstance(lights,list) and len(lights)<=32,'局部反光最多标 32 处。')
            row['shine']=[]
            for light in lights:
                guard(isinstance(light,list) and len(light)==6 and light[0] in ('glass','metal'),'反光参数需要材质和五个数值。')
                row['shine'].append([light[0],numeric(light[1],0,1),numeric(light[2],0,1),numeric(light[3],.002,.25),numeric(light[4],.002,.25),numeric(light[5],-180,180)])
            guard(sum(s[3]*s[4] for s in row['shine'])<=.095,'请缩小局部反光区域。')
            for k,default,lo,hi in [('focus',[.5,.5],0,1),('zoom',[1.,1.05],1,1.45)]:
                arr=shot.get(k,default)
                guard(isinstance(arr,list) and len(arr)==2,'焦点和焦距需要一对数值。')
                row[k]=[numeric(t,lo,hi) for t in arr]
        out.append(row)
    guard(sum(s['frames'] for s in out)==LENGTH,'分镜总长须为 180 帧，即 6 秒。')
    guard(not task['generate'] or any(s['src']=='NEW' for s in out),'本次需要使用新穿搭图。')
    guard(any(s['src']!='MOV' for s in out),'请至少放入一个商品照片镜头。')
    result['shots']=out
    return result

def assemble(folder,tmp,task,item,plan):
    streams=[]
    files={p['key']:p for p in item['photos']}
    if item.get('generated'):files['NEW']=item['generated']
    cuts=[]
    end=0
    for shot in plan['shots']:
        key=shot['src']
        if key=='MOV':
            seq=footage(folder/task['clip']['source'],FPS,shot['start'],shot['frames'])
            mark=task.get('mark',False) and not task['clip'].get('alreadyMarked')
        else:
            photo=files[key]
            seq=photo_move(folder/photo['source'],shot)
            mark=bool(task.get('mark') or photo.get('ai'))
        streams.append(label_frames(seq,mark))
        end+=shot['frames']
        cuts.append(end)
    song=None
    if task['music']:
        song=tmp/'score.wav'
        render_score(song,short=True)
    mux(tmp/'film.mp4',FPS,streams,song)
    return storyboard(tmp/'film.mp4',tmp/'review.jpg',cuts[:-1])
