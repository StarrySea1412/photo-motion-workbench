"""Validate a PhotoMotion export, then optionally queue a local ComfyUI. No cloud calls."""
from pathlib import Path
import argparse, hashlib, http.client, json, re, time
BASE=Path(__file__).resolve().parent
ALLOWED=set(('LoadImage LoadVideo GetVideoComponents UNETLoader CLIPLoader CLIPVisionLoader VAELoader '
'ResizeImageMaskNode GetImageSize WanAnimate2Cache ModelSamplingSD3 BasicScheduler KSamplerSelect ImageFromBatch '
'CLIPVisionEncode CLIPTextEncode WanAnimate2ToVideo SamplerCustom TrimVideoLatent VAEDecode CreateVideo SaveVideo '
'WanVaceToVideo KSampler').split())
def need(ok,reason):
    if not ok: raise ValueError(reason)
def read(file):
    return json.loads(file.read_text('utf8'))
def validate_pair(graph,kind,number):
    """Trace the actual input sockets. A disconnected LoadVideo is not a driving clip."""
    def node(t):
        hits=[n['inputs'] for n in graph.values() if n['class_type']==t]
        need(len(hits)==1,'节点数量不正确 '+t)
        return hits[0]
    def source(link,expect,edges):
        for typ,port in edges:
            need(isinstance(link,list) and len(link)==2 and link[1]==0 and link[0] in graph,
                 '参考素材未正确连线。')
            n=graph[link[0]]
            need(n['class_type']==typ,'参考素材链路异常，预期 '+typ)
            link=n['inputs'].get(port)
        need(isinstance(link,list) and len(link)==2 and link[1]==0 and link[0] in graph and
             graph[link[0]]['class_type']==expect,'参考图片和动作视频不能互换。')
    animate=kind=='05'
    op=node('WanAnimate2ToVideo' if animate else 'WanVaceToVideo')
    resize=[('ResizeImageMaskNode','input')] if animate else []
    source(op.get('reference_image'),'LoadImage',resize)
    source(op.get('pose_video' if animate else 'control_video'),'LoadVideo',
           resize+[('GetVideoComponents','video')])
    image=node('LoadImage')['image']
    video=node('LoadVideo')['file']
    m=re.fullmatch(r'(pm_[0-9a-f]{9})_(\d{3})\.png',image)
    need(m and type(number)==int and 1<=number<=120 and int(m[2])==number,'图片与任务序号不符。')
    need(video==m[1]+('_drive.mp4' if animate else '_edges.mp4'),'动作视频与图片批次或路线不符。')
    need(op.get('length')==(81 if animate else 53) and node('CreateVideo').get('fps')==(24 if animate else 16),
         '动作片和输出时长不符。')
    need(node('SaveVideo')['filename_prefix']=='PhotoMotion/'+image[:-4]+'_'+kind,'成片与任务名不一致。')
    return image,video

def pair_manifest(root):
    """Neutral inputs for adapters. Returns a snapshot of the local files, no network calls."""
    items=read(root/'batch.json')
    need(isinstance(items,list) and 2<=len(items)<=240 and len(items)%2==0,'动作包的任务数量无效。')
    n=len(items)//2
    need(all(isinstance(r,dict) and type(r.get('photo'))==int and isinstance(r.get('type'),str) for r in items),
         '动作包列表格式无效。')
    need({(r['photo'],r['type']) for r in items}=={(j,k) for j in range(1,n+1) for k in ('05','06')},'每张图都要有两条不同的路线。')
    files={}; jobs=[]; prefix=None
    for r in items:
        k,j=r['type'],r['photo']
        api=f'{k}_{j:03d}.json'
        need(r.get('file')==api,'任务文件与序号不符。')
        graph=read(root/'api'/api)
        still,clip=validate_pair(graph,k,j)
        if prefix is None:prefix=still[:-8]
        need(still[:-8]==prefix,'动作包中混入了其他批次的图片。')
        for rel in ('input/'+still,'input/'+clip,'api/'+api,'workflow/'+api):
            path=root/rel
            if rel in files:continue
            need(path.is_file() and path.resolve().is_relative_to(root.resolve()) and path.stat().st_size>0,
                 '素材缺失或为空 '+rel)
            files[rel]=hashlib.sha256(path.read_bytes()).hexdigest()
        jobs.append(dict(photo=j,route=k,reference_image='input/'+still,reference_video='input/'+clip,
                         video_kind='rgb' if k=='05' else 'edges',frames=81 if k=='05' else 53,
                         fps=24 if k=='05' else 16,api='api/'+api,workflow='workflow/'+api))
    return dict(version=1,mode='prepare_only',jobs=jobs,sha256=files)

def graphs(root,kind):
    manifest=root/'motion_inputs.json'
    if manifest.exists():
        need(read(manifest)==pair_manifest(root),'配对清单或素材已变化。请重新导出动作包。')
    items=[i for i in read(root/'batch.json') if i['type']==kind]
    need(items,'清单无此流程。')
    for i in items:
        name=i['file']
        need(re.fullmatch(kind+r'_\d{3}\.json',name),'任务文件名无效。')
        graph=read(root/'api'/name)
        have=[];need(isinstance(graph,dict),'API 数据格式无效。')
        for key,n in graph.items():
            t=n['class_type'];p=n['inputs']
            need(t in ALLOWED,'含非预期节点 '+str(t))
            have.append(t)
            for v in p.values():
                if isinstance(v,list):need(len(v)==2 and v[0] in graph and isinstance(v[1],int) and v[1]>=0,'连线无效。')
            if t in ('LoadImage','LoadVideo'):
                file=p['image' if t=='LoadImage' else 'file']
                need(re.fullmatch(r'pm_[0-9a-f]{9}_(?:\d{3}\.png|(?:drive|edges)\.mp4)',file),'输入文件名无效。')
                need((root/'input'/file).is_file(),'找不到输入文件 '+file)
            if t=='SaveVideo':need(re.fullmatch('PhotoMotion/pm_[0-9a-f]{9}_[0-9]{3}_0[56]',p['filename_prefix']),'输出名无效。')
        need(all(have.count(x)==1 for x in ('LoadImage','LoadVideo','SaveVideo','WanAnimate2ToVideo' if kind=='05' else 'WanVaceToVideo')),'流程缺少输入、主模型或输出。')
        validate_pair(graph,kind,i.get('photo'))
        yield name,graph
def call(port,url,data=None):
    conn=http.client.HTTPConnection('127.0.0.1',port,timeout=60)
    try:
        b=json.dumps(data,ensure_ascii=False).encode('utf8') if data is not None else None
        conn.request('POST' if b else 'GET',url,body=b,headers={'Content-Type':'application/json'})
        r=conn.getresponse()
        raw=r.read(20_000_000)
        need(r.status==200,'ComfyUI 未接受请求。请检查版本、模型名、input 文件和运行窗口。HTTP '+str(r.status))
        return json.loads(raw)
    finally:conn.close()
def check_server(port,graph):
    cache={}
    for node in graph.values():
        name=node['class_type']
        if name not in cache:
            info=call(port,'/object_info/'+name)
            need(name in info,'本机 ComfyUI 缺少 '+name+'，请先更新或换用另一流程。')
            cache[name]=info[name]['input']
        required=cache[name].get('required',{})
        if name=='SaveVideo':
            spec=required.get('format',[])
            if spec and isinstance(spec[0],str) and 'DYNAMICCOMBO' in spec[0].upper():
                d=node['inputs']
                d['format.codec']=d.pop('codec','h264')
                d['format.codec.encoding']='auto'
        missing=set(required)-node['inputs'].keys()
        need(not missing,f'{name} 需要当前版本的新参数 {sorted(missing)}。请先用画布文件检查。')
        for k in ('unet_name','clip_name','vae_name','file','image','format','codec'):
            if k not in required or k not in node['inputs']:continue
            val=node['inputs'][k]; spec=required[k]
            if type(val)!=str:continue
            opts=spec[0] if isinstance(spec[0],list) else (spec[1].get('options') if len(spec)>1 and isinstance(spec[1],dict) else None)
            if isinstance(opts,list) and opts and isinstance(opts[0],str):
                need(val in opts,f'{name} 中找不到 {val}，请检查模型与 input 文件夹或节点版本。')
def main():
    p=argparse.ArgumentParser(description='只连接同一台电脑的 ComfyUI。默认离线检查。')
    p.add_argument('route',choices=['05','06'])
    p.add_argument('--port',type=int,default=8188)
    p.add_argument('--check',action='store_true',help='读取本机节点，检查输入和模型，不生成')
    p.add_argument('--run',action='store_true',help='实际投递到本机。默认仅一项')
    p.add_argument('--all',action='store_true',help='逐项提交本批同路线全部照片，跳过已有回执')
    a=p.parse_args()
    need(0<a.port<65536,'端口无效。')
    jobs=list(graphs(BASE,a.route))
    print(f'流程 {a.route} 已校验 {len(jobs)} 张佩戴图。')
    if not (a.check or a.run):
        print('离线校验结束。没有连接或提交。');return
    for name,graph in jobs if a.all else jobs[:1]:check_server(a.port,graph)
    print('本地服务的节点与已列出的参数通过检查。')
    if not a.run: return
    ledger=BASE/'receipts';ledger.mkdir(exist_ok=True)
    for name,graph in jobs if a.all else jobs[:1]:
        code=hashlib.sha256(json.dumps(graph,sort_keys=True).encode()).hexdigest()[:14]
        rec=ledger/(name[:-5]+'_'+code+'.json')
        if rec.exists():
            prev=read(rec)
            need(prev.get('state')=='done','已有未完成回执，请核查 ComfyUI 的队列及历史，避免重复运行。'+rec.name)
            print('跳过已完成',name);continue
        with rec.open('x',encoding='utf8') as f:json.dump({'state':'sending'},f)
        resp=call(a.port,'/prompt',{'prompt':graph})
        key=resp.get('prompt_id')
        need(isinstance(key,str) and re.fullmatch('[a-zA-Z0-9_-]{1,100}',key),'未收到有效任务编号，请在 ComfyUI 核对。')
        rec.write_text(json.dumps({'id':key,'state':'queued'}),'utf8')
        print('已提交',name,key,flush=True)
        until=time.monotonic()+4*3600
        while True:
            data=call(a.port,'/history/'+key).get(key)
            if data:
                s=data.get('status',{})
                need(s.get('completed') and s.get('status_str')=='success' and data.get('outputs'),'未完成，请到本机 ComfyUI 查看。')
                rec.write_text(json.dumps({'id':key,'state':'done'}),'utf8')
                print('完成',name,flush=True)
                break
            need(time.monotonic()<until,'监看已超时，已入队项目可能还在运行，请核对回执。')
            time.sleep(3)
if __name__=='__main__':
    try:main()
    except (ValueError,OSError,KeyError,TypeError,http.client.HTTPException) as e:
        raise SystemExit('停止处理。'+str(e)) from None
