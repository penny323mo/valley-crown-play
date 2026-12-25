"use strict";
const style=document.createElement("style");style.textContent="html,body,canvas{margin:0;border:0;padding:0;width:100%;height:100%;background:#101b17;touch-action:none;overflow:hidden}canvas{display:block}#status{position:fixed;inset:0;display:grid;place-content:center;text-align:center;color:#e8d6af;font:16px system-ui;background:#101b17;padding:0 12px}h1{margin:.2em 0 .6em}#stage{color:#c6a76a;margin:.2em auto;font-size:13px;letter-spacing:.08em}#notice{max-width:88vw;margin:.65em auto;line-height:1.45}#detail{color:#afb8ab;font-size:13px;min-height:1.5em;margin:.25em auto .8em}progress{display:block;width:min(70vw,380px);height:14px;margin:8px auto;accent-color:#c6a76a}button{font:inherit;min-width:116px;min-height:48px;padding:10px 20px;border:1px solid #c6a76a;background:#263e33;color:#f1e2ae;border-radius:4px;margin:12px auto;cursor:pointer}button[hidden],progress[hidden]{display:none}button:focus-visible{outline:2px solid #f1e2ae;outline-offset:2px}";document.head.append(style);
document.getElementById("loader-fallback")?.remove();
document.body.insertAdjacentHTML("beforeend","<canvas id=\"canvas\" tabindex=\"0\"></canvas><div id=\"status\" aria-live=\"polite\"><h1>霧谷王旗</h1><p id=\"stage\">1 / 3　下載</p><p id=\"notice\">核對引擎...</p><progress id=\"progress\" aria-label=\"載入進度\"></progress><p id=\"detail\">首次載入需要下載遊戲資料。</p><button type=\"button\" id=\"retry\" hidden>重新載入</button></div>");
let PIN;
const ENGINE={"engine":{".audio.position.worklet.js":{"bytes":2973,"sha256":"be33985bc7160d6bf9646f259cd86b259cd67b02ccb297ee5c44f8ac84327bc8"},".audio.worklet.js":{"bytes":7298,"sha256":"5b476a9c9ce642c0ee4256436d1bc31d9c38f868aca0f9a8e2a57c18d2dec2a3"},".js":{"bytes":315759,"sha256":"e3f56ee40e6f84371053db06692cfac15e2c8659547b11c6b2dfa1996dabd981"},".wasm":{"bytes":37700666,"sha256":"26b61ce95247012ab3dca3ff51e96d1cdbff44ee91a8c20a83e150afca83f1b6"}},"engine_base":"/valley-crown-play/builds/vc-561fdd2865e3/index","origin":"https://penny323mo.github.io","persistentPaths":[],"threads":false};

function releasePin(text){
 need(typeof text==="string"&&text.length<=512,"版本資訊錯誤");
 const c=JSON.parse(text);
 need(c!==null&&typeof c==="object"&&!Array.isArray(c),"版本資訊錯誤");
 need(Object.keys(c).join(",")==="bytes,commit,format,mode,sha256"&&JSON.stringify(c)===text,"版本資訊錯誤");
 need(Number.isSafeInteger(c.bytes)&&c.bytes>0&&c.bytes<100000000,"版本大小錯誤");
 need(typeof c.commit==="string"&&/^[0-9a-f]{40}$/.test(c.commit)&&typeof c.sha256==="string"&&/^[0-9a-f]{64}$/.test(c.sha256),"版本指紋錯誤");
 const modes={"ordinary":"--pocket-flag-save-lab","guarded":"--pocket-guarded-save-r018"};
 need(typeof c.mode==="string"&&Object.hasOwn(modes,c.mode),"版本模式錯誤");
 let path;
 if(c.format==="vc-v1"){
  path="release-artifacts/vc-"+c.sha256.slice(0,16)+"/index.pck";
 }else if(c.format==="r025-guarded-fixture"){
  need(c.mode==="guarded"&&c.bytes===51468344&&c.commit==="9952e70c6fede884c27dc5905bb3f98135bac194"&&c.sha256==="3073df907b8c1a7a01572b83bec7bd3b324af733215fd8a7c2a679af36fdb7b5","已核對版本不符");
  path="release-artifacts/r025-guarded-3073df90/index.pck";
 }else throw Error("版本格式錯誤");
 const pack={bytes:c.bytes,commit:c.commit,path,repo:"penny323mo/valley-crown",sha256:c.sha256,url:"https://raw.githubusercontent.com/penny323mo/valley-crown/"+c.commit+"/"+path};
 return {...ENGINE,pack,args:["--main-pack","index.pck","--",modes[c.mode]]};
}
const need=(ok,msg)=>{if(!ok)throw Error(msg)};
const node=(id)=>document.getElementById(id);
const hex=(buf)=>Array.from(new Uint8Array(buf),b=>b.toString(16).padStart(2,"0")).join("");
const sri=(h)=>"sha256-"+btoa(String.fromCharCode(...h.match(/../g).map(x=>parseInt(x,16))));
const mb=(b)=>(b/1e6).toFixed(1)+" MB";
function stage(number,text,detail=""){
 const labels=["1 / 3　下載","2 / 3　核對","3 / 3　開啟"];
 node("stage").textContent=labels[number-1];node("notice").textContent=text;node("detail").textContent=detail;
 node("progress").removeAttribute("value");
}
function bytes(now,total){
 const p=node("progress");if(!p||!Number.isFinite(total)||total<=0)return;
 const shown=Math.max(0,Math.min(now,total));p.max=total;p.value=shown;
 node("detail").textContent=mb(shown)+" / "+mb(total)+"　"+Math.floor(100*shown/total)+"%";
}
async function verifiedPack(url){
 const abort=new AbortController();let timedOut=false;
 const timer=setTimeout(()=>{timedOut=true;abort.abort()},180000);
 try{
  // Explicit reload/retry revalidates exact same immutable URL. Warm ordinary
  // entry can use its existing browser cache. No storage or query-string key.
  const reload=performance.getEntriesByType("navigation")[0]?.type==="reload";
  const r=await fetch(url,{mode:"cors",credentials:"omit",redirect:"error",cache:reload?"reload":"force-cache",referrerPolicy:"no-referrer",signal:abort.signal});
  need(r.ok&&r.type==="cors"&&r.url===url,"未能讀取公開版本檔案");
  const total=PIN.pack.bytes;let pack;
  stage(1,"下載遊戲資料...",mb(0)+" / "+mb(total));bytes(0,total);
  if(r.body&&typeof r.body.getReader==="function"){
   const reader=r.body.getReader(),dest=new Uint8Array(total);let offset=0,last=0;
   try{
    while(true){
     const chunk=await reader.read();if(chunk.done)break;
     need(chunk.value instanceof Uint8Array&&offset+chunk.value.byteLength<=total,"遊戲檔案大小不符");
     dest.set(chunk.value,offset);offset+=chunk.value.byteLength;
     const now=performance.now();if(now-last>=100||offset===total){bytes(offset,total);last=now;}
    }
    need(offset===total,"遊戲資料未下載完整");pack=dest.buffer;
   }catch(err){try{await reader.cancel()}catch(_){}throw err}finally{reader.releaseLock()}
  }else{
   // Exact-size browser compatibility fallback; no progress estimate
   // while browser cannot expose chunks. Final size/hash still mandatory.
   pack=await r.arrayBuffer();need(pack.byteLength===total,"遊戲檔案大小不符");
  }
  need(pack.byteLength===total,"遊戲檔案大小不符");bytes(total,total);
  stage(2,"核對遊戲完整性...","正在核對 "+mb(total)+" 的版本指紋");
  need(hex(await crypto.subtle.digest("SHA-256",pack))===PIN.pack.sha256,"遊戲版本完整性核對失敗");
  return pack;
 }catch(err){if(timedOut)throw Error("下載逾時，請重新載入");throw err}finally{clearTimeout(timer)}
}
async function run(){
 PIN=releasePin(node("release-pin").textContent);
 need(isSecureContext&&crypto.subtle,"瀏覽器不支援安全核對");
 need(location.origin===PIN.origin,"不是指定的官方遊戲網址");
 need(/^[0-9a-f]{40}$/.test(PIN.pack.commit||""),"新版本尚未有已驗證公開檔案");
 const wanted="https://raw.githubusercontent.com/"+PIN.pack.repo+"/"+PIN.pack.commit+"/"+PIN.pack.path;
 need(PIN.pack.url===wanted,"版本網址不符");
 const base=new URL(PIN.engine_base,location.origin).href;
 need(new URL(base).origin===location.origin,"引擎不在指定網站");
 // Browser-enforced SRI, exactly existing same-origin script.
 await new Promise((resolve,reject)=>{
  const s=document.createElement("script");s.src=base+".js";s.integrity=sri(PIN.engine[".js"].sha256);s.crossOrigin="anonymous";const t=setTimeout(()=>{s.remove();reject(Error("引擎核對逾時"))},30000);s.onload=()=>{clearTimeout(t);resolve()};s.onerror=()=>{clearTimeout(t);reject(Error("官方引擎核對失敗"))};document.head.append(s);
 });
 need(typeof Engine==="function","官方引擎未載入");
 const missing=Engine.getMissingFeatures({threads:false});need(!missing.length,missing.join("\n"));
 for(const suffix of [".audio.worklet.js",".audio.position.worklet.js"]){
  const abort=new AbortController(),timer=setTimeout(()=>abort.abort(),30000);try{
   const f=await fetch(base+suffix,{credentials:"same-origin",cache:"force-cache",integrity:sri(PIN.engine[suffix].sha256),signal:abort.signal});
   need(f.ok,"音訊引擎未能讀取");const b=await f.arrayBuffer();
   need(b.byteLength===PIN.engine[suffix].bytes&&hex(await crypto.subtle.digest("SHA-256",b))===PIN.engine[suffix].sha256,"音訊引擎核對失敗");
  }finally{clearTimeout(timer)}
 }
 let pack=await verifiedPack(wanted);
 stage(3,"啟動已核對的遊戲...","載入官方引擎 "+mb(PIN.engine[".wasm"].bytes));
 const originalFetch=window.fetch.bind(window);let wasmVerified=false;
 const wasmAbort=new AbortController();let wasmTimeout=false;
 const wasmTimer=setTimeout(()=>{wasmTimeout=true;wasmAbort.abort()},180000);
 window.fetch=async function(input,init){
  const url=new URL(typeof input==="string"?input:input.url,location.href).href;
  if(url!==base+".wasm")return originalFetch(input,init);
  const res=await originalFetch(input,{...init,integrity:sri(PIN.engine[".wasm"].sha256),credentials:"same-origin",signal:wasmAbort.signal});
  need(res.ok&&res.headers.get("content-type").split(";")[0]==="application/wasm","官方 WASM 讀取失敗");
  wasmVerified=true;return res;
 };
 try{
  const engine=new Engine({executable:"index",mainPack:"index.pck",args:PIN.args,canvas:node("canvas"),canvasResizePolicy:2,focusCanvas:true,emscriptenPoolSize:8,godotPoolSize:4,ensureCrossOriginIsolationHeaders:true,experimentalVK:false,gdextensionLibs:[],persistentPaths:[],fileSizes:{[base+".wasm"]:PIN.engine[".wasm"].bytes},onProgress:(now,total)=>{bytes(now,total)}});
  await engine.init(base);need(wasmVerified,"官方 WASM 未經核對");clearTimeout(wasmTimer);
  stage(3,"建立戰場...","已通過版本核對，請稍候。");
  await engine.preloadFile(pack,"index.pck");pack=null;
  await engine.start();node("status").remove();
 }catch(err){if(wasmTimeout)throw Error("引擎下載逾時，請重新載入");throw err}finally{clearTimeout(wasmTimer);window.fetch=originalFetch}
}
node("retry").addEventListener("click",()=>{node("retry").disabled=true;location.reload()},{once:true});
run().catch(err=>{console.error(err);node("notice").textContent="未能啟動： "+err.message;node("detail").textContent="未更改任何存檔。可重新下載同一個已核對版本。";node("progress").hidden=true;node("retry").hidden=false});
