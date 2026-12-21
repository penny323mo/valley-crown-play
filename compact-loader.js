"use strict";
const PackDelta = (() => {
  const MAX_PACK = 64_000_000;
  const LITERAL = 0xffffffff;
  async function check(bytes, pin) {
    if(bytes.length !== pin.bytes) throw new Error("Pack length mismatch");
    const hash = new Uint8Array(await crypto.subtle.digest("SHA-256", bytes));
    if(Array.from(hash, b=>b.toString(16).padStart(2,"0")).join("") !== pin.sha256)
      throw new Error("Pack checksum mismatch");
    return bytes;
  }
  async function read(relative, pin) {
    const url = new URL(relative, location.href);
    if(url.origin !== location.origin || url.search || url.hash ||
       !Number.isSafeInteger(pin.bytes) || pin.bytes <= 0 || pin.bytes > MAX_PACK)
      throw new Error("Invalid pack input");
    const res = await fetch(url, {redirect:"error", credentials:"same-origin",cache:"default"});
    if(res.status !== 200 || res.url !== url.href || !res.body)
      throw new Error("Missing pack");
    const reader=res.body.getReader(), bytes=new Uint8Array(pin.bytes);
    let offset=0;
    try {
      while (true) {
        const {done,value}=await reader.read();
        if(done) break;
        if(value.byteLength > bytes.length-offset) throw new Error("Pack response too long");
        bytes.set(value,offset);
        offset+=value.byteLength;
      }
    } catch (err) {
      await reader.cancel().catch(()=>{});
      throw err;
    } finally { reader.releaseLock(); }
    if (offset!==bytes.length) throw new Error("Incomplete pack response");
    return check(bytes, pin);
  }
  async function assemble(donorPath,pins) {
    const [donor,delta]=await Promise.all([read(donorPath,pins.donor),read("pack.vcd",pins.delta)]);
    const d=new DataView(delta.buffer), n=pins.target.bytes;
    if(!Number.isSafeInteger(n) || n<1 || n>MAX_PACK ||
       d.byteLength<8 || d.getUint32(0,false)!==0x56434431 || d.getUint32(4,true)!==n)
      throw new Error("Invalid pack delta header");
    const result=new Uint8Array(n);
    let at=8, out=0;
    while(at<delta.length) {
      if(delta.length-at<8) throw new Error("Incomplete pack delta record");
      const start=d.getUint32(at,true), len=d.getUint32(at+4,true);
      at+=8;
      const src=start===LITERAL?delta:donor, from=start===LITERAL?at:start;
      if(!len || len>src.length-from || len>n-out) throw new Error("Invalid pack delta segment");
      result.set(src.subarray(from,from+len),out);
      out+=len;
      if(start===LITERAL) at+=len;
    }
    if(out!==n) throw new Error("Incomplete reconstructed pack");
    return check(result,pins.target);
  }
  return {assemble};
})();
