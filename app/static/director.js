'use strict';
(() => {
const $ = id => document.getElementById(id);
const token=document.querySelector('meta[name="local"]').content;
const paths={
back:'M19 12H5m6-7-7 7 7 7',arrow:'M4 12h15m-6-6 6 6-6 6',
history:'M3 12a9 9 0 1 0 3-7M3 3v6h6m3-2v5l3 2',
plus:'M5 12h14M12 5v14',close:'M5 5l14 14M19 5 5 19',
image:'M3 4h18v16H3zM3 17l6-6 4 4 2-2 6 6M15 8a1.3 1.3 0 1 1 .01 0',
film:'M3 4h18v16H3zM7 4v16M17 4v16M3 9h4m10 0h4M3 15h4m10 0h4',
play:'M12 2a10 10 0 1 1-.01 0M10 8l6 4-6 4z',
lock:'M5 10h14v11H5zM8 10V7a4 4 0 1 1 8 0v3m-4 5v2',
copy:'M8 8h12v13H8zM4 16H3V3h12v1',external:'M12 5H4v15h15v-8m-9 2L21 3m-7 0h7v7',
folder:'M3 5h7l2 3h9v12H3zM3 10h18',refresh:'M4 10a8 8 0 1 1 1 7m-2-13v6h6',
download:'M4 16v4h16v-4m-8-13v12m-5-5 5 5 5-5'
};
function icon(name){
 const n=document.createElement('i');
 n.setAttribute('aria-hidden','true');
 n.innerHTML='<svg viewBox="0 0 24 24" stroke="currentColor" fill="none" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="'+paths[name]+'"/></svg>';
 return n;
}
for(const e of document.querySelectorAll('[data-i]')){
 const n=icon(e.dataset.i);n.className=e.className;e.replaceWith(n);
}
const node=(tag,txt='',cls='')=>{const el=document.createElement(tag);el.className=cls;el.textContent=txt;return el};
const link=(label,href,kind='link',dl='')=>{
 const e=node('a',label,kind);e.href=href;
 if(dl){e.download=dl;e.prepend(icon('download'))}
 else{e.target='_blank';e.rel='noopener';e.append(icon('external'))}
 return e;
};
const pic=(uri,label)=>{const img=node('img');img.alt=label;img.src=uri;return img};
const labels={ready:'待交给 Codex',seen:'看素材中',draft:'待复核',revise:'需调整',hold:'等待补充',done:'已复核'};
let notice,warning,watch,busy=false,current=null,selected=0,run=0;
let files=[],sample=false,ref=null,clip=null;
const btn=$('create').querySelector('span');
const error=msg=>{
 clearTimeout(warning);
 $('message').hidden=!msg;
 $('message').textContent=msg||'';
 if(msg)warning=setTimeout(()=>error(''),9500);
};
const toast=msg=>{
 clearTimeout(notice);$('toast').textContent=msg;$('toast').hidden=false;
 notice=setTimeout(()=>$('toast').hidden=true,4200)
};
const fail=e=>error(e.message==='Failed to fetch'?'工坊已断开，请重新打开工坊，再从制作记录查看。':e.message||'请检查这份素材。');
async function api(name,data={},binary=null,filename=''){
 const headers={'X-Local-Token':token,'Content-Type':binary?'application/octet-stream':'application/json'};
 if(filename)headers['X-Photo-Name']=encodeURIComponent(filename);
 const res=await fetch('/api/'+name,{method:'POST',headers,body:binary||JSON.stringify(data)});
 const body=await res.json();
 if(!res.ok)throw Error(body.error||'请刷新工坊后再试。');
 return body;
}
function setBusy(flag){
 busy=flag;
 for(const id of ['inputs','history','new','see'])$(id).inert=flag;
 $('create').disabled=flag;
 if(!flag)summary();
}
function movieSlot(k,file){
 const el=$(k);
 el.classList.toggle('on',!!file);
 el.title=sample?'示例配套视频':file?'点击移除此视频':'选择视频';
 el.querySelector('i:last-child').replaceWith(icon(file?'close':'plus'));
 $(k+'Name').textContent=file?.name||(k==='ref'?'只看拍法，不入剪':'剪进成片的自有视频');
}
function summary(){
 const n=files.length,group=sample||n<2?'all':$('group').value;
 const groups=group==='each'?n:group==='three'?Math.ceil(n/3):1;
 $('choose').hidden=n>0;
 $('assets').hidden=!n;
 $('amount').textContent='已选 '+n+' 张'+(sample?'示例':'');
 $('grouping').hidden=sample||n<2;
 $('more').hidden=sample;
 $('newCover').hidden=sample;
 $('ref').disabled=sample;$('clip').disabled=sample;
 $('mark').disabled=sample;
 $('generate').disabled=sample;
 $('imageHint').hidden=!$('generate').checked;
 $('imageHint').textContent='每组尝试生成 1 张，使用 Codex 自带生图能力，可能占用账户额度。拿不到新图时会暂停该组，不转其他渠道。';
 $('groupsHint').hidden=sample||n<2;
 $('groupsHint').textContent=group==='three'?'每三张为一款。用缩略图下的箭头调整顺序。':group==='all'?'当前把所有照片当成同一款。不同商品请选「每张各做一条」。':'每张照片单独成片，参考视频仅提供拍法。';
 $('counter').textContent=n?(groups+' 条 · 每条 6 秒 · 竖屏 3:4'+(clip?' · 保留视频动作':' · 照片运镜，不会凭空产生手部动作')):'';
 btn.textContent=n?'准备 '+groups+' 条任务':'先选择商品照片';
 movieSlot('ref',ref);movieSlot('clip',clip);
}
function showPhotos(){
 const saved=$('thumbs').scrollLeft;
 $('thumbs').replaceChildren();
 for(const [i,f] of files.entries()){
  const tile=node('div');
  if(f.url){
   const im=pic(f.url,f.name);im.onerror=()=>im.replaceWith(node('div',f.name.split('.').pop().toUpperCase(),'mediaLabel'));tile.append(im);
  }else tile.append(node('div',f.name.split('.').pop().toUpperCase(),'mediaLabel'));
  const group=sample?'all':$('group').value;
  const mark=group==='three'?('第 '+(1+Math.floor(i/3))+' 组 · '+(i%3+1)):group==='each'?'第 '+(i+1)+' 组':String(i+1).padStart(2,'0');
  tile.title=f.name;tile.append(node('span',mark));
  if(!sample){
   const r=node('button');r.append(icon('close'));r.setAttribute('aria-label','移除 '+f.name);
   r.onclick=()=>{if(f.url)URL.revokeObjectURL(f.url);files.splice(i,1);showPhotos()};
   tile.append(r);
  }
  if(!sample&&files.length>1){
   const wrapper=node('div','','asset'),order=node('div','','order');
   for(const delta of [-1,1]){
    const b=node('button');b.append(icon(delta<0?'back':'arrow'));b.disabled=!files[i+delta];
    b.title=(delta<0?'前移':'后移')+'照片 '+(i+1);b.setAttribute('aria-label',b.title);
    b.onclick=()=>{
     const idx=i+delta;if(!files[idx])return;
     [files[idx],files[i]]=[files[i],files[idx]];showPhotos();
     const target=$('thumbs').children[idx];target.scrollIntoView({block:'nearest',inline:'nearest'});
     target.querySelector('.order button:not([disabled])')?.focus({preventScroll:true});
    };
    order.append(b);
   }
   tile.className='imageCell';wrapper.append(tile,order);$('thumbs').append(wrapper);
  }else $('thumbs').append(tile);
 }
 $('thumbs').scrollLeft=saved;
 summary();
}
function empty(reset=false){
 if(!sample)for(const f of files)if(f.url)URL.revokeObjectURL(f.url);
 if(sample||reset){
  ref=null;clip=null;
  $('mark').checked=$('generate').checked=false;
  $('music').checked=true;
  $('notes').value='';
 }
 sample=false;files=[];$('group').value='all';showPhotos();
}
function addPhotos(list){
 if(!list.length||busy)return;
 if(sample)empty(true);
 const errors=[];
 for(const f of list){
  if(files.length>=120){errors.push('一次最多 120 张照片。');break}
  if(!/\.(jpe?g|png|webp|heic|heif|tiff?|avif|bmp)$/i.test(f.name)){errors.push('请选择静态图，视频请用下方入口。');continue}
  if(!f.size||f.size>55*1024*1024){errors.push('每张照片需在 55 MB 内。');continue}
  if(files.some(x=>x.file===f)){errors.push('重复的照片已跳过。');continue}
  files.push({name:f.name,file:f,url:/\.(jpe?g|png|webp|avif|bmp)$/i.test(f.name)?URL.createObjectURL(f):''});
 }
 showPhotos();error(errors[0]);
}
$('photos').onchange=e=>{addPhotos([...e.target.files]);e.target.value=''};
$('choose').onclick=$('more').onclick=()=>$('photos').click();
$('resetFiles').onclick=()=>{empty();error('')};
$('inputs').ondragover=e=>{e.preventDefault();$('choose').classList.add('over')};
$('inputs').ondragleave=()=>$('choose').classList.remove('over');
$('inputs').ondrop=e=>{e.preventDefault();$('choose').classList.remove('over');addPhotos(e.dataTransfer.files)};
$('group').onchange=showPhotos;$('generate').onchange=summary;
for(const k of ['clip','ref']){
 $(k).onclick=()=>{
  const has=k==='clip'?clip:ref;
  if(has){if(k==='clip')clip=null;else ref=null;summary();return}
  $(k+'Input').click();
 };
 $(k+'Input').onchange=e=>{
  const f=e.target.files[0];e.target.value='';
  if(!f)return;
  const other=k==='ref'?clip:ref;
  if(!/\.(mp4|mov|m4v)$/i.test(f.name)||!f.size||f.size+(other?.size||0)>160*1024*1024)return error('视频仅支持 MP4、MOV 或 M4V，合计最多 160 MB。');
  if(k==='ref')ref=f;else clip=f;
  summary();
 };
}
$('example').onclick=()=>{
 empty(true);sample=true;
 files=['ring-cover','ring-hand','ring-still'].map((s,i)=>({url:'/sample/'+s,name:['穿搭','手部','静物'][i]}));
 ref={name:'窗边一口咖啡 · 11 秒'};clip={name:'自然抬放 · 7 秒'};
 $('notes').value='先看到戒指，再看它戴上手的样子，保留杯子轻轻落下的动作。花心只有一颗白珠。';
 $('mark').checked=true;showPhotos();
};
async function create(){
 if(busy)return;
 if(!files.length){$('photos').click();return}
 const group=files.length===1||sample?'all':$('group').value;
 if(group==='three'&&files.length%3)throw Error('每三张一条，请补齐最后一组。');
 if(clip&&group!=='all'&&!(group==='three'&&files.length===3))throw Error('一段动作只能配一款商品。请按款单独建立任务，或移除动作片。');
 setBusy(true);error('');
 try{
  const payload={task:'codex',photos:[],notes:$('notes').value,group,sample,generate:$('generate').checked,music:$('music').checked,mark:$('mark').checked};
  if(!sample)for(const [i,f] of files.entries()){
   btn.textContent='正在整理第 '+(i+1)+' / '+files.length+' 张';
   const photo=await api('upload',{},f.file,f.name);
   if(payload.photos.includes(photo.id))throw Error('第 '+(i+1)+' 张和第 '+(payload.photos.indexOf(photo.id)+1)+' 张重复，请移除一张。');
   payload.photos.push(photo.id);
   if(photo.sampleAsset)payload.mark=true;
  }
  btn.textContent='正在整理任务和抽帧';
  let task;
  if(!sample&&(ref||clip)){
   const media=[];
   for(const [k,file] of [['ref',ref],['clip',clip]])if(file){
    payload[k+'Bytes']=file.size;payload[k+'Ext']=file.name.slice(file.name.lastIndexOf('.')).toLowerCase();media.push(file);
   }
   const head=new TextEncoder().encode(JSON.stringify(payload));const len=new DataView(new ArrayBuffer(4));len.setUint32(0,head.length);
   task=await api('reference',{},new Blob([len,head,...media],{type:'application/octet-stream'}));
  }else task=await api('director/create',payload);
  navigate(task);count().catch(()=>{});
 }finally{setBusy(false)}
}
$('create').onclick=()=>create().catch(fail);
function file(name){return '/director-file/'+current.id+'/'+encodeURIComponent(name)}
// Four videos at a time, even for a 120-product sheet. Never decode off-page clips.
const comparison=$('compareBox'), grid=$('compareGrid');
let compareOffset=0,stillMode=false,playing=true,resumeSingle=false;
function changeView(group,compare=false){
 if(!current||current.id==='example')return;
 const url=new URL(location.href);
 url.searchParams.set('task',current.id);
 url.searchParams.set('group',String(group+1));
 if(compare)url.searchParams.set('view','grid');else url.searchParams.delete('view');
 window.history.replaceState({},'',url);
}
function clearGrid(){
 for(const v of grid.querySelectorAll('video')){v.pause();v.removeAttribute('src');v.load()}
 grid.replaceChildren();
}
function comparePlayback(){
 $('asPhoto').setAttribute('aria-pressed',String(stillMode));
 $('asFilm').setAttribute('aria-pressed',String(!stillMode));
 grid.classList.toggle('originals',stillMode);
 $('togglePlay').disabled=stillMode;
 $('togglePlay').textContent=playing?'暂停':'播放';
 $('compareHint').textContent=stillMode?'每组首张照片':'6 秒 · 静音循环';
 for(const v of grid.querySelectorAll('video')){
  if(stillMode||!playing)v.pause();
  else v.play().catch(e=>{
   if(e.name==='NotAllowedError'&&v.isConnected){playing=false;comparePlayback()}
  });
 }
}
function showGroup(i){
 selected=i;render(current);changeView(i);window.scrollTo(0,0);
}
function fillGrid(){
 clearGrid();
 const total=current.items.length,items=current.items.slice(compareOffset,compareOffset+4);
 $('comparePages').hidden=total<=4;
 $('prevPage').disabled=compareOffset===0;$('nextPage').disabled=compareOffset+4>=total;
 $('pageNo').textContent=(1+compareOffset/4)+' / '+Math.ceil(total/4);
 $('compareTitle').textContent='同屏对比';
 grid.classList.toggle('oneRow',items.length<=2);
 for(const it of items){
  const tile=node('button'),title=it.plan.title;
  const v=node('video');v.muted=true;v.playsInline=true;v.loop=true;v.preload='metadata';
  v.src=file(it.cut.film);v.poster=file(it.photos[0].preview);
  tile.setAttribute('aria-label','查看第 '+it.num+' 组，'+title);
  tile.append(v,pic(v.poster,''),node('span',String(it.num).padStart(2,'0')+'　'+title));
  tile.onclick=()=>{resumeSingle=true;comparison.close();showGroup(it.num-1)};
  grid.append(tile);
 }
 comparePlayback();changeView(compareOffset,true);
}
function compareAll(){
 if(!current||current.status.stage!=='done'||current.items.length<2||comparison.open)return;
 const video=$('viewer').querySelector('video');
 resumeSingle=!!video&&!video.paused;
 video?.pause();compareOffset=4*Math.floor(selected/4);
 stillMode=false;playing=!matchMedia('(prefers-reduced-motion: reduce)').matches;
 comparison.showModal();fillGrid();
}
$('compare').onclick=compareAll;
$('exitCompare').onclick=()=>comparison.close();
$('asPhoto').onclick=()=>{stillMode=true;comparePlayback()};
$('asFilm').onclick=()=>{stillMode=false;comparePlayback()};
$('togglePlay').onclick=()=>{playing=!playing;comparePlayback()};
$('prevPage').onclick=()=>{if(compareOffset>0){compareOffset-=4;fillGrid()}};
$('nextPage').onclick=()=>{if(compareOffset+4<current.items.length){compareOffset+=4;fillGrid()}};
comparison.onclose=()=>{
 clearGrid();
 if(current&&new URLSearchParams(location.search).get('task')===current.id){
  changeView(selected);
  if(resumeSingle)$('viewer').querySelector('video')?.play().catch(()=>{});
 }
};
function summaryImage(url,name,label){
 const a=node('a');a.href=url;a.target='_blank';a.rel='noopener';a.title=name;
 a.append(pic(url,name),node('span',label));return a;
}
function showMedia(it,demo){
 const viewer=$('viewer'),targets=$('files'),d=$('deliver'),t=current;
 const cut=it.cut;
 const uri=demo?'/sample/director-film':cut?file(cut.film):it.generated?file(it.generated.source):file(it.photos[0].preview);
 if(viewer.dataset.uri!==uri){
  viewer.dataset.uri=uri;viewer.replaceChildren();
  if(cut){
    const v=node('video');v.controls=true;v.loop=true;v.muted=true;v.playsInline=true;v.preload='metadata';
    v.src=uri;v.setAttribute('aria-label',it.stage==='done'?'已复核成片':'待审样片');viewer.append(v);
    v.play().catch(()=>{});
  }else viewer.append(pic(uri,'本组照片'));
 }
 const video=viewer.querySelector('video');
 if(video)video.setAttribute('aria-label',it.stage==='done'?'已复核成片':'待审样片');
 $('result').classList.toggle('wait',!cut);
 d.replaceChildren();targets.replaceChildren();
 if(cut){
  const title=(it.plan?.title||'作品').replace(/[\\/:*?"<>|]/g,'_');
  d.append(link(it.stage==='done'?'保存成片':'保存待审样片',uri,'main',title+'.mp4'));
  if(!demo&&it.stage==='done'){
    const g=node('button','另存 GIF','second');g.prepend(icon('download'));
    g.onclick=async()=>{
      g.disabled=true;g.textContent='正在制作 GIF';
      try{
        const result=await api('director/gif',{id:t.id,num:it.num,film:cut.film});
        if(!g.isConnected||current?.id!==t.id)return;
        const a=link('保存 GIF',file(result.name),'second',title+'.gif');g.replaceWith(a);a.click();
      }catch(e){g.disabled=false;g.textContent='另存 GIF';fail(e)}
    };
    d.append(g);
  }
  if(!demo&&t.zip)d.append(link('下载交付包',file(t.zip),'second',t.id+'_交付.zip'));
  targets.append(link('看复核抽帧',demo?'/sample/director-review':file(cut.board)));
  if(demo)targets.append(link('保存分镜','/sample/director-log','link','橙花_分镜.json'));
 }
 if(it.generated)targets.append(link('新穿搭图',file(it.generated.source),'link','穿搭图.png'));
 if(t.ref)targets.append(link('参考帧',file(t.ref.board)));
 if(t.clip)targets.append(link('动作帧',file(t.clip.board)));
}
function planText(it){
 const box=$('analysis');box.replaceChildren();
 const plan=it.plan;
 if(it.waiting)box.append(node('p',it.waiting,'warn'));
 if(!plan)return;
 const group=(title,copy)=>{if(copy)box.append(node('h3',title),node('p',copy))};
 group('我看到了什么',plan.observed);group('参考片怎么用',plan.reference);group('为什么这样剪',plan.direction);
 const list=node('ol');let start=0;
 for(const shot of plan.shots){
  const li=node('li'),info=node('div',shot.note);
  li.append(node('time',(start/30).toFixed(2)+'s'));
  const desc=shot.src==='MOV'?'动作片从 '+shot.start.toFixed(2)+' 秒开始':shot.src==='NEW'?'新穿搭图':'照片 '+Number(shot.src.slice(1));
  const fx=({pendant:'吊坠轻摆',facets:'双点移焦',steam:'蒸汽上升',flame:'火焰摇曳'})[shot.motion?.kind];
  info.append(node('span',desc+' · '+(shot.frames/30).toFixed(2)+' 秒'+(shot.loop?' · 循环':'')+(shot.shine?.length?' · 局部反光':'')+(fx?' · '+fx:'')));li.append(info);list.append(li);start+=shot.frames;
 }
 box.append(node('h3','镜头顺序'),list);
 if(it.generated||plan.prompt){
  const a=node('details');a.append(node('summary','生成指令'),node('p',it.generated?.prompt||plan.prompt));box.append(a);
 }
 if(it.review){
   const note=node('div','',it.review.verdict==='ok'?'note':'note warn');
   note.append(node('h3',it.review.verdict==='ok'?'复核记录':'需要调整'),node('p',it.review.note));box.append(note);
 }
}
function render(t){
 current=t;
 const demo=t.id==='example',s=t.status,it=t.items[selected]||t.items[0];
 $('key').textContent=demo?'示例':t.id;
 $('phase').textContent=s.label;$('phase').dataset.stage=s.stage;
 $('title').textContent=it.plan?.title||t.name;
 $('summary').textContent=demo?'已有商品图和动作素材 · 4 个镜头 · 6 秒':s.total+' 组 · 已复核 '+s.completed+' 组 · '+(t.generate?'每组补一张穿搭图':'用已有素材')+(t.music?' · 配乐':' · 无配乐');
 $('request').textContent=t.notes?'制作要求　'+t.notes:'';
 $('sourceJob').hidden=!t.origin;
 if(t.origin){
  const old=node('button','看上一版 · 第 '+t.origin.group+' 组','link');
  old.onclick=()=>show(t.origin.id).then(()=>{if(current?.id===t.origin.id){selected=t.origin.group-1;render(current)}}).catch(fail);
  $('sourceJob').replaceChildren(old);
 }
 $('again').hidden=demo||!['done','hold','revise'].includes(it.stage);
 $('again').lastChild.textContent=it.stage==='hold'?'用已有素材重剪':'再剪一版';
 $('groupSelect').hidden=s.total<2;
 $('compare').hidden=s.total<2||s.stage!=='done';
 if(s.total>1){
  $('item').replaceChildren();
  for(const [i,item] of t.items.entries())$('item').add(new Option('第 '+(i+1)+' 组 · '+labels[item.stage],String(i)));
  $('item').value=String(selected);
 }
 $('caseThumbs').replaceChildren();
 if(!demo)for(const p of it.photos)$('caseThumbs').append(summaryImage(file(p.preview),p.title,p.key));
 else for(const [k,title] of [['ring-cover','1 · 穿搭'],['ring-hand','2 · 佩戴'],['ring-still','3 · 单品']])$('caseThumbs').append(summaryImage('/sample/'+k,title,title));
 $('handoff').hidden=demo||s.stage==='done';
 $('open').hidden=$('refresh').hidden=demo;
 if(!demo){
   $('sendTitle').textContent=s.stage==='ready'&&s.started?'继续完成这一批':({ready:'还差一步，发给 Codex',hold:'需要你补充信息',seen:'Codex 已接单',draft:'样片已出，等待复核',revise:'正在等下一版'})[s.stage]||'制作进度';
   $('sendInfo').textContent=s.stage==='ready'&&!s.started?'任务已保存在本机。用当前对话时，复制下面的消息，粘贴后点击发送。':s.stage==='hold'?'查看等待原因，回到原对话补充即可。':'完成后页面会自动更新。如果对话已中断，可以复制任务回到原对话继续。';
   $('prompt').value=t.prompt;
   const canReturn=/^codex:\/\/threads\/[0-9a-f-]{36}$/.test(t.backToChat||'');
   $('copy').replaceChildren(icon('copy'),document.createTextNode(canReturn?'复制并返回本对话':'复制给当前对话'));
   if(/^codex:\/\/threads\/new\?/.test(t.launch))$('launch').href=t.launch;
   else $('launch').removeAttribute('href');
   $('launch').hidden=s.stage!=='ready'||s.started;
   $('deliveryInfo').textContent=s.stage==='ready'&&!s.started?'新对话也可以，打开后检查草稿并发送。若浏览器拦截，请用复制按钮。':'已提交过就不用再发。页面会读取本机任务状态。';
 }
 planText(it);showMedia(it,demo);
}
function navigate(t,write=true){
 run++;clearTimeout(watch);selected=0;
 $('newView').hidden=true;$('ticket').hidden=false;$('new').hidden=false;
 $('manual').open=false;$('show').pause();error('');
 render(t);
 if(write)window.history.pushState({},'', '/director?task='+t.id);
 window.scrollTo(0,0);schedule();
}
function reset(clear=false,write=true){
 run++;clearTimeout(watch);
 if(clear)empty(true);
 $('viewer').replaceChildren();delete $('viewer').dataset.uri;
 current=null;selected=0;
 $('ticket').hidden=true;$('newView').hidden=false;$('new').hidden=true;
 if(write)window.history.pushState({},'', '/director');
 $('show').play().catch(()=>{});error('');window.scrollTo(0,0);
}
function schedule(){
 clearTimeout(watch);
 if(!current||current.status.stage==='done')return;
 watch=setTimeout(()=>refresh(true),document.hidden?12000:3500);
}
async function refresh(auto=false){
 if(!current||current.id==='example')return;
 const seq=run,id=current.id;
 try{
  const t=await api('director/get',{id});
  if(run!==seq)return;
  if(t.revision>current.revision)render(t);
  if(!auto)toast('已读取最新进度');
 }catch(e){if(!auto||e.message!=='Failed to fetch')fail(e)}
 finally{if(seq===run)schedule()}
}
async function show(id,write=true){
 if(!id){reset(false,write);return}
 const seq=++run;
 if(id==='example'){
  const response=await fetch('/sample/director-log');
  if(!response.ok)throw Error('样片记录不可用。');
  const item=await response.json();
  if(seq!==run)return;
  navigate({id,name:item.plan.title,items:[{...item,cut:{},stage:'done'}],status:{stage:'done',label:'已复核',total:1,completed:1}},write);
 }else{
  if(!/^CX-[0-9A-F]{8}$/.test(id))throw Error('任务号格式不正确。');
  const t=await api('director/get',{id});
  if(seq===run)navigate(t,write);
 }
}
async function count(){
 const rows=await api('director/list');
 $('number').hidden=!rows.length;$('number').textContent=String(rows.length);
 return rows;
}
$('item').onchange=()=>showGroup(Number($('item').value));
$('see').onclick=()=>show('example').catch(fail);
$('copy').onclick=async()=>{
 if(!current?.prompt)return;
 try{
  const job=current;await navigator.clipboard.writeText(job.prompt);toast('已复制，粘贴到 Codex 对话中发送即可。');
  if(/^codex:\/\/threads\/[0-9a-f-]{36}$/.test(job.backToChat||''))location.href=job.backToChat;
 }
 catch{
   $('manual').open=true;$('prompt').focus();$('prompt').select();
   toast('已选中任务说明，按 Ctrl+C 复制。');
 }
};
$('launch').onclick=()=>toast('在 Codex 检查草稿后发送。若没有跳转，请用复制按钮。');
let recutJob=null;
$('again').onclick=()=>{
 const it=current.items[selected];
 recutJob={id:current.id,num:it.num};
 $('changes').value='';
 $('recutError').hidden=true;
 $('recutHint').textContent='复用第 '+it.num+' 组的照片'+(current.clip?'和动作片':'')+'，保留原片和记录。这一版只剪已有素材，不会再次生图。';
 $('recut').showModal();$('changes').focus();
};
$('cancelRecut').onclick=()=>$('recut').close();
$('copyJob').onclick=async()=>{
 if(!recutJob||$('copyJob').disabled)return;
 $('copyJob').disabled=true;
 try{
   const notes=$('changes').value.trim();
   if(!notes)throw Error('请写一句希望调整的地方。');
   const t=await api('director/recut',{...recutJob,notes});
   $('recut').close();navigate(t);count().catch(()=>{});
 }catch(e){$('recutError').textContent=e.message;$('recutError').hidden=false}
 finally{$('copyJob').disabled=false}
};
$('new').onclick=()=>reset(true);
$('back').onclick=()=>reset(false);
$('refresh').onclick=()=>refresh(false);
$('open').onclick=()=>api('director/open',{id:current.id}).catch(fail);
$('history').onclick=async()=>{
 if(busy)return;
 try{
  const rows=await count();
  const list=$('list');list.replaceChildren();
  if(!rows.length)list.append(node('p','暂时没有任务。可以先试试橙花戒指示例。'));
  for(const r of rows){
   const a=node('button'),info=node('div');
   info.append(node('b',r.name),node('small',r.id+' · '+r.created.slice(0,16).replace('T',' ')));
   a.append(info,node('span',r.label+' '+r.completed+'/'+r.total,'pill'));
   a.onclick=()=>{$('records').close();show(r.id).catch(fail)};
   list.append(a);
  }
  $('records').showModal();
 }catch(e){fail(e)}
};
$('close').onclick=()=>$('records').close();
const route=async()=>{
 if(comparison.open)comparison.close();
 const query=new URLSearchParams(location.search);
 try{
  await show(query.get('task'),false);
  if(!current||current.id!==query.get('task'))return;
  const n=Number(query.get('group'));
  if(Number.isInteger(n)&&n>1&&n<=current.items.length){selected=n-1;render(current)}
  if(query.get('view')==='grid')compareAll();
 }catch(e){reset(false,false);fail(e)}
};
window.addEventListener('popstate',route);
document.addEventListener('visibilitychange',()=>{if(!document.hidden&&current?.status.stage!=='done')refresh(true)});
summary();route();count().catch(fail);
})();
