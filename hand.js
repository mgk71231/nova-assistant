/* 손으로 조작하기: 카메라 영상은 이 컴퓨터 안에서만 보고, 저장하거나 보내지 않는다 */
window.Hand=(()=>{
const {hypot,min,max,atan2,abs}=Math,A=4/3;
const D=(a,b)=>hypot((a.x-b.x)*A,a.y-b.y);
/* 떨림 줄이기 (1유로 필터) */
const euro=(fc=1.1,beta=9)=>{let x=null,dx=0,t0=0;const al=(f,dt)=>1/(1+1/(2*Math.PI*f*dt));return(v,t)=>{if(x===null||t-t0>.4){x=v;dx=0;t0=t;return v}const dt=max(.008,t-t0);t0=t;dx+=((v-x)/dt-dx)*al(1,dt);x+=(v-x)*al(fc+beta*abs(dx),dt);return x}};
/* 손 하나의 모양 읽기. 좌표는 거울처럼 뒤집은 0~1 */
function shape(p){const s=max(.02,D(p[0],p[9])),up=(t,m)=>D(p[t],p[0])>D(p[m],p[0])*1.12,f=[up(8,6),up(12,10),up(16,14),up(20,18)],n=f.filter(Boolean).length;
 return{s,f,n,far:D(p[8],p[0])/s,farm:D(p[12],p[0])/s,lift:(p[0].y-p[9].y)/s,pi:D(p[4],p[8])/s,pm:D(p[4],p[12])/s,x:(p[5].x+p[9].x+p[13].x+p[17].x)/4,y:(p[5].y+p[9].y+p[13].y+p[17].y)/4}}
/* 손 모양 -> 할 일. 화면이나 카메라 없이도 시험할 수 있게 따로 둔다 */
function brain(){let fx=euro(),fy=euro(),down=false,right=false,both=0,z0=0,a0=0,lost=0,frozen=null,scy=null,held=0,grip=0,wake=0,at=null,pin=0,pin2=0,mode='';
 const S={zoom:1,turn:0};
 return{S,get mode(){return mode},step(hs,t){const o=[];const h=hs.map(shape);
  if(h.length==2&&h.every(k=>k.n>=3)){                                   /* 두 손을 펴면 구체를 잡는다 */
   if(down){o.push({ev:'up'});down=false}both++;const d=hypot((h[0].x-h[1].x)*A,h[0].y-h[1].y),l=h[0].x<h[1].x?h:[h[1],h[0]],a=atan2(l[1].y-l[0].y,(l[1].x-l[0].x)*A);
   if(both==4){z0=d/S.zoom;a0=a-S.turn}if(both>4){S.zoom=max(.55,min(2.1,d/z0));S.turn=a-a0}mode='orb';lost=t;return o}
  both=0;
  if(!h.length){if(down&&t-lost>.25){o.push({ev:'up'});down=false}if(t-lost>.6){mode='';scy=null;wake=0}return o}
  lost=t;let k=h[0];if(h[1])k=at&&t-at.t<.5?(hypot(h[0].x-at.x,h[0].y-at.y)<=hypot(h[1].x-at.x,h[1].y-at.y)?h[0]:h[1]):h[0].s>=h[1].s?h[0]:h[1];at={x:k.x,y:k.y,t};     /* 두 손이 보여도 하던 손만 따라간다 */
  if(!wake){                                                             /* 손바닥을 펴서 잠깐 들어야 잡는다: 턱을 괴거나 타자 칠 때는 가만히 */
   if(k.n>=4&&k.lift>.6){grip||=t;if(t-grip>.3)wake=t;else{mode='ready';return o}}else{grip=0;mode='idle';return o}}grip=0;
  const X=max(0,min(1,(fx(k.x,t)-.2)/.6)),Y=max(0,min(1,(fy(k.y,t)-.24)/.5));
  pin=k.pi<.27&&k.pi<k.pm&&k.far>.98?pin+1:0;if(!down&&pin==1&&!right){return o}                 /* 한 장면만 스친 건 클릭이 아니다 */
  if(!down&&!right&&pin>1){down=true;held=t;frozen=[X,Y];o.push({ev:'down',x:X,y:Y});mode='click';return o}
  if(down){if(k.pi>.42){down=false;o.push({ev:'up'});mode='move';frozen=null;return o}
   if(frozen){if(hypot(X-frozen[0],Y-frozen[1])<.045){if(t-held>1){held=t;o.push({ev:'hold'})}return o}frozen=null}  /* 조금 흔들린 건 끌기가 아니다 */
   mode='drag';o.push({ev:'move',x:X,y:Y});return o}
  pin2=k.pm<.25&&k.pi>.4&&k.farm>.98?pin2+1:0;if(!right&&pin2==1)return o;if(!right&&pin2>1){right=true;mode='right';o.push({ev:'right',x:X,y:Y});return o}if(right){if(k.pm>.42)right=false;return o}
  if(k.n==0){mode='rest';scy=null;return o}                              /* 주먹: 쉬기 */
  if(k.f[0]&&k.f[1]&&!k.f[2]&&!k.f[3]&&k.pi>.6){                         /* 브이: 위아래로 굴리기 */
   mode='scroll';if(scy===null)scy=k.y;const d=k.y-scy;if(abs(d)>.022){const n=Math.trunc(d/.022);scy+=n*.022;o.push({ev:'wheel',n})}return o}
  scy=null;if(k.n<1)return o;mode='move';o.push({ev:'move',x:X,y:Y});return o},
  drop(){const r=down?[{ev:'up'}]:[];down=right=false;mode='';wake=grip=pin=pin2=0;at=null;return r}}}
const NAME={'':'손을 보여 주세요',move:'움직이는 중',click:'누름',drag:'끄는 중',right:'오른쪽 클릭',scroll:'굴리는 중',rest:'쉬는 중',idle:'손바닥을 펴서 들어 보세요',ready:'잡는 중',orb:'두 손으로 잡음'};
const B=brain();let on=false,st,V,net,seen=0,busy=false,q=[],box,cx,say,lines,start0=0,err='';
const load=()=>window.Hands?Promise.resolve():new Promise((ok,no)=>{const s=document.createElement('script');s.src='/hand/hands.js';s.onload=ok;s.onerror=()=>no(Error('files'));document.head.append(s)});
function send(l){for(const e of l){if(e.ev=='move'&&q.length&&q[q.length-1].ev=='move')q.pop();q.push(e)}if(!busy)pump()}
async function pump(){busy=true;while(q.length){const l=q.splice(0,6);try{await window.api('hand',{l})}catch{}}busy=false}
const BONE=[[0,1],[1,2],[2,3],[3,4],[0,5],[5,6],[6,7],[7,8],[5,9],[9,10],[10,11],[11,12],[9,13],[13,14],[14,15],[15,16],[13,17],[17,18],[18,19],[19,20],[0,17]];
function sketch(hs){const w=cx.canvas.width,h=cx.canvas.height;cx.clearRect(0,0,w,h);cx.lineWidth=2.4;for(const p of hs){cx.strokeStyle='#9adfff';cx.beginPath();for(const[a,b]of BONE){cx.moveTo(p[a].x*w,p[a].y*h);cx.lineTo(p[b].x*w,p[b].y*h)}cx.stroke();for(const i of[4,8,12,16,20]){cx.fillStyle=i==4||i==8?'#ffc468':'#fdf6ea';cx.beginPath();cx.arc(p[i].x*w,p[i].y*h,i==4||i==8?5:3,0,7);cx.fill()}}}
let last=[];
async function open(ui){if(on)return'이미 켜져 있어요';({box,cx,say}=ui);err='';
 try{st=await navigator.mediaDevices.getUserMedia({video:{width:640,height:480,frameRate:30,facingMode:'user'}})}catch(e){throw Error(e.name=='NotAllowedError'?'카메라를 허용해 주셔야 손을 볼 수 있어요':'카메라를 켜지 못했어요. 다른 앱이 쓰고 있는지 봐 주세요')}
 V=ui.video;V.srcObject=st;await V.play();on=true;box.hidden=false;say('손 인식을 준비하는 중');
 try{await load();if(!net){net=new Hands({locateFile:f=>'/hand/'+f});net.setOptions({maxNumHands:2,modelComplexity:0,minDetectionConfidence:.65,minTrackingConfidence:.6,selfieMode:false});
   net.onResults(r=>{last=(r.multiHandLandmarks||[]).map(p=>p.map(v=>({x:1-v.x,y:v.y})))})}await net.initialize()}catch(e){console.error(e);close();throw Error('손 인식을 켜지 못했어요')}
 seen=start0=performance.now()/1000;run();return'손으로 조작할 수 있어요. 손바닥을 펴서 들어 보세요'}
async function run(){let m0='';while(on){const t0=performance.now();if(V.readyState>1){try{await net.send({image:V})}catch(e){console.error(e);err='손 인식이 멈췄어요';close();break}if(!on)break;const t=performance.now()/1000;if(last.length)seen=t;send(B.step(last,t));sketch(last);const m=NAME[B.mode];if(m!=m0)say(m0=m);Hand.ms=performance.now()-t0;
   if(t-seen>120){close();window.handOff?.('한동안 손이 안 보여서 카메라를 껐어요');break}}
  await new Promise(r=>setTimeout(r,max(4,33-(performance.now()-t0))))}}
function close(){if(!on&&!st)return;on=false;send(B.drop());st?.getTracks().forEach(t=>t.stop());st=null;if(V)V.srcObject=null;if(box)box.hidden=true;B.S.zoom=1;B.S.turn=0}
return{open,close,brain,shape,S:B.S,ms:0,get on(){return on},get mode(){return B.mode},get last(){return last}}})();
