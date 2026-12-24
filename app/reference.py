"""Offline motion template preparation. No connection, inference, or upload beyond loopback."""
from __future__ import annotations
import io, tempfile, subprocess, os, re, json, shutil, uuid, zipfile
from pathlib import Path
import cv2 as cv
import numpy as np
from queue_comfy import pair_manifest, graphs
from engine import ROOT, ffmpeg, resize, write_image, read_img
from assets import text, guard, pick, number, json_file, csv_file

RING='橙花戒指_01_穿搭封面.png'
DRIVE='橙花戒指_举杯动作_智谱原片.mp4'
DEMO=ROOT/'示例'/DRIVE
MAX_MOVIE=160*1024*1024
MAX_META=512*1024
RATIOS={'3:4':(480,640),'9:16':(432,768)}
TYPES={'.mp4':'mov','.mov':'mov','.m4v':'mov','.webm':'matroska'}
WIDGETS={'LoadImage':'image upload','LoadVideo':'file upload','GetVideoComponents':'','GetImageSize':'',
         'UNETLoader':'unet_name weight_dtype','CLIPLoader':'clip_name type device','VAELoader':'vae_name',
         'CLIPTextEncode':'text','WanVaceToVideo':'width height length batch_size strength',
         'ModelSamplingSD3':'shift','KSampler':'seed control_after_generate steps cfg sampler_name scheduler denoise',
         'TrimVideoLatent':'trim_amount','VAEDecode':'','CreateVideo':'fps','SaveVideo':'filename_prefix format codec'}

def run_ff(args,source=None):
    try:
        run=subprocess.run([ffmpeg(),'-nostdin','-loglevel','error','-y',*args],
                  input=source,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                  timeout=50,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    except subprocess.TimeoutExpired as exc:raise ValueError('解码超时，建议先剪成 4 至 6 秒的竖屏短片。') from exc
    guard(not run.returncode,'视频解码或转码失败。请换用普通手机 MP4（H.264）单镜头再试。')
    return run.stdout

def take(p,w,h,start):
    # Only local container formats. Drop audio, metadata and streams other than the first moving picture.
    kind=pick(p.suffix.lower(),TYPES)
    filters=f'fps=24,scale={w}:{h}:force_original_aspect_ratio=decrease:force_divisible_by=2,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1'
    raw=run_ff(['-protocol_whitelist','file','-ss',f'{start:.3f}','-f',TYPES[kind],
                '-threads','3','-i',str(p),'-map','0:V:0','-an','-sn','-dn','-vf',filters,'-frames:v','81',
                '-pix_fmt','bgr24','-f','rawvideo','-threads','2','pipe:1'])
    guard(len(raw)%(w*h*3)==0,'动作用片不完整，请换一条短片。')
    arr=np.frombuffer(raw,np.uint8).reshape(-1,h,w,3)
    n=len(arr)
    guard(n>=48,'从起点算起，动作片至少要有 2 秒。请将起点提前或换一段更长的视频。')
    if n!=81:arr=arr[np.rint(np.linspace(0,n-1,81)).astype(int)]
    return arr,n

def encode_frames(path,frames,fps):
    h,w=frames[0].shape[:2]
    run_ff(['-f','rawvideo','-pix_fmt','bgr24','-s',str(w)+'x'+str(h),'-r',str(fps),'-i','pipe:0',
           '-an','-sn','-map_metadata','-1','-vcodec','libx264','-preset','veryfast','-threads','4','-crf','14',
           '-pix_fmt','yuv420p','-movflags','+faststart',str(path)],np.ascontiguousarray(frames).tobytes())
    guard(path.is_file() and path.stat().st_size>250,'无法写入参考动作片。')

def contour(im):
    gray=cv.cvtColor(im,cv.COLOR_BGR2GRAY)
    gray=cv.GaussianBlur(gray,(5,5),1.05)
    x=cv.Canny(gray,26,64,L2gradient=True)
    return cv.cvtColor(x,cv.COLOR_GRAY2BGR)

def fit(im,w,h):
    scale=min(w/im.shape[1],h/im.shape[0])
    a=resize(im,max(1,min(w,round(im.shape[1]*scale))),max(1,min(h,round(im.shape[0]*scale))))
    padv=h-a.shape[0];padh=w-a.shape[1]
    return cv.copyMakeBorder(a,padv//2,padv-padv//2,padh//2,padh-padh//2,cv.BORDER_CONSTANT,value=0)

def template(kind):
    path=next((ROOT/'开源工作流').glob(kind+'_*.json'))
    return json.loads(path.read_text('utf8'))

def set_widget(n,idx,v):
    n['widgets_values'][idx]=v
    if 'widgets_values_named' in n:
        fields=n['widgets_values_named']
        fields[list(fields)[idx]]=v

def customize(kind,filename,prefix,appearance,motion,w,h,seed):
    d=template(kind)
    d['id']=str(uuid.uuid4())
    for n in d['nodes']:
        t=n['type']
        if t=='LoadImage':set_widget(n,0,filename)
        elif t=='LoadVideo':set_widget(n,0,prefix+('_drive.mp4' if kind=='05' else '_edges.mp4'))
        elif t=='SaveVideo':set_widget(n,0,'PhotoMotion/'+filename[:-4]+'_'+kind)
        elif t in ('WanAnimate2ToVideo','WanVaceToVideo','ResizeImageMaskNode'):
            i=int(t=='ResizeImageMaskNode')
            set_widget(n,i,w);set_widget(n,i+1,h)
        elif t=='CLIPTextEncode':
            if kind=='05' and n['id'] in (3,222):set_widget(n,0,appearance if n['id']==3 else motion)
            if kind=='06' and n['id']==6:set_widget(n,0,appearance+'\n'+motion)
        elif t in ('SamplerCustom','KSampler'):set_widget(n,int(t=='SamplerCustom'),seed)
        elif t=='MarkdownNote':
            set_widget(n,0,n['widgets_values'][0].replace('480 × 640',f'{w} × {h}').replace('edges.mp4',prefix+'_edges.mp4'))
    return d

def api_graph(d):
    """Translate just the two tested flat UI graph layouts into ComfyUI prompt format."""
    out={}
    for n in d['nodes']:
        t=n['type']
        if t=='MarkdownNote':continue
        fields=n.get('widgets_values_named')
        if fields is None:
            fields=dict(zip(WIDGETS[t].split(),n.get('widgets_values',[]),strict=True))
        body={k:v for k,v in fields.items() if k not in ('control_after_generate','upload')}
        out[str(n['id'])]={'class_type':t,'inputs':body}
    ns={n['id']:n for n in d['nodes']}
    for _,x,k,y,i,_ in d['links']:
        out[str(y)]['inputs'][ns[y]['inputs'][i]['name']]=[str(x),k]
    return out

def make_bundle(lib,folder,params,source):
    a=pick(params.get('ratio','3:4'),RATIOS);w,h=RATIOS[a]
    start=number(params.get('start',0),0,3600)
    photos=params.get('photos',[])
    guard(isinstance(photos,list) and 1<=len(photos)<=120,'请选择 1 至 120 张佩戴图。')
    motion=text(params.get('motion'),650)
    guard(motion,'请写一句描述视频中实际动作的话。')
    looks=text(params.get('look'),850)
    keys=[]
    for item in photos:
        guard(isinstance(item,dict),'请重新选择佩戴图。')
        key=item.get('id')
        lib.path(key)
        look=text(item.get('look') or looks,850)
        guard(look,'请补充人物外观、商品和场景。')
        keys.append((key,look))
    # One corresponding appearance per approved still. Both controls can be reused across the batch.
    frames,n=take(source,w,h,start)
    inds=np.rint(np.arange(53)*24/16).astype(int)
    edges=np.stack([contour(frames[i]) for i in inds])
    notes=[]
    if n<81:notes.append(f'原片截得 {n} 帧，已慢放至 81 帧。建议拍足 3.4 秒。')
    if np.mean(cv.absdiff(frames[0],frames[-1]))<2.4:notes.append('起止画面接近，请检查中途是否有明显动作。')
    if frames[0][0].mean()<3 or frames[0][:,0].mean()<3:notes.append('视频画幅不匹配，已保留全画面并补黑边。建议使用同画幅输入。')
    delta=[float(cv.absdiff(cv.resize(frames[j],(48,64)),cv.resize(frames[j-1],(48,64))).mean()) for j in range(1,len(frames))]
    if max(delta)>max(17,np.median(delta)*6):notes.append('检测到较大的画面突变，请确认没有切镜或强闪光。')
    prefix='pm_'+uuid.uuid4().hex[:9]
    with tempfile.TemporaryDirectory(dir=folder,prefix='tmp_') as raw:
        pack=Path(raw)
        inp=pack/'input';inp.mkdir()
        (pack/'workflow').mkdir();(pack/'api').mkdir()
        drive=inp/(prefix+'_drive.mp4');edge=inp/(prefix+'_edges.mp4')
        encode_frames(drive,frames,24)
        encode_frames(edge,edges,16)
        reduced=np.stack([np.hstack((frames[i],e)) for i,e in zip(inds,edges)])
        encode_frames(folder/'动作与轮廓.mp4',reduced,16)
        del reduced
        rows=[['序号','图名','ComfyUI 输入图片','人物工作流','轮廓工作流','人物外观、商品、环境','参考动作']]
        listing=[]
        warnings=0; first=None
        for j,(key,look) in enumerate(keys,1):
            original=lib.read(key); name=lib.title(key)
            if abs(original.shape[1]/original.shape[0]/(w/h)-1)>.025:warnings+=1
            im=fit(original,w,h)
            if first is None:first=im
            filename=f'{prefix}_{j:03d}.png'
            write_image(inp/filename,im)
            ui=[]
            for kind in ('05','06'):
                label=f'{kind}_{j:03d}.json'
                workflow=customize(kind,filename,prefix,look,motion,w,h,867000+int(kind))
                json_file(pack/'workflow'/label,workflow)
                json_file(pack/'api'/label,api_graph(workflow))
                listing.append({'photo':j,'type':kind,'file':label})
                ui.append(label)
            rows.append([j,name,filename,*ui,look,motion])
        if warnings:notes.append(f'{warnings} 张图已补边，建议先调整到 {a}。')
        sheet=np.hstack((first,frames[0],frames[40],frames[-1]))
        write_image(folder/'图与动作.jpg',resize(sheet,w*3,int(h*.75)))
        shutil.copyfile(folder/'图与动作.jpg',pack/'图与动作.jpg')
        shutil.copyfile(folder/'动作与轮廓.mp4',pack/'动作与轮廓.mp4')
        csv_file(pack/'选片清单.csv',rows)
        doc=(ROOT/'开源工作流'/'动作参考使用说明.md').read_text('utf8')
        doc+=f'\n\n本包有 {len(keys)} 张佩戴图，共用一段自第 {start:.2f} 秒截取的动作。输出画幅 {w} × {h}。'
        if notes:doc+='\n\n'+'\n\n'.join(notes)
        doc+='\n\n## 成对输入清单\n\nmotion_inputs.json 含图、动作片、帧率、工作流和文件校验值。每张图有彩色动作与轮廓两种选择。接入端需要同时支持图片和对应的视频，无法接收时请停止并标明原因。默认只检查本包，不提交生成。更改了素材或工作流后请重新导出。'
        (pack/'先读我.md').write_text(doc,'utf8')
        shutil.copyfile(ROOT/'许可'/'Comfy-Workflow-Templates-MIT.txt',pack/'Comfy-Workflow-Templates-MIT.txt')
        shutil.copyfile(ROOT/'许可'/'工坊代码-MIT.txt',pack/'MIT.txt')
        shutil.copyfile(ROOT/'app'/'queue_comfy.py',pack/'queue_comfy.py')
        json_file(pack/'batch.json',listing)
        json_file(pack/'motion_inputs.json',pair_manifest(pack))
        for kind in ('05','06'):
            guard(sum(1 for _ in graphs(pack,kind))==len(keys),'缺少配对任务。')
        shutil.copyfile(pack/'motion_inputs.json',folder/'motion_inputs.json')
        target=folder/'动作参考包.zip'
        with zipfile.ZipFile(target,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=2) as z:
            for f in sorted(pack.rglob('*')):
                if f.is_file():z.write(f,f.relative_to(pack).as_posix())
    return {'id':folder.name,'count':len(keys),'w':w,'h':h,'warnings':notes,'pairs':2*len(keys),
            'files':['动作参考包.zip','图与动作.jpg','动作与轮廓.mp4','motion_inputs.json']}
