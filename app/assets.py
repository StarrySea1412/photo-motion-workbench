"""Local input validation, normalized source images, per-file depth selection and export helpers."""
from __future__ import annotations
import csv, datetime, hashlib, io, json, math, os, re, threading, uuid
from pathlib import Path
from functools import lru_cache
import cv2 as cv
import numpy as np
from engine import ROOT, EXT, Settings, ASPECTS, MODES, estimate, read_img, resize_long, selection, threshold, write_image

LIMIT=55*1024*1024
MAX_BATCH=120
DEMO=ROOT/'示例'/'手持身体油.png'
@lru_cache(maxsize=1)
def sample_images():
    # Only match a byte-identical copy of a shipped AI illustration, even if renamed.
    photos=[DEMO,*(ROOT/'示例'/('橙花戒指_'+s+'.png') for s in ('01_穿搭封面','02_手部近景','03_单品静物'))]
    return frozenset(hashlib.sha256(p.read_bytes()).hexdigest()[:32] for p in photos if p.is_file())

CLEAN_RX=re.compile(r'[\x00-\x1f<>:"/\\|?*\u202a-\u202e\u2066-\u2069]+')
def clean(s,n=42):
    v=CLEAN_RX.sub('_',str(s)).strip(' ._')[:n].rstrip(' .')
    if re.fullmatch('CON|PRN|AUX|NUL|COM[0-9]|LPT[0-9]',v,re.I):v='_'+v
    return v or '照片'

def text(v,n=450):
    return str(v or '').strip().replace('\x00','')[:n]

def guard(flag,reason):
    if not flag:raise ValueError(reason)

def number(v,lo,hi):
    x=float(v)
    guard(math.isfinite(x) and lo<=x<=hi,'数值超出范围。')
    return x

def pick(val,options):
    guard(val in options,'选项不正确。')
    return val

def csv_file(dest,rows):
    def cell(v):
        s=str(v)
        return "'"+s if s.lstrip().startswith(('=','+','-','@')) else s
    tmp=dest.with_name(uuid.uuid4().hex[:8]+'.tmp')
    try:
        with tmp.open('w',encoding='utf-8-sig',newline='') as f:
            out=csv.writer(f)
            for row in rows:out.writerow([cell(x) for x in row])
        tmp.replace(dest)
    finally:tmp.unlink(missing_ok=True)

def json_file(dest,v):
    tmp=dest.with_name(uuid.uuid4().hex[:8]+'.tmp')
    try:
        tmp.write_text(json.dumps(v,ensure_ascii=False,indent=2),encoding='utf8')
        tmp.replace(dest)
    finally:tmp.unlink(missing_ok=True)

def options(v):
    modes=v.get('modes',['wrist'])
    guard(isinstance(modes,list) and 1<=len(modes)<=3,'请选择一到三种动作。')
    modes=list(dict.fromkeys(pick(k,MODES) for k in modes))
    settings=Settings(
        aspect=pick(v.get('aspect','3:4'),[*ASPECTS,'original']),
        width=pick(v.get('width',720),(480,720,1080)),
        fps=pick(v.get('fps',24),(24,30)),
        seconds=number(v.get('seconds',3),2,8),
        amplitude=number(v.get('amplitude',1),.25,1.5),
        loop=v.get('loop',True) is True,
        fit=v.get('fit',False) is True)
    return settings,modes

def edit(v):
    level=v.get('level')
    if level is not None:level=int(number(level,1,99))
    focus=v.get('focus',[.5,.5])
    guard(len(focus)==2,'焦点格式不正确。')
    focus=tuple(number(t,0,1) for t in focus)
    strokes=v.get('strokes',[])
    guard(len(strokes)<=180,'最多保留 180 笔，请撤销部分笔画。')
    final=[]
    for s in strokes:
        pts=s.get('p',[])
        guard(len(pts)<=2000,'一笔过长，请缩短。')
        final.append({'p':[(number(x,0,1),number(y,0,1)) for x,y in pts],'r':number(s.get('r',.03),.002,.18),'add':bool(s.get('add',True))})
    return level,final,focus

class Library:
    def __init__(self,home=ROOT):
        self.home=Path(home).resolve()
        self.cache=self.home/'本机缓存'
        self.photos=self.cache/'照片'
        self.folder=self.home/'待处理'
        self.out=self.home/'导出'
        self.ledger=self.home/'提交记录'
        for d in (self.photos,self.folder,self.out):
            guard(d.resolve().is_relative_to(self.home),'请使用普通本地工作目录。')
            d.mkdir(parents=True,exist_ok=True)
        self.lock=threading.Lock()
        self.dlock=threading.Lock()
        self.last=None
    def new(self,label):
        now=datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
        d=self.out/(now+'_'+label+'_'+uuid.uuid4().hex[:5])
        d.mkdir()
        return d
    def path(self,key,ext='.png'):
        guard(isinstance(key,str) and re.fullmatch('[0-9a-f]{32}',key),'照片编号无效。')
        p=self.photos/(key+ext)
        guard(p.resolve().parent==self.photos.resolve() and p.is_file(),'照片缓存不存在，请重新导入。')
        return p
    def read(self,key):return read_img(self.path(key))
    def import_file(self,name,b):
        path=Path(name)
        name=clean(path.stem,70)+path.suffix
        guard(Path(name).suffix.lower() in EXT,'请选择 JPG、PNG、WebP、HEIC 等静态照片。')
        guard(0<len(b)<=LIMIT,'单张照片需小于 55 MB。')
        key=hashlib.sha256(b).hexdigest()[:32]
        with self.lock:
            path=self.photos/(key+'.png')
            thumb=self.photos/(key+'.jpg')
            info=self.photos/(key+'.json')
            if not (path.is_file() and thumb.is_file() and info.is_file()):
                try:im=read_img(io.BytesIO(b))
                except Exception as e:
                    raise ValueError('无法解码这张照片，请转成 JPG 或 PNG 后重试。') from e
                h,w=im.shape[:2]
                write_image(path,im)
                write_image(thumb,resize_long(im,960),90)
                json_file(info,dict(id=key,name=name,w=w,h=h))
            saved=json.loads(info.read_text('utf8'))
            if key in sample_images():saved['sampleAsset']=True
            return saved
    def load_file(self,file):
        guard(file.is_file() and file.stat().st_size<=LIMIT,'照片不存在或超过 55 MB。')
        return self.import_file(file.name,file.read_bytes())
    def inbox(self):
        done={}; errors=[]
        for f in sorted(self.folder.iterdir(),key=lambda x:x.name.casefold()):
            if not f.is_file() or f.is_symlink() or f.suffix.lower() not in EXT:continue
            if len(done)>=MAX_BATCH:
                errors.append('一次最多导入 120 张不同照片，请分批放入。')
                break
            try:
                data=self.load_file(f)
                if data['id'] in done:errors.append(clean(f.name)+' 与已导入照片相同，已跳过。')
                done[data['id']]=data
            except ValueError as e:errors.append(clean(f.name)+' · '+str(e))
            except OSError:errors.append(clean(f.name)+' · 读取失败，请检查文件和可用磁盘空间。')
        return list(done.values()),errors
    def title(self,key):
        return clean(Path(json.loads(self.path(key,'.json').read_text('utf8'))['name']).stem,25)
    def layers(self,key,im,level=None,strokes=None):
        with self.dlock:
            if self.last is None or self.last[0]!=key:
                d=estimate(im)
                self.last=(key,d,None,None)
            _,d,current,mask=self.last
            n=threshold(d) if level is None else level
            tag=(n,json.dumps(strokes or [],sort_keys=True))
            if current!=tag:
                mask=selection(im,d,n,strokes)
                self.last=(key,d,tag,mask)
            return d,mask,n
    def clear(self):
        # Keep submission receipts and exports. Only remove photo cache entries owned by this program.
        with self.lock,self.dlock:
            self.last=None
            for f in self.photos.iterdir():
                if re.fullmatch(r'[a-f0-9]{32}\.(?:png|jpg|json)',f.name) and f.is_file() and not f.is_symlink():f.unlink()
