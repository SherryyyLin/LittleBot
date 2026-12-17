import {LabLink} from './transport.js';
import {Plots, decodePath} from './plots.js';
import {words, icon} from './words.js';

const byId = id => document.getElementById(id);
const all = selector => [...document.querySelectorAll(selector)];
const actions = ['dance','think','nap'];
const plots = new Plots();
const link = new LabLink(receive);
const defaults = () => ({mode:'auto',phase:'idle',counts:[0,0,0],selected:[[],[],[]],groups:[[],[],[]],face:'neutral',mute:false,rev:-1,hand:0,faults:[],ready:false});
let english = localStorage.getItem('little-lang') === 'en';
let text = words(english);
let state = defaults(), selected = 'dance', kind = 'off', historyIndex = -1;
let cache = {}, result = null, notice = '', lastState = '', toastTimeout, noticeTimeout;
let reading = Promise.resolve(), transfer = false, activePointer = null, running = false;
let records = [];
try { records = JSON.parse(localStorage.getItem('little-logs') || '[]'); } catch {}
const audio = new Audio();
const connected = () => ['ble','usb','sim'].includes(kind);
const recording = () => ['ready','record'].includes(state.phase);
const available = () => connected() && !transfer && ['idle','sleep','feedback'].includes(state.phase);
const count = action => state.counts[actions.indexOf(action)];
const pool = action => state.selected[actions.indexOf(action)];
// Only actions with three mutually similar examples can participate in a guess.
const countLearned = () => state.selected.filter(indices => indices.length>=3).length;
const naming = (label,key) => { byId(label).textContent = text(key); };
const setLabel = (button,key) => {
  button.title = text(key);
  button.setAttribute('aria-label', text(key));
};

function toast(message) {
  clearTimeout(toastTimeout);
  byId('toast').textContent = message;
  byId('toast').hidden = false;
  toastTimeout = setTimeout(()=>byId('toast').hidden=true,3500);
}

function report(error) {
  if (['cancelled','NotFoundError','AbortError'].includes(error.message) || error.name === 'NotFoundError') return;
  const detail = text(error.message) === error.message ? text('error') : text(error.message);
  if (byId('connect').open) byId('connectMsg').textContent = detail;
  else toast(detail);
}

// Send a command through the active connection and report errors in the interface.
async function command(op, params={}) {
  try {
    const reply = await link.send(op,params);
    if (op === 'calibrate') toast(text('calibrated'));
    if (['teach','guess','cancel','clear','forget','undo','stop'].includes(op)) {
      result = null;
      drawResult();
    }
    if (['teach','guess'].includes(op)) plots.clear();
    return reply;
  } catch (error) { report(error); return null; }
}

function storeLog() {
  records = records.slice(-1000);
  try { localStorage.setItem('little-logs', JSON.stringify(records)); } catch {}
}

function log(event, values) {
  const row = {at:new Date().toISOString(),device:kind,event,...values};
  records.push(row);
  storeLog();
  return row;
}

function cardMarkup(name) {
  return `<article class="card" data-action="${name}">
    <button class="action-head" data-cmd="view"><img src="assets/${name}.svg" alt=""><span><b data-msg="${name}"></b><small data-msg="hint${name}"></small></span>
      <svg class="thumb" viewBox="0 0 56 48" aria-hidden="true"><polyline/></svg></button>
    <div class="progress"><i></i><i></i><i></i><span></span></div>
    <div class="capacity"><span></span><b></b></div>
    <div class="actions"><button class="teach" data-cmd="teach" data-icon="plus"><span></span></button>
      <button class="outline" data-cmd="show" data-icon="play"><span></span></button></div>
  </article>`;
}

byId('cards').innerHTML = actions.map(cardMarkup).join('');
for (const element of all('[data-icon]')) element.insertAdjacentHTML('afterbegin',icon(element.dataset.icon));

function updateLanguage() {
  text = words(english);
  document.documentElement.lang = english ? 'en' : 'zh-CN';
  document.title = english ? 'Little Robot Lab' : 'Little Robot Lab · 小机器人学习实验室';
  for (const element of all('[data-msg]')) element.textContent = text(element.dataset.msg);
  for (const element of all('[data-tip]')) setLabel(element,element.dataset.tip);
  byId('lang').lastChild.textContent = english ? '中文' : 'EN';
  drawResult();
  paint();
}

// Display the scores and the winner reported by the robot or simulator.
function drawResult() {
  const section = byId('result');
  section.hidden = !result;
  if (!result) return;
  byId('scores').innerHTML = actions.map((action,index) => {
    const score = result.scores[index];
    return `<div class="score">${text(action)}<span>${score??'—'}</span><progress max="100" value="${score??0}"></progress></div>`;
  }).join('');
  let controls = text('guessTitle')+text(result.winner || 'noMatch');
  if (result.rated) controls += ` · ${text('rated')}`;
  else if (!result.edit) {
    if (result.winner) controls += `<button class="outline" id="rightAnswer">${text('correct')}</button>`;
    controls += `<button class="ghost" id="wrongAnswer">${text('wrong')}</button>`;
  } else {
    controls = `<label for="actual">${text('actual')}</label><select id="actual">${actions.map(action=>`<option value="${action}">${text(action)}</option>`).join('')}</select>
      <label><input type="checkbox" id="useExample">${text('addExample')}</label><button class="primary" id="confirm">${text('confirm')}</button>
      <button class="iconbtn" id="back" aria-label="${text('cancel')}">${icon('close')}</button>`;
  }
  byId('feedback').innerHTML = controls;
  byId('rightAnswer')?.addEventListener('click',()=>rate(result.winner,false));
  byId('wrongAnswer')?.addEventListener('click',()=>{result.edit=true;drawResult();});
  byId('back')?.addEventListener('click',()=>{result.edit=false;drawResult();});
  byId('confirm')?.addEventListener('click',()=>rate(byId('actual').value,byId('useExample').checked));
}

// Record the evaluation separately from any request to teach the corrected gesture.
async function rate(actual, learn) {
  const original = result;
  if (learn) {
    if (!available()) return toast(text('busy'));
    if (!await command('correct',{action:actual,guess:original.guess})) return;
  }
  original.row.actual = actual;
  original.rated = true;
  storeLog();
  drawResult();
}

// Distinguish model examples, similar reserves, and other saved gestures.
function sampleStatus(index) {
  if (index>=count(selected)) return 'emptySlot';
  if (pool(selected).includes(index)) return 'included';
  return state.groups[actions.indexOf(selected)].includes(index)?'reserve':'held';
}

function modelLabel() {
  return text(selected)+(historyIndex<0?'':` · #${historyIndex+1} ${text(sampleStatus(historyIndex))}`);
}

function historyOptions() {
  const dropdown = byId('history');
  if (historyIndex >= count(selected)) historyIndex = -1;
  const options = [text('fused'), ...Array.from({length:count(selected)},(_,index)=>`${text('sample')} ${index+1} · ${text(sampleStatus(index))}`)];
  const key = options.join(',');
  if (dropdown.dataset.key !== key) {
    dropdown.replaceChildren(...options.map((name,index)=>new Option(name,index-1)));
    dropdown.dataset.key = key;
  }
  dropdown.value = historyIndex;
  dropdown.disabled = options.length === 1 || transfer;
  byId('bank').hidden = !count(selected);
  byId('bankTitle').textContent = `${text(selected)} · ${text('bank')}`;
  naming('bankHelp', count(selected)===12?'slotFull':'slotHint');
  const slots = byId('slots');
  if (slots.dataset.key !== key) {
    slots.dataset.key = key;
    slots.replaceChildren(...Array.from({length:12},(_,index)=>{
      const button = document.createElement('button');
      button.className = sampleStatus(index);
      button.textContent = String(index+1).padStart(2,'0');
      button.title = `${text('sample')} ${index+1} · ${text(button.className)}`;
      button.setAttribute('aria-label',button.title);
      button.onclick = ()=>view(selected,index);
      return button;
    }));
  }
  [...slots.children].forEach((button,index)=>{
    button.disabled = transfer || index>=count(selected);
    button.setAttribute('aria-pressed',index===historyIndex);
  });
  byId('backToModel').disabled = transfer || historyIndex===-1;
}

function showPath(path, duration=0) {
  plots.show(path,duration);
  byId('empty').hidden = Boolean(path.length || plots.compare && plots.ink.length);
  byId('modelLabel').hidden = !path.length;
  byId('modelLabel').textContent = modelLabel();
  byId('replay').disabled = !path.length;
}

// An index of -1 selects the fused path. Nonnegative indices select examples.
function view(action, index=-1, duration=0) {
  if (transfer) return;
  selected = action;
  historyIndex = index;
  historyOptions();
  const key = `${action}:${index}`;
  showPath(cache[key] || [],duration);
  for (const card of all('.card')) card.classList.toggle('picked',card.dataset.action===action);
  if (count(action) && !cache[key]) getPath(action,index,duration);
}

function getPath(action, index=-1, duration=0) {
  const revision = state.rev, session = link.generation, key = `${action}:${index}`;
  reading = reading.then(async()=>{
    if (session!==link.generation || revision!==state.rev || !connected()) return;
    const path = cache[key] || decodePath(await link.download({action,index}));
    if (session!==link.generation || revision!==state.rev) return;
    cache[key] = path;
    if (index===-1) {
      const thumb = document.querySelector(`[data-action="${action}"] polyline`);
      thumb.setAttribute('points',path.map(([horizontal,vertical])=>`${28+horizontal*21},${24-vertical*21}`).join(' '));
    }
    if (selected===action && historyIndex===index) showPath(path,duration);
  }).catch(report);
}

function syncPaths() {
  cache = {};
  historyIndex = -1;
  showPath([]);
  for (const thumb of all('.thumb polyline')) thumb.removeAttribute('points');
  if (!connected()) return;
  for (const action of [selected,...actions.filter(name=>name!==selected)]) {
    if (count(action)) getPath(action);
  }
}

function message() {
  if (!connected()) return [text('welcome'), text(kind==='off'?'status':'connectingHint')];
  if (state.phase === 'show') return [text('show'+state.action),text('doing'+state.action)];
  if (state.phase === 'paused') return [text('paused'),text('pausedHint')];
  if (state.phase === 'sleep') return [text('idleSleep'),text('wake')];
  if (state.phase === 'upload') return [text('upload'),text('wait')];
  if (state.phase === 'ready') return [text('ready')+' · '+text(state.action||'guess'),text(kind==='sim'?'simReady':'realReady')];
  if (state.phase === 'record') return [state.action?`${text('started')} · ${text(state.action)}`:text('listening'),
    text(state.mode==='auto'&&!state.action&&byId('recording').dataset.auto==='yes'?'autoRecord':'recordHint')];
  if (notice) return [text(notice),text(countLearned() ? state.mode+'Hint' : 'learnHint')];
  if (countLearned()) return [text('autoTitle'),text(state.mode+'Hint')];
  return [text('welcome'),text(state.counts.some(Boolean)?'learnHint':kind==='sim'?'demoHint':'realHint')];
}

function pose() {
  const {face,hand,action,phase} = state;
  byId('pet').className = 'pet '+(phase==='show'?action:phase==='idle'?['','left','right',''][hand]:'');
  const eyes = {happy:'M68 67q8-14 16 0m32 0q8-14 16 0',sleep:'M68 65q8 8 16 0m32 0q8 8 16 0',
    sleepy:'M68 64h16m32 0h16',focused:'M69 60l13 4m36 0 13-4',skeptic:'M68 63h16m40-6v13',
    confused:'M76 58v11m40-4 15-3'};
  byId('eyes').firstChild.setAttribute('d', eyes[face==='glee'?'happy':face] || 'M76 58v12m48-12v12');
  byId('mouth').setAttribute('d', ['sleep','awe'].includes(face)?'M97 78a3 3 0 1 0 6 0 3 3 0 1 0-6 0':
    ['focused','skeptic','worried','confused'].includes(face)?'M96 80q5-3 10-1':'M94 77q6 7 12 0');
}

function paint() {
  const [title,guide] = message();
  byId('mood').textContent = title;
  byId('guidance').textContent = guide;
  pose();
  const warnings = [];
  if (state.faults.length) warnings.push(text('faults')+': '+state.faults.map(text).join(' / '));
  if (['damaged','recovered'].includes(state.health)) warnings.push(text(state.health));
  if (connected()&&!state.ready) warnings.push(text('not_ready'));
  byId('alert').textContent = warnings.join(' · ');
  byId('alert').hidden = !warnings.length;
  byId('status').dataset.state = kind;
  naming('statusText',kind);
  byId('connectBtn').querySelector('span').textContent = ['ble','usb'].includes(kind)?text(kind):text('connect');
  byId('sound').innerHTML = icon(state.mute?'silent':'volume');
  setLabel(byId('sound'),state.mute?'unmute':'mute');
  byId('sound').disabled = !connected();
  for (const button of all('[data-mode]')) {
    const active = button.dataset.mode === state.mode;
    button.classList.toggle('active',active);
    button.setAttribute('aria-pressed',active);
    button.disabled = !available();
  }
  for (const card of all('.card')) {
    const name = card.dataset.action, amount = count(name);
    card.classList.toggle('picked',selected===name);
    const used = pool(name).length;
    card.querySelector('.progress').title = text('bankHelp');
    card.querySelector('.progress span').textContent = used>=3?`${text('trained')} ✓`:`${used} / 3`;
    [...card.querySelectorAll('.progress i')].forEach((bar,index)=>bar.classList.toggle('filled',index<used));
    card.querySelector('.capacity span').textContent = `${text('stored')} ${amount}/12`;
    card.querySelector('.capacity b').textContent = `${text('used')} ${used}/8`;
    card.querySelector('.teach span').textContent = text(amount?'again':'teach');
    card.querySelector('[data-cmd="show"] span').textContent = text(amount?'show':'preview');
    for (const button of card.querySelectorAll('.actions button')) {
      button.disabled = !available() || (button.dataset.cmd==='teach' && !state.ready);
      button.setAttribute('aria-label',button.textContent+' · '+text(name));
    }
  }
  byId('count').textContent = `${countLearned()} / 3 ${text('trained')}`;
  byId('undo').disabled = !available() || !state.counts.some(Boolean);
  byId('undo').hidden = recording();
  byId('guess').hidden = recording() || state.mode==='auto';
  byId('guess').disabled = !available() || !state.ready || !countLearned();
  byId('guess').title = countLearned()?'':text('untrained');
  byId('stop').disabled = !connected();
  byId('stop').innerHTML = state.phase==='paused'?icon('play')+text('resume'):icon('stop')+text('stop');
  byId('stop').className = state.phase==='paused'?'primary':'danger';
  byId('finish').hidden = byId('cancel').hidden = !recording();
  byId('finish').disabled = state.phase !== 'record';
  byId('recording').hidden = state.phase !== 'record';
  naming('recording','recording');
  byId('calibrate').disabled = !available();
  byId('modelLabel').textContent = modelLabel();
  byId('replay').disabled = !plots.path.length;
  byId('disconnect').hidden = !['ble','usb','connecting'].includes(kind);
  byId('irTools').hidden = kind!=='sim';
  byId('robotInfo').textContent = connected()?`${text('face')}: ${text(state.face)}    ·    ${text('ir')}: ${text(['none','left','right','both'][state.hand])}`+(kind==='sim'?'    ·    '+text('simNote'):''):'Little Robot Lab   /   V6.1';
  naming('center', plots.stick.some(Boolean)?'moving':'centered');
  historyOptions();
  if (byId('settings').open) settings();
}

// Route incoming positions, state changes, and performance events to the interface.
function receive(message) {
  if (message.p) {
    const point = message.p.map(axis=>axis/100);
    const change = point.some((value,index)=>plots.stick[index]!==value);
    if (!change) return;
    plots.position(point,!['show','feedback','paused','upload'].includes(state.phase));
    byId('coordinates').textContent = `X ${point[0].toFixed(2)}   Y ${point[1].toFixed(2)}`;
    naming('center',point.some(Boolean)?'moving':'centered');
    if (plots.compare) byId('empty').hidden = !!(plots.ink.length || plots.path.length);
    return;
  }
  switch (message.t) {
    case 'state': {
      const signature = JSON.stringify(message);
      if (signature===lastState) return;
      const changed = state.rev !== message.rev;
      lastState = signature;
      state = message;
      if (changed) syncPaths();
      break;
    }
    case 'link':
      kind = message.kind;
      if (!connected()) {
        lastState = '';
        state = defaults();
        notice = '';
        result = null;
        drawResult();
        audio.pause();
        plots.clear();
        plots.position([0,0],false);
        byId('coordinates').textContent = 'X 0.00   Y 0.00';
      }
      syncPaths();
      if (message.reason) report(new Error(message.reason));
      break;
    case 'wave': naming('connectMsg','wave'); return;
    case 'start':
      byId('recording').dataset.auto = message.auto?'yes':'no';
      result = null;
      drawResult();
      plots.clear();
      if (plots.stick.some(Boolean)) {
        plots.ink = [[0,0],plots.stick];
        plots.redraw();
      }
      break;
    case 'learned':
      selected = message.action;
      log('teach',{action:message.action});
      break;
    case 'perform':
      if (kind === 'sim') audio.pause();
      if (message.replay) view(message.action,-1, message.action==='nap'?7000:8000);
      break;
    case 'guess':
      result = {...message,row:log('guess',{action:message.winner||'unknown',scores:message.scores})};
      drawResult();
      if (message.winner) view(message.winner);
      break;
    case 'notice':
      notice = message.code;
      clearTimeout(noticeTimeout);
      noticeTimeout = setTimeout(()=>{notice='';paint();},2200);
      if (!['done','saved','retained','unknown'].includes(notice)) toast(text(notice));
      break;
    case 'sound':
      if (kind === 'sim') {
        audio.pause();
        if (message.name) {
          audio.src = '/audio/'+message.name;
          audio.play().catch(()=>{});
        }
      }
      return;
  }
  paint();
}

function settings() {
  const reviewed = records.filter(row=>row.actual);
  const correct = reviewed.filter(row=>row.action===row.actual).length;
  byId('logSummary').textContent = `${records.length} ${text('entries')} · ${text('reviewed')} ${reviewed.length} · ${text('accuracy')} ${reviewed.length?Math.round(100*correct/reviewed.length)+'%':'—'}`;
  byId('forgetList').innerHTML = actions.map(action=>`<div class="forget"><span>${text(action)} · ${count(action)} ${text('samples')}</span><button class="textbtn" data-forget="${action}" ${count(action)&&available()?'':'disabled'}>${text('forget')}</button></div>`).join('');
  for (const id of ['import','export','clear']) byId(id).disabled = !available();
  byId('csv').disabled = byId('clearLogs').disabled = !records.length;
}

function download(name, content, type) {
  const anchor = document.createElement('a');
  anchor.href = URL.createObjectURL(new Blob([content],{type}));
  anchor.download = 'LittleRobot-'+name;
  anchor.click();
  setTimeout(()=>URL.revokeObjectURL(anchor.href),1000);
}

// Keep memory transfers separate from recording and show progress during each transfer.
async function withTransfer(task) {
  if (transfer) return;
  transfer = true;
  byId('settings').close();
  paint();
  try {
    await reading;
    await task((amount,total)=>toast(`${text('transfer')} ${Math.round(100*amount/total)}%`));
  } catch (error) { report(error); }
  finally { transfer=false; paint(); }
}

byId('export').onclick=()=>withTransfer(async progress=>{
  const body = await link.download({kind:'archive'},progress);
  download('memory-v6.json',JSON.stringify(JSON.parse(body),null,2),'application/json');
});
byId('import').onclick=()=>byId('file').click();
byId('file').onchange=async event=>{
  const file = event.target.files[0];
  event.target.value = '';
  if (!file) return;
  let data;
  try {
    if (file.size>64000) throw new Error();
    data = JSON.parse(await file.text());
    if (data.version!==6 || data.grid!==16 || !Array.isArray(data.samples)) throw new Error();
  } catch { byId('settings').close(); toast(text('bad_file')); return; }
  if (!confirm(text('importConfirm'))) return;
  await withTransfer(async progress=>{
    await link.restore(data,progress);
    result = null;
    drawResult();
    toast(text('imported'));
  });
};
byId('csv').onclick=()=>{
  const lines = records.map(row=>[row.at,row.device,row.event,row.action,...(row.scores || ['','','']),row.actual||''].join(','));
  download('experiment.csv','\uFEFFutc,device,event,action,dance,think,nap,actual\r\n'+lines.join('\r\n'),'text/csv');
};
byId('clearLogs').onclick=()=>{
  if (!confirm(text('clearLogsConfirm'))) return;
  records=[];storeLog();settings();
};
byId('forgetList').onclick=event=>{
  const action = event.target.closest('[data-forget]')?.dataset.forget;
  if (action && confirm(`${text(action)} · ${text('forgetConfirm')}`)) {
    byId('settings').close();command('forget',{action});
  }
};
byId('clear').onclick=()=>{
  if (confirm(text('clearConfirm'))) {byId('settings').close();command('clear');}
};
for (const button of all('[data-open]')) button.onclick=()=>{
  if (button.dataset.open==='settings') settings();
  else if (!running) byId('connectMsg').textContent='';
  byId(button.dataset.open).showModal();
};
for (const button of all('[data-close]')) button.onclick=()=>button.closest('dialog').close();
// Open the selected connection and surface errors in the connection dialog.
for (const button of all('[data-kind]')) button.onclick=async()=>{
  if (running) return;
  if (button.dataset.kind===kind) return byId('connect').close();
  running=true;
  naming('connectMsg','connectingHint');
  try {
    await link.open(button.dataset.kind);
    byId('connect').close();
  } catch(error) {
    byId('connectMsg').textContent='';
    report(error);
  } finally { running=false; }
};
byId('disconnect').onclick=async()=>{await link.close();byId('connect').close();};
byId('lang').onclick=()=>{
  english=!english;
  localStorage.setItem('little-lang',english?'en':'zh');
  updateLanguage();
};
byId('sound').onclick=()=>command('mute',{value:!state.mute});
byId('history').onchange=event=>view(selected,Number(event.target.value));
byId('backToModel').onclick=()=>view(selected);
byId('compare').onchange=event=>{plots.compare=event.target.checked;showPath(plots.path);};
byId('replay').onclick=()=>plots.show(plots.path,2600);
byId('clearInk').onclick=()=>{plots.clear();showPath(plots.path);};
byId('calibrate').onclick=()=>{if (confirm(text('release'))) command('calibrate');};
byId('guess').onclick=()=>command('guess');
byId('undo').onclick=()=>command('undo');
byId('cancel').onclick=()=>command('cancel');
byId('finish').onclick=()=>command('finish');
function stop() {
  audio.pause();
  plots.show(plots.path);
  command(state.phase==='paused'?'resume':'stop');
}
byId('stop').onclick=stop;
for (const button of all('[data-mode]')) button.onclick=()=>command('mode',{value:button.dataset.mode});
for (const button of all('[data-grid]')) button.onclick=()=>{
  for (const option of all('[data-grid]')) option.classList.toggle('active',button===option);
  plots.steps=Number(button.dataset.grid);plots.redraw();
};
byId('cards').onclick=event=>{
  const control = event.target.closest('[data-cmd]');
  if (!control) return;
  const action = control.closest('[data-action]').dataset.action;
  view(action);
  const op = control.dataset.cmd;
  if (op!=='view') command(op==='show'&&!count(action)?'preview':op,{action});
};
for (const button of all('[data-hand]')) {
  button.onpointerdown=event=>{button.setPointerCapture(event.pointerId);link.hand=Number(button.dataset.hand);};
  button.onlostpointercapture=()=>{link.hand=0;};
}
byId('settings').onclose=()=>{link.hand=0;};
// Use pointer capture so the simulated stick can return to center outside the canvas.
const drawing = byId('live');
drawing.onpointerdown=event=>{
  if (kind!=='sim' || activePointer!==null || !event.isPrimary) return;
  activePointer=event.pointerId;
  drawing.setPointerCapture(event.pointerId);
  link.stick=plots.live.pointer(event);
};
drawing.onpointermove=event=>{
  if (kind==='sim' && activePointer===event.pointerId) link.stick=plots.live.pointer(event);
};
drawing.onlostpointercapture=()=>{activePointer=null;link.stick=[0,0];};
window.addEventListener('blur',()=>{link.stick=[0,0];link.hand=0;activePointer=null;});
window.addEventListener('keydown',event=>{
  if (event.repeat) return;
  if (event.key==='Escape' && connected() && state.phase!=='paused') {
    stop();return;
  }
  if (document.querySelector('dialog[open]') || event.target.matches('select,input')) return;
  if (event.code==='Space' && recording()) {event.preventDefault();command('finish');}
});
window.addEventListener('pagehide',()=>link.close());
updateLanguage();
link.open('sim').catch(report);
