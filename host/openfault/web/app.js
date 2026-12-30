/* SPDX-License-Identifier: MIT */
const $=id=>document.getElementById(id);
let snapshot=null, activeScene=null;
const bandEdges=Array.from({length:13},(_,i)=>60*Math.pow(125,i/12));
function plot(id,values,min,max,lines=[]){
 const c=$(id),ctx=c.getContext('2d'),w=c.width,h=c.height,p=45;
 ctx.clearRect(0,0,w,h);ctx.font='14px system-ui';ctx.lineWidth=1;
 const y=v=>h-28-(Math.max(min,Math.min(max,v))-min)/(max-min)*(h-48);
 for(let i=0;i<5;i++){let v=min+(max-min)*i/4;ctx.strokeStyle='#253247';ctx.beginPath();ctx.moveTo(p,y(v));ctx.lineTo(w,y(v));ctx.stroke();ctx.fillStyle='#9baac0';ctx.fillText(v.toFixed(0),2,y(v)+5);}
 for(const [v,color] of lines){ctx.strokeStyle=color;ctx.setLineDash([7,6]);ctx.beginPath();ctx.moveTo(p,y(v));ctx.lineTo(w,y(v));ctx.stroke();}ctx.setLineDash([]);
 ctx.strokeStyle='#64d6cf';ctx.lineWidth=2;ctx.beginPath();let started=false;
 values.forEach((v,i)=>{if(v===null){started=false;return;}let x=p+(w-p)*i/Math.max(1,values.length-1);if(!started){ctx.moveTo(x,y(v));started=true;}else ctx.lineTo(x,y(v));});ctx.stroke();
}
function db(e){return e.v===2?e.rms_dbfs_centi/100:e.rms_milli>0?20*Math.log10(e.rms_milli/1000):null;}
function resetNames(flags){if(flags===undefined)return 'Not observed';let names=[[26,'PIN'],[27,'POWER'],[28,'SOFTWARE'],[29,'IWDG'],[30,'WWDG'],[31,'LOW POWER']].filter(([bit])=>((flags>>>bit)&1)).map(([,name])=>name);return names.length?names.join(' + '):'No flags (possibly cleared earlier)';}
function drawIndicator(indicator){
 const {pattern,status}=indicator||{status:'offline'};
 const labels={LD1:'Green · normal',LD2:'Red · anomaly',LD3:'Blue · calibrating',LD2_LD3:'Alternating red and blue · calibration failed'};
 const unknown={waiting:'Waiting for a new feature',stale:'Unknown · USB data stale',error:'Unknown · capture error',ended:'Capture ended',unsupported:'Normal microphone v2 only',missing_summary:'Unknown · calibration summary missing',offline:'Unknown · server unavailable'};
 const active=['live','replay'].includes(status)&&labels[pattern]?pattern.split('_'):[];
 for(const lamp of $('indicator').querySelectorAll('[data-led]'))lamp.classList.toggle('lit',active.includes(lamp.dataset.led));
 const text=active.length?(status==='replay'?'Replay · ':'USB · ')+labels[pattern]:unknown[status]||'Unknown';
 if($('ledNote').textContent!==text)$('ledNote').textContent=text;
 if(['offline','stale','error','ended','waiting','missing_summary'].includes(status)){
  $('state').textContent=status==='ended'?'ENDED':status==='waiting'?'WAITING':'UNKNOWN';$('state').className='';
  $('score').textContent='—';$('db').textContent='—';$('calibration').textContent=text;
 }
}
function drawShadow(data){
 const panel=$('shadow');
 panel.hidden=true;
 if(!data)return;
 const last=data.rows.findLast(r=>['shadow','boot','calibration_reset'].includes(r.event?.type))?.event;
 if(last?.type!=='shadow')return;
 // A B1 release can occur after the measured feature but before its delayed report.
 const boundary=data.rows.findLast(r=>r.event?.seq===last.feature_seq||['boot','calibration_reset'].includes(r.event?.type))?.event;
 if(boundary && boundary.seq!==last.feature_seq)return;
 const score=last.mse_milli<0?'Skipped':(last.mse_milli/1000).toFixed(3);
 const mode=data.replay?'Replay':data.summary.error?'Stopped':data.finished?'Ended':
  data.indicator?.status==='stale'?'Stale':'Last sample';
 $('shadowSeq').textContent=mode+' · window '+last.feature_seq;
 $('shadowScore').textContent='Sampled reconstruction error '+score+' · '+last.valid+' scored · '+last.skipped+' skipped · '+last.late+' over budget';
 if(last.fit_state!==undefined){
  const fitted=last.fit_milli<0?'—':(last.fit_milli/1000).toFixed(3);
  $('shadowScore').textContent+=' · Band fit '+last.fit_state+' · Adjusted error '+fitted;
 }
 const policy=!data.boot?'LED policy unknown':data.boot.decision==='ae_v3'?'Sampled boot fit · phase decisions drive LEDs':['ae_v1','ae_v2'].includes(data.boot.decision)?'LEDs use the adjusted model error':'LEDs use the level detector';
 $('shadowTimings').textContent='Peaks since boot in µs · Signal processing '+last.dsp_us+' · Inference '+last.infer_us+' · Formatting '+last.format_us+' · Feature TX '+last.tx_us+' · Full loop '+last.loop_us+' · '+policy;
 panel.hidden=false;
}
let refreshing=false;
async function refresh(){
 if(refreshing)return;
 refreshing=true;
 const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),1800);
 try{
  const response=await fetch('/api/state',{signal:controller.signal});if(!response.ok)throw Error('Local server unavailable');snapshot=await response.json();
  const {rows,summary:s,boot}=snapshot,features=rows.filter(r=>r.event?.seq!==undefined&&r.event?.v).map(r=>r.event),e=features.at(-1);
  $('mode').textContent=snapshot.replay?'REPLAY / EXISTING LABELS':s.raw_capture?'EXPERIMENT / RAW AUDIO':'LIVE USB / FEATURES ONLY';
  $('progress').textContent=s.error?'Capture stopped: '+s.error:snapshot.finished?(s.missing_sequence_events?'Capture ended with gaps · ':'Capture finished · ')+s.feature_events+' windows':s.feature_events+' windows received';
  $('notice').textContent=snapshot.replay?'Replay demonstration. Scene labels are the saved operator markers.':s.raw_capture?'EXPERIMENTAL RAW CAPTURE — audio is being saved locally. Keep the room free of speech.':'Normal monitoring stores features only. Operator markers provide the scene labels.';
  if(s.missing_sequence_events)$('notice').textContent='Sequence gaps detected. This session is not accepted as continuous. Inspect the saved quality counters and original journal.';
  const entry=boot?boot.enter_milli/1000:e?.phase?3:6,exit=boot?boot.exit_milli/1000:e?.phase?1.5:3;
  if(e){
   const energy=db(e);$('db').textContent=energy===null?'Below v1 resolution':energy.toFixed(2)+' dBFS';
   $('dbNote').textContent=e.v===1?'v1 approximation · legacy gain 8 · truncated RMS':'24-bit full scale · not dB SPL';
   $('score').textContent=(e.score_milli/1000).toFixed(2);$('threshold').textContent=e.v===1?'Entry ≥6 for 3 windows · legacy immediate recovery':boot?`Entry ≥${entry} / recovery ≤${exit}`:'Boot not captured · thresholds unknown (plots show initial 6/3)';
   $('state').textContent=e.state.toUpperCase();$('state').className=e.state;
   $('calibration').textContent=e.v===2?`${e.settling?'Settling · ':''}${e.cal_seen}/${e.cal_target} collected · ${e.cal_accepted} accepted · ${e.cal_rejected} excluded`:'Legacy calibration: 32 windows; progress unavailable';
   if(e.state==='calibrating')$('score').textContent='—';
   const energyPoints=[],scores=[],tail=features.slice(-600);tail.forEach((f,i)=>{if(i&&((f.seq-tail[i-1].seq)>>>0)!==1){energyPoints.push(null);scores.push(null);}energyPoints.push(db(f));scores.push(f.state==='calibrating'?null:f.score_milli/1000);});
   plot('energy',energyPoints,-120,0);plot('scores',scores,0,Math.max(10,Math.min(100,Math.max(...scores))),e.v===1?[[6,'#ff987e']]:[[entry,'#ff987e'],[exit,'#e7c582']]);
   const model=!!e.phase||['ae_v1','ae_v2','ae_v3'].includes(boot?.decision);
   $('scoreCaption').textContent=e.v===1?'Legacy linear rule':!boot?'LED policy unknown':model?'Adjusted reconstruction error (MSE)':'Bidirectional dB rule';
   if(model && e.state!=='calibrating' && (e.clipped||e.rms_dbfs_centi < -12000)){
    $('score').textContent='—';$('threshold').textContent='Invalid signal counts toward the alert';
   }
   $('bands').replaceChildren();$('bandNote').textContent=e.v===1?'v1 did not record band energies.':model?'Twelve model inputs · baseline frozen after automatic calibration.':'Twelve logarithmic bands.';
   (e.bands_dbfs_centi||[]).forEach((b,i)=>{const bar=document.createElement('div');bar.className='band';bar.style.height=Math.max(5,(b/100+160)/160*175)+'px';const label=document.createElement('span');label.textContent=bandEdges[i]<1000?Math.round(bandEdges[i])+' Hz':(bandEdges[i]/1000).toFixed(1)+'k Hz';const value=document.createElement('small');value.textContent=(b/100).toFixed(0);bar.append(label,value);$('bands').append(bar);});
  }
  const cal=snapshot.calibration;
  const hostRejected=cal?.valid && s.printer_baseline_usable===false;
  const lastSignal=rows.findLast(r=>r.event?.seq!==undefined||['boot','calibration_reset'].includes(r.event?.type))?.event;
  if(e?.phase && e.phase!=='startup' && cal?.valid!==false){
   const phaseName={idle:'Idle',running:'Monitoring operation',cooldown:'Possible end of operation · checking for idle',transition:'Transition',uncertain:'Unconfirmed sound',learning:'Fitting operating reference',checking:'Checking new reference',signal_loss:'Signal unavailable'};
   $('calibration').textContent=phaseName[e.phase]+(hostRejected?' · boot fit excluded from printer data':'');
   $('state').textContent=e.state==='calibrating'?e.phase.toUpperCase():e.state.toUpperCase();
   $('scoreCaption').textContent='Phase decision · boot diagnostic '+(e.base_milli/1000).toFixed(2);
   $('threshold').textContent=e.phase==='running'?'24 of 32 windows · enter ≥3 / recover ≤1.5':'Acoustic phase · '+e.phase;
   if(e.phase==='signal_loss')$('score').textContent='—';
  }else if(hostRejected && ['ae_v2','ae_v3'].includes(boot?.decision) && cal.std_db_centi>300){
   $('calibration').textContent='Ambient fit accepted · '+(cal.std_db_centi/100).toFixed(2)+' dB spread · excluded from labeled printer baselines';
   $('scoreCaption').textContent='Live model score against the ambient reference';
  }else if(cal?.valid===false||hostRejected){
   const reason=hostRejected||cal.reason==='unstable_baseline'
    ? `Unstable baseline · standard deviation ${(cal.std_db_centi/100).toFixed(2)} dB`
    : ({no_signal:'Signal too low',excess_rejection:'Too few usable windows',invalid_band_reference:'Invalid signal during band calibration',model_reference_mismatch:'Reference exceeded the model alert limit'}[cal.reason]||'Calibration rejected');
   $('state').textContent=hostRejected?'HOST REJECTED BASELINE':'CALIBRATION FAILED';$('state').className='anomaly';
   $('score').textContent='—';
   if(hostRejected)$('scoreCaption').textContent='Board scores excluded · baseline too variable';
   $('calibration').textContent=reason+(snapshot.replay||snapshot.finished?'':['ae_v2','ae_v3'].includes(boot?.decision)?' · Up to two automatic retries. Keep the setup steady.':' · Wait for steady operation, then press and release B1.');
  }else if(!cal && lastSignal?.type){
   $('state').textContent='CALIBRATING';$('state').className='calibrating';
   $('calibration').textContent='Waiting for the first window';$('score').textContent='—';
  }else if(!cal && s.printer_baseline_usable===false && e?.state!=='calibrating'){
   $('state').textContent='BASELINE UNKNOWN';$('state').className='calibrating';$('score').textContent='—';
   $('calibration').textContent='No calibration summary in this session';
  }
  $('gaps').textContent=s.missing_sequence_events;$('overruns').textContent=s.overruns;$('clips').textContent=s.clipped_samples;$('reset').textContent=resetNames(boot?.reset_flags);$('boots').textContent=s.boot_events+' / '+s.calibration_resets;
  $('quality').textContent=snapshot.calibration?JSON.stringify(snapshot.calibration,null,2):'Calibration summary not observed';
  activeScene=s.active_scene;$('markerStatus').textContent=activeScene?'Active scene: '+activeScene:'No active scene';
  $('start').disabled=snapshot.replay||snapshot.finished||!!s.error||!!activeScene;$('end').disabled=snapshot.replay||snapshot.finished||!!s.error||!activeScene;
  $('markerLog').replaceChildren();for(const row of rows.filter(r=>r.event?.type==='marker').slice(-20)){const li=document.createElement('li');li.textContent=`${row.host_time_utc||''} · ${row.event.edge.toUpperCase()} · ${row.event.scene}`;$('markerLog').append(li);}
  drawShadow(snapshot);
  drawIndicator(snapshot.indicator);
 }catch(error){
  snapshot=null;drawShadow(null);drawIndicator(null);$('start').disabled=$('end').disabled=true;
  $('progress').textContent='Connection unavailable: '+error.message;
 }
 finally{clearTimeout(timer);refreshing=false;}
}
async function mark(edge){if(!snapshot||snapshot.finished||snapshot.replay)return;const scene=edge==='end'?activeScene:$('scene').value;try{const r=await fetch('/api/marker',{method:'POST',headers:{'Content-Type':'application/json','X-Marker-Token':snapshot.marker_token},body:JSON.stringify({scene,edge})});const result=await r.json();if(!r.ok)throw Error(result.error);await refresh();}catch(error){$('markerStatus').textContent=error.message;}}
$('start').addEventListener('click',()=>mark('start'));$('end').addEventListener('click',()=>mark('end'));
document.addEventListener('keydown',event=>{if(event.repeat||/INPUT|TEXTAREA|SELECT/.test(event.target.tagName)||event.metaKey||event.ctrlKey||event.altKey)return;if(event.key.toLowerCase()==='s')mark('start');if(event.key.toLowerCase()==='e')mark('end');});
refresh();setInterval(refresh,250);
