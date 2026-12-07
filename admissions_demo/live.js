'use strict';
// These are the live pixels being recorded, not a reconstruction after the run.
const byId = id => document.getElementById(id);
const canvas = byId('live-canvas'), ctx = canvas.getContext('2d');
const recordingHD = window.uruhaRecordingHD === true;
if (recordingHD) {
  canvas.width = 1920; canvas.height = 1080;
  ctx.setTransform(canvas.width / 1600, 0, 0, canvas.height / 900, 0, 0);
}
const input = byId('live-input'), status = byId('live-status');
const avatar = byId('avatar-canvas'), start = byId('live-record'), stop = byId('live-stop');
const download = byId('live-download'), send = byId('live-send');
const ink = '#f5f4ff', muted = '#aebbd9', violet = '#d3b0fa', teal = '#8bdfc1', amber = '#f7c488';
let current, previous, pending = '', submittedAt = 0, changeTime = 0, error = '';
let recorder, recordingStarted = 0, pieces = [];
const headers = {'X-Uruha-Live': window.uruhaLiveToken};

function rect(x,y,w,h,color,border,rad=23) {
  ctx.beginPath(); ctx.roundRect(x,y,w,h,rad); ctx.fillStyle=color; ctx.fill();
  if(border){ctx.strokeStyle=border;ctx.lineWidth=2;ctx.stroke();}
}
function text(value,x,y,size=25,color=ink,weight=500) {
  ctx.font=`${weight} ${size}px -apple-system, BlinkMacSystemFont, "PingFang TC", sans-serif`;
  ctx.fillStyle=color; ctx.textBaseline='top'; ctx.fillText(String(value || ''),x,y);
}
function lines(value,x,y,w,max=3,size=31,color=ink) {
  const rows=[]; let row='';
  ctx.font=`500 ${size}px -apple-system, BlinkMacSystemFont, "PingFang TC", sans-serif`;
  for (const char of String(value || '')) {
    if (char==='\n' || (row && ctx.measureText(row+char).width>w)) {rows.push(row); row='';}
    if(char!=='\n') row+=char;
  }
  if(row) rows.push(row);
  const shown=rows.slice(0,max);
  if(rows.length>max) shown[max-1]=`${shown[max-1].slice(0,-1)}…`;
  shown.forEach((line,i)=>text(line,x,y+i*(size+8),size,color));
}
function node(x,y,w,h,step,title,active,color=violet) {
  rect(x,y,w,h,active?'#232943':'#1a2134',active?color:'#394461');
  text(step,x+20,y+19,19,color,780); text(title,x+20,y+49,26,ink,720);
}
function arrow(x1,y,x2,active,phase,color=violet) {
  ctx.strokeStyle=active?color:'#4a5270';ctx.lineWidth=3;ctx.beginPath();ctx.moveTo(x1,y);ctx.lineTo(x2,y);
  ctx.lineTo(x2-8,y-7);ctx.moveTo(x2,y);ctx.lineTo(x2-8,y+7);ctx.stroke();
  if(active){ctx.fillStyle=color;ctx.beginPath();ctx.arc(x1+(x2-x1)*phase,y,5,0,Math.PI*2);ctx.fill();}
}
const short = id => id ? ` · ${String(id).slice(0,10)}` : '';
function facts(rows,x,y,w,writes=false) {
  if(!rows.length) {lines('本輪未證實有記憶被帶入回覆',x,y,w,2,23,muted);return;}
  const label={used:'採用到回覆',passed:'送入規劃',current:'現在的偏好',historical:'舊值保留為歷史',episode:'事件紀錄',log:'聊天日誌'};
  rows.slice(0,writes&&rows.length>2?3:2).forEach((entry,i)=>{
    text(`${label[entry.kind] || ''}${short(entry.id)}`,x,y+i*53,17,writes?teal:violet,670);
    lines(entry.text,x,y+22+i*53,w,1,23);
  });
}
function draw(now) {
  const busy=!!pending, row=current, old=busy?current:previous;
  const active=now-changeTime<2400, phase=((now/720)%1);
  const bg=ctx.createLinearGradient(0,0,1600,900);bg.addColorStop(0,'#171735');bg.addColorStop(.67,'#0f1829');bg.addColorStop(1,'#15273a');
  ctx.fillStyle=bg;ctx.fillRect(0,0,1600,900);
  ctx.fillStyle='#23314b';for(let x=16;x<1600;x+=32)for(let y=16;y<900;y+=32)ctx.fillRect(x,y,1,1);
  text('URUHA BRAIN / LIVE',42,28,24,violet,800);
  text('對話、記憶與下一句',42,63,41,ink,780);
  text(`● ${busy?'本機運算中':row?'當輪資料已入帳':'等待第一句'}${recordingStarted ? `  /  REC ${(Math.max(0,now-recordingStarted)/1000).toFixed(1)}s` : ''}`,1080,50,24,busy?amber:teal,690);
  rect(42,125,1516,302,'#191f35','#42496c');
  text(`你說 · 第 ${busy?(row?.turn||0)+1:row?.turn||'—'} 輪`,68,151,24,violet,750);
  lines(busy?pending:row?.user||'還沒有送出任何輸入。',68,190,925,2,35);
  text('UruhaBrain · 實際日文回覆',68,274,24,teal,750);
  lines(busy?`等待實際回覆… ${((now-submittedAt)/1000).toFixed(1)} 秒`:error||row?.reply||'尚未產生回覆。',68,316,925,3,33,busy?amber:ink);
  if (avatar.dataset.avatar==='ready') { try {ctx.drawImage(avatar,1196,130,292,283);} catch {} }
  else {text('本機角色',1196,224,32,violet,650);text('未載入 VRM',1196,270,22,muted);}

  const x1=42,x2=420,x3=798,x4=1176,y=474,w=352,h=288;
  node(x1,y,w,h,'01 / 來源','實際取用的記憶',!!row?.reads?.length,violet);
  node(x2,y,w,h,'02 / 輸出','本輪資訊更新',!!row&&!busy,teal);
  node(x3,y,w,h,'03 / 先留下','下一句預測',(!busy&&row?.prediction?.status==='sealed')||!!old?.prediction,violet);
  node(x4,y,w,h,'04 / 等下一句','預測驗證',!busy&&['supported','contradicted'].includes(row?.verification?.status),teal);
  arrow(x1+w,y+130,x2,!busy&&!!row?.reads?.length,phase);
  arrow(x2+w,y+130,x3,active&&!!row,phase,teal);
  arrow(x3+w,y+130,x4,active&&!!row?.verification?.id,phase);
  if(busy) {
    lines('等待本輪資料；不會提前填寫記憶或回答。',x1+20,y+114,w-40,3,25,muted);
    lines('尚未完成這一輪',x2+20,y+114,w-40,3,25,muted);
  } else {
    facts(row?.reads||[],x1+20,y+112,w-40);
    if(row) facts(row.writes,x2+20,y+108,w-40,true);
    else lines('尚無本輪寫入',x2+20,y+114,w-40,3,25,muted);
  }
  const pred=(busy?old:row)?.prediction;
  if(pred?.status==='sealed') {
    text(busy?'前輪已封存 · 不回改':'已封存 · 尚未讀下一句',x3+20,y+109,20,teal,720);
    lines(pred.policy,x3+20,y+145,w-40,1,26);
    lines(pred.text,x3+20,y+181,w-40,2,22,muted);
    text((pred.commitment||'').slice(0,14),x3+20,y+247,18,violet,650);
  } else lines('沒有足夠的本輪預測證據',x3+20,y+114,w-40,3,25,muted);
  const verify=busy?null:row?.verification;
  const map={supported:'下一句支持原判斷',contradicted:'下一句否定原判斷',unknown:'下一句仍無法判定',unlinked:'有前輪預測，這句未能連上'};
  lines(map[verify?.status] || '尚無已連結的後續回饋',x4+20,y+115,w-40,3,25,verify?.status==='supported'?teal:muted);
  if(verify?.prior_turn) {
    text(`對應第 ${verify.prior_turn} 輪`,x4+20,y+207,21,violet,660);
    text(String(verify.id||'').slice(0,21),x4+20,y+240,16,muted);
  }
  rect(42,792,1516,62,'#192237','#33435f',12);
  text(row?`紀錄 #${row.turn}  ·  ${row.trace_count} 個原始流程節點  ·  ${typeof row.latency_seconds==='number'?row.latency_seconds.toFixed(2)+' 秒':'耗時未記錄'}`:'未送出：沒有回覆或記憶被預填',62,809,23,muted);
  if(row) text(`真實資料列  ${row.source_digest.slice(0,14)}`,1084,811,20,muted,650);
  text('錄製的是本頁即時畫面｜預測只指接下來的對話反應，不指當事人的私下想法。',44,870,19,muted);
  requestAnimationFrame(draw);
}
requestAnimationFrame(draw);

byId('live-form').addEventListener('submit',async event=>{
  event.preventDefault(); const value=input.value.trim(); if(!value||pending)return;
  pending=value;submittedAt=performance.now();error='';input.value='';input.disabled=send.disabled=true;
  status.textContent='已送入本機引擎，等待實際回覆…';
  try{
    const res=await fetch('/api/interpret',{method:'POST',headers:{...headers,'Content-Type':'application/json'},body:JSON.stringify({text:value})});
    const data=await res.json(); if(!res.ok||!data.turn||data.turn.user!==value)throw Error('invalid turn');
    previous=current;current=data.turn;changeTime=performance.now();
    status.textContent=`第 ${current.turn} 輪：${current.reply}`;
  } catch {error='這一輪沒有成功交付。';status.textContent=error;}
  finally {pending='';input.disabled=send.disabled=false;input.focus();}
});

const captureType=typeof MediaRecorder==='function' && typeof canvas.captureStream==='function' &&
  ['video/mp4','video/webm;codecs=vp8','video/webm'].find(mime=>MediaRecorder.isTypeSupported(mime));
if(!captureType){start.disabled=true;status.textContent='本瀏覽器不支援在頁內錄影，聊天仍可操作。';}
start.addEventListener('click',()=>{
  if(!captureType||recordingStarted)return;
  pieces=[]; const frames=canvas.captureStream(24);
  recorder=new MediaRecorder(frames,{mimeType:captureType,videoBitsPerSecond:recordingHD?6000000:3000000});
  recorder.ondataavailable=ev=>{if(ev.data.size)pieces.push(ev.data);};
  recorder.onstop=async()=>{
    for(const track of frames.getTracks())track.stop();
    const mime=captureType.split(';')[0];const file=new Blob(pieces,{type:mime});
    if(download.href.startsWith('blob:'))URL.revokeObjectURL(download.href);
    download.href=URL.createObjectURL(file);download.download=`UruhaBrain_live.${mime==='video/mp4'?'mp4':'webm'}`;download.hidden=false;
    try{
      const res=await fetch('/api/recording',{method:'POST',headers,body:file});
      if(!res.ok)throw Error('not saved');const saved=await res.json();status.textContent=`原始實錄已保存：${saved.name}`;
    }catch{status.textContent='錄影可用；可按「另存原始錄影」存到電腦。';}
    start.disabled=false;
  };
  recorder.start(750);recordingStarted=performance.now();start.disabled=true;stop.disabled=false;
  status.textContent='錄影中。只錄這個頁面的圖，不錄桌面和麥克風。';input.focus();
});
stop.addEventListener('click',()=>{
  if(recorder?.state==='recording'){recorder.stop();recordingStarted=0;stop.disabled=true;status.textContent='正在保存原始實錄…';}
});
