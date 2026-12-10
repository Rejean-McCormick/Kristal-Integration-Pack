// KU5-F: trusted Node parent. No shell, no client-supplied scope or executable.
import fs from 'node:fs';
import path from 'node:path';
import {spawn} from 'node:child_process';
import {createHash,randomUUID} from 'node:crypto';
export const PROTOCOL='koa.private-knowledge-gateway/1';
const MAX=8*1024*1024;
const OPS=new Set(['health','capabilities','search','documents','resolve','knowledge','lexical','bridges']);
export class PrivateError extends Error {constructor(status,code){super(code);this.status=status;this.code=code;}}
const refuse=(status=503,code='KNOWLEDGE_UNAVAILABLE')=>{throw new PrivateError(status,code);};
export function pinned(file,hash){
  if(!path.isAbsolute(file)||!/^[a-f0-9]{64}$/.test(hash))refuse();
  const actual=fs.realpathSync(file);if(path.relative(actual,path.resolve(file))!=='')refuse();
  const bytes=fs.readFileSync(file);if(createHash('sha256').update(bytes).digest('hex')!==hash)refuse();return bytes;
}
const equalScope=(a,b)=>Array.isArray(a)&&Array.isArray(b)&&JSON.stringify([...a].sort())===JSON.stringify([...b].sort());
export function loadConfig(file,hash){
  const c=JSON.parse(pinned(file,hash));
  if(c.format!=='koa.ku5f-private-client/1'||c.publication_authorized!==false)refuse();
  pinned(c.client.path,c.client.sha256);pinned(c.gateway.path,c.gateway.sha256);const g=JSON.parse(pinned(c.generation.path,c.generation.sha256));
  if(g.format!=='koa.private-gateway-generation/1'||g.publication_authorized!==false)refuse();
  for(const r of ['light','kon']){
    const x=c.readers[r];pinned(x.source.path,x.source.sha256);
    if(!equalScope(x.notions,g.readers[r].notion_datasets)||!equalScope(x.documents,g.readers[r].document_datasets))refuse();
  }
  return c;
}
export class GatewayClient {
  constructor({command,args,reader,startupMs=120000,requestMs=30000}){
    this.reader=reader;this.startupMs=startupMs;this.requestMs=requestMs;this.buffer=Buffer.alloc(0);this.dead=false;this.wait=null;this.busy=false;
    this.child=spawn(command,args,{shell:false,windowsHide:true,stdio:['pipe','pipe','pipe']});
    this.child.stderr.resume();this.child.on('error',()=>this.abort());this.child.on('exit',()=>this.abort());this.child.stdout.on('error',()=>this.abort());this.child.stdin.on('error',()=>this.abort());
    this.ready=this.awaitFrame('ready',startupMs);this.ready.catch(()=>{});
    this.child.stdout.on('data',chunk=>this.consume(chunk));
  }
  awaitFrame(id,ms){return new Promise((resolve,reject)=>{if(this.dead||this.wait){reject(new PrivateError(503,'KNOWLEDGE_UNAVAILABLE'));return;}this.wait={id,resolve,reject,timer:setTimeout(()=>this.abort(504,'KNOWLEDGE_TIMEOUT'),ms)};});}
  consume(chunk){
    if(this.dead)return;
    if(this.buffer.length+chunk.length>MAX+65536){this.abort();return;}
    this.buffer=Buffer.concat([this.buffer,chunk]);
    let i;while((i=this.buffer.indexOf(10))!==-1){const line=this.buffer.subarray(0,i);this.buffer=this.buffer.subarray(i+1);let m;
      try{if(line.length>=MAX)throw Error();m=JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(line));}catch{this.abort();return;}
      const w=this.wait;
      if(!w||m.protocol!==PROTOCOL||m.publication_authorized!==false||m.semantic_equivalence_approved!==false||m.canonical_mutation!==false|| (w.id==='ready'?(m.event!=='ready'||m.reader!==this.reader):(m.id!==w.id||typeof m.ok!=='boolean'))){this.abort();return;}
      clearTimeout(w.timer);this.wait=null;w.resolve(m);
    }
    if(this.buffer.length>=MAX)this.abort();
  }
  abort(status=503,code='KNOWLEDGE_UNAVAILABLE'){
    if(this.dead)return;this.dead=true;
    if(this.wait){clearTimeout(this.wait.timer);this.wait.reject(new PrivateError(status,code));this.wait=null;}
    this.child.stdin.destroy();this.child.kill();
  }
  async call(op,params){
    if(this.busy)refuse(429,'KNOWLEDGE_BUSY');if(this.dead)refuse();if(!OPS.has(op)||!params||typeof params!=='object'||Array.isArray(params))refuse(400,'KNOWLEDGE_REQUEST_REJECTED');
    this.busy=true;try{
      await this.ready;const id=randomUUID();const frame=JSON.stringify({protocol:PROTOCOL,id,op,params})+'\n';if(Buffer.byteLength(frame)>16384)refuse(413,'KNOWLEDGE_REQUEST_TOO_LARGE');
      const next=this.awaitFrame(id,this.requestMs);this.child.stdin.write(frame);const msg=await next;
      if(!msg.ok){if(msg.error?.code==='REQUEST_REJECTED')refuse(400,'KNOWLEDGE_REQUEST_REJECTED');if(msg.error?.code==='RESPONSE_TOO_LARGE')refuse(413,'KNOWLEDGE_RESPONSE_TOO_LARGE');this.abort();refuse();}
      if(!msg.result||msg.result.reader!==this.reader||msg.result.publication_authorized!==false){this.abort();refuse();}return msg.result;
    }finally{this.busy=false;}
  }
  close(){if(this.dead)return;this.dead=true;if(this.wait){clearTimeout(this.wait.timer);this.wait.reject(new PrivateError(503,'KNOWLEDGE_CLOSED'));this.wait=null;}this.child.stdin.end();const t=setTimeout(()=>this.child.kill(),1500);t.unref();this.child.once('exit',()=>clearTimeout(t));}
}
export function openClient(c,reader){const r=c.readers[reader];return new GatewayClient({command:c.python,args:['-I','-B',c.gateway.path,'--generation',c.generation.path,'--sha256',c.generation.sha256,'--reader',reader,...r.notions.flatMap(d=>['--dataset',d]),...r.documents.flatMap(d=>['--document-dataset',d])],reader});}
const loopback=x=>x==='127.0.0.1'||x==='::1'||x==='::ffff:127.0.0.1';
export function localRequest(req){
  const host=req.headers.host;const port=req.socket.localPort;
  if(!loopback(req.socket.remoteAddress)||!loopback(req.socket.localAddress)||![`127.0.0.1:${port}`,`localhost:${port}`,`[::1]:${port}`].includes(host)||Object.keys(req.headers).some(k=>k==='forwarded'||k.startsWith('x-forwarded-')||k==='via')|| (req.headers.origin!==undefined&&req.headers.origin!==`http://${host}`)|| ['cross-site','same-site'].includes(req.headers['sec-fetch-site']))refuse(403,'KNOWLEDGE_LOCAL_ONLY');
  if(req.method!=='POST')refuse(405,'KNOWLEDGE_METHOD');
  if(req.headers['x-koa-knowledge']!=='1'||!/^application\/json(?:\s*;.*)?$/i.test(req.headers['content-type']||''))refuse(415,'KNOWLEDGE_JSON_REQUIRED');
}
export async function readParams(req){let n=0;const chunks=[];for await(const b of req){n+=b.length;if(n>15000)refuse(413,'KNOWLEDGE_REQUEST_TOO_LARGE');chunks.push(b);}try{const p=JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(Buffer.concat(chunks)));if(!p||typeof p!=='object'||Array.isArray(p))throw Error();return p;}catch{refuse(400,'KNOWLEDGE_REQUEST_REJECTED');}}
export function routeOp(pathname){const p='/api/knowledge/v1/';if(!pathname.startsWith(p))return null;const op=pathname.slice(p.length);if(!OPS.has(op))refuse(404,'KNOWLEDGE_NOT_FOUND');return op;}
export function createRoute({reader,configFile,configSha,authorize}){
  let client=null,config=null,blocked=false,active=false;
  return {async handle(req,pathname,context){
    if(!configFile||!configSha)refuse(404,'KNOWLEDGE_DISABLED');const op=routeOp(pathname);if(!op)refuse(404,'KNOWLEDGE_NOT_FOUND');localRequest(req);
    if(active)refuse(429,'KNOWLEDGE_BUSY');active=true;
    try{
      if(blocked)refuse();
      try{const current=loadConfig(configFile,configSha);if(!config)config=current;}catch{blocked=true;client?.abort();refuse();}
      try{await authorize(config.readers[reader],context);}catch(e){client?.close();client=null;throw e;}
      const params=await readParams(req);
      if(!client)client=openClient(config,reader);
      try{return await client.call(op,params);}catch(e){if(client.dead)blocked=true;throw e;}
    }finally{active=false;}
  },close(){client?.close();client=null;blocked=true;}};
}
