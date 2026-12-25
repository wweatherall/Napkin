// node look.mjs <url> <out prefix> : open in hidden Chrome, print the console, take pictures, try a drawing
import {spawn} from 'node:child_process'; import fs from 'node:fs';
const [url,out]=process.argv.slice(2);
const prof=fs.mkdtempSync(out+'-profile-');
const ch=spawn('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',['--headless=new','--remote-debugging-port=0','--user-data-dir='+prof,'--no-first-run','--window-size=1500,900','--use-angle=metal','--enable-unsafe-swiftshader','about:blank'],{stdio:['ignore','ignore','pipe']});
const port=await new Promise((r,j)=>{let b='';ch.stderr.on('data',d=>{b+=d;const m=b.match(/ws:\/\/127\.0\.0\.1:(\d+)/);if(m)r(m[1])});setTimeout(()=>j('no chrome '+b),20000)});
const t=(await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find(x=>x.type=='page');
const ws=new WebSocket(t.webSocketDebuggerUrl); await new Promise(r=>ws.onopen=r);
let id=0;const wait={};const t0=Date.now();const log=[];
const say=s=>log.push(((Date.now()-t0)/1000).toFixed(2)+' '+s);
ws.onmessage=e=>{const m=JSON.parse(e.data);if(m.id){wait[m.id]?.(m.result??m.error);return}
 if(m.method=='Runtime.consoleAPICalled')say(m.params.type+': '+m.params.args.map(a=>a.value??a.description).join(' ').slice(0,400));
 if(m.method=='Runtime.exceptionThrown')say('EXCEPTION '+(m.params.exceptionDetails.exception?.description??m.params.exceptionDetails.text).slice(0,600));
 if(m.method=='Log.entryAdded')say('log '+m.params.entry.text+' '+(m.params.entry.url??''))};
const cdp=(method,params={})=>new Promise(r=>{wait[++id]=r;ws.send(JSON.stringify({id,method,params}))});
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
const pic=async n=>{const r=await Promise.race([cdp('Page.captureScreenshot'),sleep(10000)]);if(r?.data)fs.writeFileSync(`${out}-${n}.png`,Buffer.from(r.data,'base64'));else say('no picture '+n)};
const mouse=(type,x,y,b='none')=>cdp('Input.dispatchMouseEvent',{type,x,y,button:b,buttons:b=='left'?1:0,clickCount:type=='mouseMoved'?0:1});
await cdp('Runtime.enable');await cdp('Log.enable');await cdp('Page.enable');
await cdp('Page.navigate',{url});await sleep(15000);await pic(1);
say('--- drawing');
for(const [x,y] of [[600,560],[850,640]]){await mouse('mouseMoved',x-20,y-5);await sleep(200);await mouse('mouseMoved',x,y);await sleep(200);await mouse('mousePressed',x,y,'left');await sleep(80);await mouse('mouseReleased',x,y,'left');await sleep(400)}
await sleep(2500);await pic(2);say('--- push');for(const type of ['keyDown','keyUp'])await cdp('Input.dispatchKeyEvent',{type,key:'p',code:'KeyP',text:type=='keyDown'?'p':undefined,windowsVirtualKeyCode:80});await sleep(500);for(const [x,y] of [[720,610],[720,480]]){await mouse('mouseMoved',x-6,y+4);await sleep(200);await mouse('mouseMoved',x,y);await sleep(300);await mouse('mousePressed',x,y,'left');await sleep(80);await mouse('mouseReleased',x,y,'left');await sleep(500)}await sleep(4000);await pic(3);
const seen={};for(const l of log){const k=l.replace(/^\S+ /,'');seen[k]=(seen[k]||0)+1;if(seen[k]<=2)console.log(l)}
for(const k in seen)if(seen[k]>2)console.log('x'+seen[k],k.slice(0,150));
ws.close();ch.kill();await sleep(800);fs.rmSync(prof,{recursive:true,force:true});process.exit(0);
