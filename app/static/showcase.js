'use strict';
const byId=id=>document.getElementById(id);
const embedded=JSON.parse(byId('embedded').textContent);
const standalone=Object.keys(embedded).length>0;
const asset=file=>standalone?embedded[file]:'/show-assets/'+file;
const player=byId('film'), picture=byId('picture'), keys=['ring','oil','takes','print','control'];
const txt=(id,s)=>{byId(id).textContent=s};
const cases=[
 {label:'饰品佩戴',name:'窗边的橙花',d:'举杯时，橙色小花也跟着抬起。切到指间和白瓷碟上的近景，看清五片花瓣和一圈橄榄绿。',dt:10,info:'佩戴照与两段举放动作，穿插手部和静物近景',id:'ring',mini:['举杯','佩戴','单品','放杯'],times:[0,2.5,4.8,7],title:'01_窗边的橙花.mp4'},
 {label:'手持护理',name:'树影里的身体油',d:'手腕慢慢转过树影，瓶底透出一抹琥珀色。对照照片修复三行小字，保留玻璃上移动的反光。',dt:6,info:'手持照片与一段翻腕动作，局部修复瓶身字样',id:'oil',mini:['入画','微转','透光','回正'],times:[0,1.16,3.10,5.16],title:'02_树影里的身体油.mp4'},
 {label:'举杯动作复核',name:'哪一条手在动？',d:'三条旧试片同时播放。左边是低头，中间是抬手，右边是续拍放杯。观察绿色曲线和戒指的位置。',dt:189/37,info:'智谱原片 · 第三条起点不同',id:'takes',title:'举杯与放杯_同屏.mp4',seek:125/37,head:'净上移约 10 像素和 324 像素',note:'比较前两条从开头到 3.38 秒的橙色花饰位置。原片高 1280 像素。选第二条，在花饰靠近画面上沿前切镜。位移只用于选片。',shape:'1200/822'},
 {label:'瓶身文字复核',name:'把 50 mL 看清楚',d:'右上是生成时变形的小字，右下是原照片的字样随瓶身回贴后的结果。左边是完整画面。',dt:189/37,info:'同一时间和动作 · OpenCV 跟踪修复',id:'print',title:'瓶身字样_同帧对照.mp4',seek:27/37,head:'已复核 189 帧',note:'用上两行字跟踪，按原图修复三行。只测过这个虚构瓶身。大角度旋转、手指遮挡或包装变化时，需要重新核对。',shape:'1200/848'},
 {label:'动作模板',name:'一段动作，多款佩戴图',d:'把角度相近的佩戴图放在同一批，配一段有权使用的动作视频。先核对一款的握姿、饰品和裁切，再决定是否做整批。',dt:53/16,info:'左为动作视频，右为轮廓输入',id:'control',title:'橙花戒指_动作参考包.zip',seek:45/16,head:'每张图对应两条工作流',note:'Wan-Animate-2 接收彩色动作片，Wan VACE 接收轮廓。示例包可以离线检查。两条路线尚未执行模型推理。',shape:'3/2'}
];
let index=0, item=cases[0], isStill=false,pending=null;
const modes=[...document.querySelectorAll('[data-mode]')],picks=[...document.querySelectorAll('[data-pick]')];
function btn(el,v){el.setAttribute('aria-pressed',String(v))}
function mode(){return index<2?'work':index<4?'review':'process'}
function stamp(t){return (Math.max(0,t)||0).toFixed(2)+' s'}
function toggleStill(flag){
  isStill=flag;
  if(flag)player.pause();
  picture.hidden=!flag; player.hidden=flag;
  if(mode()==='work'){btn(byId('original'),flag);txt('original',flag?'返回成片':'查看原图')}
  tick();
}
function tick(){
  const t=Number.isFinite(player.currentTime)?player.currentTime:0;
  const paused=player.paused||player.ended||isStill;
  txt('playText',paused?(mode()==='work'?'播放成片':mode()==='review'?'播放对照':'播放输入'):'暂停');
  byId('play').firstElementChild.textContent=paused?'▶':'Ⅱ';
  txt('time',isStill?'PHOTO':stamp(t)+' / '+item.dt.toFixed(2)+' s');
  txt('legend',isStill?'静态输入照片':mode()==='work'?'3:4   ·   原创配乐   ·   '+item.dt+' 秒':item.info);
  if(item.times){let active=0;item.times.forEach((v,i)=>{if(t+.005>=v)active=i});
    [...byId('shots').children].forEach((b,i)=>b.setAttribute('aria-current',String(!isStill&&i===active)));}
}
function seek(t){
  player.pause();toggleStill(false);pending=t;
  if(player.readyState>=1){player.currentTime=t;pending=null}
  tick();
  const area=byId('media'),bounds=area.getBoundingClientRect();
  if(bounds.top<0||bounds.bottom>window.innerHeight)area.scrollIntoView({block:'nearest',behavior:'instant'});
}
function change(i){
  if(!Number.isInteger(i)||i<0||i>=cases.length)return;
  player.pause(); index=i;item=cases[i];pending=null;
  const key=mode(), isFilm=key==='work', process=key==='process';
  modes.forEach(el=>btn(el,el.dataset.mode===key));picks.forEach((el,j)=>btn(el,i%2===j));
  byId('story').classList.toggle('wide',!isFilm);
  byId('media').style.setProperty('--shape',item.shape||'3/4');
  byId('error').hidden=true;byId('switch').hidden=process;
  byId('liveLinks').hidden=standalone;byId('offline').hidden=!standalone;
  byId('library').hidden=!isFilm; byId('pair').hidden=!process;
  byId('actions').hidden=standalone||!process;
  byId('evidence').hidden=isFilm;
  const link=byId('download');
  link.href=asset(process?'example.zip':item.id+'.mp4');link.download=item.title;
  link.firstChild.nodeValue=process?'保存动作包 ':isFilm?'保存成片 ':'保存对照 ';
  txt('title',item.name);txt('serial',isFilm?'0'+(i+1)+'    /    '+item.label+'   ·   '+(i===0?'四个镜头':'连续镜头'):item.label);
  txt('desc',item.d);txt('dataHead',item.head||'');txt('finding',item.note||'');
  txt('moments',i===1?'时间点':'镜头一览');
  byId('shots').replaceChildren();
  if(isFilm){
    picture.src=asset('still-'+item.id+'.jpg');
    picture.alt=item.label+'原始照片';
    item.times.forEach((t,n)=>{
      const b=document.createElement('button'), im=new Image(),title=document.createElement('b'),small=document.createElement('small');
      im.src=asset(item.id+n+'.jpg');im.alt='';title.textContent=item.mini[n];small.textContent=stamp(t);
      b.append(im,title,small);b.setAttribute('aria-label','定位到'+item.mini[n]+' '+stamp(t));
      b.onclick=()=>seek(t);byId('shots').append(b);
    });
  }else{
    byId('original').removeAttribute('aria-pressed');txt('original','定位 '+stamp(item.seek));
    if(process)byId('grid').src=asset('pair.jpg');
  }
  player.setAttribute('aria-label',item.name);
  player.poster=asset(item.id+(isFilm?'-poster.jpg':'.jpg'));
  player.src=asset(item.id+'.mp4');player.load();
  toggleStill(false);tick();
}
function nav(i){if(i===index)return;location.hash=keys[i]}
function route(){const target=keys.indexOf(location.hash.slice(1));change(target<0?0:target)}
window.addEventListener('hashchange',route);
picks.forEach((b,i)=>b.onclick=()=>nav((index<2?0:2)+i));
let pick=0;
modes.forEach(b=>b.onclick=()=>{
  if(index<4)pick=index%2;
  nav(b.dataset.mode==='work'?pick:b.dataset.mode==='review'?2+pick:4);
});
byId('original').onclick=()=>{if(mode()==='work')toggleStill(!isStill);else seek(item.seek)};
byId('play').onclick=()=>{
  if(!player.paused&&!isStill){player.pause();return}
  toggleStill(false);
  if(player.ended||player.currentTime>=item.dt-.05)player.currentTime=0;
  const active=index;
  player.play().catch(e=>{if(active===index&&e.name!=='AbortError')byId('error').hidden=false});
};
for(const e of ['play','pause','timeupdate','ended','seeked'])player.addEventListener(e,tick);
player.addEventListener('loadedmetadata',()=>{if(pending!==null){player.currentTime=pending;pending=null}tick()});
player.addEventListener('error',()=>{if(player.error)byId('error').hidden=false});
document.addEventListener('visibilitychange',()=>{if(document.hidden)player.pause()});
route();
