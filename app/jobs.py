"""Serial batch queue. A failed picture never blocks local rendering of the next one."""
from __future__ import annotations
import dataclasses, json, os, shutil, subprocess, threading, time, traceback, uuid
from pathlib import Path
from assets import Library, guard, pick, text, edit, options, csv_file, json_file, MAX_BATCH, clean
from campaign import image_plan, video_plan
from engine import ROOT, MODES, Scene, encode, gif, Cancelled

BRIDGE=ROOT/'app'/'studio.mjs'

def bridge(payload):
    node=shutil.which('node')
    if not node:raise ValueError('未找到 Node.js。请在已装画境和 Node.js 的电脑上连接，离线微动可继续使用。')
    try:
        run=subprocess.run([node,str(BRIDGE)],input=json.dumps(payload).encode('utf8'),capture_output=True,
                timeout=65 if payload['action'] in ('check','line-catalog') else 1200,
                creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        status=json.loads(run.stdout.decode('utf-8').strip().splitlines()[-1])
    except Exception as e:
        raise ValueError('无法取得画境响应。请检查 Node.js、画境实例及任务记录。不会自动重发。') from e
    if not status.get('ok'):raise ValueError(status.get('message','画境连接失败。'))
    return status

def err_text(e):
    if isinstance(e,(ValueError,RuntimeError)) and len(str(e))<155:return str(e)
    if isinstance(e,OSError):return '本机文件读写失败，请检查可用空间、文件占用和目录权限。'
    return '处理失败，请检查原图、文件夹权限或降低分辨率后重试。'

def serialize(entry):
    return json.loads(json.dumps(entry,ensure_ascii=False))

class Runner:
    def __init__(self,lib):
        self.lib=lib
        self.lock=threading.RLock()
        self.plans={}
        self.jobs={}
        self.active=None
        self.stop=threading.Event()
    def idle(self):
        guard(not self.active and not getattr(self,'line_busy',lambda:False)(),'已有任务在执行，请等它完成。')
    def plan(self,params):
        kind=pick(params.get('kind'),['image','video'])
        with self.lock:
            self.idle()
            folder=self.lib.new('组图计划' if kind=='image' else '视频计划')
            try:
                result=(image_plan if kind=='image' else video_plan)(self.lib,params,folder)
                result['id']=folder.name
                json_file(folder/'计划.json',result)
                self.plans[folder.name]=result
                return serialize(result)
            except Exception:
                if not any(folder.iterdir()):folder.rmdir()
                raise
    def get_plan(self,pid):
        guard(pid in self.plans,'请重新创建本机计划。')
        return self.plans[pid]
    def submit(self,data,sync=False):
        with self.lock:
            self.idle()
            cloud='plan' in data
            if cloud:
                plan=self.get_plan(data['plan'])
                kind=plan['kind']
                guard(data.get('confirm')==('SEND_'+kind.upper()),'必须先预览计划并确认提交。')
                selected=data.get('selected',[])
                guard(isinstance(selected,list) and 1<=len(selected)<=12,'每次确认 1 至 12 项，剩余可另选。')
                guard(all(type(i)==int and 0<=i<len(plan['tasks']) for i in selected),'选择的镜头无效。')
                selected=list(dict.fromkeys(selected))
                guard(len(selected)==data.get('count'),'确认数量不一致。')
                tasks=[plan['tasks'][i] for i in selected]
                label='画境组图' if kind=='image' else '智谱视频'
                count=len(tasks)
            else:
                kind='local'
                settings,modes=options(data)
                seen=set(); photos=[]
                for info in data.get('photos',[]):
                    key=info.get('id')
                    self.lib.path(key)
                    if key in seen:continue
                    seen.add(key)
                    photos.append((key,edit(info)))
                guard(1<=len(photos)<=MAX_BATCH,'请导入 1 至 120 张照片。')
                count=len(photos)*len(modes)
                label='本机微动'
            folder=self.lib.new(label)
            job=dict(id=folder.name,kind=kind,state='running',total=count,done=0,progress=0,
                status='准备中',files=[],errors=[],rows=[],start=time.time(),elapsed=0)
            self.jobs[folder.name]=job
            if cloud:
                json_file(folder/'任务.json',dict(kind=kind,plan=plan['id'],tasks=tasks))
                fn=self._studio
                args=(folder,job,kind,plan['id'],tasks)
            else:
                caption=text(data.get('caption'),80)
                guard(len(caption.splitlines())<=3 and all(len(x)<=28 for x in caption.splitlines()),'固定文案最多三行，每行不超过 28 字。')
                mark=data.get('mark') is True
                js=dict(kind=kind,settings=dataclasses.asdict(settings),modes=modes,photos=photos,caption=caption,gif=bool(data.get('gif')),mark=mark)
                json_file(folder/'参数.json',js)
                fn=self._render
                args=(folder,job,settings,modes,photos,caption,bool(data.get('gif')),mark)
            self.stop.clear()
            self.active=folder.name
            copy=serialize(job)
        if sync:
            self._run(fn,args)
            return self.get(job['id'])
        self.thread=threading.Thread(target=self._run,args=(fn,args),name='render',daemon=False)
        self.thread.start()
        return copy
    def request_stop(self,key):
        with self.lock:
            guard(key==self.active,'此任务已结束。')
            self.stop.set()
            self.jobs[key]['status']='正在停止。已提交至画境的单项会继续处理。'
    def _run(self,fn,args):
        folder,job=args[:2]
        try:
            fn(*args)
        except Cancelled:pass
        except Exception as e:
            with self.lock:job['errors'].append(err_text(e))
        finally:
            with self.lock:
                job['elapsed']=round(time.time()-job['start'],2)
                done=job['done']==job['total']
                if self.stop.is_set() and not done:job.update(state='cancelled',status='已停止，完成的文件仍在导出目录')
                elif job['errors'] or not done:job.update(state='warning',status='部分项目需检查' if job['rows'] else '未生成，请查看提示')
                else:job.update(state='done',status='已完成',progress=1)
                try:self._save(folder,job)
                except OSError:job.update(state='warning',status='文件清单保存失败，请检查文件夹权限。')
                self.active=None
    def _save(self,folder,job):
        csv_file(folder/'结果清单.csv',[['输入','请求动作或模型','实际处理','输出','提示','秒数'],*job['rows']])
        json_file(folder/'进度.json',job)
    def get(self,key):
        with self.lock:
            guard(key in self.jobs,'尚无此任务，请查看导出文件夹。')
            return serialize(self.jobs[key])
    def recent(self):
        with self.lock:
            return [{'id':j['id'],'state':j['state'],'kind':j['kind']} for j in list(self.jobs.values())[-12:][::-1]]
    def media(self,key,name):
        with self.lock:
            source=self.plans.get(key) or self.jobs.get(key)
            guard(source and name and (name in source['files'] or (key in self.jobs and name=='结果清单.csv')),'文件未找到。')
            f=(self.lib.out/key/name).resolve()
            guard(f.is_file() and f.parent==self.lib.out/key,'文件未找到。')
            return f
    def _render(self,d,j,base,modes,photos,caption,asgif,mark=False):
        overlay=None
        if mark:
            from ring_edit import lighting
            def overlay(index,frame):
                h,w=frame.shape[:2]
                lighting.put(frame,lighting.ai,h-100,w-217)
        for i,(key,(level,strokes,focus)) in enumerate(photos,1):
            if self.stop.is_set():raise Cancelled
            title=self.lib.title(key)
            prefix=f'{i:03d}_'+title
            try:
                with self.lock:j.update(status=title+' · 分析画面')
                im=self.lib.read(key)
                opt=dataclasses.replace(base,focus=focus)
                note=''
                if any(x!='push' for x in modes):
                    try:
                        depth,mask,n=self.lib.layers(key,im,level,strokes)
                        scene=Scene(im,opt,True,depth,mask)
                        note=scene.reason
                    except Exception:
                        note='本图无法可靠分层，已改用整图轻推。可检查深度模型或换一张照片。'
                        scene=Scene(im,opt,False)
                else:scene=Scene(im,opt,False)
                if max(im[::5,::5].std(axis=(0,1)))<2:
                    note='原图接近纯色，画面可能看不出运动。已改为整图轻推，请检查原图。'
            except Exception as e:
                with self.lock:
                    j['errors'].append(title+' · '+err_text(e))
                    j['done']+=len(modes)
                    j['progress']=j['done']/j['total']
                    j['rows'].append([title,'','失败','',err_text(e),0])
                continue
            saved={}
            for m in modes:
                if self.stop.is_set():raise Cancelled
                t0=time.perf_counter()
                use='push' if note else m
                remark=note if m!='push' or '纯色' in note else ''
                fn=prefix+'_'+MODES[use]+'.mp4'
                def notify(fr,total):
                    if self.stop.is_set():raise Cancelled
                    with self.lock:j['progress']=(j['done']+.94*fr/total)/j['total']
                try:
                    if use not in saved:
                        with self.lock:j.update(status=title+' · '+MODES[use])
                        encode(scene,use,d/fn,progress=notify,caption=caption or None,callback=overlay)
                        saved[use]=fn
                        with self.lock:j['files'].append(fn)
                        if asgif:
                            with self.lock:j.update(status=title+' · 导出 GIF')
                            g=(d/fn).with_suffix('.gif')
                            try:
                                gif(d/fn,g)
                                with self.lock:j['files'].append(g.name)
                            except Exception:
                                with self.lock:j['errors'].append(title+' · GIF 导出失败，MP4 已保存。')
                    else:remark+=' 复用同一轻推成片。'
                    with self.lock:j['rows'].append([title,MODES[m],MODES[use],fn,remark,round(time.perf_counter()-t0,2)])
                except Cancelled:raise
                except Exception as e:
                    with self.lock:
                        j['errors'].append(title+' · '+err_text(e))
                        j['rows'].append([title,MODES[m],'失败','',err_text(e),0])
                with self.lock:
                    j['done']+=1
                    j['progress']=j['done']/j['total']
                    self._save(d,j)
            del scene,im
    def _studio(self,d,j,kind,plan,tasks):
        for i,task in enumerate(tasks,1):
            if self.stop.is_set():raise Cancelled
            t=time.perf_counter()
            with self.lock:j.update(status='画境处理中 · '+task['name'])
            path=self.media(plan,task['reference']) if task['reference'] else ''
            dest=d/(f'{i:02d}_'+clean(task['name']))
            result=bridge(dict(kind=kind,action='generate',consent=True,prompt=task['prompt'],reference=str(path),
                          destination=str(dest),ledger=str(self.lib.ledger)))
            f=Path(str(dest)+result['ext'])
            guard(f.parent==d and f.is_file() and f.stat().st_size>100,'画境导出文件缺失。')
            with self.lock:
                j['files'].append(f.name)
                j['rows'].append([task['name'],'image-2.6' if kind=='image' else 'cogvideox-flash',
                      '复用已有任务' if result['reused'] else '画境生成',f.name,'请人工核对手指、数量和文字',round(time.perf_counter()-t,2)])
                j['done']+=1
                j['progress']=j['done']/j['total']
                self._save(d,j)
