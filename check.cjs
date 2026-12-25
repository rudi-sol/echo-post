const {spawn}=require('node:child_process'), {once}=require('node:events');
const {join}=require('node:path'), {pathToFileURL}=require('node:url');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const chrome=spawn(process.env.CHROME||'chromium',['--headless','--disable-gpu','--disable-background-networking',
  ...(process.env.CHROME_NO_SANDBOX?['--no-sandbox']:[]),'--remote-debugging-pipe','about:blank'],{stdio:['ignore','ignore','pipe','pipe','pipe']});
chrome.stderr.resume();
let rest='',seq=0;const pending=new Map(),errors=[];
const done=once(chrome,'exit');
chrome.stdio[4].on('data',chunk=>{
  rest+=chunk.toString();
  for(let i=rest.indexOf('\0');i>=0;i=rest.indexOf('\0')){
    const r=JSON.parse(rest.slice(0,i)); rest=rest.slice(i+1);
    if(r.method==='Runtime.exceptionThrown') errors.push(r.params.exceptionDetails.text);
    if(r.id){const v=pending.get(r.id);pending.delete(r.id);r.error?v.reject(Error(JSON.stringify(r.error))):v.resolve(r.result);}
  }
});
function send(method,params={},sessionId){
  return new Promise((resolve,reject)=>{
    const id=++seq;pending.set(id,{resolve,reject});
    chrome.stdio[3].write(JSON.stringify({id,method,params,sessionId})+'\0');
  });
}
const timer=setTimeout(()=>{console.error('Timed out');chrome.kill();process.exitCode=1;},60000);
(async()=>{
  const {targetId}=await send('Target.createTarget',{url:'about:blank'});
  const {sessionId}=await send('Target.attachToTarget',{targetId,flatten:true});
  const call=(m,p)=>send(m,p,sessionId);
  const evalPage=async(expression)=>{
    const r=await call('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true,userGesture:true});
    if(r.exceptionDetails)throw Error(r.exceptionDetails.exception?.description||r.exceptionDetails.text);
    return r.result.value;
  };
  await call('Runtime.enable');
  await call('Network.enable');
  await call('Network.emulateNetworkConditions',{offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});
  await call('Emulation.setDeviceMetricsOverride',{width:320,height:640,deviceScaleFactor:1,mobile:false});
  await call('Page.navigate',{url:pathToFileURL(join(__dirname,'index.html')).href});
  for(let i=0;i<100&&!await evalPage("document.querySelectorAll('summary').length===8");i++) await new Promise(r=>setTimeout(r,20));
  for(let i=0;i<8;i++){
    const sel="document.querySelectorAll('summary')["+i+"]";
    await evalPage(sel+".focus()");
    for(const type of ['keyDown','keyUp'])await call('Input.dispatchKeyEvent',{type,key:'Enter',code:'Enter',windowsVirtualKeyCode:13,...(type==='keyDown'?{text:'\r',unmodifiedText:'\r'}:{})});
    assert(await evalPage(sel+'.parentElement.open'));
  }
  assert(await evalPage('document.documentElement.scrollWidth<=320'));
  const rows=await evalPage("[...document.querySelectorAll('section')].map(s=>[...s.querySelectorAll('samp')].map(n=>n.innerText.replaceAll('−','-').split(' · ').map(Number)))");
  const answers=await evalPage("[...document.querySelectorAll('section')].map(s=>s.querySelectorAll('details')[1].innerText)");
  for(const [card,[a,b]] of rows.entries()){
    let max=1,hits=[];
    for(let i=0;i<a.length;i++)for(let j=0;j<b.length;j++){
      let k=1;
      while(i+k<a.length&&j+k<b.length&&a[i+k]-a[i]===b[j+k]-b[j])k++;
      if(k>max){hits=[];max=k;}
      if(k===max&&k>1)hits.push('Call notes '+(i+1)+'–'+(i+k)+' → reply notes '+(j+1)+'–'+(j+k));
    }
    assert.equal(hits.length,(answers[card].match(/Call notes /g)||[]).length);
    if(!hits.length)assert.match(answers[card],/No two consecutive/);
    for(const hit of hits)assert(answers[card].includes(hit));
  }
  const clips=await evalPage("(async()=>{let n=0;for(const a of document.querySelectorAll('audio')){const end=new Promise((res,rej)=>{a.onended=res;a.onerror=rej});await a.play();await end;n++;}return n})()");
  assert.equal(clips,11);assert.deepEqual(errors,[]);
  console.log('Offline at 320px: four visual keys verified; eleven recordings played to the end.');
})().catch(err=>{console.error(err);process.exitCode=1;}).finally(async()=>{clearTimeout(timer);chrome.kill();await done;});
