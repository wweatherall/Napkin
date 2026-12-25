// Serves the page, and stands in for FreeCAD-in-a-Web-Worker: the Web Worker's lines go by HTTP to a real worker on TCP.
import http from 'node:http';import net from 'node:net';import fs from 'node:fs';import path from 'node:path';
const [site,web,run,wport]=process.argv.slice(2);
const sock=net.connect(+wport,'127.0.0.1');let buf='';let q=[];let waiter=null;const sent=new Map();
const flush=()=>{if(waiter&&q.length){waiter.end(JSON.stringify(q));q=[];waiter=null}};
const files=d=>fs.existsSync(d)?fs.readdirSync(d,{withFileTypes:true}).flatMap(e=>e.isDirectory()?files(path.join(d,e.name)):[path.join(d,e.name)]):[];
sock.setEncoding('utf8');sock.on('data',d=>{buf+=d;let i;while((i=buf.indexOf('\n'))>=0){const line=buf.slice(0,i+1);buf=buf.slice(i+1);
 for(const f of files(run+'/out').filter(f=>/\.bin$|materials\.json$/.test(f))){const m=fs.statSync(f).mtimeMs;if(sent.get(f)!==m){sent.set(f,m);q.push({path:f,b64:fs.readFileSync(f).toString('base64')});console.log('file',path.basename(f))}}
 q.push({line});console.log('reply',line.slice(0,160).trim());}flush()});
const ww=`postMessage({ready:true});onmessage=e=>fetch('/send',{method:'POST',body:e.data});
(async()=>{for(;;){const r=await(await fetch('/next')).json();for(const m of r){if(m.line)postMessage(m.line);else{const b=Uint8Array.from(atob(m.b64),c=>c.charCodeAt(0));postMessage({path:m.path,bytes:b},[b.buffer])}}}})()`;
http.createServer((q1,r)=>{const u=q1.url.split('?')[0];
 if(u=='/send'){let b='';q1.setEncoding('utf8');q1.on('data',d=>b+=d);q1.on('end',()=>{console.log('send',b.slice(0,160).trim());sock.write(b);r.end()});return}
 if(u=='/next'){waiter=r;flush();return}
 if(u=='/ww.js'){r.setHeader('content-type','text/javascript');return r.end(ww)}
 if(u=='/napkin_worker.js'){r.setHeader('content-type','text/javascript');return r.end(fs.readFileSync(web+'/napkin_worker.js'))}
 if(u=='/'){r.setHeader('content-type','text/html');let h=fs.readFileSync(site+'/index.html','utf8');
  h=h.replace('"args":[]','"args":'+JSON.stringify(['--','--port=1','--model='+run+'/model.FCStd','--out='+run+'/out']));
  h=h.replace('<script src="index.js">','<script src="napkin_worker.js"></script><script>napkinWorker.start("ww.js")</script><script src="index.js">');return r.end(h)}
 const f=path.join(site,path.basename(u));if(!fs.existsSync(f)){r.statusCode=404;return r.end()}
 r.setHeader('content-type',{'.js':'text/javascript','.wasm':'application/wasm'}[path.extname(f)]??'application/octet-stream');fs.createReadStream(f).pipe(r);
}).listen(8974,'127.0.0.1');
