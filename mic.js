/* 마이크 소리를 16kHz로 줄여 0.08초씩 보낸다 */
registerProcessor('mic',class extends AudioWorkletProcessor{constructor(){super();this.r=sampleRate/16000;this.p=0;this.s=0;this.n=0;this.b=new Int16Array(1280);this.i=0}
process(inp){const c=inp[0][0];if(c)for(const v of c){this.s+=v;this.n++;this.p++;if(this.p>=this.r){this.p-=this.r;const x=Math.max(-1,Math.min(1,this.s/this.n));this.s=this.n=0;this.b[this.i++]=x*32767;if(this.i==1280){const o=this.b;this.port.postMessage(o.buffer,[o.buffer]);this.b=new Int16Array(1280);this.i=0}}}return true}});
