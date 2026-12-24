"""The workbench stages a task. Only the user's Codex conversation authors and reviews it."""
from __future__ import annotations
import argparse, contextlib, datetime, hashlib, json, os, re, secrets, shutil, sys, tempfile, zipfile
from pathlib import Path
from urllib.parse import urlencode, quote
from assets import Library, guard, json_file, clean, LIMIT, MAX_BATCH, csv_file, sample_images
from engine import ROOT, read_img, write_image, EXT, gif
from reference import MAX_MOVIE
from continuation import SUFFIXES
from director_media import storyboard, photo_sheets, plan_for, assemble, clean_text

ID=r'CX-[0-9A-F]{8}'
PUBLIC=r'(?:(?:photo-\d{3}|board-\d{2}|reference|motion)\.jpg|(?:film|check|cover)-\d{3}-[0-9a-f]{6}\.(?:mp4|jpg|png)|(?:film-\d{3}-[0-9a-f]{6})\.gif|(?:delivery-[0-9a-f]{6})\.zip)'
STATE={'ready':'待交给 Codex','seen':'正在看素材','hold':'等待补充','draft':'待看样片','revise':'需要调整','done':'已复核'}
V=1

def digest(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()

def checked(folder,name):
    guard(isinstance(name,str) and re.fullmatch(r'[a-z0-9-]+\.[a-z0-9]+',name),'文件名无效。')
    p=folder/name
    guard(p.is_file() and p.resolve()==p,'任务文件丢失或不可用。')
    return p

@contextlib.contextmanager
def lease(folder):
    path=folder/'edit.lock'
    guard(not path.is_symlink() and path.resolve()==path,'任务目录异常。')
    with path.open('a+b') as f:
        if not f.tell():f.write(b'1');f.flush()
        f.seek(0)
        try:
            if os.name=='nt':
                import msvcrt
                msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
            else:
                import fcntl
                fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except OSError:raise ValueError('这份任务正在处理，请稍后重试。') from None
        yield

def state(task):
    rows=task['items']
    n=sum(i['stage']=='done' for i in rows)
    flags={i['stage'] for i in rows}
    stage=next(k for k in ('hold','revise','draft','seen','ready','done') if k in flags)
    started=any(x['stage']!='ready' for x in rows)
    label='制作中' if started and stage=='ready' else STATE[stage]
    name=rows[0].get('plan',{}).get('title') if len(rows)==1 else None
    return dict(id=task['id'],stage=stage,label=label,completed=n,total=len(rows),started=started,
                revision=task['revision'],created=task['created'],name=name or task['name'])

def item_of(task,num):
    guard(type(num) is int and 1<=num<=len(task['items']),'组号无效。')
    return task['items'][num-1]

class Desk:
    def __init__(self,lib,examples=None):
        self.lib=lib
        self.home=lib.home
        self.samples=examples or {}
        self.out=lib.out
    def folder(self,key):
        guard(isinstance(key,str) and re.fullmatch(ID,key),'任务编号无效。')
        p=self.out/key
        guard(p.is_dir() and p.resolve()==p,'找不到任务，请检查是否在同一个工坊。')
        return p
    def read(self,key):
        p=checked(self.folder(key),'task.json')
        guard(p.stat().st_size<5_000_000,'任务单过大。')
        t=json.loads(p.read_text('utf8'))
        guard(t['id']==key and t['version']==V,'任务单格式不符。')
        return t
    def index(self):
        items=[]
        for p in self.out.glob('CX-????????'):
            try:items.append(state(self.read(p.name)))
            except (ValueError,OSError,KeyError,TypeError,IndexError,StopIteration):continue
        return sorted(items,key=lambda t:t['created'],reverse=True)
    def task(self,key):
        t=self.read(key)
        ticket=('请亲自处理微动工坊任务 '+key+'。先读「交给Codex.md」，打开这单的商品图和参考帧，按组完成制作、复核和回填。'
                '只处理这张任务单。不要下载或启动本机模型、切换第三方接口或付费。')
        # Only pass a return link to this interactive session. Never store it in tasks or bundles.
        thread=os.environ.get('CODEX_THREAD_ID','')
        jump='codex://threads/'+thread if re.fullmatch(r'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}',thread) else ''
        return {**t,'status':state(t),'prompt':'工作目录为「'+str(self.home)+'」。'+ticket,
                'backToChat':jump,'launch':'codex://threads/new?'+urlencode({'path':str(self.home),'prompt':ticket},quote_via=quote)}
    def file(self,key,name):
        guard(isinstance(name,str) and re.fullmatch(PUBLIC,name),'此文件不供预览。')
        t=self.read(key)
        allowed=set(t['boards'])
        for k in ['ref','clip']:
            if t.get(k):allowed.add(t[k]['board'])
        for item in t['items']:
            allowed.update(p['preview'] for p in item['photos'])
            if item.get('generated'):allowed.add(item['generated']['source'])
            if item.get('cut'):
                allowed.update([item['cut']['film'],item['cut']['board']])
                if item['stage']=='done':allowed.add(Path(item['cut']['film']).with_suffix('.gif').name)
        if t.get('zip'):allowed.add(t['zip'])
        guard(name in allowed,'文件不属于这份任务。')
        return checked(self.folder(key),name)
    def recut(self,data):
        """Fork one selected group's verified inputs. Keep the previous film and billing scope unchanged."""
        key=data.get('id')
        src=self.folder(key)
        notes=clean_text(data.get('notes'),900)
        with lease(src):
            old=self.read(key)
            item=item_of(old,data.get('num'))
            guard(item['stage'] in ('done','hold','revise'),'请先等该组停止或完成，再剪新版本。')
            new='CX-'+secrets.token_hex(4).upper()
            group={'num':1,'stage':'ready','photos':[]}
            task=dict(version=V,id=new,created=datetime.datetime.now().isoformat(timespec='microseconds'),
                      name=clean(item.get('plan',{}).get('title',old['name']),30)+' · 再剪',notes=notes,
                      sample=old['sample'],group='all',music=old['music'],generate=False,mark=old['mark'],
                      revision=1,items=[group],origin={'id':key,'group':item['num']})
            if item.get('plan'):
                group['previous']={'shots':[dict(src=s['src'],frames=s['frames'],note=s['note']) for s in item['plan']['shots']],
                                   'direction':item['plan']['direction']}
            with tempfile.TemporaryDirectory(dir=self.out,prefix='cx-recut-') as temp:
                d=Path(temp)/new
                d.mkdir()
                def copy_safely(name,checksum=None,dest=None):
                    p=checked(src,name)
                    if checksum:guard(digest(p)==checksum,'原任务的素材被改动。请重新选图。')
                    target=d/(dest or name)
                    guard(target.resolve().parent==d and not target.exists(),'原任务的文件名重复。')
                    shutil.copyfile(p,target)
                for photo in item['photos']:
                    copy_safely(photo['source'],photo['sha'])
                    copy_safely(photo['preview'])
                    group['photos'].append(photo)
                if item.get('generated'):
                    p=item['generated']
                    next_num=max(int(p['key'][1:]) for p in group['photos'])+1
                    stem=f'photo-{next_num:03d}'
                    copy_safely(p['source'],p['sha'],stem+'.png')
                    im=read_img(d/(stem+'.png'))
                    from engine import resize_long
                    write_image(d/(stem+'.jpg'),resize_long(im,960),90)
                    group['photos'].append(dict(key=f'P{next_num:03d}',source=stem+'.png',preview=stem+'.jpg',
                                                title='上版穿搭图',w=im.shape[1],h=im.shape[0],sha=p['sha'],ai=True))
                for role in ('ref','clip'):
                    if not old.get(role):continue
                    info=old[role]
                    copy_safely(info['board'])
                    if role=='clip':copy_safely(info['source'],info['sha'])
                    task[role]=info
                task['boards']=photo_sheets(d,group['photos'])
                json_file(d/'task.json',task)
                d.rename(self.out/new)
        return self.task(new)
    def make_gif(self,data):
        key=data.get('id')
        d=self.folder(key)
        with lease(d):
            task=self.read(key)
            item=item_of(task,data.get('num'))
            guard(item['stage']=='done' and data.get('film')==item['cut']['film'],'请先复核这一版成片。')
            src=checked(d,item['cut']['film'])
            guard(digest(src)==item['cut']['sha'],'成片已改动，请再次核对。')
            dst=src.with_suffix('.gif')
            guard(dst.resolve()==dst,'动图路径无效。')
            if not dst.is_file():gif(src,dst)
            return {'name':dst.name}
    def create(self,data,ref=None,clip=None):
        guard(isinstance(data,dict),'请检查任务单。')
        keys=data.get('photos',[])
        demo=data.get('sample') is True
        if demo:
            guard(not keys and not ref and not clip,'示例不能和自己的素材混用。')
            folder=ROOT/'示例'
            keys=[self.lib.load_file(folder/self.samples[k])['id'] for k in ('ring-cover','ring-hand','ring-still')]
            clip=folder/self.samples['ring-natural']
            ref=folder/self.samples['ring-story']
        guard(isinstance(keys,list) and 1<=len(keys)<=MAX_BATCH and all(isinstance(k,str) for k in keys),'请先选择 1 至 120 张照片。')
        guard(len(set(keys))==len(keys),'有重复照片，请移除重复项。')
        mode=data.get('group','all')
        guard(mode in ('all','each','three'),'请选择分组方式。')
        count={'each':1,'all':len(keys),'three':3}[mode]
        guard(len(keys)%count==0,'每三张一组时，请补齐最后一组。')
        guard(not clip or count==len(keys),'动作片只能用于同一款商品，请按款单独建立任务。')
        desc=data.get('notes','')
        guard(isinstance(desc,str) and len(desc)<=900,'要求最多 900 字。')
        for k in ('music','generate','mark','sample'):
            guard(k not in data or type(data[k]) is bool,'任务选项无效。')
        guard(not demo or not data.get('generate'),'示例仅剪辑已有素材。')
        key='CX-'+secrets.token_hex(4).upper()
        items=[]
        task=dict(version=V,id=key,created=datetime.datetime.now().isoformat(timespec='microseconds'),
                  name=clean(data.get('name') or ('橙花戒指 · 窗边' if demo else self.lib.title(keys[0])),38),
                  notes=desc.strip(),sample=demo,group=mode,music=data.get('music',True),generate=data.get('generate',False),
                  mark=demo or data.get('mark',False),revision=1,items=items)
        # Stage on the destination filesystem. A failed upload never publishes a half-built task.
        with tempfile.TemporaryDirectory(dir=self.out,prefix='cx-stage-') as temp:
            d=Path(temp)/key
            d.mkdir()
            for path,role,filename in [(ref,'ref','reference.jpg'),(clip,'clip','motion.jpg')]:
                if path is None:continue
                guard(path.suffix.lower() in SUFFIXES and 0<path.stat().st_size<=MAX_MOVIE,'请使用 160 MB 内的 MP4、MOV 或 M4V。')
                task[role]=dict(board=filename,**storyboard(path,d/filename))
                if role=='clip':
                    out=d/('action'+path.suffix.lower())
                    shutil.copyfile(path,out)
                    task[role].update(source=out.name,sha=digest(out),alreadyMarked=demo)
            photos=[]
            for idx,k in enumerate(keys,1):
                name=f'photo-{idx:03d}'
                dest=d/(name+'.png')
                with self.lib.lock:
                    meta=json.loads(self.lib.path(k,'.json').read_text('utf8'))
                    shutil.copyfile(self.lib.path(k),dest)
                    shutil.copyfile(self.lib.path(k,'.jpg'),d/(name+'.jpg'))
                photos.append(dict(key=f'P{idx:03d}',source=dest.name,preview=name+'.jpg',
                    title=clean(Path(meta['name']).stem,48),w=meta['w'],h=meta['h'],sha=digest(dest),ai=demo or k in sample_images()))
            task['boards']=photo_sheets(d,photos)
            for j in range(0,len(photos),count):
                items.append(dict(num=len(items)+1,photos=photos[j:j+count],stage='ready'))
            json_file(d/'task.json',task)
            d.rename(self.out/key)
        return self.task(key)
    def receive(self,data,read,n):
        amounts=[data.get(k+'Bytes',0) for k in ('ref','clip')]
        guard(all(type(x) is int and 0<=x<=MAX_MOVIE for x in amounts) and sum(amounts)==n and n<=MAX_MOVIE,'视频合计上限为 160 MB。')
        paths=[]
        with tempfile.TemporaryDirectory(prefix='cx-movies-') as temp:
            for k,size in zip(('ref','clip'),amounts):
                if not size:paths.append(None);continue
                ext=data.get(k+'Ext')
                guard(isinstance(ext,str) and ext in SUFFIXES,'请选择 MP4、MOV 或 M4V。')
                p=Path(temp)/(k+ext)
                with p.open('xb') as f:
                    while size:
                        b=read(min(size,512*1024))
                        guard(b,'视频传输中断。')
                        f.write(b);size-=len(b)
                paths.append(p)
            return self.create(data,*paths)
    def save(self,task):
        task['revision']+=1
        json_file(self.folder(task['id'])/'task.json',task)
    def work(self,key,num,action,payload=None):
        d=self.folder(key)
        with lease(d):
            t=self.read(key)
            item=item_of(t,num)
            stage=item['stage']
            guard(stage!='done','该组已复核交付，需要新版本请另建任务。')
            if action=='take':
                guard(stage in ('ready','hold','revise','seen'),'请先复核这组已有样片。')
                item['stage']='seen'
                item.pop('waiting',None)
            elif action=='hold':
                guard(stage!='draft','请先复核样片。')
                item.update(stage='hold',waiting=clean_text(payload['reason'],480))
            elif action=='cover':
                guard(t['generate'] and stage in ('seen','revise','hold'),'没有要求补图，或尚未接单。')
                path=Path(payload['file'])
                guard(path.suffix.lower() in EXT and path.is_file() and path.stat().st_size<=LIMIT,'新图文件无效。')
                guard(path.resolve() not in {checked(d,p['source']) for row in t['items'] for p in row['photos']},'补图不能使用已有的原商品图。')
                prompt=clean_text(payload['prompt'],3200)
                dest=d/(f'cover-{num:03d}-'+secrets.token_hex(3)+'.png')
                im=read_img(path)
                write_image(dest,im)
                sha=digest(dest)
                if any(sha==p['sha'] for row in t['items'] for p in row['photos']):
                    dest.unlink()
                    raise ValueError('补图不能使用已有的原商品图。')
                item.update(stage='seen',generated=dict(source=dest.name,prompt=prompt,sha=sha,ai=True))
                for k in ('cut','waiting','plan','review'):item.pop(k,None)
            elif action=='render':
                guard(stage in ('seen','revise'),'请先 take 接单，或先复核上一版。')
                plan=plan_for(t,item,payload)
                for f in [*item['photos'],item.get('generated'),t.get('clip')]:
                    if f:guard(digest(checked(d,f['source']))==f['sha'],'原素材发生变化，请重新建单。')
                with tempfile.TemporaryDirectory(dir=d,prefix='cut-') as temp:
                    temp=Path(temp)
                    meta=assemble(d,temp,t,item,plan)
                    stamp=f'{num:03d}-'+secrets.token_hex(3)
                    film=d/('film-'+stamp+'.mp4')
                    board=d/('check-'+stamp+'.jpg')
                    (temp/'film.mp4').rename(film)
                    (temp/'review.jpg').rename(board)
                    item.update(stage='draft',cut=dict(film=film.name,board=board.name,sha=digest(film),**meta),plan=plan)
                    item.pop('review',None)
            elif action=='review':
                guard(stage=='draft','请先生成待审样片。')
                review=dict(verdict=payload.get('verdict'),note=clean_text(payload.get('note'),720))
                guard(review['verdict'] in ('ok','revise'),'复核结论应为 ok 或 revise。')
                guard(payload.get('film')==item['cut']['film'] and digest(checked(d,item['cut']['film']))==item['cut']['sha'],'样片已变化，请重新抽帧复核。')
                item.update(stage='done' if review['verdict']=='ok' else 'revise',review=review)
            else:raise ValueError('不支持的制作操作。')
            if action=='review' and state(t)['stage']=='done':
                self.bundle(t,d)
            self.save(t)
            return {'item':item,'status':state(t),'boards':t['boards'],'notes':t['notes'],'directory':str(d)}
    def batch(self,key,entries):
        """Process a finite list of authored decisions. Keep completed work if one row fails."""
        guard(isinstance(entries,list) and 1<=len(entries)<=MAX_BATCH,'批次须包含 1 至 120 条决定。')
        nums=[r.get('num') if isinstance(r,dict) else None for r in entries]
        total=len(self.read(key)['items'])
        guard(all(type(n) is int and 1<=n<=total for n in nums) and len(set(nums))==len(nums),
              '批次中的组号无效或有重复。')
        guard(all(row.get('action') in ('take','render','review','hold','cover') and isinstance(row.get('data',{}),dict)
                  for row in entries),'请检查批次动作和输入。')
        results=[]
        for row in entries:
            num,action=row['num'],row['action']
            try:
                result=self.work(key,num,action,row.get('data',{}))
                item=result['item']
                results.append(dict(num=num,stage=item['stage'],cut=item.get('cut')))
            except (OSError,ValueError,KeyError,TypeError,RuntimeError) as e:
                results.append(dict(num=num,error=str(e)))
        return {'results':results,'status':state(self.read(key))}
    def bundle(self,t,d):
        name='delivery-'+secrets.token_hex(3)+'.zip'
        with tempfile.TemporaryDirectory(dir=d,prefix='package-') as temp:
            header=['组','成片','看图结论','拍摄意图','参考分析','复核记录']
            rows=[header]
            target=Path(temp)/name
            with zipfile.ZipFile(target,'x',zipfile.ZIP_STORED) as z:
                for it in t['items']:
                    cut,plan=it['cut'],it['plan']
                    n=f'{it["num"]:03d}'
                    file=n+'_'+clean(plan['title'],24)+'.mp4'
                    f=checked(d,cut['film'])
                    guard(digest(f)==cut['sha'],'有样片在复核后被改动，请核实。')
                    z.write(f,file)
                    if it.get('generated'):
                        photo=checked(d,it['generated']['source'])
                        guard(digest(photo)==it['generated']['sha'],'新图发生变化，请核实。')
                        z.write(photo,n+'_穿搭.png')
                    log=dict(plan=plan,review=it['review'],imagePrompt=it.get('generated',{}).get('prompt',''))
                    z.writestr(n+'_分镜.json',json.dumps(log,indent=2,ensure_ascii=False).encode('utf8'))
                    rows.append([n,file,plan['observed'],plan['direction'],plan.get('reference',''),it['review']['note']])
                csv_file(Path(temp)/'report.csv',rows)
                z.write(Path(temp)/'report.csv','制作清单.csv')
            target.rename(d/name)
            t['zip']=name

def main():
    ap=argparse.ArgumentParser(description='读取微动工坊的指定制作任务，回填分镜和复核结果。')
    ap.add_argument('action',choices=['list','show','take','cover','render','review','hold','batch'])
    ap.add_argument('id',nargs='?')
    ap.add_argument('num',type=int,nargs='?',default=1)
    ap.add_argument('--json',help='可用本地 UTF-8 JSON 文件替代标准输入')
    a=ap.parse_args()
    desk=Desk(Library())
    if a.action=='list':value=desk.index()
    elif a.action=='show':value=desk.read(a.id)
    else:
        data={}
        if a.action!='take':
            limit=4_000_000 if a.action=='batch' else 65536
            raw=Path(a.json).read_bytes() if a.json else sys.stdin.buffer.read(limit+1)
            guard(len(raw)<=limit,'输入太大。')
            data=json.loads(raw.decode('utf-8-sig'))
            guard(isinstance(data,dict) or (a.action=='batch' and isinstance(data,list)),'请提供 JSON 对象或批量数组。')
        value=desk.batch(a.id,data) if a.action=='batch' else desk.work(a.id,a.num,a.action,data)
    print(json.dumps(value,indent=2,ensure_ascii=False))
    if a.action=='batch' and any('error' in v for v in value['results']):raise SystemExit(2)

if __name__=='__main__':
    try:main()
    except (OSError,ValueError,KeyError,TypeError,RuntimeError) as exc:
        print('任务未提交。'+str(exc),file=sys.stderr)
        raise SystemExit(1)
