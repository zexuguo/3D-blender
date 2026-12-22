#version 300 es
precision highp float; precision highp int; precision highp sampler2D;
// Trazador de rayos: la escena son funciones de distancia (cm); la luz rebota de verdad.
uniform sampler2D pantalla; uniform vec2 res; uniform int muestra; uniform float luces, brillo; uniform int rebotes; uniform float giro;
//OBJ  (1 portátil abierto · 2 móvil apoyado en la taza · 3 engranajes)
out vec4 sal;
uint semilla;
float rnd(){ semilla=semilla*747796405u+2891336453u; uint w=((semilla>>((semilla>>28u)+4u))^semilla)*277803737u; return float((w>>22u)^w)/4294967296.; }
const float PI=3.14159265;
mat2 rot(float a){ float c=cos(a),s=sin(a); return mat2(c,-s,s,c); }
float h31(vec3 p){ p=fract(p*.1031); p+=dot(p,p.zyx+31.32); return fract((p.x+p.y)*p.z); }
float ruido(vec3 p){ vec3 i=floor(p),f=fract(p); f=f*f*(3.-2.*f);
 return mix(mix(mix(h31(i),h31(i+vec3(1,0,0)),f.x),mix(h31(i+vec3(0,1,0)),h31(i+vec3(1,1,0)),f.x),f.y),mix(mix(h31(i+vec3(0,0,1)),h31(i+vec3(1,0,1)),f.x),mix(h31(i+vec3(0,1,1)),h31(i+1.),f.x),f.y),f.z); }
float fbm(vec3 p){ float a=.5,s=0.; for(int i=0;i<5;i++){ s+=a*ruido(p); p=p*2.03+7.1; a*=.5; } return s; }
float caja(vec3 p,vec3 b,float r){ vec3 q=abs(p)-b+r; return length(max(q,0.))+min(max(q.x,max(q.y,q.z)),0.)-r; }
float caja2(vec2 p,vec2 b,float r){ vec2 q=abs(p)-b+r; return length(max(q,0.))+min(max(q.x,q.y),0.)-r; }
float capsula(vec3 p,vec3 a,vec3 b,float r){ vec3 q=p-a,d=b-a; return length(q-d*clamp(dot(q,d)/dot(d,d),0.,1.))-r; }
float smin(float a,float b,float k){ float h=max(k-abs(a-b),0.)/k; return min(a,b)-h*h*k*.25; }
// --- la pantalla: marco propio, frente = +z, inclinada y girada
#if OBJ==1
const float INC=.36, GIRO=-.17; const vec3 BASE=vec3(1.2,1.15,-9.6), OFF=vec3(0.,10.3,0.), PC=vec3(0.,.12,.27); const vec2 PAN=vec2(14.95,9.34);
#else
const float INC=.33, GIRO=-.36; const vec3 BASE=vec3(0.), OFF=vec3(0.,7.45,-.42), PC=vec3(0.,0.,.42); const vec2 PAN=vec2(3.36,7.27);
#endif
vec3 aLocal(vec3 p){ p-=BASE; p.xz=rot(GIRO)*p.xz; p.yz=rot(INC)*p.yz; return p-OFF; }
vec3 aMundo(vec3 p){ p+=OFF; p.yz=rot(-INC)*p.yz; p.xz=rot(-GIRO)*p.xz; return p+BASE; }
vec3 dirMundo(vec3 d){ d.yz=rot(-INC)*d.yz; d.xz=rot(-GIRO)*d.xz; return d; }
float losa(vec3 p,vec3 b,float r,float c){ vec2 w=vec2(caja2(p.xy,b.xy,r),abs(p.z)-b.z)+c; return min(max(w.x,w.y),0.)+length(max(w,0.))-c; }
// --- engranajes con las mismas proporciones que el addon: módulo, paso y perfil del diente
const float MOD=.5;
float engranaje(vec3 p,float z,float an,float ns,float buje){
  float R=MOD*z*.5,ra=R+MOD,rf=R-1.25*MOD,g=.55; float ro=length(p.xz); if(ro>ra+.8||abs(p.y)>g+1.2) return max(ro-ra,abs(p.y)-g-.4);
  float a=atan(p.z,p.x)-an,pa=2.*PI/z; float al=abs(mod(a+pa*.5,pa)-pa*.5)/pa; float hw=ro<R?mix(.30,.235,clamp((ro-rf)/(R-rf),0.,1.)):mix(.235,.15,clamp((ro-R)/MOD,0.,1.));
  float di=max((al-hw)*pa*ro*.88,ro-ra); float aro=min(ro-rf,di); float ri=rf-.95; vec2 w=vec2(max(aro,ri-ro),abs(p.y)-g)+.05; float d=min(max(w.x,w.y),0.)+length(max(w,0.))-.05;
  float ps=2.*PI/ns; float as=mod(a+ps*.5,ps)-ps*.5; vec2 e=ro*vec2(cos(as),sin(as)); float ra2=max(max(abs(e.y)-mix(.62,.40,clamp(ro/ri,0.,1.)),ro-ri-.2),-e.x); d=smin(d,max(ra2,abs(p.y)-.27)-.03,.22);
  vec2 b=vec2(ro-buje,abs(p.y)-.85)+.08; d=smin(d,min(max(b.x,b.y),0.)+length(max(b,0.))-.08,.16); return max(d,.5-ro); }
float hexa(vec2 p,float r){ p=abs(p); return max(p.x*.866+p.y*.5,p.y)-r; }
#if OBJ==1
const vec3 TZ=vec3(-22.,0.,-21.);
#else
const vec3 TZ=vec3(-1.62,0.,-7.72);
#endif
float taza(vec3 p){ p-=TZ; float r=length(p.xz); vec2 q=vec2(r-3.95,abs(p.y-4.7)-4.7);
  float f=length(max(q+.35,0.))+min(max(q.x+.35,q.y+.35),0.)-.35; float d=max(f,-max(r-3.6,.7-p.y)); d=max(d,-(4.7-p.y)*0.-1e3);
  vec3 h=p; h.xz=rot(-.35)*h.xz; h-=vec3(-4.3,4.9,0.); float t=length(vec2(length(h.xy*vec2(1.15,1.))-2.4,h.z*.8))-.42; t=max(t,3.75-r); return smin(d,t,.35); }
vec2 mapa(vec3 p){
  vec2 r=vec2(p.y,0.); 
  #define U(d,m) { float _d=d; if(_d<r.x) r=vec2(_d,m); }
  U(38.+p.z,8.)
#if OBJ<3
  U(taza(p),4.) U(max(length(p.xz-TZ.xz)-3.65,abs(p.y-7.6)-.1),5.)
#endif
#if OBJ==1
  vec3 l=aLocal(p); if(caja(l,vec3(15.8,10.6,.6),.1)<1.){ U(losa(l,vec3(15.55,10.1,.24),.75,.08),6.) U(losa(l-vec3(0.,0.,.2),vec3(15.4,9.95,.07),.62,.02),2.) } else U(caja(l,vec3(15.8,10.6,.6),.1),6.)
  vec3 q=p-BASE; q.xz=rot(GIRO)*q.xz; q-=vec3(0.,-.6,11.15); float bb=caja(q,vec3(15.8,.8,11.3),.1);
  if(bb<1.){ float b=losa(q.xzy,vec3(15.55,11.,.45),.75,.1); b=max(b,-caja(q-vec3(0.,.45,-4.1),vec3(13.75,.10,5.25),.09)); b=max(b,-caja(q-vec3(0.,.45,6.),vec3(5.7,.03,3.9),.02)); U(b,6.) U(caja(q-vec3(0.,.33,6.),vec3(5.66,.095,3.86),.02),9.)
   vec3 t=q-vec3(0.,.42,-4.1); float f=clamp(floor(t.z/2.05+.5),-2.,2.); t.z-=f*2.05; if(f==2.&&abs(t.x)<5.88) U(caja(t,vec3(5.62,.09,.87),.07),10.) else { t.x-=1.96*(clamp(floor(t.x/1.96),-7.,6.)+.5); U(caja(t,vec3(.85,.09,.87),.07),10.) }
   U(length(vec2(q.y-.52,q.z+11.05))-.33+step(12.6,abs(q.x))*.4,6.) } else U(bb,6.)
#elif OBJ==2
  vec3 l=aLocal(p); if(caja(l,vec3(4.,8.,1.),.1)<1.){ U(losa(l,vec3(3.62,7.53,.4),1.02,.12),11.) U(losa(l-vec3(0.,0.,.34),vec3(3.5,7.41,.08),.92,.03),2.) } else U(caja(l,vec3(4.,8.,1.),.1),11.)
  vec3 o=p-vec3(15.5,.85,-13.); o.xz=rot(.32)*o.xz; if(length(o)<26.){ U(caja(o-vec3(0,-.33,0),vec3(15.,.42,10.6),.3),6.) U(caja(o-vec3(0,.46,0),vec3(15.,.3,10.6),.28),6.) }
#else
  // placa de hierro, tren de tres engranajes y una tubería con bridas y tornillos
  U(caja(p-vec3(0.,.35,0.),vec3(19.2,.35,9.6),.12),12.)
  { vec3 t=p; t.xz=abs(t.xz)-vec2(18.2,8.6); U(max(hexa(t.xz,.5),abs(p.y-.85)-.2)-.03,13.) }
  vec2 c1=vec2(-9.3,.4),c2=c1+12.*vec2(cos(.30),sin(.30)),c3=c2+10.*vec2(cos(-.42),sin(-.42)); float y=2.0;
  float a1=giro,a2=-a1*2.+.30*3.+PI+PI/16.,a3=-a2*16./24.-.42*(1.+16./24.)+PI+PI/24.;
  U(engranaje(p-vec3(c1.x,y,c1.y),32.,a1,8.,1.5)*.86,14.) U(engranaje(p-vec3(c2.x,y,c2.y),16.,a2,4.,1.15)*.86,15.) U(engranaje(p-vec3(c3.x,y,c3.y),24.,a3,6.,1.35)*.86,16.)
  for(int i=0;i<3;i++){ vec2 c=i==0?c1:i==1?c2:c3; vec2 e=p.xz-c; float an=i==0?a1:i==1?a2:a3; U(max(length(e)-.47,abs(p.y-1.8)-1.6)-.02,13.) U(max(length(e)-.95,abs(p.y-.85)-.25)-.03,13.) e=rot(an)*e; U(max(hexa(e,.68),abs(p.y-3.08)-.2)-.03,13.) }
  { vec3 t=p-vec3(0.,2.1,-13.2); float ra=length(t.yz); U(ra-1.25,17.) float x=mod(t.x+5.5,11.)-5.5; U(max(ra-2.05,abs(x)-.42)-.03,17.) float k=PI/4.; float an=mod(atan(t.z,t.y)+k*.5,k)-k*.5; vec2 e=ra*vec2(cos(an),sin(an))-vec2(1.68,0.); U(max(hexa(e,.19),abs(x)-.66)-.015,13.) }
#endif
  return r;
}
vec3 normal(vec3 p){ vec2 e=vec2(.0009,-.0009); return normalize(e.xyy*mapa(p+e.xyy).x+e.yyx*mapa(p+e.yyx).x+e.yxy*mapa(p+e.yxy).x+e.xxx*mapa(p+e.xxx).x); }
float marcha(vec3 o,vec3 d,float tm,out float m){ float t=.004; for(int i=0;i<190;i++){ vec2 h=mapa(o+d*t); if(h.x<.0006+t*.00004){ m=h.y; return t; } t+=h.x*.95; if(t>tm) break; } m=-1.; return -1.; }
bool libre(vec3 o,vec3 d,float tm){ float t=.01; for(int i=0;i<90;i++){ float h=mapa(o+d*t).x; if(h<.0008) return false; t+=h; if(t>tm-.02) return true; } return true; }
// --- luces: una ventana grande a la izquierda y una lámpara cálida detrás a la derecha
struct Luz{ vec3 c,u,v,e; };
Luz luz(int i){ if(i==0) return Luz(vec3(-32.,27.,19.),vec3(7.,0.,-12.),vec3(3.,12.,1.6),vec3(8.2,9.,10.6)); return Luz(vec3(30.,30.,-16.),vec3(3.2,0.,3.2),vec3(-2.2,2.6,2.2),vec3(62.,38.,20.)); }
vec3 veLuz(vec3 o,vec3 d,float tm){ vec3 s=vec3(0); for(int i=0;i<2;i++){ Luz L=luz(i); vec3 n=normalize(cross(L.u,L.v)); float k=dot(d,n); if(abs(k)<1e-4) continue; float t=dot(L.c-o,n)/k; if(t<0.||(tm>0.&&t>tm)) continue; vec3 q=o+d*t-L.c; vec2 a=vec2(dot(q,L.u)/dot(L.u,L.u),dot(q,L.v)/dot(L.v,L.v)); if(max(abs(a.x),abs(a.y))<1.){ float cruz=i==0?smoothstep(.02,.05,abs(a.x))*smoothstep(.02,.05,abs(a.y)):1.; s+=L.e*cruz; } } return s*luces; }
vec3 cielo(vec3 d){ return luces*mix(vec3(.022,.023,.026),vec3(.085,.092,.11),smoothstep(-.2,1.,d.y))*(1.+.8*max(d.z,0.)); }
vec3 emite(vec2 q){ vec2 t=q/PAN*.5+.5; if(min(t.x,t.y)<0.||max(t.x,t.y)>1.) return vec3(0); vec3 c=textureLod(pantalla,vec2(t.x,1.-t.y),0.).rgb; return (pow(c,vec3(2.2))+.0015)*brillo; }
vec3 coseno(vec3 n){ float a=rnd()*2.*PI,z=rnd()*2.-1.; vec3 s=vec3(sqrt(1.-z*z)*vec2(cos(a),sin(a)),z); return normalize(n+s*.9999); }
vec3 ggx(vec3 n,float r){ float a=r*r,u=rnd(),f=2.*PI*rnd(); float c=sqrt((1.-u)/(1.+(a*a-1.)*u)),s=sqrt(1.-c*c); vec3 t=normalize(abs(n.y)<.9?cross(n,vec3(0,1,0)):cross(n,vec3(1,0,0))); return normalize((t*cos(f)+cross(n,t)*sin(f))*s+n*c); }
void main(){
  semilla=uint(gl_FragCoord.x)*1973u+uint(gl_FragCoord.y)*9277u+uint(muestra)*26699u+1u; rnd(); rnd();
  vec2 j=vec2(rnd(),rnd()); vec2 uv=(gl_FragCoord.xy+j-.5*res)/res.y;
  
#if OBJ==1
  const float F0=2.32,AP=.5; vec3 cam=vec3(9.5,22.5,63.), mira=vec3(-.7,8.1,-4.5), FO=vec3(0.,-2.,.3);
#elif OBJ==2
  const float F0=2.02,AP=.42; vec3 cam=vec3(9.5,13.4,35.), mira=vec3(2.3,6.3,-1.6), FO=PC;
#else
  const float F0=1.86,AP=.34; vec3 cam=vec3(4.,29.,37.), mira=vec3(-.2,.6,-1.9), FO=vec3(0);
#endif
  vec3 w=normalize(mira-cam),u=normalize(cross(w,vec3(0,1,0))),v=cross(u,w);
  float foco=dot((OBJ==3?vec3(-3.,2.4,1.5):aMundo(FO))-cam,w); float a=2.*PI*rnd(),rr=sqrt(rnd())*AP; vec2 le=rr*vec2(cos(a),sin(a));
  vec3 d=normalize(uv.x*u+uv.y*v+F0*w); vec3 pf=cam+d*foco/dot(d,w); vec3 o=cam+u*le.x+v*le.y; d=normalize(pf-o);
  vec3 col=vec3(0),th=vec3(1); bool esp=true; float tope=9.;
  for(int b=0;b<rebotes;b++){
    float m; float t=marcha(o,d,110.,m);
    if(esp) { vec3 e=veLuz(o,d,t); if(b>0) col+=min(th*e,vec3(tope)); }
    if(t<0.){ col+=th*cielo(d); break; }
    vec3 p=o+d*t,n=normal(p); vec3 al=vec3(.5); float ru=.5,f0=.04,met=0.; vec3 l=aLocal(p); int id=int(m+.5);
    if(id==0){ // mesa de roble oscuro: veta estirada y tablas
      vec3 q=p; q.xz=rot(.1)*q.xz; float tabla=floor((q.z+3.)/11.); float z=fract((q.z+3.)/11.); q.x+=tabla*37.; float ve=fbm(vec3(q.x*.09,tabla*3.,q.z*1.5+1.4*fbm(q*vec3(.05,1.,.32)+tabla))); float fi=fbm(vec3(q.x*.7,3.,q.z*26.)); float an=.5+.5*sin(ve*34.);
      al=mix(vec3(.040,.030,.024),vec3(.124,.098,.077),clamp(an*.55+fi*.6-.12,0.,1.)); float jn=smoothstep(.0,.006,min(z,1.-z)); al*=mix(.25,1.,jn); ru=mix(.62,.36,fi)+.07*(ve-.5);
      n=normalize(n+vec3((fbm(vec3(q.x*.8,1.,q.z*24.))-.5)*.05,0.,(fbm(vec3(q.x*.8,9.,q.z*24.))-.5)*.16)); }
    else if(id==2){ // cristal de la pantalla
      float F=.04+.96*pow(1.-max(dot(-d,n),0.),5.); 
      F*=.4; if(rnd()<F){ float hu=fbm(vec3(l.xy*1.3,2.)); o=p+n*.004; tope=b==0?6.:.25; d=reflect(d,normalize(n+(ggx(n,.05+.1*smoothstep(.5,.75,hu))-n)*.5)); esp=true; continue; }
      if(b==0||esp) col+=th*emite(l.xy-PC.xy); al=vec3(.006); ru=.3; f0=0.; }
    else if(id==3){ al=vec3(.012,.02,.017); ru=.5; }
    else if(id==4){ al=vec3(.23,.225,.215)*(.86+.28*fbm(p*3.))*mix(1.,.25,smoothstep(.66,.7,ruido(p*16.))); ru=.22+.14*fbm(p*2.); f0=.05; n=normalize(n+(fbm(p*1.6)-.5)*.03+(fbm(p*28.)-.5)*.02); if(p.y>9.15) { al=vec3(.13,.10,.08); } }
    else if(id==5){ al=vec3(.012,.006,.003); ru=.06; }
    else if(id==6){ al=vec3(.52,.525,.54); ru=OBJ==1?.5:.40; met=1.; n=normalize(n+(fbm(p*60.)-.5)*.03); }
    else if(id==7){ al=vec3(.02); ru=.42; n=normalize(n+(fbm(p*22.)-.5)*.05); }
    else if(id==8){ al=vec3(.055,.058,.066)*(.9+.2*fbm(p*.6)); ru=.9; }
    else if(id==9){ al=vec3(.36,.365,.38); ru=.34; met=1.; }
    else if(id==10){ al=vec3(.018,.018,.02); ru=.5; }
    else if(id==11){ al=vec3(.2,.2,.21); ru=.3; met=1.; }
    else if(id==12){ float o=fbm(p*vec3(.5,1.,.5)),f=fbm(p*5.); al=mix(vec3(.04,.041,.044),vec3(.085,.085,.088),f*o*1.6); ru=.42+.25*o; met=1.; n=normalize(n+(vec3(ruido(p*9.),0.,ruido(p*9.+40.))-.5)*.05); }
    else if(id==13){ al=vec3(.40,.39,.375)*(.8+.4*fbm(p*3.)); ru=.28; met=1.; }
    else if(id>=14){ float o=smoothstep(.42,.72,fbm(p*.9+float(id)*7.)); float f=fbm(p*7.); vec3 c=id==14?vec3(.80,.56,.24):id==15?vec3(.50,.49,.47):id==16?vec3(.76,.40,.24):vec3(.62,.33,.20); al=mix(c,c*vec3(.42,.38,.36),o*.8)*(.86+.28*f); ru=.23+.24*o+.10*f; met=1.; n=normalize(n+(vec3(ruido(p*14.),ruido(p*14.+9.),ruido(p*14.+31.))-.5)*.035); }
    if(dot(n,d)>0.) n=normalize(n-1.02*dot(n,d)*d);
    float F=met>.5?1.:f0+(1.-f0)*pow(1.-max(dot(-d,n),0.),5.)*(1.-ru*.7); float ps=met>.5?1.:clamp(F,.06,.95);
    o=p+n*.004;
#if OBJ==3
    if(met>.5){ // en el metal la luz se busca a propósito: sin esto, cada reflejo acierta por azar y sale grano
      float nv=max(dot(-d,n),.02),a2=ru*ru*ru*ru;
      for(int i=0;i<2;i++){ Luz L=luz(i); vec2 s=vec2(rnd(),rnd())*2.-1.; if(i==0&&min(abs(s.x),abs(s.y))<.035) continue; vec3 q=L.c+L.u*s.x+L.v*s.y-o; float r2=dot(q,q); vec3 dl=q/sqrt(r2); vec3 cr=cross(L.u,L.v); float ar=4.*length(cr),c1=dot(n,dl),c2=abs(dot(normalize(cr),dl)); if(c1<=0.) continue;
        vec3 h=normalize(dl-d); float nh=dot(n,h),k=nh*nh*(a2-1.)+1.,D=a2/(PI*k*k),G=2.*c1/(c1+sqrt(a2+(1.-a2)*c1*c1)); float w=D*G/(4.*nv)*c2*ar/r2; if(w>1e-4&&libre(o,dl,sqrt(r2))) col+=min(th*al*1.6*L.e*luces*w,vec3(b==0?9.:1.2)); }
      vec3 r=reflect(d,ggx(n,ru)); if(dot(r,n)<=0.) break; th*=al*1.6; d=r; esp=false; if(b>1){ float k=min(max(th.x,max(th.y,th.z)),1.); if(rnd()>k) break; th/=k; } continue; }
#endif
    if(rnd()<ps){ vec3 h=ggx(n,ru); vec3 r=reflect(d,h); if(dot(r,n)<=0.) break; th*=(met>.5?al*1.6:vec3(1))*F/ps; d=r; esp=true; tope=b==0?(ru<.3?6.:.9):.25; }
    else { th*=al*(1.-F)/(1.-ps);
      if(luces>0.) for(int i=0;i<2;i++){ Luz L=luz(i); vec2 s=vec2(rnd(),rnd())*2.-1.; if(i==0&&min(abs(s.x),abs(s.y))<.035) continue; vec3 q=L.c+L.u*s.x+L.v*s.y-o; float r2=dot(q,q); vec3 dl=q/sqrt(r2); vec3 cr=cross(L.u,L.v); float ar=4.*length(cr); float c1=dot(n,dl),c2=abs(dot(normalize(cr),dl)); if(c1>0.&&libre(o,dl,sqrt(r2))) col+=th*L.e*luces*c1*c2*ar/(PI*r2); }
      if(brillo>0.){ vec2 s=(vec2(rnd(),rnd())*2.-1.)*PAN; vec3 q=aMundo(PC+vec3(s,.03))-o; float r2=dot(q,q); vec3 dl=q/sqrt(r2); float c1=dot(n,dl),c2=dot(dirMundo(vec3(0,0,1)),-dl); if(c1>0.&&c2>0.&&libre(o,dl,sqrt(r2))) col+=min(th*emite(s)*c1*c2*4.*PAN.x*PAN.y/(PI*r2),vec3(4.)); }
      d=coseno(n); esp=false; }
    if(b>1){ float k=max(th.x,max(th.y,th.z)); if(rnd()>k) break; th/=k; }
  }
  if(any(isnan(col))||any(isinf(col))) col=vec3(0);
  sal=vec4(min(col,vec3(30.)),1);
}
