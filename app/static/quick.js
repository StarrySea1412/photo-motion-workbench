'use strict';
// The quick editor never creates an image/video plan, requests credentials or uses a remote URL.
(() => {
const quickName=f=>f.name.replace(/\.[^.]+$/,'').replace(/_(?:0[123]_)?(?:穿搭封面|局部穿搭|穿搭|手部近景|近景|单品静物|单品|动作)$/,'').trim()||'商品';
const movieItem=f=>shotMovie.test(f.name);
const stillItem=f=>!movieItem(f);
const isGenerated=f=>!!f?.photo?.sampleAsset||/^\d{2,3}_\d{3}_.+_(局部穿搭|手部近景|单品静物)\./i.test(f?.name||'');
const marksFor=row=>['cover','detail','still'].filter(k=>!(k==='cover'&&row.motion)&&isGenerated(row[k]));
function quickPlan(list,choice=''){
 const videos=list.filter(movieItem),count=list.length;
 const named=groupReels(list);
 const assigned=new Set(named.rows.flatMap(r=>[r.motion,r.cover,r.detail,r.still]).filter(Boolean));
 const names=new Set(list.filter(f=>/_(穿搭|穿搭封面|局部穿搭|近景|手部近景|单品|单品静物|动作)\.[^.]+$/.test(f.name)).map(quickName));
 const partial=named.rows.length>0&&assigned.size!==count;
 const conflict=names.size>1;
 const types=[];
 if(named.rows.length)types.push('named');
 if(!videos.length&&count)types.push('single');
 const groups=[];
 let reason='';
 if(count>=3&&count%3===0){
   for(let i=0;i<count;i+=3){
     const files=list.slice(i,i+3),motions=files.filter(movieItem),images=files.filter(stillItem);
     if(motions.length>1){reason='每组只放一段视频。请把视频分到不同组，或移除多余的视频。';break}
     groups.push(motions.length?{name:quickName(motions[0]),motion:motions[0],detail:images[0],still:images[1]}:
        {name:quickName(images[0]),cover:images[0],detail:images[1],still:images[2]});
   }
   if(!reason&&(!named.rows.length||partial||count===3))types.push('ordered');
 }else if(videos.length){
   if(videos.length===1&&count<3)reason='再加 '+(3-count)+' 张照片，就能把这段视频剪成 6 秒短片。';
   else reason='每组需要一段视频加两张照片，或三张照片。请补齐或移除多余素材。';
 }
 if(!types.includes(choice)){
   if(named.rows.length)choice='named';
   else if(types.includes('ordered')&&((count===3&&!conflict)||videos.length))choice='ordered';
   else choice=types[0]||'';
 }
 let rows=[],notice='';
 if(choice==='named'){
   rows=named.rows;
   if(partial)notice='有 '+(count-assigned.size)+' 个素材未配成一组，本次只制作完整组。';
   if(rows.some(r=>r.motion&&r.cover))notice+=(notice?'\n':'')+'同款有视频和穿搭照时，第一镜使用视频。';
 }else if(choice==='single')rows=list.map(photo=>({name:quickName(photo),photo}));
 else if(choice==='ordered'){
   rows=groups;
   if(conflict||count>3)notice='将按下方顺序每 3 个合一条，请检查各组是否属于同一款。';
 }
 if(!rows.length&&count&&!reason)reason='请检查素材组合。';
 return {types,choice,rows,notice,reason,assigned};
}
const variants={
 single:{url:layeredEnabled?'wrist':'push',poster:'photo',name:'手持身体油',duration:3,brief:layeredEnabled?'手和商品一起轻摆，适合单张手持照。':'镜头缓慢推近并回到原位，保留照片里的手势和文字。'},
 photos:{url:'ring-photos',poster:'ring-cover',name:'橙花戒指',duration:6,brief:'穿搭、手部近景、单品依次出现，保留原来的握姿。'},
 motion:{url:'ring-six',poster:'ring-cover',name:'橙花戒指',duration:6,brief:'举杯来自已有视频，照片只负责后两镜。'}
};
const root=$('quick'),work=$('qWork'),film=$('qFilm'),pick=$('qFiles');
let current='photos',list=[],choice='',rows=[],selected=null;
let demo='',music=true,mark=false,stop=false,activePage='home',issues=[],archive=null;
let beforeSeek=false;
const titleFor=p=>p.photo?'单张微动':p.motion||p.demo==='motion'?'人物动作':'组图短片';
const videoOf=p=>p.motion||p.demo==='motion';
const pictures=p=>p.photo?[p.photo]:[p.motion||p.cover,p.detail,p.still].filter(Boolean);
const outputCount=()=>rows.filter(r=>r.results?.length).length;
const filesLeft=()=>rows.filter(r=>!r.results?.length&&!r.error);
const errTip=e=>e?.message==='Failed to fetch'?'本机工坊已断开，请重新双击「启动微动工坊.cmd」。':(e?.message||'这次没有做好，请重新选择素材。');
const issue=txt=>{$('qIssue').textContent=txt||'';$('qIssue').hidden=!txt};
const hint=txt=>el('p','qInfo',txt);
function smallIcon(label,name,click,cls='qMinor'){
 const n=btn(label,click,cls);n.prepend(el('i','icon'));n.firstChild.innerHTML=icon(name);return n;
}
function state(page){
 activePage=page;
 $('qOriginal').hidden=true;$('qOriginal').setAttribute('aria-pressed','false');
 $('qOriginal').onclick=null;
 $('qPlayer').classList.remove('showingStill');
 root.dataset.phase=page;
 $('qWelcome').hidden=page!=='home';
 work.hidden=page==='home';
 work.replaceChildren();
 issue('');
}
function setBusy(busy,caption=''){
 quickBusy=busy;
 $('qPro').disabled=$('clearCache').disabled=$('quit').disabled=$('qOutput').disabled=busy;
 $('qWelcome').inert=busy;
 work.inert=busy&&activePage!=='making';
 $('qCurtain').hidden=!busy;
 root.setAttribute('aria-busy',String(busy));
 if(busy){film.pause();$('qCenter').hidden=true;$('qPlayer').hidden=true;step(caption)}
}
function step(txt,value=null){
 $('qStep').textContent=txt;
 if(value===null)$('qMeter').removeAttribute('value');else $('qMeter').value=value;
}
function safePlay(){
 if(tab==='quick'&&!quickBusy&&!film.hidden&&!$('panel').open)film.play().catch(()=>playIcon());
}
function playIcon(){
 const paused=film.paused||film.ended,txt=paused?'播放预览':'暂停预览';
 $('qToggle').innerHTML=icon(paused?'play':'pause');
 $('qToggle').setAttribute('aria-label',txt);$('qToggle').title=txt;
 $('qCenter').hidden=film.hidden||!paused||quickBusy||!!film.error;
}
function soundIcon(){
 const off=film.muted||!film.volume,txt=off?'听配乐':'静音';
 const b=$('qSound');b.setAttribute('aria-label',txt);b.title=txt;
 b.innerHTML='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.7"><path d="M3 9v6h4l6 5V4L7 9z '+(off?'M17 10l5 5m0-5-5 5':'M16 9a5 5 0 0 1 0 6M19 6a9 9 0 0 1 0 12')+'"/></svg>';
}
function clockText(s){return Math.floor(s/60)+':'+String(Math.floor(s%60)).padStart(2,'0')}
function playerTime(){
 const max=Number.isFinite(film.duration)?film.duration:(+film.dataset.secs||6);
 const sec=Math.min(max,film.currentTime||0);
 $('qTime').textContent=clockText(sec)+' / '+clockText(Math.round(max));
 const input=$('qSeek');input.max=String(max);if(!beforeSeek)input.value=String(sec);
 input.style.setProperty('--p',100*sec/(max||1)+'%');
 input.setAttribute('aria-valuetext',sec.toFixed(1)+' 秒，共 '+max.toFixed(1)+' 秒');
}
function toggle(){if(film.paused)safePlay();else film.pause()}
$('qToggle').onclick=film.onclick=$('qCenter').onclick=toggle;
$('qSound').onclick=()=>{if(!film.volume)film.volume=.7;film.muted=!film.muted;if(!film.muted)safePlay()};
$('qSeek').onpointerdown=()=>{beforeSeek=!film.paused;film.pause()};
$('qSeek').oninput=()=>{if(Number.isFinite(film.duration))film.currentTime=Number($('qSeek').value)};
$('qSeek').onchange=$('qSeek').onpointerup=$('qSeek').onpointercancel=()=>{if(beforeSeek)safePlay();beforeSeek=false};
$('qFull').onclick=async()=>{
 try{
   if(film.requestFullscreen){film.controls=true;await film.requestFullscreen()}
   else if(film.webkitEnterFullscreen)film.webkitEnterFullscreen();
   else throw Error();
 }catch{film.controls=false;msg('当前窗口不支持全屏，可保存视频后播放。')}
};
document.addEventListener('fullscreenchange',()=>{if(document.fullscreenElement!==film)film.controls=false});
for(const evt of ['timeupdate','loadedmetadata','durationchange'])film.addEventListener(evt,playerTime);
film.addEventListener('play',playIcon);film.addEventListener('pause',playIcon);
film.addEventListener('volumechange',soundIcon);
function showVideo(url,badge,poster='',sound=false,seconds=6,auto=true){
 film.pause();film.hidden=false;film.controls=false;
 $('qPhoto').hidden=true;
 $('qPlayerNote').hidden=true;
 $('qBadge').textContent=badge;
 $('qPlayer').hidden=quickBusy;
 $('qSound').hidden=!sound;
 film.muted=true;film.dataset.secs=seconds;
 film.onerror=()=>{
   if(film.hidden)return;
   $('qPlayerNote').textContent=url.startsWith('blob:')?'浏览器不能预览这段视频，仍可尝试本机剪辑。':'当前窗口不能播放，请打开成片目录查看。';
   $('qPlayerNote').hidden=false;$('qPlayer').hidden=true;playIcon();
 };
 if(poster)film.poster=poster;else film.removeAttribute('poster');
 if(film.getAttribute('src')!==url){film.src=url}else if(Number.isFinite(film.duration)){film.currentTime=0}
 playIcon();soundIcon();playerTime();
 if(auto&&(!window.matchMedia('(prefers-reduced-motion: reduce)').matches||activePage==='result'))safePlay();
}
function showItem(item,badge){
 if(!item)return;
 if(item.video)return showVideo(item.url,badge,'',false,3,false);
 film.pause();film.hidden=true;film.onerror=null;
 $('qCenter').hidden=$('qPlayer').hidden=true;
 $('qPhoto').src=item.url;$('qPhoto').hidden=false;
 $('qPhoto').alt=item.name;
 $('qBadge').textContent=badge;
 $('qPlayerNote').hidden=false;$('qPlayerNote').textContent=item.name;
}
function chooseExample(key){
 current=key;
 const def=variants[key];
 for(const b of all('[data-example]',root))b.setAttribute('aria-pressed',String(b.dataset.example===key));
 $('qHint').textContent=def.brief;
 $('qTry').firstChild.textContent=key==='single'?'用这张示例试做':'用这组示例试做';
 if(key==='motion')$('qHint').append(btn('只有照片怎么做',()=>explainAction(),'link'));
 showVideo('/sample/'+def.url,'示例 · '+def.duration+' 秒','/sample/'+def.poster,key!=='single',def.duration);
}
function release(){
 for(const f of list)if(f.video)URL.revokeObjectURL(f.url);
 list=[];rows=[];demo='';choice='';selected=null;archive=null;issues=[];
 music=true;mark=false;stop=false;
}
function home(){
 if(quickBusy)return;
 release();state('home');chooseExample(current);window.scrollTo(0,0);
}
function resume(){
 if(activePage==='home')chooseExample(current);
 else if(!film.hidden&&activePage==='result'){$('qPlayer').hidden=false;safePlay()}
}
document.addEventListener('quick-show',resume);
document.addEventListener('quick-clear',home);
for(const b of all('[data-example]',root))b.onclick=()=>chooseExample(b.dataset.example);
$('qDrop').onclick=()=>pick.click();
if(tab==='quick')resume();
function canStart(){
 if(quickBusy||active||isJoining()||dtBusy||kitWorking){issue('还有一项任务在制作。等它完成后，可以继续这批。');return false}
 return true;
}
function summary(notes){
 return notes.slice(0,3).join('\n')+(notes.length>3?'\n另有 '+(notes.length-3)+' 项，请分批检查。':'');
}
function moveItem(f,to){
 const i=list.indexOf(f);
 if(i===-1||to<0||to>=list.length||to===i||quickBusy)return;
 list.splice(i,1);list.splice(to,0,f);selected=f;
 review();
}
function removeItem(f){
 if(quickBusy)return;
 const i=list.indexOf(f);if(i<0)return;
 if(f.video)URL.revokeObjectURL(f.url);
 list.splice(i,1);
 if(selected===f)selected=list[Math.min(i,list.length-1)];
 review();
}
function itemCard(f,label,arrows){
 const wrap=el('div','qItem'),card=btn('',()=>{
   selected=f;
   all('.qPick',work).forEach(n=>n.setAttribute('aria-pressed',String(n===card)));
   showItem(f,label);
 },'qPick');
 card.title=f.name;card.setAttribute('aria-label','预览'+label+(label.includes(f.name)?'':' '+f.name));
 card.setAttribute('aria-pressed',String(f===selected));
 const v=el(f.video?'video':'img');
 if(f.video){v.muted=true;v.preload='metadata';v.playsInline=true}
 else{v.alt='';v.loading='lazy'}
 v.src=f.url;v.draggable=false;
 card.append(v,el('span','',label));
 const remove=smallIcon('','x',()=>removeItem(f),'qRemove');
 remove.title='移除 '+f.name;remove.setAttribute('aria-label',remove.title);
 const index=list.indexOf(f);
 wrap.append(card,remove);
 if(arrows){
   const bar=el('div','qShift');
   for(const [offset,arrow,title] of [[-1,'←','前移'],[1,'→','后移']]){
     const to=index+offset;
     const a=btn(arrow,()=>moveItem(f,to),'');
     a.disabled=!list[to]||f.video||list[to].video;
     a.title=title+' '+f.name;a.setAttribute('aria-label',a.title);
     bar.append(a);
   }
   if(!f.video)wrap.append(bar);
   card.draggable=!f.video;
   card.ondragstart=e=>{e.dataTransfer.setData('text/plain',String(index));e.dataTransfer.effectAllowed='move'};
   card.ondragover=e=>{if(!f.video&&e.dataTransfer.types.includes('text/plain'))e.preventDefault()};
   card.ondrop=e=>{
     if(f.video||e.dataTransfer.types.includes('Files')||!e.dataTransfer.types.includes('text/plain'))return;
     e.preventDefault();const from=e.dataTransfer.getData('text/plain');
     if(/^\d+$/.test(from)&&list[+from]&&!list[+from].video)moveItem(list[+from],index);
   };
 }
 return wrap;
}
function option(text,value,onChange,locked=false){
 const l=el('label'),b=el('input');b.type='checkbox';b.checked=value;b.disabled=locked;
 b.onchange=()=>onChange(b.checked);l.append(b,document.createTextNode(text));return l;
}
function arrange(layout){
 const block=el('div','qList');
 function addRow(entries,labels,heading='',arrows=false){
   if(heading)block.append(el('b','qGroup',heading));
   const line=el('div','qThumbs');
   for(const [i,f] of entries.entries())line.append(itemCard(f,labels?.[i]||((list.indexOf(f)+1)+' · '+f.name),arrows));
   block.append(line);
 }
 if(rows.length&&choice!=='single'){
   for(const [i,r] of rows.entries()){
     addRow(pictures(r),[r.motion?'① 动作视频':'① 穿搭全景','② 细节近景','③ 商品静物'],rows.length>1?'第 '+(i+1)+' 组 · '+r.name:'',choice==='ordered');
     if(r.motion&&r.cover)addRow([r.cover],['备用穿搭照']);
   }
   const leftover=list.filter(f=>!layout.assigned.has(f));
   if(choice==='named'&&leftover.length)addRow(leftover,null,'以下素材未配齐，暂时不做');
 }else addRow(list,null,'',list.some(movieItem)&&list.length>3);
 if(list.length>3)block.classList.add('qScroll');
 return block;
}
function review(){
 if(!list.length)return home();
 const layout=quickPlan(list,choice);
 choice=layout.choice;rows=layout.rows;archive=null;
 if(choice==='ordered'){
   list=rows.flatMap(pictures);
 }
 if(!list.includes(selected))selected=pictures(rows[0]||{})[0]||list[0];
 state('edit');
 const many=rows.length>1,single=choice==='single',named=choice==='named',one=list.length===1;
 const nav=el('div','qBar');nav.append(btn('‹　重新选',home,'link'),btn('＋ 再加素材',()=>pick.click(),'qMinor'));
 const title=el('h1','',!rows.length?'再补一点素材':many?'先试一条，再批量做':single?'做成 3 秒动图':'确认一下镜头顺序');
 work.append(nav,title);
 const modes=el('div','qModes');
 for(const value of layout.types){
   const label={single:'每张单独做',ordered:list.length===3?(layout.types.includes('named')?'手动排序':'合成一条'):'每 3 个合一条',named:'按款名合成'}[value];
   const b=btn(label,()=>{
     if(value==='ordered'&&choice==='named'&&list.length===3)list=pictures(rows[0]);
     choice=value;selected=null;review();
   },'');
   b.setAttribute('aria-pressed',String(choice===value));modes.append(b);
 }
 if(layout.types.length>1)work.append(modes);
 if(layout.reason&&!rows.length)work.append(hint(layout.reason));
 else if(single){
   work.append(hint(!layeredEnabled?'每张照片用整图轻推制作 3 秒循环短片和动图。':one?'同一张照片试两种效果，先看轻推，再看微摆。':list.length===2?'两张照片各做一条 3 秒微动。再加一张，也能合成一条配乐短片。':'每张做一条 3 秒循环短片和动图。先试第一张，可以选好效果再做其余照片。'));
 }else{
   work.append(hint(named?'已按款名排好镜头。每组剪成一条 6 秒短片。':(rows.some(videoOf)?'视频放在第一镜，保留开头 1 至 3 秒，原声静音。':'三张照片合成 6 秒短片。')+'点照片下方的箭头调整顺序。'));
 }
 if(layout.notice)work.append(el('p','qWarn',layout.notice));
 work.append(arrange(layout));
 if(rows.length){
   const opts=el('div','qChecks');
   const used=rows.flatMap(pictures).filter(stillItem);
   const count=used.filter(isGenerated).length;
   if(!single)opts.append(option('配上音乐',music,v=>music=v));
   if(count)opts.append(el('small','','示例或工坊组图已标注 AI 生成'));
   if(count<used.length)opts.append(option(count?'其他照片也标注 AI 生成':'照片标注 AI 生成',mark,v=>mark=v));
   work.append(opts);
 }
 if(issues.length)work.append(el('p','qWarn',summary(issues)));
 const act=el('div','qActions');
 if(many){
   act.append(btn('先试第 1 条',()=>renderQuick(true),'qCTA'),
     btn('直接做 '+rows.length+' 条',()=>renderQuick(false),'qMinor'));
 }else if(rows.length)act.append(btn(single?'试做 3 秒微动':'制作 6 秒短片',()=>renderQuick(false),'qCTA'));
 else act.append(btn('继续添加素材',()=>pick.click(),'qCTA'));
 work.append(act);
 if(rows.length)work.append(el('p','qMeta','自动保存视频和 GIF 到「我的成片」'));
 showItem(selected,selected.video?'视频原片':'原图 · '+(list.indexOf(selected)+1)+' / '+list.length);
}
async function importItems(files){
 if(!files.length||!canStart())return;
 const fresh=activePage!=='edit';
 const accepted=[],problems=[];
 const initial=fresh?0:list.length;
 const more=files.slice(0,Math.max(0,120-initial));
 if(more.length<files.length)problems.push('一批最多放 120 个文件，本次有 '+(files.length-more.length)+' 个未加入。');
 setBusy(true,'正在读取本机素材');
 try{
   for(const [i,f] of more.entries()){
     step('正在读取第 '+(i+1)+' / '+more.length+' 个素材',(i+1)/more.length);
     const bad=fileIssue(f,true);
     if(bad){problems.push(f.name+' · '+bad);continue}
     try{
       const video=movieItem(f),photo=video?null:await api('upload',{},f);
       const item={file:f,video,photo,name:f.name,size:f.size,url:video?URL.createObjectURL(f):'/thumb/'+photo.id};
       accepted.push(item);
     }catch(e){problems.push(f.name+' · '+errTip(e))}
   }
 }finally{setBusy(false)}
 if(accepted.length){
   if(fresh)release();
   issues=problems;list.push(...accepted);choice='';selected=null;
   review();
   if(fresh&&list.length===1&&!list[0].video&&!issues.length)await renderQuick(false);
 }else{
   if(activePage==='home'||activePage==='result')resume();else review();
   issue(summary(problems)||'请先选择照片或视频。');
 }
}
pick.onchange=()=>{const files=Array.from(pick.files);pick.value='';return importItems(files)};
const canDrop=()=>tab==='quick'&&!$('panel').open;
document.addEventListener('dragover',e=>{
 if(!canDrop()||!e.dataTransfer.types.includes('Files'))return;
 e.preventDefault();
 if(!quickBusy)root.classList.add('qOver');
});
document.addEventListener('dragleave',e=>{if(!e.relatedTarget)root.classList.remove('qOver')});
document.addEventListener('drop',e=>{
 root.classList.remove('qOver');
 if(!canDrop()||!e.dataTransfer.types.includes('Files'))return;
 e.preventDefault();
 if(!quickBusy)importItems(Array.from(e.dataTransfer.files));
});
document.addEventListener('paste',e=>{
 if(!canDrop()||quickBusy||!e.clipboardData?.files.length)return;
 e.preventDefault();importItems(Array.from(e.clipboardData.files));
});
window.addEventListener('beforeunload',e=>{if(quickBusy){e.preventDefault();e.returnValue=''}});
let pickedStyle='push',focusedRow=0;
function beginMaking(trial,count){
 state('making');setBusy(true,'准备本机素材');
 const kind=rows[0].photo;
 work.append(el('h1','',count>1?'正在批量制作':trial?'先做第一条':'正在制作'),
   el('p','qLead',kind?(layeredEnabled&&(trial||rows.length===1)?'同一张照片会试轻推和微摆。':'按选好的效果制作 3 秒微动。'):'把三个镜头剪到一起，另存一份 GIF 动图。'));
 const explain=el('div','qMaking'),name=el('b'),desc=el('p'),progress=el('progress');progress.max=1;
 explain.append(name,progress,desc);work.append(explain);
 work.append(hint('完成后自动播放。请保持页面和工坊窗口打开。'));
 if(count>1){
   const hold=btn('做完这条后暂停',()=>{stop=true;hold.disabled=true;hold.textContent='将在当前这条完成后暂停'},'qMinor');
   work.append(hold);
 }
 return (row,n,stage,percent=null)=>{
   name.textContent=(count>1?'第 '+(n+1)+' / '+count+' 条　':'')+row.name;
   desc.textContent=stage;
   if(percent===null){progress.removeAttribute('value')}else progress.value=(n+percent)/count;
   step(stage,percent===null?null:(n+percent)/count);
 };
}
function localPayload(photo,modes,addMark=false){
 return {photos:[{id:photo.id}],modes,aspect:'3:4',width:1080,fps:30,seconds:3,amplitude:1,fit:true,gif:true,loop:true,mark:addMark};
}
function localClips(job){
 const data=[];
 for(const row of job.rows){
   const name=row[3];
   if(!name||!job.files.includes(name)||data.some(r=>r.video===name))continue;
   const gif=name.replace(/\.mp4$/i,'.gif');
   data.push({id:job.id,video:name,gif:job.files.includes(gif)?gif:'',seconds:3,music:false,
     style:row[2]==='手持微摆'?'wrist':'push',title:row[2]});
 }
 return data;
}
async function doSingle(row,twice,report){
 let j=await api('submit',localPayload(row.photo.photo,twice?['push','wrist']:[pickedStyle],mark||isGenerated(row.photo)));
 let retries=0;
 while(j.state==='running'){
   const stage=j.status.includes('GIF')?'正在另存动图':j.status.includes('轻推')?'正在做整图轻推':j.status.includes('微摆')?'正在做手持微摆':'正在分析画面';
   report(stage,j.progress);
   await new Promise(ok=>setTimeout(ok,460));
   try{j=await api('job',{id:j.id});retries=0}
   catch(e){if(++retries>=3)throw e}
 }
 const results=localClips(j);
 if(!results.length)throw Error(j.errors[0]||'这张照片没有生成可播放的视频。');
 const hints=[...j.errors];
 if((twice||pickedStyle==='wrist')&&!results.some(x=>x.style==='wrist'))hints.push('这张照片的主体不易分开，已保留整图轻推。');
 if(j.rows.some(r=>r[4]?.includes('纯色')))hints.push('原图接近纯色，可能看不出运动。');
 row.notes=hints.join(' ');
 row.results=results;row.which=0;
}
async function doReel(row,report){
 const moving=!!videoOf(row);
 const meta={task:'reel',pairLabel:row.name,variant:moving?'motion':'photos',music,gif:true,mark,mode:layeredEnabled?'wrist':'push',start:0,sample:!!row.demo};
 if(!row.demo){
   meta.markRoles=marksFor(row);
   meta.photos={detail:row.detail.photo.id,still:row.still.photo.id};
   if(moving)meta.ext=row.motion.name.slice(row.motion.name.lastIndexOf('.')).toLowerCase();
   else meta.photos.cover=row.cover.photo.id;
 }
 report(music?'正在剪辑和配乐':'正在剪辑三个镜头');
 const q=await localVideoTask(meta,row.motion?.file);
 row.notes=q.warnings.join(' ');
 row.results=[{id:q.id,video:q.files[0],gif:q.files.find(n=>n.endsWith('.gif'))||'',seconds:6,music:q.music,
    style:q.variant,title:q.variant==='photos'?'三张照片':'视频和两张照片'}];
 row.which=0;
}
async function renderQuick(trial){
 if(!canStart()||!rows.length)return;
 const pending=filesLeft();
 if(!pending.length)return;
 const queue=trial?pending.slice(0,1):pending;
 const note=beginMaking(trial,queue.length);
 stop=false;archive=null;
 const firstPass=!outputCount();
 if(firstPass)pickedStyle='push';
 try{
   for(const [i,row] of queue.entries()){
     if(stop)break;
     const update=(label,progress)=>note(row,i,label,progress);
     update('准备本机素材',0);
     if(!demo)showItem(pictures(row)[0],titleFor(row));
     $('qPlayerNote').hidden=true;
     row.error='';
     try{
       if(row.photo)await doSingle(row,layeredEnabled&&(rows.length===1||trial),update);
       else await doReel(row,update);
     }catch(e){row.error=errTip(e)}
     update(row.error?'这条未完成':'已保存到本机',1);
   }
 }finally{
   setBusy(false);
   const first=queue.find(r=>r.results?.length)||rows.find(r=>r.results?.length);
   if(first)showDone(rows.indexOf(first));
   else{
     const failures=queue.filter(r=>r.error).map(r=>r.name+' · '+r.error);
     if(demo)home();else review();
     issue(summary(failures)||'没有完成的成片，请重新试做。');
   }
   window.scrollTo(0,0);
 }
}
async function sampleRun(){
 if(!canStart())return;
 const def=variants[current];
 release();demo=current;mark=true;
 setBusy(true,'正在准备示例');
 try{
   const photo=current==='single'?await example():null;
   rows=[{name:def.name,demo:current,photo:photo?{photo,name:photo.name,url:'/thumb/'+photo.id}:null}];
 }catch(e){setBusy(false);home();issue(errTip(e));return}
 setBusy(false);
 await renderQuick(false);
}
$('qTry').onclick=sampleRun;
function saveLink(label,id,file,cls='qMinor'){
 const a=link(label,src(id,file),file);
 a.className=cls;a.removeAttribute('target');
 if(cls==='qCTA'){const i=el('i','icon');i.innerHTML=icon('export');a.prepend(i)}
 return a;
}
function resultPicker(){
 const line=el('div','qBar'),pickRow=el('select','qResultChoice');
 pickRow.setAttribute('aria-label','选择成片');
 rows.forEach((row,i)=>{
    const option=new Option((i+1)+'　'+row.name+(row.error?' · 失败':row.results?'':' · 待制作'),String(i));
    option.disabled=!row.results;
    pickRow.append(option);
 });
 pickRow.value=String(focusedRow);
 pickRow.onchange=()=>showDone(Number(pickRow.value));
 const prev=btn('‹',()=>change(-1),'qMinor'),next=btn('›',()=>change(1),'qMinor');
 function change(d){
   let i=focusedRow;
   for(let count=0;count<rows.length;count++){
     i=(i+d+rows.length)%rows.length;
     if(rows[i].results){showDone(i);return}
   }
 }
 prev.disabled=next.disabled=outputCount()<2;
 prev.setAttribute('aria-label','上一条');next.setAttribute('aria-label','下一条');
 line.append(prev,pickRow,next);return line;
}
async function saveBatch(button){
 if(!canStart())return;
 const items=rows.filter(r=>r.results).map(r=>{
    const q=r.results[r.which];
    return {id:q.id,file:q.video,label:r.name};
 });
 if(!items.length)return;
 button.disabled=true;button.textContent='正在打包…';
 setBusy(true,'正在打包已选成片');
 try{
   archive=await api('quick-archive',{items});
   const a=saveLink('保存 '+archive.count+' 条合集',archive.id,archive.files[0]);
   button.replaceWith(a);
   a.click();
 }catch(e){button.disabled=false;button.textContent='重新打包';issue(errTip(e))}
 finally{setBusy(false);$('qPlayer').hidden=false;safePlay()}
}
function showDone(index){
 const row=rows[index],q=row.results[row.which];
 state('result');focusedRow=index;
 const done=outputCount(),pending=filesLeft(),failed=rows.filter(r=>r.error);
 const only=rows.length===1,hasChoice=row.results.length>1;
 const bar=el('div','qBar');
 bar.append(btn('‹　再做一组',home,'link'),smallIcon('打开成片目录','folder',()=>folder(q.id),'qMinor'));
 work.append(bar,el('h1','',only?hasChoice?'挑一个喜欢的效果':'短片做好了':pending.length&&done===1?'看看第一条效果':'已做好 '+done+' / '+rows.length+' 条'));
 if(done>1)work.append(resultPicker());
 if(hasChoice){
   const modes=el('div','qModes');
   for(const [i,clip] of row.results.entries()){
     const b=btn(clip.title,()=>{
       row.which=i;archive=null;
       if(index===0&&pending.length)pickedStyle=clip.style;
       showDone(index);
     },'');
     b.setAttribute('aria-pressed',String(i===row.which));modes.append(b);
   }
   work.append(modes);
 }
 const text=q.style==='wrist'?'手和商品一起轻摆，注意检查手指和商品边缘。':
    q.style==='push'?'镜头缓慢靠近再退回，适合看清商品细节。':
    q.style==='photos'?'保留原来的姿势，依次展示穿搭、近景和单品。':'开头用已有动作视频，后两镜用照片。';
 work.append(hint(text));
 const parts=[q.seconds+' 秒',q.seconds===3?'1080 × 1440':'960 × 1280',q.music?'带配乐':'无声'];
 if(demo)parts.push('虚构示例');
 work.append(el('p','qMeta',parts.join('　·　')));
 if(row.notes)work.append(el('p','qWarn',row.notes));
 const actions=el('div','qActions');
 const act=saveLink('保存视频',q.id,q.video,'qCTA');
 actions.append(act);
 if(q.gif)actions.append(saveLink('保存 GIF 动图',q.id,q.gif));
 work.append(actions);
 if(done>1){
   if(archive)work.append(saveLink('保存 '+archive.count+' 条合集',archive.id,archive.files[0]));
   else work.append(btn('打包这 '+done+' 条成片',e=>saveBatch(e.currentTarget),'qMinor'));
 }
 if(pending.length){
   const next=el('div','qMore');
   next.append(hint(row.photo?'其余照片将使用「'+names[pickedStyle]+'」。':'其余各组沿用相同的剪辑和配乐设置。'),
     btn('继续做剩下的 '+pending.length+' 条',()=>renderQuick(false),'qCTA'));
   work.append(next);
 }
 if(failed.length){
   work.append(el('p','qWarn',summary(failed.map(r=>r.name+' · '+r.error))),
     btn('重试未完成的 '+failed.length+' 条',()=>{for(const r of failed)r.error='';renderQuick(false)},'qMinor'));
 }
 const again=el('div','qBar');
 if(!demo){
    again.append(btn('调整素材',()=>review(),'link'));
 }
 if(row.photo)again.append(btn('做穿搭或人物动作',()=>moreFromPhoto(row),'link'));
 again.append(btn(demo?'换成我的素材':'换一批素材',()=>pick.click(),demo?'qMinor':'link'));
 work.append(again);
 showVideo(src(q.id,q.video),(demo?'示例试做 · ':'已完成 · ')+q.seconds+' 秒',row.photo?.url||'',q.music,q.seconds);
 if(row.photo)compareOriginal(row.photo);
}
function compareOriginal(item){
 const b=$('qOriginal'),badge=$('qBadge').textContent;
 b.hidden=false;b.textContent='看原图';b.setAttribute('aria-pressed','false');
 b.onclick=()=>{
   const original=b.getAttribute('aria-pressed')!=='true';
   b.setAttribute('aria-pressed',String(original));
   b.textContent=original?'回到成片':'看原图';
   film.hidden=original;
   $('qPlayer').classList.toggle('showingStill',original);
   $('qPhoto').hidden=!original;
   $('qBadge').textContent=original?'原图':badge;
   if(original){
     film.pause();$('qCenter').hidden=true;$('qPhoto').src=item.url;$('qPhoto').alt=item.name;
   }else{playIcon();safePlay()}
 };
}
function explainAction(){
 const d=dialog('照片怎么变成人物动作','quick-help');
 d.append(hint('现有照片可以在本机做轻推或微摆。想看手臂真正抬起，需要先有一段抬杯视频。'),
   el('div','callout','用手机拍一段，或选择一张端杯照试做。成片页点「做穿搭或人物动作」，选「抬杯展示」准备 AI 动作。仅在单独确认后才上传到视频服务，可能使用账户额度。'),
   hint('已有视频时，放入一段视频和两张近景，工坊会在本机剪成 6 秒。'),
   btn('选一张照片试做',()=>{dismiss();pick.click()},'qCTA'),
   btn('看橙花戒指抬杯过程',()=>{dismiss();switchTab('action');switchAction('natural')},'link'));
}
function moreFromPhoto(row){
 const picture=row.photo.photo,d=dialog('用这张照片继续','quick-more');
 film.pause();
 const thumb=el('div','result'),image=el('img');image.src=row.photo.url;image.alt='当前照片';
 thumb.append(image,el('b','',row.photo.name));
 const group=el('div','qNextActions');
 group.append(btn('轻转手腕',()=>videoForm(picture,'easyTurn'),'qMinor'),
              btn('抬杯展示',()=>videoForm(picture,'easyLift'),'qMinor'));
 d.append(thumb,el('div','callout','这里只在本机准备素材和文字。生成穿搭图或人物动作需另行确认上传，可能产生费用。'),
   el('h3','','手里有商品照'),hint('准备同一件商品的穿搭、近景、静物三个镜头。'),
   btn('准备穿搭组图',()=>planLooks(row),'qMinor'),el('h3','','手里有人物照'),
   hint('用手持照试轻转，端杯照试抬杯。只发送核对过的首帧和动作描述。'),group,
   btn('只在本机调整画幅、焦点和动作',()=>{
     dismiss();switchTab('motion');addPhotos([picture]);
   },'link'));
}
function planLooks(row){
 const d=dialog('准备穿搭组图','quick-looks');
 const use=el('select');use.setAttribute('aria-label','商品展示方式');
 const choices=[
   ['手持商品','从侧面自然拿稳商品，露出商品正面和主要文字。'],
   ['佩戴戒指','仅在一根手指根部佩戴这一枚戒指，手背朝向镜头，其他手指不戴戒指。'],
   ['佩戴手链','仅在一侧手腕佩戴这一条手链，袖口不要遮挡商品，手自然放松。']
 ];
 choices.forEach(([name],i)=>use.append(new Option(name,String(i))));
 use.value=/戒|指环/.test(row.name)?'1':/手链|手串/.test(row.name)?'2':'0';
 const name=el('input');name.type='text';name.maxLength=55;name.value=row.name.slice(0,55);
 name.setAttribute('aria-label','商品名称');
 const first=el('label','field','商品名称'),second=el('label','field','怎么展示');first.append(name);second.append(use);
 const start=btn('预览三个镜头',async()=>{
   if(!name.value.trim()){name.focus();return fail(Error('写一个容易辨认的商品名称。'))}
   start.disabled=true;
   try{
     const item={id:row.photo.photo.id,name:name.value.trim(),place:choices[Number(use.value)][1],
       feature:'以原商品照片为准，保持材质、色彩、零件、数量和印字一致。',
       scene:'窗边柔和自然光，浅色简洁背景。穿搭使用素色针织衫，三张照片保持同一环境与光线。'};
     const data=await api('plan',{kind:'image',items:[item],angles:['cover','detail','still']});
     if(openType==='quick-looks')showPlan(data);
   }finally{start.disabled=false}
 },'qCTA');
 d.append(first,second,hint('会在本机准备穿搭、近景和单品三个镜头。预览后默认只勾选第一张，确认提交到画境时才可能扣费。'),start,
   btn('返回选择做法',()=>moreFromPhoto(row),'link'));
}
function gallery(items,offset=0){
 const d=dialog('我的成片','quick-library');
 const tools=el('div','qBar');
 tools.append(hint('本次启动后制作的 '+items.length+' 条本机短片'),smallIcon('全部导出目录','folder',()=>folder('out')));
 d.append(tools);
 if(!items.length){
   d.append(hint('这里还没有新成片。以前保存的作品可以在「全部导出目录」里找到。'),btn('回到快速制作',dismiss,'qCTA'));return;
 }
 const deck=el('div','qLibrary');
 for(const q of items.slice(offset,offset+6)){
   const tile=btn('',()=>previewSaved(q,items,offset),'qTile');
   const still=el('video');still.src=src(q.id,q.video)+'#t=0.12';still.playsInline=still.muted=true;still.preload='metadata';
   still.onerror=()=>{tile.title='文件可能已移动，请检查原目录';tile.classList.add('gone')};
   const label=el('span','',q.title);tile.title=q.title+' · '+q.effect;
   const time=q.id.slice(9,11)+':'+q.id.slice(11,13);
   tile.append(still,label,el('small','',q.effect+' · '+time));deck.append(tile);
 }
 d.append(deck,hint('点画面播放或另存。重启工坊后，请从「全部导出目录」找回已保存的文件。'));
 if(items.length>6){
   const nav=el('div','qBar');
   const back=btn('上一页',()=>gallery(items,offset-6),'qMinor'),next=btn('下一页',()=>gallery(items,offset+6),'qMinor');
   back.disabled=offset===0;next.disabled=offset+6>=items.length;
   nav.append(back,el('small','',(1+offset/6)+' / '+Math.ceil(items.length/6)),next);d.append(nav);
 }
}
function previewSaved(q,items,offset){
 const d=dialog('查看成片','quick-watch');
 const v=el('video','qBackplay');v.muted=v.controls=v.loop=v.playsInline=true;
 const actions=el('div','buttonRow');
 actions.append(btn('‹ 返回列表',()=>{v.pause();gallery(items,offset)},'link'),saveLink('保存视频',q.id,q.video));
 if(q.gif)actions.append(saveLink('保存 GIF 动图',q.id,q.gif));
 actions.append(btn('打开目录',()=>folder(q.id),'link'));
 const problem=el('p','qWarn','视频可能已移动，请打开目录检查。');problem.hidden=true;
 v.onerror=()=>{problem.hidden=false};
 d.append(hint(q.title+' · '+q.effect),v,actions,problem);
 v.src=src(q.id,q.video);v.play().catch(()=>{});
}
$('qOutput').onclick=async()=>{
 if(quickBusy)return;
 film.pause();
 const d=dialog('我的成片','quick-library');
 d.append(hint('正在读取本次成片…'));
 try{
   const response=await api('local-films');
   if(openType==='quick-library')gallery(response.items);
 }catch(e){
   if(openType==='quick-library')d.replaceChildren(hint(errTip(e)),btn('打开全部导出目录',()=>folder('out'),'qMinor'));
 }
};
// Quick gallery.
})();
