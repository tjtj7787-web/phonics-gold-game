'use strict';
const ROOT = document.getElementById('root');
const CONN = document.getElementById('connection');
const TOAST = document.getElementById('toast');
const TEACHER_KEY = 'phonics-gold-teacher-v1';
const STUDENT_KEY = 'phonics-gold-student-v1';
const REPORTS_KEY = 'phonics-gold-encrypted-reports-v3';
let sock=null, connected=false, reconnectAttempts=0, currentRole='guest', roomState=null, me=null;
let lastSignature='', guestRoom=new URLSearchParams(location.search).get('room')||'';
if(!/^\d{6}$/.test(guestRoom))guestRoom='';
let resumeSent=false, buildSelection=[], lastQuestionTag='', qrExpanded=false;
let reportOpen=false, reportData=null, reportSource='', reportSelection='current';
function reportArchive(){try{return JSON.parse(localStorage.getItem(REPORTS_KEY)||'{}');}catch{return {};}}
function saveEncryptedReport(d){
 if(!d?.code || !d.cipher)return;
 try{
  const saved=reportArchive();
  saved[d.code]={...d, updatedAt:Date.now()};
  const ids=Object.keys(saved).sort((a,b)=>(saved[b].updatedAt||0)-(saved[a].updatedAt||0));
  ids.slice(12).forEach(id=>delete saved[id]);
  localStorage.setItem(REPORTS_KEY,JSON.stringify(saved));
 }catch{}
}
function b64bytes(value){return Uint8Array.from(atob(value),ch=>ch.charCodeAt(0));}
async function decryptSavedReport(record,password){
 if(!window.crypto?.subtle)throw new Error('안전한 연결(HTTPS)이 필요합니다.');
 const enc=new TextEncoder(),keyMaterial=await crypto.subtle.importKey('raw',enc.encode(password),'PBKDF2',false,['deriveKey']);
 const key=await crypto.subtle.deriveKey({name:'PBKDF2',salt:b64bytes(record.salt),iterations:120000,hash:'SHA-256'},keyMaterial,{name:'AES-GCM',length:256},false,['decrypt']);
 const clear=await crypto.subtle.decrypt({name:'AES-GCM',iv:b64bytes(record.iv),additionalData:enc.encode(record.code)},key,b64bytes(record.cipher));
 return JSON.parse(new TextDecoder().decode(clear));
}

function esc(s){return String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));}
function getSaved(key){try{return JSON.parse((key===TEACHER_KEY?localStorage:sessionStorage).getItem(key)||'null');}catch{return null;}}
function save(key,obj){try{(key===TEACHER_KEY?localStorage:sessionStorage).setItem(key,JSON.stringify(obj));}catch{}}
function removeSaved(key){try{(key===TEACHER_KEY?localStorage:sessionStorage).removeItem(key);}catch{}}
function showToast(text){TOAST.textContent=text;TOAST.classList.remove('hidden');clearTimeout(showToast.id);showToast.id=setTimeout(()=>TOAST.classList.add('hidden'),3600);}
function send(event,data={}){if(sock?.readyState!==WebSocket.OPEN){showToast('서버 연결을 확인해 주세요.');return;}sock.send(JSON.stringify({event,data}));}
function connect(){
 const proto=location.protocol==='https:'?'wss:':'ws:';
 sock=new WebSocket(`${proto}//${location.host}/ws`);
 CONN.className='connection connecting';CONN.textContent='● 연결 중';
 sock.addEventListener('open',()=>{
   connected=true;reconnectAttempts=0;CONN.className='connection';CONN.textContent='● 실시간 연결';
   const t=getSaved(TEACHER_KEY),s=getSaved(STUDENT_KEY);
   resumeSent=false;
   if(guestRoom && s?.code===guestRoom && s?.pid && s?.token){send('student:resume',s);resumeSent=true;}
   else if(!guestRoom && t?.code && t?.token){send('teacher:resume',t);resumeSent=true;}
   else if(!guestRoom && s?.code && s?.pid && s?.token){send('student:resume',s);resumeSent=true;}
   if(!resumeSent){currentRole='guest';renderHome();}
 });
 sock.addEventListener('message',ev=>{
  let packet;try{packet=JSON.parse(ev.data);}catch{return;}
  const d=packet.data||{};
  if(packet.event==='error'){
   showToast(d.message||'요청을 처리하지 못했습니다.');
   // 접속 복원 실패 시 저장 기록을 지우고 입장 화면으로 복귀.
   if(currentRole==='guest' && resumeSent){removeSaved(TEACHER_KEY);removeSaved(STUDENT_KEY);resumeSent=false;renderHome();}
  }
  if(packet.event==='teacher:created'){
    currentRole='teacher';save(TEACHER_KEY,d);removeSaved(STUDENT_KEY);
    lastSignature='';roomState=null;
  }
  if(packet.event==='teacher:state'){
    currentRole='teacher';roomState=d;me=null;renderIfChanged();
  }
  if(packet.event==='student:joined'){
    currentRole='student';save(STUDENT_KEY,d);
    lastSignature='';
  }
  if(packet.event==='student:state'){
    currentRole='student';roomState=d.room;me=d.me;renderIfChanged();
  }
 });
 sock.addEventListener('close',(ev)=>{
   connected=false;
   if(ev.reason==='resumed'){CONN.className='connection offline';CONN.textContent='● 다른 창에서 접속됨';showToast('다른 창에서 같은 계정으로 접속했어요. 이 창은 연결을 중단합니다.');return;}
   CONN.className='connection offline';CONN.textContent='● 연결 끊김 · 재접속 중';
   const delay=Math.min(6000,900+Math.pow(1.5,reconnectAttempts++)*650);
   setTimeout(connect,delay);
 });
 sock.addEventListener('error',()=>{ /* close 이벤트에서 처리 */ });
}
function signature(){let copy={role:currentRole,room:roomState,me};if(copy.room){copy.room={...copy.room,remaining:0};}return JSON.stringify(copy);}
function renderIfChanged(){if(!roomState)return;const sig=signature();if(sig!==lastSignature){lastSignature=sig;render();} updateTimer();}
function updateTimer(){const el=document.getElementById('timer');if(el&&roomState){const sec=roomState.remaining??0;const min=String(Math.floor(sec/60)).padStart(2,'0'),s=String(sec%60).padStart(2,'0');el.textContent=`⏱ ${min}:${s}`;} updateDeadlines();}
function updateDeadlines(){
 for(const [id,label] of [['target-timer','상대 선택까지'],['cooldown-timer','다음 도전까지']]){
  const el=document.getElementById(id);
  if(el){const remaining=Math.max(0,Math.ceil((Number(el.dataset.deadline||0)-Date.now())/1000));el.textContent=`${label} ${remaining}초`;}
 }
}
setInterval(updateDeadlines,250);
function renderHome(){
 roomState=null;me=null;lastSignature='';
 if(guestRoom){
  ROOT.innerHTML=`<section class="main-card intro join-landing"><div class="hero-emoji">🎮</div><div class="eyebrow">PHONICS GOLD ADVENTURE</div><h1>우리 반 보물 게임에<br>참가해요!</h1><div class="join-room-badge">방 번호 <strong>${esc(guestRoom)}</strong></div><p>이제 별명만 정하면 바로 입장할 수 있어요.</p><div class="join-nickname"><input type="hidden" id="joinCode" value="${esc(guestRoom)}"><label class="field">게임 별명 (실명 대신 별명을 사용해요)<input id="joinName" maxlength="12" autocomplete="off" placeholder="예: 파란토끼07" autofocus></label><button class="btn gold" data-action="join" style="width:100%;margin-top:15px">🚀 게임에 참가하기</button></div><div class="tip">🎧 영어 소리를 듣는 게임이에요. 이어폰이나 태블릿 소리를 준비하세요.</div><button class="linkbutton" data-action="change-room">다른 방에 들어가려면 여기를 눌러요</button></section>`;
  document.getElementById('joinName')?.focus();
  return;
 }
 ROOT.innerHTML=`<section class="main-card intro"><div class="hero-emoji">🏴‍☠️</div><div class="eyebrow">5·6학년 공용 · REAL-TIME PHONICS GOLD QUEST</div><h1>영어 소리를 듣고<br>보물상자를 열어요!</h1><p>친구들과 실시간으로 골드를 모으는 파닉스 게임!<br>선생님은 방을 만들고, 학생은 QR코드를 찍어 바로 입장해요.</p><div class="actions"><button class="btn" data-action="teacher-create">👩‍🏫 선생님 · 방 만들기</button><button class="btn alt" data-action="show-join">🎮 학생 · 방 코드로 참가</button></div><div id="joinForm" class="hidden join-nickname"><label class="field">6자리 방 코드<input id="joinCode" maxlength="6" inputmode="numeric" placeholder="예: 123456"></label><label class="field">게임 별명<input id="joinName" maxlength="12" autocomplete="off" placeholder="예: 파란토끼07"></label><button class="btn gold" data-action="join" style="width:100%;margin-top:15px">게임에 참가하기</button></div><div class="tip">🔊 <strong>영어 발음 듣기가 필요해요.</strong> 초급·중급·고급 중 선생님이 선택한 난이도로 출제됩니다. 학생별 정답률은 친구들에게 공개되지 않아요.</div><button class="btn ghost small" data-action="reports-home">🔐 선생님 · 지난 학습 결과 보기</button></section>`;
}

function render(){if(currentRole==='teacher')renderTeacher();else if(currentRole==='student')renderStudent();else renderHome();}
function statusText(s){return s==='waiting'?'대기 중':s==='running'?'진행 중':'종료';}
function leaderboard(players, myId=''){
 if(!players?.length)return `<p class="mini">아직 참가자가 없어요.</p>`;
 return `<div class="leaders">${players.map((p,i)=>`<div class="lead ${p.id===myId?'me':''}"><span class="rank">${i===0?'🥇':i===1?'🥈':i===2?'🥉':`${i+1}위`}</span><span class="name">${esc(p.name)} ${p.online?'':'<small>· 오프라인</small>'}</span><span class="money">🪙 ${Number(p.gold).toLocaleString()}</span></div>`).join('')}</div>`;
}
function renderTeacher(){
 const r=roomState;if(!r)return;
 const n=r.players.length;const waiting=r.status==='waiting';
 const url=`${location.origin}/?room=${r.code}`;
 const qrSrc=`/api/qr/${r.code}.svg`;
 const levelDesc={beginner:'초급 · 짧은 모음과 첫소리',intermediate:'중급 · sh/ch/th와 장모음',advanced:'고급 · 긴 단어와 복잡한 소리 규칙'};
 ROOT.innerHTML=`<div class="two-col"><div class="stack"><section class="card"><div class="topline"><span class="tag ${r.status==='running'?'green':r.status==='ended'?'red':''}">${statusText(r.status)}</span>${r.status==='running'?'<span class="timer" id="timer"></span>':''}</div><div class="eyebrow">📷 학생들은 QR을 찍고 바로 참가</div><div class="teacher-invite"><div><div class="roomcode mono">${r.code}</div><p class="mini">카메라로 QR코드를 찍으면 <strong>방 번호를 입력할 필요 없이</strong> 별명 입력 화면이 열립니다.</p><div class="invite-actions"><button class="btn alt small" data-action="qr-fullscreen">🔎 QR 크게 보기</button><button class="btn alt small" data-action="copy-link">🔗 참가 링크 복사</button><button class="btn ghost small" data-action="copy-code">방 코드 복사</button></div></div><img class="invite-qr" src="${qrSrc}" alt="방 번호 ${r.code}의 학생 참가용 QR코드" loading="eager"></div><div class="share-url" title="학생 참가 주소">${esc(url)}</div></section>
 <section class="card"><h3>🎛️ 게임 설정</h3><p class="mini">5·6학년이 함께 사용할 수 있는 파닉스 문제은행입니다.</p><div class="settings"><label class="field">진행 시간<select id="duration" ${waiting?'':'disabled'}>${[5,10,15,20].map(x=>`<option value="${x}" ${r.duration===x?'selected':''}>${x}분</option>`).join('')}</select></label><label class="field">파닉스 난이도<select id="level" ${waiting?'':'disabled'}>${[['beginner','초급'],['intermediate','중급'],['advanced','고급']].map(([value,label])=>`<option value="${value}" ${r.level===value?'selected':''}>${label}</option>`).join('')}</select></label><label class="field">보물상자 규칙<select id="mode" ${waiting?'':'disabled'}><option value="classic" ${r.mode==='classic'?'selected':''}>경쟁 (뺏기·교환)</option><option value="friendly" ${r.mode==='friendly'?'selected':''}>평화 (서로 뺏기 없음)</option></select></label><label class="field">오답 후 대기 시간<select id="wrongDelay" ${waiting?'':'disabled'}>${[0,3,5,8,10,15,20].map(x=>`<option value="${x}" ${r.wrongDelay===x?'selected':''}>${x===0?'대기 없음':x+'초'}</option>`).join('')}</select></label></div><div class="level-explain">📚 현재 <strong>${esc(r.levelLabel)}</strong> · 문제은행 ${r.bankCount}문제<br><span class="mini">${esc(levelDesc[r.level]||'')}</span></div><div class="actions">${waiting?`<button class="btn alt" data-action="save-config">설정만 저장</button><button class="btn" data-action="start" ${!n?'disabled':''}>🚀 이 설정으로 게임 시작</button>`:r.status==='running'?`<button class="btn danger" data-action="end">⛔ 게임 종료</button>`:`<button class="btn" data-action="reset">🔄 같은 방에서 다시 게임</button>`}</div><p class="note">틀리면 설정한 시간 동안 정답 버튼이 잠깁니다. 게임 시작 후에는 설정을 변경할 수 없습니다.</p></section>
 <section class="card"><h3>📣 현재 소식</h3><div class="banner">${esc(r.announcement||'학생들이 QR코드로 참가하면 여기에 표시됩니다.')}</div></section></div>
 <div class="stack"><section class="card"><h3>📊 실시간 학급 현황</h3><div class="statrow"><div class="statbox"><b>${n}</b><span>참가 학생</span></div><div class="statbox"><b>${r.players.filter(p=>p.online).length}</b><span>접속 중</span></div><div class="statbox"><b>🔒</b><span>정답률 비공개</span></div></div></section><section class="card"><div class="topline"><h3>🏆 실시간 순위</h3></div>${leaderboard(r.players)}<div class="actions" style="margin-top:15px"><button class="btn alt small" data-action="reports-teacher">🔐 교사용 정답률·결과 보기</button></div><p class="note">이 순위표에는 골드만 표시합니다. 학생별 정답률은 비밀번호가 있어야 확인할 수 있어요.</p></section></div></div>
 <div id="qrOverlay" class="qr-overlay ${qrExpanded?'':'hidden'}" role="dialog" aria-label="학생 참가 QR코드"><div class="qr-modal"><button class="btn ghost small close-qr" data-action="close-qr">✕ 닫기</button><div class="eyebrow">🎮 학생 참가하기</div><h2>카메라로 QR코드를 찍어 주세요</h2><img src="${qrSrc}" alt="학생 참가 QR코드" class="qr-big"><div class="roomcode mono">${r.code}</div><p class="mini">QR을 찍으면 별명만 입력하면 됩니다.</p></div></div>`;
 updateTimer();
}

function questionPanel(q){
 if(!q)return `<section class="card question"><h2>🔍 문제를 불러오는 중이에요</h2></section>`;
 const phase=q.phase;
 if(phase==='chest')return `<section class="card treasure-scene"><div class="sparkle">✨</div><div class="eyebrow">정답! 보물을 찾았어요</div><h2>보물상자를 하나 골라요!</h2><p>어떤 보상이 나올지는 상자를 열어야 알 수 있어요.</p><div class="chests">${[0,1,2].map(i=>`<button class="chest" data-action="chest" data-index="${i}">🎁<small>${i+1}번 상자</small></button>`).join('')}</div></section>`;
 if(phase==='target'){
  const kind=q.rewardKind;
  const isSwap=kind==='swap',isSteal=kind==='steal';
  const headlines={swap:'🔄 골드 통째로 바꾸기',steal:'🦊 골드 20% 빼앗기',sabotage_sound:'🔊 듣기 자물쇠 보내기',sabotage_onset:'🧭 첫소리 미로 보내기',sabotage_build:'🧩 철자 조립 봉인 보내기'};
  const details={swap:'선택한 친구와 서로 보유한 골드 전부가 바뀝니다. 1등이라면 사용하지 않아도 돼요.',steal:'선택한 친구의 골드 중 20%만 가져옵니다. 내 골드는 줄지 않아요.',sabotage_sound:'선택한 친구가 듣기 미니게임을 풀 때까지 일반 퀴즈를 잠시 멈춰요.',sabotage_onset:'친구에게 첫소리 미니게임을 보냅니다.',sabotage_build:'친구에게 철자 조립 미니게임을 보냅니다.'};
  return `<section class="card treasure-scene reward-choice ${isSwap?'reward-swap':isSteal?'reward-steal':'reward-sabotage'}"><h2>${esc(headlines[kind]||'친구 선택하기')}</h2><p>${esc(details[kind]||'')}</p><div id="target-timer" class="deadline" data-deadline="${Number(q.targetUntil||0)}">상대 선택까지 5초</div><p class="mini">5초 안에 선택하지 않으면 <strong>무작위 친구에게 자동 적용</strong>됩니다.</p><div class="target-list">${(q.targets||[]).map(t=>`<button class="target" data-action="target" data-id="${esc(t.id)}">${esc(t.name)}<small>🪙 ${Number(t.gold).toLocaleString()} 골드</small></button>`).join('')}</div>${isSwap?`<button class="btn alt skip-swap" data-action="skip-swap">🛑 바꾸기 사용하지 않기 · 내 골드 유지</button>`:''}</section>`;
 }
 if(phase==='cooldown')return `<section class="card question pause-card"><div class="end-hero">⏳</div><h2>잠깐 쉬었다가 다시 도전!</h2><div id="cooldown-timer" class="deadline" data-deadline="${Number(q.cooldownUntil||0)}">대기 중...</div><p>${esc(q.feedback||'소리를 천천히 다시 들어 보세요.')}</p><p class="note">대기 시간이 끝나면 버튼이 다시 열립니다. 새로고침해도 대기 시간은 유지돼요.</p></section>`;
 if(phase==='ready')return `<section class="card question"><div class="end-hero">${q.lastReward?'🎉':'🧩'}</div><h2>${q.lastReward?'보물 탐험 성공!':'한 문제를 배웠어요!'}</h2>${q.lastReward?`<div class="feedback good">${esc(q.lastReward)}</div>`:''}<div class="feedback neutral">${esc(q.feedback)}<div style="margin-top:8px">정답: <strong>${esc(q.answer)}</strong><br><span class="mini">${esc(q.tip)}</span></div></div><button class="btn" data-action="next" style="width:100%">다음 문제로 가기 ➜</button></section>`;
 const onset=q.kind==='onset';
 if(q.kind==='build'){
    const chosen=buildSelection.map(i=>q.options[i]);
    const cells=Array.from({length:q.buildCount},(_,i)=>`<span class="buildslot">${esc(chosen[i]||'?')}</span>`).join('');
    return `<section class="card question"><span class="lesson">${esc(q.lesson)} · 소리 조립</span><h2>들리는 단어를 만들어요!</h2><p class="mini">음성을 듣고 조각을 순서대로 선택하세요.</p><button class="speak" data-action="speak" aria-label="영어 발음 듣기">🔊</button><div class="audio-tools"><button class="btn alt small" data-action="speak">🔁 다시 듣기</button><button class="btn ghost small" data-action="slow">🐢 천천히 듣기</button></div>${phase==='retry'?`<div class="feedback bad">${esc(q.feedback)}</div>`:''}<div class="buildrow">${cells}</div><div class="answers">${q.options.map((x,i)=>`<button class="answer" data-action="tile" data-index="${i}" ${buildSelection.includes(i)||buildSelection.length>=q.buildCount?'disabled':''}>${esc(x)}</button>`).join('')}</div><div class="actions"><button class="btn alt" data-action="back-tile" ${!buildSelection.length?'disabled':''}>↶ 한 조각 되돌리기</button><button class="btn" data-action="submit-build" ${buildSelection.length!==q.buildCount?'disabled':''}>조립한 단어 확인 ✓</button></div></section>`;
 }
 const title=onset?'처음에 들리는 소리는?':'들리는 영어 단어는?';
 return `<section class="card question"><span class="lesson">${esc(q.lesson)} · ${onset?'첫소리': '단어 듣기'}</span><h2>${title}</h2><p class="mini">${onset?'단어를 듣고 첫소리에 해당하는 글자를 선택해요.':'영어 발음을 잘 듣고 알맞은 철자를 고르세요.'}</p><button class="speak" data-action="speak" aria-label="영어 발음 듣기">🔊</button><div class="audio-tools"><button class="btn alt small" data-action="speak">🔁 다시 듣기</button><button class="btn ghost small" data-action="slow">🐢 천천히 듣기</button></div>${phase==='retry'?`<div class="feedback bad">${esc(q.feedback)}</div>`:''}<div class="answers">${q.options.map((x,i)=>`<button class="answer ${q.wrong.includes(i)?'wrong':''}" data-action="answer" data-index="${i}" ${q.wrong.includes(i)?'disabled':''}>${esc(x)}</button>`).join('')}</div><p class="note">소리가 안 들리면 기기 볼륨을 확인하고, 스피커 버튼을 눌러 주세요.</p></section>`;
}
function challengePanel(ch){
 const labels={word:['🔊 듣기 자물쇠','소리를 듣고 알맞은 영어 단어를 골라 봉인을 풀어요.'],onset:['🧭 첫소리 미로','소리를 듣고 첫소리 글자를 골라 빠져나가요.'],build:['🧩 철자 조립 봉인','들리는 단어의 글자 조각을 순서대로 눌러 봉인을 풀어요.']};
 const [title,description]=labels[ch.kind]||labels.word;
 let answerButtons='';
 if(ch.kind==='build'){
   const chosen=buildSelection.map(i=>ch.options[i]);
   answerButtons=`<div class="buildrow">${Array.from({length:ch.buildCount},(_,i)=>`<span class="buildslot">${esc(chosen[i]||'?')}</span>`).join('')}</div><div class="answers">${ch.options.map((x,i)=>`<button class="answer" data-action="challenge-tile" data-index="${i}" ${buildSelection.includes(i)||buildSelection.length>=ch.buildCount?'disabled':''}>${esc(x)}</button>`).join('')}</div><div class="actions"><button class="btn alt" data-action="challenge-back">↶ 되돌리기</button><button class="btn" data-action="challenge-submit" ${buildSelection.length!==ch.buildCount?'disabled':''}>🔓 봉인 풀기</button></div>`;
 }else{
   answerButtons=`<div class="answers">${ch.options.map((x,i)=>`<button class="answer" data-action="challenge-answer" data-index="${i}">${esc(x)}</button>`).join('')}</div>`;
 }
 return `<section class="card question challenge-scene"><div class="eyebrow">친구가 보낸 방해 미션</div><div class="end-hero">🔐</div><h2>${esc(title)}</h2><p>${esc(description)}</p><div class="feedback neutral">미니게임에 성공하면 원래 퀴즈로 돌아가요. 골드는 깎이지 않습니다.</div><button class="speak" data-action="speak" aria-label="음성 듣기">🔊</button><div class="audio-tools"><button class="btn alt small" data-action="speak">🔁 다시 듣기</button><button class="btn ghost small" data-action="slow">🐢 천천히 듣기</button></div>${ch.feedback?`<div class="feedback bad">${esc(ch.feedback)}</div>`:''}${answerButtons}</section>`;
}
function renderStudent(){
 const r=roomState,p=me;if(!r||!p)return;
 const tag=p.challenge?`challenge:${p.challenge.nonce}`:p.question?`${p.question.nonce}:${p.question.phase}`:'';
 if(tag!==lastQuestionTag){buildSelection=[];lastQuestionTag=tag;}
 ROOT.innerHTML=`<div class="two-col"><div class="stack"><section class="card"><div class="topline"><span class="tag ${r.status==='running'?'green':r.status==='ended'?'red':''}">${statusText(r.status)}</span>${r.status==='running'?'<span class="timer" id="timer"></span>':''}</div><div class="statrow"><div class="statbox"><b>🪙 ${Number(p.gold).toLocaleString()}</b><span>나의 골드</span></div><div class="statbox"><b>${p.completed?Math.round(p.firstCorrect/p.completed*100):0}%</b><span>내 정답률 · 첫 시도</span></div><div class="statbox"><b>${r.players.findIndex(x=>x.id===p.id)+1}위</b><span>현재 순위</span></div></div>${p.shield?`<p class="mini" style="margin:8px 0 0">🛡️ 보유 방어막: ${p.shield}개 · 공격 또는 골드 거래를 막아 줍니다.</p>`:''}</section>${r.status==='waiting'?`<section class="card" style="text-align:center"><div class="end-hero">⏳</div><h2>${esc(p.name)}님, 입장 완료!</h2><p>선생님이 게임을 시작하면 문제가 나타나요.<br>잠시 기다리며 이어폰과 볼륨을 확인해 주세요.</p><button class="btn alt" data-action="test-audio">🔊 소리 테스트</button></section>`:r.status==='ended'?`<section class="card" style="text-align:center"><div class="end-hero">🏆</div><h2>모두 수고했어요!</h2><p>오늘의 최종 골드: <strong>🪙 ${Number(p.gold).toLocaleString()}</strong></p><p>내가 푼 문제 ${p.completed}개 · 첫 시도 정답 ${p.firstCorrect}개 · 정답률 ${p.completed?Math.round(p.firstCorrect/p.completed*100):0}%</p><div class="tip">게임 승부는 보물상자의 운에 따라 바뀔 수 있어요. 중요한 건 직접 소리를 듣고 단어를 읽는 힘이랍니다!</div></section>`:p.challenge?challengePanel(p.challenge):questionPanel(p.question)}</div><div class="stack"><section class="card"><h3>👋 ${esc(p.name)}의 교실</h3><p class="mini">방 코드: <strong class="mono">${r.code}</strong> · 현재 ${r.players.length}명 참가</p><div class="banner">${esc(r.announcement||'보물상자를 열어 골드를 모아 보세요!')}</div></section><section class="card"><h3>🏆 실시간 순위</h3>${leaderboard(r.players,p.id)}</section></div></div>`;
 updateTimer();
}
function speak(word,slow){
 if(!('speechSynthesis' in window)){showToast('이 기기는 음성 읽기를 지원하지 않아요. Chrome 또는 Edge에서 실행해 주세요.');return;}
 try{
  speechSynthesis.cancel();const utterance=new SpeechSynthesisUtterance(word);
  utterance.lang='en-US';utterance.rate=slow?.64:.86;utterance.pitch=1;utterance.volume=1;
  const voices=speechSynthesis.getVoices();const voice=voices.find(v=>v.lang.toLowerCase()==='en-us')||voices.find(v=>v.lang.toLowerCase().startsWith('en'));
  if(voice)utterance.voice=voice;
  utterance.onerror=()=>showToast('음성이 재생되지 않았어요. 이어폰·기기 소리를 확인해 주세요.');
  speechSynthesis.speak(utterance);
 }catch{showToast('오디오 기능을 사용할 수 없어요.');}
}
function reportRows(report){
 const records=report?.players||[];
 return `<div class="report-grid"><table class="report-table"><thead><tr><th>학생 별명</th><th>골드</th><th>첫 정답</th><th>문제 수</th><th>첫 정답률</th></tr></thead><tbody>${records.map(x=>`<tr><td>${esc(x.name)}</td><td>${Number(x.gold||0).toLocaleString()}</td><td>${Number(x.firstCorrect||0)}</td><td>${Number(x.completed||0)}</td><td><strong>${Number(x.rate||0)}%</strong></td></tr>`).join('')}</tbody></table></div>`;
}
function selectedReport(){
 if(!reportData)return null;
 if(reportSelection==='current')return reportData.current;
 const i=Number(reportSelection.split(':')[1]);
 return reportData.history?.[i]||reportData.current;
}
function showReportModal(){
 document.getElementById('reportModal')?.remove();if(!reportOpen)return;
 const unlocked=!!reportData, current=selectedReport();
 const archives=Object.values(reportArchive()).sort((a,b)=>b.updatedAt-a.updatedAt);
 const archiveCount=archives.length;
 const html=`<div id="reportModal" class="qr-overlay report-overlay" role="dialog" aria-modal="true" aria-label="교사용 학습 결과"><div class="report-modal card"><div class="topline"><h2>🔐 교사용 학습 결과</h2><button class="btn ghost small" data-action="reports-close">✕ 닫기</button></div>${unlocked?`<p class="mini">학생들에게는 골드 순위만 보이며, 정답률은 이 관리자 화면에서만 확인할 수 있습니다.</p><label class="field">조회할 결과<select id="reportSession"><option value="current">최근 결과 · ${esc(reportData.current?.code||'')}</option>${(reportData.history||[]).map((record,i)=>`<option value="history:${i}">저장된 게임 ${i+1}회 · ${new Date(record.time*1000).toLocaleString('ko-KR')}</option>`).join('')}</select></label><h3>${current?.status==='running'?'진행 중': '학습 결과'} · ${current?.players?.length||0}명</h3>${reportRows(current)}<div class="actions">${reportSource==='server'?`<button class="btn alt" data-action="reports-refresh">🔄 최신 통계</button>`:''}<button class="btn alt" data-action="reports-csv">📥 학습 결과 CSV 저장</button>${reportSource==='server'?`<button class="btn ghost" data-action="reports-lock">🔒 잠그기</button>`:''}</div><p class="note">암호화된 결과는 이 브라우저에 저장됩니다. 다른 기기에서는 보이지 않으며 브라우저 데이터 삭제 시 사라집니다.</p>`:`<p>교사가 설정한 비밀번호로 학생별 정답률을 확인할 수 있습니다.</p>${currentRole!=='teacher'&&archives.length?`<label class="field">지난 수업 선택<select id="archiveSelect">${archives.map(r=>`<option value="${esc(r.code)}">방 ${esc(r.code)} · ${new Date(r.updatedAt).toLocaleString('ko-KR')}</option>`).join('')}</select></label>`:''}<label class="field">교사용 비밀번호<input id="reportPassword" type="password" autocomplete="current-password" placeholder="비밀번호 입력" maxlength="128"></label><button class="btn" data-action="reports-unlock" style="width:100%;margin-top:12px">🔓 결과 확인</button><p class="note">이 기기에 암호화되어 저장된 과거 방 기록: ${archiveCount}개. 현재 방 기록은 Render에 설정한 비밀번호로 보호됩니다.</p>`}</div></div>`;
 document.body.insertAdjacentHTML('beforeend',html);
 if(unlocked){document.getElementById('reportSession').value=reportSelection;document.getElementById('reportSession').addEventListener('change',e=>{reportSelection=e.target.value;showReportModal();});}
 else document.getElementById('reportPassword')?.focus();
}
async function unlockReports(){
 const pass=document.getElementById('reportPassword')?.value||'';
 if(!pass){showToast('비밀번호를 입력해 주세요.');return;}
 if(currentRole==='teacher'&&connected){send('teacher:stats-auth',{password:pass});return;}
 const entries=reportArchive();const selected=document.getElementById('archiveSelect')?.value;
 const stored=selected?entries[selected]:Object.values(entries).sort((a,b)=>b.updatedAt-a.updatedAt)[0];
 if(!stored){showToast('이 브라우저에 저장된 이전 결과가 없습니다.');return;}
 try{
  const data=await decryptSavedReport(stored,pass);
  reportData=data;reportSource='archive';reportSelection='current';showReportModal();
 }catch(e){showToast('비밀번호가 틀리거나 기록을 복원할 수 없습니다.');}
}
function exportReportCSV(){
 const report=selectedReport();if(!report)return;
 const rows=[['별명','골드','맞힌 문제','첫 시도 정답','완료 문제','첫 시도 정답률(%)']];
 (report.players||[]).forEach(p=>rows.push([p.name,p.gold,p.correct,p.firstCorrect,p.completed,p.rate]));
 const quote=v=>'"'+String(v).replaceAll('"','""')+'"';
 const csv='\ufeff'+rows.map(r=>r.map(quote).join(',')).join('\r\n');
 const url=URL.createObjectURL(new Blob([csv],{type:'text/csv;charset=utf-8'}));
 const a=document.createElement('a');a.href=url;a.download=`파닉스_비공개_학습결과_${report.code}.csv`;a.click();setTimeout(()=>URL.revokeObjectURL(url),1500);
}
async function copyText(text){try{await navigator.clipboard.writeText(text);showToast('복사했어요!');}catch{window.prompt('아래 내용을 복사해 주세요.',text);}}
function runAction(button){
 const a=button.dataset.action;if(!a)return;
 if(a==='show-join'){document.getElementById('joinForm')?.classList.toggle('hidden');return;}
 if(a==='change-room'){guestRoom='';history.replaceState(null,'',location.pathname);renderHome();return;}
 if(a==='qr-fullscreen'){qrExpanded=true;document.getElementById('qrOverlay')?.classList.remove('hidden');return;}
 if(a==='close-qr'){qrExpanded=false;document.getElementById('qrOverlay')?.classList.add('hidden');return;}
 if(a==='teacher-create'){send('teacher:create');return;}
 if(a==='join'){
  const code=(document.getElementById('joinCode')?.value||'').trim();const name=(document.getElementById('joinName')?.value||'').trim();
  if(!/^\d{6}$/.test(code)){showToast('방 코드 6자리를 입력해 주세요.');return;}
  if(name.length<2||name.length>12){showToast('별명은 2~12글자로 입력해 주세요.');return;}
  send('student:join',{code,name});return;
 }
 if(a==='save-config'){
  send('teacher:config',{duration:Number(document.getElementById('duration').value),level:document.getElementById('level').value,mode:document.getElementById('mode').value,wrongDelay:Number(document.getElementById('wrongDelay').value)});return;
 }
 if(a==='start'){send('teacher:config',{duration:Number(document.getElementById('duration').value),level:document.getElementById('level').value,mode:document.getElementById('mode').value,wrongDelay:Number(document.getElementById('wrongDelay').value)});send('teacher:start');return;}
 if(a==='end'){if(confirm('지금 게임을 종료할까요?'))send('teacher:end');return;}
 if(a==='reset'){if(confirm('모든 학생의 골드를 200으로 초기화하고 다시 시작할까요?'))send('teacher:reset');return;}
 if(a==='copy-code'){copyText(roomState.code);return;}
 if(a==='copy-link'){copyText(`${location.origin}/?room=${roomState.code}`);return;}
 if(a==='reports-teacher'||a==='reports-home'){reportOpen=true;reportData=null;reportSource='';showReportModal();return;}
 if(a==='reports-close'){if(reportSource==='server')send('teacher:stats-logout');reportOpen=false;reportData=null;reportSource='';document.getElementById('reportModal')?.remove();return;}
 if(a==='reports-unlock'){unlockReports();return;}
 if(a==='reports-csv'){exportReportCSV();return;}
 if(a==='reports-refresh'){if(currentRole==='teacher')send('teacher:stats-view');return;}
 if(a==='reports-lock'){reportData=null;reportSource='';reportSelection='current';send('teacher:stats-logout');showReportModal();return;}
 if(a==='report-select'){return;}
 if(a==='test-audio'){speak('Hello! Let us find some gold!');return;}
 if(a==='speak'||a==='slow'){if(me?.challenge?.say)speak(me.challenge.say,a==='slow');else if(me?.question)speak(me.question.say,a==='slow');return;}
 if(a==='tile'){
  if(me?.question?.kind==='build'&&buildSelection.length<me.question.buildCount){
   const i=Number(button.dataset.index);
   if(!buildSelection.includes(i)){buildSelection.push(i);renderStudent();}
  }return;
 }
 if(a==='back-tile'){
  if(buildSelection.length){buildSelection.pop();renderStudent();}return;
 }
 if(a==='submit-build'){
  if(me?.question?.kind==='build'&&buildSelection.length===me.question.buildCount){
    send('student:build',{indices:buildSelection,nonce:me.question.nonce});
  }return;
 }
 if(a==='answer'){
  if(me?.question){send('student:answer',{index:Number(button.dataset.index),nonce:me.question.nonce});}return;
 }
 if(a==='chest'){send('student:chest',{index:Number(button.dataset.index)});return;}
 if(a==='target'){send('student:target',{targetId:button.dataset.id});return;}
 if(a==='skip-swap'){send('student:skip-swap');return;}
 if(a==='next'){send('student:next');return;}
 if(a==='challenge-answer'){send('student:challenge',{nonce:me?.challenge?.nonce,index:Number(button.dataset.index)});return;}
 if(a==='challenge-tile'){
   const i=Number(button.dataset.index);
   if(me?.challenge?.kind==='build'&&!buildSelection.includes(i)&&buildSelection.length<me.challenge.buildCount){buildSelection.push(i);renderStudent();}
   return;
 }
 if(a==='challenge-back'){buildSelection.pop();renderStudent();return;}
 if(a==='challenge-submit'){send('student:challenge',{nonce:me?.challenge?.nonce,indices:buildSelection});return;}
}
document.addEventListener('click',e=>{const btn=e.target.closest('button[data-action]');if(btn)runAction(btn);});
document.addEventListener('keydown',e=>{if(e.key==='Escape'){qrExpanded=false;document.getElementById('qrOverlay')?.classList.add('hidden');}});
document.addEventListener('keydown',e=>{if(e.key==='Enter'&&e.target.id==='joinName'){document.querySelector('[data-action="join"]')?.click();}if(e.key==='Enter'&&e.target.id==='reportPassword')unlockReports();});
window.addEventListener('beforeunload',()=>{try{speechSynthesis.cancel();}catch{}});
connect();
