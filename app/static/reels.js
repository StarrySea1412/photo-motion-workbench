'use strict';
// The six-second editor only calls the local image cache and video editor.
const shotImage=/\.(?:jpe?g|png|webp|heic|heif|avif|tiff?|bmp)$/i;
const shotMovie=/\.(?:mp4|mov|m4v)$/i;
const shotAccept='.jpg,.jpeg,.png,.webp,.heic,.heif,.avif,.tiff,.tif,.bmp';
const videoAccept=',.mp4,.mov,.m4v';
function fileIssue(file,mayMove){
 if(!file||!file.size)return '文件为空';
 const isMovie=shotMovie.test(file.name);
 if(isMovie&&!mayMove)return '第二、三镜需要静态照片';
 if(!isMovie&&!shotImage.test(file.name))return '暂不支持该格式';
 if(file.size>(isMovie?160:55)*1024*1024)return isMovie?'视频超过 160 MB':'照片超过 55 MB';
 return '';
}
function groupReels(files){
 const entries=new Map(),errors=[];
 const roles={'穿搭':'cover','穿搭封面':'cover','局部穿搭':'cover','近景':'detail','手部近景':'detail','单品':'still','单品静物':'still','动作':'motion'};
 for(const file of files){
   // Support 01_001_名称_局部穿搭.png from studio, and the three numbered local examples.
   const raw=file.name.trim().replace(/^\d{2,3}_(?=\d{3}_)/,'');
   const original=raw.replace(/_01_穿搭封面(\.[^.]+)$/,'_穿搭封面$1')
                     .replace(/_02_手部近景(\.[^.]+)$/,'_手部近景$1')
                     .replace(/_03_单品静物(\.[^.]+)$/,'_单品静物$1');
   const m=original.match(/^(.+)_(穿搭|穿搭封面|局部穿搭|近景|手部近景|单品|单品静物|动作)(\.[^.]+)$/);
   if(!m||!m[1].trim()){errors.push(file.name+' · 未识别镜头名称');continue}
   const name=m[1].trim(),role=roles[m[2]];
   if(!entries.has(name))entries.set(name,{name});
   const p=entries.get(name),problem=fileIssue(file,role==='motion');
   if(problem||(role==='motion'&&!shotMovie.test(file.name))){
     errors.push(file.name+' · '+(problem||'动作需要短片'));p.bad=true;continue;
   }
   if(p[role]){p.bad=true;errors.push(name+' · '+m[2]+'重复，请分开导出');continue}
   p[role]=file;
 }
 const rows=[];
 for(const p of entries.values()){
   if(p.bad)continue;
   const missing=[!p.cover&&!p.motion&&'穿搭或动作',!p.detail&&'近景',!p.still&&'单品'].filter(Boolean);
   if(missing.length){errors.push(p.name+' · 缺少'+missing.join('、'));continue}
   rows.push(p);
 }
 return {rows,errors};
}
function reelSheet(rows,errors){
 const sheet=[['款名','第一镜','第二镜','第三镜','状态','导出目录下的文件','剪辑点（秒）','备注']];
 for(const r of rows){
   const q=r.result;
   sheet.push([r.name,r.motion?.name||r.cover?.name||'示例',r.detail?.name||'示例近景',r.still?.name||'示例单品',
     q?'已完成':r.error?'失败':r.state||'待处理',q?q.id+'/'+q.files[0]:'',q?.cuts.join(' / '),
     r.error||q?.warnings.join(' ')||'']);
 }
 return sheet.concat(errors.map(e=>['','','','','跳过','','',e]));
}

const reelState={rows:[],errors:[],manual:{},music:true,gif:false,mark:true,mode:layeredEnabled?'wrist':'push',start:0,stop:false,refresh(){}};
function takeStudioBatch(job){
 if(reelBusy)return msg('请等正在剪辑的这批完成。',true);
 const ready=groupReels(job.files.map(name=>({name,job:job.id,size:1})));
 if(!ready.rows.length)return msg('暂时没有完整的三镜头组图，请在「批量剪成 6 秒」里补齐。',true);
 Object.assign(reelState,{...ready,manual:{},start:0,mark:true,archive:null});
 openReels();
}
function reelSummary(){
 const s=reelState,done=s.rows.filter(r=>r.result).length;
 return '共 '+s.rows.length+' 款，完成 '+done+' 款，失败 '+s.rows.filter(r=>r.error).length+' 款。';
}
function watchReel(p){
 const r=p.result,content=dialog(p.name+' · 6 秒成片','watch-reel');
 const v=el('video','reelPreview');
 v.src=src(r.id,r.files[0]);v.controls=v.playsInline=v.loop=v.muted=true;
 const actions=el('div','buttonRow');
 actions.append(btn('返回清单',()=>{v.pause();openReels()},'link'),btn('打开目录',()=>folder(r.id),'quiet'));
 for(const name of r.files)actions.append(link('保存 '+name.split('.').pop().toUpperCase(),src(r.id,name),name));
 content.append(actions,v,el('div','help','在第 '+r.cuts.map(n=>+n.toFixed(2)).join(' 秒和第 ')+' 秒切换镜头。'+(r.music?'打开声音试听配乐。':'无声 MP4。')+r.warnings.join(' ')));
 v.play().catch(()=>{});
}
async function exportReels(){
 const s=reelState;
 if(isJoining()||active||dtBusy||kitWorking)return msg('请等当前任务完成再启动。',true);
 if(!s.rows.some(r=>!r.result&&!r.error))return;
 if(s.rows.some(p=>p.motion||p.demo==='motion')&&(!Number.isFinite(s.start)||s.start<0||s.start>11))return msg('动作起点需在 0 至 11 秒内。',true);
 reelBusy=true;s.stop=false;s.archive=null;nextState();s.refresh();
 try{
   for(const p of s.rows){
     if(s.stop)break;
     if(p.error||p.result)continue;
     try{
       const variant=p.motion||p.demo==='motion'?'motion':'photos';
       const meta={task:'reel',pairLabel:p.name,variant,music:s.music,gif:s.gif,mode:s.mode,mark:s.mark,
         start:variant==='motion'?s.start:0,sample:!!p.demo};
       if(!p.demo){
         p.state='整理本机素材…';s.refresh();
         meta.photos={};
         for(const role of (p.motion?['detail','still']:['cover','detail','still'])){
           const photo=p[role];
           const imported=photo.job?await api('import-result',{job:photo.job,name:photo.name}):await api('upload',{},photo);
           meta.photos[role]=imported.id;
         }
         if(p.motion)meta.ext=p.motion.name.slice(p.motion.name.lastIndexOf('.')).toLowerCase();
       }
       p.state='正在本机剪辑…';s.refresh();
       p.result=await localVideoTask(meta,p.motion);
     }catch(e){p.error=e.message||'未能完成剪辑。'}
     finally{p.state='';s.refresh()}
   }
 }finally{
   reelBusy=false;nextState();s.refresh();
   const done=s.rows.filter(q=>q.result);
   if(openType==='reels'&&s.rows.length===1&&done.length===1)watchReel(done[0]);
   else msg(reelSummary()+'可从「批量剪成 6 秒」查看。');
 }
}
function pickForReel(host,accept,many,chosen){
 const input=el('input');input.type='file';input.accept=accept;input.hidden=true;input.multiple=many;
 input.onchange=()=>{
   if(input.files.length&&!reelBusy)chosen(Array.from(input.files));
   input.value='';
 };
 host.append(input);
 return ()=>input.click();
}
async function packReels(){
 const s=reelState,ids=s.rows.filter(r=>r.result).map(r=>r.result.id);
 if(ids.length===0||isJoining())return;
 reelBusy=true;s.packing=true;s.refresh();nextState();
 try{
   s.archive=await api('reel-archive',{ids});
   msg('已打包 '+s.archive.count+' 款，文件保存在「导出」中。');
 }catch(e){fail(e)}
 finally{s.packing=false;reelBusy=false;s.refresh();nextState()}
}
function openReels(){
 const s=reelState,d=dialog('批量剪成 6 秒 · 仅在本机处理','reels');
 $('actionFilm').pause();
 const head=el('p','help','第一镜用穿搭照或短片，随后切到手部近景和单品。成片为 3:4 竖屏 MP4，无需画境。');
 const bar=el('div','reelSwitch'),slots=el('div','reelPick');
 const form=el('div','reelOptions'),settings=el('div','reelSettings'),modeRow=el('div','reelSettings');
 const preview=el('p','reelCuts','第 1 镜约 3 秒　·　第 2 镜约 1.5 秒　·　第 3 镜约 1.5 秒');
 const deck=el('details'),rule=el('summary','','多款文件如何命名');
 deck.append(rule,el('p','help','每款用同样的前缀。示例为 橙花_穿搭.jpg、橙花_近景.jpg、橙花_单品.jpg。也可用 橙花_动作.mp4 替换穿搭照。两者都有时优先采用动作视频。工坊生成的局部穿搭、手部近景与单品静物可直接选入。'),
   el('p','help','第一镜视频支持 MP4、MOV、M4V，规格同选帧续拍。起点后保留 1 至 3 秒，原声静音。其余时间均分给两张图。照片建议主体靠近中央。处理时请保持网页打开。'));
 const notes=el('div','callout'),status=el('p','help'),actions=el('div','buttonRow'),list=el('div','joinRows');
 status.setAttribute('role','status');
 const start=btn('开始本机剪辑',exportReels,'primary');
 const stop=btn('做完这款后暂停',()=>{s.stop=true;draw()},'quiet');
 const report=btn('保存清单 CSV',()=>saveCSV(reelSheet(s.rows,s.errors),'六秒剪辑清单.csv'),'link');
 const pack=btn('打包已完成的款式',packReels,'quiet'),saved=el('div','buttonRow');
 actions.append(start,stop,pack,report,btn('导出目录',()=>folder('out'),'link'));
 function reset(rows,errors=[]){s.rows=rows;s.errors=errors;s.manual={};s.start=0;s.archive=null;offset.value='0';draw()}
 const batch=btn('按名称导入多款',pickForReel(d,shotAccept+videoAccept,true,files=>{
    const parsed=groupReels(files);reset(parsed.rows,parsed.errors);
 }));
 function demo(v){
    reset([{name:'橙花戒指',demo:v}]);
 }
 bar.append(batch,btn('载入三图示例',()=>demo('photos'),'quiet'),btn('载入动作示例',()=>demo('motion'),'quiet'));
 const slotNodes=[];
 for(const [idx,title] of ['穿搭或动作','手部近景','单品静物'].entries()){
   const button=btn((idx+1)+'　'+title,pickForReel(d,shotAccept+(idx?'':videoAccept),false,files=>{
     const f=files[0],issue=fileIssue(f,idx===0);
     if(issue)return msg(issue,true);
     s.manual[idx]=f;
     s.rows=[];s.errors=[];s.archive=null;
     if(Object.keys(s.manual).length===3){
       const [first,detail,still]=[0,1,2].map(i=>s.manual[i]);
       const name=first.name.replace(/\.[^.]+$/,'').replace(/_(?:穿搭封面|局部穿搭|穿搭|动作)$/,'')||'商品';
       s.rows=[{name,detail,still,[shotMovie.test(first.name)?'motion':'cover']:first}];
     }
     if(!idx){s.start=0;offset.value='0'}
     draw();
   }),'drop compact');
   const caption=el('small','','单独选择');slotNodes.push(caption);button.append(caption);slots.append(button);
 }
 function option(name,text){
   const label=el('label'),cb=el('input');
   cb.type='checkbox';cb.checked=s[name];cb.onchange=()=>{s[name]=cb.checked};
   label.append(cb,document.createTextNode(text));settings.append(label);
   return cb;
 }
 option('music','原创配乐');option('gif','另存 GIF');const mark=option('mark','照片镜头加 AI 生成标识');
 const lead=el('select');lead.setAttribute('aria-label','穿搭照动作');
 if(layeredEnabled)lead.append(new Option('穿搭照 · 手持微摆','wrist'));
 lead.append(new Option('穿搭照 · 整图轻推','push'));
 lead.value=s.mode;lead.onchange=()=>{s.mode=lead.value};
 const from=el('label','','动作起点（秒）'),offset=el('input');
 offset.type='number';offset.min='0';offset.max='11';offset.step='.01';offset.value=String(s.start);
 offset.oninput=()=>{s.start=offset.valueAsNumber};from.append(offset);
 modeRow.append(lead,from);
 form.append(modeRow,settings);
 d.append(head,bar,slots,deck,form,preview,notes,status,actions,saved,list);
 function draw(){
   if(openType!=='reels'||!d.contains(list))return;
   const remaining=s.rows.filter(p=>!p.result&&!p.error);
   const sample=s.rows.some(p=>p.demo),anyVideo=s.rows.some(p=>p.motion||p.demo==='motion');
   from.hidden=!anyVideo;
   lead.hidden=anyVideo&&!s.rows.some(p=>!p.motion&&p.demo!=='motion');
   for(const e of [...bar.children,...slots.children,...form.querySelectorAll('input,select')])e.disabled=reelBusy;
   mark.checked=sample||s.mark;mark.disabled=sample||reelBusy;
   slotNodes.forEach((n,i)=>{n.textContent=s.manual[i]?.name||'单独选择';n.title=n.textContent});
   start.hidden=reelBusy||!remaining.length;start.textContent='开始本机剪辑 '+remaining.length+' 款';
   stop.hidden=!reelBusy||s.packing;stop.disabled=s.stop;stop.textContent=s.stop?'正在完成当前款…':'做完这款后暂停';
   const completed=s.rows.filter(p=>p.result).length;
   pack.hidden=!completed||!!s.archive||(reelBusy&&!s.packing);pack.disabled=!!s.packing;
   pack.textContent=s.packing?'正在本机打包…':'打包已完成的 '+completed+' 款';
   const z=s.archive;saved.hidden=!z;saved.replaceChildren();
   if(z)saved.append(link('保存 '+z.count+' 款成片和清单 ZIP',src(z.id,z.files[0]),z.files[0]),btn('打开合集目录',()=>folder(z.id),'link'));
   report.hidden=!s.rows.length&&!s.errors.length;
   notes.hidden=!s.errors.length;notes.textContent=s.errors.slice(0,6).join('\n')+(s.errors.length>6?'\n其余见清单。':'');
   status.textContent=s.rows.length?reelSummary():'选入单款的三个镜头，或点「按名称导入多款」。';
   list.replaceChildren();
   for(const p of s.rows){
     const block=el('div'),q=p.result;
     block.append(el('b','',p.name+' · '+(p.motion||p.demo==='motion'?'动作加两图':'三张静图')));
     const names=p.demo?'内置样片 · 保留 AI 标识':[(p.motion||p.cover).name,p.detail.name,p.still.name].join('　/　');
     block.append(el('small','reelNames',names+(p.motion&&p.cover?'（第一镜已优先使用动作视频）':'')));
     if(q){
       const line=el('div','buttonRow');line.append(btn('播放成片',()=>watchReel(p),'quiet'));
       for(const name of q.files)line.append(link('保存 '+name.split('.').pop().toUpperCase(),src(q.id,name),name));
       block.append(line);if(q.warnings.length)block.append(el('small','',q.warnings.join(' ')));
     }else{
       block.append(el('small','',p.error||p.state||'待处理'));
       if(p.error&&!reelBusy)block.append(btn('重新加入',()=>{p.error='';draw()},'link'));
     }
     list.append(block);
   }
 }
 s.refresh=draw;draw();
}
$('makeReels').onclick=$('shootReels').onclick=openReels;
const reelLink=new URL(location.href);
if(reelLink.searchParams.get('make')==='1'){
 reelLink.searchParams.delete('make');history.replaceState(null,'',reelLink);
 openReels();
}
