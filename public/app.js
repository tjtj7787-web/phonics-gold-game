'use strict';
const ROOT = document.getElementById('root');
const CONN = document.getElementById('connection');
const TOAST = document.getElementById('toast');
const TEACHER_KEY = 'phonics-gold-teacher-v1';
const STUDENT_KEY = 'phonics-gold-student-v1';
let sock=null, connected=false, reconnectAttempts=0, currentRole='guest', roomState=null, me=null;
let lastSignature='', teacherPrefs={duration:10,mode:'classic',level:'easy'}, guestRoom=new URLSearchParams(location.search).get('room')||'';
let resumeSent=false, buildSelection=[], lastQuestionTag='';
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
function updateTimer(){const el=document.getElementById('timer');if(el&&roomState){const sec=roomState.remaining??0;const min=String(Math.floor(sec/60)).padStart(2,'0'),s=String(sec%60).padStart(2,'0');el.textContent=`⏱ ${min}:${s}`;}}
function renderHome(){
 roomState=null;me=null;lastSignature='';
 ROOT.innerHTML=`<section class="main-card intro"><div class="hero-emoji">🏴‍☠️</div><div class="eyebrow">REAL-TIME PHONICS GOLD QUEST</div><h1>영어 소리를 듣고<br>보물상자를 열어요!</h1><p>학급 친구들과 실시간으로 골드를 모으는 파닉스 대전!<br>선생님은 방을 만들고, 학생은 6자리 코드로 입장합니다.</p><div class="actions"><button class="btn" data-action="teacher-create">👩‍🏫 선생님 · 방 만들기</button><button class="btn alt" data-action="show-join">🎮 학생 · 게임 참가</button></div><div id="joinForm" class="hidden" style="margin:20px auto 0;max-width:380px"><label class="field">6자리 방 코드<input id="joinCode" maxlength="6" inputmode="numeric" placeholder="예: 123456" value="${esc(guestRoom)}"></label><label class="field">나의 별명 (실명 사용하지 않기)<input id="joinName" maxlength="12" placeholder="예: 토끼07"></label><button class="btn gold" data-action="join" style="width:100%;margin-top:18px">보물 찾으러 가기!</button></div><div class="tip">🔊 <strong>이어폰 또는 스피커가 필요해요.</strong> 영어 소리를 듣고 답하는 게임입니다. 정답을 맞혀도 골드는 운에 따라 달라질 수 있어요. 정답률은 따로 기록됩니다.</div></section>`;
 if(guestRoom){document.getElementById('joinForm').classList.remove('hidden');}
}
function render(){if(currentRole==='teacher')renderTeacher();else if(currentRole==='student')renderStudent();else renderHome();}
function statusText(s){return s==='waiting'?'대기 중':s==='running'?'진행 중':'종료';}
function leaderboard(players, myId='',full=false){
 if(!players?.length)return `<p class="mini">아직 참가자가 없어요.</p>`;
 return `<div class="leaders">${players.map((p,i)=>`<div class="lead ${p.id===myId?'me':''}"><span class="rank">${i===0?'🥇':i===1?'🥈':i===2?'🥉':`${i+1}위`}</span><span class="name">${esc(p.name)} ${p.online?'':'<small>· 오프라인</small>'}</span><span class="money">🪙 ${Number(p.gold).toLocaleString()}</span>${full?`<small>첫 정답 ${p.firstCorrect}/${p.completed}</small>`:''}</div>`).join('')}</div>`;
}
function renderTeacher(){
 const r=roomState;if(!r)return;
 const n=r.players.length;const waiting=r.status==='waiting';
 const url=`${location.origin}${location.pathname}?room=${r.code}`;
 ROOT.innerHTML=`<div class="two-col"><div class="stack"><section class="card"><div class="topline"><span class="tag ${r.status==='running'?'green':r.status==='ended'?'red':''}">${statusText(r.status)}</span>${r.status==='running'?'<span class="timer" id="timer"></span>':''}</div><div class="eyebrow">교실 실시간 게임 방</div><div class="roomcode mono">${r.code}</div><p class="mini">학생들에게 이 6자리 코드를 알려 주세요. 또는 참가 링크를 공유하세요.</p><div class="actions"><button class="btn alt small" data-action="copy-code">방 코드 복사</button><button class="btn alt small" data-action="copy-link">참가 링크 복사</button></div></section>
 <section class="card"><h3>🎛️ 게임 설정</h3><div class="settings"><label class="field">진행 시간<select id="duration" ${waiting?'':'disabled'}>${[5,10,15,20].map(x=>`<option value="${x}" ${r.duration===x?'selected':''}>${x}분</option>`).join('')}</select></label><label class="field">학습 난이도<select id="level" ${waiting?'':'disabled'}><option value="easy" ${r.level==='easy'?'selected':''}>기초</option><option value="mixed" ${r.level==='mixed'?'selected':''}>기초 + 응용</option></select></label><label class="field">보물상자 규칙<select id="mode" ${waiting?'':'disabled'}><option value="classic" ${r.mode==='classic'?'selected':''}>경쟁 (뺏기·교환)</option><option value="friendly" ${r.mode==='friendly'?'selected':''}>평화 (서로 뺏기 없음)</option></select></label></div><div class="actions">${waiting?`<button class="btn alt" data-action="save-config">설정 저장</button><button class="btn" data-action="start" ${!n?'disabled':''}>🚀 게임 시작</button>`:r.status==='running'?`<button class="btn danger" data-action="end">⛔ 게임 종료</button>`:`<button class="btn" data-action="reset">🔄 같은 방에서 다시 게임</button>`}</div><p class="note">실제 골드 계산과 정답 판정은 서버에서 처리됩니다. 게임 시작 후 설정 변경은 제한됩니다.</p></section>
 <section class="card"><h3>📣 현재 소식</h3><div class="banner">${esc(r.announcement||'친구들이 입장하면 여기에서 게임 상황을 확인할 수 있어요.')}</div></section></div>
 <div class="stack"><section class="card"><h3>📊 실시간 학급 현황</h3><div class="statrow"><div class="statbox"><b>${n}</b><span>참가 학생</span></div><div class="statbox"><b>${r.players.filter(p=>p.online).length}</b><span>접속 중</span></div><div class="statbox"><b>${r.players.reduce((acc,p)=>acc+p.completed,0)}</b><span>해결한 문제</span></div></div></section><section class="card"><div class="topline"><h3>🏆 실시간 순위</h3><button class="btn ghost small" data-action="export">📥 결과 CSV</button></div>${leaderboard(r.players,'',true)}<p class="note">골드 순위와 학습 정답 수를 함께 확인할 수 있어요. 점수는 서버 재시작 시 사라집니다.</p></section></div></div>`;
 updateTimer();
}
function questionPanel(q){
 if(!q)return `<section class="card question"><h2>🔍 문제를 불러오는 중이에요</h2></section>`;
 const phase=q.phase;
 if(phase==='chest')return `<section class="card treasure-scene"><div class="sparkle">✨</div><div class="eyebrow">정답! 보물을 찾았어요</div><h2>보물상자를 하나 골라요!</h2><p>어떤 보상이 나올지는 상자를 열어야 알 수 있어요.</p><div class="chests">${[0,1,2].map(i=>`<button class="chest" data-action="chest" data-index="${i}">🎁<small>${i+1}번 상자</small></button>`).join('')}</div></section>`;
 if(phase==='target')return `<section class="card treasure-scene"><div class="sparkle">🔄</div><h2>어떤 친구를 선택할까요?</h2><p>골드를 가져오거나 서로 바꾸는 보상이에요.</p><div class="target-list">${(q.targets||[]).map(t=>`<button class="target" data-action="target" data-id="${esc(t.id)}">${esc(t.name)}<small>🪙 ${Number(t.gold).toLocaleString()} 골드</small></button>`).join('')}</div></section>`;
 if(phase==='ready')return `<section class="card question"><div class="end-hero">${q.lastReward?'🎉':'🧩'}</div><h2>${q.lastReward?'보물 탐험 성공!':'한 문제를 배웠어요!'}</h2>${q.lastReward?`<div class="feedback good">${esc(q.lastReward)}</div>`:''}<div class="feedback neutral">${esc(q.feedback)}<div style="margin-top:8px">정답: <strong>${esc(q.answer)}</strong><br><span class="mini">${esc(q.tip)}</span></div></div><button class="btn" data-action="next" style="width:100%">다음 문제로 가기 ➜</button></section>`;
 const onset=q.kind==='onset';
 if(q.kind==='build'){
    const chosen=buildSelection.map(i=>q.options[i]);
    const cells=Array.from({length:q.buildCount},(_,i)=>`<span class="buildslot">${esc(chosen[i]||'?')}</span>`).join('');
    return `<section class="card question"><span class="lesson">${q.lesson}단원 단어 · 소리 조립</span><h2>들리는 단어를 만들어요!</h2><p class="mini">음성을 듣고 조각을 순서대로 선택하세요.</p><button class="speak" data-action="speak" aria-label="영어 발음 듣기">🔊</button><div class="audio-tools"><button class="btn alt small" data-action="speak">🔁 다시 듣기</button><button class="btn ghost small" data-action="slow">🐢 천천히 듣기</button></div>${phase==='retry'?`<div class="feedback bad">${esc(q.feedback)}</div>`:''}<div class="buildrow">${cells}</div><div class="answers">${q.options.map((x,i)=>`<button class="answer" data-action="tile" data-index="${i}" ${buildSelection.includes(i)||buildSelection.length>=q.buildCount?'disabled':''}>${esc(x)}</button>`).join('')}</div><div class="actions"><button class="btn alt" data-action="back-tile" ${!buildSelection.length?'disabled':''}>↶ 한 조각 되돌리기</button><button class="btn" data-action="submit-build" ${buildSelection.length!==q.buildCount?'disabled':''}>조립한 단어 확인 ✓</button></div></section>`;
 }
 const title=onset?'처음에 들리는 소리는?':'들리는 영어 단어는?';
 return `<section class="card question"><span class="lesson">${q.lesson}단원 단어 · ${onset?'첫소리': '단어 듣기'}</span><h2>${title}</h2><p class="mini">${onset?'단어를 듣고 첫소리에 해당하는 글자를 선택해요.':'영어 발음을 잘 듣고 알맞은 철자를 고르세요.'}</p><button class="speak" data-action="speak" aria-label="영어 발음 듣기">🔊</button><div class="audio-tools"><button class="btn alt small" data-action="speak">🔁 다시 듣기</button><button class="btn ghost small" data-action="slow">🐢 천천히 듣기</button></div>${phase==='retry'?`<div class="feedback bad">${esc(q.feedback)}</div>`:''}<div class="answers">${q.options.map((x,i)=>`<button class="answer ${q.wrong.includes(i)?'wrong':''}" data-action="answer" data-index="${i}" ${q.wrong.includes(i)?'disabled':''}>${esc(x)}</button>`).join('')}</div><p class="note">소리가 안 들리면 기기 볼륨을 확인하고, 스피커 버튼을 눌러 주세요.</p></section>`;
}
function renderStudent(){
 const r=roomState,p=me;if(!r||!p)return;
 const tag=p.question?`${p.question.nonce}:${p.question.phase}`:'';
 if(tag!==lastQuestionTag){buildSelection=[];lastQuestionTag=tag;}
 ROOT.innerHTML=`<div class="two-col"><div class="stack"><section class="card"><div class="topline"><span class="tag ${r.status==='running'?'green':r.status==='ended'?'red':''}">${statusText(r.status)}</span>${r.status==='running'?'<span class="timer" id="timer"></span>':''}</div><div class="statrow"><div class="statbox"><b>🪙 ${Number(p.gold).toLocaleString()}</b><span>나의 골드</span></div><div class="statbox"><b>${p.firstCorrect}/${p.completed}</b><span>첫 시도 정답</span></div><div class="statbox"><b>${r.players.findIndex(x=>x.id===p.id)+1}위</b><span>현재 순위</span></div></div></section>${r.status==='waiting'?`<section class="card" style="text-align:center"><div class="end-hero">⏳</div><h2>${esc(p.name)}님, 입장 완료!</h2><p>선생님이 게임을 시작하면 문제가 나타나요.<br>잠시 기다리며 이어폰과 볼륨을 확인해 주세요.</p><button class="btn alt" data-action="test-audio">🔊 소리 테스트</button></section>`:r.status==='ended'?`<section class="card" style="text-align:center"><div class="end-hero">🏆</div><h2>모두 수고했어요!</h2><p>오늘의 최종 골드: <strong>🪙 ${Number(p.gold).toLocaleString()}</strong></p><p>문제 해결 ${p.completed}개 · 첫 시도 정답 ${p.firstCorrect}개</p><div class="tip">게임 승부는 보물상자의 운에 따라 바뀔 수 있어요. 중요한 건 직접 소리를 듣고 단어를 읽는 힘이랍니다!</div></section>`:questionPanel(p.question)}</div><div class="stack"><section class="card"><h3>👋 ${esc(p.name)}의 교실</h3><p class="mini">방 코드: <strong class="mono">${r.code}</strong> · 현재 ${r.players.length}명 참가</p><div class="banner">${esc(r.announcement||'보물상자를 열어 골드를 모아 보세요!')}</div></section><section class="card"><h3>🏆 실시간 순위</h3>${leaderboard(r.players,p.id)}</section></div></div>`;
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
function exportCSV(){
 if(currentRole!=='teacher'||!roomState)return;
 const rows=[['순위','별명','골드','맞힌 문제','첫 시도 정답','완료 문제','첫 시도 정답률(%)']];
 roomState.players.forEach((p,i)=>rows.push([i+1,p.name,p.gold,p.correct,p.firstCorrect,p.completed,p.completed?Math.round(p.firstCorrect/p.completed*100):0]));
 const quoted=(v)=>'"'+String(v).replaceAll('"','""')+'"';
 const csv='\ufeff'+rows.map(r=>r.map(quoted).join(',')).join('\r\n');
 const url=URL.createObjectURL(new Blob([csv],{type:'text/csv;charset=utf-8'}));
 const a=document.createElement('a');a.href=url;a.download=`파닉스_골드_결과_${roomState.code}.csv`;document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1500);
}
async function copyText(text){try{await navigator.clipboard.writeText(text);showToast('복사했어요!');}catch{window.prompt('아래 내용을 복사해 주세요.',text);}}
function runAction(button){
 const a=button.dataset.action;if(!a)return;
 if(a==='show-join'){document.getElementById('joinForm')?.classList.toggle('hidden');return;}
 if(a==='teacher-create'){send('teacher:create');return;}
 if(a==='join'){
  const code=(document.getElementById('joinCode')?.value||'').trim();const name=(document.getElementById('joinName')?.value||'').trim();
  if(!/^\d{6}$/.test(code)){showToast('방 코드 6자리를 입력해 주세요.');return;}
  if(name.length<2||name.length>12){showToast('별명은 2~12글자로 입력해 주세요.');return;}
  send('student:join',{code,name});return;
 }
 if(a==='save-config'){
  send('teacher:config',{duration:Number(document.getElementById('duration').value),level:document.getElementById('level').value,mode:document.getElementById('mode').value});return;
 }
 if(a==='start'){send('teacher:start');return;}
 if(a==='end'){if(confirm('지금 게임을 종료할까요?'))send('teacher:end');return;}
 if(a==='reset'){if(confirm('모든 학생의 골드를 200으로 초기화하고 다시 시작할까요?'))send('teacher:reset');return;}
 if(a==='copy-code'){copyText(roomState.code);return;}
 if(a==='copy-link'){copyText(`${location.origin}${location.pathname}?room=${roomState.code}`);return;}
 if(a==='export'){exportCSV();return;}
 if(a==='test-audio'){speak('Hello! Let us find some gold!');return;}
 if(a==='speak'||a==='slow'){if(me?.question)speak(me.question.say,a==='slow');return;}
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
 if(a==='next'){send('student:next');return;}
}
ROOT.addEventListener('click',e=>{const btn=e.target.closest('button[data-action]');if(btn)runAction(btn);});
ROOT.addEventListener('keydown',e=>{if(e.key==='Enter'&&e.target.id==='joinName'){document.querySelector('[data-action="join"]')?.click();}});
window.addEventListener('beforeunload',()=>{try{speechSynthesis.cancel();}catch{}});
connect();
