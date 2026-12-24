"""Three shots in six seconds. Offline camera projection, optional action clip and original music."""
from __future__ import annotations

import os
import subprocess
import tempfile
import zipfile
from contextlib import suppress
from pathlib import Path

import cv2 as cv
import numpy as np
from assets import guard, json_file, csv_file, number, clean
from continuation import movie, frame
from engine import ROOT, Settings, Scene, ffmpeg, gif, read_img, resize, frame_crop
from ring_edit import lighting
from ring_edit.coffee_score import render as render_score

W,H=960,1280
S=ROOT/'示例'
SAMPLE={'cover':'橙花戒指_01_穿搭封面.png','detail':'橙花戒指_02_手部近景.png',
        'still':'橙花戒指_03_单品静物.png','motion':'橙花戒指_自然抬放循环.mp4'}

def contain(im):
    """Preserve the entire composition of non-3:4 inputs with a defocused surround."""
    h,w=im.shape[:2]
    if abs((w*H)/(h*W)-1)<.005:
        return resize(im,W,H)
    scale=min(W/w,H/h)
    a,b=max(1,round(w*scale)),max(1,round(h*scale))
    tile=resize(im,a,b)
    x,y=(W-a)//2,(H-b)//2
    bg=frame_crop(im,None,None,(120,160),(.5,.5))[0]
    bg=cv.GaussianBlur(bg,(0,0),6.0)
    back=resize(np.uint8(bg*.73),W,H)
    back[y:y+b,x:x+a]=tile
    return back

def lead(path,mode,fps,label,warnings):
    im=read_img(path)
    opts=Settings(width=W,seconds=3,loop=False,fit=True,fps=fps,amplitude=.68)
    scene=Scene(im,opts,layered=mode=='wrist')
    if scene.reason:warnings.append('第一镜已改用轻推。'+scene.reason)
    count=3*fps
    # Keep the entrance moving and let the camera settle into the first close-up.
    for k in range(count):
        t=k/(count-1)
        f=scene.frame(mode,.064+.873*t)
        if label:lighting.put(f,lighting.ai,1180,743)
        yield f

def footage(path,fps,start,count):
    with movie(path) as (cam,sz,rate,n):
        # Sequential decode is reliable even with short MOV edit lists and long GOPs.
        old=-1
        data=None
        for i in range(count):
            idx=min(n-1,round(start*rate)+round(i*rate/fps))
            while old<idx:
                data=frame(cam,sz)
                old+=1
            yield contain(data)

def insert(path,slot,count,label,*,layered=False):
    im=read_img(path)
    h,w=im.shape[:2]
    if abs(w*H/(h*W)-1)>.005:im=contain(im)
    # Compress depth within the central subject, where deformed labels are unacceptable.
    focus=(.50,.50)
    radii=(.38,.33) if slot else (.44,.29)
    shot=lighting.Light(im,focus,radii,slot,gentle=True,layered=layered)
    for i in range(count):
        f=shot.frame(i/(count-1))
        if label:lighting.put(f,lighting.ai,1180,743)
        yield f

def mux(out,fps,streams,music):
    cmd=[ffmpeg(),'-nostdin','-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s','960x1280',
         '-r',str(fps),'-i','pipe:0']
    if music:
        cmd+=['-i',str(music),'-map','0:v:0','-map','1:a:0','-c:a','aac','-b:a','192k']
    else:cmd+=['-an']
    cmd+=['-map_metadata','-1','-vf','scale=out_color_matrix=bt709,format=yuv420p','-colorspace','bt709',
          '-color_primaries','bt709','-color_trc','bt709','-c:v','libx264','-preset','veryfast',
          '-crf','15','-threads','4','-movflags','+faststart',str(out)]
    proc=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                          creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    count=0
    try:
        for seq in streams:
            for im in seq:
                guard(im.shape==(H,W,3) and im.dtype==np.uint8,'画幅发生变化。')
                proc.stdin.write(im.tobytes())
                count+=1
        proc.stdin.close()
        guard(proc.wait(timeout=60)==0 and out.is_file() and out.stat().st_size>800 and count==fps*6,
              '未能完成六秒成片，请检查磁盘空间和视频格式。')
    except BrokenPipeError:
        raise ValueError('六秒成片编码失败，请检查磁盘空间。') from None
    finally:
        if proc.poll() is None:
            with suppress(Exception):proc.kill();proc.wait(timeout=6)
        with suppress(Exception):proc.stdin.close()

def build(lib,folder,params,source=None,*,sample_loop=None):
    sample=params.get('sample') is True
    variant=params.get('variant','photos')
    guard(variant in ('photos','motion'),'请选择三张静图或视频加两张图。')
    moving=variant=='motion'
    label=params.get('pairLabel','橙花戒指' if sample else '穿搭')
    name=clean(label,32)
    mode=params.get('mode','push')
    guard(mode in ('wrist','push'),'首镜可选择手持微摆或轻推。')
    for k in ('music','gif','mark'):
        guard(k not in params or type(params[k]) is bool,'成片选项格式无效。')
    music=params.get('music',True)
    marked=sample or params.get('mark',True)
    if sample:
        guard(source is None and 'photos' not in params,'示例请单独载入。')
        paths={k:S/v for k,v in SAMPLE.items()}
        if moving:source=sample_loop if sample_loop is not None else paths['motion']
    else:
        ids=params.get('photos')
        wanted={'detail','still'} if moving else {'cover','detail','still'}
        guard(isinstance(ids,dict) and set(ids)==wanted,'缺少镜头或照片角色重复，请重新选一组。')
        guard(moving==(source is not None),'请检查动作视频。')
        paths={role:lib.path(photo_id) for role,photo_id in ids.items()}
    roles=['detail','still'] if moving else ['cover','detail','still']
    extras=params.get('markRoles',[])
    guard(isinstance(extras,list) and all(r in roles for r in extras),'请检查需要标注的照片。')
    marked_roles=roles if marked else [r for r in roles if r in extras]
    warnings=[]
    fps=30
    start=number(params.get('start',0),0,12)
    if moving:
        with movie(source) as (cap,size,rate,n):
            fps=min(60,max(24,round(rate)))
            remaining=(n-round(start*rate))/rate
            guard(remaining>=.995,'请把起点前移，动作至少要保留一秒。')
            a=min(fps*3,round(remaining*fps))
            if a<fps*3:warnings.append('动作不足三秒，已延长后两镜，保留原有速度。')
            if abs(size[0]*H/(size[1]*W)-1)>.005:warnings.append('动作视频已加虚化背景以保留原构图。')
        first=footage(source,fps,start,a)
    else:
        a=fps*3
        start=0.
        first=lead(paths['cover'],mode,fps,'cover' in marked_roles,warnings)
    b=(6*fps-a+1)//2
    c=6*fps-a-b
    shots=[first,insert(paths['detail'],1,b,'detail' in marked_roles,layered=mode=='wrist'),
           insert(paths['still'],0,c,'still' in marked_roles,layered=mode=='wrist')]
    file=name+('_动作成片' if moving else '_三图成片')+'.mp4'
    files=[file]
    with tempfile.TemporaryDirectory(dir=folder,prefix='本机剪辑_') as tmp:
        tmp=Path(tmp)
        song=None
        if music:
            song=tmp/'score.wav'
            render_score(song,short=True)
        mux(tmp/'film.mp4',fps,shots,song)
        if params.get('gif'):
            alt=Path(file).with_suffix('.gif').name
            gif(tmp/'film.mp4',tmp/alt)
            files.append(alt)
        data=dict(pairLabel=name,variant=variant,mode='video' if moving else mode,
                  sample=sample,start=start,fps=fps,frames=fps*6,duration=6,
                  cuts=[round(a/fps,4),round((a+b)/fps,4)],music=music,
                  markPhotos=bool(marked_roles),markRoles=marked_roles,files=files,warnings=warnings)
        json_file(tmp/'剪辑记录.json',data)
        if len(files)>1:(tmp/files[1]).replace(folder/files[1])
        (tmp/'剪辑记录.json').replace(folder/'剪辑记录.json')
        (tmp/'film.mp4').replace(folder/file)
    return dict(id=folder.name,**data)

def archive(lib,registered,keys):
    """Only include finished reels owned by this running workbench and a clean report."""
    guard(isinstance(keys,list) and keys and all(isinstance(k,str) for k in keys)
          and len(keys)==len(set(keys)),'请选择已完成的成片。')
    members=[]
    results=[['序号','款名','镜头组合','切点（秒）','时长（秒）','视频','动图','配乐','提示']]
    for i,key in enumerate(keys,1):
        job=registered.get(key)
        guard(job and job.get('variant') in ('motion','photos') and job.get('id')==key,
              '此批包含无效成片，请在当前窗口重新选择。')
        parent=lib.out/key
        guard(parent.is_dir() and parent.resolve()==parent,'成片目录已改变，请检查导出目录。')
        paths=[]
        for name in job['files']:
            p=parent/name
            guard(p.is_file() and p.resolve()==p and p.parent==parent and p.suffix in ('.mp4','.gif'),
                  '找不到已导出的成片，请检查文件是否被移动。')
            rel=f'{i:03d}_'+name
            members.append((p,rel))
            paths.append(rel)
        results.append([i,job['pairLabel'],'动作加两图' if job['variant']=='motion' else '三张静图',
                        ' / '.join(map(str,job['cuts'])),6,paths[0],paths[1] if len(paths)>1 else '',
                        '有' if job['music'] else '无',' '.join(job['warnings'])])
    folder=lib.new('六秒成片合集')
    filename='六秒成片合集.zip'
    try:
        with tempfile.TemporaryDirectory(dir=folder,prefix='汇总_') as temp:
            temp=Path(temp)
            report=temp/'成片清单.csv'
            csv_file(report,results)
            with zipfile.ZipFile(temp/filename,'w',compression=zipfile.ZIP_STORED) as z:
                z.write(report,report.name,compress_type=zipfile.ZIP_DEFLATED)
                for file,rel in members:z.write(file,rel)
            (temp/filename).replace(folder/filename)
    except Exception:
        if not any(folder.iterdir()):folder.rmdir()
        raise
    return dict(id=folder.name,files=[filename],count=len(keys))

def quick_archive(lib,registered,jobs,items):
    """Keep only the chosen rendition and its matching GIF, never the original input."""
    guard(isinstance(items,list) and 1<=len(items)<=120,'请选 1 到 120 条成片。')
    seen=set()
    members=[]
    report=[['序号','款名','效果','视频','动图']]
    for i,item in enumerate(items,1):
        guard(isinstance(item,dict),'请选择成片。')
        key,name=item.get('id'),item.get('file')
        guard(isinstance(key,str) and key not in seen and isinstance(name,str) and name.endswith('.mp4'),
              '请为每项选择一个视频版本。')
        seen.add(key)
        clip=registered.get(key)
        if clip is not None:
            guard(clip.get('variant') in ('motion','photos') and clip.get('id')==key,'请选择本次制作的短片。')
            kind='组图短片' if clip['variant']=='photos' else '人物动作'
        else:
            clip=jobs.get(key)
            guard(clip and clip['kind']=='local' and clip['state'] in ('done','warning') and clip['id']==key,
                  '请选择本次制作的微动。')
            kind=next((r[2] for r in clip['rows'] if r[3]==name),'')
            guard(kind,'请检查成片版本。')
        guard(name in clip['files'],'请选择此任务中的成片。')
        parent=lib.out/key
        guard(parent.is_dir() and parent.resolve()==parent and parent.parent==lib.out,'成片目录已改变。')
        label=clean(item.get('label') or '成片',36)
        base=f'{i:03d}_{label}_{kind}'
        files=[]
        for original in [name,Path(name).with_suffix('.gif').name]:
            if original not in clip['files']:continue
            p=parent/original
            guard(p.parent==parent and p.resolve()==p and p.is_file(),'找不到成片，请检查导出文件有没有被移动。')
            rel=base+p.suffix
            files.append(rel);members.append((p,rel))
        report.append([i,label,kind,files[0],files[1] if len(files)>1 else ''])
    folder=lib.new('快速制作合集')
    filename='快速制作合集.zip'
    try:
        with tempfile.TemporaryDirectory(dir=folder,prefix='打包_') as tmp:
            temp=Path(tmp)
            sheet=temp/'成片清单.csv'
            csv_file(sheet,report)
            with zipfile.ZipFile(temp/filename,'w',compression=zipfile.ZIP_STORED) as z:
                z.write(sheet,sheet.name,compress_type=zipfile.ZIP_DEFLATED)
                for path,rel in members:z.write(path,rel)
            (temp/filename).replace(folder/filename)
    except Exception:
        if not any(folder.iterdir()):folder.rmdir()
        raise
    return dict(id=folder.name,files=[filename],count=len(items))
