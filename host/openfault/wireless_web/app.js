// SPDX-License-Identifier: MIT
'use strict';
const el = id => document.getElementById(id);
const scenes = {idle:'待機', preparing:'啟動', printing:'列印中', pause:'暫停', filament:'換料', finishing:'收尾', finished:'完成', noise:'外部聲響'};
const phases = {startup:'開機校正', idle:'待機', transition:'階段轉換', learning:'學習運轉基準', checking:'驗證基準', running:'運轉監測', uncertain:'階段未確認', signal_loss:'訊號遺失', cooldown:'收尾確認'};
const hints = {startup:'正在建立環境聲音基準。',learning:'已辨識連續運轉聲，正在建立這次列印的基準。',checking:'正在以新資料驗證基準，尚未啟動警示。',cooldown:'正在確認是否結束運轉。',signal_loss:'請確認麥克風訊號。'};
const links = {waiting:'等待接收器', start:'初始化', scanning:'搜尋裝置', subscribed:'已訂閱，等候封包', receiving:'接收中', stale:'超過 3 秒無資料', disconnected:'藍牙已中斷', complete:'已結束', error:'接收未完成', bluetooth_unavailable:'藍牙無法使用'};
const events = {...links, duplicate:'重複封包',invalid:'無效封包',discontinuity:'序號重新起算',end:'接收結束',anomaly:'板端警示'};
let state, range = 60, lastLog = '', busy = false;
function clock(t) {
  return [Math.floor(t/3600), Math.floor(t/60)%60, Math.floor(t)%60].map(x=>String(x).padStart(2,'0')).join(':');
}
function pill(id, text, tone) {
  el(id).className='pill '+tone;
  el(id).textContent=text;
}
function warn(text) {
  el('notice').hidden=!text;
  el('notice').textContent=text;
}
function renderGraph() {
  if (!state) return;
  const c=el('graph'), w=c.clientWidth, h=c.clientHeight, d=window.devicePixelRatio||1;
  if (!w || !h) return;
  c.width=w*d;c.height=h*d;
  const ctx=c.getContext('2d');
  ctx.scale(d,d);
  const end=state.elapsed, from=end-range, points=state.points.filter(p=>p[0]>=from);
  const values=points.map(p=>p[1]), peak=Math.max(...values);
  el('peak').textContent=values.length?'區間峰值  '+peak+' dBFS':'';
  const top=values.length?Math.min(0,Math.ceil((peak+3)/5)*5):-30;
  const step=values.length?Math.max(5,Math.ceil((top-Math.min(...values)+2)/20)*5):15;
  const x=t=>35+(w-51)*(t-from)/range, y=v=>10+(h-38)*(top-v)/(step*4);
  ctx.font='11px Menlo, monospace';ctx.fillStyle='#a1bcc1';ctx.strokeStyle='#31505a';
  for(let i=0;i<=4;i++){
    const label=top-i*step, yy=y(label);
    ctx.fillText(String(label),0,yy+4);
    ctx.beginPath();ctx.moveTo(35,yy);ctx.lineTo(w-16,yy);ctx.stroke();
  }
  ctx.textAlign='center';
  for(let i=0;i<=5;i++){
    const ago=range*i/5;
    ctx.fillText(ago?'-'+ago+'s':'0s',x(end-ago),h-3);
  }
  const gradient=ctx.createLinearGradient(0,0,0,h-28);
  gradient.addColorStop(0,'#47e6c762');gradient.addColorStop(1,'#47e6c700');
  function draw(group){
    if(!group.length)return;
    ctx.beginPath();
    for (const [t,v] of group) ctx.lineTo(x(t),y(v));
    ctx.lineWidth=1.65;ctx.strokeStyle='#62e6ce';ctx.stroke();
    ctx.lineTo(x(group.at(-1)[0]),h-28);ctx.lineTo(x(group[0][0]),h-28);
    ctx.closePath();ctx.fillStyle=gradient;ctx.fill();
  }
  let group=[];
  for(const point of points){
    if(point[2]){draw(group);group=[];}
    group.push(point);
  }
  draw(group);
}
function render(s) {
  state=s;
  const p=s.packet, replay=s.replay, status=links[s.status]||s.status, count=k=>s.stats[k]||0;
  const usable=p && ['running','idle'].includes(p.phase);
  el('time').textContent=clock(s.elapsed);
  el('date').textContent=s.started_utc?' · '+new Date(s.started_utc).toLocaleString('zh-TW',{hour12:false}):'';
  pill('mode', replay?'歷史回放':s.done?'接收結束':'即時 BLE',replay?'blue':s.done?'':p?'green':'red');
  el('link').textContent=replay?(s.done?'回放完成':s.paused?'已暫停':'回放中'):status;
  warn(s.error?'未完成接收，請檢查權限、韌體與接收紀錄。':!s.done&&!replay&&!p?status+'。收到有效的 OpenFault 封包後才會顯示判斷。':p?.clipped?'收音已削波，請檢查音量與麥克風位置。':'');
  const a=el('action');
  a.hidden=!replay&&s.done;
  a.textContent=replay?(s.done?'重新播放':s.paused?'繼續播放':'暫停播放'):'結束接收';
  el('rms').textContent=p?.rms_dbfs??'—';
  const alert=p?.state==='anomaly'||p?.cal_failed;
  pill('led',p?.led??'無資料',!p?'':alert?'red':usable?'green':'blue');
  el('verdict').textContent=!p?status:p.cal_failed?'校正未通過':usable?phases[p.phase]+(alert?' · 聲音偏離':' · 正常'):phases[p.phase];
  el('interpret').textContent=!p?'尚無有效判斷。':p.cal_failed?'等待重新校正。':usable?(alert?'聲音偏離既有基準，請對照列印動作。':'聲音符合目前基準。'):hints[p.phase]||'尚未確認穩定運轉，暫不判定正常或異常。';
  el('coverage').textContent=(s.phases.running||0).toLocaleString()+' / '+count('received').toLocaleString()+' 筆';
  el('cal').value=p?.boot_cal_pct??0;
  el('pct').textContent=p?p.boot_cal_pct+'%':'—';
  el('score').textContent=usable?(p.score_milli===65535?'≥':'')+(p.score_milli/1000).toFixed(3):'—';
  el('segment').textContent=p?'#'+p.seq16+' · 第 '+p.segment+' 段':'BLE';
  const bands=p?.bands_dbfs||[];
  [...el('bands').children].forEach((bar,i)=>{
    const v=bands[i];
    bar.firstChild.textContent=v??'—';
    const fill=bar.querySelector('i');
    fill.style.height=(p?(126+v)/126*100:0)+'%';
    fill.className=v===Math.max(...bands)?'high':'';
  });
  const vals=[count('received').toLocaleString(),s.hz.toFixed(1)+' /s',count('missing'),count('disconnected'),count('invalid')+' / '+count('duplicate'),count('alerts')];
  el('stats').querySelectorAll('dd').forEach((e,i)=>e.textContent=vals[i]);
  el('markers').hidden=replay||s.done;
  el('journalNote').textContent=replay?'歷史資料，無法新增標記':s.done?'紀錄已保存':'點選下方按鈕標記現場事件';
  const key=JSON.stringify(s.log);
  if(lastLog!==key){
    lastLog=key;
    el('log').replaceChildren(...s.log.map(({t,kind,detail})=>{
      const div=document.createElement('div'), stamp=document.createElement('time');
      stamp.textContent=clock(t);
      const msg=kind==='marker'?'現場標記 · '+scenes[detail]:kind==='phase'?'模型階段 · '+phases[detail]:kind==='gap'?'缺少 '+detail+' 筆':events[kind]||kind;
      div.className='event';div.append(stamp,msg);return div;
    }));
  }
  renderGraph();
}
async function send(scene,edge){
  if(!state||busy)return;
  busy=true;
  try {
    const res=await fetch('/api/marker',{method:'POST',headers:{'Content-Type':'application/json','X-Marker-Token':state.marker_token},body:JSON.stringify({scene,edge})});
    if(!res.ok)throw Error();
  } catch {window.alert('操作未完成，請檢查接收狀態。');}
  finally{busy=false;}
}
el('action').onclick=()=>{
  if(state.replay)send(state.done?'restart':state.paused?'resume':'pause','playback');
  else if(confirm('結束本次接收並保留檔案？這不會停止列印。'))send('receiver','stop');
};
for(const [k,v] of Object.entries(scenes)){
  const b=document.createElement('button');b.textContent=v;b.onclick=()=>send(k,'point');el('markers').append(b);
}
for(const text of ['收到封包','近 5 秒速率','段內缺號','斷線次數','無效 / 重複','警示次數']){
  const div=document.createElement('div'),dt=document.createElement('dt');
  dt.textContent=text;div.append(dt,document.createElement('dd'));el('stats').append(div);
}
for(let i=0;i<12;i++){
  const hz=Math.round(60*125**((i+.5)/12));
  const bar=document.createElement('div');
  bar.className='band';bar.innerHTML='<b>—</b><div class="track"><i></i></div><span></span>';
  bar.lastChild.textContent=hz>=1000?(hz/1000).toFixed(1)+'k':hz;
  el('bands').append(bar);
}
for(const b of el('ranges').children)b.onclick=()=>{
  range=Number(b.dataset.range);
  for(const btn of el('ranges').children)btn.classList.toggle('on',btn===b);
  renderGraph();
};
window.addEventListener('resize',renderGraph);
async function poll(){
  try{
    const res=await fetch('/api/state',{signal:AbortSignal.timeout(2200)});
    if(!res.ok)throw Error();
    render(await res.json());
  }catch{
    if(state)render({...state,status:'disconnected',packet:null,hz:0});
    state=null;
    el('action').hidden=el('markers').hidden=true;
    pill('mode','離線','red');el('link').textContent='無法連線';
    warn('無法連線至本機接收器。圖表僅保留最後一次讀值。');
  }
  setTimeout(poll,document.hidden?1500:state?.done?700:260);
}
poll();
