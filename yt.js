/* 노바가 연 유튜브 창 안에서 도는 부분: 보이는 영상 세기, 번호표 붙이기, 재생 조절 */
(()=>{if(window.__nova)return 1;const N=window.__nova={},D=document,Q=s=>D.querySelector(s);
const BOX='ytd-rich-item-renderer,ytd-video-renderer,ytd-compact-video-renderer,ytd-grid-video-renderer,ytd-playlist-video-renderer,ytd-playlist-panel-video-renderer,ytd-reel-item-renderer,ytm-shorts-lockup-view-model,yt-lockup-view-model';
const clean=t=>(t||'').replace(/\s+/g,' ').trim();
const idOf=h=>{try{const u=new URL(h,location.href);if(!/(^|\.)youtube\.com$/.test(u.hostname))return'';const m=u.pathname.match(/^\/shorts\/([\w-]{11})/);return m?m[1]:u.pathname=='/watch'?(u.searchParams.get('v')||'').slice(0,11):''}catch{return''}};
const nameOf=(a,b)=>{const t=b&&(b.querySelector('#video-title')||b.querySelector('h3'));return clean(t&&(t.textContent||t.getAttribute('title')))||clean(a.getAttribute('title')||a.getAttribute('aria-label'))||'영상'};
N.top=()=>{const m=Q('#masthead-container,ytd-masthead');const r=m&&m.getBoundingClientRect();return r&&r.height<200&&r.bottom>0?r.bottom:0};
/* 화면에 보이는 영상을 위에서 아래, 왼쪽에서 오른쪽 차례로 */
N.list=()=>{const seen=new Map,top=N.top();if(D.fullscreenElement)return[];
 for(const a of D.querySelectorAll('a[href*="/watch?"],a[href*="/shorts/"]')){const id=idOf(a.href);if(id.length!=11||seen.has(id)||a.closest('#movie_player,ytd-ad-slot-renderer,ytd-miniplayer'))continue;
  const r=a.getBoundingClientRect(),q=r.width/(r.height||1);if(r.width<80||r.height<50||q<.4||q>2.6)continue;if(!a.querySelector('img,yt-image,yt-thumbnail-view-model,yt-img-shadow'))continue;
  const x=r.left+r.width/2,y=r.top+r.height/2;if(x<0||x>innerWidth||y<top||y>innerHeight)continue;if(a.checkVisibility&&!a.checkVisibility({visibilityProperty:true}))continue;
  const hit=D.elementFromPoint(x,y),b=a.closest(BOX);if(hit&&hit!=a&&!a.contains(hit)&&!hit.contains(a)&&!(b&&b.contains(hit))&&!hit.closest('#video-preview,ytd-video-preview'))continue;
  seen.set(id,{id,title:nameOf(a,b).slice(0,120),short:a.href.includes('/shorts/'),l:r.left,t:r.top,w:r.width,h:r.height,a})}
 const v=[...seen.values()].sort((p,q)=>p.t-q.t);let row=0,t0=null,h0=0;for(const k of v){if(t0===null||k.t-t0>h0*.5){row++;t0=k.t;h0=k.h}k.row=row}
 v.sort((p,q)=>p.row-q.row||p.l-q.l);v.forEach((k,i)=>k.n=i+1);return v};
N.see=()=>N.list().map(({a,l,t,w,h,...k})=>({...k,x:l+w/2,y:Math.max(t+h/2,N.top()+4)}));
/* 번호표 */
let box;N.paint=()=>{if(!D.body)return;if(!box||!box.isConnected){box=D.createElement('div');box.id='nova-marks';box.setAttribute('aria-hidden','true');box.style.cssText='position:fixed;inset:0;pointer-events:none;z-index:2000;overflow:hidden';D.body.append(box)}
 const v=N.list();while(box.children.length>v.length)box.lastChild.remove();v.forEach((k,i)=>{let e=box.children[i];if(!e){e=D.createElement('div');e.style.cssText='position:absolute;left:0;top:0;min-width:22px;height:34px;padding:0 6px;border-radius:17px;display:grid;place-items:center;font:700 19px/1 "Malgun Gothic",sans-serif;color:#071524;background:linear-gradient(135deg,#ffe2a6,#ffc468);box-shadow:0 0 0 2px #071524,0 0 14px #9adfff';box.append(e)}
  if(e.textContent!=k.n)e.textContent=k.n;e.style.transform=`translate(${Math.round(k.l+8)}px,${Math.round(k.t+8)}px)`})};
let due=0;const soon=()=>{if(!due){due=1;requestAnimationFrame(()=>{due=0;N.paint()})}};addEventListener('scroll',soon,{passive:true,capture:true});addEventListener('resize',soon);setInterval(()=>{if(!D.hidden)N.paint()},600);
/* 재생 */
const vid=()=>location.pathname.startsWith('/shorts')?[...D.querySelectorAll('video')].find(v=>{const r=v.getBoundingClientRect();return r.height>100&&r.top>-r.height/2&&r.top<innerHeight/2}):Q('#movie_player video,video');
N.now=()=>{const v=vid(),on=/^\/(watch|shorts)/.test(location.pathname);return{url:location.href,id:idOf(location.href),on,play:!!(on&&v&&!v.paused&&v.readyState>1),t:v?v.currentTime:0,ad:!!Q('.ad-showing'),ready:D.readyState!='loading',title:clean(D.title.replace(/^\(\d+\) /,'').replace(/ ?-? ?YouTube$/,'')).slice(0,120)}};
const press=s=>{const b=Q(s);if(!b||!b.getClientRects().length)return false;b.click();return true};
const spot=e=>{const r=e.getBoundingClientRect();return{x:r.left+r.width/2,y:r.top+r.height/2}};
N.skip=()=>{const b=[...D.querySelectorAll('.ytp-skip-ad-button,.ytp-ad-skip-button-modern,.ytp-ad-skip-button'),...[...D.querySelectorAll('#movie_player button')].filter(b=>/^(광고 ?)?건너뛰기$|^Skip( ads?)?$/i.test(clean(b.innerText)))].find(b=>b.getClientRects().length);return b?spot(b):Q('.ad-showing')?'wait':'none'};
N.play=k=>{const v=vid(),sh=location.pathname.startsWith('/shorts');if(k=='next'&&sh)return press('#navigation-button-down button')||(scrollBy(0,innerHeight),true);if(k=='prev'){history.back();return true}if(k=='next')return press('.ytp-next-button');
 if(!v||!N.now().on)return false;if(k=='pause')v.pause();else if(k=='resume')v.play().catch(()=>{});else if(k=='restart'){if(Q('.ad-showing'))return'ad';v.currentTime=0;v.play().catch(()=>{})}else if(k=='captions')return press('.ytp-subtitles-button');
 else if(k=='full')return !!D.fullscreenElement||press('.ytp-fullscreen-button');else if(k=='small'){if(D.fullscreenElement)D.exitFullscreen()}
 else if(Q('.ad-showing'))return'ad';else if(/^[+-]\d+$/.test(k))v.currentTime=Math.max(0,Math.min((v.duration||1e9)-1,v.currentTime+ +k));else if(/^[\d.]+x$/.test(k))v.playbackRate=Math.min(2,Math.max(.25,parseFloat(k)));else return false;return true};
N.duck=on=>{const v=vid();if(!v)return;if(on){if(N.vol==null){N.vol=v.volume;v.volume=Math.min(v.volume,.12)}}else if(N.vol!=null){v.volume=N.vol;N.vol=null}};
N.move=k=>{const s=innerHeight*.75,go=y=>scrollTo({top:y,behavior:'instant'}),y0=scrollY;k=='down'?go(y0+s):k=='up'?go(y0-s):k=='top'?go(0):go(D.documentElement.scrollHeight);N.paint();return scrollY!=y0};
/* 글자로 찾기: 메뉴나 단추 */
N.find=t=>{const n=s=>clean(s).toLowerCase().replace(/\s/g,''),w=n(t);if(!w)return null;let best=null;for(const e of D.querySelectorAll('a,button,[role=button],[role=tab],[role=link],tp-yt-paper-item,yt-chip-cloud-chip-renderer')){const r=e.getBoundingClientRect();if(r.width<8||r.height<8||r.bottom<0||r.top>innerHeight||r.right<0||r.left>innerWidth)continue;
 const l=n(e.innerText)||n(e.getAttribute('aria-label'))||n(e.title);if(!l||l.length>w.length+14||!l.includes(w))continue;if(!best||l.length<best.len)best={len:l.length,label:clean(e.innerText||e.getAttribute('aria-label')||e.title).slice(0,40),x:r.left+Math.min(r.width/2,200),y:r.top+r.height/2}}return best};
N.paint();return 1})()
