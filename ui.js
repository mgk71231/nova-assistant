const $=i=>document.getElementById(i),{abs,min,max,sin,cos,random}=Math;
const api=async(p,d={})=>{const r=await fetch('/api/'+p,{method:'POST',headers:{'Content-Type':'application/json','X-Nova':TOKEN},body:JSON.stringify(d)});if(!r.ok)throw Error(r.status);return r.json()};
const wait=ms=>new Promise(r=>setTimeout(r,ms)),el=(t,s,c)=>{const e=document.createElement(t);if(s!=null)e.textContent=s;if(c)e.className=c;return e};
let C={name:'노바',call:'',rate:1.05,pitch:.95,voice:'',always:true},state='off',micOn=false,awakeUntil=0,busy=false,speaking=false,err=0,dead=0;
const T0=()=>performance.now();
const SUB={off:'마이크가 꺼져 있어요. 글자로 명령할 수 있어요',idle:()=>C.always?`“${C.name}”라고 불러 주세요`:'가운데를 누르고 말해 주세요',listen:'듣는 중',think:'생각하는 중',speak:'말하는 중'};
function setState(s){if(s!==state)wave();state=s;const v=SUB[s];$('sub').textContent=typeof v=='function'?v():v;$('mic').textContent=micOn?'마이크 켜짐':'마이크 꺼짐';$('mic').setAttribute('aria-pressed',micOn);if(pip)pipText()}
const rest=()=>LV||setState(!micOn?'off':T0()<awakeUntil?'listen':'idle');
let typer;function show(t,slow){clearInterval(typer);const e=$('say');if(!slow||t.length<4){e.textContent=t;pip&&pipText();return}let i=0;typer=setInterval(()=>{i+=2;e.textContent=t.slice(0,i);if(i>=t.length)clearInterval(typer);pip&&pipText()},38)}
function log(t,me){$('log').append(el('p',t.length>130?t.slice(0,130)+'…':t,me?'me':''));while($('log').children.length>7)$('log').firstChild.remove()}

/* ---- 소리 ---- */
let ac;const audio=()=>{ac??=new AudioContext;if(ac.state=='suspended')ac.resume().catch(()=>{});return ac};
function tone(f,at=0,len=.35,v=.1,type='sine',to){try{const a=audio(),t=a.currentTime+at,o=a.createOscillator(),g=a.createGain();o.type=type;o.frequency.setValueAtTime(f,t);if(to)o.frequency.exponentialRampToValueAtTime(to,t+len);g.gain.setValueAtTime(0,t);g.gain.linearRampToValueAtTime(v,t+.02);g.gain.exponentialRampToValueAtTime(.0008,t+len);o.connect(g).connect(a.destination);o.start(t);o.stop(t+len+.05)}catch{}}
const chime=k=>k=='up'?(tone(660),tone(990,.09)):k=='down'?(tone(880,0,.25,.07),tone(587,.08,.3,.07)):k=='bad'?(tone(240,0,.25,.09,'triangle'),tone(180,.12,.35,.09,'triangle')):k=='ring'?[0,.18,.36].forEach((d,i)=>tone([784,988,1319][i],d,.5,.16)):(tone(70,0,2.4,.16,'sawtooth',150),tone(220,.5,1.8,.05,'sine',880),[523,784,1047,1568].forEach((f,i)=>tone(f,1.9+i*.11,1.2,.06)));
let voices=[];const loadV=()=>{voices=speechSynthesis.getVoices().filter(v=>v.lang.replace('_','-').startsWith('ko'))};if(window.speechSynthesis){loadV();speechSynthesis.onvoiceschanged=loadV}
let sayId=0,V={state:'none'},A={state:'none'},src,oa,od;
/* 실시간 대화 */
let LV=null;const neural=()=>C.neural&&V.state=='ready';
const sound1=async(s,v)=>{const r=await fetch('/api/voice',{method:'POST',headers:{'Content-Type':'application/json','X-Nova':TOKEN},body:JSON.stringify({text:s,voice:v})});if(!r.ok)throw Error(r.status);return audio().decodeAudioData(await r.arrayBuffer())};
function playBuf(b){return new Promise(ok=>{const a=audio();if(!oa){oa=a.createAnalyser();oa.fftSize=512;oa.smoothingTimeConstant=.7;od=new Uint8Array(256);oa.connect(a.destination)}src=a.createBufferSource();src.buffer=b;src.connect(oa);const g=setTimeout(ok,b.duration*1000+1500);src.onended=()=>{clearTimeout(g);ok()};src.start()})}
const split=t=>(t.match(/.+?(?:[.!?]+(?=\s|$)|$)/g)||[]).map(s=>s.trim()).filter(Boolean).flatMap(s=>s.length>90?s.match(/.{1,90}(?:\s|$)|.{1,90}/g):[s]);
let ans={};const sec=m=>(m/1000).toFixed(1)+'초';function tookLine(){const e=$('took'),l=window.lastTook;e.hidden=!l;if(!l)return;e.classList.toggle('bad',!!ans.why);e.textContent=`듣기 ${sec(l[2])} · 생각 ${sec(l[3])} (${ans.by||'바로'}) · 목소리 ${sec(l[0])}`+(ans.why?` · 구글 문제: ${ans.why}`:'')}
let slowTill=0,tookT=0,hearMs=0,thinkMs=0,lastWord=0,mend=0;/* 느려서 기본 음성으로 바꿨으면, 정말 빨라졌을 때만 원래 목소리로 돌아온다 (목소리가 왔다갔다하지 않게) */
setInterval(async()=>{if(!slowTill||mend||busy||speaking||LV||!neural())return;mend=1;const t=T0();try{await sound1('목소리 확인 '+(Math.random()*9999|0));if(T0()-t<1500)slowTill=0}catch{}mend=0},20000);const within=(p,ms)=>{let t;return Promise.race([p,new Promise((_,no)=>{t=setTimeout(()=>no(Error('late')),ms)})]).finally(()=>clearTimeout(t))};
const heard=how=>{if(!tookT)return;const ms=Math.round(T0()-tookT);tookT=0;window.lastTook=[ms,how,hearMs,thinkMs];tookLine();if(ms>2000||thinkMs>5000)api('took',{ms,how,hear:hearMs,think:thinkMs}).catch(()=>{})};
async function speak(t){tookT=T0();if(!neural()||T0()<slowTill)return speakBasic(t);const p=split(t);if(!p.length)return;{const m=p[0].length>18&&p[0].match(/^(.{5,24}?,)\s+(.{4,})$/);if(m)p.splice(0,1,m[1],m[2])}hush();const id=++sayId;speaking=true;stopRec();duck(true);
 const get=s=>{const q=sound1(s);q.catch(()=>{});return q};let next=get(p[0]);
 for(let i=0;i<p.length;i++){let b;try{b=await within(next,i?5000:2500)}catch(x){if(x.message=='late')slowTill=Infinity;if(id==sayId)return speakBasic(p.slice(i).join(' '));return}if(id!=sayId)return;next=p[i+1]&&get(p[i+1]);if(state!='speak')setState('speak');heard('사람');await playBuf(b);if(id!=sayId)return}
 speaking=false;duck(false)}
let deaf=0;function speakBasic(t){return new Promise(done=>{if(!window.speechSynthesis)return done();speechSynthesis.cancel();const id=++sayId,parts=split(t);if(!parts.length)return done();
 speaking=true;stopRec();setState('speak');duck(true);let i=0,guard,tries=0;
 const fin=()=>{clearTimeout(guard);if(id==sayId){speaking=false;duck(false)}done()};
 const next=()=>{clearTimeout(guard);if(id!=sayId||!speaking||i>=parts.length)return fin();say1(parts[i++])};
 const say1=s=>{const u=new SpeechSynthesisUtterance(s);u.lang='ko-KR';u.rate=C.rate;u.pitch=C.pitch;const near=voices.find(v=>v.localService),v=deaf&&near||voices.find(v=>v.name==C.voice)||voices.find(v=>/Natural/.test(v.name))||voices.find(v=>/Google/.test(v.name))||voices[0];if(v)u.voice=v;
  let once=false;const go=()=>{if(!once){once=true;next()}};u.onend=go;u.onerror=go;
  u.onstart=()=>{if(once)return;heard('기본');clearTimeout(guard);guard=setTimeout(()=>{if(once)return;speechSynthesis.cancel();go()},3500+s.length*330/C.rate)};
  guard=setTimeout(()=>{if(once)return;once=true;speechSynthesis.cancel();if(id!=sayId)return fin();deaf=1;if(++tries<3)setTimeout(()=>id==sayId?say1(s):fin(),60);else fin()},2000);
  speechSynthesis.speak(u);window._u=u};next()})}
function hush(){sayId++;speaking=false;try{src?.stop()}catch{}src=null;try{speechSynthesis.cancel()}catch{}duck(false)}

/* ---- 듣기 ---- */
const SR=window.SpeechRecognition||window.webkitSpeechRecognition;let rec,ev=0,recLive=false,retry=120,denied=false,recT;
const flat=s=>s.replace(/[\s.,!?~]/g,''),esc=s=>s.replace(/[.*+?^${}()|[\]\\]/g,'\\$&');
/* 이름 알아듣기: 글자를 자음·모음으로 쪼개서 소리가 얼마나 비슷한지 본다 */
const CH=['ㄴㄹㅁㄷ','ㅂㅃㅍㅁ','ㄱㄲㅋ','ㄷㄸㅌ','ㅈㅉㅊ','ㅅㅆ','ㅇㅎ','ㅂㅇ'],JU=['ㅗㅓㅜㅛㅝㅠ','ㅏㅑㅘㅓ','ㅐㅔㅖㅒㅚㅙㅞ','ㅡㅜㅓ','ㅣㅢㅟ'],C1='ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ',V1='ㅏㅐㅑㅒㅓㅔㅕㅖㅗㅘㅙㅚㅛㅜㅝㅞㅟㅠㅡㅢㅣ';
const jamo=c=>{const n=c.charCodeAt(0)-44032;return n<0||n>11171?null:[C1[n/588|0],V1[(n%588)/28|0],n%28]},near=(a,b,G)=>a==b?0:G.some(g=>g.includes(a)&&g.includes(b))?.4:1;
function unlike(a,b){if(a.length!=b.length)return 9;let s=0;for(let i=0;i<a.length;i++){if(a[i]==b[i])continue;const x=jamo(a[i]),y=jamo(b[i]);if(!x||!y)return 9;s+=near(x[0],y[0],CH)+near(x[1],y[1],JU)+(x[2]==y[2]?0:!x[2]||!y[2]?.35:.5)}return s/a.length}
const NOTME=/^(네네|응응|엄마|아빠|누나|오빠|언니|너무|누가|뭐야|나가|나와|노래|로마|나야|너야|이거|저거|그거|아니|안녕|높아|녹아|좋아|넣어|놓아|노력|여보세요)$/,TAIL=/^(야|아|님|이야|씨)(?=[\s,.!?]|$)/;
function byRule(t){const nm=flat(C.name),n=nm=='노바'?'(?:노\\s*바|노봐|로바|누바|노와|[Nn]\\s*[Oo][Vv][Aa])':[...nm].map(esc).join('\\s*'),m=t.match(new RegExp('(?:^|\\s)(?:헤이\\s*|하이\\s*|야\\s*)?'+n+'(?:야|아|님)?(?=[\\s,.!?]|$)[\\s,.!?]*(.*)$'));return m?m[1].trim():null}
function byEar(t){const nm=flat(C.name),W=(C.wakes||[]).map(flat),s=t.replace(/^(헤이|하이|야|저기)[\s,]+/,'').trim(),f=flat(s);if(!f)return null;
 for(const w of W)if(f==w||f==w+'야'||f==w+w)return'';
 {const k=nm.length;if(f.length>k&&f.length%k==0&&f.match(new RegExp(`.{${k}}`,'g')).every(x=>unlike(x,nm)<=.45))return''}
 if(f.length<=nm.length+1&&!NOTME.test(f)){for(const x of[f,f.replace(/(야|아|님)$/,'')])if(unlike(x,nm)<=.45)return''}
 /* 문장 맨 앞이면 더 엄격하게 */
 for(const w of[nm,...W]){let k=0,i=0;while(i<s.length&&k<w.length){if(!/[\s.,!?~]/.test(s[i]))k++;i++}const head=flat(s.slice(0,i));let rest=s.slice(i);const q=rest.match(TAIL);if(q)rest=rest.slice(q[0].length);if(rest&&!/^[\s,.!?]/.test(rest))continue;if(!NOTME.test(head)&&unlike(head,w)<=(w==nm?.2:0))return rest.replace(/^[\s,.!?]+/,'').trim()}
 return null}
function afterName(t){let m=byRule(t);if(m===null)m=byEar(t);for(let i=0;m&&i<4;i++){const n=byRule(m)??(byEar(m)===''?'':null);if(n===null)break;m=n}return m}
function wake(){if(C.talk&&C.hasKey&&!LV&&T0()>noTalk){stopRec();chime('up');talkOn();return}awakeUntil=T0()+8000;chime('up');duck(true);if(C.hasKey)api('warm').catch(()=>{});show('네, 말씀하세요');setState('listen')}
let early=0,heardNow='';const DONE=/(줘|줘요|주세요|줄래|줄래요|해라|멈춰|그만|꺼|켜|뭐야|몇 ?시야|며칠이야|어때|어때요|있어\?|돼\?|할까|될까|인가요|나요|까요|세요|습니까|하자|고마워|안녕)[.?!\s]*$/;let heardAs='',learn=null;function learnt(e){for(let i=e.resultIndex;i<e.results.length;i++){const q=e.results[i];if(!q.isFinal)continue;const l=[...q].map(x=>flat(x.transcript)).filter(x=>x.length>=2&&x.length<=6&&!NOTME.test(x));if(!l.length){$('ln').textContent='이름만 짧게 불러 주세요';continue}learn.n++;learn.w.push(...l.slice(0,3));chime('up');$('ln').textContent=learn.n<4?`들었어요 (${learn.n}/4). 한 번 더 불러 주세요`:'';if(learn.n>=4)endLearn(true)}}
async function endLearn(ok){const l=learn;learn=null;if(!l)return;clearTimeout(l.t);$('lb').textContent='내 발음 익히기';if(ok){try{apply(await api('settings',{wakes:[...new Set([...l.w,...(C.wakes||[])])]}));$('ln').textContent='익혔어요. 이제 이렇게 들려도 알아들어요: '+[...new Set(l.w)].slice(0,6).join(', ')}catch{$('ln').textContent='저장하지 못했어요'}}else $('ln').textContent='소리를 못 들었어요. 마이크가 켜져 있는지 봐 주세요'}
function startRec(){clearTimeout(recT);if(LV||!SR||!micOn||recLive||speaking||busy||denied)return;if(!C.always&&!learn&&T0()>awakeUntil)return;
 rec=new SR;rec.lang='ko-KR';rec.continuous=true;rec.interimResults=true;rec.maxAlternatives=5;const me=rec;
 let ended=false;ev=T0();rec.onstart=()=>{if(me===rec&&!ended){recLive=true;ev=T0()}};
 rec.onresult=e=>{ev=T0();missed=0;clearTimeout(early);if(me!==rec||speaking||busy)return;retry=120;if(learn)return learnt(e);for(let i=e.resultIndex;i<e.results.length;i++){const r=e.results[i],t=r[0].transcript.trim(),awake=T0()<awakeUntil;let cmd=afterName(t);if(cmd===null&&!awake)for(const x of[...r].slice(1)){cmd=afterName(x.transcript.trim());if(cmd!==null)break}if(cmd===null&&!awake&&t){heardAs=t;$('sub').textContent=SUB.idle()+' · 들은 말: '+t.slice(-18)}
  if(!r.isFinal){if(cmd!==null&&!awake)wake();if(T0()<awakeUntil){awakeUntil=T0()+8000;const v=cmd??t;if(v){show(v);if(v!==heardNow){heardNow=v;lastWord=T0()}const alts=[...r].slice(1).map(x=>afterName(x.transcript.trim())??x.transcript.trim());early=setTimeout(()=>{if(me===rec&&!speaking&&!busy&&!LV&&!ringing)send(v,alts)},DONE.test(v)?550:1300)}}continue}
  const c=cmd!==null?cmd:awake?t:'';if(c){send(c,[...r].slice(1).map(x=>afterName(x.transcript.trim())??x.transcript.trim()));return}if(cmd!==null&&!awake)wake()}};
 rec.onerror=e=>{if(me!==rec)return;if(BX&&!plain&&(e.error=='audio-capture'||e.error=='not-allowed'&&ms?.active)){plain=true;return}if(e.error=='not-allowed'||e.error=='service-not-allowed'){denied=true;micOn=false;show('마이크가 막혀 있어요. 창 위쪽 자물쇠 모양을 눌러 마이크를 허용해 주세요');setState('off')}else if(e.error=='audio-capture'){show('마이크를 찾지 못했어요');retry=4000}else if(e.error=='network'){retry=min(10000,retry*2);if(retry>1500)show('음성 인식 서버에 연결하지 못했어요. 인터넷을 확인해 주세요')}};
 rec.onend=()=>{ended=true;if(me!==rec)return;recLive=false;recT=setTimeout(startRec,retry)};
 recLive=true;const bt=boost();try{bt?rec.start(bt):rec.start()}catch{if(bt)plain=true;recLive=false;recT=setTimeout(startRec,bt?200:1000)}}
function stopRec(){clearTimeout(recT);const r=rec;rec=null;recLive=false;try{r?.abort()}catch{}}
/* 작은 목소리를 키워서 음성 인식에 넘긴다. 못 들으면 원래 방식과 번갈아 본다 */
let BX=null,plain=false,missed=0,talking=0;function boost(){if(!ms||plain)return null;try{if(!BX||BX.ms!==ms){const a=audio(),i=a.createMediaStreamSource(ms),h=a.createBiquadFilter(),g=a.createGain(),c=a.createDynamicsCompressor(),o=a.createMediaStreamDestination();h.type='highpass';h.frequency.value=90;g.gain.value=2.5;c.threshold.value=-18;c.knee.value=12;c.ratio.value=8;c.attack.value=.004;c.release.value=.18;i.connect(h).connect(g).connect(c).connect(o);BX={ms,g,o,peak:.05}}const t=BX.o.stream.getAudioTracks()[0];return t?.readyState=='live'?t:null}catch{return null}}
let quiet=0;setInterval(()=>{if(!micOn||!an||speaking||busy||LV)return;an.getByteTimeDomainData(td);let s=0;for(const v of td){const x=(v-128)/128;s+=x*x}const l=Math.sqrt(s/512);mlev=l;floor=l<floor?floor*.9+l*.1:floor*.995+l*.005;const on=l>max(.012,floor*3);
 if(on){talking++;if(BX){BX.peak=max(l,BX.peak*.98);BX.g.gain.setTargetAtTime(min(9,max(1,.16/BX.peak)),audio().currentTime,.3)}quiet=0}else if(++quiet==9){/* 말소리가 있었는데 아무 글자도 안 왔다 */if(talking>=4&&recLive&&T0()-ev>1500&&T0()-talkAt>900&&++missed>=3){missed=0;plain=!plain;stopRec();again()}talking=0}if(on&&talking==1)talkAt=T0()},100);let mlev=0,floor=.01,talkAt=0;
const again=()=>{clearTimeout(recT);recT=setTimeout(startRec,250)};
let an,fd,td,ms;async function meter(){if(ms)return;try{ms=await navigator.mediaDevices.getUserMedia({audio:{echoCancellation:true,noiseSuppression:true,autoGainControl:true}});an=audio().createAnalyser();an.fftSize=512;an.smoothingTimeConstant=.72;fd=new Uint8Array(256);td=new Uint8Array(512);ac.createMediaStreamSource(ms).connect(an)}catch(e){if(e.name=='NotAllowedError')denied=true}}
async function mic(on){if(on){denied=false;await meter();micOn=!denied;if(denied)show('마이크를 허용해 주세요. 글자로 적는 건 지금도 돼요');else if(!SR){micOn=false;show('이 브라우저는 음성 인식이 안 돼요. 크롬으로 열어 주세요')}else again()}else{micOn=false;stopRec();ms?.getTracks().forEach(t=>t.stop());ms=an=null;awakeUntil=0}rest()}
setInterval(()=>{if(LV)return;if(state=='listen'&&T0()>awakeUntil&&!busy){duck(false);chime('down');show('');if(!C.always)stopRec();rest()}
 if(recLive&&T0()-ev>75000){stopRec();again()}
 if(micOn&&!recLive&&!speaking&&!busy&&!denied&&C.always&&T0()-lastTry>5000){lastTry=T0();startRec()}},400);let lastTry=0;

/* ---- 명령 ---- */
const ctxNow=()=>({now:cur>=0&&items[cur]?items[cur].title:'',q:lastQ,list:$('yt').classList.contains('on')?items.map(v=>v.title):[]});
async function send(t,alts){if(LV&&!LV.over){log(t,true);api('live/text',{text:t}).catch(()=>{});return}if(busy)return;if(ringing&&/그만|꺼|알겠|확인|멈춰|오케이|응/.test(t))return stopRing();hush();busy=true;clearTimeout(early);hearMs=lastWord?Math.round(T0()-lastWord):0;lastWord=0;heardNow='';stopRec();show(t);log(t,true);setState('think');let r;const t0=T0();
 try{r=await api('say',{text:t,alts:alts||[],ctx:ctxNow()})}catch{r={say:'본체와 연결이 끊겼어요. 노바를 껐다가 다시 켜 주세요',ui:[],error:true}}
 thinkMs=Math.round(T0()-t0);ans={by:r.by,why:r.why};busy=false;if(r.error){err=1;chime('bad')}refresh();steps(r.steps||[]);
 const ui=r.ui||[],plays=ui.some(u=>'play'in u||'pick'in u||u.web||u.player=='resume'||u.player=='next'),sleep=ui.some(u=>u.sleep);
 if(!plays)ui.forEach(doUI);if(r.say){show(r.say,true);log(r.say);const cut=cuts;await speak(r.say);if(cuts!=cut)return}if(busy)return;if(plays)ui.forEach(doUI);
 awakeUntil=micOn&&!sleep&&!plays?T0()+8000:0;if(plays||sleep)setTimeout(()=>{if(!busy&&!speaking&&state!='listen')show('')},3500);rest();again()}
$('ask').onsubmit=e=>{e.preventDefault();const t=$('text').value.trim();if(t&&!busy){$('text').value='';send(t)}};
for(const t of['브리핑 해줘','노래 틀어줘','25분 집중','최근에 받은 파일 찾아줘','내일 날씨 알려줘']){const b=el('button',t);b.onclick=()=>send(t);$('chips').append(b)}

/* ---- 유튜브 ---- */
let cuts=0,ducked=false;let items=[],cur=-1,yp,ytReady,dog;
const loadYT=()=>ytReady??=new Promise((ok,no)=>{if(window.YT?.Player)return ok();window.onYouTubeIframeAPIReady=ok;const s=document.createElement('script');s.src='https://www.youtube.com/iframe_api';s.onerror=()=>{ytReady=null;no()};document.head.append(s);setTimeout(()=>{if(!window.YT?.Player){ytReady=null;no()}},9000)});
function duck(on){if(on!==ducked){ducked=on;api('duck',{on}).catch(()=>{})}try{yp?.setVolume?.(on?10:100)}catch{}}
const yt=on=>{$('yt').classList.toggle('on',on);document.body.classList.toggle('tv',on);if(!on)$('yt').classList.remove('full')};
const btns=on=>{for(const b of['list','out','big'])$(b).hidden=!on};
function grid(){$('play').hidden=true;$('grid').hidden=false;btns(false);$('grid').replaceChildren(...items.map((v,i)=>{const b=el('button'),im=new Image;im.alt='';im.src=`https://i.ytimg.com/vi/${v.id}/mqdefault.jpg`;b.append(im,el('b',i+1),el('span',v.title+(v.len?` · ${v.len}`:'')));b.onclick=()=>{cuts++;hush();rest();again();play(i)};return b}))}
function kill(){clearTimeout(dog);try{yp?.destroy()}catch{}yp=null;$('play').replaceChildren()}
async function play(i){if(!items.length){show('먼저 유튜브에서 뭘 찾을지 말해 주세요');return}if(!items[i]){show(`목록에는 ${items.length}번까지 있어요`);return}cur=i;kill();yt(true);$('grid').hidden=true;$('play').hidden=false;btns(true);$('q').textContent=items[i].title;
 try{await loadYT()}catch{return cur===i&&watch('script')}if(cur!==i||!$('yt').classList.contains('on'))return;const d=el('div');$('play').replaceChildren(d);dog=setTimeout(()=>{if(cur===i&&yp)watch('timeout')},12000);
 yp=new YT.Player(d,{width:'100%',height:'100%',videoId:items[i].id,playerVars:{autoplay:1,playsinline:1,rel:0,origin:location.origin},events:{onReady:e=>{e.target.setVolume(100);e.target.playVideo()},onStateChange:e=>{if(e.data==1||e.data==3)clearTimeout(dog);if(e.data==0&&cur===i){kill();items[i+1]?play(i+1):grid()}},onError:e=>{if(cur===i)watch(e.data)}}})}
function watch(code){const v=items[cur];kill();grid();if(v){api('watch',{id:v.id,code}).catch(()=>{});show('유튜브 창에서 바로 틀었어요')}}
function shut(){cur=-1;kill();yt(false)}
let lastQ='';function doUI(u){if(u.talk)setTimeout(talkOn,50);if(u.files)files(u.files);if(u.focus)focus(u.focus);if(u.yt){lastQ=u.q;files();kill();cur=-1;items=u.yt;$('q').textContent='유튜브 · '+u.q;grid();yt(true);if('play'in u)play(u.play)}
 if('pick'in u)play(u.pick);
 if(u.player=='pause')yp?.pauseVideo?.();if(u.player=='resume')yp?.playVideo?.();if(u.player=='next'&&cur>=0)play(cur+1);if(u.player=='prev'&&cur>0)play(cur-1);if(u.player=='restart')yp?.seekTo?.(0,true);if(/^[+-]\d+$/.test(u.player||''))yp?.seekTo?.(Math.max(0,yp.getCurrentTime()+ +u.player),true);if(/x$/.test(u.player||''))yp?.setPlaybackRate?.(parseFloat(u.player));if(u.player=='small')$('yt').classList.remove('full');if(u.player=='close')shut();if(u.player=='full'&&$('yt').classList.contains('on'))$('yt').classList.add('full')}
$('close').onclick=()=>$('yt').classList.contains('full')?$('yt').classList.remove('full'):shut();$('list').onclick=()=>{cur=-1;kill();$('q').textContent='검색 결과';grid()};$('out').onclick=()=>{api('watch',{id:items[cur].id,code:'user'}).catch(()=>{});yp?.pauseVideo?.()};$('big').onclick=()=>$('yt').classList.toggle('full');

/* ---- 양옆 정보 ---- */
const WI={sun:'<circle cx="32" cy="32" r="12" fill="#ffc468"/><g stroke="#ffc468" stroke-width="3" stroke-linecap="round">'+[...Array(8)].map((_,i)=>{const a=i*Math.PI/4;return`<path d="M${32+cos(a)*18} ${32+sin(a)*18}L${32+cos(a)*25} ${32+sin(a)*25}"/>`}).join('')+'</g>',cloud:'<path d="M18 46h28a10 10 0 0 0 1-20 15 15 0 0 0-29-2 11 11 0 0 0 0 22z" fill="#9adfff" fill-opacity=".85"/>'};
WI.part=`<g transform="translate(12 -8) scale(.8)">${WI.sun}</g>${WI.cloud}`;WI.fog='<g stroke="#9adfff" stroke-width="4" stroke-linecap="round"><path d="M12 22h34M18 32h34M12 42h34"/></g>';
WI.rain=`<g transform="translate(0 -8)">${WI.cloud}</g><g stroke="#ffc468" stroke-width="3" stroke-linecap="round"><path d="M22 46l-3 9M33 46l-3 9M44 46l-3 9"/></g>`;WI.snow=`<g transform="translate(0 -8)">${WI.cloud}</g><g fill="#fdf6ea"><circle cx="21" cy="49" r="3"/><circle cx="32" cy="55" r="3"/><circle cx="43" cy="49" r="3"/></g>`;WI.storm=`<g transform="translate(0 -8)">${WI.cloud}</g><path d="M34 40l-8 11h7l-3 10 11-14h-7l4-7z" fill="#ffc468"/>`;
let WX=null;async function panel(){let p;try{p=await api('panel')}catch{return}const w=WX=p.weather;$('wc').textContent=(w?w.city:C.city||'')+' 날씨';
 if(w){$('wx').innerHTML=`<svg viewBox="0 0 64 64" aria-hidden="true">${WI[w.icon]||WI.cloud}</svg>`;$('wx').append(el('b',w.now+'°'),el('p',`${w.sky} · 최고 ${w.days[0].hi}° 최저 ${w.days[0].lo}° · 비 ${w.days[0].rain}%`),el('p',`내일 ${w.days[1].sky} ${w.days[1].lo}° ~ ${w.days[1].hi}°`))}else $('wx').replaceChildren(el('span','날씨를 못 가져왔어요','empty'));
 $('news').replaceChildren(...(p.news.length?p.news.slice(0,4).map(n=>el('li',n.t)):[el('li','뉴스를 못 가져왔어요','empty')]))}
function steps(l){if(!l.length)return;if(l.some(s=>s.t=='파일 열기'&&s.ok))files();const o=$('steps');o.querySelector('.empty')?.remove();[...o.children].forEach(x=>x.classList.add('old'));l.slice().reverse().forEach((s,i)=>{const e=el('li',null,s.ok?'':'no');e.style.animationDelay=(l.length-1-i)*.16+'s';e.append(el('b',s.t),el('span',s.x.replace('|',' · ')));e.querySelector('b').style.fontWeight=400;o.prepend(e)});l.forEach((_,i)=>setTimeout(wave,i*170));while(o.children.length>9)o.lastChild.remove()}
function files(l){$('files').hidden=!l?.length;if(l)$('fl').replaceChildren(...l.map((f,i)=>{const li=el('li'),b=el('button'),d=el('div',f.name);d.append(el('br'),el('small',f.dir));b.append(el('b',i+1),d,el('small',f.day));b.onclick=()=>send(`${i+1}번 열어줘`);li.append(b);return li}))}$('fc').onclick=()=>files();
let fEnd=0;function focus(t){fEnd=t;$('focus').hidden=!t}$('fx').onclick=()=>{focus(0);send('집중 끝 알림 꺼줘')};setInterval(()=>{if(!fEnd)return;const s=Math.ceil(fEnd-Date.now()/1000);if(s<=0)return focus(0);$('fn').textContent=`${s/60|0}:${String(s%60).padStart(2,'0')}`},250);
const autos=[];setInterval(()=>{if(LV||busy||speaking||ringing||!document.body.classList.contains('ready')||(state=='listen'&&T0()<awakeUntil)||!autos.length)return;const a=autos.shift();if(a.do){log('예약한 일을 할게요');send(a.do)}else{show(a.tip,true);log(a.tip);speak(a.tip).then(()=>{rest();again()})}},300);
const ARC=2*Math.PI*42*.75;$('sys').innerHTML=['시피유','메모리','배터리'].map((n,i)=>`<div><div class="dial"><svg viewBox="0 0 100 100"><circle cx="50" cy="50" r="42" fill="none" stroke="#9adfff33" stroke-width="5" stroke-dasharray="${ARC} 999"/><circle id="d${i}" cx="50" cy="50" r="42" fill="none" stroke="#9adfff" stroke-width="5" stroke-dasharray="0 999" style="transition:stroke-dasharray .8s"/></svg><b id="n${i}">–</b></div>${n}</div>`).join('');
let alarms=[],calls=null,sig='';
function draw(s){[s.cpu,s.ram,s.bat].forEach((v,i)=>{$('n'+i).textContent=v??'–';const d=$('d'+i);d.setAttribute('stroke-dasharray',`${ARC*(v||0)/100} 999`);d.setAttribute('stroke',(i<2?v>=88:v!==null&&v<=15&&!s.ac)?'#ff7a5c':i==2?'#ffc468':'#9adfff')});
 V=s.voice||V;A=s.ai||A;upg();alarms=s.alarms;const g=JSON.stringify([s.todos,s.alarms]);if(g!==sig){sig=g;$('tn').textContent=s.todoN||'';$('todos').replaceChildren(...(s.todos.length?s.todos.map(t=>{const l=el('li'),b=el('button');b.append(el('span',t.text));b.title='끝냈으면 누르세요';b.onclick=async()=>{b.disabled=true;const r=await api('done',{id:t.id}).catch(()=>0);if(r)log(r.say);chime('up');refresh()};l.append(b);return l}):[el('li','“할 일에 장보기 추가해줘”','empty')]));
  $('alarms').replaceChildren(...(s.alarms.length?s.alarms.map(a=>{const l=el('li');l.append(el('b',''),el('span',a.text));return l}):[el('li','“3분 타이머 맞춰줘”','empty')]))}
 if(calls!==null&&s.calls>calls&&!busy)call();calls=s.calls;if(s.tip)autos.push({tip:s.tip});const late=s.due.filter(a=>!a.do||a.late);s.due.forEach(a=>a.do&&!a.late&&autos.push(a));if(late.length)startRing(late);if(s.exam){$('xs').textContent=s.exam.msg;$('xi').disabled=s.exam.state=='busy'}}
let ticking=false;async function refresh(){if(ticking)return;ticking=true;try{draw(await api('tick'));if(dead){dead=0;show('다시 연결됐어요')}}catch{if(++dead==4)show('본체가 꺼졌어요. 노바 창을 닫고 다시 켜 주세요')}ticking=false}
setInterval(refresh,1000);setInterval(panel,900000);
setInterval(()=>{const n=new Date,h=n.getHours();$('clock').textContent=`${h%12||12}:${String(n.getMinutes()).padStart(2,'0')}`;$('clock').append(el('small',h<12?'오전':'오후'));$('date').textContent=n.toLocaleDateString('ko-KR',{month:'long',day:'numeric',weekday:'long'});
 [...$('alarms').querySelectorAll('b')].forEach((b,i)=>{const a=alarms[i];if(!a)return;const s=max(0,Math.ceil(a.at-Date.now()/1000)),d=new Date(a.at*1000);b.textContent=s<3600?`${s/60|0}:${String(s%60).padStart(2,'0')}`:(d.getDate()!=n.getDate()?`${d.getMonth()+1}/${d.getDate()} `:'')+d.toLocaleTimeString('ko-KR',{hour:'numeric',minute:'2-digit'})})},500);
let ringing=null;function startRing(l){clearInterval(ringing);const t=l.map(a=>a.text).join(', '),say=l.every(a=>a.late)?'꺼져 있는 동안 놓친 알림이 있어요. '+t:l.every(a=>a.timer&&a.text=='타이머')?'타이머가 끝났어요':t+'. 시간이 됐어요';$('rt2').textContent=say;$('ring').hidden=false;chime('ring');wave();let n=0;ringing=setInterval(()=>{if(++n>20)return stopRing();chime('ring')},2600);log(say);if(!busy&&!speaking&&!LV)speak(say).then(()=>{if(micOn)awakeUntil=T0()+8000;rest();again()})}
function stopRing(){cuts++;clearInterval(ringing);ringing=null;$('ring').hidden=true;hush();rest();again()}$('stopring').onclick=stopRing;

/* ---- 실시간 대화 ---- */
let noTalk=0;const b64=s=>{const b=atob(s),n=b.length>>1,f=new Float32Array(n);for(let i=0;i<n;i++){let v=b.charCodeAt(i*2)|b.charCodeAt(i*2+1)<<8;if(v>32767)v-=65536;f[i]=v/32768}return f};
async function talkOn(){if(LV||busy)return;if(!C.hasKey){show('대화 모드는 구글 키가 필요해요. 설정에서 무료 키를 넣어 주세요');return}
 if(!micOn){await mic(true);if(!micOn)return}if(LV)return;hush();stopRec();const L=LV={over:false,playing:0,at:0,nodes:new Set,q:[],sending:false,bye:false};$('tk').setAttribute('aria-pressed',true);$('tk').textContent='대화 끝내기';show('연결하는 중이에요');setState('think');duck(true);
 L.cut=()=>{for(const n of L.nodes){n.onended=null;try{n.stop()}catch{}}L.nodes.clear();L.playing=0;L.at=0;src=null;if(LV===L)setState('listen')};
 try{const a=audio();await a.audioWorklet.addModule('/mic.js');const r=await api('live/start',{ctx:ctxNow()});if(r.error)throw Object.assign(Error('x'),{say:r.say});if(LV!==L||L.over){api('live/stop').catch(()=>{});return}
  L.in=a.createMediaStreamSource(ms);L.node=new AudioWorkletNode(a,'mic');L.in.connect(L.node);L.node.port.onmessage=e=>{let b=new Int16Array(e.data);if(L.playing){let s=0;for(const v of b)s+=v*v;L.floor=(L.floor??300)*.95+Math.sqrt(s/b.length)*.05;if(Math.sqrt(s/b.length)<max(420,L.floor*1.6))b=new Int16Array(b.length)}L.q.push(b);if(L.q.length>60)L.q.shift();pump(L)};
  chime('up');show('네, 듣고 있어요');setState('listen');events(L)}catch(x){fail(L,x.say||'대화 모드를 열지 못했어요. 평소처럼 부르는 건 계속 돼요')}}
async function pump(L){if(L.sending||L.over||!L.q.length)return;L.sending=true;try{const p=L.q.splice(0),n=p.reduce((s,b)=>s+b.length,0),o=new Int16Array(n);let i=0;for(const b of p){o.set(b,i);i+=b.length}await fetch('/api/live/audio',{method:'POST',headers:{'X-Nova':TOKEN},body:o.buffer});L.bad=0}catch{if(++L.bad>20)fail(L,'본체와 연결이 끊겼어요')}L.sending=false;if(L.q.length)pump(L)}
async function events(L){try{const r=await fetch('/api/live/events',{method:'POST',headers:{'Content-Type':'application/json','X-Nova':TOKEN},body:'{}'}),rd=r.body.getReader(),de=new TextDecoder;let buf='';for(;;){const{done,value}=await rd.read();if(done)break;buf+=de.decode(value,{stream:true});let k;while((k=buf.indexOf('\n'))>=0){const l=buf.slice(0,k);buf=buf.slice(k+1);if(l)on(L,JSON.parse(l))}if(L.over)break}}catch{}if(!L.over)talkOff()}
function on(L,m){if(L.over)return;if(m.cut)L.cut();if(m.audio)sing(L,b64(m.audio));if(m.me){show(m.me)}if(m.you)show(m.you);if(m.log){if(m.log[0])log(m.log[0],true);if(m.log[1])log(m.log[1])}if(m.work&&!L.playing)setState('think');
 if(m.steps){steps(m.steps);refresh();if(m.bad)err=1;const plays=m.ui.some(u=>'play'in u||'pick'in u||u.web||u.player=='resume'),sl=m.ui.some(u=>u.sleep);if(plays||sl){L.bye=true;L.later=m.ui;clearTimeout(L.t);L.t=setTimeout(()=>finish(L),9000)}else m.ui.forEach(doUI);if(!L.playing)setState('listen')}
 if(m.turn&&L.bye)finish(L);if('end'in m){L.over=true;const w=m.end;close(L);if(w){show(w);log(w)}}}
function finish(L){if(L.over)return;if(L.playing){clearTimeout(L.t);L.t=setTimeout(()=>finish(L),250);return}const u=L.later||[];talkOff(true);u.forEach(doUI)}
function sing(L,f){const a=audio(),b=a.createBuffer(1,f.length,24000);b.copyToChannel(f,0);if(!oa){oa=a.createAnalyser();oa.fftSize=512;oa.smoothingTimeConstant=.7;od=new Uint8Array(256);oa.connect(a.destination)}const n=a.createBufferSource();n.buffer=b;n.connect(oa);const t=max(a.currentTime+.06,L.at);n.start(t);L.at=t+b.duration;L.nodes.add(n);L.playing++;src=n;if(state!='speak')setState('speak');n.onended=()=>{L.nodes.delete(n);if(--L.playing<=0){L.playing=0;src=null;if(LV===L)setState('listen')}}}
function close(L){L.over=true;clearTimeout(L.t);L.cut();try{L.in?.disconnect();L.node?.disconnect();if(L.node)L.node.port.onmessage=null}catch{}if(LV===L)LV=null;$('tk').setAttribute('aria-pressed',false);$('tk').textContent='대화 모드';duck(false);awakeUntil=0;noTalk=T0()+1500;rest();again()}
function fail(L,t){if(L.over)return;api('live/stop').catch(()=>{});close(L);chime('bad');err=1;show(t);log(t);noTalk=T0()+60000}
function talkOff(quiet){const L=LV;if(!L)return;api('live/stop').catch(()=>{});close(L);if(!quiet){chime('down');show('')}}
$('tk').onclick=()=>LV?talkOff():talkOn();

/* ---- 부르기 ---- */
function call(){if(ringing)return stopRing();if(LV)return LV.playing?LV.cut():talkOff();if(speaking){cuts++;hush();rest();again();return}if(!document.body.classList.contains('ready')||busy)return;if(!micOn)return mic(true).then(()=>{if(micOn){wake();again()}else $('text').focus()});wake();stopRec();again()}
$('gl').onclick=call;$('mic').onclick=()=>{if(LV)talkOff();mic(!micOn)};
addEventListener('keydown',e=>{if(e.key=='Escape'){if(LV)return talkOff();files();$('yt').classList.remove('full');if(ringing)stopRing();else if(speaking){cuts++;hush();rest();again()}}});
$('full').onclick=()=>document.fullscreenElement?document.exitFullscreen():document.documentElement.requestFullscreen().catch(()=>{});document.onfullscreenchange=()=>$('full').textContent=document.fullscreenElement?'작게':'전체 화면';

/* ---- 항상 위에 뜨는 미니 창 ---- */
let pip,pc,pg;function pipText(){try{pip.document.getElementById('s').textContent=$('say').textContent||$('sub').textContent}catch{}}
if(!window.documentPictureInPicture)$('mini').hidden=true;
$('mini').onclick=async()=>{if(pip){pip.close();return}try{pip=await documentPictureInPicture.requestWindow({width:320,height:330})}catch{pip=null;return show('미니 창을 열지 못했어요')}
 const d=pip.document;d.title='NOVA 미니';d.body.style.cssText='margin:0;background:#04101b;color:#fdf6ea;font:16px/1.4 "Malgun Gothic",sans-serif;overflow:hidden;cursor:pointer;text-align:center';pc=d.createElement('canvas');pc.width=640;pc.height=500;pc.style.cssText='width:100%;display:block';const s=d.createElement('div');s.id='s';s.style.cssText='padding:4px 14px;max-height:66px;overflow:hidden';d.body.append(pc,s);pg=pc.getContext('2d');d.body.onclick=call;pipText();$('mini').textContent='미니 창 닫기';pip.addEventListener('pagehide',()=>{pip=null;$('mini').textContent='미니 창'})};

/* ---- 업그레이드 ---- */
let usig='';function upg(){const g=JSON.stringify([V,A,C.hasKey,window.lastTook]);if(g==usig)return;const was=usig&&JSON.parse(usig);usig=g;$('vs').textContent=(V.msg||'')+(V.state=='ready'&&window.lastTook?` · 듣기 ${(lastTook[2]/1000).toFixed(1)}초, 생각 ${(lastTook[3]/1000).toFixed(1)}초, 목소리 ${(lastTook[0]/1000).toFixed(1)}초`:'');$('vi').textContent={busy:'받는 중',ready:'설치됨',error:'다시 하기'}[V.state]||'설치';$('vi').disabled=V.state=='busy'||V.state=='ready';
 $('as').textContent=A.msg||'';$('ai').textContent={busy:'받는 중',ready:'설치됨',error:'다시 하기',missing:'설치'}[A.state]||'설치';$('ai').disabled=A.state=='busy'||A.state=='ready';$('ks').textContent=C.hasKey?'키가 들어 있어요':'';$('ki').textContent=C.hasKey?'바꾸기':'키 넣기';
 const n=[V,A].filter(x=>x.state=='busy').length;$('up').textContent=n?'받는 중':'업그레이드';$('up').classList.toggle('new',V.state!='ready');
 if(was&&was[0].state=='busy'&&V.state=='ready'&&/3단계|2단계/.test(was[0].msg)&&!busy&&!speaking&&document.body.classList.contains('ready')){const t='목소리를 바꿨어요. 이제 이 목소리로 말할게요';show(t,true);log(t);speak(t).then(()=>{rest();again()})}}
$('up').onclick=()=>$('ud').showModal();$('uc').onclick=()=>$('ud').close();$('xi').onclick=()=>api('check').then(refresh);$('vi').onclick=()=>api('setup',{what:'voice'}).then(refresh);$('ai').onclick=()=>api('setup',{what:'ai'}).then(refresh);$('ki').onclick=()=>{$('ud').close();$('set').click();$('key').focus()};
$('try').onclick=async()=>{const v=$('nv').value,t='안녕하세요. 저는 '+C.name+'예요. 이 목소리는 어떠세요?';hush();if(/^[MFX]\d$/.test(v)&&V.state=='ready'){$('try').disabled=true;try{await playBuf(await sound1(t,v))}catch{show('이 목소리를 만들지 못했어요')}$('try').disabled=false}else{const n=C.neural;C.neural=false;await speakBasic(t);C.neural=n;rest();again()}};

/* ---- 설정·도움말 ---- */
function apply(c){C={...C,...c};document.querySelectorAll('.nm').forEach(e=>e.textContent=C.name);rest()}
$('set').onclick=()=>{$('nm').value=C.name;$('cl').value=C.call;$('ct').value=C.city;$('key').value='';$('kst').textContent=C.hasKey?'키가 저장돼 있어요. 바꿀 때만 새로 넣으세요.':C.brain=='ollama'?'지금은 이 컴퓨터의 AI로 대화해요. 키를 넣으면 더 빠르고 똑똑해져요.':'아직 키가 없어요. 없어도 정해진 명령은 전부 돼요.';$('rt').value=C.rate;$('pt').value=C.pitch;$('al').checked=C.always;$('ey').checked=C.eye;$('tl').checked=C.talk;$('ln').textContent=C.wakes?.length?'익힌 발음: '+C.wakes.join(', '):'';$('lv').replaceChildren(...Object.entries({Achird:'다정한 남자',Algieba:'부드러운 남자',Umbriel:'편안한 남자',Puck:'활기찬 남자',Charon:'차분한 남자',Sulafat:'따뜻한 여자',Leda:'앳된 여자',Aoede:'산뜻한 여자'}).map(([v,n])=>new Option(n,v)));$('lv').value=C.lvoice;$('tp').checked=C.tips;$('ro').value=C.routines;$('vc').replaceChildren(new Option('자동 선택',''),...voices.map(v=>new Option(v.name,v.name)));$('vc').value=C.voice;if($('vc').selectedIndex<0)$('vc').value='';$('nv').replaceChildren(...[['X1','준 · 젊고 부드러운 남자'],['X2','하루 · 따뜻하고 낮은 남자'],['X3','민 · 밝고 또렷한 남자'],...['M','F'].flatMap(g=>[1,2,3,4,5].map(i=>[g+i,(g=='M'?'남자 ':'여자 ')+i]))].map(([v,n])=>{const o=new Option(n+(V.state=='ready'?'':' (설치하면 쓸 수 있어요)'),v);o.disabled=V.state!='ready';return o}),new Option('크롬 기본 음성',''));$('nv').value=C.neural&&V.state=='ready'?C.nvoice:'';$('dlg').returnValue='';$('dlg').showModal()};
$('dlg').onclose=async()=>{if(learn)endLearn(learn.n>0);if($('dlg').returnValue!='ok')return;const city=C.city;try{apply(await api('settings',{name:$('nm').value,call:$('cl').value,city:$('ct').value,key:$('key').value,voice:$('vc').value,rate:+$('rt').value,pitch:+$('pt').value,always:$('al').checked,eye:$('ey').checked,talk:$('tl').checked,lvoice:$('lv').value,tips:$('tp').checked,...(V.state=='ready'?{neural:!!$('nv').value,...($('nv').value?{nvoice:$('nv').value}:{})}:{}),routines:$('ro').value}));show('저장했어요')}catch{show('저장하지 못했어요')}$('key').value='';if(city!=C.city)panel();stopRec();again()};
$('lb').onclick=async()=>{if(learn)return endLearn(false);if(!micOn)await mic(true);if(!micOn){$('ln').textContent='마이크를 허용해 주세요';return}learn={n:0,w:[],t:setTimeout(()=>endLearn(learn.n>0),30000)};$('lb').textContent='그만하기';$('ln').textContent=`평소 목소리로 “${C.name}”를 네 번 불러 주세요. 한 번 부르고 1초 쉬어요`;hush();stopRec();again()};$('lc').onclick=async()=>{apply(await api('settings',{wakes:[]}));$('ln').textContent='익힌 발음을 지웠어요'};$('del').onclick=async()=>{apply(await api('settings',{clearKey:true}));$('kst').textContent='키를 지웠어요.'};$('ico').onclick=async()=>{$('ico').disabled=true;const r=await api('shortcut').catch(()=>({say:'만들지 못했어요'}));$('ico').textContent=r.say;$('ico').disabled=false};
const HX={'대화 모드 (구글 키 필요)':['대화 모드 시작'],'유튜브':['유튜브 열어줘','3번째 영상 켜줘','두 번째 줄 첫 번째 영상 틀어줘','유튜브에서 캐럴 찾아줘','아래로 내려줘','광고 넘겨줘','30초 앞으로','1.5배속으로 틀어줘','잔잔한 피아노 틀어줘','멈춰','다음 노래','크게 보여줘','유튜브 꺼줘'],'앱과 창':['메모장 열어줘','메모장 닫아줘','크롬으로 전환해줘','창 왼쪽으로 붙여줘','창 다 내려줘','네이버 열어줘','다운로드 폴더 열어줘','안녕하세요라고 써줘'],'컴퓨터':['볼륨 30으로 해줘','음소거','밝기 70으로 해줘','화면 캡처해줘','컴퓨터 상태 어때','배터리 얼마 남았어'],'하루':['브리핑 해줘','오늘 날씨 어때','뉴스 읽어줘','할 일에 장보기 추가해줘','장보기 완료했어','3분 타이머 맞춰줘','내일 아침 8시에 운동 알려줘','우유 사기라고 메모해줘'],'물어보기':['블랙홀이 뭐야','크리스마스까지 며칠 남았어','25 곱하기 4는','농담해 줘'],'가르치기':['내가 불 꺼라고 하면 밝기 낮춰줘','내가 공부하자라고 하면 유튜브 꺼줘'],'돌려 말하기 (구글 키 필요)':['아까 그거 말고 좀 신나는 걸로 하고 소리는 줄여','내일 비 오면 우산 챙기라고 아침 8시에 알려줘','졸린데 잠 깨는 노래 좀','이 화면 설명해줘','복사한 거 요약해줘','교수님께 보낼 결석 메일 써줘'],'파일':['최근에 받은 파일 찾아줘','과제 피피티 찾아줘','1번 열어줘'],'예약과 반복':['30분 뒤에 노래 꺼줘','매일 아침 8시에 브리핑 해줘','매주 월요일 9시에 분리수거 알려줘','25분 집중','스톱워치 시작'],'조작':['새 탭 열어줘','스크롤 내려줘','뒤로 가줘','저장해줘','크롬이랑 메모장 반반으로 해줘','블루투스 설정 열어줘'],'생활 정보':['미세먼지 어때','100달러 얼마야','로봇 뉴스 읽어줘','짜장면이랑 짬뽕 중에 골라줘','뭐가 메모리 많이 써'],'한 번에 여러 개':['메모장 열고 볼륨 20으로 해줘','작업 모드 시작','휴식 모드 시작']};
for(const[k,v]of Object.entries(HX)){const d=el('div',null,'ex');v.forEach(t=>{const b=el('button',t);b.onclick=()=>{$('hd').close();send(t)};d.append(b)});$('hx').append(el('h4',k),d)}
$('help').onclick=()=>$('hd').showModal();$('hc').onclick=()=>$('hd').close();

/* ---- 화면 그리기 ---- */
let e=.1,ph=0,sp=.4,sw=0,lit=0,boot=0,bootGo=false,x0=.5,last=0,wt=[-9,-9,-9,-9],wi=0,sw2=0;const bars=new Float32Array(32),wv=new Float32Array(4),still=matchMedia('(prefers-reduced-motion:reduce)').matches;
function wave(){wt[wi++%4]=performance.now()/1000}
const cv=$('gl');let paint=null;try{paint=Orb.make(cv)}catch(x){console.error(x)}if(!paint)document.body.style.background='radial-gradient(circle at 50% 42%,#ffc468 0,#0d3350 9%,#071524 40%,#02060d 75%)';
let q=1,slow=0;
function sound(t){let l=.1;if(state=='listen'&&an){an.getByteFrequencyData(fd);an.getByteTimeDomainData(td);let s=0;for(const v of td){const x=(v-128)/128;s+=x*x}l=.16+min(.84,Math.sqrt(s/512)*7);for(let i=0;i<32;i++)bars[i]+=(fd[2+i*2]/255*(1.1-i*.006)-bars[i])*.5}
 else if(state=='speak'&&(LV||neural())&&oa&&src){oa.getByteFrequencyData(od);let s=0;for(let i=0;i<32;i++){const v=od[1+i*2]/255;s+=v;bars[i]+=(v-bars[i])*.5}l=.12+min(.75,s/32*1.5)}
 else if(state=='idle'&&micOn&&an){an.getByteFrequencyData(fd);l=.09+min(.5,mlev*5);for(let i=0;i<32;i++)bars[i]+=(fd[2+i*2]/255*.7-bars[i])*.4}
 else{const on=state=='speak'?1:state=='think'?.35:state=='listen'?.4:.06;l=state=='speak'?.3+.5*abs(sin(t*8.3)*cos(t*3.1)):state=='think'?.36:state=='listen'?.3:state=='off'?.03:.09;for(let i=0;i<32;i++)bars[i]+=(on*abs(sin(t*(5+i%5)+i*1.9)*sin(t*2.7+i*.5))-bars[i])*.3}return l}
function frame(m){const t=m/1000,raw=t-last,dt=min(.05,max(0,raw));last=t;
 if(raw>.034&&raw<.3)slow++;else slow=max(0,slow-.5);if(slow>90&&q>.55){q-=.15;slow=0}
 const r=min(1.5,devicePixelRatio||1)*q,W=max(1,Math.round(innerWidth*r)),H=max(1,Math.round(innerHeight*r));if(cv.width!=W||cv.height!=H){cv.width=W;cv.height=H}
 const l=sound(t);e+=(l-e)*min(1,dt*(l>e?12:5));sp+=((state=='think'?3.2:state=='idle'?.55:state=='off'?.25:1)-sp)*min(1,dt*3);sw+=((state=='think'?1:0)-sw)*min(1,dt*2.5);lit+=((state=='listen'||state=='speak'?1:state=='think'?.6:.12)-lit)*min(1,dt*5);err*=1-min(1,dt*.9);if(bootGo)boot=min(1,boot+dt/2.4);if(!still)ph=(ph+dt*sp)%6283.18;
 const tv=document.body.classList.contains('tv'),tx=tv?.155:.5;x0=still?tx:x0+(tx-x0)*min(1,dt*5);const k=(.5-x0)/.345;if(state=='speak'&&t-sw2>.9){sw2=t;wave()}for(let i=0;i<4;i++)wv[i]=(t-wt[i])/1.5;
 const size=min(H*.152,W*.088)*(1-k)+min(H*.13,W*.062)*k;
 if(paint)try{paint({x:x0,y:.4+.03*k,size,t,phase:ph,e,boot:still&&bootGo?1:boot,spin:sp,swirl:sw,lit,err:min(1,err),waves:wv,bars})}catch(x){console.error(x);paint=null}
 if(pip&&pg){const s=size*3.1;try{pg.fillStyle='#04101b';pg.fillRect(0,0,640,500);pg.drawImage(cv,max(0,x0*W-s*1.28),max(0,(.4+.03*k)*H-s),s*2.56,s*2,0,0,640,500)}catch{}}
 (pip&&document.hidden?pip:window).requestAnimationFrame(frame)}
requestAnimationFrame(frame);

/* ---- 켜기 ---- */
const brief=()=>{const o=[],n=+$('tn').textContent||0,d=WX?.days?.[0];if(d&&d.rain>=60)o.push(d.sky=='눈'?'오늘은 눈 소식이 있어요':'오늘은 비 소식이 있어요');else if(d&&d.lo<=-8)o.push('오늘은 많이 추워요');if(n)o.push(`할 일이 ${n}개 남아 있어요`);return o.length?'. '+o.join('. '):''};let begun=false;async function begin(useMic){if(begun)return;begun=true;if($('hello').open)$('hello').close();audio();bootGo=true;chime('boot');const B=$('bootlog');B.hidden=false;const line=(a,b)=>{const d=el('div',a+' ');d.append(el('b',b));B.append(d);while(B.children.length>4)B.firstChild.remove()};
 const pn=panel();if(useMic)await mic(true);line('음성 인식',micOn?'연결됨':'꺼짐');await wait(520);line('컴퓨터 제어',dead?'확인 필요':'연결됨');await wait(520);line('대화 두뇌',{gemini:'제미나이 연결',ollama:'노트북 AI'}[C.brain]||'기본 명령과 백과사전');await wait(520);await Promise.race([pn,wait(1500)]);line('바깥 소식','확인');await wait(500);
 for(let i=0;i<16&&C.neural&&V.state=='busy'&&!/단계/.test(V.msg);i++){if(!i)line('목소리','깨우는 중');await wait(400);await refresh()}B.hidden=true;document.body.classList.add('ready');wave();const h=new Date().getHours(),t=`${h<6?'늦은 밤이네요':h<11?'좋은 아침이에요':h<18?'안녕하세요':'좋은 저녁이에요'}${C.call?', '+C.call:''}. ${C.name} 준비됐어요${brief()}`;if(micOn||!useMic)show(t,true);log(t);await speak(t);rest();again();let seen=1;try{seen=localStorage.getItem('nova-up4');localStorage.setItem('nova-up4','1')}catch{}if(!seen&&V.state=='none')$('ud').showModal()}
$('start').onclick=()=>begin(true);$('nomic').onclick=()=>begin(false);$('hello').addEventListener('cancel',x=>x.preventDefault());
(async()=>{try{apply(await api('state'))}catch{show('본체와 연결하지 못했어요. 노바를 다시 켜 주세요');document.body.classList.add('ready');return}refresh();
 let ok=false;try{ok=(await navigator.permissions.query({name:'microphone'})).state=='granted'}catch{}
 if(ok&&localStorage.getItem('nova-met'))begin(true);else{$('hello').showModal();$('start').focus()}try{localStorage.setItem('nova-met','1')}catch{}})();
