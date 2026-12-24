'use strict';
const $=id=>document.getElementById(id);
const buttons=[...document.querySelectorAll('[data-media]')];
for(const b of buttons)b.addEventListener('click',()=>{
    for(const a of buttons)a.setAttribute('aria-pressed',String(a===b));
    const p=$('video'),s=$('source');
    if(b.dataset.media==='still'){
      p.pause();p.hidden=true;s.hidden=false;
    }else{
      s.hidden=true;p.hidden=false;
      p.src='示例/'+b.dataset.media+'.mp4';
      p.loop=b.dataset.loop==='yes';p.play().catch(()=>{});
    }
    $('shot').textContent=b.dataset.note;
});
const inputs=[...document.querySelectorAll('.cost input')];
function calculate(){
 const [n,i,a,v,c,g]=inputs.map(x=>x.value===''?null:Math.max(0,Number(x.value)));
 const img=Math.ceil(n*i),vid=Math.ceil(v),money=img*a+vid*c;
 $('units').textContent=img+' 张静图　/　'+vid+' 条云端视频';
 $('price').textContent=(!a&&a!==0&&img>0)||(!c&&c!==0&&vid>0)?'填入渠道单价后计算':('预计 ¥'+money.toFixed(2)+(g>0?'　每条可用片约 ¥'+(money/g).toFixed(2):''));
}
inputs.forEach(x=>x.addEventListener('input',calculate));calculate();
