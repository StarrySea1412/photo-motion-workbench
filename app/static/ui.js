'use strict';
const $=id=>document.getElementById(id), all=(s,p=document)=>Array.from(p.querySelectorAll(s));
function el(tag,cls='',label=''){
  const n=document.createElement(tag);
  n.className=cls;
  if(label)n.textContent=label;
  return n;
}
const icons={
 film:'M4 5h16v14H4z M4 9h16 M8 5v4m8-4v4 M10 12l4 2-4 2z',
 layers:'M12 3 2 8l10 5 10-5z M2 12l10 5 10-5 M2 16l10 5 10-5',
 grid:'M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z',
 menu:'M5 7h14M5 12h14M5 17h14',x:'m6 6 12 12M6 18 18 6',folder:'M2 5h7l2 3h11l-2 11H3z M3 11h17',
 link:'M10 13a4 4 0 0 0 6 1l4-4a4 4 0 0 0-6-6l-2 2 M14 11a4 4 0 0 0-6-1l-4 4a4 4 0 0 0 6 6l2-2',
 clock:'M12 3a9 9 0 1 0 .01 0M12 7v5l3 2',
 trash:'M3 6h18 M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7m4-7v7',
 power:'M12 2v10M7 5a9 9 0 1 0 10 0',upload:'M4 15v5h16v-5M12 16V4M7 9l5-5 5 5',
 spark:'M12 3q0 9 9 9-9 0-9 9 0-9-9-9 9 0 9-9 M19 2v5m-2.5-2.5h5',
 shield:'M12 2 3 6q0 13 9 16 9-3 9-16z M8 12l3 3 5-6',
 pause:'M9 6v12m6-12v12',play:'M7 5v14l12-7z',redo:'M4 4v6h6 M4 10a8.5 8.5 0 1 1 1 7',
 wrist:'m10 5 7 1-2 14-7-1z M5 4Q2 8 4 13 M2 12l2 2 2-3 M19 18q3-4 1-9 M18 11l2-3 2 2',
 slide:'M8 5h9v14H8z M3 12h18 M5 9l-3 3 3 3 M19 9l3 3-3 3',
 push:'M4 9V4h5m6 0h5v5m0 6v5h-5M9 20H4v-5M9 9h6v6H9z',
 export:'M4 14v6h16v-6 M12 3v13M7 11l5 5 5-5',
 cloud:'M6 18a4 4 0 0 1-.5-8 6.5 6.5 0 0 1 13-.5 4.5 4.5 0 0 1-.5 9z',
 next:'m9 5 7 7-7 7',person:'M12 3a4 4 0 1 0 .01 0M4 21a8 7 0 0 1 16 0'
};
function icon(n){return '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.7" aria-hidden="true"><path d="'+icons[n]+'"/></svg>'}
all('[data-i]').forEach(n=>n.innerHTML=icon(n.dataset.i));
const token=document.querySelector('meta[name="local"]').content;
const layeredEnabled=document.querySelector('meta[name="layered"]').content==='yes';
const api=async(route,body={},file=null)=>{
 const headers={'X-Local-Token':token,'Content-Type':file?'application/octet-stream':'application/json'};
 if(file)headers['X-Photo-Name']=encodeURIComponent(file.name);
 const response=await fetch('/api/'+route,{method:'POST',headers,body:file||JSON.stringify(body)});
 const value=await response.json();
 if(!response.ok)throw Error(value.error||'请求失败。请检查本机程序。');
 return value;
};
const src=(id,name)=>'/media/'+encodeURIComponent(id)+'/'+encodeURIComponent(name);
let timer,openType='',active=null,previous='',items=[],chosen=-1,mode='wrist',view='motion',tab='quick',
    cfg={},model=null,products=[],productAt=0,plan=null,stamp=0,take=null,brush='add',activeStroke=null,previewTimer;
const names={push:'整图轻推',slide:'分层横移',wrist:'手持微摆'};
const msg=(s,bad=false)=>{if(!s)return;clearTimeout(timer);const n=$('toast');n.textContent=s;n.style.background=bad?'#983e23':'#223c2c';n.hidden=false;timer=setTimeout(()=>n.hidden=true,bad?6200:3000)};
function fail(e){
 const reason=e?.message==='Failed to fetch'?'本机服务已断开，请重新双击启动。':(e?.message||'操作失败。');
 if($('panel').open){let p=$('panelError');if(!p){p=el('p','warn');p.id='panelError';$('content').append(p)}p.textContent=reason;p.scrollIntoView({block:'nearest'})}
 else msg(reason,true);
}
window.addEventListener('unhandledrejection',e=>{e.preventDefault();fail(e.reason)});
function btn(label,handler,cls='ghost'){
 const node=el('button',cls,label);
 node.onclick=handler;
 return node;
}
function link(label,url,dl=''){
 const a=el('a','',label);a.href=url;a.target='_blank';a.rel='noopener';
 if(dl)a.download=dl;
 return a;
}
function dialog(title,type=''){
 openType=type;
 $('panelTitle').textContent=title;
 const wrap=$('content');wrap.replaceChildren();
 if(!$('panel').open)$('panel').showModal();
 $('panel').scrollTop=0;
 return wrap;
}
function dismiss(){$('panel').close();openType=''}
$('close').onclick=dismiss;
$('panel').onclose=()=>{
 $('content').querySelectorAll('video').forEach(v=>v.pause());
 openType='';
};
const folder=area=>api('folder',{area}).catch(fail);
all('[data-folder]').forEach(b=>b.onclick=()=>folder(b.dataset.folder));
$('menuBtn').onclick=e=>{$('menu').hidden=!$('menu').hidden;e.stopPropagation()};
$('readGuide').onclick=()=>window.open('/先看效果.html','_blank','noopener');
document.addEventListener('click',()=>{$('menu').hidden=true});
function select(id,node){
 all('button',$(id)).forEach(b=>{b.classList.toggle('on',b===node);b.setAttribute('aria-pressed',String(b===node))});
}
let lastTool='motion',quickBusy=false;
$('qPro').onclick=()=>switchTab(lastTool);
function switchTab(name){
 if(quickBusy&&name!=='quick'){msg('正在本机制作，请等这一步完成。');return}
 if(tab!=='quick')lastTool=tab;
 tab=name;
 document.body.classList.toggle('quickHome',name==='quick');
 const address=new URL(location.href);
 address.searchParams.set('tab',name);
 if(name!=='action')address.searchParams.delete('clip');
 if(address.href!==location.href)history.replaceState(null,'',address.href);
 for(const id of ['quick','motion','shoot','action','compare'])$(id).hidden=id!==name;
 select('tabs',document.querySelector('[data-tab="'+name+'"]'));
 $('player').pause();$('compareFilm').pause();$('actionFilm').pause();
 if(name!=='quick')$('qFilm').pause();
 window.scrollTo(0,0);
 if(name==='quick'){document.dispatchEvent(new Event('quick-show'));return}
 if(name==='action')return switchAction(address.searchParams.get('clip')||'natural');
 if(name==='compare')showClip($('cuts').querySelector('.on').dataset.cut);
 else if(name==='motion'){
   fitFrame();
   if(view==='motion')$('player').play().catch(()=>{});
 }
}
all('[data-tab]').forEach(b=>b.onclick=()=>switchTab(b.dataset.tab));
function showClip(cut){
 select('cuts',document.querySelector('[data-cut="'+cut+'"]'));
 const n=$('compareFilm');
 n.src='/sample/'+cut;n.loop=['slide','push','wrist'].includes(cut);n.play().catch(()=>{});
}
all('[data-cut]').forEach(b=>b.onclick=()=>showClip(b.dataset.cut));
function attachDrop(area,input,onFiles){
 const z=$(area),picker=$(input);
 z.onclick=()=>picker.click();
 picker.onchange=()=>{const list=Array.from(picker.files);picker.value='';return onFiles(list)};
 z.ondragover=e=>{e.preventDefault();z.classList.add('over')};
 z.ondragleave=()=>z.classList.remove('over');
 z.ondrop=e=>{e.preventDefault();z.classList.remove('over');return onFiles(Array.from(e.dataTransfer.files))};
}
async function importFiles(files){
 const list=[],issues=[];
 for(const [i,f] of files.slice(0,120).entries()){
   if(files.length>2)msg('正在导入第 '+(i+1)+' / '+files.length+' 张');
   try{if(f.size>55*1024*1024)throw Error('超过 55 MB');list.push(await api('upload',{},f))}
   catch(e){issues.push(f.name+' · '+e.message)}
 }
 if(files.length>120)issues.push('每批最多 120 张，其余请分批导入。');
 if(issues.length)msg(issues.slice(0,4).join('\n'),true);
 return list;
}
function photoRow(p,on,choose,remove){
 const box=el('div','photo'+(on?' on':''));
 const b=btn('',choose,'');b.title=p.name;
 const pic=el('img');pic.src='/thumb/'+p.id;pic.alt='';pic.loading='lazy';
 const label=el('span');label.append(el('b','',p.name),el('small','',p.w+' × '+p.h));
 b.append(pic,label);
 const x=btn('',remove,'remove');x.innerHTML=icon('x');x.setAttribute('aria-label','移除 '+p.name);
 box.append(b,x);
 return box;
}
function drawList(){
 $('num').textContent=items.length;
 $('clear').disabled=!items.length;
 const list=$('photoList');list.replaceChildren();
 items.forEach((p,i)=>list.append(photoRow(p,i===chosen,()=>showPhoto(i),()=>{
    const last=items[chosen];items.splice(i,1);
    showPhoto(items.length?(items.includes(last)?items.indexOf(last):Math.min(i,items.length-1)):-1);
 })));
 info();
}
function addPhotos(ps){
 if(!ps.length)return;
 const oldCount=items.length;
 for(const p of ps)if(!items.some(a=>a.id===p.id)&&items.length<120)items.push({...p,focus:[.5,.5],strokes:[]});
 if(oldCount===items.length)msg(items.length>=120?'已达到 120 张。请分批处理。':'相同照片已在列表中。');
 showPhoto(oldCount<items.length?oldCount:items.findIndex(p=>p.id===ps[0].id));
}
function showPhoto(i){
 chosen=i;
 drawList();
 if(i<0){initial();return}
 $('title').textContent=items[i].name;
 setView('photo');
}
attachDrop('drop','files',async fs=>addPhotos(await importFiles(fs)));
$('clear').onclick=()=>{items=[];showPhoto(-1)};
$('scan').onclick=async()=>{
 $('scan').disabled=true;
 try{
   const v=await api('inbox');addPhotos(v.photos);
   if(v.issues.length)msg(v.issues.slice(0,4).join('\n'),true);
   else if(!v.photos.length){const d=dialog('待处理文件夹为空');d.append(el('p','help','把照片复制进「待处理」，然后再点一次「读待处理」。也可以直接拖入照片。'),btn('打开待处理文件夹',()=>{folder('inbox');dismiss()}))}
 }finally{$('scan').disabled=false}
};
async function example(){return api('demo')}
const ringShots=all('#shootGrid [data-shot]');
async function sendRingPhotos(shots,source){
 if(items.length>=120){msg('素材已满，请先移除部分照片。',true);return}
 source.disabled=true;
 try{
   const list=await Promise.all(shots.map(b=>api('ring-sample',{key:b.dataset.shot})));
   const fresh=list.filter(p=>!items.some(old=>old.id===p.id));
   if(items.length+fresh.length>120){msg('剩余素材位置不足，请先移除部分照片。',true);return}
   if($('panel').open)dismiss();
   switchTab('motion');addPhotos(list);
   window.scrollTo(0,0);
   msg('已加入本机素材。珠串边缘细，建议先试「整图轻推」。');
 }catch(e){fail(e)}finally{source.disabled=false}
}
function viewRingPhoto(index){
 const shot=ringShots[index],pic=shot.querySelector('img');
 const title=shot.querySelector('span').lastChild.textContent;
 const wrap=dialog(title+'　'+(index+1)+' / '+ringShots.length,'ring-photo');
 const full=el('img','shotLarge');full.alt=pic.alt;full.src=pic.src;
 const bar=el('div','shotTools'),nav=el('div','buttonRow'),tools=el('div','buttonRow');
 const show=step=>{
   viewRingPhoto((index+step+ringShots.length)%ringShots.length);
   const controls=$('content').querySelector('.shotTools .buttonRow');
   (step<0?controls.firstElementChild:controls.lastElementChild).focus({preventScroll:true});
 };
 nav.append(btn('上一张',()=>show(-1),'quiet'),btn('下一张',()=>show(1),'quiet'));
 const save=link('保存原图',pic.src,'橙花戒指_0'+(index+1)+'_'+title+'.png');
 save.removeAttribute('target');
 tools.append(save,btn('用这张做微动',e=>sendRingPhotos([shot],e.currentTarget)));
 bar.append(nav,tools);wrap.append(full,bar);
}
ringShots.forEach((shot,i)=>shot.onclick=()=>viewRingPhoto(i));
$('ringToMotion').onclick=e=>sendRingPhotos(ringShots,e.currentTarget);
$('ringFilm').onclick=()=>{switchTab('action');window.scrollTo(0,0)};
document.addEventListener('keydown',e=>{
 if(openType!=='ring-photo'||!$('panel').open||!['ArrowLeft','ArrowRight'].includes(e.key))return;
 e.preventDefault();
 const controls=$('content').querySelector('.shotTools .buttonRow');
 (e.key==='ArrowRight'?controls.lastElementChild:controls.firstElementChild).click();
});
$('demo').onclick=async()=>addPhotos([await example()]);
$('tryDemo').onclick=async()=>{switchTab('motion');addPhotos([await example()]);setView('motion')};


const value=id=>$(id).querySelector('button.on').dataset.v;
function settings(){return {
 aspect:value('aspect'),width:+value('width'),seconds:+$('duration').value,amplitude:+$('strength').value/100,
 loop:$('loop').checked,gif:$('gif').checked,fit:$('fit').checked,caption:$('caption').value,
 fps:parseInt($('fps').value),modes:$('all').checked?[mode,...Object.keys(names).filter(x=>x!==mode)]:[mode]
}}
function shape(){
 let s=settings(),[a,b]=s.aspect==='original'?[items[chosen]?.w||3,items[chosen]?.h||4]:s.aspect.split(':').map(Number);
 const r=Math.max(.25,Math.min(4,a/b));
 let w=r>=1?Math.round(s.width*r/2)*2:s.width,h=r<1?Math.round(s.width/r/2)*2:s.width;
 const scale=Math.min(1,2560/Math.max(w,h));
 w=Math.round(w*scale/2)*2;h=Math.round(h*scale/2)*2;
 return [w,h];
}
function info(){
 const s=settings();
 $('pixels').textContent=shape().join(' × ');
 $('sec').textContent=s.seconds+' 秒';
 $('amt').textContent=Math.round(s.amplitude*100)+'%';
 $('exportText').textContent=items.length?'导出 '+(items.length*s.modes.length)+' 条 MP4':'导出示例 MP4';
 $('render').disabled=!!active;
 $('cloud').disabled=!!active;
 $('clear').disabled=!items.length;
}
let ratio=.75;
function fitFrame(){
 const area=$('art'),rect=area.getBoundingClientRect(),css=getComputedStyle(area);
 const aw=rect.width,ah=rect.height-parseFloat(css.paddingTop)-parseFloat(css.paddingBottom);
 if(ah<=0||aw<=0)return;
 const w=Math.min(ah*ratio,aw);
 $('frame').style.width=Math.round(w)+'px';
 $('frame').style.height=Math.round(w/ratio)+'px';
 $('frame').style.aspectRatio=ratio+'';
}
new ResizeObserver(fitFrame).observe($('art'));
function viewBase(v){
 view=v;
 select('views',document.querySelector('[data-view="'+v+'"]'));
 $('sampleTools').hidden=v!=='motion';
 $('photoTools').hidden=v!=='photo';
 $('maskTools').hidden=v!=='mask';
 $('working').hidden=true;
 $('player').hidden=v!=='motion';$('play').hidden=v!=='motion';
 $('still').hidden=v==='motion';$('paint').hidden=v==='motion';
 $('badge').hidden=v!=='motion';
 if(v!=='motion')$('player').pause();
}
function tip(t,warning=false){$('tip').textContent=t;$('tip').classList.toggle('alert',warning)}
function setFilm(url,title,meta,repeat,aspect){
 const n=$('player');n.src=url;n.loop=repeat;n.muted=true;
 $('badge').textContent=title;
 $('mediaSpec').textContent=meta;ratio=aspect;fitFrame();
 if(tab==='motion')n.play().catch(()=>{});
}
function initial(){
 ++stamp;clearTimeout(previewTimer);
 $('title').textContent='手持身体油 · 示例';
 viewBase('motion');
 setFilm('/sample/'+mode,'示例 · '+names[mode],'1080 × 1440　3 秒　30 fps',true,.75);
 tip(layeredEnabled?'正在播放内置样片。导入自己的照片后，可调整选区和构图。':'正在播放整图轻推示例。当前未启用分层，仍可调整构图、速度和画幅。');
}
$('play').onclick=()=>{const n=$('player');if(n.paused)n.play().catch(fail);else n.pause()};
function playback(playing){
 $('play').innerHTML=icon(playing?'pause':'play');
 $('play').setAttribute('aria-label',playing?'暂停':'播放');
}
$('player').onplay=()=>playback(true);$('player').onpause=()=>playback(false);
function busy(label){
 $('working').hidden=!label;
 if(label)$('working').querySelector('span').textContent=label;
}
function loadPic(url){return new Promise((ok,no)=>{let im=new Image();im.onload=()=>ok(im);im.onerror=()=>no(Error('无法读取图片预览。'));im.src=url})}
const canvas=$('paint'),ctx=canvas.getContext('2d');
function focusMark(p){
 const w=canvas.width,h=canvas.height;
 const [rw,rh]=shape();
 const r=rw/rh;
 const fw=Math.min(w,h*r),fh=Math.min(h,w/r);
 const x=Math.min(w-fw,Math.max(0,p.focus[0]*w-fw/2)),y=Math.min(h-fh,Math.max(0,p.focus[1]*h-fh/2));
 ctx.clearRect(0,0,w,h);
 if(!$('fit').checked&&(Math.abs(fw-w)>2||Math.abs(fh-h)>2)){
   ctx.fillStyle='rgba(19,25,18,.57)';
   ctx.fillRect(0,0,w,h);ctx.clearRect(x,y,fw,fh);
   ctx.strokeStyle='#fcf2db';ctx.lineWidth=2;
   ctx.strokeRect(x+1,y+1,fw-2,fh-2);
 }
 const px=w*p.focus[0],py=h*p.focus[1],s=Math.max(9,w*.022);
 ctx.strokeStyle='#fff9e9';ctx.lineWidth=Math.max(1,w*.003);
 ctx.shadowColor='#141911';ctx.shadowBlur=5;
 ctx.beginPath();ctx.arc(px,py,s,0,Math.PI*2);ctx.stroke();
 ctx.beginPath();ctx.arc(px,py,2,0,Math.PI*2);ctx.fillStyle='#fff9e9';ctx.fill();ctx.shadowBlur=0;
}
async function setView(v){
 clearTimeout(previewTimer);
 const id=++stamp;
 if(chosen<0&&v!=='motion'){addPhotos([await example()]);return setView(v)}
 viewBase(v);
 const p=items[chosen];
 try{
   if(v==='motion'){
     busy('正在渲染预览');
     const s=settings(),target=p||await example();
     const value=await api('preview',{...s,modes:[mode],photo:target});
     if(id!==stamp)return;
     const [w,h]=shape();
     setFilm('/preview/'+value.tag,(p?'预览 · ':'示例 · ')+names[value.mode],'导出 '+w+' × '+h+'　'+s.seconds+' 秒',s.loop,w/h);
     tip(value.warning||'预览为快速低清版，导出以右侧清晰度与帧率为准。',!!value.warning);
     return;
   }
   const im=await loadPic('/thumb/'+p.id);if(id!==stamp)return;
   $('still').src=im.src;
   canvas.width=im.width;canvas.height=im.height;
   ratio=im.width/im.height;fitFrame();
   if(v==='photo'){
      focusMark(p);
      tip('点击商品定位。预览中的圆圈和裁切提示不会写进视频。');
   }else{
      busy('正在分析前后景');
      const a=await api('mask',p);
      if(id!==stamp)return;
      const layer=await loadPic('data:image/png;base64,'+a.layer);if(id!==stamp)return;
      $('level').value=100-a.level;$('levelN').textContent=(100-a.level)+'%';
      ctx.clearRect(0,0,canvas.width,canvas.height);
      ctx.drawImage(layer,0,0,canvas.width,canvas.height);
      tip(a.warning||'绿色应覆盖整只手、袖口和商品。拖动涂抹，再点「动效」预览。',!!a.warning);
   }
 }catch(e){if(id===stamp){tip(e.message,true);if(v==='motion'&&p)await setView('photo');fail(e)}}
 finally{if(id===stamp)busy('')}
}
const point=e=>{const r=canvas.getBoundingClientRect();return [(e.clientX-r.left)/r.width,(e.clientY-r.top)/r.height].map(x=>Math.round(Math.min(1,Math.max(0,x))*1e5)/1e5)};
function drawStroke(p,stroke){
 const w=canvas.width,h=canvas.height,last=stroke.p.at(-1)||p;
 ctx.globalCompositeOperation=stroke.add?'source-over':'destination-out';
 ctx.lineWidth=Math.min(w,h)*stroke.r*2;ctx.lineCap='round';
 ctx.strokeStyle=stroke.add?'rgba(42,210,146,.6)':'#000';
 ctx.beginPath();ctx.moveTo(w*last[0],h*last[1]);ctx.lineTo(w*p[0]+.01,h*p[1]+.01);ctx.stroke();
 ctx.globalCompositeOperation='source-over';
 if(stroke.p.length<1998)stroke.p.push(p);
}
canvas.onpointerdown=e=>{
 const p=items[chosen];if(!p||!$('working').hidden)return;
 if(view==='photo'){p.focus=point(e);focusMark(p);return}
 if(view!=='mask')return;
 if(p.strokes.length>=180){msg('已达到笔画上限，请先撤销。');return}
 canvas.setPointerCapture(e.pointerId);
 activeStroke={add:brush==='add',r:+$('brushSize').value/100,p:[]};
 drawStroke(point(e),activeStroke);
};
canvas.onpointermove=e=>{if(activeStroke)drawStroke(point(e),activeStroke)};
canvas.onpointerup=canvas.onpointercancel=()=>{
 if(activeStroke&&items[chosen])items[chosen].strokes.push(activeStroke);
 activeStroke=null;
};
$('resetFocus').onclick=()=>{if(items[chosen]){items[chosen].focus=[.5,.5];focusMark(items[chosen])}};
$('undo').onclick=()=>{items[chosen].strokes.pop();setView('mask')};
$('resetMask').onclick=()=>{const p=items[chosen];p.strokes=[];delete p.level;setView('mask')};
$('level').oninput=e=>$('levelN').textContent=e.target.value+'%';
$('level').onchange=e=>{items[chosen].level=100-Number(e.target.value);setView('mask')};
all('[data-brush]').forEach(b=>b.onclick=()=>{select('brush',b);brush=b.dataset.brush});
all('[data-view]').forEach(b=>b.onclick=()=>setView(b.dataset.view));
all('[data-mode]').forEach(b=>b.onclick=()=>{select('modes',b);mode=b.dataset.mode;setView('motion')});
$('refresh').onclick=()=>setView('motion');
function changeSettings(){
 info();clearTimeout(previewTimer);
 if(view==='photo'&&items[chosen])focusMark(items[chosen]);
 if(view==='motion')previewTimer=setTimeout(()=>setView('motion'),350);
}
all('[data-v]').forEach(b=>b.onclick=()=>{select(b.parentNode.id,b);changeSettings()});
$('duration').oninput=$('strength').oninput=info;
for(const id of ['duration','strength','fit','loop','fps','caption'])$(id).onchange=changeSettings;
$('all').onchange=info;


const fields={name:'productName',feature:'feature',place:'place',scene:'scene',extra:'extra'};
let blank=null;
function current(){return products[productAt]||blank}
function productInfo(){
 $('tally').textContent=(products.length||1)+' 款 · '+(products.length||1)*all('#angles input:checked').length+' 张';
 $('itemCount').textContent=products.length?'正在编辑第 '+(productAt+1)+' / '+products.length+' 款　'+current().pic.name:'概念试拍 · 未使用商品照';
 $('applyScene').hidden=products.length<2;
}
function productCards(){
 const mp=$('modelPhoto'),l=$('productList');mp.replaceChildren();l.replaceChildren();
 if(model)mp.append(photoRow(model,true,()=>window.open('/thumb/'+model.id,'_blank','noopener'),()=>{model=null;productCards()}));
 products.forEach((v,i)=>l.append(photoRow(v.pic,productAt===i,()=>{productAt=i;productCards()},()=>{
   products.splice(i,1);productAt=Math.max(0,Math.min(productAt,products.length-1));productCards();
 })));
 const r=current();
 for(const [key,id] of Object.entries(fields))$(id).value=r[key]||'';
 $('preset').value=r.preset||'custom';
 productInfo();
}
for(const [key,id] of Object.entries(fields))$(id).oninput=()=>{current()[key]=$(id).value;productInfo()};
$('preset').onchange=()=>{
 const k=$('preset').value,r=current(),data=cfg.presets[k];
 Object.assign(r,data,{preset:k,extra:''});
 if(k==='custom'&&r.pic)r.name=r.pic.name.replace(/\.[^.]+$/,'');
 productCards();
};
function addProducts(ps,useDemo=false){
 let at=products.length;
 for(const p of ps){
    if(products.some(x=>x.pic.id===p.id)||products.length>=120)continue;
    const record=useDemo?{...cfg.presets.oil,preset:'oil'}:{
      name:p.name.replace(/\.[^.]+$/,''),feature:'',place:'按真实用途展示商品，保持自然姿势，正面清楚可见。',
      scene:'窗边自然侧光，干净的浅色背景，手机抓拍质感。',extra:'',preset:'custom'};
    products.push({...record,pic:p});
 }
 if(products.length>at)productAt=at;
 productCards();
}
attachDrop('modelDrop','modelFile',async fs=>{const [p]=await importFiles(fs.slice(0,1));if(p){model=p;productCards()}});
attachDrop('prodDrop','products',async fs=>addProducts(await importFiles(fs)));
$('usePhotos').onclick=()=>{if(!items.length)msg('请先在「照片微动」导入照片。');else addProducts(items)};
$('loadProduct').onclick=async()=>addProducts([await example()],true);
$('resetProducts').onclick=()=>{model=null;products=[];blank={...cfg.presets.ring,preset:'ring'};productAt=0;productCards()};
$('applyScene').onclick=()=>{products.forEach(r=>r.scene=current().scene);msg('已应用到 '+products.length+' 款商品')};
function saveCSV(rows,filename){
 const escapeCell=s=>{s=String(s??'');if(/^\s*[=+@-]/.test(s))s="'"+s;return '"'+s.replaceAll('"','""')+'"'};
 const doc=rows.map(r=>r.map(escapeCell).join(',')).join('\r\n');
 const url=URL.createObjectURL(new Blob(['\ufeff',doc],{type:'text/csv;charset=utf-8'}));
 const a=link(filename,url,filename);a.removeAttribute('target');document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),6000);
}
$('saveTable').onclick=()=>{
 const rows=products.length?products:[{...cfg.presets.ring,pic:{name:'戒指.jpg'}},{...cfg.presets.oil,pic:{name:'身体油.png'}}];
 saveCSV([cfg.fields,...rows.map(p=>[p.pic.name,p.name,p.feature,p.place,p.scene,p.extra])],'商品资料.csv');
};
$('loadTable').onclick=()=>{if(!products.length){msg('请先导入要匹配的商品照。');return}$('csvFile').click()};
$('csvFile').onchange=async e=>{
 const file=e.target.files[0];e.target.value='';if(!file)return;
 if(file.size>2000000)throw Error('商品表需小于 2 MB。');
 const b=await file.arrayBuffer();let text;
 try{text=new TextDecoder('utf-8',{fatal:true}).decode(b)}catch{text=new TextDecoder('gb18030').decode(b)}
 const {rows}=await api('table',{text});
 if(new Set(products.map(p=>p.pic.name.toLowerCase())).size!==products.length)throw Error('有同名图片，请先为不同商品使用不同文件名。');
 const found=new Map(rows.map(v=>[v.file.toLowerCase(),v]));
 let n=0;
 for(const p of products){
   const r=found.get(p.pic.name.toLowerCase());if(!r)continue;
   for(const k of Object.keys(fields))if(k in r)p[k]=r[k];
   p.preset='custom';n++;
 }
 productCards();
 msg('已匹配 '+n+' 款，'+(products.length-n)+' 张照片保留原资料，'+(rows.length-n)+' 行未找到照片。',n<products.length||n<rows.length);
};
all('#angles input').forEach(n=>n.onchange=productInfo);
function studioInfo(){
 return api('studio').then(r=>
  '画境 MCP 已连接\n\n'+(r.image?'✓ ':'未就绪　')+(r.imageHost||'请配置 AIS_IMAGE_BASE_URL')+' · image-2.6\n'+(r.video?'✓ ':'未就绪　')+'智谱 · CogVideoX-Flash\n\n只读取了画境本机的启用状态和模型配置，不验证账户余额或实时配额。');
}
$('showStudio').onclick=$('checkStudio').onclick=async()=>{
 const d=dialog('画境连接','check'),node=el('div','callout','正在检测本机画境…');d.append(node);
 try{node.textContent=await studioInfo()}catch(e){node.textContent=e.message}
 d.append(el('p','help','需要先启动你原来的画境。密钥留在画境内，本工具不要求粘贴密钥。'));
};
$('plan').onclick=async()=>{
 const b=$('plan');b.disabled=true;b.textContent='正在生成参考板…';
 try{
   const rows=(products.length?products:[blank]).map(({pic,preset,...rest})=>({...rest,id:pic?.id}));
   const result=await api('plan',{kind:'image',items:rows,model:model?.id,angles:all('#angles input:checked').map(i=>i.value)});
   plan=result;$('replan').hidden=false;showPlan(plan);
 }finally{b.disabled=false;b.textContent='生成本机计划'}
};
$('replan').onclick=()=>plan&&showPlan(plan);
$('cloud').onclick=async()=>videoForm(items[chosen]||await example());
function videoForm(chosenPhoto,initial='wrist'){
 const d=dialog('一张照片生成一条视频','video');
 const row=el('div','result'),im=el('img');im.src='/thumb/'+chosenPhoto.id;im.alt='首帧预览';
 const info=el('span');info.append(el('b','',chosenPhoto.name),el('small','','只用当前首帧，不会整批上传。'));
 row.append(im,info);
 const prompt=el('textarea');prompt.value=cfg.prompt;prompt.maxLength=512;
 const template=el('select');template.setAttribute('aria-label','动作提示词模板');
 const choices=[['wrist','转动手腕 · 手持商品',cfg.prompt],['lift','抬手举杯 · 橙花戒指第二次试拍',liftPrompt],['lower','放低杯子 · 橙花戒指第三次续拍',lowerPrompt]];
 if(initial==='easyLift'||initial==='easyTurn'){
   choices.unshift(['easyTurn','轻转手腕 · 沿用照片里的商品','固定镜头，一个连续的自然动作。画面里的人手腕向外轻转一点，慢慢停住，商品朝向镜头，原本的手势和手指位置不变。保持原图商品的轮廓、材质、颜色、数量和所有文字。人物、穿搭、环境和光线与照片一致，不添加饰品，不改变机位。'],
     ['easyLift','抬杯展示 · 沿用照片里的杯子与配饰','固定镜头，一个连续动作。画面中的人沿用照片里的握法，慢慢将手中的杯子从胸前抬到唇边，稍停。肩膀和头部尽量保持不动，手背略朝镜头。保留原图的杯子、衣袖、手指、配饰和佩戴位置，商品的颜色、形状和数量与照片一致，不增加戒指。背景和光线稳定，不切镜。']);
 }
 if(initial==='continue')choices.push(['continue','选帧续拍 · 自定义下一步动作','保持同一人物、商品、握法和机位，光线和背景稳定。手腕向外轻转，让商品正面朝向镜头，缓缓停住。一个连续镜头。']);
 for(const [v,k] of choices)template.append(new Option(k,v));
 const edits=new Map(choices.map(([k,,v])=>[k,v]));
 template.value=initial;prompt.value=edits.get(initial);
 let activePrompt=template.value;
 template.onchange=()=>{edits.set(activePrompt,prompt.value);activePrompt=template.value;prompt.value=edits.get(activePrompt)};
 d.append(row,el('p','help','动作提示词。此处直接使用整张原图，不套用本机选区、字幕、画幅或时长设置。建议选 3:4 竖图。'),template,prompt,
    el('div','callout','使用画境已配置的智谱 CogVideoX-Flash。实际配额以你的账户为准。动作、包装文字和手指可能改变。下一步仅在本机准备首帧。'),
    btn('预览首帧与提交内容',async e=>{const b=e.currentTarget;b.disabled=true;try{showPlan(await api('plan',{id:chosenPhoto.id,kind:'video',prompt:prompt.value}))}finally{b.disabled=false}},'primary'));
};
function showPlan(p){
 const video=p.kind==='video';
 const d=dialog(video?'核对视频计划':'核对组图计划 · '+p.tasks.length+' 个镜头','plan');
 const actions=el('div','buttonRow');
 actions.append(btn('打开本机计划',()=>folder(p.id)));
 if(!video)actions.append(link('镜头清单 CSV',src(p.id,'镜头清单.csv'),'镜头清单.csv'));
 else actions.append(link('动作提示词',src(p.id,'动作提示词.txt'),'动作提示词.txt'));
 if(p.files.includes('商品资料.csv'))actions.append(link('商品资料 CSV',src(p.id,'商品资料.csv'),'商品资料.csv'));
 d.append(el('p','help','已经保存到导出目录，尚未上传。展开可以检查实际参考图和提示词。'),actions);
 const boxes=[];
 const selected=()=>boxes.map((b,i)=>b.checked?i:-1).filter(i=>i>=0);
 const launch=btn('',()=>confirmCloud(p,selected()),'primary');
 const count=()=>{const n=selected().length;launch.disabled=active!==null||!n||n>12;launch.textContent=n>12?'每次最多确认 12 项':'下一步 · 确认提交 '+n+(video?' 条视频':' 张图')};
 if(!video&&p.tasks.length>1){
   const picks=el('div','buttonRow');
   picks.append(btn('只试第一张',()=>{boxes.forEach((c,i)=>c.checked=i===0);count()}),
    btn('选前 '+Math.min(12,p.tasks.length)+' 张',()=>{boxes.forEach((c,i)=>c.checked=i<12);count()}),
    btn('清空勾选',()=>{boxes.forEach(c=>c.checked=false);count()},'link'));
   d.append(picks);
 }
 p.tasks.forEach((task,i)=>{
   const div=el('div','planTask'),label=el('label'),input=el('input');input.type='checkbox';input.checked=i===0;input.onchange=count;
   boxes.push(input);label.append(input,el('b','',task.name));div.append(label);
   const more=el('details');more.open=i===0;
   more.append(el('summary','',task.reference?'参考图与提示词':'仅文字提示词'));
   if(task.reference){
     const url=src(p.id,task.reference),a=link('',url),im=el('img');im.src=url;im.alt='提交给画境的参考图';im.loading='lazy';a.append(im);more.append(a);
   }
   more.append(el('p','',task.prompt),btn('复制提示词',async e=>{const b=e.currentTarget;await navigator.clipboard.writeText(task.prompt);b.textContent='已复制'},'link'));
   div.append(more);d.append(div);
 });
 count();
 d.append(el('p','help',video?'此处只会选择智谱 Flash 模型。':'在画境中会按勾选数量逐个处理。大批量建议先选一款检查生成结果。'),launch);
}
async function confirmCloud(p,indices){
 if(!indices.length||indices.length>12)throw Error('请先核对勾选项。');
 const video=p.kind==='video';
 const provider=video?null:await api('studio');
 if(!video&&(!provider.image||!provider.imageHost))throw Error('请检查画境生图渠道及 AIS_IMAGE_BASE_URL。');
 const d=dialog('确认后才上传','confirm');
 const refCount=indices.filter(i=>p.tasks[i].reference).length;
 const intro=video?'将向智谱开放平台提交 1 个图生视频任务，包含当前首帧与提示词。仅使用 cogvideox-flash，不切换到付费模型。实际额度和规则以智谱账户为准。':
  '将通过画境向 '+provider.imageHost+' 提交 '+indices.length+' 个 image-2.6 生图任务，其中 '+refCount+' 项附带商品图或双图参考板。此渠道可能扣费，请先核对单张价格。';
 d.append(el('div','callout',intro),el('p','help',indices.map(i=>p.tasks[i].name).join('　/　')));
 const agree=el('label'),check=el('input');check.type='checkbox';
 agree.append(check,el('span','','我有权使用以上素材，同意把所选内容交给该服务处理，并已确认渠道与费用。'));
 const send=btn('确认提交 '+indices.length+' 项',async()=>{
   if(!check.checked)return;
   send.disabled=true;
   try{await submit({plan:p.id,selected:indices,count:indices.length,confirm:video?'SEND_VIDEO':'SEND_IMAGE'})}
   catch(e){fail(e);send.disabled=false}
 },'primary');
 send.disabled=true;
 check.onchange=()=>send.disabled=!check.checked;
 d.append(agree,send,btn('返回核对',()=>showPlan(p),'bare'));
}


function showResults(j){
 const d=dialog('任务结果 · '+j.done+' / '+j.total,'results');
 if(j.errors.length)d.append(el('div','callout',j.errors.join('\n')));
 const warnings=Array.from(new Set(j.rows.filter(x=>x[4]).map(x=>x[0]+' · '+x[4].replace(' 复用同一轻推成片。',''))));
 const actions=el('div','buttonRow');
 actions.append(btn('打开导出目录',()=>folder(j.id)));
 if(j.kind==='image'&&j.files.length>=3&&j.state!=='running'){
   actions.append(btn('用这批组图剪成 6 秒',()=>takeStudioBatch(j),'quiet'));
 }
 if(j.state!=='running')actions.append(link('结果清单',src(j.id,'结果清单.csv'),'结果清单.csv'));
 d.append(el('p','help',j.status+'　'+j.elapsed+' 秒　'+j.files.length+' 个文件'),actions);
 if(warnings.length)d.append(el('div','callout',warnings.slice(0,7).join('\n')+(warnings.length>7?'\n更多见结果清单。':'')));
 if(j.kind==='image'&&j.files.length)d.append(el('p','help','先核对商品、人物和印字。确认合格的图片可单独送去做本机微动。'));
 const list=el('div');d.append(list);let shown=0;
 const more=btn('再显示 8 个文件',fill,'quiet');
 function fill(){
  const next=j.files.slice(shown,shown+8);
  for(const name of next){
   const url=src(j.id,name),mp=name.endsWith('.mp4');
   const row=el('div','result'),media=el(mp?'video':'img');
   media.src=url;
   if(mp){media.controls=true;media.muted=true;media.loop=j.kind==='local';media.preload='metadata';media.playsInline=true}
   else{media.alt=name;media.loading='lazy'}
   const info=el('span');info.append(el('b','',name),link('查看原文件',url));
   row.append(media,info);
   if(j.kind==='video'&&mp){
     row.append(btn('选帧续拍',async e=>{
       const b=e.currentTarget;b.disabled=true;
       try{
         const r=await fetch(url);if(!r.ok)throw Error('读取结果失败，请重新导入视频。');
         const file=new File([await r.blob()],name,{type:'video/mp4'});
         dismiss();switchTab('action');switchAction('next');
         setNextSource('a',file);window.scrollTo(0,0);
       }finally{b.disabled=false}
     }));
   }
   if(j.kind==='image'){
     const use=el('div','buttonRow');
     use.append(btn('加入微动',async e=>{const b=e.currentTarget;const photo=await api('import-result',{job:j.id,name});addPhotos([photo]);b.textContent='已加入';b.disabled=true}),
       btn('配动作',async()=>{const pic=await api('import-result',{job:j.id,name});dismiss();switchTab('action');switchAction('kit');addReferences([pic]);window.scrollTo(0,0)}));
     row.append(use)
   }
   row.style.marginBottom='10px';list.append(row);
  }
  shown+=next.length;more.hidden=shown>=j.files.length;
 }
 fill();d.append(more);
 if(j.kind==='image')d.append(btn('查看微动素材',()=>{dismiss();switchTab('motion')},'primary'));
 if(j.kind==='image'&&plan)d.append(btn('返回组图计划',()=>showPlan(plan),'bare'));
}
function progressPanel(j){
 const d=dialog('任务进度','progress');
 const bar=el('progress');bar.id='jobBar';bar.max=1;
 const desc=el('b');desc.id='jobDesc';
 const actions=el('div','buttonRow');
 actions.append(btn('打开本批目录',()=>folder(j.id)),btn('停止后续处理',async e=>{const b=e.currentTarget;await api('stop',{id:j.id});b.textContent='已请求停止';b.disabled=true}));
 d.append(desc,bar,actions,el('p','help',j.kind==='local'?'可以关闭此弹窗，保持启动窗口开启。':'已发给画境的请求可能继续处理并计费。停止仅阻止队列继续提交。'));
 paintJob(j);
}
function paintJob(j){
 const caption=j.done+' / '+j.total+'　'+j.status;
 $('progress').hidden=false;
 $('progress').querySelector('span').textContent=caption;
 $('progress').querySelector('progress').value=j.progress;
 if($('jobDesc')&&openType==='progress'){$('jobDesc').textContent=caption;$('jobBar').value=j.progress}
}
let recentJob=null;
async function track(j,display=true){
 active=j.id;previous=j.id;recentJob=j;info();
 paintJob(j);if(display)progressPanel(j);
 try{
  while(j.state==='running'){
   await new Promise(r=>setTimeout(r,550));
   j=await api('job',{id:j.id});recentJob=j;paintJob(j);
  }
  active=null;info();$('progress').hidden=true;
  if(!$('panel').open||openType==='progress')showResults(j);else msg('处理完成，可从本次任务记录查看。');
 }catch(e){active=null;info();fail(e)}
}
$('progress').onclick=()=>{if(recentJob?.state==='running')progressPanel(recentJob);else if(recentJob)showResults(recentJob)};
async function submit(data){
 const j=await api('submit',data);track(j);
}
$('render').onclick=async()=>{
 if(active)return;
 $('render').disabled=true;
 try{
   const photos=items.length?items:[await example()];
   await submit({...settings(),photos});
 }finally{info()}
};
$('history').onclick=async()=>{
 const r=await api('state'),d=dialog('本次任务记录','history');
 if(!r.jobs.length)d.append(el('p','help','本次启动后还没有任务。已保存的历史文件请到「导出」查看。'));
 for(const job of r.jobs)d.append(btn(job.id,async()=>{const q=await api('job',{id:job.id});if(q.state==='running')progressPanel(q);else showResults(q)}));
 d.append(btn('打开全部导出目录',()=>folder('out'),'quiet'));
};
$('clearCache').onclick=()=>{
 const d=dialog('清除本机缓存');
 d.append(el('p','help','这会移除工坊中的照片副本、预览视频以及当前列表。保留原图、已导出的文件、组图计划和画境提交记录。'),
   btn('清除缓存副本',async()=>{if(quickBusy)return fail(Error('正在制作，请完成后再清理。'));await api('clear');items=[];model=null;products=[];productAt=0;plan=null;resetReferences();$('replan').hidden=true;showPhoto(-1);productCards();document.dispatchEvent(new Event('quick-clear'));dismiss();msg('已清理本机照片缓存。')},'primary'));
};
$('quit').onclick=async()=>{
 if(quickBusy)return msg('正在制作，请等当前任务完成。');
 await api('quit');
 $('player').pause();$('compareFilm').pause();$('actionFilm').pause();$('qFilm').pause();
 const d=dialog('微动工坊已退出');
 $('close').hidden=true;
 d.append(el('p','help','现在可以关闭此标签页。下次双击「启动微动工坊.cmd」继续。'));
};
async function init(){
 if(!layeredEnabled){
   mode='push';
   select('modes',document.querySelector('[data-mode="push"]'));
   $('all').checked=false;
   $('all').closest('label').hidden=true;
   for(const n of all('[data-mode="slide"],[data-mode="wrist"],[data-view="mask"]')){
     n.disabled=true;n.title='当前未启用分层';
   }
 }
 cfg=await api('state');
 blank={...cfg.presets.ring,preset:'ring'};
 productCards();drawList();initial();
 if(cfg.active)track(await api('job',{id:cfg.active}),false);
}
// Action panel is initialized after all shared helpers and listeners are ready.
const liftPrompt="固定机位，真实手机近拍，一个连续镜头。成年女生保持上身挺直，头和肩膀停在原位，微笑。她弯曲右肘，右手带着针织袖口和白瓷杯一起明显向上抬起，杯沿从胸前升到下唇，停半秒，再把杯子缓缓放回胸前。抬杯时手腕轻轻向外转，手背上的橙花朝向镜头。手指自然握住同一个杯子，中指上始终只有一枚五瓣橙花绿珠戒指。光线和背景稳定。";
const lowerPrompt="右手把白瓷杯从唇边缓缓向下移到胸前，露出微笑的嘴唇。成年女生放松右肘，握杯的手、白瓷杯和针织袖口一起向下移动，杯口渐渐回到水平，杯沿降到锁骨下方就稳稳停住。手背朝向镜头，中指上始终是同一枚橙色五瓣花绿珠戒指，手指自然握着杯子。头和肩膀保持原位。固定机位，窗边柔和自然光，真实生活近拍，一个连续镜头。";
const clips={
 six:['橙花戒指 · 动作加特写','6 秒 · 960 × 1280 · 有声','杯子离开唇边，切到手上的橙花','前 3 秒用正向循环的抬放动作，在握法变化前切到手部和单品。后两镜各约 1.5 秒。打开声音可听配乐，选「只用三张图」可比较静态素材。','橙花戒指_动作成片.mp4'],
 photos:['橙花戒指 · 只用三张图','6 秒 · 960 × 1280 · 有声','同一组照片，只在本机制作','手和杯子一起轻转，原有握姿保持不变。后两镜是手部近景和单品。选「动作加特写」看举杯的差别。两版共用配乐，均可按款导出。','橙花戒指_三图成片.mp4'],
 natural:['橙花戒指 · 自然抬放','7 秒 · 960 × 1280 · 无声','举到唇边，停一下，再放下','抬杯和放杯分两次生成，全部正放。本机调整速度、曝光和接点，用穿搭封面和手部近景修复五瓣花、白珠和绿珠。末尾杯柄和握法仍有变化。','橙花戒指_自然抬放.mp4'],
 band:['放杯时的戒指 · 修复前后','5.1 秒 · 同帧放大 · 无声','左边看原片，右边看本机修复','下面跟随手指放大同一处戒指。留意最后一秒原片的花瓣、白珠与暗色细线。右边用近景的材质还原串珠，边缘与珠数仍需实物核对。','橙花戒指_放杯修复前后.mp4'],
 flow:['橙花戒指 · 正向循环','4 秒 · 960 × 1280 · 无声','看杯沿和手腕走过不同的路线','两段动作都向前播放。截到手回到胸前，在接回开头的约半秒内对齐指节、杯沿和袖口并补帧。手背亮度仍有变化。','橙花戒指_自然抬放循环.mp4'],
 story:['窗边一口咖啡','11 秒 · 960 × 1280 · 有声','打开声音，看看四个镜头连起来的效果','开头举杯，中间两镜用单品和手部近景做窗光与运镜。约 6.7 秒回到放杯动作。配乐为自制电钢琴、贝斯与轻刷声。','橙花戒指_窗边一口咖啡.mp4'],
 vs:['旧循环与新续拍','4 秒 · 左右同播 · 无声','左边倒放，右边续拍','两边都是 4 秒，各自按动作调整节奏。留意后两秒，右边放杯时杯口转平，握法和嘴角随之改变。','橙花戒指_倒放与续拍对比.mp4'],
 lower:['第三次 · 放杯续拍','5.1 秒 · 960 × 1280 · 无声','从上一段举到嘴边的一帧出发','输入修复后的举杯帧和放杯提示词，使用智谱 CogVideoX-Flash。约 1.4 秒开始下放。这里保留模型原片，能看到花瓣、戒圈和杯柄的变化。','橙花戒指_第三次续拍_智谱原片.mp4'],
 lift:['抬杯短版 · 花心修复','3 秒 · 960 × 1280 · 无声','把封面的橙花带回抬杯镜头','在第二次原片中截取抬杯段，用原图追踪修复花瓣和白珠。111 帧均匹配，戒圈边缘仍有轻微变化。在「局部修复」点「载入抬杯短版」可复试。','橙花戒指_抬杯短版_花心修复.mp4'],
 macro:['抬杯 · 修复前后','3 秒 · 同帧放大 · 无声','左为原片，右为本机修复','下方放大了画面中同一处戒指。抬手最快时留意花心的白珠、五片花瓣和戒圈的连接处。','橙花戒指_抬杯修复前后.mp4'],
 loop:['抬杯循环 · 花心修复','4 秒 · 960 × 1280 · 无声','保留抬杯动作，倒放模拟回落','使用花心修复后的抬杯片段。在转向处放慢，后半段倒放，方便连续播放。可以保存 MP4 或 GIF。','橙花戒指_抬杯循环_花心修复.mp4'],
 round2:['第二次 · 抬手举杯','5.1 秒 · 960 × 1280 · 无声','同一张穿搭照，改了动作提示词','约 2.2 秒手和袖口开始抬起，3.3 秒杯沿贴近下唇。抬手时花瓣变糊，片尾戒指出画，杯子没有放下。由智谱 CogVideoX-Flash 单图生成。','橙花戒指_第二次抬杯_智谱原片.mp4'],
 duo:['两次原片同步对比','5.1 秒 · 同速播放 · 无声','左边低头，右边抬手','观察 2.14 至 3.32 秒的橙花。在原始 1280 像素画高下，左边上移约 20 像素，右边约 400 像素。两条均使用照片和文字，未做饰品修复。','橙花戒指_两次原片同步对比.mp4'],
 trim:['抬杯短版','3 秒 · 960 × 1280 · 无声','保留抬杯，剪去出画的结尾','截取第二条原片约 0.43 至 3.43 秒，按原速度播放。戒指全程在画面内，抬手时的花瓣模糊仍然可见。','橙花戒指_抬杯短版.mp4'],
 return:['抬杯往返循环','4 秒 · 960 × 1280 · 无声','用第二条原片剪成循环','抬杯来自生成的动作。放下杯子用了同一段画面倒放，在转向处放慢，便于循环播放。','橙花戒指_抬杯往返循环.mp4'],
 fix:['跟踪修复版','5.1 秒 · 960 × 1280 · 无声','单图生成，再修饰品','约 3.6 秒杯沿贴近嘴唇。主要动作是低头，手和杯子只小幅移动。花心取自原始封面，逐帧跟随戒指。这一条没有使用动作参考视频。','橙花戒指_花心跟踪修复.mp4'],
 edit:['窗边穿搭','8.6 秒 · 960 × 1280 · 有声','一组图剪成三镜头','前两镜处理照片的光影和景深，4.2 秒起是修过花心的举杯动作。打开播放器音量可以听到配乐。','橙花戒指_窗边穿搭_剪辑版.mp4'],
 sip:['智谱原片','5.1 秒 · 960 × 1280 · 无声','CogVideoX-Flash','用这一张虚构封面和文字生成。人物低头喝咖啡，花心有几帧变成亮点。视频保留了原始 AI 标识。','橙花戒指_举杯动作_智谱原片.mp4'],
 compare:['戒指细节','5.1 秒 · 同帧放大 · 无声','左为原片，右为修复','右边保留五瓣花和圆珠。修复取自同一角度的佩戴照，跟随手上原有的戒指。较大的翻腕和遮挡要单独处理。','橙花戒指_花心对比.mp4'],
 guide:['动作与轮廓','3.31 秒 · 控制素材 · 无声','左为输入片，右为提取的边缘','人物模型读取彩色视频。轻量流程读取右边的轮廓，能看出杯沿和手的位置，细珠却不完整。这是输入预览，未运行迁移模型。','橙花戒指_动作与轮廓.mp4'],
 film:['本机运镜','8 秒 · 1080 × 1440 · 无声','原来的三个静态镜头','只改变相机位置和景深。握杯的姿势保持不变，适合衔接单品和近景。','橙花戒指_三镜头微动.mp4'],
 cover:['穿搭封面','1086 × 1448 · PNG','用作首帧的照片','画境生成的虚构成年模特与商品。对照右手、中指和杯沿的位置，再看人物动作。','橙花戒指_01_穿搭封面.png']
};
let refItems=[],refIndex=-1,refVideo=null,refObjectURL='',prevClip='natural',lastMotion='natural',kitWorking=false;
const commonLook='保留佩戴图中的成年模特、原有服装与首饰，保持颜色、数量、材质和佩戴位置一致。背景和光线跟随原图，固定机位。';
function updateActionLink(id){
 const u=new URL(location.href);u.searchParams.set('clip',id);history.replaceState(null,'',u);
}
function soundState(){
 const f=$('actionFilm'),silent=f.muted||!f.volume;
 $('takeSound').textContent=silent?'听配乐':'静音';
 $('takeSound').setAttribute('aria-pressed',String(!silent));
}
$('actionFilm').addEventListener('volumechange',soundState);
$('takeSound').onclick=()=>{
 const f=$('actionFilm');
 if(f.muted||!f.volume){if(!f.volume)f.volume=.7;f.muted=false;if(f.paused)f.play().catch(()=>{})}
 else f.muted=true;
 soundState();
};
function takeMedia(url,isPhoto,title,spec,saveName='',offset=0){
 const f=$('actionFilm'),p=$('actionPhoto'),a=$('saveTake');
 $('takeSound').hidden=!['/sample/ring-six','/sample/ring-photos','/sample/ring-story','/sample/ring-edit'].includes(url);
 soundState();
 $('focusPhoto').hidden=true;
 f.pause();f.hidden=isPhoto;p.hidden=!isPhoto;
 $('takeTitle').textContent=title;$('takeSpec').textContent=spec;
 a.hidden=!saveName;a.download=saveName;a.href=url;a.textContent=isPhoto?'保存图片':'保存视频';
 f.onerror=null;f.onloadedmetadata=null;
 if(isPhoto){p.src=url;return}
 f.removeAttribute('poster');f.src=url;f.loop=true;
 if(url.startsWith('blob:'))f.onerror=()=>{$('takeSpec').textContent='当前浏览器无法播放，可继续尝试本机转码。'};
 if(offset>0)f.onloadedmetadata=()=>{if(offset<f.duration)f.currentTime=offset};
 if(tab==='action')f.play().catch(()=>{});
}
function switchAction(id){
 const kit=id==='kit',repair=id==='repair',next=id==='next';
 if(!kit&&!repair&&!next&&!Object.hasOwn(clips,id))id='natural';
 $('actionKit').hidden=!kit;$('repairKit').hidden=!repair;
 $('nextKit').hidden=!next;
 $('actionSamples').hidden=$('quickViews').hidden=kit||repair||next;
 select('actionSteps',kit?$('openKit'):repair?$('openRepair'):next?$('openNext'):$('openSamples'));
 updateActionLink(id);
 if(next){viewNextSource('a');return}
 if(repair){paintDetail();return}
 if(kit){
   drawRefList();
   if(refVideo)watchReference();
   else if(refIndex>=0)viewRefPhoto();
   else takeMedia('/sample/ring-frames',true,'示例 · 佩戴图与动作抽帧','从左至右为原始封面和动作的起点、中段、末尾。');
   return;
 }
 prevClip=id;
 const [title,spec,head,desc,file]=clips[id];
 const takeButton=document.querySelector('[data-take="'+id+'"]');
 select('takeList',takeButton);
 select('quickViews',document.querySelector('[data-quick="'+id+'"]'));
 if(id!=='cover')lastMotion=id;
 if(takeButton)$('olderTakes').open=$('olderTakes').contains(takeButton);
 const g=$('saveTakeGif'),past=['fix','sip','compare','edit','guide','film'].includes(lastMotion);
 const fixed=['lift','macro','loop'].includes(lastMotion);
 const [gifId,gifName,gifLabel]=lastMotion==='six'?['sixgif','动作成片','保存 6 秒 GIF']:
   lastMotion==='photos'?['photosgif','三图成片','保存 6 秒 GIF']:
   lastMotion==='natural'?['naturalgif','自然抬放','保存 7 秒 GIF']:
   ['story','flow','vs','lower','band'].includes(lastMotion)?['flowgif','自然抬放循环','保存 4 秒循环 GIF']:
   fixed?['loopgif','抬杯循环_花心修复','保存修复循环 GIF']:lastMotion==='return'?['returngif','抬杯往返循环','保存循环 GIF']:past?['gif','举杯预览','保存首次试拍 GIF']:['trimgif','抬杯短版','保存短版 GIF'];
 g.href='/sample/ring-'+gifId;g.download='橙花戒指_'+gifName+'.gif';g.textContent=gifLabel;
 $('takeName').textContent=head;$('takeNote').textContent=desc;
 $('originalWear').textContent=id==='cover'?'回到人物动作':'看原始封面';
 $('bandCompare').textContent=id==='band'?'回到完整动作':'放大看戒指';
 takeMedia('/sample/ring-'+id,id==='cover',title,spec,file);
}
function seeFrame(){
 if(tab==='action'&&window.matchMedia('(max-width:760px)').matches)document.querySelector('.actionViewer').scrollIntoView({block:'start'});
}
all('[data-take]').forEach(b=>b.onclick=()=>{switchAction(b.dataset.take);seeFrame()});
all('[data-quick]').forEach(b=>b.onclick=()=>switchAction(b.dataset.quick));
$('openSamples').onclick=()=>switchAction(prevClip);
$('makeKit').onclick=$('openKit').onclick=()=>{switchAction('kit');if(window.matchMedia('(max-width:760px)').matches)$('actionKit').scrollIntoView({block:'start'})};
$('liftPrompt').onclick=()=>{
 const d=dialog('抬杯与放杯 · 实测提示词');
 d.append(el('p','help','画境 · 智谱 CogVideoX-Flash。两次各用一张首帧和一段描述。可以分别查看、保存首帧或复制提示词。'));
 for(const [title,note,srcId,filename,value] of [
  ['01　抬杯','从穿搭封面生成。模型只完成了抬起的部分。','cover','01_穿搭封面.png',liftPrompt],
  ['02　放杯','从修复后的抬杯短版最后一帧续拍。只描述回落动作。','pickup','放杯首帧.jpg',lowerPrompt]
 ]){
   const area=el('textarea');area.readOnly=true;area.rows=5;area.value=value;area.setAttribute('aria-label',title+'提示词');
   const row=el('div','result'),im=el('img'),l=link('','/sample/ring-'+srcId);im.alt=title+'首帧';im.src=l.href;l.append(im);
   const header=el('span');header.append(el('b','',title),el('small','',note));
   row.append(l,header);
   const actions=el('div','buttonRow');
   actions.append(btn('复制提示词',async e=>{const b=e.currentTarget;try{await navigator.clipboard.writeText(value);b.textContent='已复制'}catch{area.focus();area.select();b.textContent='已选中，请复制'}},'quiet'),link('保存首帧',l.href,'橙花戒指_'+filename));
   d.append(row,area,actions);
 }
 d.append(link('下载放杯提示词和后期说明','/sample/ring-notes','橙花戒指_放杯续拍提示词.txt'));
};
$('originalWear').onclick=()=>{switchAction(prevClip==='cover'?lastMotion:'cover');seeFrame()};
$('bandCompare').onclick=()=>{switchAction(prevClip==='band'?'natural':'band');seeFrame()};
$('backShoot').onclick=()=>{switchTab('shoot');window.scrollTo(0,0)};
function viewRefPhoto(){
 const p=refItems[refIndex];if(!p)return;
 takeMedia('/thumb/'+p.id,true,p.name,'佩戴图预览 · '+p.w+' × '+p.h);
}
function drawRefList(){
 const list=$('refList');list.replaceChildren();
 refItems.forEach((p,i)=>list.append(photoRow(p,i===refIndex,()=>{
   refIndex=i;drawRefList();viewRefPhoto();
 },()=>{
   refItems.splice(i,1);
   refIndex=refItems.length?Math.min(refItems.length-1,refIndex-(i<refIndex?1:0)):-1;
   drawRefList();if(refIndex>=0)viewRefPhoto();else switchAction('kit');
 })));
 $('refLook').disabled=refIndex<0;$('refLook').value=refItems[refIndex]?.look||'';
 $('refWatch').disabled=!refVideo;
 $('movieName').textContent=refVideo==='demo'?'智谱举杯原片 · 点击更换':(refVideo?.name||'导入 MP4、MOV 或 WebM');
 $('buildRef').disabled=kitWorking||!refItems.length||!refVideo;
 $('buildRef').textContent=kitWorking?'正在本机转码和打包…':'本机导出动作参考包'+(refItems.length?' · '+refItems.length+' 张':'');
}
function addReferences(photos){
 const start=refItems.length;
 for(const pic of photos)if(!refItems.some(x=>x.id===pic.id)&&refItems.length<120)
   refItems.push({...pic,look:commonLook});
 if(start===refItems.length){msg('没有新增照片。最多可选 120 张不同的佩戴图。');return}
 refIndex=start;drawRefList();viewRefPhoto();
}
function watchReference(){
 if(!refVideo)return;
 const sample=refVideo==='demo';
 takeMedia(sample?'/sample/ring-sip':refObjectURL,false,sample?'举杯示例':refVideo.name,'输入视频 · 仅在本机预览','',Number($('refStart').value));
}
function changeMovie(f){
 if(refObjectURL){URL.revokeObjectURL(refObjectURL);refObjectURL=''}
 refVideo=f;if(f&&f!=='demo')refObjectURL=URL.createObjectURL(f);
 $('refStart').value=f==='demo'?1:0;
 drawRefList();watchReference();
}
function resetReferences(){
 refItems=[];refIndex=-1;
 resetNext();
 resetDetail();
 changeMovie(null);$('refMove').value='';$('kitStatus').hidden=true;
 if(tab==='action'&&!$('actionKit').hidden)switchAction('kit');
}
$('refLook').oninput=e=>{if(refItems[refIndex])refItems[refIndex].look=e.target.value};
attachDrop('refPhoto','refFiles',async fs=>addReferences(await importFiles(fs)));
attachDrop('refMovie','movieFile',fs=>{
 const f=fs[0];if(!f)return;
 if(!/\.(mp4|mov|webm|m4v)$/i.test(f.name)||f.size>160*1024*1024)return msg('请选不超过 160 MB 的 MP4、MOV 或 WebM。',true);
 changeMovie(f);
});
$('refUse').onclick=()=>items.length?addReferences(items):msg('在「照片微动」中添加照片，或直接导入多张佩戴图。');
$('refWatch').onclick=watchReference;$('refStart').onchange=watchReference;
$('refDemo').onclick=async()=>{
 const demo=await api('ring-sample',{key:'ring-cover'});
 if(refItems.some(i=>i.id!==demo.id)||refVideo&&refVideo!=='demo'){
  const d=dialog('载入举杯示例');
  d.append(el('p','help','这会替换当前动作表单里的素材和描述。已经导出的文件将保留。'),btn('替换当前表单',()=>{dismiss();fill()},'primary'));return
 }
 fill();
 function fill(){
  refItems=[{...demo,look:'成年女生穿奶白针织衫，右手中指仅一枚五瓣橙花戒指，白色圆珠花心，橄榄绿串珠。手边有白瓷杯。咖啡馆窗边，暖色自然光，近景。'}];refIndex=0;
  $('refMove').value='女生端着白瓷杯，微微低头，杯沿贴近下唇，停一下。手指自然握住杯子。';
  $('refAspect').value='3:4';changeMovie('demo');
 }
};
function showKitResult(q){
 const d=dialog('已整理 '+q.count+' 张佩戴图 · 未提交生成','reference');
 if(q.pairs)d.append(el('div','callout',q.pairs+' 份任务配置已校验。每张图分别对应彩色动作和轮廓视频，已检查文件、批次、连线和帧率。'));
 d.append(el('p','help','先核对第一张佩戴图与动作的起点、中段、末尾，再看视频右侧的轮廓。两套工作流都需要另备模型。'));
 if(q.warnings.length)d.append(el('div','callout',q.warnings.join('\n')));
 const shot=el('img','refSheet');shot.src=src(q.id,'图与动作.jpg');shot.alt='佩戴图和动作抽帧';
 const film=el('video','refSheet');film.controls=true;film.src=src(q.id,'动作与轮廓.mp4');film.muted=true;film.loop=true;film.playsInline=true;
 const actions=el('div','buttonRow'),save=link('保存动作参考包',src(q.id,'动作参考包.zip'),'动作参考包.zip');
 save.removeAttribute('target');
 actions.append(btn('打开本批目录',()=>folder(q.id)),save);
 if(q.pairs){
   const manifest=link('保存配对清单',src(q.id,'motion_inputs.json'),'motion_inputs.json');
   manifest.removeAttribute('target');actions.append(manifest);
 }
 d.append(actions,shot,film,el('p','help','把包内 input 文件放进 ComfyUI/input。先拖入 workflow 里的 05_001 人物动作或 06_001 轮廓控制。批量步骤见「先读我」。'));
 film.play().catch(()=>{});
}
async function localVideoTask(data,file){
 const bytes=new TextEncoder().encode(JSON.stringify(data)),len=new ArrayBuffer(4);new DataView(len).setUint32(0,bytes.length);
 const body=new Blob([len,bytes,...(data.sample||!file?[]:[file])],{type:'application/octet-stream'});
 const r=await fetch('/api/reference',{method:'POST',headers:{'X-Local-Token':token},body});
 const result=await r.json();if(!r.ok)throw Error(result.error||'本机处理失败。');
 return result;
}
$('buildRef').onclick=async()=>{
 if(kitWorking||!refItems.length||!refVideo)return;
 const start=Number($('refStart').value),motion=$('refMove').value.trim();
 if(!Number.isFinite(start)||start<0||start>3600)return msg('请检查视频起点。',true);
 if(!motion)return msg('请补充参考片的动作描述。',true);
 const missing=refItems.findIndex(i=>!i.look.trim());
 if(missing!==-1){refIndex=missing;drawRefList();viewRefPhoto();return msg('请补充当前照片的商品和外观。',true)}
 const sample=refVideo==='demo';
 const data={sample,ext:sample?'':refVideo.name.slice(refVideo.name.lastIndexOf('.')).toLowerCase(),motion,start,ratio:$('refAspect').value,photos:refItems.map(({id,look})=>({id,look}))};
 kitWorking=true;drawRefList();
 const s=$('kitStatus');s.hidden=false;s.textContent='正在本机截取动作、提取轮廓并核对工作流。';
 try{
   const result=await localVideoTask(data,refVideo);
   s.replaceChildren(btn('查看上次任务包 · '+result.count+' 张',()=>showKitResult(result),'link'));
   if(tab==='action'&&!$('actionKit').hidden&&!$('panel').open)showKitResult(result);else msg('动作参考包已保存到导出目录。');
 }catch(e){s.textContent=e.message;fail(e)}
 finally{kitWorking=false;drawRefList()}
};
// Local detail tracking uses a still and only the short film made from that still.
let dtPhoto=null,dtMovie=null,dtCenter=null,dtImg=null,dtBusy=false;
const focusC=$('focusPhoto');
function detailState(){
 $('doRepair').disabled=dtBusy||!dtPhoto||!dtMovie||!dtCenter;
 $('doRepair').textContent=dtBusy?'正在跟踪每一帧…':'跟踪并修复这条视频';
 $('detailImage').querySelector('span').textContent=dtPhoto?dtPhoto.name:'1　导入原始首帧照片';
 $('detailVideo').querySelector('span').textContent=dtMovie==='trim'?'橙花戒指 · 第二次抬杯短版':dtMovie==='demo'?'橙花戒指 · 第一次原片':dtMovie?.name||'2　导入同图生成的单镜头短片';
 $('radiusNum').textContent=$('detailRadius').value+'%';
 $('detailFocus').disabled=!dtPhoto;
}
function resetDetail(){
 dtPhoto=dtMovie=dtCenter=dtImg=null;$('detailStatus').textContent='';
 if(!$('repairKit').hidden)paintDetail();
}
function setDetailPhoto(pic){
 dtPhoto=pic;dtCenter=null;
 const im=new Image();dtImg=im;
 im.onload=()=>{if(dtImg===im&&!$('repairKit').hidden)paintDetail()};
 im.src='/thumb/'+pic.id;detailState();
}
function paintDetail(){
 detailState();
 if($('repairKit').hidden)return;
 if(!dtPhoto||!dtImg?.naturalWidth){
  takeMedia('/sample/ring-cover',true,'首帧示意','先导入首帧照片，或载入一条举杯示例。');return
 }
 $('actionFilm').pause();$('actionFilm').hidden=true;$('actionPhoto').hidden=true;$('saveTake').hidden=true;$('takeSound').hidden=true;
 $('takeTitle').textContent=dtPhoto.name;$('takeSpec').textContent='点击饰品中心，方向键可微调位置。';
 focusC.hidden=false;
 const w=focusC.width=dtImg.naturalWidth,h=focusC.height=dtImg.naturalHeight,ctx=focusC.getContext('2d');
 ctx.drawImage(dtImg,0,0);
 if(dtCenter){
  const x=dtCenter[0]*w,y=dtCenter[1]*h,r=Number($('detailRadius').value)*Math.min(w,h)/100;
  ctx.beginPath();ctx.arc(x,y,r,0,Math.PI*2);
  ctx.lineWidth=Math.max(4,w*.006);ctx.strokeStyle='#0e372ec7';ctx.stroke();ctx.lineWidth=Math.max(2,w*.003);ctx.strokeStyle='#fff';ctx.stroke();
  ctx.fillStyle='#fff';ctx.beginPath();ctx.arc(x,y,Math.max(1,w*.0027),0,Math.PI*2);ctx.fill();
 }
}
focusC.onclick=e=>{
 const box=focusC.getBoundingClientRect(),s=Math.min(box.width/focusC.width,box.height/focusC.height);
 const x=(e.clientX-box.left-box.width/2)/(s*focusC.width)+.5,y=(e.clientY-box.top-box.height/2)/(s*focusC.height)+.5;
 if(x<=0||y<=0||x>=1||y>=1)return;
 dtCenter=[x,y];paintDetail();
};
focusC.onkeydown=e=>{
 const a={ArrowLeft:[-1,0],ArrowRight:[1,0],ArrowUp:[0,-1],ArrowDown:[0,1]}[e.key];
 if(!a)return;e.preventDefault();
 dtCenter=(dtCenter||[.5,.5]).map((n,i)=>Math.min(1,Math.max(0,n+a[i]*(e.shiftKey ? .008 : .0015))));
 paintDetail();
};
$('openRepair').onclick=()=>switchAction('repair');
$('repairDemo').onclick=()=>chooseDetailDemo('demo');
$('repairLift').onclick=()=>chooseDetailDemo('trim');
async function chooseDetailDemo(which){
 if(dtBusy)return;
 if((dtMovie&&typeof dtMovie!=='string')||dtPhoto&&dtPhoto.name!=='橙花戒指_01_穿搭封面.png'){
  const d=dialog('试用举杯示例');d.append(el('p','help','示例会替换当前选区和已选择的文件。已导出的文件会保留。'),btn('载入示例',async()=>{dismiss();await exampleDetail(which)},'primary'));return
 }
 await exampleDetail(which);
}
async function exampleDetail(which){
 const p=await api('ring-sample',{key:'ring-cover'});
 setDetailPhoto(p);dtMovie=which;dtCenter=[.5875,.43515];$('detailRadius').value=which==='trim'?5.7:3.8;paintDetail();seeFrame();
}
attachDrop('detailImage','detailImageFile',async list=>{const [p]=await importFiles(list.slice(0,1));if(p){setDetailPhoto(p);seeFrame()}});
attachDrop('detailVideo','detailVideoFile',list=>{
 const f=list[0];if(!f)return;
 if(!/\.(mov|mp4|m4v)$/i.test(f.name)||f.size>160*1024*1024)return msg('请选不超过 160 MB 的 MP4 或 MOV。',true);
 dtMovie=f;detailState();
});
$('detailFocus').onclick=()=>{paintDetail();seeFrame()};
$('detailRadius').oninput=paintDetail;
function detailResult(r){
 const wrap=dialog('局部修复 · '+r.tracked+' / '+r.frames+' 帧匹配','local-detail');
 const film=el('video','refSheet');film.muted=true;film.playsInline=true;film.loop=true;film.controls=true;
 film.src=src(r.id,'跟踪修复.mp4');const shot=el('img','refSheet');shot.src=src(r.id,'局部对比.jpg');shot.alt='首、中、末帧对比';
 const tools=el('div','buttonRow'),dl=link('保存无声 MP4',film.src,'跟踪修复.mp4');dl.removeAttribute('target');
 tools.append(btn('打开本批目录',()=>folder(r.id)),dl);
 wrap.append(tools,film,el('p','help','下图从上到下为起点、中间、末尾。左边是输入，右边是修复。匹配数只说明跟踪通过了检查，仍要回看有没有滑动。'),shot);
 film.play().catch(()=>{});
}
$('doRepair').onclick=async()=>{
 if(dtBusy||!dtPhoto||!dtMovie||!dtCenter)return;
 dtBusy=true;detailState();
 const s=$('detailStatus');s.textContent='本机正在检查首帧和跟踪位置，导出时会保留视频原画幅。';
 const sample=dtMovie==='demo'||dtMovie==='trim',meta={task:'detail',sample,sampleClip:sample?dtMovie:undefined,ext:sample?'':dtMovie.name.slice(dtMovie.name.lastIndexOf('.')).toLowerCase(),center:dtCenter,radius:Number($('detailRadius').value)/100,photo:dtPhoto.id};
 try{
  const r=await localVideoTask(meta,dtMovie);
  s.replaceChildren(btn('查看上次修复 · '+r.tracked+' 帧匹配',()=>detailResult(r),'link'));
  if(tab==='action'&&!$('repairKit').hidden&&!$('panel').open)detailResult(r);else msg('局部修复已完成。');
 }catch(e){s.textContent=e.message;fail(e)}
 finally{dtBusy=false;detailState()}
};
// A frame or an MP4 pair stays on this machine until a separate, confirmed video submission.
const sources={a:null,b:null};
let nextSide='a',cutTime=0,nextWorking=false,batchRows=[],batchBusy=false,batchStop=false,reelBusy=false;
const firstFilm=$('actionFilm');
const canPick=()=>nextSide==='a'&&!!sources.a&&!firstFilm.hidden&&!firstFilm.seeking&&firstFilm.readyState>=2&&firstFilm.src===new URL(sources.a.url,location.href).href;
const isJoining=()=>nextWorking||batchBusy||reelBusy;
function nextState(){
 for(const k of ['a','b']){
   const id=k==='a'?'firstMovie':'nextMovie';
   $(id).querySelector('span').textContent=sources[k]?.name||(k==='a'?'1　选择第一段视频':'3　选择已有的续拍视频');
   $(id).disabled=isJoining();
 }
 for(const id of ['cutPrev','cutNext','firstCut','saveStill','planNext','useNow']){
   const seekable=id==='firstCut'||id==='cutPrev'||id==='cutNext';
   $(id).disabled=isJoining()||(seekable?(!sources.a||nextSide!=='a'||!Number.isFinite(firstFilm.duration)):!canPick());
 }
 $('showFirst').disabled=!sources.a;$('showNext').disabled=!sources.b;
 $('autoJoin').disabled=isJoining();
 $('joinNow').disabled=isJoining()||!sources.a||!sources.b;
 $('joinNow').textContent=nextWorking?'正在本机拼接…':'在本机拼接两段';
 $('joinBatch').textContent=batchBusy?'查看批量进度':'批量配对';
 $('nextExample').disabled=isJoining();
 $('cutLabel').textContent=sources.a?cutTime.toFixed(3)+' 秒':'尚未选帧';
}
function clearSource(k){
 if(sources[k]?.url.startsWith('blob:'))URL.revokeObjectURL(sources[k].url);
 sources[k]=null;
}
function resetNext(){
 clearSource('a');clearSource('b');cutTime=0;
 $('autoJoin').checked=true;$('joinInfo').replaceChildren();
 if(!$('nextKit').hidden)viewNextSource('a');
}
function viewNextSource(k){
 nextSide=k;
 const source=sources[k];
 if(!source){
   takeMedia('/sample/ring-pickup',true,'续拍起点 · 杯沿靠近嘴唇','载入示例，或导入你自己的前段视频。');
   nextState();return
 }
 takeMedia(source.url,false,source.name,k==='a'?'可在播放器中暂停，再点「取播放位置」。':'正在预览续拍。点「预览前段」可重新选帧。');
 const v=firstFilm;
 v.loop=false;
 const expected=new URL(source.url,location.href).href;
 v.onerror=()=>{
   if(v.src!==expected)return;
   $('takeSpec').textContent='浏览器无法预览这段视频。可试自动拼接，选帧请先转为 H.264 MP4。';
   nextState();
 };
 v.onloadedmetadata=()=>{
   if(v.src!==expected||$('nextKit').hidden||nextSide!==k)return;
   if(k==='a'&&Number.isFinite(v.duration)){
     const range=$('firstCut');range.max=String(Math.max(v.duration-.001,0));
     cutTime=Math.min(cutTime<0?+range.max:cutTime,+range.max);
     range.value=cutTime;
     v.pause();v.currentTime=cutTime;
   }
   nextState();
 };
 if(k==='a')v.pause();
 nextState();
}
for(const name of ['loadeddata','seeked','seeking','canplay','error']){
 firstFilm.addEventListener(name,()=>{if(!$('nextKit').hidden)nextState()});
}
function validMovie(file){
 return file&&/\.(mp4|mov|m4v)$/i.test(file.name)&&file.size>0&&file.size<=160*1024*1024;
}
function setNextSource(k,file){
 if(!file||isJoining())return;
 if(!validMovie(file))return msg('请选 160 MB 以内的 MP4、MOV 或 M4V。',true);
 if(k==='a'){
   cutTime=-1;
   $('autoJoin').checked=true;
 }
 if(sources[k==='a'?'b':'a']?.demo)clearSource(k==='a'?'b':'a');
 clearSource(k);
 sources[k]={file,name:file.name,url:URL.createObjectURL(file)};
 $('joinInfo').replaceChildren();viewNextSource(k);seeFrame();
}
function loadNextDemo(){
 resetNext();cutTime=-1;
 sources.a={demo:true,name:'前段 · 抬杯修复版',url:'/sample/ring-lift'};
 sources.b={demo:true,name:'续拍 · 放杯原片',url:'/sample/ring-lower'};
 viewNextSource('a');seeFrame();
}
$('openNext').onclick=$('goNext').onclick=()=>{switchAction('next');seeFrame()};
$('nextExample').onclick=()=>{
 if(isJoining())return;
 if(sources.a?.file||sources.b?.file){
   const d=dialog('使用抬杯与放杯示例');
   d.append(el('p','help','这会替换此页选择的视频，原文件和已导出的成片会保留。'),btn('载入示例',()=>{dismiss();loadNextDemo()},'primary'));
 }else loadNextDemo();
};
attachDrop('firstMovie','firstMovieFile',files=>setNextSource('a',files[0]));
attachDrop('nextMovie','nextMovieFile',files=>setNextSource('b',files[0]));
$('showFirst').onclick=()=>{viewNextSource('a');seeFrame()};
$('showNext').onclick=()=>{viewNextSource('b');seeFrame()};
function scrub(sec){
 if(nextSide!=='a'||!Number.isFinite(firstFilm.duration))return;
 firstFilm.pause();
 cutTime=Math.max(0,Math.min(sec,+$('firstCut').max));
 $('firstCut').value=cutTime;
 $('autoJoin').checked=false;
 firstFilm.currentTime=cutTime;nextState();
}
$('firstCut').oninput=e=>scrub(Number(e.target.value));
$('useNow').onclick=()=>scrub(firstFilm.currentTime);
$('cutPrev').onclick=()=>scrub(cutTime-.034);
$('cutNext').onclick=()=>scrub(cutTime+.034);
async function pickStill(){
 const v=firstFilm;
 if(!canPick()||!v.videoWidth)throw Error('请等画面停稳，再选这一帧。');
 v.pause();
 cutTime=v.currentTime;$('firstCut').value=cutTime;
 const canvas=el('canvas');
 const ratio=Math.min(1,3000/Math.max(v.videoWidth,v.videoHeight));
 canvas.width=Math.round(v.videoWidth*ratio);canvas.height=Math.round(v.videoHeight*ratio);
 canvas.getContext('2d',{alpha:false}).drawImage(v,0,0,canvas.width,canvas.height);
 nextState();
 const blob=await new Promise(resolve=>canvas.toBlob(resolve,'image/jpeg',.97));
 if(!blob)throw Error('提取首帧失败，请用普通 MP4。');
 return new File([blob],'续拍首帧_'+Math.round(cutTime*1000)+'ms.jpg',{type:'image/jpeg'});
}
$('saveStill').onclick=async()=>{
 const file=await pickStill(),url=URL.createObjectURL(file),a=link('保存这帧',url,file.name);
 a.removeAttribute('target');a.click();setTimeout(()=>URL.revokeObjectURL(url),30000);
};
$('planNext').onclick=async e=>{
 const b=e.currentTarget;b.disabled=true;
 try{
   const demo=sources.a?.demo;
   const file=await pickStill(),photo=await api('upload',{},file);
   videoForm(photo,demo?'lower':'continue');
 }finally{nextState()}
};
async function joinFiles(a,b,cut=null,pairLabel){
 if(a.demo&&b.demo)return localVideoTask({task:'join',sample:true,cut});
 if(!(validMovie(a.file)&&validMovie(b.file))||a.file.size+b.file.size>160*1024*1024)throw Error('每组请选两个 MP4 或 MOV，合计不超过 160 MB。');
 const ext=file=>file.name.slice(file.name.lastIndexOf('.')).toLowerCase();
 return localVideoTask({task:'join',firstSize:a.file.size,firstExt:ext(a.file),nextExt:ext(b.file),cut,pairLabel},new Blob([a.file,b.file]));
}
function joinedResult(info){
 const prefix=info.pairLabel?info.pairLabel+'_':'';
 const d=dialog((info.pairLabel||'正向拼接')+' · '+info.duration.toFixed(2)+' 秒','joined'),v=el('video','refSheet');
 firstFilm.pause();
 v.src=src(info.id,info.files[0]);v.controls=v.playsInline=v.muted=true;
 const actions=el('div','buttonRow'),pic=el('img','refSheet');
 pic.src=src(info.id,info.files[1]);pic.alt='左为前段接点，中为续拍原帧，右为校色结果';
 if(info.pairLabel)actions.append(btn('返回批量列表',()=>{v.pause();batchPanel()},'link'));
 actions.append(btn('打开目录',()=>folder(info.id)),link('保存 MP4',v.src,prefix+'正向拼接.mp4'),link('保存接点首帧',src(info.id,info.files[2]),prefix+'续拍首帧.jpg'));
 if(info.warnings.length)d.append(el('div','callout',info.warnings.join('\n')));
 d.append(el('p','help','前段取到 '+info.seconds.toFixed(3)+' 秒，接点补 '+info.transition+' 帧，全片 '+info.frames+' 帧。请回看接点和手指，自动拼接不会修改饰品。'),actions,v,el('p','help','从左到右依次为前段接点、续拍原帧、续拍校色后。'),pic);
 v.play().catch(()=>{});
}
$('joinNow').onclick=async()=>{
 if(isJoining()||!sources.a||!sources.b)return;
 const status=$('joinInfo'),cut=$('autoJoin').checked?null:cutTime;
 nextWorking=true;nextState();firstFilm.pause();
 status.textContent='正在本机对齐画面并编码，原文件不会被改写。';
 try{
   const info=await joinFiles(sources.a,sources.b,cut);
   status.replaceChildren(btn('查看拼接结果 · '+info.duration.toFixed(2)+' 秒',()=>joinedResult(info),'link'));
   if(tab==='action'&&!$('nextKit').hidden&&!$('panel').open)joinedResult(info);
   else msg('正向拼接已保存在导出目录。');
 }catch(e){status.textContent=e.message;fail(e)}
 finally{nextWorking=false;nextState()}
};
function pairFiles(files){
 const pairs=new Map(),errors=[];
 for(const file of files){
   const m=file.name.match(/^(.+)_(前段|续拍)\.(?:mp4|m4v|mov)$/i);
   if(!m||!validMovie(file)){errors.push(file.name+' · 请选择符合命名规则的短片。');continue}
   const name=m[1],slot=m[2]==='前段'?'a':'b';
   if(!pairs.has(name))pairs.set(name,{name});
   const p=pairs.get(name);
   if(p[slot]){p.invalid=true;errors.push(name+' · 同名片段重复，请分开处理。')}
   else p[slot]={file};
 }
 const rows=[];
 for(const p of pairs.values()){
   if(p.invalid)continue;
   if(!p.a||!p.b){errors.push(p.name+' · 缺'+(p.a?'续拍':'前段'));continue}
   if(p.a.file.size+p.b.file.size>160*1024*1024){errors.push(p.name+' · 超过 160 MB');continue}
   rows.push(p);
 }
 return {rows,errors};
}
let pairIssues=[];
function pairSheet(rows,issues){
 return [['款名','前段文件','续拍文件','状态','接点（秒）','成片（秒）','导出目录下的文件','备注'],
   ...rows.map(p=>{
     const q=p.result;
     return [p.name,p.a.file.name,p.b.file.name,q?'已完成':p.error?'失败':p.running?'处理中':'待处理',
       q?.seconds,q?.duration,q?q.id+'/'+q.files[0]:'',p.error||q?.warnings.join(' ')||''];
   }),...issues.map(reason=>['','','','跳过','','','',reason])];
}
function batchPanel(){
 const d=dialog('批量配对 · 仅在本机处理','next-batch');
 const picker=el('input');picker.type='file';picker.multiple=true;picker.accept='.mp4,.m4v,.mov';picker.hidden=true;
 const help=el('p','help','同一款用相同的名称，加上下划线和“前段”或“续拍”。例如 橙花_前段.mp4 和 橙花_续拍.mp4。选择多组文件后，逐组自动找接点、调亮度并拼接。每组会在导出目录单独保存。');
 const choose=btn('选择多组视频',()=>picker.click()),start=btn('开始本机拼接',runPairs,'primary');
 const stop=btn('完成当前组后停止',()=>{batchStop=true;stop.disabled=true;stop.textContent='正在完成当前组…'},'quiet');
 const count=el('p','help'),items=el('div','joinRows'),notes=el('div','callout');
 const report=btn('保存配对清单 CSV',()=>saveCSV(pairSheet(batchRows,pairIssues),'配对清单.csv'),'link');
 const foot=el('div','buttonRow');
 foot.append(btn('打开导出目录',()=>folder('out'),'link'),report);
 d.append(help,picker,choose,notes,count,start,stop,items,foot);
 picker.onchange=()=>{
   if(!picker.files.length||isJoining())return;
   const {rows,errors}=pairFiles(picker.files);batchRows=rows;pairIssues=errors;picker.value='';render();
 };
 function render(){
   if(openType!=='next-batch'||!d.contains(items))return;
   const pending=batchRows.filter(p=>!p.result&&!p.error);
   report.hidden=!batchRows.length&&!pairIssues.length;
   choose.disabled=isJoining();start.disabled=isJoining()||!pending.length;
   stop.hidden=!batchBusy;stop.disabled=batchStop;stop.textContent=batchStop?'正在完成当前组…':'完成当前组后停止';
   start.hidden=batchBusy||!pending.length;start.textContent='本机拼接 '+pending.length+' 组';
   count.textContent='配对 '+batchRows.length+' 组，已完成 '+batchRows.filter(p=>p.result).length+' 组，失败 '+batchRows.filter(p=>p.error).length+' 组。';
   notes.hidden=!pairIssues.length;notes.textContent=pairIssues.slice(0,10).join('\n')+(pairIssues.length>10?'\n另有 '+(pairIssues.length-10)+' 条未匹配。':'');
   items.replaceChildren();
   for(const p of batchRows){
      const row=el('div');row.append(el('b','',p.name),el('small','',p.a.file.name+'　＋　'+p.b.file.name));
      if(p.result){
        const q=p.result;
        row.append(link('保存 '+q.duration.toFixed(2)+' 秒 MP4',src(q.id,q.files[0]),p.name+'_正向拼接.mp4'),el('small','',q.warnings.join(' ')||'接在前段 '+q.seconds.toFixed(3)+' 秒处。'),btn('查看接点',()=>joinedResult(q),'link'));
      }else row.append(el('small','',p.error||(p.running?'正在拼接…':'待处理')));
      items.append(row);
   }
 }
 batchPanel.refresh=render;render();
}
async function runPairs(){
 if(isJoining())return;
 const pending=batchRows.filter(p=>!p.result&&!p.error);
 if(!pending.length)return;
 batchBusy=true;batchStop=false;nextState();
 try{
   for(const p of pending){
     if(batchStop)break;
     p.running=true;batchPanel.refresh();
     try{p.result=await joinFiles(p.a,p.b,null,p.name)}
     catch(e){p.error=e.message||'未能拼接此组。'}
     finally{p.running=false;batchPanel.refresh()}
   }
 }finally{
   batchBusy=false;nextState();batchPanel.refresh();
   msg('批量拼接已完成 '+batchRows.filter(p=>p.result).length+' 组。可在「批量配对」中查看。');
 }
}
$('joinBatch').onclick=batchPanel;
const initialQuery=new URLSearchParams(location.search);
const startView=initialQuery.get('tab')||(initialQuery.has('clip')||initialQuery.get('make')==='1'?'action':'quick');
switchTab(['motion','shoot','compare','action','quick'].includes(startView)?startView:'quick');
init().catch(fail);
