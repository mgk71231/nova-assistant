/* 구체와 궤도: 전부 그래픽카드(WebGL)로 그린다 */
window.Orb=(()=>{
const {sin,cos,sqrt,min,max,PI}=Math,T=PI*2;
const VS=`attribute vec4 p;attribute vec4 q;uniform vec2 uR;uniform vec2 uC;uniform float uS,uT,uP,uE,uB,uK,uD;uniform vec4 uM;uniform float uA;varying vec4 vC;
vec3 h(vec3 x){return fract(sin(vec3(dot(x,vec3(127.1,311.7,74.7)),dot(x,vec3(269.5,183.3,246.1)),dot(x,vec3(113.5,271.9,124.6))))*43758.5453)*2.-1.;}
float n(vec3 x){vec3 i=floor(x),f=fract(x),u=f*f*(3.-2.*f);
return mix(mix(mix(dot(h(i),f),dot(h(i+vec3(1,0,0)),f-vec3(1,0,0)),u.x),mix(dot(h(i+vec3(0,1,0)),f-vec3(0,1,0)),dot(h(i+vec3(1,1,0)),f-vec3(1,1,0)),u.x),u.y),
mix(mix(dot(h(i+vec3(0,0,1)),f-vec3(0,0,1)),dot(h(i+vec3(1,0,1)),f-vec3(1,0,1)),u.x),mix(dot(h(i+vec3(0,1,1)),f-vec3(0,1,1)),dot(h(i+vec3(1,1,1)),f-vec3(1,1,1)),u.x),u.y),u.z);}
mat2 r(float a){float c=cos(a),s=sin(a);return mat2(c,-s,s,c);}
void main(){vec3 v;float a=1.,z=1.;vec3 ice=vec3(.45,.8,1.),gold=mix(vec3(1.,.68,.27),vec3(1.,.25,.18),uM.w),c=ice;
if(p.w<.5){vec3 b=p.xyz;float d=n(b*2.1+uT*.55);float f=n(b*5.+uT*1.3);v=b*(1.+d*(.1+uE*.55)+f*uE*.28);
 v.xz=r(uP*(.3+uM.x*(1.-b.y*b.y)*1.6))*v.xz;vec3 s=normalize(q.xyz)*(3.+q.w*5.);float k=clamp(uB*1.9-q.w*.9,0.,1.);k=k*k*(3.-2.*k);v=mix(s,v,k);
 c=mix(ice,vec3(.95,.99,1.),clamp(d*2.2+f+.1,0.,1.));c=mix(c,gold,clamp(-d*2.4-.15,0.,.75)*(.35+uE));a=.5+q.w*.5;z=.75+q.w*.6;}
else if(p.w<1.5){float an=p.x*6.2831853;float hd=uP*q.w+p.z*2.4;float dr=sign(q.w);float g=fract(dr*(hd-an)/6.2831853);float L=.05+uK*.05;float tail=exp(-g/L);
 v=vec3(cos(an),0.,sin(an))*q.x;v.y+=p.y*.012;v.yz=r(q.y)*v.yz;v.xz=r(p.z+uP*.05)*v.xz;c=mix(gold,vec3(1.,.95,.82),tail);a=(.34+tail*1.2)*smoothstep(.45,1.,uB);z=1.05+tail*2.3;if(g<.0035){a=1.7;z=7.5;}}
else if(p.w<2.5){vec3 b=p.xyz;float d=n(b*3.+uT*.9);v=b*(.17+.2*q.w+d*.16+uE*.16);v.xz=r(-uP*.9)*v.xz;c=mix(gold,vec3(1.,.93,.75),.5-q.w*.4);a=.75*uB;z=1.1;}
else{v=p.xyz;v.xz=r(uP*.02)*v.xz;c=mix(ice,gold,step(.8,q.w));a=.3+.3*sin(uT*(1.+q.w*2.)+q.x*40.);z=.5+q.w*.8;}
if(p.w<2.5){v.yz=r(-.36)*v.yz;v.xy=r(.1+uA)*v.xy;}
float w=4.6/(4.6-v.z);float f=clamp(.62+v.z*.42,.16,1.25);if(p.w>2.5){w=1.;f=1.;}
vec2 s=(uC+v.xy*uS*w)/uR*2.;gl_Position=vec4(s,0.,1.);gl_PointSize=max(1.,z*uS*.0125*w*(p.w>2.5?.8:1.))*uD;vC=vec4(c,a*f);}`;
const FS=`precision mediump float;varying vec4 vC;void main(){float d=length(gl_PointCoord-.5)*2.;float a=smoothstep(1.,.0,d);a=a*a*vC.a;gl_FragColor=vec4(vC.rgb*a,a);}`;
const BV=`attribute vec2 p;void main(){gl_Position=vec4(p,0.,1.);}`;
const BF=`precision highp float;uniform vec2 uR,uC;uniform float uS,uT,uP,uE,uB,uK;uniform vec4 uM,uW;uniform float uF[32];
float h(vec2 p){return fract(sin(dot(p,vec2(12.9898,78.233)))*43758.5453);}
float n(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h(i),h(i+vec2(1,0)),f.x),mix(h(i+vec2(0,1)),h(i+vec2(1,1)),f.x),f.y);}
float ln(float r,float c,float w){return smoothstep(w,0.,abs(r-c));}
float F(float i){float v=0.;for(int k=0;k<32;k++){if(float(k)==i)v=uF[k];}return v;}
void main(){vec2 x=gl_FragCoord.xy-uR*.5-uC;float px=1.6/uS;vec2 u=x/uS;float r=length(u),a=atan(u.y,u.x);
vec3 ice=vec3(.45,.8,1.),gold=mix(vec3(1.,.66,.25),vec3(1.,.22,.15),uM.w);
vec3 c=mix(vec3(.045,.17,.27),vec3(.018,.06,.11),smoothstep(0.,2.6,r));c=mix(c,vec3(.006,.02,.045),smoothstep(1.8,5.2,r));
float f=n(u*1.1+uT*.03)*.6+n(u*2.7-uT*.05)*.4;c+=ice*pow(f,3.)*.17*exp(-r*.42);
c+=ice*.16*exp(-r*1.15)*(1.+uE)*uB;c+=gold*(.85+uE*.9)*exp(-r*(3.7-uE*1.3))*uB;c+=vec3(1.,.9,.72)*exp(-r*17.)*1.1*uB;
c+=gold*.42*exp(-abs(u.y)*62.)*exp(-abs(u.x)*(1.25-uE*.55))*uB;
float b=smoothstep(.35,1.,uB),H=0.,I=0.;
float t1=fract(a/6.2832*120.);float big=step(.9,fract(a/6.2832*12.+.05));H+=step(abs(r-1.36-big*.012),.014+big*.014)*smoothstep(.22,.1,abs(t1-.5))*.55;
float g1=fract((a+uP*.22)/6.2832*3.);I+=ln(r,1.45,px)*step(g1,.72)*.55;
float g2=fract((a-uP*.35)/6.2832*2.);H+=ln(r,1.53,px*2.6)*step(g2,.28)*.6;I+=ln(r,1.53,px)*step(.34,g2)*.22;
float g3=fract((a+uP*.12)/6.2832*8.);I+=ln(r,1.63,px*1.8)*step(g3,.12)*.7;
float lit=uM.y;float bi=a/6.2832*96.;float bf=fract(bi);float id=mod(floor(bi+.5*0.),96.);float m=abs(mod(id,64.)-32.);m=min(m,31.);float amp=F(floor(m))*lit;
I+=step(1.7,r)*step(r,1.705+amp*.42)*smoothstep(.32,.18,abs(bf-.5))*(.25+lit*.75);
c+=(gold*H+ice*I)*b*(.7+uE*.5);
for(int i=0;i<4;i++){float k=i==0?uW.x:i==1?uW.y:i==2?uW.z:uW.w;if(k>0.&&k<1.)c+=mix(gold,ice,k)*ln(r,1.+k*3.2,.05*(1.-k)+px)*(1.-k)*(1.-k)*.7;}
c+=(h(gl_FragCoord.xy+fract(uT))-.5)*.012;vec2 vg=gl_FragCoord.xy/uR-.5;c*=1.-dot(vg,vg)*.75;gl_FragColor=vec4(c,1.);}`;
function make(cv){
 const g=cv.getContext('webgl',{alpha:false,antialias:false,preserveDrawingBuffer:false,powerPreference:'high-performance'});if(!g)return null;
 const S=(t,s)=>{const o=g.createShader(t);g.shaderSource(o,s);g.compileShader(o);if(!g.getShaderParameter(o,g.COMPILE_STATUS))throw Error(g.getShaderInfoLog(o)||'shader');return o};
 const P=(v,f)=>{const o=g.createProgram();g.attachShader(o,S(g.VERTEX_SHADER,v));g.attachShader(o,S(g.FRAGMENT_SHADER,f));g.linkProgram(o);if(!g.getProgramParameter(o,g.LINK_STATUS))throw Error('link');const u={},n=g.getProgramParameter(o,g.ACTIVE_UNIFORMS);for(let i=0;i<n;i++){const w=g.getActiveUniform(o,i).name;u[w.replace('[0]','')]=g.getUniformLocation(o,w)}return{o,u}};
 let pt,bg,b1,b2,N;
 function init(){pt=P(VS,FS);bg=P(BV,BF);const d=[],R=Math.random,N1=13000;
  for(let i=0;i<N1;i++){const y=1-2*(i+.5)/N1,r=sqrt(1-y*y),a=i*2.39996323;d.push(cos(a)*r,y,sin(a)*r,0,R()-.5,R()-.5,R()-.5,R())}
  [[1.95,.32,0,1.1],[2.2,-.62,1.1,-.8],[2.5,.5,2.3,.6],[2.85,-.16,.4,-.42]].forEach(([r,t,k,v])=>{for(let i=0;i<1700;i++)d.push(i/1700,R()-.5,k,1,r,t,0,v)});
  for(let i=0;i<1500;i++){const y=R()*2-1,a=R()*T,r=sqrt(1-y*y);d.push(cos(a)*r,y,sin(a)*r,2,0,0,0,R())}
  for(let i=0;i<420;i++)d.push((R()-.5)*13,(R()-.5)*7,(R()-.5)*2,3,R(),0,0,R());
  N=d.length/8;b1=g.createBuffer();g.bindBuffer(g.ARRAY_BUFFER,b1);g.bufferData(g.ARRAY_BUFFER,new Float32Array(d),g.STATIC_DRAW);
  b2=g.createBuffer();g.bindBuffer(g.ARRAY_BUFFER,b2);g.bufferData(g.ARRAY_BUFFER,new Float32Array([-1,-1,3,-1,-1,3]),g.STATIC_DRAW)}
 init();let lost=false;cv.addEventListener('webglcontextlost',e=>{e.preventDefault();lost=true});cv.addEventListener('webglcontextrestored',()=>{init();lost=false});
 return s=>{if(lost)return;const W=cv.width,H=cv.height;g.viewport(0,0,W,H);
  const U=(u)=>{g.uniform2f(u.uR,W,H);g.uniform2f(u.uC,(s.x-.5)*W,(.5-s.y)*H);g.uniform1f(u.uS,s.size);g.uniform1f(u.uT,s.t%3600);g.uniform1f(u.uP,s.phase);g.uniform1f(u.uE,s.e);g.uniform1f(u.uB,s.boot);g.uniform1f(u.uK,s.spin);g.uniform4f(u.uM,s.swirl,s.lit,0,s.err);if(u.uA)g.uniform1f(u.uA,s.turn||0);if(u.uD)g.uniform1f(u.uD,1)};
  g.disable(g.BLEND);g.useProgram(bg.o);U(bg.u);g.uniform4fv(bg.u.uW,s.waves);g.uniform1fv(bg.u.uF,s.bars);g.bindBuffer(g.ARRAY_BUFFER,b2);let l=g.getAttribLocation(bg.o,'p');g.enableVertexAttribArray(l);g.vertexAttribPointer(l,2,g.FLOAT,false,0,0);g.drawArrays(g.TRIANGLES,0,3);g.disableVertexAttribArray(l);
  g.enable(g.BLEND);g.blendFunc(g.ONE,g.ONE);g.useProgram(pt.o);U(pt.u);g.bindBuffer(g.ARRAY_BUFFER,b1);const p=g.getAttribLocation(pt.o,'p'),q=g.getAttribLocation(pt.o,'q');g.enableVertexAttribArray(p);g.enableVertexAttribArray(q);g.vertexAttribPointer(p,4,g.FLOAT,false,32,0);g.vertexAttribPointer(q,4,g.FLOAT,false,32,16);g.drawArrays(g.POINTS,0,N);g.disableVertexAttribArray(p);g.disableVertexAttribArray(q)}}
return{make}})();
