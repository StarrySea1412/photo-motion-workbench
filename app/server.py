"""Loopback-only web workbench. Never launches or checks any provider automatically."""
from __future__ import annotations
import argparse, base64, contextlib, hashlib, json, os, re, secrets, socket, sys, threading, time, webbrowser, tempfile
from importlib.util import find_spec
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit
from assets import DEMO, LIMIT, MAX_BATCH, Library, guard, options, edit, text, clean
from jobs import Runner, bridge, err_text
from campaign import PRESETS,VIDEO_PROMPT,table,FIELDS
from engine import ROOT, MODEL, Scene, MODES, encode, resize_long, mask_diagnostics, cv, np
import reference
import detail
import continuation
import reel
from director import Desk

STATIC=ROOT/'app'/'static'
EXHIBIT=frozenset(('ring.mp4 oil.mp4 takes.mp4 print.mp4 control.mp4 takes.jpg print.jpg control.jpg '
                   'ring-poster.jpg oil-poster.jpg still-ring.jpg still-oil.jpg pair.jpg example.zip '
                   'ring0.jpg ring1.jpg ring2.jpg ring3.jpg oil0.jpg oil1.jpg oil2.jpg oil3.jpg').split())
RING_PHOTOS={
    'ring-cover':'橙花戒指_01_穿搭封面.png',
    'ring-hand':'橙花戒指_02_手部近景.png',
    'ring-still':'橙花戒指_03_单品静物.png'
}
SAMPLES={**{k:f'{i:02d}_{n}.mp4' for i,(k,n) in enumerate(MODES.items(),1)},
         'director-film':'Codex_橙花落在杯沿.mp4','director-review':'Codex_复核抽帧.jpg','director-log':'Codex_分镜.json',
         **RING_PHOTOS,'ring-series':'橙花戒指_成片预览.jpg','ring-film':'橙花戒指_三镜头微动.mp4',
         'ring-sip':reference.DRIVE,'ring-fix':'橙花戒指_花心跟踪修复.mp4',
         'ring-natural':'橙花戒指_自然抬放.mp4','ring-naturalgif':'橙花戒指_自然抬放.gif',
         'ring-six':'橙花戒指_动作成片.mp4','ring-sixgif':'橙花戒指_动作成片.gif',
         'ring-photos':'橙花戒指_三图成片.mp4','ring-photosgif':'橙花戒指_三图成片.gif',
         'ring-flow':'橙花戒指_自然抬放循环.mp4','ring-flowgif':'橙花戒指_自然抬放循环.gif',
         'ring-lower':'橙花戒指_第三次续拍_智谱原片.mp4','ring-pickup':'橙花戒指_放杯首帧.jpg',
         'ring-vs':'橙花戒指_倒放与续拍对比.mp4','ring-story':'橙花戒指_窗边一口咖啡.mp4',
         'ring-band':'橙花戒指_放杯修复前后.mp4','ring-notes':'橙花戒指_放杯续拍提示词.txt',
         'ring-round2':'橙花戒指_第二次抬杯_智谱原片.mp4','ring-duo':'橙花戒指_两次原片同步对比.mp4',
         'ring-trim':'橙花戒指_抬杯短版.mp4','ring-trimgif':'橙花戒指_抬杯短版.gif',
         'ring-return':'橙花戒指_抬杯往返循环.mp4','ring-returngif':'橙花戒指_抬杯往返循环.gif',
         'ring-lift':'橙花戒指_抬杯短版_花心修复.mp4','ring-macro':'橙花戒指_抬杯修复前后.mp4',
         'ring-loop':'橙花戒指_抬杯循环_花心修复.mp4','ring-loopgif':'橙花戒指_抬杯循环_花心修复.gif',
         'ring-edit':'橙花戒指_窗边穿搭_剪辑版.mp4','ring-guide':'橙花戒指_动作与轮廓.mp4',
         'ring-frames':'橙花戒指_动作抽帧.jpg','ring-compare':'橙花戒指_花心对比.mp4',
         'ring-gif':'橙花戒指_举杯预览.gif',
         'flash':'04_云端手腕动作_原片.mp4','grid':'同一张照片_四种动效.mp4','photo':DEMO.name}
MIMES={'.jpg':'image/jpeg','.jpeg':'image/jpeg','.png':'image/png','.webp':'image/webp','.gif':'image/gif','.mp4':'video/mp4',
       '.html':'text/html; charset=utf-8','.css':'text/css; charset=utf-8','.js':'text/javascript; charset=utf-8',
       '.svg':'image/svg+xml','.csv':'text/csv; charset=utf-8','.txt':'text/plain; charset=utf-8','.zip':'application/zip','.json':'application/json; charset=utf-8','.mov':'video/quicktime','.m4v':'video/mp4','.webm':'video/webm'}

class Workbench(ThreadingHTTPServer):
    allow_reuse_address=False
    daemon_threads=True
    def __init__(self,host,home=ROOT,*,offline=False):
        super().__init__(host,Handler)
        self.offline=offline
        self.layered=(not offline and os.environ.get('PHOTO_MOTION_DISABLE_INFERENCE')!='1'
                      and MODEL.is_file() and find_spec('onnxruntime') is not None)
        self.address='127.0.0.1:'+str(self.server_port)
        self.token=secrets.token_hex(24)
        self.lib=Library(home)
        self.runner=Runner(self.lib)
        self.desk=Desk(self.lib,SAMPLES)
        self.preview_lock=threading.Lock()
        self.preview_dir=self.lib.cache/'预览'
        self.preview_dir.mkdir(exist_ok=True)
        self.previews={}
        self.references={}
        self.session=secrets.token_hex(6)
    def action_pack(self,data,source):
        # Serialize preparation with other jobs to keep caches, shutdown and file lookup consistent.
        with self.runner.lock:
            self.runner.idle()
            task=data.get('task','reference')
            ops={'join':('正向拼接',continuation.join),'detail':('局部修复',detail.repair),
                 'reel':('六秒剪辑',reel.build),
                 'reference':('动作参考',reference.make_bundle)}
            guard(isinstance(task,str) and task in ops,'本机动作任务无效。')
            label,handler=ops[task]
            if task=='reel' and not self.layered:
                data={**data,'mode':'push'}
            if task in ('join','reel') and 'pairLabel' in data:
                name=data['pairLabel']
                guard(isinstance(name,str) and 0<len(name.strip())<=255,'请检查该组商品的文件名。')
                data['pairLabel']=clean(name,32)
                label+='_'+data['pairLabel']
            folder=self.lib.new(label)
            try:
                info=handler(self.lib,folder,data,source)
                self.references[folder.name]=info
                return info
            except Exception:
                if not any(folder.iterdir()):folder.rmdir()
                raise
    def preview(self,data):
        item=data['photo']
        im=self.lib.read(item['id'])
        settings,modes=options(data)
        level,strokes,settings.focus=edit(item)
        settings.width=396
        settings.fps=18
        md=modes[0]
        tag=hashlib.sha256(json.dumps([self.session,data],sort_keys=True).encode()).hexdigest()[:24]
        if tag in self.previews:return self.previews[tag]
        warning=''
        if md!='push':
            try:
                dep,mask,_=self.lib.layers(item['id'],im,level,strokes)
                scene=Scene(im,settings,True,dep,mask)
                warning=scene.reason
            except Exception:
                warning='本图分层不可用，预览已改用轻推。'
                scene=Scene(im,settings,False)
        else:scene=Scene(im,settings,False)
        caption=text(data.get('caption'),80)
        guard(len(caption.splitlines())<=3 and all(len(l)<=28 for l in caption.splitlines()),'文案最多三行，每行 28 字。')
        encode(scene,'push' if warning else md,self.preview_dir/(tag+'.mp4'),caption=caption)
        self.previews[tag]={'tag':tag,'warning':warning,'mode':'push' if warning else md}
        return self.previews[tag]
    def mask(self,item):
        key=item['id']
        level,strokes,_=edit(item)
        im=self.lib.read(key)
        dep,mask,n=self.lib.layers(key,im,level,strokes)
        reason=mask_diagnostics(mask,dep)
        small=resize_long(mask,960)
        rgb=np.empty((*small.shape,4),np.uint8)
        rgb[:,:,:3]=(148,210,38)
        rgb[:,:,3]=np.uint8(small*.48)
        return {'layer':base64.b64encode(cv.imencode('.png',rgb)[1]).decode('ascii'),'level':n,'warning':reason}
    def dispatch(self,route,data):
        lib=self.lib
        q=self.runner
        if not self.layered:
            if route=='mask':
                raise ValueError('当前未启用分层。请使用整图轻推。')
            if route in ('submit','preview') and 'plan' not in data:
                guard(data.get('modes',['push'])==['push'],'当前未启用分层，请选择整图轻推。')
                data={**data,'modes':['push']}
        if self.offline and (route=='studio' or (route=='submit' and 'plan' in data)):
            raise ValueError('离线验收未启用外部服务。可继续整理本机素材、试剪或导出动作包。')
        if route=='director/list':return self.desk.index()
        if route=='director/get':return self.desk.task(data.get('id'))
        if route=='director/create':
            with q.lock:
                q.idle()
                return self.desk.create(data)
        if route=='director/recut':
            with q.lock:
                q.idle()
                return self.desk.recut(data)
        if route=='director/gif':
            with q.lock:
                q.idle()
                return self.desk.make_gif(data)
        if route=='director/open':
            d=self.desk.folder(data.get('id'))
            if os.name=='nt':os.startfile(str(d))
            return {'name':d.name}
        if route=='state':return {'active':q.active,'jobs':q.recent(),'max':MAX_BATCH,'presets':PRESETS,'prompt':VIDEO_PROMPT,'fields':FIELDS}
        if route=='local-films':
            # A transient list of approved local outputs. No directory scan or persistence in the browser.
            with q.lock:
                films=[]
                for key,record in q.jobs.items():
                    if record['kind']!='local' or record['state']=='running':continue
                    seen=set()
                    for row in record['rows']:
                        mp4=row[3]
                        if not mp4 or mp4 in seen or mp4 not in record['files']:continue
                        seen.add(mp4)
                        alt=Path(mp4).with_suffix('.gif').name
                        films.append(dict(id=key,title=row[0],effect=row[2],video=mp4,
                                          gif=alt if alt in record['files'] else ''))
                for key,record in self.references.items():
                    if record.get('variant') not in ('photos','motion'):continue
                    files=record['files']
                    films.append(dict(id=key,title=record['pairLabel'],
                                      effect='组图短片' if record['variant']=='photos' else '人物动作',
                                      video=files[0],gif=files[1] if len(files)>1 else ''))
                films.sort(key=lambda r:r['id'][:15],reverse=True)
                return {'items':films}
        if route=='table':return {'rows':table(data['text'])}
        if route=='demo':return lib.load_file(DEMO)
        if route=='ring-sample':
            key=data.get('key')
            guard(isinstance(key,str) and key in RING_PHOTOS,'没有找到这张戒指示例照片。')
            return lib.load_file(ROOT/'示例'/RING_PHOTOS[key])
        if route=='inbox':
            photos,issues=lib.inbox()
            return {'photos':photos,'issues':issues}
        if route in ('quick-archive','reel-archive'):
            with q.lock:
                q.idle()
                if route=='quick-archive':
                    info=reel.quick_archive(lib,self.references,q.jobs,data.get('items'))
                else:info=reel.archive(lib,self.references,data.get('ids'))
                self.references[info['id']]=info
                return info
        if route=='import-result':
            p=q.media(data['job'],data['name'])
            guard(p.suffix.lower() in {'.png','.jpg','.jpeg','.webp'},'只能导入静态成图。')
            return lib.load_file(p)
        if route=='studio':return bridge({'action':'check'})
        if route=='plan':return q.plan(data)
        if route=='submit':return q.submit(data)
        if route=='job':return q.get(data['id'])
        if route=='stop':
            q.request_stop(data['id'])
            return {}
        if route in ('preview','mask'):
            with self.preview_lock:
                return self.mask(data) if route=='mask' else self.preview(data)
        if route=='folder':
            area=data.get('area','out')
            p={'inbox':lib.folder,'out':lib.out,'workflow':ROOT/'开源工作流','sample':ROOT/'示例'}.get(area)
            if area in q.jobs or area in q.plans or area in self.references:p=lib.out/area
            guard(p and p.is_dir() and p.resolve()==p,'没有找到这个导出目录。')
            if os.name=='nt':os.startfile(str(p))
            return {'name':p.name}
        if route=='clear':
            with q.lock,self.preview_lock:
                q.idle()
                lib.clear()
                for f in self.preview_dir.iterdir():
                    if re.fullmatch('[0-9a-f]{24}.mp4',f.name) and not f.is_symlink():
                        with contextlib.suppress(OSError):f.unlink()
                self.previews={}
                return {}
        if route=='quit':
            with q.lock:q.idle()
            threading.Thread(target=self.shutdown,daemon=True).start()
            return {}
        raise ValueError('不支持的操作。')

class Handler(BaseHTTPRequestHandler):
    protocol_version='HTTP/1.0'
    def log_message(self,*a):pass
    def setup(self):
        super().setup()
        self.connection.settimeout(100)
    def allowed(self):
        s=self.server
        return (self.headers.get('Host')==s.address and
            self.headers.get('Origin','http://'+s.address)=='http://'+s.address and
            self.headers.get('Sec-Fetch-Site','same-origin') in ('same-origin','none'))
    def headers_for(self,n,mime,status=200,extra=None):
        self.send_response(status)
        self.send_header('Content-Type',mime)
        self.send_header('Content-Length',str(n))
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('X-Frame-Options','DENY')
        self.send_header('Cross-Origin-Resource-Policy','same-origin')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; media-src 'self' blob:; frame-ancestors 'none'; object-src 'none'; base-uri 'none'; form-action 'none'")
        for k,v in (extra or {}).items():self.send_header(k,v)
        self.end_headers()
    def reply(self,result,status=200):
        b=json.dumps(result,ensure_ascii=False).encode('utf8')
        self.headers_for(len(b),'application/json; charset=utf-8',status)
        if self.command!='HEAD':self.wfile.write(b)
    def file(self,p):
        mime=MIMES[p.suffix.lower()]
        size=p.stat().st_size
        a,b=0,size-1
        extra={'Accept-Ranges':'bytes'}
        status=200
        header=self.headers.get('Range','')
        if header:
            r=re.fullmatch(r'bytes=(\d*)-(\d*)',header)
            if r and any(r.groups()):
                left,right=r.groups()
                a=int(left) if left else max(0,size-int(right))
                b=min(b,int(right)) if left and right else b
                if a>b or a>=size:
                    self.headers_for(0,mime,416,{'Content-Range':f'bytes */{size}'})
                    return
                status=206
                extra['Content-Range']=f'bytes {a}-{b}/{size}'
        left=b-a+1
        with p.open('rb') as f:
            self.headers_for(left,mime,status,extra)
            if self.command=='HEAD':return
            f.seek(a)
            while left:
                chunk=f.read(min(262144,left))
                if not chunk:break
                self.wfile.write(chunk)
                left-=len(chunk)
    def do_HEAD(self):self.do_GET()
    def do_GET(self):
        if not self.allowed():return self.reply({},403)
        path=unquote(urlsplit(self.path).path)
        parts=path.split('/')
        s=self.server
        try:
            if path=='/showcase':return self.file(STATIC/'showcase.html')
            if path in ('/showcase.js','/showcase.css'):return self.file(STATIC/path[1:])
            if len(parts)==3 and parts[1]=='show-assets' and parts[2] in EXHIBIT:
                return self.file(ROOT/'展厅'/parts[2])
            if path in ('/','/director'):
                b=(STATIC/('director.html' if path=='/director' else 'index.html')).read_bytes().replace(b'__LOCAL_TOKEN__',s.token.encode())
                b=b.replace(b'__LAYERED__',b'yes' if s.layered else b'no')
                self.headers_for(len(b),MIMES['.html'])
                if self.command!='HEAD':self.wfile.write(b)
                return
            if len(parts)==4 and parts[1]=='director-file':return self.file(s.desk.file(parts[2],parts[3]))
            if path in ('/director.js','/director.css','/style.css','/quick.css','/ui.js','/reels.js','/quick.js','/logo.svg'):return self.file(STATIC/path[1:])
            if path=='/先看效果.html':return self.file(ROOT/'先看效果.html')
            if path in ('/app/static/guide.js','/app/static/logo.svg'):return self.file(STATIC/parts[-1])
            if len(parts)==3 and parts[1]=='示例' and parts[2] in {*SAMPLES.values(),'03_手持微摆.gif','样片复现提示词.txt','组图模板.csv'}:
                return self.file(ROOT/'示例'/parts[2])
            if len(parts)==3:
                _,group,key=parts
                if group=='sample' and key in SAMPLES:return self.file(ROOT/'示例'/SAMPLES[key])
                if group=='thumb':return self.file(s.lib.path(key,'.jpg'))
                if group=='preview' and key in s.previews:return self.file(s.preview_dir/(key+'.mp4'))
            if len(parts)==4 and parts[1]=='media':
                if parts[2] in s.references:
                    guard(parts[3] in s.references[parts[2]]['files'],'文件不存在。')
                    p=s.lib.out/parts[2]/parts[3]
                    guard(p.is_file() and p.resolve()==p,'文件不存在。')
                    return self.file(p)
                return self.file(s.runner.media(parts[2],parts[3]))
        except (BrokenPipeError,ConnectionAbortedError,ConnectionResetError,TimeoutError):return
        except (ValueError,KeyError,OSError):pass
        self.reply({'error':'文件未找到'},404)
    def read_body(self,n):
        chunk=self.rfile.read(n)
        self.unread-=len(chunk)
        return chunk
    def discard_body(self):
        # Finish receiving a bounded loopback POST on validation errors. Unread bytes can
        # otherwise cause Windows to reset the connection instead of displaying the reason.
        deadline=time.monotonic()+2.
        with contextlib.suppress(OSError):
            while self.unread>0 and time.monotonic()<deadline:
                self.connection.settimeout(.5)
                if not self.read_body(min(self.unread,262144)):break
    def receive_reference(self,n):
        guard(self.headers.get_content_type()=='application/octet-stream','请在工作台内使用动作参考。')
        guard(4<n<=4+reference.MAX_MOVIE+reference.MAX_META,'视频上限 160 MB，请截取需要的片段。')
        self.unread=n
        length=int.from_bytes(self.read_body(4),'big')
        guard(0<length<=min(n-4,reference.MAX_META),'动作参数缺失。')
        data=json.loads(self.read_body(length).decode('utf8'))
        guard(isinstance(data,dict),'参数无效。')
        left=n-length-4
        if data.get('task')=='codex':
            with self.server.runner.lock:
                self.server.runner.idle()
                return self.server.desk.receive(data,self.read_body,left)
        if data.get('task')=='reel':
            if data.get('sample') is True or data.get('variant')=='photos':
                guard(left==0,'纯照片模式和示例无需外加视频。')
                return self.server.action_pack(data,None)
            ext=data.get('ext')
            guard(data.get('variant')=='motion' and isinstance(ext,str) and ext in continuation.SUFFIXES
                  and 0<left<=reference.MAX_MOVIE,'请选择一段 MP4、MOV 或 M4V 动作视频。')
        if data.get('task')=='join':
            if data.get('sample') is True:
                guard(left==0 and 'sampleClip' not in data,'拼接示例不能混用其他视频。')
                sources=tuple(ROOT/'示例'/SAMPLES[k] for k in ('ring-lift','ring-lower'))
                return self.server.action_pack(data,sources)
            sz=data.get('firstSize')
            exts=(data.get('firstExt'),data.get('nextExt'))
            guard(type(sz) is int and 0<sz<left<=reference.MAX_MOVIE,'两段视频合计上限 160 MB。')
            guard(all(isinstance(e,str) and e in continuation.SUFFIXES for e in exts),'请选择普通 MP4 或 MOV 视频。')
            with tempfile.TemporaryDirectory(prefix='photo-motion-pair-') as temp:
                sources=[]
                for name,size,ext in zip(('parent','next'),(sz,left-sz),exts):
                    p=Path(temp)/(name+ext)
                    with p.open('xb') as fp:
                        while size:
                            chunk=self.read_body(min(size,262144))
                            guard(chunk,'短片数据不完整。')
                            fp.write(chunk)
                            size-=len(chunk)
                    sources.append(p)
                return self.server.action_pack(data,sources)
        if data.get('sample') is True:
            guard(left==0,'示例不接收其他视频。')
            if data.get('sampleClip')=='trim':
                guard(data.get('task')=='detail','抬杯短版只能用于局部修复。')
                return self.server.action_pack(data,ROOT/'示例'/SAMPLES['ring-trim'])
            guard(data.get('sampleClip','demo')=='demo','示例片无效。')
            return self.server.action_pack(data,reference.DEMO)
        ext=data.get('ext')
        guard(isinstance(ext,str) and ext in reference.TYPES and 0<left<=reference.MAX_MOVIE,'选择 MP4、MOV 或 WebM 短片，最多 160 MB。')
        with tempfile.TemporaryDirectory(prefix='photo-motion-') as temp:
            p=Path(temp)/('take'+ext)
            with p.open('xb') as fp:
                while left:
                    chunk=self.read_body(min(left,1024*256))
                    guard(chunk,'视频数据不完整，请重新导入。')
                    fp.write(chunk)
                    left-=len(chunk)
            return self.server.action_pack(data,p)
    def do_POST(self):
        s=self.server
        self.unread=0
        token=self.headers.get('X-Local-Token','')
        if not self.allowed() or not token.isascii() or not secrets.compare_digest(s.token,token):
            # On Windows an unread POST can reset the connection before the 403 reaches an old tab.
            # Discard only a short request body. Never process the payload or wait for a large upload.
            with contextlib.suppress(ValueError,OSError):
                length=int(self.headers.get('Content-Length','0'))
                if 0<length<=65536:
                    self.connection.settimeout(.5)
                    self.rfile.read(length)
            return self.reply({'error':'请求已过期，请刷新页面。'},403)
        try:
            path=urlsplit(self.path).path
            guard(path.startswith('/api/'),'无效请求。')
            route=path[5:]
            n=int(self.headers.get('Content-Length','0'))
            if route=='reference':return self.reply(self.receive_reference(n))
            guard(0<n<=(LIMIT if route=='upload' else 5_000_000),'照片过大，单张上限为 55 MB。')
            b=self.rfile.read(n)
            if route=='upload':
                result=s.lib.import_file(unquote(self.headers.get('X-Photo-Name','')),b)
            else:
                guard(self.headers.get_content_type()=='application/json','请刷新后重试。')
                data=json.loads(b)
                guard(isinstance(data,dict),'参数无效。')
                result=s.dispatch(route,data)
            self.reply(result)
        except (BrokenPipeError,ConnectionAbortedError,ConnectionResetError,TimeoutError):return
        except Exception as e:
            if self.unread>0:self.discard_body()
            self.reply({'error':err_text(e) if not isinstance(e,(KeyError,TypeError)) else '缺少必要参数。'},400)

def main():
    ap=argparse.ArgumentParser(description='照片微动与画境组图工具')
    ap.add_argument('--port',type=int,default=0)
    ap.add_argument('--no-open',action='store_true')
    ap.add_argument('--director',action='store_true',help='打开交给 Codex 页面')
    ap.add_argument('--showcase',action='store_true',help='打开成片与验收演示')
    ap.add_argument('--offline',action='store_true',help='禁用画境连接、提交和本机深度推理')
    args=ap.parse_args()
    if args.offline:os.environ['PHOTO_MOTION_DISABLE_INFERENCE']='1'
    with Workbench(('127.0.0.1',args.port),offline=args.offline) as srv:
        url='http://'+srv.address+('/showcase' if args.showcase else '/director' if args.director else '/')
        print('\n微动工坊已在本机启动  '+url+'\n使用期间请保持窗口打开。完成后点网页菜单的退出工坊或按 Ctrl+C。\n',flush=True)
        if not args.no_open:webbrowser.open(url)
        try:srv.serve_forever(poll_interval=.4)
        except KeyboardInterrupt:srv.runner.stop.set()

if __name__=='__main__':main()
