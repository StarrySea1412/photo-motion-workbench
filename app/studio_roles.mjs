// Used only inside the one-request Studio bridge. Never expose provider IDs, headers or API keys.
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import {createHash} from 'node:crypto';
import {pathToFileURL} from 'node:url';

const tags={vision:'visionModel',plan:'promptModel',image:'imageModel',video:'videoModel'};
const safeName=x=>typeof x==='string'&&/^[a-zA-Z0-9][a-zA-Z0-9._+:/-]{0,85}$/.test(x)&&!/^sk-|:\/\//i.test(x);
const notVision=/(?:image[-_]|[-_]image$|cogview|video|^flux|^dall-e|embedding|embed-|[-_]tts|[-_]audio)/i;
function origin(x){
  try{
    const url=new URL(x);
    if(url.username||url.password||url.search||url.hash||url.protocol!=='https:')return '';
    return url.host;
  }catch{return ''}
}
function digest(parts){return createHash('sha256').update(JSON.stringify(parts)).digest('hex').slice(0,20)}
export function routing(channels,publicRows){
  const routes=new Map();
  for(const p of channels){
    if(!p.enabled||!p.authConfigured||!origin(p.baseUrl))continue;
    const safe=publicRows.find(x=>x.id===p.id);
    if(!safe||safe.enabled===false||safe.adapter==='demo'||safe.baseUrl!==p.baseUrl)continue;
    for(const [role,field] of Object.entries(tags)){
      const models=new Set([p[field]]);
      // Cached visual candidates are suggestions only. Never probe upstream to populate this list.
      if(role==='vision')for(const v of (safe.discovery?.visionModels||[]).slice(0,40))models.add(v);
      for(const model of models){
        if(!safeName(model))continue;
        if((role==='vision'||role==='plan')&&notVision.test(model))continue;
        if(role==='image'&&/^cogview-3-flash$/i.test(model))continue; // no product reference input
        const id='ais-'+role+'-'+digest([p.id,p.baseUrl,role,model]);
        const info={id,role,model,host:origin(p.baseUrl),configured:model===p[field],tag:digest([p.id]).slice(0,5)};
        routes.set(id,{info,providerId:p.id,base:p.baseUrl});
      }
    }
  }
  return routes;
}

// Studio's /api/generations enables cross-provider fallback. An approval here names ONE channel.
// Run Studio's exported provider library in an isolated process-local store containing that row only.
// The temporary store is empty on disk. There is no copy of the user's database or keys.
export async function pinned({req,route,project,config,err}){
  const {info,providerId,base}=route;
  if(req.consent!==true||!['vision','plan','image'].includes(info.role))err('未确认该画境操作。');
  const db=config.dbFile;
  const file=path.join(project,'src/provider-service.js');
  const data=JSON.parse(fs.readFileSync(db,'utf8'));
  const entry=data.providers?.find(p=>p.id===providerId&&p.enabled!==false&&p.baseUrl===base);
  if(!entry||entry.adapter==='demo')err('画境渠道已经变化，请重新检查模型。');
  const tmp=fs.mkdtempSync(path.join(os.tmpdir(),'studio-worker-'));
  try{
    for(const key of ['dataDir','generatedDir','referencesDir','videosDir','thumbsDir','masksDir'])config[key]=tmp;
    config.dbFile=path.join(tmp,'empty.json');
    const {store}=await import(pathToFileURL(path.join(project,'src/store.js')));
    store.listProviders=()=>[entry];
    store.getProvider=id=>id===providerId?entry:null;
    store.bumpSiteStat=async()=>null;
    const lib=await import(pathToFileURL(file));
    const model=info.model;
    const prompt=String(req.prompt||'').trim();
    if(!prompt||prompt.length>5800)err('画境任务描述超出限制。');
    const input=req.reference?fs.readFileSync(req.reference):null;
    if(input&&(input.length>5000000||input[0]!==255||input[1]!==216))err('画境只接收本次确认的 JPEG。');
    if(info.role==='image'){
      if(!input)err('商品生图需要参考照片。');
      const image=await lib.generateImage({providerId,model,prompt,size:'960x1280',failover:false,fallbacks:[],
        reference:{mime:'image/jpeg',filename:'reference.jpg',buffer:input}});
      const ext='.'+String(image.extension||'').toLowerCase();
      if(image.fallbackFrom||!Buffer.isBuffer(image.buffer)||image.buffer.length>32000000||
         !['.png','.jpg','.jpeg','.webp'].includes(ext))err('成图返回的模型或格式不符，请核对画境渠道。');
      fs.writeFileSync(req.destination+ext,image.buffer,{flag:'wx'});
      return {ext,reused:false};
    }
    const visual=info.role==='vision';
    if(visual!==!!input)err('模型输入与职责不符。');
    lib.assertLanguageRoleModel(entry,model,visual?'vision':'text');
    const content=visual?[{type:'text',text:prompt},{type:'image_url',image_url:{url:'data:image/jpeg;base64,'+input.toString('base64')}}]:prompt;
    const url=lib.apiEndpoint(entry,'/chat/completions');
    if(new URL(url).origin!==new URL(base).origin)err('画境目标地址已变化。');
    const r=await lib.fetchWithTimeout(url,{method:'POST',redirect:'error',
        headers:{...lib.authHeaders(entry),'content-type':'application/json'},
        body:JSON.stringify({model,temperature:0,stream:false,max_tokens:420,messages:[{role:'user',content}]})},
        120000,entry,2000000);
    if(!r.ok)err('画境分析渠道返回 HTTP '+r.status+'，没有重发。');
    const payload=await lib.readJsonResponse(r,2000000);
    const answer=payload?.choices?.[0]?.message?.content;
    if(typeof answer!=='string'||answer.length>8000)err('画境分析没有返回可用的评审结果。');
    const tokens={};
    for(const [k,v] of [['input',payload.usage?.prompt_tokens],['output',payload.usage?.completion_tokens]]){
      if(Number.isSafeInteger(v)&&v>=0)tokens[k]=v;
    }
    return {answer,tokens};
  }finally{
    // The only temporary file this private store can write is its own empty JSON.
    for(const name of fs.readdirSync(tmp))if(/^empty\.json(?:\.\d+\.\d+\.tmp)?$/.test(name)){
      try{fs.unlinkSync(path.join(tmp,name))}catch{}
    }
    try{fs.rmdirSync(tmp)}catch{}
  }
}
