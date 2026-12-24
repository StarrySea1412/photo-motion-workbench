// Bridge to the local Image Studio. It intentionally has no API-key parameter.
// Legacy entry points keep their two allowlisted channels. Production batches pin an exact catalog row.
import {routing,pinned} from './studio_roles.mjs';
import path from 'node:path';
import fs from 'node:fs';
import {createRequire} from 'node:module';
import {pathToFileURL} from 'node:url';
import {createHash, randomUUID} from 'node:crypto';
const project=process.env.AIS_ROOT ? path.resolve(process.env.AIS_ROOT) : '';
const err=message=>{throw Object.assign(new Error(message),{safe:true})};
const pause=ms=>new Promise(done=>setTimeout(done,ms));
const write=x=>process.stdout.write(JSON.stringify(x)+'\n');
function imageBase(raw){
  if(!raw)return '';
  try {
    const url=new URL(raw);
    if(url.protocol!=='https:'||url.username||url.password||url.search||url.hash)return '';
    return url.href.replace(/\/+$/,'');
  } catch { return ''; }
}
const target={image:[imageBase(process.env.AIS_IMAGE_BASE_URL),'image-2.6','imageModel'],video:['https://open.bigmodel.cn/api/paas/v4','cogvideox-flash','videoModel']};
let client;
async function run(req){
  if(!project||!fs.existsSync(path.join(project,'src/mcp-server.js')))err('找不到画境。请设置 AIS_ROOT 指向 ai-image-studio 项目目录。');
  const resolve=createRequire(path.join(project,'package.json')).resolve;
  const {Client}=await import(pathToFileURL(resolve('@modelcontextprotocol/sdk/client/index.js')));
  const {StdioClientTransport}=await import(pathToFileURL(resolve('@modelcontextprotocol/sdk/client/stdio.js')));
  const {readInstanceRecord}=await import(pathToFileURL(path.join(project,'src/instance.js')));
  const {config}=await import(pathToFileURL(path.join(project,'src/config.js')));
  const base=readInstanceRecord()?.url;
  if(!/^http:\/\/127\.0\.0\.1:\d+$/.test(base||''))err('请先在本机启动画境，然后重试检测。');
  const local=async(route,options={})=>{
    const r=await fetch(base+route,{...options,redirect:'error',signal:AbortSignal.timeout(20000)});
    if(!r.ok)err('本地画境返回 '+r.status+'，已停止提交。请到画境检查任务记录。');
    return r.json();
  };
  if(!(await local('/api/health')).ok)err('本机画境未就绪。');
  client=new Client({name:'photo-motion-workbench',version:'1.0.0'});
  await client.connect(new StdioClientTransport({
    command:process.execPath,args:[path.join(project,'src/mcp-server.js')],cwd:project,
    env:{AIS_INSTANCE_URL:base,DATA_DIR:config.dataDir},stderr:'ignore'
  }));
  async function call(name,args={}){
    const r=await client.callTool({name,arguments:args},undefined,{timeout:40000});
    if(r.isError)err('画境 MCP 调用失败。请到画境查看记录，没有自动重发。');
    return JSON.parse(r.content.find(c=>c.type==='text').text);
  }
  const channels=(await call('list_providers')).providers;
  let chosen=null;
  if(req.action==='line-catalog'||req.action==='line-run'){
    const publicRows=(await local('/api/providers')).data;
    const routes=routing(channels,publicRows);
    if(req.action==='line-catalog')return {models:[...routes.values()].map(r=>r.info)};
    chosen=routes.get(req.slot);
    if(req.consent!==true||!chosen||chosen.info.role!==req.kind)err('画境模型或渠道与计划不符，请重新读取目录。');
    if(req.kind!=='video')return pinned({req,route:chosen,project,config,err});
    req.action='generate';
  }
  function resolveProvider(kind){
    const [url,model,k]=target[kind];
    if(!url)return null;
    const matches=channels.filter(x=>x.enabled&&x.authConfigured&&x[k]===model&&x.baseUrl?.replace(/\/+$/,'')===url);
    return matches.length===1?matches[0].id:null;
  }
  if(req.action==='check')return {imageHost:target.image[0]?new URL(target.image[0]).host:'',image:!!resolveProvider('image'),video:!!resolveProvider('video')};
  if(!['image','video'].includes(req.kind)||req.action!=='generate'||req.consent!==true)err('缺少明确的提交确认。');
  const video=req.kind==='video', providerId=chosen?.providerId||resolveProvider(req.kind);
  if(!providerId)err('目标渠道不可用或重复。请检查画境里的服务地址、模型、启用状态和密钥。');
  const model=chosen?.info.model||target[req.kind][1], prompt=String(req.prompt||'').trim();
  if(!prompt||prompt.length>5500)err('提示词必须填入，长度不超过 5500 个字符。');
  const input=req.reference?fs.readFileSync(req.reference):null;
  if(input&&(input.length>5e6||input[0]!==255||input[1]!==216))err('参考图需为 5 MB 以内的 JPEG。');
  if(video&&!input)err('图生视频缺少首帧。');
  const label=chosen&&providerId!==resolveProvider(req.kind)?chosen.info.id:model;
  const sig=createHash('sha256').update(JSON.stringify([label,prompt,'960x1280'])).update(input||'').digest('hex');
  fs.mkdirSync(req.ledger,{recursive:true});
  const record=path.join(req.ledger,sig+'.json');
  const store=row=>{
    const tmp=record+'.'+randomUUID()+'.tmp';
    fs.writeFileSync(tmp,JSON.stringify(row),{flag:'wx'});
    fs.renameSync(tmp,record);
  };
  let status, reused=false;
  if(fs.existsSync(record)){
    status=JSON.parse(fs.readFileSync(record,'utf8'));
    reused=true;
    if(!status.id)err('上次相同提交没有返回任务编号，请在画境查证，当前不会再次提交。');
    if(status.state==='failed')err('相同任务之前失败，已避免重复扣费。请查看画境并调整提示词。');
  }else{
    if(req.pollOnly)err('未找到本地提交记录。仅查询不会创建任务。');
    const args={providerId,model,prompt,size:'960x1280'};
    fs.writeFileSync(record,JSON.stringify({state:'pending',model}),{flag:'wx'});
    let id;
    if(video){
      const row=await call('generate_video',{...args,imagePath:req.reference});
      id=row.video?.id;
    }else if(input){
      const ref=await local('/api/references',{method:'POST',headers:{'content-type':'image/jpeg','x-filename':'reference.jpg'},body:input});
      if(!ref.data?.id)err('画境未接收参考图，请先查任务记录。');
      const row=await local('/api/generations',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({...args,referenceId:ref.data.id,count:1})});
      id=row.data?.[0]?.id;
    }else{
      const row=await call('generate_image',{...args,count:1,wait:false});
      id=row.submitted?.[0];
    }
    if(!id)err('未取得任务编号，请查画境，避免重复提交。');
    status={id,state:'submitted',model};
    store(status);
  }
  for(let i=0;i<260;i++){
    const row=await call(video?'get_video':'get_generation',{id:status.id});
    const result=video?row.video:row.generation;
    if(['queued','running','processing','pending'].includes(result?.status)){await pause(3200);continue}
    if(result?.status!=='completed'){
      store({...status,state:'failed'});
      if(/429|limit|频率|并发|限流/i.test(String(result?.error?.code)+String(result?.error?.message)))err('渠道限流。队列已停止，未改用其他模型。');
      err('画境记录显示生成未完成。已停止本批，请查看画境的失败原因。');
    }
    const source=(video?result.media:result.images)?.[0]?.file;
    if(!source||result.model!==model)err('结果文件或模型不符，请在画境核查。');
    const dir=fs.realpathSync(video?config.videosDir:config.generatedDir);
    const file=fs.realpathSync(source), ext=path.extname(file).toLowerCase();
    if(path.dirname(file)!==dir||!(video?['.mp4']:['.jpg','.jpeg','.png','.webp']).includes(ext))err('输出文件位置或格式异常。');
    fs.copyFileSync(file,req.destination+ext,fs.constants.COPYFILE_EXCL);
    store({...status,state:'done'});
    return {ext,reused};
  }
  err('画境仍在处理。可用相同素材和提示词再次查询，当前不会重复提交。');
}
try{
  let buf='';
  process.stdin.setEncoding('utf8');
  for await (const part of process.stdin)buf+=part;
  write({ok:true,...await run(JSON.parse(buf))});
}catch(e){
  write({ok:false,message:e.safe?e.message:'无法连接本机画境或读取任务结果。请启动画境并检查 Node 环境及画境记录，未自动重试。'});
  process.exitCode=1;
}finally{if(client)await client.close().catch(()=>{})}
