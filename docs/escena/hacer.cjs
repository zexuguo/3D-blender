// node hacer.cjs <objeto 1-3> <ancho> <alto> <muestras> <pantalla.png|-> <salida.png> [brillo]      una imagen
// node hacer.cjs 3 <ancho> <alto> <muestras> giro <carpeta> [fotogramas]                             engranajes en bucle
const {chromium}=require('/usr/lib/node_modules/@playwright/cli/node_modules/playwright-core');const fs=require('fs');
const [O,W,H,N]=process.argv.slice(2,6).map(Number),A=process.argv[6],S=process.argv[7],X=Number(process.argv[8]||0);
const src=fs.readFileSync(__dirname+'/escena.glsl','utf8').replace('//OBJ','#define OBJ '+O+' //'),t0=Date.now(),png=f=>'data:image/png;base64,'+fs.readFileSync(f).toString('base64');
(async()=>{const b=await chromium.launch({executablePath:'/usr/bin/chromium',args:['--use-angle=gl','--ignore-gpu-blocklist','--enable-gpu']});const p=await b.newPage();p.on('console',m=>console.log(m.text()));p.on('pageerror',e=>console.log('ERR',e.message));
await p.evaluate(([W,H,src])=>{const c=document.createElement('canvas');c.width=W;c.height=H;const g=window.g=c.getContext('webgl2',{preserveDrawingBuffer:true,powerPreference:'high-performance'});g.getExtension('EXT_color_buffer_float');g.getExtension('EXT_float_blend');
 const V='#version 300 es\nvoid main(){vec2 p=vec2((gl_VertexID<<1)&2,gl_VertexID&2);gl_Position=vec4(p*2.-1.,0,1);}';
 const F2=`#version 300 es
 precision highp float;uniform sampler2D a,b;uniform float na,nb;out vec4 o;
 vec3 aces(vec3 x){x*=mat3(.59719,.35458,.04823,.076,.90834,.01566,.0284,.13383,.83777);x=(x*(x+.0245786)-.000090537)/(x*(.983729*x+.432951)+.238081);return clamp(x*mat3(1.60475,-.53108,-.07367,-.10208,1.10813,-.00605,-.00327,-.07276,1.07602),0.,1.);}
 void main(){ivec2 q=ivec2(gl_FragCoord.xy);vec3 c=texelFetch(a,q,0).rgb/na+(nb>0.?texelFetch(b,q,0).rgb/nb:vec3(0));vec2 v=gl_FragCoord.xy/vec2(textureSize(a,0))-.5;c*=1.-.55*dot(v,v);c=aces(c*7.);c=mix(c*12.92,1.055*pow(c,vec3(1./2.4))-.055,step(.0031308,c));
 float r=fract(sin(dot(gl_FragCoord.xy,vec2(12.9898,78.233)))*43758.5453);o=vec4(c+(r-.5)/255.,1);}`;
 const pr=(f)=>{const P=g.createProgram();for(const[t,s]of[[g.VERTEX_SHADER,V],[g.FRAGMENT_SHADER,f]]){const h=g.createShader(t);g.shaderSource(h,s);g.compileShader(h);if(!g.getShaderParameter(h,g.COMPILE_STATUS))throw Error(g.getShaderInfoLog(h));g.attachShader(P,h)}g.linkProgram(P);if(!g.getProgramParameter(P,g.LINK_STATUS))throw Error('link '+g.getProgramInfoLog(P));return P};
 const P=pr(src),Q=pr(F2);g.bindVertexArray(g.createVertexArray());
 const bf=()=>{const t=g.createTexture();g.bindTexture(g.TEXTURE_2D,t);g.texStorage2D(g.TEXTURE_2D,1,g.RGBA32F,W,H);g.texParameteri(g.TEXTURE_2D,g.TEXTURE_MIN_FILTER,g.NEAREST);g.texParameteri(g.TEXTURE_2D,g.TEXTURE_MAG_FILTER,g.NEAREST);const f=g.createFramebuffer();g.bindFramebuffer(g.FRAMEBUFFER,f);g.framebufferTexture2D(g.FRAMEBUFFER,g.COLOR_ATTACHMENT0,g.TEXTURE_2D,t,0);return{t,f,n:0}};
 window.B=[bf(),bf()];const pt=g.createTexture();const u=(p,n)=>g.getUniformLocation(p,n);
 window.pantalla=async d=>{const i=new Image();i.src=d;await i.decode();g.activeTexture(g.TEXTURE2);g.bindTexture(g.TEXTURE_2D,pt);g.texImage2D(g.TEXTURE_2D,0,g.RGBA8,g.RGBA,g.UNSIGNED_BYTE,i);g.texParameteri(g.TEXTURE_2D,g.TEXTURE_MIN_FILTER,g.LINEAR);g.texParameteri(g.TEXTURE_2D,g.TEXTURE_MAG_FILTER,g.LINEAR);g.texParameteri(g.TEXTURE_2D,g.TEXTURE_WRAP_S,g.CLAMP_TO_EDGE);g.texParameteri(g.TEXTURE_2D,g.TEXTURE_WRAP_T,g.CLAMP_TO_EDGE)};
 window.limpia=k=>{g.bindFramebuffer(g.FRAMEBUFFER,B[k].f);g.clearColor(0,0,0,0);g.clear(g.COLOR_BUFFER_BIT);B[k].n=0};
 window.suma=async(k,n,luces,brillo,reb)=>{g.useProgram(P);g.uniform1i(u(P,'pantalla'),2);g.uniform2f(u(P,'res'),W,H);g.uniform1f(u(P,'luces'),luces);g.uniform1f(u(P,'brillo'),brillo);g.uniform1i(u(P,'rebotes'),reb);g.uniform1f(u(P,'giro'),window.giro||0);g.viewport(0,0,W,H);
  const px=new Uint8Array(4);for(let i=0;i<n;i++){g.bindFramebuffer(g.FRAMEBUFFER,B[k].f);g.enable(g.BLEND);g.blendFunc(g.ONE,g.ONE);g.enable(g.SCISSOR_TEST);g.uniform1i(u(P,'muestra'),B[k].n+k*100000);const Z=6;for(let z=0;z<Z;z++){g.scissor(0,Math.floor(H*z/Z),W,Math.ceil(H/Z)+0);const y0=Math.floor(H*z/Z),y1=Math.floor(H*(z+1)/Z);g.scissor(0,y0,W,y1-y0);g.drawArrays(g.TRIANGLES,0,3);g.flush()}B[k].n++;g.disable(g.SCISSOR_TEST);if(i%4==3||i==n-1){const f=new Float32Array(4);g.readPixels(0,0,1,1,g.RGBA,g.FLOAT,f);await new Promise(r=>setTimeout(r))}}};
 window.saca=()=>{g.bindFramebuffer(g.FRAMEBUFFER,null);g.disable(g.BLEND);g.useProgram(Q);g.activeTexture(g.TEXTURE0);g.bindTexture(g.TEXTURE_2D,B[0].t);g.activeTexture(g.TEXTURE1);g.bindTexture(g.TEXTURE_2D,B[1].t);g.uniform1i(u(Q,'a'),0);g.uniform1i(u(Q,'b'),1);g.uniform1f(u(Q,'na'),B[0].n);g.uniform1f(u(Q,'nb'),B[1].n);g.drawArrays(g.TRIANGLES,0,3);return c.toDataURL('image/png').split(',')[1]};
},[W,H,src]);
const guarda=async f=>fs.writeFileSync(f,Buffer.from(await p.evaluate(()=>saca()),'base64'));
if(A=='giro'){const T=X||48;for(let i=0;i<T;i++){await p.evaluate(([n,a])=>{window.giro=a;limpia(0);limpia(1);return suma(0,n,1,0,4)},[N,i/T*Math.PI/4]);await guarda(`${S}/${String(i).padStart(3,'0')}.png`)}}
else{if(A!='-')await p.evaluate(d=>pantalla(d),png(A));await p.evaluate(([n,b])=>{limpia(0);limpia(1);return suma(0,n,1,b,5)},[N,A=='-'?0:X||.13]);await guarda(S)}
console.log('listo',(Date.now()-t0)/1e3,'s');await b.close()})().catch(e=>{console.log(String(e).slice(0,1500));process.exit(1)})
