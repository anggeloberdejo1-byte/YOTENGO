/* YOTENGO — vinilos: la pared de discos y el tocadiscos.
   Suena siempre el reproductor de la app; aquí solo se dibuja y se le dan órdenes. */
(() => {
'use strict';
const RUTA = '/vinilos/';
const DISCO = `#version 300 es
precision highp float;
out vec4 sal;
uniform vec2 uTam, uC; uniform float uR, uGiro, uPaso, uDisco, uPlato, uGrano, uAlza, uGranoB;
uniform vec3 uTinte;
uniform float uTrans;
uniform vec3 uL1, uL2, uL3, uI1, uI2, uI3; uniform vec3 uTamL;
uniform vec4 uSombra; uniform float uOro, uPua, uAmb; uniform vec3 uCam, uSel; uniform vec2 uLampara; uniform float uEstrobo;
uniform sampler2D uSurco, uEtq;
const float PI = 3.14159265, TAU = 6.2831853;
const float RE = .332, RIN = .415, ROUT = .966, RHOYO = .0239;
float h1(float n){ return fract(sin(n*127.1)*43758.5453); }
float h2(vec2 p){ vec3 q = fract(vec3(p.xyx)*.1031); q += dot(q, q.yzx+33.33); return fract((q.x+q.y)*q.z); }
float n1(float x){ float i = floor(x), f = x-i; f = f*f*(3.-2.*f); return mix(h1(i), h1(i+1.), f); }
float n2(vec2 p){ vec2 i = floor(p), f = p-i; f = f*f*(3.-2.*f);
return mix(mix(h2(i), h2(i+vec2(1,0)), f.x), mix(h2(i+vec2(0,1)), h2(i+vec2(1,1)), f.x), f.y); }
float nVuelta(float r, float vuelta, float k){ float x = fract(vuelta)*k, i = floor(x), f = x-i; f = f*f*(3.-2.*f);
float y = floor(r), g = r-y; g = g*g*(3.-2.*g); float j = mod(i+1., k);
return mix(mix(h2(vec2(i,y)), h2(vec2(j,y)), f), mix(h2(vec2(i,y+1.)), h2(vec2(j,y+1.)), f), g); }
float fbm(vec2 p){ float s=0., a=.5; for(int i=0;i<5;i++){ s+=a*n2(p); p=p*2.03+17.1; a*=.5; } return s; }
float gauss(float x, float s){ return exp(-x*x/(2.*s*s))/(s*2.5066283); }
struct Luz { vec3 p, i; float t; };
float surcado(vec3 P, vec3 V, vec3 T, vec3 E, Luz L, float st, float desv, float sr, out float cae){
vec3 l = L.p - P; float d2 = dot(l,l); l /= sqrt(d2); vec3 h = normalize(l+V);
float ht = dot(h,T) + desv, ph = atan(dot(h,E), h.z);
float s = sqrt(st*st + L.t*L.t*.25);
float F = .045 + .955*pow(1.-max(dot(l,h),0.), 5.);
cae = max(l.z, 0.)*40./d2;
return gauss(ht, s)*gauss(ph, sr)*F*cae;
}
float ggx(vec3 n, vec3 v, vec3 l, float a, float f0){
vec3 h = normalize(l+v); float nh = max(dot(n,h),0.), nl = max(dot(n,l),0.), nv = max(dot(n,v),.05); float a2=a*a;
float d = nh*nh*(a2-1.)+1.; float D = a2/(PI*d*d); float k = a*.5; float G = 1./((nl*(1.-k)+k)*(nv*(1.-k)+k));
return D*G*.25*(f0+(1.-f0)*pow(1.-max(dot(l,h),0.),5.))*nl;
}
vec3 tono(vec3 x){ x *= .82; return clamp((x*(2.51*x+.03))/(x*(2.43*x+.59)+.14), 0., 1.); }
vec4 espiga(vec3 v, vec3 P, vec3 V, vec2 er, float r, float px, float hoyo){
float rh = RHOYO*1.12, aH = smoothstep(rh+px, rh-px, r)*hoyo; v = mix(v, vec3(.002), aH);
float re = RHOYO*.93, aP = smoothstep(re+px, re-px, r);
if(aP>0.){ float x = r/re; vec3 n = normalize(vec3(er*x*mix(.35,1.9,smoothstep(.55,1.,x)),1.)); vec3 ve = vec3(.02);
vec3 lp[3] = vec3[3](uL1,uL2,uL3), li[3] = vec3[3](uI1,uI2,uI3);
for(int k=0;k<3;k++) ve += li[k]*ggx(n,V,normalize(lp[k]-P),.20,.85)*.55;
vec3 rf = reflect(-V,n); ve += vec3(.06,.062,.066)*(.4+.6*rf.z*rf.z); v = mix(v, ve, aP); }
return vec4(v, max(aH,aP));
}
vec3 sale(vec3 c, vec2 q){ c = pow(tono(c), vec3(1./2.2)); return clamp(c+(h2(q+fract(uGrano)*91.7)-.5)*mix(.012,.020,1.-c.g), 0., 1.); }
void main(){
vec2 q = vec2(gl_FragCoord.x, uTam.y-gl_FragCoord.y);
vec2 p = (q-uC)/uR; float r = length(p), px = 1./uR;
float ang = atan(p.x, -p.y);
vec2 er = p/max(r,1e-5), et = vec2(-er.y, er.x);
vec3 E = vec3(er,0.), T = vec3(et,0.);
vec3 P = vec3(p, 0.), V = normalize(uCam-P);
float vd = (ang-uGiro)/TAU;
float bor = uPaso/TAU;
Luz LU[3]; LU[0] = Luz(uL1,uI1,uTamL.x); LU[1] = Luz(uL2,uI2,uTamL.y); LU[2] = Luz(uL3,uI3,uTamL.z);
vec3 col = vec3(0.); vec4 pm = vec4(0.); float cae;
if(uPlato > 0.){
vec2 g = floor(q/max(1., uR*.0021)); float gr = h2(g); vec2 dn = vec2(h2(g+3.1), h2(g+51.7))-.5; float on2 = n2(p*7.)-.5;
vec3 n = normalize(vec3(dn*.075+on2*.012, 1.)); vec3 alb = vec3(.0078,.0079,.0086)*(.86+.28*gr);
vec3 PP = P+vec3(0.,0.,-.12);
for(int k=0;k<3;k++){ Luz L = LU[k]; vec3 l = L.p-PP; float d2=dot(l,l); l/=sqrt(d2);
float s = ggx(n,V,l,.40,.045)*40./d2*.55; col += L.i*(alb/PI*max(dot(n,l),0.)*40./d2 + s); }
float so = smoothstep(1.095, 1.42, r); col *= mix(.12, 1., so*so*.6+so*.4);
vec2 ds = -normalize(uL1.xy)*.055; float rs = length(p-ds); col *= mix(.25,1.,smoothstep(1.07,1.26,rs));
if(uEstrobo>0.){ float dl = length(p-uLampara); col += vec3(1.,.07,.02)*uEstrobo*(.016*exp(-dl*dl/.012)+.006*exp(-dl*dl/.05)); }
}
if(uPlato > 0. && r < 1.104+px){
float al = smoothstep(1.104+px, 1.104-px, r); vec3 m = vec3(0.);
float lin = n1(r/px*.8)*.6+n1(r/px*.23+7.)*.4;
float bis = smoothstep(1.032, 1.040, r);
vec3 n = normalize(vec3(er*mix(.0,.62,bis),1.));
float pt = 0., brp = 0.; vec2 dpt = vec2(0.);
for(int k=0;k<4;k++){ float N = k==0?216.:k==1?204.:k==2?209.:223.; float rr = k==0?1.0505:k==1?1.0655:k==2?1.0785:1.0905; float ra = k==0?.0066:k==1?.0052:k==2?.0049:.0046;
float x = fract(vd*N+.5)-.5; vec2 d = vec2(x/N*TAU*rr, r-rr); float b2 = bor*N*TAU*rr/N*.25; float dd = length(vec2(max(abs(d.x)-b2*.0,0.),d.y));
float w = smoothstep(ra+px*.9, ra-px*.9, dd); if(w>pt){ pt=w; dpt=vec2(d.x,d.y)/ra; } }
vec3 np = normalize(E*(.62+dpt.y*.55)+T*dpt.x*.55+vec3(0,0,1));
vec3 nn = normalize(mix(n,np,pt));
float base = mix(.30, .055, bis); vec3 f0c = vec3(.91,.92,.93);
for(int k=0;k<3;k++){ Luz L = LU[k]; vec3 l = L.p-P; float d2=dot(l,l); l/=sqrt(d2); vec3 h=normalize(l+V);
float c0 = 40./d2*max(l.z,0.);
float an = gauss(dot(h,T), .10+.05*lin)*gauss(atan(dot(h,E),h.z)-atan(n.x*er.x+n.y*er.y,n.z), .22);
float liso = ggx(nn,V,l,.30,.9)*40./d2;
m += L.i*(mix(an*c0*mix(.16,.05,bis), liso*.9, pt) + .012*c0*base*max(dot(nn,l),0.)); }
if(uEstrobo>0.){ vec3 lv = vec3(uLampara,.035)-P; float dl = length(lv); lv/=dl; float ca = exp(-dl*dl/.055)*uEstrobo; float di = max(dot(nn,lv),0.); m += vec3(1.,.085,.030)*ca*(pt*(.55*pow(di,1.5)+.9*pow(max(dot(nn,normalize(lv+V)),0.),18.))+(1.-pt)*.10*di+.012); }
vec3 rf = reflect(-V, nn); float cielo = .5+.5*rf.z; m += f0c*vec3(.012,.0125,.014)*cielo*(pt>.5?1.6:.7);
m *= f0c*(.86+.28*lin);
m *= smoothstep(1.001, 1.014, r)*.93+.07;
m *= mix(1., .55, smoothstep(1.095,1.104,r));
vec2 ds = -normalize(uL1.xy)*.012; m *= mix(.35,1.,smoothstep(.998,1.012,length(p-ds)));
if(uDisco < .5){
float on = r*30., rib = cos(on*TAU), pl = smoothstep(.335,.350,r)*(1.-smoothstep(.955,.970,r)); vec3 nt = normalize(vec3(er*sin(on*TAU)*.42*pl + (vec2(h2(floor(q*.5)),h2(floor(q*.5)+9.))-.5)*.10, 1.));
vec3 g = vec3(0.); for(int k=0;k<3;k++){ Luz L = LU[k]; vec3 l=L.p-P; float d2=dot(l,l); l/=sqrt(d2); g += L.i*(vec3(.0100,.0100,.0108)*(.72+.28*rib*pl)/PI*max(dot(nt,l),0.) + ggx(nt,V,l,.44,.04)*.42)*40./d2; }
g *= 1.-.45*exp(-pow((r-.342)/.006,2.))-.45*exp(-pow((r-.963)/.006,2.)); m = mix(g, m, smoothstep(.992,1.000,r));
}
col = mix(col, m, al);
}
if(uPlato > 0.) pm = vec4(sale(col, q), 1.)*uPlato;
else if(uSombra.w > 0.){
float s = 1.-smoothstep(1.-uSombra.z, 1.+uSombra.z, length(p-uSombra.xy)); s *= .60;
s = max(s, .42*exp(-max(r-1., 0.)/(.030+uSombra.z*.45)));
float s0 = 1.-smoothstep(RHOYO*.8, RHOYO*2.6, length(p-uSombra.xy*.9)); pm = vec4(0.,0.,0., mix(s0*.55*uPua, s, step(.5,uDisco))*uSombra.w);
}
float aD = smoothstep(1.+px*.75, 1.-px*.75, r)*uDisco*(uPua>.5 ? 1. : smoothstep(RHOYO*1.12-px, RHOYO*1.12+px, r));
if(aD > 0.){
vec3 v = vec3(0.);
float u = (ROUT-r)/(ROUT-RIN); bool prog = u>0. && u<1.;
float esp = .0014; vec4 s = texture(uSurco, vec2(clamp(u+(fract(vd)-.5)*esp,0.,1.), .5));
float e = prog ? .20+.80*s.r : 0., liso = prog ? s.g : 1.;
float ch = smoothstep(.0028,.0056,px);
float a1 = n1(r/px/mix(1.15,2.3,ch)), a2 = n1(r/px/mix(2.7,4.1,ch)+31.), a3 = n1(r/px/9.+77.);
float hebra = a1*.5+a2*.32+a3*.18;
float nit = clamp(1.-bor*26., 0., 1.);
float loc = nVuelta(r/px/mix(1.6,3.2,ch), vd, 90.); hebra = mix(hebra, hebra*.62+loc*.38, nit*.8);
float on = sin(TAU*vd*3.+r*23.)*.5+sin(TAU*vd*4.-r*31.+1.7)*.35+sin(TAU*vd*7.+r*11.+.6)*.25*nit;
float alabeo = (sin(TAU*vd+.8)*.6+sin(TAU*vd*2.+2.1)*.4)*.010*uAlza;
float st = mix(.026, .150, pow(e,1.25))*(.70+.60*hebra)*(1.+.12*on*e);
st = mix(st, .012+.010*hebra, liso);
float sr = mix(.50, .16, liso);
float desv = alabeo+(hebra-.5)*.035*(1.-liso);
float brillo = mix(.62+.62*hebra, .8, liso)*(1.+.12*on*(1.-liso));
float ent = smoothstep(ROUT, ROUT+.004, r), muerta = smoothstep(RIN, RIN-.004, r);
float hil = 0.;
if(r>ROUT){ float x = (r-ROUT)/.0072 + fract(vd); hil = smoothstep(.16,.0,abs(fract(x)-.5)); }
if(r<RIN && r>.352){ float x = (r-.352)/.0135 + fract(vd); hil = smoothstep(.10,.0,abs(fract(x)-.5)); }
hil *= 1.-ch; st = mix(st, .07, hil*.8); sr = mix(sr, .45, hil);
vec3 difu = mix(vec3(.0052,.0053,.0058), uTinte*.30, uTrans)*mix(1., 1.35, e*(1.-liso)); difu = mix(difu, vec3(.085,.046,.009), uOro); vec3 metal = mix(vec3(1.), vec3(1.,.70,.27)*10.5, uOro);
for(int k=0;k<3;k++){ Luz L = LU[k];
float g = surcado(P,V,T,E,L,st,desv,sr,cae)*brillo;
vec3 l = normalize(L.p-P), h = normalize(l+V); float esp2 = ggx(normalize(vec3(alabeo*.4*et,1.)),V,l,.10,.05)*40./dot(L.p-P,L.p-P)*mix(.10,1.,liso);
v += L.i*(g*.36*mix(vec3(1.),mix(vec3(1.),uTinte*2.2,.25),uTrans)*metal + esp2*.5*metal + difu/PI*cae); }
float fr = .04+.96*pow(1.-V.z,5.); v += vec3(.010,.011,.013)*uAmb*metal*fr*8.*(.5+.5*hebra)*mix(1.,.55,liso);
if(uSel.z>0.){ float en = smoothstep(uSel.x-px,uSel.x+px,r)*smoothstep(uSel.y+px,uSel.y-px,r); v += en*uSel.z*vec3(.030,.029,.027)*(.45+.9*hebra)*(1.-liso*.5); }
float pol = step(.99962, h2(floor(vec2(vd*2600., r/px*.42))))*nit; v += pol*vec3(.055,.053,.05);
float can = smoothstep(.9885,.9965,r);
vec3 nc = normalize(vec3(er*can*1.3,1.));
for(int k=0;k<3;k++){ Luz L = LU[k]; vec3 l=L.p-P; float d2=dot(l,l); l/=sqrt(d2); v += can*L.i*ggx(nc,V,l,.22,.05)*40./d2*1.6; }
v *= mix(1.,.72,smoothstep(.985,.9875,r)*(1.-smoothstep(.9885,.992,r)));
float aE = smoothstep(RE+px, RE-px, r);
if(aE > 0.){
vec3 pap = vec3(0.); int M = uPaso>.002 ? 9 : 1;
for(int k=0;k<9;k++){ if(k>=M) break; float d = M==1?0.:((float(k)+h2(q+float(k)*7.3+fract(uGrano)*31.))/9.-.5)*uPaso*.55; float g = ang-uGiro+d; vec2 w = vec2(sin(g),-cos(g))*r/RE*.5+.5; pap += texture(uEtq, w).rgb; }
pap /= float(M); pap = pow(pap, vec3(2.2));
float g = ang-uGiro; vec2 w = vec2(sin(g),-cos(g))*r;
float fib = fbm(w*uR*.42)*.6+n2(w*uR*.9)*.4; fib = mix(.5, fib, max(nit,.35));
vec3 np = normalize(vec3((fib-.5)*.10*et+(fbm(w*uR*.2+9.)-.5)*.10*er, 1.));
float an = exp(-pow((r-.107)/.0032,2.))-exp(-pow((r-.1125)/.0032,2.)); np = normalize(np+vec3(er*an*.55,0.));
float orilla = smoothstep(RE-.010, RE-.001, r); np = normalize(np+vec3(er*orilla*.35,0.));
vec3 ve = vec3(0.);
for(int k=0;k<3;k++){ Luz L = LU[k]; vec3 l=L.p-P; float d2=dot(l,l); l/=sqrt(d2); float c1=40./d2;
ve += L.i*(pap*.62/PI*max(dot(np,l),0.)*c1*(.90+.2*fib) + ggx(np,V,l,.46,.04)*c1*.35); }
ve += pap*vec3(.010,.0105,.012)*uAmb*uAmb; float caida = 1.+.42*dot(p,normalize(uL1.xy))/RE*.8; ve *= caida*(.94+.12*fib);
ve *= 1.-.35*smoothstep(RE-.006,RE,r);
v = mix(v, ve, aE);
v *= 1.-.55*(1.-smoothstep(RE, RE+.010, r))*(1.-aE);
} else v *= mix(.62,1.,smoothstep(RE+px, RE+.012, r));
if(uPua > .5) v = espiga(v, P, V, er, r, px, 1.).rgb;
pm = mix(pm, vec4(sale(v, q), 1.), aD);
} else if(uPua > 0. && uDisco < .5){ vec4 e = espiga(vec3(0.), P, V, er, r, px, 0.); pm = mix(pm, vec4(sale(e.rgb, q), 1.), e.a*uPua); }
sal = pm;
}`;
const YESO = `#version 300 es
precision highp float; out vec4 sal; uniform float uLado;
vec2 az(vec2 p){ vec3 q = fract(vec3(p.xyx)*vec3(.1031,.1030,.0973)); q += dot(q,q.yzx+33.33); return fract((q.xx+q.yz)*q.zy)*2.-1.; }
float gr(vec2 p, float k){ vec2 i = floor(p), f = p-i, u = f*f*f*(f*(f*6.-15.)+10.);
#define Z(o) dot(az(mod(i+o,k)+k*3.1), f-o)
return mix(mix(Z(vec2(0,0)),Z(vec2(1,0)),u.x),mix(Z(vec2(0,1)),Z(vec2(1,1)),u.x),u.y); }
float cap(vec2 p, float k, int n){ float s=0., a=.5; for(int i=0;i<n;i++){ s += a*gr(p*k,k); k*=2.; a*=.52; } return s; }
float alt(vec2 p){
vec2 d = vec2(cap(p,3.,3), cap(p+.37,3.,3))*.16;
float llana = cap(fract(vec2(p.x+d.x, p.y+d.y))*vec2(1.,1.), 4., 6);
float fino = cap(p, 64., 3)*.16;
float m = smoothstep(-.12,.30,llana);
return llana*.9 + m*fino*1.5 + abs(gr(p*11.+d*6.,11.))*.16;
}
void main(){
vec2 p = gl_FragCoord.xy/uLado; float e = 1.2/uLado, h = alt(p);
vec2 n = vec2(alt(p+vec2(e,0.))-h, alt(p+vec2(0.,e))-h)/e;
float man = .5+.9*cap(p+.21, 3., 5); float poro = smoothstep(.34,.46, gr(p*96.,96.));
sal = vec4(clamp(.5+n*.030, 0., 1.), clamp(man,0.,1.), poro);
}`;
const MURO = `#version 300 es
precision highp float; out vec4 sal;
uniform vec2 uTam, uOrig; uniform float uEsc, uGrano, uRel; uniform vec3 uBase, uL1, uL2, uI1, uI2, uCielo; uniform sampler2D uYeso;
float h2(vec2 p){ vec3 q = fract(vec3(p.xyx)*.1031); q += dot(q, q.yzx+33.33); return fract((q.x+q.y)*q.z); }
vec3 tono(vec3 x){ x *= .82; return clamp((x*(2.51*x+.03))/(x*(2.43*x+.59)+.14), 0., 1.); }
vec3 sale(vec3 c, vec2 q){ c = pow(tono(c), vec3(1./2.2)); return clamp(c+(h2(q+fract(uGrano)*91.7)-.5)*mix(.010,.018,1.-c.g), 0., 1.); }
void main(){
vec2 q = vec2(gl_FragCoord.x, uTam.y-gl_FragCoord.y), s = q/uEsc, w = s+uOrig;
vec4 a = texture(uYeso, w/760.), b = texture(uYeso, vec2(w.y,-w.x)/287.+.37), c = texture(uYeso, w/2310.+.11);
vec2 dn = (a.xy-.5) + (vec2(-b.y,b.x)+vec2(.5,-.5))*.42 + (c.xy-.5)*.8;
vec3 n = normalize(vec3(-dn.x, dn.y, 1./uRel)); float man = a.z*.42+b.z*.16+c.z*.42, poro = a.w*.6;
vec3 alb = uBase*(1.+(man-.5)*.34)*(1.-poro*.10), col = alb*uCielo;
vec3 l = vec3(uL1.xy-s, uL1.z); float d2 = dot(l,l); l /= sqrt(d2); col += alb*uI1*max(dot(n,l),0.)*uL1.z*uL1.z/d2;
vec3 h = normalize(l+vec3(0.,0.,1.)); col += uI1*.012*pow(max(dot(n,h),0.),14.)*uL1.z*uL1.z/d2;
l = vec3(uL2.xy-s, uL2.z); d2 = dot(l,l); l /= sqrt(d2); col += alb*uI2*max(dot(n,l),0.)*uL2.z*uL2.z/d2;
sal = vec4(sale(col, q), 1.);
}`;
const MANO = `/* El disco en la mano: guarda lo último que sonó y lo lee hacia adelante o hacia atrás, a la velocidad de la mano */
class Mano extends AudioWorkletProcessor {
  constructor() {
    super(); const n = this.n = Math.round(sampleRate * 24); this.L = new Float32Array(n); this.R = new Float32Array(n); this.w = 0; this.graba = this.act = false; this.z = null; this.pos = this.meta = this.v = this.g = 0; this.fin = 0; this.vel = 1; this.de = 0; this.f = 0; this.o = [0, 0];
    this.port.onmessage = ({ data: d }) => {
      if ('graba' in d) this.graba = d.graba; if (d.corta) this.w = 0; if (d.borra) this.z = null; if (d.trozo) this.z = d.trozo;
      if ('toma' in d) { this.fin = this.pos = this.meta = d.toma; this.vel = d.vel || 1; this.v = 0; this.act = true; this.de = 0; } if ('va' in d) this.meta = d.va; if (d.suelta) this.act = false;
    };
  }
  /* de dónde sale el instante t: 1 = el trozo de la canción, 2 = lo que acaba de sonar, 0 = no lo tengo */
  hay(k, t) {
    if (k === 1) { const z = this.z; return !!z && t >= z.ini + .01 && t < z.ini + z.d.length / 2 / z.hz - .01; }
    const at = (this.fin - t) / this.vel * sampleRate; return at > 3 && at < Math.min(this.w, this.n) - 4;
  }
  lee(k, t) {
    let a, b, i, f, o = this.o; if (k === 1) { const z = this.z, x = (t - z.ini) * z.hz; i = Math.floor(x); f = x - i; a = z.d; const h = c => { const p = a[2 * i - 2 + c] || 0, q = a[2 * i + c], r = a[2 * i + 2 + c], s = a[2 * i + 4 + c] || 0; return (q + .5 * f * (r - p + f * (2 * p - 5 * q + 4 * r - s + f * (3 * (q - r) + s - p)))) / 32768; }; o[0] = h(0); o[1] = h(1); return; }
    const x = this.w - (this.fin - t) / this.vel * sampleRate; i = Math.floor(x); f = x - i; const n = this.n, u = ((i % n) + n) % n, w = (u + 1) % n; o[0] = this.L[u] + (this.L[w] - this.L[u]) * f; o[1] = this.R[u] + (this.R[w] - this.R[u]) * f;
  }
  process(ent, sal) {
    const e = ent[0], [L, R] = sal[0], N = L.length;
    if (this.graba && !this.act && e.length) { const a = e[0], b = e[1] || a; for (let i = 0; i < a.length; i++) { const j = this.w++ % this.n; this.L[j] = a[i]; this.R[j] = b[i]; } }
    if (!this.act && this.g < 1e-4) return true;
    const W = 95, dt = 1 / sampleRate;
    for (let i = 0; i < N; i++) {
      this.v += ((this.meta - this.pos) * W * W - 2 * W * this.v) * dt; this.v = Math.max(-14, Math.min(14, this.v)); this.pos += this.v * dt;
      if (!this.de || !this.hay(this.de, this.pos)) { const k = this.hay(1, this.pos) ? 1 : this.hay(2, this.pos) ? 2 : 0; if (k !== this.de) { this.de = k; this.f = 0; } }
      const va = this.act ? Math.min(1, Math.abs(this.v) / .3) : 0; this.g += (va - this.g) * .004; if (this.f < 1) this.f = Math.min(1, this.f + dt / .005);
      if (this.de) { this.lee(this.de, this.pos); L[i] = this.o[0] * this.g * this.f; R[i] = this.o[1] * this.g * this.f; } else L[i] = R[i] = 0;
    }
    return true;
  }
}
registerProcessor('mano-disco', Mano);`;

/* =====================================================================
   1. Dibujo: un lienzo WebGL2 con sus programas y texturas
   ===================================================================== */
const VERT = `#version 300 es
in vec2 a; void main(){ gl_Position = vec4(a, 0., 1.); }`;
class Lienzo {
  constructor(cv, alArmar) {
    this.cv = cv; this.alArmar = alArmar; this.perdido = false; this.arma();
    // el sistema a veces quita la tarjeta gráfica (al dormir el equipo, en el celular): al volver se arma de nuevo
    cv.addEventListener('webglcontextlost', e => { e.preventDefault(); this.perdido = true; });
    cv.addEventListener('webglcontextrestored', () => { this.perdido = false; this.arma(); });
  }
  arma() {
    const g = this.g = this.cv.getContext('webgl2', { alpha: true, premultipliedAlpha: true, antialias: false, powerPreference: 'high-performance' });
    if (!g) throw new Error('sin WebGL2');
    g.bindBuffer(g.ARRAY_BUFFER, g.createBuffer()); g.bufferData(g.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), g.STATIC_DRAW); g.enableVertexAttribArray(0); g.vertexAttribPointer(0, 2, g.FLOAT, false, 0, 0);
    this.alArmar(this);
  }
  programa(frag) {
    const g = this.g, pr = g.createProgram();
    for (const [tipo, src] of [[g.VERTEX_SHADER, VERT], [g.FRAGMENT_SHADER, frag]]) { const s = g.createShader(tipo); g.shaderSource(s, src); g.compileShader(s); if (!g.getShaderParameter(s, g.COMPILE_STATUS) && !g.isContextLost()) throw new Error(g.getShaderInfoLog(s)); g.attachShader(pr, s); }
    g.bindAttribLocation(pr, 0, 'a'); g.linkProgram(pr); if (!g.getProgramParameter(pr, g.LINK_STATUS) && !g.isContextLost()) throw new Error(g.getProgramInfoLog(pr));
    const u = {}, n = g.getProgramParameter(pr, g.ACTIVE_UNIFORMS) || 0; for (let i = 0; i < n; i++) { const a = g.getActiveUniform(pr, i); u[a.name] = [g.getUniformLocation(pr, a.name), a.type]; }
    return { pr, u };
  }
  usa(p) { if (this.en !== p) { this.g.useProgram(p.pr); this.en = p; } return this; }
  pon(o) {
    const g = this.g, U = this.en.u;
    for (const k in o) { const u = U[k]; if (!u) continue; const x = o[k]; if (u[1] === g.FLOAT) g.uniform1f(u[0], x); else if (u[1] === g.FLOAT_VEC2) g.uniform2fv(u[0], x); else if (u[1] === g.FLOAT_VEC3) g.uniform3fv(u[0], x); else if (u[1] === g.FLOAT_VEC4) g.uniform4fv(u[0], x); else g.uniform1i(u[0], x); }
    return this;
  }
  textura(src, w, h, { mip = false, repite = false } = {}) {
    const g = this.g, t = g.createTexture(), W = repite ? g.REPEAT : g.CLAMP_TO_EDGE; g.activeTexture(g.TEXTURE7); g.bindTexture(g.TEXTURE_2D, t);
    if (w) g.texImage2D(g.TEXTURE_2D, 0, g.RGBA, w, h, 0, g.RGBA, g.UNSIGNED_BYTE, src); else g.texImage2D(g.TEXTURE_2D, 0, g.RGBA, g.RGBA, g.UNSIGNED_BYTE, src);
    g.texParameteri(g.TEXTURE_2D, g.TEXTURE_WRAP_S, W); g.texParameteri(g.TEXTURE_2D, g.TEXTURE_WRAP_T, W);
    if (mip) g.generateMipmap(g.TEXTURE_2D);
    g.texParameteri(g.TEXTURE_2D, g.TEXTURE_MIN_FILTER, mip ? g.LINEAR_MIPMAP_LINEAR : g.LINEAR); g.texParameteri(g.TEXTURE_2D, g.TEXTURE_MAG_FILTER, g.LINEAR); return t;
  }
  pega(un, t) { const g = this.g; g.activeTexture(g.TEXTURE0 + un); g.bindTexture(g.TEXTURE_2D, t); }
  suelta(...ts) { for (const t of ts) if (t) this.g.deleteTexture(t); }
  tri() { this.g.drawArrays(this.g.TRIANGLES, 0, 3); }
}

/* =====================================================================
   2. El disco: surcos, etiqueta y colores
   ===================================================================== */
const RIN = .415, ROUT = .966, GR = Math.PI / 180;      // la música va de .966 a .415 del radio
const F1 = '"Arial Black","Archivo Black",Arial,sans-serif', F2 = 'Arial,"Helvetica Neue",Helvetica,sans-serif';
const TONOS = [['#22365c', '#f1e8d3'], ['#e8dcc2', '#1d1a14'], ['#4b2d80', '#f3ebfa'], ['#12414f', '#e9efe9'], ['#dba935', '#1c170c'], ['#5a1d40', '#f6e4cf'], ['#c04a1f', '#1a0f08'], ['#bccabd', '#12261c']], ORDEN = [6, 1, 4, 0, 7, 2, 3, 5];
const BLANCA = ['#f1ede4', '#1b1a18'], ORO = ['#7c1420', '#f7e3b0'];
const calma = matchMedia('(prefers-reduced-motion:reduce)');
const largo = x => { const m = Math.max(1, Math.round(x / 60)), h = m / 60 | 0; return (h ? h + ' h' : '') + (h && m % 60 ? ' ' : '') + (m % 60 || !h ? (m % 60) + ' min' : ''); };
const bytes = b64 => { const s = atob(b64), o = new Uint8Array(s.length); for (let i = 0; i < s.length; i++) o[i] = s.charCodeAt(i); return o; };
const revuelto = s => { let h = 7; for (const c of String(s)) h = (h * 31 + c.charCodeAt(0)) >>> 0; return h; };

/* "SO&SO · Deep Nu House Ep. 027 (Ibiza Global Radio)" → serie y número */
const NUMERO = /\b(?:Ep|Episodio|Episode|Vol|Volumen|Volume|Cap|Capítulo|Parte|Part|N[°º])\.?\s*#?(\d{1,4})\b/i;
function numero(nombre) { const m = NUMERO.exec(nombre || ''); return m ? { n: +m[1], tx: m[1], pre: m[0], serie: nombre.slice(0, m.index).replace(/[\s·|,:–—-]+$/, '').trim() } : null; }
const claveSerie = s => s.toLowerCase().split(/[^\p{L}\p{N}&]+/u).filter(Boolean).sort().join(' ');
function tonoDe(id, nombre) { if (id === 'likes') return ORO; if (id === 'mix') return BLANCA; if (tonosMac.has(id)) return tonosMac.get(id); const m = numero(nombre); return TONOS[m && m.serie ? ORDEN[(m.n * 3) % 8] : revuelto(id) % 8]; }

/* Título corto, versión y artista, sacados del nombre del video */
const SOBRA = /[([](?:original(?: mix)?|extended mix|(?:official|video|audio|lyrics?|letra|visuali[sz]er|videoclip|clip|hd|hq|4k|full)\b[^)\]]*|[^)\]]*\b(?:oficial|official|video|lyrics?|letra|remaster(?:ed|izado)?)\b[^)\]]*)[)\]]/gi;
const llano = x => (nombreLimpio(x || '') || '').normalize('NFD').replace(/[^\p{L}\p{N}]/gu, '').toLowerCase();
/* "Canción - Artista": se nota porque el canal aparece en la segunda mitad y no en la primera */
const alReves = (i, d, canal) => { const c = llano(canal), a = llano(i); return c.length > 3 && a.length > 0 && llano(d).includes(c) && !a.includes(c) && !c.includes(a); };
/* cuánto se parecen dos nombres, de 0 a 1 (por pares de letras: "Valdez" y "Valdes" casi iguales) */
const parecido = (a, b) => { const P = x => { const s = llano(x), o = []; for (let i = 0; i < s.length - 1; i++) o.push(s.slice(i, i + 2)); return o; }, x = P(a), y = P(b), n = x.length + y.length; let k = 0; for (const q of x) { const j = y.indexOf(q); if (j >= 0) { y.splice(j, 1); k++; } } return n ? 2 * k / n : 0; };
function tema(v) {
  let x = (v.titulo || '').replace(SOBRA, ' ').replace(/\[[^\]]*\]/g, ' ').replace(/\((?:RU|CH|IT|DE|UK|US|FR|RO|ES)\)/g, ' ').split(/ [|°•] |\s\/\/\s|·|👇/)[0].replace(/\s+/g, ' ').trim();
  let a = (v.canal || '').replace(/ - Topic$/, '').replace(/VEVO$/, '').trim(), m;
  // un archivo de la Biblioteca ya trae su artista aparte: "Canción - Remix" no es "artista - canción"
  if (/^loc:/.test(v.id || '') && a && !a.toLowerCase().split(/[^\p{L}\p{N}]+/u).some(w => w.length > 2 && x.split(/ [-–—:] |: /)[0].toLowerCase().includes(w))) x = x.replace(/ [-–—] (.+)$/, ' ($1)').replace(/: /, ' · ');
  if ((m = /^(.{2,60}?) [-–—] (.+)$/.exec(x)) && !/^\d+$/.test(m[1])) { if (alReves(m[1], m[2], v.canal)) { a = m[2].split(/ [-–—] /)[0].replace(/\s+(?:featuring|feat\.?|ft\.?)\s.*$/i, '').trim(); x = m[1]; } else { a = m[1]; x = m[2]; } }
  else if (m = /^(.{2,40}?)\s*['‘"“]([^'’"”]{2,})['’"”]\s*(\(.*\))?$/.exec(x)) { a = m[1]; x = m[2] + (m[3] ? ' ' + m[3] : ''); }
  else if (m = /^(.{2,40}?): (.{2,})$/.exec(x)) { a = m[1]; x = m[2]; }
  const ver = [...x.matchAll(/\(([^)]*)\)?/g)].map(q => q[1].trim()).filter(Boolean);
  let tt = x.replace(/\s*\([^)]*\)?/g, '').replace(/\s+(?:featuring|feat\.?|ft\.?)\s.*$/i, '').replace(/^[\s"'“”·-]+|[\s"“”·-]+$/g, '').trim();
  if (!tt) { tt = x.replace(/[()]/g, '').trim() || v.titulo || '…'; ver.length = 0; }
  return { t: tt, v: ver.join(' · '), a: a.replace(/^[\s"'“”-]+|[\s"“”-]+$/g, '') };
}

/* Cada canción ocupa en el disco según lo que dura, con su franja lisa entre una y otra */
function repartir(durs) {
  const aire = Math.min(.011, .16 / durs.length), T = durs.reduce((a, b) => a + b, 0) || 1, util = 1 - aire * (durs.length - 1), out = []; let u = 0;
  for (const d of durs) { const w = util * d / T; out.push([u, u + w]); u += w + aire; } return out;
}
/* Canciones sin duración conocida: se les pone la de las demás */
function conDuracion(ds) { const hay = ds.filter(x => x > 0), m = hay.length ? hay.reduce((a, b) => a + b, 0) / hay.length : 240; return ds.map(x => x > 0 ? x : m); }
/* Qué tan fuerte va la canción de principio a fin (0 a 1), a partir de sus tres bandas */
function energia(w) {
  const n = w.length / 3, t = new Float32Array(n); for (let i = 0; i < n; i++) t[i] = w[i] * 1.15 + w[n + i] * .9 + w[2 * n + i] * .8;
  const o = [...t].sort((a, b) => a - b), lo = o[n * .03 | 0] * .85, hi = o[n * .965 | 0] || 1; for (let i = 0; i < n; i++) t[i] = Math.min(1, Math.max(0, (t[i] - lo) / (hi - lo || 1))); return t;
}
function surcos(cs, z, N) {
  const px = new Uint8Array(N * 4); let k = 0;
  for (let i = 0; i < N; i++) {
    const u = (i + .5) / N; while (k < z.length - 1 && u > z[k][1]) k++; const dentro = u >= z[k][0] && u <= z[k][1]; let e = 0;
    if (dentro) { const f = (u - z[k][0]) / (z[k][1] - z[k][0]), c = cs[k].e; if (c) { const x = f * (c.length - 1), j = x | 0; e = c[j] + ((c[j + 1] ?? c[j]) - c[j]) * (x - j); } else e = .50 + .12 * Math.sin(f * 37 + k) + .08 * Math.sin(f * 113 + k * 2); }
    px[i * 4] = Math.max(0, Math.min(1, e)) * 255; px[i * 4 + 1] = dentro ? 0 : 255; px[i * 4 + 3] = 255;
  } return px;
}

const cuantosTemas = n => n === 1 ? t('vnTema1') : t('vnTemas', n);
/* Etiqueta impresa. d: {nombre, num, temas:[[título, seg]], total, tono, lado, sub} */
function etiqueta(d, T) {
  const c = document.createElement('canvas'); c.width = c.height = T; const g = c.getContext('2d', { willReadFrequently: true }), m = T / 2, [fo, ti] = d.tono;
  g.fillStyle = fo; g.fillRect(0, 0, T, T); g.fillStyle = ti; g.textAlign = 'center'; g.textBaseline = 'alphabetic';
  if (d.num) { g.font = `${T * .272}px ${F1}`; if ('letterSpacing' in g) g.letterSpacing = -T * .012 + 'px'; g.fillText(d.num.padStart(3, '0'), m - T * .006, T * .378); }
  else {                                              // nombre: lo más grande que entre, en una, dos o tres líneas
    const p = d.nombre.replace(/ · (?=\S+$)/, ' ').split(/\s+/), W = T * .66, H = T * .27; let mejor = null; g.font = `100px ${F1}`; if ('letterSpacing' in g) g.letterSpacing = '-4px';
    const anc = s => g.measureText(s).width, parte = (n) => { let r = null; const va = (i, q, ac) => { if (q === 1) { const l = [...ac, p.slice(i).join(' ')], w = Math.max(...l.map(anc)); if (!r || w < r.w) r = { w, l }; return; } for (let j = i + 1; j <= p.length - q + 1; j++) va(j, q - 1, [...ac, p.slice(i, j).join(' ')]); }; va(0, n, []); return r; };
    for (let n = 1; n <= Math.min(3, p.length); n++) { const r = p.length > 9 ? { w: anc(d.nombre) / n * 1.15, l: [0, 1, 2].slice(0, n).map(k => p.slice(Math.floor(k * p.length / n), Math.floor((k + 1) * p.length / n)).join(' ')) } : parte(n), s = Math.min(W / r.w * 100, H / (n * .92), T * .2); if (!mejor || s > mejor.s) mejor = { s, l: r.l }; }
    g.font = `${mejor.s}px ${F1}`; if ('letterSpacing' in g) g.letterSpacing = -mejor.s * .04 + 'px'; const y = T * .265 - (mejor.l.length - 1) * mejor.s * .46 + mejor.s * .32; mejor.l.forEach((x, i) => g.fillText(x, m, y + i * mejor.s * .92, T * .74));
  }
  if ('letterSpacing' in g) g.letterSpacing = '0px';
  g.font = `${T * .027}px ${F2}`; g.textAlign = 'left'; g.fillText(d.lado || '33⅓ RPM', T * .115, T * .512); g.textAlign = 'right'; g.fillText(cuantosTemas(d.cuantos ?? d.temas.length), T * .885, T * .512); g.textAlign = 'center';
  const n = Math.min(d.temas.length, 12), paso = Math.min(.0335, .30 / Math.max(n, 1)); g.font = `${T * paso * .74}px ${F2}`;
  for (let i = 0; i < n; i++) {
    const y = T * (.635 + i * paso), anc = 2 * Math.sqrt(Math.max(0, .42 * .42 - (y / T - .5) ** 2)) * T; let [x, s] = d.temas[i]; s = s ? '  ' + dur(s) : '';
    if (x === null) { const w = anc * (.42 + (revuelto(d.nombre + i) % 40) / 100); g.globalAlpha = .75; g.fillRect(m - w / 2, y - T * paso * .42, w, T * paso * .34); g.globalAlpha = 1; continue; }   // en la pared no se alcanza a leer: solo el renglón
    while (g.measureText(x + s).width > anc && x.length > 4) x = x.slice(0, -2).trim() + '…'; g.fillText(x + s, m, y);
  }
  const vu = [...(d.nombre + (d.total ? ' · ' + largo(d.total) : '') + '   ·   ').toUpperCase()]; g.font = `${T * .0195}px ${F2}`; if ('letterSpacing' in g) g.letterSpacing = T * .0026 + 'px';
  const w1 = vu.map(x => g.measureText(x).width), lar = w1.reduce((a, b) => a + b, 0), r = T * .4655, rep = Math.max(1, Math.floor(2 * Math.PI * r / lar)), es = 2 * Math.PI * r / (lar * rep); let an = 0; g.globalAlpha = .82;
  if (es < 6) for (let k = 0; k < rep; k++) vu.forEach((ch, i) => { const w = w1[i] * es / r; an += w / 2; g.save(); g.translate(m + Math.sin(an) * r, m - Math.cos(an) * r); g.rotate(an); g.fillText(ch, 0, 0); g.restore(); an += w / 2; });
  return c;
}
const letras = () => Promise.race([Promise.all([`40px ${F1}`, `20px ${F2}`].map(f => document.fonts.load(f, 'Aáñ0'))), new Promise(r => setTimeout(r, 2500))]).catch(() => {});

/* =====================================================================
   3b. El sonido del vinilo: aguja, crujido, fin del lado, color y el disco en la mano
   ===================================================================== */
const VUELTA = 1.8, SURCO_FIN = .365;
/* Todo el ruido se fabrica aquí mismo: no hay grabaciones */
const hazRuidos = VUELTA => ({
  azar(s) { return () => { s = s + 0x6D2B79F5 | 0; let x = Math.imul(s ^ s >>> 15, 1 | s); x = x + Math.imul(x ^ x >>> 7, 61 | x) ^ x; return ((x ^ x >>> 14) >>> 0) / 4294967296; }; },
  /* diez vueltas de disco: soplido, motor, polvo, y rayitas que vuelven a pasar en cada giro */
  surco(hz) {
    const V = 10, n = Math.round(VUELTA * V * hz), z = this.azar(5055), o = [new Float32Array(n), new Float32Array(n)], db = x => Math.pow(10, x / 20);
    for (const d of o) { let a = 0, b = 0, r1 = 0, r2 = 0; const k = 1 - Math.exp(-2 * Math.PI * 5200 / hz), h = 1 - Math.exp(-2 * Math.PI * 350 / hz), g = 1 - Math.exp(-2 * Math.PI * 38 / hz); for (let i = 0; i < n; i++) { const w = z() * 2 - 1; a += (w - a) * k; b += (a - b) * h; r1 += (w - r1) * g; r2 += (r1 - r2) * g; const giro = 1 + .22 * Math.sin(2 * Math.PI * i / (VUELTA * hz)); d[i] = (a - b) * .0032 * giro + r2 * .055; } }
    const pica = (t, amp, f, dur) => { const p = z() * .7 + .15, i0 = Math.round(t * hz), m = Math.round(dur * 6 * hz), s = z() < .5 ? -1 : 1, fa = z() * 6.28; for (let i = 0; i < m; i++) { const x = i / hz, y = s * amp * Math.exp(-x / dur) * Math.sin(2 * Math.PI * f * x + fa) * Math.min(1, i / 2), j = (i0 + i) % n; o[0][j] += y * Math.sqrt(1 - p) * 1.4; o[1][j] += y * Math.sqrt(p) * 1.4; } };
    const T = VUELTA * V; for (let k = 0; k < T * 13; k++) pica(z() * T, db(-52 + 15 * z() * z()), 2500 + 6000 * z(), .00012 + .0004 * z()); for (let k = 0; k < T * .9; k++) pica(z() * T, db(-36 + 11 * z()), 700 + 2200 * z(), .0006 + .0014 * z());
    for (let k = 0; k < 6; k++) { const an = z(), de = z() * V | 0, cu = 4 + (z() * 4 | 0), am = -35 + 8 * z(), f = 900 + 1800 * z(); for (let v = 0; v < cu; v++) pica(((de + v) % V + an) * VUELTA + z() * .002, db(am - 9 * Math.abs(v / (cu - 1) * 2 - 1)), f, .0008 + .0008 * z()); }
    return o;
  },
  toque(hz, tipo) {
    const n = Math.round(hz * (tipo === 'cae' ? .6 : .3)), z = this.azar(tipo.length * 97), d = new Float32Array(n); let a = 0, b = 0;
    const bum = (t0, amp, f0, f1, dur) => { let fa = 0; for (let i = Math.round(t0 * hz); i < n; i++) { const x = i / hz - t0; fa += 2 * Math.PI * (f1 + (f0 - f1) * Math.exp(-x / .03)) / hz; d[i] += amp * Math.exp(-x / dur) * Math.sin(fa) * Math.min(1, x / .0015); } }, tic = (t0, amp, dur, k) => { a = b = 0; for (let i = Math.round(t0 * hz); i < n; i++) { const x = i / hz - t0; a += (z() * 2 - 1 - a) * k; b += (a - b) * .03; d[i] += amp * Math.exp(-x / dur) * (a - b); } };
    if (tipo === 'cae') { bum(0, .24, 120, 46, .075); tic(0, .30, .004, .55); bum(.085, .07, 100, 50, .04); tic(.085, .12, .003, .5); tic(.09, .028, .16, .35); }
    else if (tipo === 'tac') { bum(0, .085, 150, 62, .028); tic(0, .16, .0035, .3); tic(.012, .018, .07, .2); } else { tic(0, .13, .003, .5); bum(.002, .04, 90, 55, .03); }
    return [d];
  }
});
/* se hace en otro hilo, para que poner un disco no trabe la animación */
let ruidoListo = null;
const pideRuido = () => ruidoListo ||= new Promise((si, no) => {
  const u = URL.createObjectURL(new Blob([`const r=(${hazRuidos})(${VUELTA}),s=r.surco(44100),o={cae:r.toque(44100,'cae'),tac:r.toque(44100,'tac'),sube:r.toque(44100,'sube')};postMessage({s,...o},[...s,...o.cae,...o.tac,...o.sube].map(x=>x.buffer))`], { type: 'text/javascript' })), w = new Worker(u);
  const fin = () => { w.terminate(); URL.revokeObjectURL(u); }; w.onmessage = e => { fin(); si(e.data); }; w.onerror = () => { fin(); no(); };
}).catch(() => { const r = hazRuidos(VUELTA); return { s: r.surco(44100), cae: r.toque(44100, 'cae'), tac: r.toque(44100, 'tac'), sube: r.toque(44100, 'sube') }; });
class Sonido {
  constructor() { this.en = leer('dpVinilo', '1') !== '0'; this.ab = false; this.v = 0; this.aguja = false; this.t0 = 0; this.vuelta = null; this.z = null; this.pide = false; this.hastaZ = 0; }
  /* solo donde es seguro pasar la música por aquí: en el celular se callaría con la pantalla bloqueada */
  get conMusica() { return eqListo || /Chrom(e|ium)\//.test(navigator.userAgent) && !/Android|Mobile/.test(navigator.userAgent); }
  prende() {
    if (this.ctx) { if (this.ctx.state !== 'running') this.ctx.resume().catch(() => { }); return true; }
    if (navigator.userActivation && !navigator.userActivation.hasBeenActive) return false;      // sin un toque antes, el navegador no deja sonar nada
    let c; try { if (this.conMusica && iniciarEq()) { c = eqCtx; this.mus = true; } else c = new (window.AudioContext || window.webkitAudioContext)(); } catch (_) { return false; }
    this.ctx = c; c.resume?.().catch(() => { }); const G = v => { const g = c.createGain(); g.gain.value = v; return g; }, buf = ds => { const b = c.createBuffer(ds.length, ds[0].length, 44100); ds.forEach((d, i) => b.copyToChannel(d, i)); return b; };
    const ent = this.mus ? eqFiltros[0] : c.destination; this.vol = G(1); this.vol.connect(ent); this.rui = G(0); this.rui.connect(this.vol);
    pideRuido().then(r => { this.tq = { cae: buf(r.cae), tac: buf(r.tac), sube: buf(r.sube) }; const s = this.src = c.createBufferSource(); s.buffer = buf(r.s); s.loop = true; s.connect(this.rui); s.start(0, Math.random() * 17); });
    if (this.mus) { this.colorea(c, G); this.pideMano(c); }
    return true;
  }
  /* agudos más suaves, bajos más redondos y un vaivén de tono en cada vuelta */
  colorea(c, G) {
    const u = eqFiltros[eqFiltros.length - 1], q = (type, f, g, Q) => { const b = c.createBiquadFilter(); b.type = type; b.frequency.value = f; if (g != null) b.gain.value = g; if (Q) b.Q.value = Q; return b; };
    this.seco = G(1); this.humedo = G(0); u.disconnect(); u.connect(this.seco); this.seco.connect(c.destination);
    const re = c.createDelay(.05); re.delayTime.value = .004; for (const [f, d] of [[1 / VUELTA, .00034], [6.3, .0000045]]) { const o = c.createOscillator(), a = G(d); o.frequency.value = f; o.connect(a); a.connect(re.delayTime); o.start(); }
    const w = c.createWaveShaper(), n = 2049, cu = new Float32Array(n); for (let i = 0; i < n; i++) { const x = (i / (n - 1) * 2 - 1) * 2; cu[i] = Math.tanh(x * .62 + .03) / .62 - Math.tanh(.03) / .62; } w.curve = cu; w.oversample = '2x';
    [u, re, q('highpass', 24, null, .7), q('lowshelf', 110, 1.8), q('highshelf', 7500, -3.2), q('lowpass', 15500, null, .6), G(.5), w, this.humedo, c.destination].reduce((a, b) => (a.connect(b), b));
  }
  async pideMano(c) {
    if (!c.audioWorklet) return; const u = URL.createObjectURL(new Blob([MANO], { type: 'text/javascript' }));
    try { await c.audioWorklet.addModule(u); const m = new AudioWorkletNode(c, 'mano-disco', { numberOfInputs: 1, numberOfOutputs: 1, outputChannelCount: [2] }); eqPrevio.connect(m); m.connect(eqFiltros[0]); this.mano = m.port; } catch (_) { return; } finally { URL.revokeObjectURL(u); }
    const g = () => this.mano.postMessage({ graba: this.ab && !M().paused }); for (const x of [P(), A()]) { for (const k of ['playing', 'pause', 'waiting', 'ended']) x.addEventListener(k, g); for (const k of ['seeking', 'emptied']) x.addEventListener(k, () => { if (x === M()) this.mano.postMessage({ corta: 1 }); }); } this.grabar = g; g();
  }
  abre() { this.ab = true; this.v = 0; this.aguja = false; this.vuelta = null; this.pone(); clearInterval(this.re); this.re = setInterval(() => { if (document.hidden) this.fondo(); }, 700); }
  cierra() { this.ab = false; clearInterval(this.re); this.aguja = false; this.pone(); this.calla(); this.mano?.postMessage({ graba: false, corta: 1, borra: 1, suelta: 1 }); this.z = null; }
  pone() { const si = this.en && this.ab; if (si && !this.prende() || !this.ctx) return; const n = this.ctx.currentTime; if (this.mus) { this.seco.gain.setTargetAtTime(si ? 0 : 1, n, .04); this.humedo.gain.setTargetAtTime(si ? 1 : 0, n, .04); this.grabar?.(); } if (!si) this.calla(); }
  cambia() { this.en = !this.en; guardar('dpVinilo', this.en ? '1' : '0'); this.pone(); }
  calla() { if (this.ctx) this.rui.gain.setTargetAtTime(0, this.ctx.currentTime, .03); }
  /* con la ventana tapada no hay cuadros: si la música paró, el crujido también */
  fondo() { if (this.ctx && (M().paused || !enModal)) this.calla(); }
  toca(k, g = 1) { if (!this.ctx || !this.tq || !this.en || !this.ab) return; const c = this.ctx, s = c.createBufferSource(), a = c.createGain(); s.buffer = this.tq[k]; s.playbackRate.value = .94 + Math.random() * .12; a.gain.value = g * (.85 + Math.random() * .3); s.connect(a); a.connect(this.vol); s.start(); }
  /* en cada cuadro: qué tan rápido gira el disco y si la aguja lo está tocando */
  cuadro(dt, T, volando, fin) {
    if (!this.ab || !this.en) return; if (!this.ctx && !this.prende()) return; const c = this.ctx, n = c.currentTime, el = M(), vol = el.muted ? 0 : el.volume; if (c.state !== 'running') c.resume().catch(() => { });
    const d = this.g0 == null ? 0 : Math.abs(T.giro - this.g0); this.g0 = T.giro; if (dt > 0 && !volando) this.v += (Math.min(6, d / OMEGA / dt) - this.v) * Math.min(1, dt * 22);
    if (vol !== this.vo) { this.vo = vol; this.vol.gain.setTargetAtTime(vol, n, .02); }
    const ag = !volando && T.toca && !T.brazoMano && radioDeTeta(T.teta) < .992; if (ag !== this.aguja) { this.aguja = ag; this.t0 = performance.now(); if (!volando) this.toca(ag ? 'cae' : 'sube'); }
    this.rui.gain.setTargetAtTime(ag ? 1.6 * Math.min(1.5, Math.pow(this.v, 1.3)) : 0, n, ag ? .05 : .015); this.src?.playbackRate.setTargetAtTime(Math.max(.03, Math.min(4, this.v)), n, .03);
    const vu = Math.floor(T.giro / (2 * Math.PI)); if (fin && ag && this.vuelta != null && vu !== this.vuelta) this.toca('tac'); this.vuelta = fin && ag ? vu : null;
  }
  /* la aguja ya bajó y se oyó un momento el surco solo */
  get listo() { return !this.en || !this.ctx || this.ctx.state !== 'running' || this.aguja && performance.now() - this.t0 > 850; }
  /* ---- el disco en la mano ---- */
  async acerca(c, seg) {                                 // trae el pedazo de canción alrededor de la aguja
    if (!this.mano || !this.en || this.pide || performance.now() < this.hastaZ || enModal?.id !== c.id) return; const z = this.z; if (z && z.id === c.id && seg > z.ini + (z.ini ? 5 : -1) && seg < z.fin - (z.fin >= c.d - 1 ? 0 : 9)) return;
    const u = new URL((sep() ? A() : M()).currentSrc || 'x:', location.href); if (u.origin !== location.origin || !/^\/api\/(flujo|archivo|offline)\//.test(u.pathname)) return;
    this.pide = true; const ini = Math.max(0, Math.round(seg - 14)); try { const r = await fetch('/api/trozo?' + new URLSearchParams({ de: u.pathname + u.search, desde: ini, largo: 40 })); if (!r.ok) throw 0; const d = new Int16Array(await r.arrayBuffer()), hz = +r.headers.get('X-Hz') || 44100; if (d.length < hz) throw 0; if (this.ab && enModal?.id === c.id) { this.z = { id: c.id, ini, fin: ini + d.length / 2 / hz }; this.mano.postMessage({ trozo: { ini, hz, d } }, [d.buffer]); } this.hastaZ = performance.now() + 1200; } catch (_) { this.hastaZ = performance.now() + 15000; } finally { this.pide = false; }
  }
  toma(c, seg, vel) { this.cm = null; if (!this.mano || !this.en) return; if (enModal?.id !== c.id) return; this.cm = c; if (this.z && this.z.id !== c.id) { this.z = null; this.mano.postMessage({ borra: 1 }); } this.mano.postMessage({ graba: false, toma: seg, vel }); this.acerca(c, seg); }
  va(c, seg) { if (this.cm && c === this.cm) { this.mano.postMessage({ va: seg }); this.acerca(c, seg); } }
  suelta() { if (this.cm) this.mano.postMessage({ suelta: 1 }); this.cm = null; }
}

/* =====================================================================
   3. El tocadiscos: medidas y movimiento
   Medidas reales: disco de 150,5 mm de radio, pivote a 215 mm y brazo de 230 mm
   ===================================================================== */
const PIV = [1.328, -.531], LBR = 230 / 150.5, DPIV = Math.hypot(...PIV), OMEGA = 100 / 3 / 60 * 2 * Math.PI, DESCANSO = 9;
const radioDe = u => ROUT - u * (ROUT - RIN), uDe = r => (ROUT - r) / (ROUT - RIN);
/* ángulo del brazo (grados, como lo entiende CSS) para que la aguja caiga en el radio r */
function tetaDe(r) {
  const a = Math.atan2(PIV[1], PIV[0]) + Math.acos(Math.min(1, Math.max(-1, (DPIV * DPIV + r * r - LBR * LBR) / (2 * DPIV * r)))), x = r * Math.cos(a) - PIV[0], y = r * Math.sin(a) - PIV[1];
  return Math.atan2(-x, y) / GR;
}
function radioDeTeta(q) { const x = PIV[0] - LBR * Math.sin(q * GR), y = PIV[1] + LBR * Math.cos(q * GR); return Math.hypot(x, y); }
/* dónde va cada cosa según la ventana. El pivote del brazo siempre queda fuera de la pantalla */
function medidas(W, H) {
  if (W >= 760 && W / H > 1.12) {
    const col = Math.max(300, Math.min(470, W * .3)), R = Math.min(.6 * H, (W - col) / 2.066), cx = Math.max(W - .962 * R, W - 1.285 * R);
    return { ancho: true, bajo: H < 640, R, cx, cy: .42 * H, col: cx - 1.104 * R - 26 };
  }
  const pie = Math.max(264, Math.min(312, .365 * H)), abajo = H - pie, R = Math.min(.8 * W, abajo / 1.724), cx = Math.max(.36 * W, W - 1.285 * R);
  return { ancho: false, bajo: false, R, cx, cy: abajo - 1.104 * R, abajo, pie };
}
/* motor y brazo: arranca y frena como uno de verdad, y el brazo se levanta para viajar */
class Mecanica {
  constructor() { this.giro = .5; this.vel = 0; this.motor = false; this.obj = 1; this.teta = DESCANSO; this.vt = 0; this.alto = 1; this.mano = this.brazoMano = false; }
  get toca() { return this.alto < .04; }
  paso(dt, meta, arriba) {
    const obj = this.motor ? this.obj : 0;
    if (!this.mano) { const k = this.motor ? 1 / .7 : 1 / .85; if (this.vel > 1.02 || this.vel < 0) this.vel += (obj - this.vel) * Math.min(1, dt * 5); else this.vel += Math.sign(obj - this.vel) * Math.min(Math.abs(obj - this.vel), k * dt * Math.max(1, obj)); this.giro += OMEGA * this.vel * dt; }
    if (this.brazoMano) { this.alto = Math.min(1, this.alto + dt / .12); return; }
    const dif = meta - this.teta, lejos = Math.abs(dif) > (this.alto > .04 ? .06 : .3), ah = lejos || arriba ? 1 : 0;
    this.alto += Math.sign(ah - this.alto) * Math.min(Math.abs(ah - this.alto), dt / (ah ? .15 : .22));
    if (lejos && this.alto > .5) { const w = 8.4; for (let k = 0; k < 2; k++) { this.vt += ((meta - this.teta) * w * w - 2 * w * this.vt) * dt / 2; this.teta += this.vt * dt / 2; } if (Math.abs(meta - this.teta) < .06) { this.teta = meta; this.vt = 0; } }
    else if (!lejos) { this.teta += dif * Math.min(1, dt * 12); this.vt = 0; }
  }
}

/* =====================================================================
   4. Qué disco es: sale de la cola de reproducción
   ===================================================================== */
const POR_DISCO = 26, POR_LADO = 16;                    // lo mismo que en server.py: más de 26 canciones van por lados
const ondas = new Map();                                // id -> {e: fuerza, o3: las tres bandas}
const porLado = n => { const l = n <= POR_DISCO ? 1 : Math.ceil(n / POR_LADO); return [l, Math.ceil(n / l)]; };
function tramo() {
  const q = cola.items, i = cola.i, v = q[i]; if (!v) return null;
  const au = !!v.auto; let a = i, b = i, pl = v.pl || null;
  const cabe = x => { if (!!x.auto !== au || x.pl && pl && x.pl !== pl) return false; pl = pl || x.pl || null; return true; };
  while (a > 0 && cabe(q[a - 1])) a--; while (b < q.length - 1 && cabe(q[b + 1])) b++;
  const inf = pl && cola.pls && cola.pls[pl], n = inf ? inf.t : b - a + 1, [lados, por] = au ? [1, 12] : porLado(n), pos = []; let u = 0;
  for (let k = a; k <= b; k++) { u = pl ? q[k].pk ?? u : k - a; pos.push(Math.floor(u / por)); }
  const s = pos[i - a]; let x = i, y = i; while (x > a && pos[x - 1 - a] === s) x--; while (y < b && pos[y + 1 - a] === s) y++;
  const vs = q.slice(x, y + 1), uno = !inf && !au && n === 1, nombre = inf ? inf.n : au ? t('vnMix') : uno ? tema(v).t : t('vnTuyo'), m = inf && numero(inf.n), id = pl || (au ? 'mix' : 'suelto:' + q[a].id);
  return { clave: id + '|' + s + (au ? '|' + q[a].id : '') + (inf && inf.m ? '|m' : ''), id, nombre: nombre + (inf && inf.m ? ' · ' + t('vnMezclada') : ''), num: m && m.serie ? m.tx : null, lado: lados > 1 ? [s + 1, lados] : null, k0: x, vs };
}
/* El disco completo: canciones con su título limpio, duración, onda y el sitio que ocupa cada una */
function prensa(tr) {
  const ds = conDuracion(tr.vs.map(v => +v.duracion || 0)), cs = tr.vs.map((v, k) => ({ id: v.id, d: ds[k], ...tema(v), e: ondas.get(v.id)?.e || null }));
  return { ...tr, cs, z: repartir(ds), total: ds.reduce((a, b) => a + b, 0), tono: tonoDe(tr.id, tr.nombre) };
}
const ladoTx = l => t('vnLado', l[0] + ' ' + t('vnDe', l[1]));
const etiquetaDe = (d, T) => etiqueta({ nombre: d.nombre, num: d.num, temas: d.cs.map(c => [c.t, c.d]), total: d.total, tono: d.tono, lado: d.lado && ladoTx(d.lado) }, T);
async function pideOndas(ids) {
  const faltan = ids.filter(x => x && !ondas.get(x)?.o3); if (!faltan.length) return false;
  const r = await api('/api/ondas?ids=' + faltan.map(encodeURIComponent).join(',')).catch(() => null); if (!r) return false;
  for (const id in r) { const w = bytes(r[id]), n = w.length / 3; ondas.set(id, { e: energia(w), o3: [0, 1, 2].map(j => Float32Array.from(w.subarray(j * n, (j + 1) * n), x => x / 255)) }); }
  return Object.keys(r).length > 0;
}

/* =====================================================================
   5. El plato en pantalla
   ===================================================================== */
const LUZ = { uL1: [-2.6, -2.9, 3.4], uI1: [2.7, 2.63, 2.52], uL2: [3.6, 1.2, 2.2], uI2: [1.1, .90, .71], uL3: [.4, 4.2, 3.2], uI3: [.17, .21, .29], uCam: [0, .25, 5.2], uAmb: 1 };
const mezcla = (a, b, f) => { const o = {}; for (const k in a) o[k] = Array.isArray(a[k]) ? a[k].map((x, i) => x + (b[k][i] - x) * f) : a[k] + (b[k] - a[k]) * f; return o; };
const suave = x => x <= 0 ? 0 : x >= 1 ? 1 : x * x * (3 - 2 * x), sale3 = x => 1 - Math.pow(1 - Math.min(1, Math.max(0, x)), 3), entra3 = x => Math.pow(Math.min(1, Math.max(0, x)), 3), lerp = (a, b, f) => a + (b - a) * f;
const IC = {
  crudo: '<circle cx="9.2" cy="12" r="6.7"/><circle cx="9.2" cy="12" r="1.7"/><path d="M18.4 8.6a5.4 5.4 0 0 1 0 6.8M21 6.2a9.3 9.3 0 0 1 0 11.6"/><path class="i-no" d="M3 20.5 20.5 3"/>',
  pared: '<circle cx="12" cy="12" r="9.2"/><circle cx="12" cy="12" r="3.1"/><path d="M12 5.6a6.4 6.4 0 0 1 6.4 6.4"/>', video: '<rect x="3" y="5" width="18" height="14" rx="2.5"/><path d="M10.2 9.2v5.6l4.8-2.8z" fill="currentColor"/>',
  ant: '<path d="M6 5h2.2v14H6zM20 5v14L9.5 12z"/>', post: '<path d="M15.8 5H18v14h-2.2zM4 5l10.5 7L4 19z"/>', play: '<path class="i-play" d="M7 4.5v15L19.5 12z"/><path class="i-pausa" d="M6.5 5h3.8v14H6.5zM13.7 5h3.8v14h-3.8z"/>', mas: '<circle cx="5" cy="12" r="1.7"/><circle cx="12" cy="12" r="1.7"/><circle cx="19" cy="12" r="1.7"/>'
};
const lleno = (d, s) => `<svg width="${s}" height="${s}" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">${d}</svg>`;
/* la letra más grande que entra */
function encaja(el, txt, w, h, max, lin, min = 20) {
  el.textContent = txt; el.style.width = w + 'px'; let a = min, b = max;
  for (let i = 0; i < 8; i++) { const s = (a + b) / 2; el.style.fontSize = s + 'px'; const n = Math.round(el.scrollHeight / (s * .98)); if (el.scrollWidth <= w + 1 && el.scrollHeight <= h && n <= lin) a = s; else b = s; }
  el.style.fontSize = Math.floor(a) + 'px';
}
/* quien maneja con el teclado vuelve al mismo botón al salir del plato */
const conFoco = () => { const f = document.activeElement; return f && f !== document.body && f.matches(':focus-visible') ? f : null; };
class Plato {
  constructor() {
    this.son = new Sonido(); const s = this.el = document.createElement('section'), met = (e, c, img, ic, z) => `<button type="button" class="td-mt ${c}" data-e="${e}"><img src="${RUTA}${img}.webp" alt="" draggable="false">${lleno(ic, z)}</button>`;
    s.className = 'plato'; s.id = 'plato'; s.hidden = true; s.tabIndex = -1; s.setAttribute('role', 'dialog'); s.setAttribute('aria-modal', 'true');
    s.innerHTML = `<canvas class="td-esc" data-e="cv"></canvas><img class="td-lam" data-e="lam" src="${RUTA}lampara.webp" alt=""><div class="td-br" data-e="br"><img data-e="som" src="${RUTA}sombra.webp" alt=""><img data-e="arm" src="${RUTA}brazo.webp" alt=""></div><div class="td-tira" data-e="tira" role="slider" tabindex="0" aria-valuemin="0" aria-valuemax="100"></div><div class="td-ojo" data-e="ojo" aria-hidden="true"><b></b><span></span></div>
<header class="td-cab" data-e="cab"><button type="button" class="td-boton" data-e="pared">${svg(IC.pared, 20)}<span></span></button><button type="button" class="td-lis" data-e="lista" aria-haspopup="dialog" aria-expanded="false" aria-controls="tdLista"><span><strong data-e="nom"></strong><small data-e="cuan"></small></span>${svg('<path d="m6 9.5 6 6 6-6"/>', 20)}</button></header><button type="button" class="td-boton td-video" data-e="video">${svg(IC.video, 20)}<span></span></button>
<div class="td-col" data-e="col"><div class="td-med"><button type="button" class="td-vec" data-e="prev"><b></b></button><h1 class="td-tit" data-e="tit"></h1><p class="td-art" data-e="art"></p><button type="button" class="td-vec" data-e="sig"><b></b><i></i></button></div>
<div class="td-pie"><canvas class="td-onda" data-e="onda"></canvas><div class="td-t"><b data-e="t0">0:00</b><span data-e="t1"></span><button type="button" data-e="luego"><b></b> <i></i></button></div>
<div class="td-bot">${met('ant', 'td-ch', 'chico', IC.ant, 22)}${met('play', 'td-play', 'boton', IC.play, 30)}${met('post', 'td-ch', 'chico', IC.post, 22)}<button type="button" class="td-ic" data-e="orden"></button><button type="button" class="td-ic" data-e="gusta" aria-pressed="false"></button><button type="button" class="td-ic td-crudo" data-e="crudo" aria-pressed="true">${svg(IC.crudo, 22)}</button><button type="button" class="td-ic" data-e="mas" aria-haspopup="menu">${lleno(IC.mas, 22)}</button></div></div></div>
<div class="td-aviso" data-e="aviso" role="alert" hidden><p></p><button type="button" class="td-boton"></button></div>`;
    document.body.append(s); this.e = {}; s.querySelectorAll('[data-e]').forEach(x => { this.e[x.dataset.e] = x; });
    this.lis = new Lista(this); this.T = new Mecanica(); this.i = 0; this.seg = 0; this.sel = null; this.brillo = 0; this.estrobo = 0; this.nc = 0; this.abierto = false; this.viene = false;
    this.L = new Lienzo(this.e.cv, l => { this.pr = l.programa(DISCO); this.t1 = this.t2 = null; if (this.d) { this.surca(); this.imprime(); } this.sucio = true; });
    this.eventos(); addEventListener('resize', () => { if (this.abierto) { this.mide(); this.textos(); } });
    document.addEventListener('visibilitychange', () => { if (document.hidden) { this.finRampa(); this.sueltaMusica(); } else this.ts = 0; });
    for (const x of [P(), A()]) x.addEventListener('playing', () => this.alSonar(x));
  }
  /* ---- medidas ---- */
  mide() {
    const W = innerWidth, H = innerHeight, D = this.esc = Math.min(devicePixelRatio || 1, 2, this.tope || 9), m = this.m = medidas(W, H), k = this.k = m.R / 150.5, e = this.e, cv = e.cv;
    cv.width = Math.round(W * D); cv.height = Math.round(H * D); e.br.style.left = m.cx + PIV[0] * m.R + 'px'; e.br.style.top = m.cy + PIV[1] * m.R + 'px';
    const caja = (el, x0, y0, x1, y1) => { const s = el.style; s.left = x0 * k + 'px'; s.top = y0 * k + 'px'; s.width = (x1 - x0) * k + 'px'; s.height = (y1 - y0) * k + 'px'; s.transformOrigin = -x0 * k + 'px ' + -y0 * k + 'px'; };
    caja(e.arm, -18, -16, 40, 246); caja(e.som, -48, -16, 78, 276);
    const z = 60 * k, l = e.lam.style; l.width = l.height = z + 'px'; l.left = m.cx - .843 * m.R - z / 2 + 'px'; l.top = m.cy + .905 * m.R - z / 2 + 'px';
    const ti = e.tira.style; ti.width = 34 * k + 'px'; ti.height = 78 * k + 'px'; ti.transformOrigin = 17 * k + 'px ' + 62 * k + 'px';
    const c = e.col.style, b = e.cab.style, s = getComputedStyle(this.el), ar = parseFloat(s.paddingTop) || 0, ab = parseFloat(s.paddingBottom) || 0;
    if (m.ancho) { const y = m.bajo ? 14 : 28; m.iz = m.bajo ? 26 : 48; m.w = m.col - m.iz; b.left = m.iz - 13 + 'px'; c.left = m.iz + 'px'; b.width = m.w + 13 + 'px'; b.top = y + ar + 'px'; e.video.style.top = y + ar + 'px'; c.top = y + ar + 52 + 'px'; c.bottom = (m.bajo ? 16 : 34) + ab + 'px'; }
    else { m.w = Math.min(W - 44, 640); b.left = '10px'; b.width = W - 74 + 'px'; b.top = e.video.style.top = 10 + ar + 'px'; c.left = Math.max(22, (W - m.w) / 2) + 'px'; c.top = m.abajo + 14 + 'px'; c.bottom = 18 + ab + 'px'; }
    c.width = m.w + 'px'; this.el.style.setProperty('--mm', (m.bajo ? 2.45 : !m.ancho ? Math.max(2.4, Math.min(m.pie < 290 ? 2.6 : 3.5, k, (m.w - 184) / 56.4)) : Math.max(2.6, Math.min(3.5, k, m.w / 101))) + 'px'); this.el.style.setProperty('--td-onda', m.pie < 290 ? '32px' : '38px');
    this.el.classList.toggle('td-chico', !m.ancho); this.el.classList.toggle('td-bajo', m.bajo); this.sucio = true; if (this.lis.on) this.lis.mide();
  }
  /* ---- el disco ---- */
  surca() { const L = this.L; L.suelta(this.t1); this.t1 = L.textura(surcos(this.d.cs, this.d.z, 2048), 2048, 1); this.sucio = true; }
  imprime() { const L = this.L; L.suelta(this.t2); this.t2 = L.textura(etiquetaDe(this.d, 1024), 0, 0, { mip: true }); this.sucio = true; }
  carga(tr) {                                           // prepara el disco de este tramo de la cola
    const d = this.d = prensa(tr); this.surca(); this.imprime(); this.firma = tr.vs.map(v => v.id).join();
    pideOndas(d.cs.map(c => c.id)).then(hay => { if (hay && this.d === d) { d.cs.forEach(c => { c.e = ondas.get(c.id)?.e || c.e; }); this.surca(); this.lanzaOnda(); } });
  }
  get c() { return this.d ? this.d.cs[this.i] : undefined; }
  get cargando() { return $('#cargando').classList.contains('on'); }
  u() { const z = this.d.z[this.i], c = this.c; return z[0] + Math.min(1, this.seg / c.d) * (z[1] - z[0]); }
  en(r) { const z = this.d.z, u = uDe(r); if (r > 1 || r < RIN - .06) return null; let i = z.findIndex(a => u <= a[1]); if (i < 0) i = z.length - 1; const f = Math.min(.995, Math.max(0, (u - z[i][0]) / (z[i][1] - z[i][0]))); return { i, seg: f * this.d.cs[i].d }; }
  /* ---- lo que dice el reproductor ---- */
  mira() {
    if (!enModal) return false;
    if (enModal !== this.v || cola.i !== this.ci || cola.items !== this.q || cola.items.length !== this.qn) this.cambio();
    const el = M(), c = this.c; if (!c) return true;
    const carga = this.cargando; if (!this.T.mano && !this.T.brazoMano) { const o = this.obj; if (!o) { if (!carga) this.seg = el.currentTime || 0; } else if (!carga && (performance.now() > o.hasta || el.readyState >= 2 && !el.seeking)) this.obj = null; else this.seg = o.seg; }
    const real = el.duration, dice = +this.d.vs[this.i]?.duracion || 0;       // Safari a veces informa el doble: si no se parece a lo que dice la lista, no se le cree
    if (!carga && enModal.id === c.id && el.getAttribute('src') && isFinite(real) && real > 5 && Math.abs(real - c.d) > 1.2 && (!dice || Math.abs(real - dice) < dice * .15)) { const mucho = Math.abs(real - c.d) > 4; c.d = real; if (mucho) { this.d.z = repartir(this.d.cs.map(x => x.d)); this.d.total = this.d.cs.reduce((a, x) => a + x.d, 0); this.surca(); this.imprime(); } this.s0 = -1; }
    if (!c.fina && onda.bandas && onda.id === c.id) { const B = onda.bandas, w = new Float32Array(B.b.length * 3); w.set(B.b, 0); w.set(B.m, B.b.length); w.set(B.a, B.b.length * 2); c.fina = true; c.e = energia(w); ondas.set(c.id, { e: c.e, o3: [B.b, B.m, B.a] }); this.surca(); this.lanzaOnda(); }
    return true;
  }
  cambio() {
    const antes = this.d, misma = this.v === enModal, sola = this.seg > (this.c ? this.c.d - 3 : 1e9), tr = tramo(); this.v = enModal; this.ci = cola.i; this.q = cola.items; this.qn = cola.items.length; if (!tr) return;
    if (this.abierto && esPeli(enModal) && !/^(sc|loc):/.test(enModal.id)) { this.aReproductor('no'); return; }   // una película en la lista: se ve en el reproductor
    const i = cola.i - tr.k0, otro = !antes || antes.clave !== tr.clave;
    if (!this.obj || this.obj.v !== enModal) this.obj = { v: enModal, seg: misma ? M().currentTime || 0 : reanudarEn(enModal) || 0, hasta: performance.now() + (misma ? 60 : 9000) };
    if (this.vuelo && this.vuelo.fin) return;          // ya viene otro disco en camino: al llegar mira cuál toca
    if (otro && antes && !misma && this.abierto && !this.vuelo) {
      /* el lado se acabó solo: la aguja da un par de vueltas en el surco final antes de cambiar el disco */
      if (sola && this.son.en && this.T.toca && this.suena && M().paused && !document.hidden && !calma.matches && performance.now() - (this.tVec || -1e9) > 1500) { this.fin = { t0: performance.now(), r: radioDe(this.u()), lado: true }; this.esperaAguja(11000); return; }
      this.fin = null; this.siguienteDisco(); return;
    }
    this.fin = null;
    if (otro || this.firma !== tr.vs.map(v => v.id).join()) this.carga(tr); else { this.d.k0 = tr.k0; }
    if (i !== this.i || otro) { this.i = i; if (!sola) this.viaje = true; this.seg = this.obj.seg; }
    this.textos();
  }
  /* ---- textos ---- */
  idioma() {
    const e = this.e, x = (el, k) => { el.setAttribute('aria-label', t(k)); el.title = t(k); }; this.el.setAttribute('aria-label', t('vnTocadiscos'));
    e.pared.lastElementChild.textContent = t('vnPared'); e.video.lastElementChild.textContent = t('video'); x(e.pared, 'vnVolverPared'); x(e.video, 'vnVerVideo'); x(e.ant, 'anteriorT'); x(e.post, 'siguienteT'); x(e.play, 'vnArrancar'); x(e.mas, 'masOpciones'); x(e.crudo, 'vnSonido'); this.pintaCrudo(); this.pintaOrden(); e.lista.title = t('vnVerLista'); e.tira.setAttribute('aria-label', t('vnBrazo'));
    const [p, b] = e.aviso.children; p.textContent = t('noReprod'); b.textContent = t('reintentar');
  }
  textos() {
    const d = this.d, c = this.c, m = this.m, e = this.e; if (!d || !c || !m) return; const q = cola.items, a = q[cola.i - 1], s = q[cola.i + 1], ta = a && tema(a).t, ts = s && tema(s).t;
    e.video.hidden = /^loc:/.test(c.id); e.nom.textContent = d.nombre; e.cuan.textContent = (d.lado ? ladoTx(d.lado) + ' · ' : '') + textoCanciones(d.cs.length) + ' · ' + largo(d.total);
    encaja(e.tit, c.t, m.w, m.bajo ? innerHeight * .3 : m.ancho ? Math.min(innerHeight * .36, 372) : m.pie < 290 ? 48 : m.pie - 204, m.bajo ? 90 : m.ancho ? 190 : 62, m.bajo ? 3 : m.ancho ? 4 : 2);
    this.pintaTitulo(c); this.pintaArtista(c); if (c.a && c.v) { const x = document.createElement('small'); x.textContent = c.v; e.art.append(x); }
    e.prev.hidden = !a; e.prev.firstElementChild.textContent = ta || '·'; e.sig.hidden = !s; e.sig.firstElementChild.textContent = ts || '·'; e.luego.style.visibility = s ? '' : 'hidden'; e.luego.firstElementChild.textContent = ts || '';
    e.prev.setAttribute('aria-label', t('anteriorT') + ': ' + (ta || '')); e.sig.setAttribute('aria-label', t('siguienteT') + ': ' + (ts || '')); this.gusta(); this.s0 = -1; this.lanzaOnda(); this.sucio = true; this.lis.alCambiar();
  }
  /* el nombre del artista lleva a su página, con sus discos. Si el canal es suyo, directo a su canal */
  artista(c) { const v = this.d.vs[this.i]; if (!c.a || !v) return null; if (sinCanal(v)) return llano(c.a) === llano(v.canal) ? null : [c.a, null, null]; return llano(c.a) === llano(v.canal) ? [v.canal, v.canal_url || null, v.id] : [c.a, null, null]; }
  /* si lo subió otro (una radio, un fan), se mira cuál de los dos nombres del título es el que tiene discos; si ninguno, el canal */
  async quien(c, v, q) {
    if (q[2]) return q; const discos = n => api('/api/albumes?q=' + encodeURIComponent(nombreLimpio(n))).then(d => Array.isArray(d) ? Math.max(0, ...d.filter(a => a.del_artista).map(a => parecido(a.artista, n))) : 0).catch(() => 0), otro = c.t.split(/ [-–—] /)[0], [a, b] = await Promise.all([discos(c.a), discos(otro)]);
    return Math.max(a, b) > .6 ? [b > a ? otro : c.a, null, null] : sinCanal(v) ? q : [v.canal, v.canal_url || null, v.id];
  }
  /* el nombre de la canción la busca, junto con su artista */
  pintaTitulo(c) {
    const b = document.createElement('button'), q = [c.a, c.t].filter(Boolean).join(' '); b.type = 'button'; b.className = 'td-ira'; b.textContent = c.t; b.title = ({ en: 'Search', pt: 'Buscar' }[document.documentElement.lang.slice(0, 2)] || 'Buscar') + ': ' + q;
    b.onclick = ev => { ev.stopPropagation(); if (this.abierto) this.cierra(() => buscar(q)); }; this.e.tit.replaceChildren(b);
  }
  pintaArtista(c) {
    const p = this.e.art, q = this.artista(c), v = this.d.vs[this.i]; if (!q) { p.textContent = c.a || c.v; return; } const a = document.createElement('a'); a.className = 'td-ira'; a.href = enlaceCanal(...q); a.textContent = c.a; a.title = t('irCanal'); a.draggable = false;
    let pr = null; const busca = () => pr ||= this.quien(c, v, q).then(r => { a.href = enlaceCanal(...r); return r; }); a.onpointerenter = a.onfocus = busca; clearTimeout(this.tArt); this.tArt = setTimeout(() => { if (this.abierto && a.isConnected) busca(); }, 900);
    a.onclick = async ev => { if (ev.metaKey || ev.ctrlKey || ev.shiftKey) return; ev.preventDefault(); ev.stopPropagation(); const r = await Promise.race([busca(), new Promise(s => setTimeout(s, 500, q))]); if (this.abierto) this.cierra(() => canal(...r)); }; p.replaceChildren(a);
  }
  /* en orden, la misma canción otra vez, o aleatorio: el mismo botón del reproductor */
  pintaOrden() { const b = this.e.orden, [k, ic] = MODOS_COLA[modoCola]; b.innerHTML = svg(ic, 22); b.classList.toggle('on', modoCola !== 'normal'); b.title = t(k); b.setAttribute('aria-label', t(k)); }
  /* la canción empieza de nuevo: la aguja se levanta y vuelve al principio de su surco */
  otraVez() { if (!this.abierto) return; this.obj = null; this.fin = null; this.T.alto = Math.max(this.T.alto, .6); this.sucio = true; }
  pintaCrudo() { this.e.crudo.setAttribute('aria-pressed', this.son.en); }
  gusta() { if (!enModal) return; const g = st.likes.has(enModal.id), b = this.e.gusta; if (this.g0 === g + enModal.id) return; this.g0 = g + enModal.id; b.innerHTML = corazon(g, 22); b.setAttribute('aria-pressed', g); b.title = t(g ? 'teGusta' : 'meGusta'); b.setAttribute('aria-label', t('meGusta')); }
  /* la onda de la canción, con los mismos colores del reproductor */
  lanzaOnda() { this.oc = null; }
  pintaOnda() {
    const cv = this.e.onda, W = cv.clientWidth, H = cv.clientHeight, D = Math.min(devicePixelRatio || 1, 2), c = this.c; if (!W || !H || !c) return; const an = Math.round(W * D), al = Math.round(H * D); if (cv.width !== an || cv.height !== al) { cv.width = an; cv.height = al; this.oc = null; }
    const g = cv.getContext('2d'), o3 = ondas.get(c.id)?.o3; if (!this.oc) {
      const o = this.oc = document.createElement('canvas'); o.width = an; o.height = al; const q = o.getContext('2d'); q.scale(D, D);
      if (o3) { const [b, m, a] = o3, n = b.length, v = (y, x) => { const p = x / W * (n - 1), i = p | 0; return y[i] * (1 - p + i) + (y[i + 1] ?? y[i]) * (p - i); }; for (const [fn, col] of [[x => v(b, x) + v(m, x) + v(a, x), '#2ec4b6'], [x => v(b, x) + v(m, x), '#c3c7cc'], [x => v(b, x), '#9c6b43']]) { q.beginPath(); q.moveTo(0, H); for (let x = 0; x <= W; x++) q.lineTo(x, H - Math.min(1, fn(x)) * (H - 2)); q.lineTo(W, H); q.fillStyle = col; q.fill(); } } else { q.fillStyle = 'rgba(255,255,255,.4)'; q.fillRect(0, H - 4, W, 4); }
    }
    const x = Math.round(an * Math.min(1, this.seg / c.d)); if (this.ox === x && this.oo === this.oc) return; this.ox = x; this.oo = this.oc;
    g.clearRect(0, 0, an, al); g.globalAlpha = .38; g.drawImage(this.oc, 0, 0); g.globalAlpha = 1; if (x >= 1) g.drawImage(this.oc, 0, 0, x, al, 0, 0, x, al); g.fillStyle = '#fff'; g.fillRect(x - D, 0, 2 * D, al);
  }
  /* ---- mandos: siempre a través del reproductor de la app ---- */
  els() { return soloA ? [A()] : sep() ? [P(), A()] : [P()]; }
  get suena() { return !!enModal && (!M().paused || !!(this.ret && this.ret.p) || $('#cargando').classList.contains('on')); }
  /* arranca y frena con la inercia del motor: el tono sube y baja con la velocidad del disco */
  rampa(r) { this.finRampa(); if (calma.matches) return false; for (const x of this.els()) { x.preservesPitch = x.webkitPreservesPitch = false; x.playbackRate = r === 'frena' ? 1 : .0625; } this.ramp = r; this.rels = this.els(); return true; }
  finRampa() { const r = this.ramp; if (!r) return; this.ramp = null; if (r === 'frena') for (const x of this.rels) x.pause(); for (const x of this.rels) { x.playbackRate = 1; x.preservesPitch = x.webkitPreservesPitch = true; } }
  play() {
    if (!enModal) return; if (enTv()) { tvRC.playOrPause(); return; } this.sucio = true; if (this.ret) { const p = this.ret.p; this.ret = null; clearTimeout(this.tr); if (p) return; }
    const el = M(); if (this.cargando && el.paused) return;      // la canción nueva viene en camino: arranca sola
    const dt = !el.paused && this.ramp !== 'frena';
    if (dt) { if (this.T.vel > .5 && this.rampa('frena')) return; this.finRampa(); for (const x of this.els()) x.pause(); }
    else { if (this.ramp === 'frena') { this.ramp = null; for (const x of this.rels) x.playbackRate = Math.max(.0625, this.T.vel); this.ramp = 'sube'; return; } if (el.ended) { el.currentTime = 0; } this.rampa('sube'); for (const x of this.els()) x.play().catch(() => { this.finRampa(); }); }
  }
  /* la música espera a que la aguja toque el surco (solo al poner el disco) */
  esperaAguja(ms = this.son.en ? 4600 : 2700) { this.ret = { p: !!this.ret?.p }; clearTimeout(this.tr); this.tr = setTimeout(() => this.sueltaMusica(), this.ret.p ? ms : 20000); }
  alSonar(x) { if (!this.abierto) return; if (this.ret && x === M()) { if (document.hidden) { this.ret = null; return; } this.ret.p = true; clearTimeout(this.tr); this.tr = setTimeout(() => this.sueltaMusica(), this.fin?.lado ? 11000 : 5000); for (const y of this.els()) y.pause(); } this.sucio = true; }
  sueltaMusica() { const r = this.ret; if (!r) return; this.ret = null; clearTimeout(this.tr); if (r.p && enModal) for (const x of this.els()) x.play().catch(() => {}); }
  salta(i, seg) {                                       // poner la aguja en otra canción o en otro minuto
    const k = this.d.k0 + i; this.finRampa(); this.fin = null; this.tVec = performance.now(); this.ret = null; if (!cola.items[k]) return;
    if (k === cola.i) { const l = M(); this.obj = { v: enModal, seg, hasta: performance.now() + 4000 }; this.seg = seg; irA(seg); if (l.paused) { this.rampa('sube'); for (const x of this.els()) x.play().catch(() => this.finRampa()); } }
    else { entrarEn = { id: cola.items[k].id, seg, t: Date.now() }; this.obj = { v: cola.items[k], seg, hasta: performance.now() + 9000 }; this.seg = seg; this.viaje = true; tocarIndice(k); }
    this.sucio = true;
  }
  avanza(s) { let i = this.i, x = this.seg + s; const c = this.d.cs; while (x >= c[i].d && i < c.length - 1) { x -= c[i].d; i++; } while (x < 0 && i > 0) { i--; x += c[i].d; } this.i = i; this.seg = Math.max(0, Math.min(c[i].d - .5, x)); }
  vecina(n) { this.finRampa(); this.fin = null; this.tVec = performance.now(); this.ret = null; this.obj = null; this.viaje = true; n < 0 ? anterior() : siguiente(); this.sucio = true; }
  /* ---- ratón, dedo y teclado ---- */
  p(ev) { return { x: (ev.clientX - this.m.cx) / this.m.R, y: (ev.clientY - this.m.cy) / this.m.R }; }
  eventos() {
    const e = this.e, T = this.T, cv = e.cv; let ag = null, br = null, oa = null;
    /* un gesto se sigue en toda la ventana hasta que suelta, aunque el puntero se salga de la pieza */
    const sigue = (el, ev, mueve, suelta) => {
      const id = ev.pointerId, m = x => { if (x.pointerId === id) mueve(x); }, s = x => { if (x.pointerId !== id) return; for (const [k, f] of oye) removeEventListener(k, f, true); suelta(x); }, oye = [['pointermove', m], ['pointerup', s], ['pointercancel', s]];
      try { el.setPointerCapture(id); } catch (_) { } for (const [k, f] of oye) addEventListener(k, f, true);
    };
    this.el.addEventListener('wheel', ev => { if (!ev.target.closest?.('.tl-cu')) ev.preventDefault(); }, { passive: false }); this.el.addEventListener('contextmenu', ev => ev.preventDefault());
    // el disco: girarlo con la mano, tocar un surco o la etiqueta
    const gira = ev => {
      if (!ag || !this.d || this.vuelo) return; const p = this.p(ev), r = Math.hypot(p.x, p.y), a = Math.atan2(p.x, -p.y); let d = a - ag.a; if (d > Math.PI) d -= 2 * Math.PI; if (d < -Math.PI) d += 2 * Math.PI; ag.a = a; ag.mov += Math.abs(d) * r; if (ag.mov < .02) return;
      if (!T.mano) this.agarra(); const n = performance.now(), dt = Math.max(.004, (n - ag.t) / 1000); ag.t = n; ag.v = ag.v * .6 + d / dt / OMEGA * .4; T.giro += d; T.vel = 0; this.avanza(d / OMEGA); this.son.va(this.c, this.seg); this.sucio = true;
    };
    const suelta = ev => { const g = ag; ag = null; if (!g) return; if (T.mano) { T.mano = false; this.son.suelta(); this.el.classList.remove('td-mano'); T.vel = performance.now() - g.t < 60 ? Math.max(-6, Math.min(6, g.v)) : 0; this.deja(); } else if (ev.type === 'pointerup') { if (g.r < .332) this.play(); else { const o = this.en(g.r); if (o) this.salta(o.i, o.seg); } } };
    cv.addEventListener('pointerdown', ev => { const p = this.p(ev), r = Math.hypot(p.x, p.y); if (this.lis.on && (r > 1 || !this.m.ancho)) { this.lis.cierra(); return; } if (this.vuelo || this.fin?.lado || !this.d || ag || ev.button || r > 1) return; ag = { a: Math.atan2(p.x, -p.y), mov: 0, r, t: performance.now(), v: 0 }; this.ojo(null); sigue(cv, ev, gira, suelta); });
    cv.addEventListener('pointermove', ev => { if (ag || br || !this.d || this.vuelo) return; const p = this.p(ev), r = Math.hypot(p.x, p.y); cv.style.cursor = r <= 1 ? '' : 'default'; if (r <= 1 && this.c) this.son.acerca(this.c, this.seg); if (ev.pointerType === 'mouse') this.ojo(r <= 1 && r > .34 ? this.en(r) : null, ev); });
    cv.addEventListener('pointerleave', () => { if (!ag && !br) this.ojo(null); });
    // el brazo se agarra y se lleva a otra parte
    const ti = e.tira, lleva = ev => { if (!br || !this.d) return; br.mov = Math.max(br.mov, Math.hypot(ev.clientX - br.x, ev.clientY - br.y)); if (br.mov < 4) return; if (!T.brazoMano) this.agarra(true); const p = this.p(ev), r = Math.max(RIN, Math.min(1.12, Math.hypot(p.x, p.y) + br.dr)), o = this.en(r); T.teta = tetaDe(r); T.vt = 0; br.r = r; this.ojo(o, ev); if (o) { this.i = o.i; this.seg = o.seg; } this.sucio = true; };
    ti.addEventListener('pointerdown', ev => { if (this.vuelo || this.fin?.lado || !this.d || br || ev.button) return; const p = this.p(ev); br = { dr: radioDeTeta(T.teta) - Math.hypot(p.x, p.y), mov: 0, x: ev.clientX, y: ev.clientY }; sigue(ti, ev, lleva, () => { const b = br; br = null; if (!T.brazoMano) return; T.brazoMano = false; this.ojo(null); this.deja(!this.en(b.r)); }); });
    ti.addEventListener('keydown', ev => { const n = { ArrowRight: 10, ArrowUp: 10, ArrowLeft: -10, ArrowDown: -10 }[ev.key]; if (n) { ev.preventDefault(); ev.stopPropagation(); irA(Math.max(0, M().currentTime + n)); } });
    // la onda: otro minuto de la misma canción
    const on = e.onda, io = ev => { if (!this.c) return; const r = on.getBoundingClientRect(); oa = Math.min(.999, Math.max(0, (ev.clientX - r.left) / r.width)) * this.c.d; this.obj = { v: enModal, seg: oa, hasta: performance.now() + 4000 }; this.seg = oa; this.sucio = true; };
    on.addEventListener('pointerdown', ev => { if (oa != null || ev.button || this.vuelo) return; io(ev); sigue(on, ev, io, () => { const x = oa; oa = null; if (x != null) irA(x); }); });
    e.lista.onclick = () => this.lis.alterna(e.lista.matches(':focus-visible')); e.play.onclick = () => this.play(); e.ant.onclick = () => this.vecina(-1); e.prev.onclick = () => { if (cola.i > 0) { this.viaje = true; this.obj = null; tocarIndice(cola.i - 1); } }; e.post.onclick = e.sig.onclick = e.luego.onclick = () => this.vecina(1); e.orden.onclick = otroOrden;
    e.pared.onclick = () => this.cierra(vista === 'vinilos' ? null : () => ir('vinilos')); e.video.onclick = () => this.aReproductor(); e.gusta.onclick = () => like(enModal); e.crudo.onclick = () => { this.son.cambia(); this.pintaCrudo(); toast(t(this.son.en ? 'vnSonidoSi' : 'vnSonidoNo')); }; e.mas.onclick = ev => { ev.stopPropagation(); if ($('#menu')) cerrarMenu(); else this.menu(ev); }; e.aviso.lastElementChild.onclick = () => $('#reintentar').click();
  }
  agarra() { this.finRampa(); this.fin = null; this.ret = null; this.obj = null; this.sonaba = this.suena; for (const x of this.els()) x.pause(); this.T.mano = !arguments[0]; this.T.brazoMano = !!arguments[0]; this.el.classList.add('td-mano'); this.i0m = this.i; if (this.T.mano) this.son.toma(this.c, this.seg, M().playbackRate); }
  deja(fuera) {                                         // soltó el disco o el brazo: la música sigue desde ahí
    this.el.classList.remove('td-mano'); if (fuera) { this.i = cola.i - this.d.k0; this.guarda = true; this.textos(); return; } this.guarda = false;
    const i = this.i, seg = this.seg, k = this.d.k0 + i; if (k !== cola.i) { this.i = cola.i - this.d.k0; this.salta(i, seg); return; }
    this.obj = { v: enModal, seg, hasta: performance.now() + 4000 }; irA(seg); if (this.sonaba || arguments.length) { this.rampa('sube'); for (const x of this.els()) x.play().catch(() => this.finRampa()); } this.sucio = true;
  }
  ojo(o, ev) {
    const el = this.e.ojo; if (!o) { el.classList.remove('on'); if (this.sel != null) { this.sel = null; this.sucio = true; } return; }
    el.firstChild.textContent = this.d.cs[o.i].t; el.lastChild.textContent = hhmmss(o.seg); el.classList.add('on'); const w = el.offsetWidth, x = Math.min(innerWidth - w - 12, Math.max(12, ev.clientX + (ev.clientX + w + 30 > innerWidth ? -w - 16 : 16))), y = Math.max(10, ev.clientY - 54); el.style.transform = `translate(${x}px,${y}px)`; if (this.sel !== o.i) { this.sel = o.i; this.sucio = true; }
  }
  menu(ev) {
    const v = enModal, [x, y] = punto(ev, this.e.mas), loc = /^loc:/.test(v.id), mac = esMacLocal() && !loc, it = (a, ic, k) => `<button data-a="${a}">${ic} ${esc(t(k))}</button>`;
    const m = abrirMenu((loc ? '' : it('video', svg(IC.video, 17), 'vnVerVideo') + it('#mletra', svg(I.playlist, 17), 'letraB')) + it('#mcola', svg(I.cola, 17), 'cola') + it('#meq', svg(I.ajustes, 17), 'ecualizador') + it('pl', svg(I.marcador, 17), 'guardarEnPl') + (loc ? '' : it('mp3', svg(I.biblioteca, 17), 'bajarMp3')) + (mac ? it('wav', svg(I.biblioteca, 17), 'bajarDP') : '') + (loc ? '' : it('compartir', svg(I.compartir, 17), 'compartir')) + (sinCanal(v) ? '' : it('canal', svg(I.der, 17), 'irCanal')), x, y);
    m.onclick = q => { const a = q.target.closest('[data-a]')?.dataset.a; if (!a) return; q.stopPropagation(); if (a === 'pl') { menuPlaylist([v], x, y); return; } if (a === 'mp3') { menuDescarga(v, x, y, 'mp3'); return; } if (a === 'compartir') { compartir({ video: v }, x, y); return; } cerrarMenu(true); if (a === 'wav') abrirDP(v); else if (a === 'canal') this.cierra(() => canal(v.canal, v.canal_url, v.id)); else this.aReproductor(a === 'video' ? null : a); };
  }
  tecla(ev) {
    if (!this.abierto || !enModal || ev.metaKey || ev.ctrlKey || ev.altKey || $('#menu') || $('#mDlg').classList.contains('on') || document.getElementById('quienEres')) return false;
    if (this.lis.tecla(ev)) return true; const k = ev.key.toLowerCase(), f = document.activeElement, v = enModal; if (/^(enter|tab|escape)$/.test(k) || /^(input|textarea|select)$/i.test(f?.tagName || '')) return false;
    if (/^loc:/.test(v.id) && /^[dpwhyra]$/.test(k)) { ev.preventDefault(); ev.stopPropagation(); return true; }      // es un archivo tuyo: ni video, ni bajarlo, ni compartirlo
    const an = () => punto({}, this.e.mas), nada = () => {}, X = ev.shiftKey
      ? { p: () => menuPlaylist([v], ...an()), n: () => this.vecina(1), d: nada, o: nada, w: nada, b: nada, c: nada, '?': () => ayudaAtajos(innerWidth / 2 - 150, innerHeight / 5) }
      : { ' ': () => this.play(), k: () => this.play(), n: () => this.vecina(1), b: () => this.vecina(-1), f: pantallaCompleta, i: () => this.cierra(), v: () => this.cierra(), y: () => this.aReproductor('#mletra'), u: () => this.aReproductor('#mcola'), e: () => this.aReproductor('#meq'), r: () => this.aReproductor('#mtemas'), a: () => this.aReproductor(),
        d: () => menuDescarga(v, ...an(), 'mp3'), p: () => menuDescarga(v, ...an(), 'mp4'), w: () => { if (esMacLocal()) abrirDP(v); }, l: () => like(v), s: () => seguir(v.canal, v.canal_url), h: () => compartir({ video: v }, ...an()), '.': () => this.menu(ev), t: () => this.aReproductor('normal'), c: nada, q: nada, ',': nada, '/': nada };
    const h = X[k] || (ev.shiftKey && /^Digit/.test(ev.code) ? nada : null); if (!h) return false; ev.preventDefault(); ev.stopPropagation(); if (!ev.repeat) h(); return true;
  }
  /* ---- entrar, salir y cambiar de disco ---- */
  abre(desde) {
    if (this.abierto || !enModal) return; this.abierto = this.viene = true; clearTimeout(this.duerme); this.duerme = null; if (this.antes == null) this.antes = modoR; modoR = 'audio';
    const h = history.state || { v: vista }; if (!h.plato) { history.replaceState({ ...h, y: scrollY }, ''); history.pushState({ ...h, plato: 1, y: scrollY }, ''); cima = h.d || 0; }
    const s = this.el; this.d = null; s.hidden = false; s.classList.remove('td-listo', 'td-fuera', 'td-cambio'); this.idioma(); this.mide(); this.vuelta = desde && 'vuelta' in desde ? desde.vuelta : conFoco(); document.body.classList.add('con-plato'); $('#modal').inert = true; s.focus({ preventScroll: true });
    const va = desde || this.cargando ? reanudarEn(enModal) || 0 : M().currentTime || 0; this.obj = { v: enModal, seg: va, hasta: performance.now() + (desde ? 9000 : 60) }; this.v = null; this.i = -1; this.vuelo = null; this.cambio();
    const T = this.T, m = this.m; T.vel = 0; T.teta = DESCANSO; T.vt = 0; T.alto = 1; T.giro = desde?.giro ?? -.12; this.viaje = true; this.guarda = false; this.fin = null; this.ts = 0; this.son.abre();
    if (desde && !calma.matches) this.vuela({ x: desde.x, y: desde.y, R: desde.R, alfa: 1, giro: T.giro, luz: desde.luz || LUZ }, this.casa(), 880, { base: 420, arco: 1 }); else this.vuela({ x: m.cx, y: m.cy - m.R * .10, R: m.R * 1.13, alfa: 0, giro: T.giro, luz: LUZ }, this.casa(), calma.matches ? 1 : 620, { base: calma.matches ? 1 : 260, arco: .4 });
    if (desde && M().paused) this.esperaAguja(); else this.ret = null; setTimeout(() => s.classList.add('td-listo'), desde ? 420 : 200); this.bucle(); this.alMoverse?.();
  }
  casa() { const m = this.m; return { x: m.cx, y: m.cy, R: m.R, alfa: 1, giro: 0, luz: LUZ }; }
  vuela(de, a, dur, o = {}) { this.vuelo = { de, a, dur, t0: performance.now(), ...o }; this.sucio = true; }
  siguienteDisco() {                               // se acabó este disco: sale uno y entra el otro
    const m = this.m, T = this.T; T.motor = false; const pon = () => { const tr = tramo(); if (!tr) return; this.carga(tr); this.i = cola.i - tr.k0; if (this.obj) this.seg = this.obj.seg; this.viaje = true; this.textos(); };
    if (this.suena && M().paused) this.esperaAguja(); if (calma.matches) { pon(); return; } this.el.classList.add('td-cambio'); const C = this.casa(), g = T.giro; this.i = Math.min(this.i, this.d.cs.length - 1);
    this.vuela({ ...C, giro: g }, { ...C, x: -m.R * 1.5, y: C.y + m.R * .22, R: m.R * 1.08, giro: g - .5 }, 540, { espera: 260, arco: .5, fin: () => { pon(); T.giro = .4; setTimeout(() => this.el.classList.remove('td-cambio'), 330); this.vuela({ ...C, x: -m.R * 1.5, y: C.y - m.R * .16, R: m.R * 1.1, giro: -.4 }, { ...C, giro: 0 }, 620, { arco: .5 }); } });
  }
  cierra(luego) { if (!this.abierto) { luego?.(); return; } this.luego = luego || null; if (history.state?.plato) history.back(); else this.sale(); }
  sale(aVideo) {                                        // el disco se va al reproductor chiquito y la música sigue
    if (!this.abierto) return; this.finRampa(); this.fin = null; this.son.cierra(); this.sueltaMusica(); this.ojo(null); this.lis.cierra(); this.abierto = false; const s = this.el, l = this.luego, m = $('#modal'); this.luego = null; m.inert = false; document.body.classList.remove('con-plato'); sueltaCompleta(); if ($('#menu')) cerrarMenu();
    if (enModal) { const mini = !aVideo; m.classList.toggle('pip', mini); m.setAttribute('aria-modal', String(!mini)); document.body.classList.toggle('conpip', mini); pintarPip(); if (aVideo) m.querySelector('.box').focus({ preventScroll: true }); }
    s.classList.remove('td-listo'); s.classList.add('td-fuera'); const fin = () => { this.duerme = null; s.hidden = true; s.classList.remove('td-fuera'); this.vuelo = null; this.alMoverse?.(); };
    const a = !aVideo && enModal && !calma.matches && ($('#pipArt').offsetWidth ? $('#pipArt') : m.querySelector('.reprod')).getBoundingClientRect(); this.duerme = setTimeout(fin, 640);
    if (a && a.width && this.d) this.vuela({ ...this.casa(), giro: this.T.giro }, { x: a.left + a.width / 2, y: a.top + a.height / 2, R: Math.max(18, a.height / 2), alfa: 0, giro: this.T.giro + 1, luz: LUZ }, 560, { base: -300, arco: .6 }); else this.vuela({ ...this.casa(), giro: this.T.giro }, { ...this.casa(), giro: this.T.giro, alfa: 0 }, 260, { base: -260, arco: 0 });
    const vu = this.vuelta; this.vuelta = null; if (!aVideo && !l && vu && vu.isConnected) vu.focus({ preventScroll: true });
    l?.(); this.alMoverse?.();
  }
  aReproductor(boton) {                                 // al reproductor de siempre, con video o con el panel que pidió
    this.viene = false; const q = this.antes; this.antes = null; this.aV = () => { this.sale(true); if (soloA || q !== 'video') $('#rVideo').onclick(); else { modoR = 'video'; $('#rVideo').setAttribute('aria-pressed', true); $('#rAudio').setAttribute('aria-pressed', false); } };
    if (boton === 'normal') this.aV = () => { this.sale(true); this.antes = q; this.comoAntes(); }; else if (boton) this.aV = () => { this.sale(true); modoR = q || modoR; $('#rVideo').setAttribute('aria-pressed', modoR === 'video' && !soloA); $('#rAudio').setAttribute('aria-pressed', modoR === 'audio' || soloA); const b = $(boton); if (b && b.getAttribute('aria-expanded') !== 'true' && (boton !== '#meq' || $('#eq').hidden)) b.click(); setTimeout(() => b?.scrollIntoView({ block: 'center', behavior: 'smooth' }), 80); };
    if (history.state?.plato) history.back(); else { const f = this.aV; this.aV = null; f(); }
  }
  comoAntes() { const q = this.antes; this.suelta(); if (q === 'video' && soloA && !/^loc:/.test(enModal.id)) { $('#rVideo').onclick(); return; } $('#rVideo').setAttribute('aria-pressed', !soloA && modoR === 'video'); $('#rAudio').setAttribute('aria-pressed', soloA || modoR === 'audio'); }
  alVolver() { if (this.aV) { const f = this.aV; this.aV = null; f(); } else this.sale(); }
  suelta() { this.viene = false; if (this.antes != null) { modoR = this.antes; this.antes = null; } }
  /* ---- cada cuadro ---- */
  bucle() { if (this.raf) return; const f = ts => { this.raf = 0; if (!this.abierto && !this.duerme) return; this.cuadro(ts); this.raf = requestAnimationFrame(f); }; this.raf = requestAnimationFrame(f); }
  cuadro(ts) {
    const dt = this.ts ? Math.min(.05, (ts - this.ts) / 1000) : 0; this.ts = ts; const T = this.T, m = this.m, k = this.k, e = this.e, L = this.L; if (this.abierto && !this.mira() || !this.d) return;
    const el = M(), V = this.vuelo, volando = !!V, listo = !el.paused && el.readyState >= 3 || !!(this.ret && this.ret.p), acabo = el.ended && cola.i >= cola.items.length - 1;
    if (this.fin) { const F = this.fin, s = (performance.now() - F.t0) / 1000; if (!this.son.en || !F.lado && !acabo) { const l = F.lado; this.fin = null; if (l) { this.siguienteDisco(); return; } } else { if (F.lado) { this.seg = this.c.d; if (s > 5.6) { this.fin = null; this.siguienteDisco(); return; } } else if (s > 300) { this.fin = null; this.guarda = true; } if (this.fin) { T.teta = tetaDe(F.r + (Math.min(F.r, SURCO_FIN) - F.r) * suave(s / 1.9)); T.vt = 0; } } }
    else if (acabo && this.son.en && this.abierto && !volando && !this.guarda && !T.mano && !T.brazoMano && T.toca && T.vel > .5 && !calma.matches && !document.hidden) this.fin = { t0: performance.now(), r: radioDeTeta(T.teta) };
    T.motor = !!this.fin || !volando && this.suena && this.ramp !== 'frena' && !acabo; T.obj = this.ramp ? 1 : Math.max(.25, Math.min(4, el.playbackRate || 1));
    const quieto = volando && !(V.fin == null && V.a.R === m.R && ts - V.t0 > V.dur * .86) || acabo && !this.fin || this.guarda && el.paused || !this.abierto; if (!el.paused) this.guarda = false;
    T.paso(dt, quieto ? DESCANSO : this.fin ? T.teta : tetaDe(radioDe(this.u())), this.viaje && !listo && !T.brazoMano && (this.suena || volando)); if (T.toca && this.viaje && listo) this.viaje = false; if (this.ret && this.ret.p && T.toca && !volando && !this.fin && this.son.listo) this.sueltaMusica();
    this.son.cuadro(dt, T, !!this.vuelo, !!this.fin);
    if (this.ramp) { const r = Math.max(.0625, Math.min(1, T.vel)); for (const x of this.rels) if (Math.abs(x.playbackRate - r) > .012) x.playbackRate = r; if (this.ramp === 'frena' ? T.vel <= .03 : T.vel >= .995) this.finRampa(); }
    this.estrobo += ((this.suena && !volando ? 1 : 0) - this.estrobo) * Math.min(1, dt * 6); this.brillo += ((this.sel == null ? 0 : 1) - this.brillo) * Math.min(1, dt * 12); if (this.sel != null && this.d.z[this.sel]) { const z = this.d.z[this.sel]; this.rs = [radioDe(z[1]), radioDe(z[0])]; }
    if (T.vel && dt > 0 && dt < .05 && !volando) { this.ema = (this.ema || dt) * .95 + dt * .05; if (++this.nc > 70 && !this.fijo) { this.nc = 0; if (this.prueba) { if (this.ema > this.prueba[1] * .85) { this.tope = this.prueba[0]; this.fijo = true; this.mide(); } this.prueba = null; } if (!this.fijo && this.ema > .021 && this.esc > 1) { this.prueba = [this.esc, this.ema]; this.tope = Math.max(1, this.esc * .72); this.mide(); } } }
    const mueve = T.vel || T.mano || T.brazoMano || T.alto > 0 && T.alto < 1 || this.sucio || volando || this.brillo > .01 && this.brillo < .99 || this.estrobo > .01 && this.estrobo < .99 || Math.abs(T.vt) > .01; this.sucio = false;
    if (mueve && !L.perdido) { this.dibuja(ts); this.brazo(k, m); }
    const s = Math.floor(this.seg), c = this.c; if (c && (s !== this.s0 || this.i !== this.i1)) { this.s0 = s; this.i1 = this.i; e.t0.textContent = hhmmss(s); e.t1.textContent = t('vnDe', hhmmss(c.d)); const q = t('vnEn', hhmmss(Math.max(0, c.d - s))); e.sig.lastElementChild.textContent = e.luego.lastElementChild.textContent = q; e.tira.setAttribute('aria-valuenow', Math.round(this.u() * 100)); e.tira.setAttribute('aria-valuetext', c.t + ' ' + hhmmss(s)); if (T.mano || T.brazoMano) { if (e.tit.textContent !== c.t) this.textos(); } this.gusta(); }
    const su = this.suena && this.ramp !== 'frena'; if (su !== this.su) { this.su = su; this.el.classList.toggle('td-suena', su); } const fa = $('#fallo').classList.contains('on'); if (fa !== this.fa) { this.fa = fa; e.aviso.hidden = !fa; } this.pintaOnda();
  }
  dibuja(ts) {
    const L = this.L, g = L.g, D = this.esc, m = this.m, T = this.T, W = this.e.cv.width, H = this.e.cv.height, V = this.vuelo; g.viewport(0, 0, W, H); g.disable(g.SCISSOR_TEST); g.clearColor(0, 0, 0, 0); g.clear(g.COLOR_BUFFER_BIT); g.enable(g.BLEND); g.blendFunc(g.ONE, g.ONE_MINUS_SRC_ALPHA); L.usa(this.pr); L.pega(0, this.t1); L.pega(1, this.t2);
    const com = { uTam: [W, H], uSurco: 0, uEtq: 1, uAlza: 1, uTinte: [0, 0, 0], uTrans: 0, uOro: this.d.id === 'likes' ? 1 : 0, uTamL: [.045, .06, .12], uLampara: [-.79, .862], uGrano: (ts / 1000) % 1 }, casa = { uC: [m.cx * D, m.cy * D], uR: m.R * D };
    if (!V) { L.pon({ ...com, ...casa, ...LUZ, uPlato: 1, uDisco: 1, uPua: 1, uSombra: [0, 0, 0, 0], uGiro: T.giro % (2 * Math.PI), uPaso: Math.abs(T.vel) * OMEGA / 60, uEstrobo: this.estrobo, uSel: [this.rs ? this.rs[0] : 0, this.rs ? this.rs[1] : 0, this.brillo] }).tri(); return; }
    /* disco en el aire: primero el plato vacío y encima el disco con su sombra */
    const pt = ts - V.t0 - (V.espera || 0), f = Math.min(1, Math.max(0, pt / V.dur)), q = V.dur > 1 ? suave(f) * .45 + sale3(f) * .55 : 1, ba = V.base > 0 ? sale3((ts - V.t0) / V.base) : V.base < 0 ? 1 - suave((ts - V.t0) / -V.base) : 1, al = Math.sin(Math.PI * Math.min(1, q)) * (V.arco ?? 1);
    if (ba > .002) L.pon({ ...com, ...casa, ...LUZ, uPlato: ba, uDisco: 0, uPua: ba, uSombra: [0, 0, 0, 0], uGiro: T.giro % (2 * Math.PI), uPaso: 0, uEstrobo: this.estrobo * ba, uSel: [0, 0, 0] }).tri();
    const R = Math.exp(lerp(Math.log(V.de.R), Math.log(V.a.R), q)) * (1 + .05 * al), x = lerp(V.de.x, V.a.x, q), y = lerp(V.de.y, V.a.y, q) - al * m.R * .05, gi = lerp(V.de.giro, V.a.giro, q), a = Math.min(1, lerp(V.de.alfa, V.a.alfa, V.a.alfa < V.de.alfa ? entra3(f) : sale3(f * 1.6))); this.dibujado = { x, y, R };
    const bo = [Math.max(0, (x - R * 1.7) * D), Math.max(0, H - (y + R * 1.9) * D), R * 3.4 * D, R * 3.6 * D].map(Math.round); g.enable(g.SCISSOR_TEST); g.scissor(...bo);
    L.pon({ ...com, ...mezcla(V.de.luz, V.a.luz, q), uC: [x * D, y * D], uR: R * D, uPlato: 0, uDisco: a, uPua: 0, uSombra: [.02 + .16 * al, .03 + .22 * al, .02 + .20 * al, a * (1 - .35 * al)], uGiro: gi % (2 * Math.PI), uPaso: 0, uEstrobo: 0, uSel: [0, 0, 0] }).tri(); g.disable(g.SCISSOR_TEST);
    if (f >= 1) { const fin = V.fin; this.vuelo = null; this.sucio = true; if (this.abierto) T.giro = V.a.giro; if (fin) fin(); }
  }
  brazo(k, m) {
    const T = this.T, e = this.e, osc = T.toca && T.vel ? Math.sin(T.giro) * .035 * T.vel : 0, a = T.alto, te = T.teta + osc, x = m.cx + (PIV[0] - LBR * Math.sin(te * GR)) * m.R, y = m.cy + (PIV[1] + LBR * Math.cos(te * GR)) * m.R;
    e.arm.style.transform = `translate(0,${(-3.2 * a * k).toFixed(2)}px) rotate(${te.toFixed(3)}deg) scale(${(1 + .012 * a).toFixed(4)})`; e.som.style.transform = `translate(${(4.2 * a * k).toFixed(2)}px,${(4.8 * a * k).toFixed(2)}px) rotate(${te.toFixed(3)}deg)`; e.som.style.opacity = 1 - .28 * a; e.tira.style.transform = `translate(${x - 17 * k}px,${y - 62 * k}px) rotate(${te - 22}deg)`; e.lam.style.filter = `brightness(${(.42 + .58 * this.estrobo).toFixed(2)})`;
  }
}

/* =====================================================================
   5b. La lista del plato: la contraportada del disco con sus canciones y, al lado, los demás discos apilados
   ===================================================================== */
const FILA = 50, TITULO = 42;
const luzDe = h => { const n = parseInt(h.slice(1), 16), f = x => (x /= 255) <= .04045 ? x / 12.92 : ((x + .055) / 1.055) ** 2.4; return .2126 * f(n >> 16) + .7152 * f(n >> 8 & 255) + .0722 * f(n & 255); };
const contraste = (a, b) => { const [x, y] = [luzDe(a), luzDe(b)].sort((p, q) => q - p); return (x + .05) / (y + .05); };
const tinte = (a, b, f) => '#' + [16, 8, 0].map(s => Math.round(lerp(parseInt(a.slice(1), 16) >> s & 255, parseInt(b.slice(1), 16) >> s & 255, f)).toString(16).padStart(2, '0')).join('');
/* el cartón es del color de la etiqueta; si la letra no se lee bien encima, se oscurece (o se aclara) lo justo */
function funda([c, i]) { if (contraste(c, i) < 5.6) { if (luzDe(c) < .3 && luzDe(i) < .2) i = '#fbf0dc'; const a = luzDe(i) > .4 ? '#000000' : '#ffffff'; for (let k = 0; k < 14 && contraste(c, i) < 5.6; k++) c = tinte(c, a, .06); } return [c, i]; }
const limpio = x => String(x || '').normalize('NFD').replace(/\p{M}/gu, '').toLowerCase();
const nombreLista = (id, n) => id === 'likes' ? t('likes') : id === 'historial' || id === 'x:historial' ? t('historial') : id === 'mac:sueltas' ? t('vnSueltas') : n;
/* los discos de la Biblioteca toman el color de su carátula de verdad (se calcula una vez y se guarda) */
async function colorDeFoto(url) {
  const r = await fetch(url); if (!r.ok) throw 0; const im = await createImageBitmap(await r.blob()), c = document.createElement('canvas'); c.width = c.height = 28; const g = c.getContext('2d', { willReadFrequently: true }); g.drawImage(im, 0, 0, 28, 28); im.close?.();
  const p = g.getImageData(0, 0, 28, 28).data, cubos = new Map(); for (let i = 0; i < p.length; i += 4) { const [a, b, d] = [p[i], p[i + 1], p[i + 2]], k = (a >> 5) << 6 | (b >> 5) << 3 | d >> 5, x = cubos.get(k) || [0, 0, 0, 0], M = Math.max(a, b, d), m = Math.min(a, b, d), peso = 1 + 2.2 * (M ? (M - m) / M : 0) * (M / 255); x[0] += a * peso; x[1] += b * peso; x[2] += d * peso; x[3] += peso; cubos.set(k, x); }
  const x = [...cubos.values()].sort((a, b) => b[3] - a[3])[0], h = '#' + x.slice(0, 3).map(v => Math.round(v / x[3]).toString(16).padStart(2, '0')).join(''); return luzDe(h) > .3 ? [h, '#17120d'] : [luzDe(h) < .006 ? tinte(h, '#ffffff', .07) : h, '#f6ecda'];
}
const tonosMac = new Map(); try { for (const [k, v] of Object.entries(JSON.parse(leer('dpTonosMac', '{}')))) tonosMac.set(k, v); } catch (_) { }

class Lista {
  constructor(P) {
    this.P = P; this.on = false; this.tab = 'disco'; this.en = null; this.q = ''; this.n = 0; const el = this.el = document.createElement('div'); el.className = 'tl'; el.id = 'tdLista'; el.hidden = true; el.setAttribute('role', 'dialog');
    el.innerHTML = `<div class="tl-m"><div class="tl-tabs" role="tablist">${['disco', 'playlists', 'biblioteca'].map(k => `<button type="button" role="tab" data-tltab="${k}" id="tl-${k}" aria-controls="tlCu"></button>`).join('')}</div><label class="tl-bus">${svg('<circle cx="11" cy="11" r="6.5"/><path d="m16 16 4.5 4.5"/>', 18)}<input type="search" enterkeyhint="go" autocapitalize="off" autocomplete="off" spellcheck="false"></label></div><div class="tl-cu" id="tlCu" role="tabpanel" tabindex="-1"></div>`;
    P.el.insertBefore(el, P.e.aviso); this.cu = el.querySelector('.tl-cu'); this.inp = el.querySelector('input'); this.ob = new IntersectionObserver(es => es.forEach(e => e.isIntersecting && this.llena(e.target)), { root: this.cu, rootMargin: '700px 0px' });
    el.addEventListener('click', e => {
      const b = e.target.closest('button'); if (!b) return; if (b.dataset.tltab) { this.abreTab(b.dataset.tltab); return; } if (b.dataset.tlatras != null) { const id = this.en; this.en = null; this.pinta().then(() => this.cu.querySelector(`[data-tlid="${CSS.escape(id)}"]`)?.scrollIntoView({ block: 'center' })); return; }
      if (b.dataset.tlid) { this.en = b.dataset.tlid; this.limpia(); this.pinta(); return; } if (b.dataset.k != null) this.toca(+b.dataset.k); else if (b.dataset.r != null) this.tocaHallada(this.halladas[+b.dataset.r]);
    });
    this.inp.addEventListener('input', () => { this.q = this.inp.value.trim(); clearTimeout(this.tq); this.tq = setTimeout(() => this.pinta(), this.tab === 'disco' || this.en ? 60 : 190); });
    this.inp.addEventListener('keydown', e => { if (e.key === 'Enter') { e.preventDefault(); this.cu.querySelector('[data-k],[data-r],[data-tlid]')?.click(); this.inp.blur(); } else if (e.key === 'ArrowDown') { e.preventDefault(); this.cu.querySelector('button')?.focus(); } });
  }
  /* ---- abrir y cerrar ---- */
  mide() {
    const P = this.P, m = P.m, s = this.el.style, h = P.e.cab.getBoundingClientRect(), o = P.e.onda.getBoundingClientRect(), W = innerWidth, H = innerHeight, ar = h.bottom + 10; let ab = H - o.top + 14; if (H - ar - ab < 250) ab = 14;
    s.top = ar + 'px'; s.bottom = ab + 'px'; if (m.ancho) { s.left = m.iz - 13 + 'px'; s.width = Math.max(320, Math.min(470, m.w + 26)) + 'px'; } else { const w = Math.min(W - 20, 660); s.left = (W - w) / 2 + 'px'; s.width = w + 'px'; }
  }
  idioma() {
    this.el.setAttribute('aria-label', t('vnCanciones')); const x = { disco: t('vnEsteDisco'), playlists: t('playlists'), biblioteca: t('biblioteca') }; for (const b of this.el.querySelectorAll('[data-tltab]')) b.textContent = x[b.dataset.tltab];
  }
  alterna(foco) { this.on ? this.cierra(true) : this.abre(foco); }
  abre(foco) {
    if (this.on || !this.P.d) return; this.on = true; clearTimeout(this.tc); this.idioma(); this.mide(); this.el.hidden = false; this.P.e.lista.setAttribute('aria-expanded', 'true'); this.P.el.classList.add('td-conlista'); this.tab = 'disco'; this.en = null; this.limpia(); this.el.offsetWidth; this.el.classList.add('on'); if (foco === 'busca') this.inp.focus({ preventScroll: true }); this.pinta().then(() => { if (foco && foco !== 'busca') (this.cu.querySelector('[aria-current]') || this.cu.querySelector('button'))?.focus({ preventScroll: true }); });
  }
  cierra(foco) { if (!this.on) return; this.on = false; this.n++; const den = this.el.contains(document.activeElement); this.el.classList.remove('on'); this.P.el.classList.remove('td-conlista'); this.P.e.lista.setAttribute('aria-expanded', 'false'); if (den) (foco ? this.P.e.lista : this.P.el).focus({ preventScroll: true }); this.tc = setTimeout(() => { this.el.hidden = true; this.cu.textContent = ''; this.ob.disconnect(); }, calma.matches ? 0 : 300); }
  limpia() { this.q = this.inp.value = ''; }
  abreTab(k) { if (this.tab === k && !this.en && !this.q) return; this.tab = k; this.en = null; this.limpia(); this.pinta(); }
  /* ---- de dónde salen las canciones ---- */
  async trae(id) {
    if (/^mac:/.test(id)) { const c = (await this.carpetas()).find(x => x.id === id); return c ? c.videos : []; }
    const r = await (id === 'likes' || id === 'historial' ? api('/api/mio/' + id) : api('/api/playlists/' + id).then(l => l.videos)).catch(() => null); return Array.isArray(r) ? r : [];
  }
  async carpetas() { const r = await api('/api/archivos').catch(() => null); if (Array.isArray(r)) this.mac = r; return this.mac || []; }
  async disco() {                                       // las canciones del disco que está sonando, con todos sus lados
    const q = cola.items, i = cola.i, v = q[i]; if (!v) return null; const pl = v.pl, inf = pl && cola.pls?.[pl];
    if (inf && !inf.m && !v.auto && !/^x:/.test(pl)) { const vs = await this.trae(pl); if (vs.length) return { id: pl, nombre: inf.n, vs }; }
    let a = i, b = i; const va = x => !!x.auto === !!v.auto && (x.pl || null) === (v.pl || null); while (a > 0 && va(q[a - 1])) a--; while (b < q.length - 1 && va(q[b + 1])) b++;
    if (!v.auto && !pl) { a = 0; b = q.length - 1; }    // lo que fue poniendo a mano: la cola entera
    return { id: pl || (v.auto ? 'mix' : 'cola'), nombre: this.P.d.nombre, vs: q.slice(a, b + 1), k0: a };
  }
  actual(d) {                                           // en qué puesto de esta lista va la aguja
    const v = cola.items[cola.i]; if (!v) return -1; if (d.k0 != null) return cola.i - d.k0; if (v.pl === d.id && !cola.pls?.[v.pl]?.m && d.vs[v.pk]?.id === v.id) return v.pk; return v.pl === d.id ? d.vs.findIndex(x => x.id === v.id) : -1;
  }
  /* ---- lo que se ve ---- */
  async pinta() {
    const n = ++this.n; for (const b of this.el.querySelectorAll('[data-tltab]')) b.setAttribute('aria-selected', b.dataset.tltab === this.tab); this.inp.placeholder = t(this.tab === 'disco' ? 'vnBuscarDisco' : this.en ? 'vnBuscarAqui' : 'vnBuscarTodo'); this.inp.setAttribute('aria-label', this.inp.placeholder); this.cu.setAttribute('aria-labelledby', 'tl-' + this.tab);
    if (this.tab === 'disco') { const d = await this.disco(); if (n === this.n && d) this.hoja(d); return; }
    if (this.en) { const id = this.en, vs = await this.trae(id); if (n !== this.n) return; const l = this.tab === 'biblioteca' ? (this.mac || []).find(x => x.id === id) : st.playlists.find(x => x.id === id); this.hoja({ id, nombre: nombreLista(id, l?.nombre), sub: l?.artista, vs }, true); return; }
    if (this.q) { const q = this.q, r = await api('/api/vinilos/buscar?q=' + encodeURIComponent(q)).catch(() => []); if (n === this.n) this.hallazgos(Array.isArray(r) ? r : []); return; }
    const p = await this.pila(); if (n !== this.n) return; this.d = null; this.ob.disconnect(); this.cu.innerHTML = p.length ? `<div class="tl-pila">${this.lomos(p)}</div>` : `<p class="tl-nada">${t(this.tab === 'biblioteca' ? 'sinDesc' : 'vnVacia')}</p>`; this.cu.scrollTop = 0; this.colores();
  }
  async pila() {
    if (this.tab === 'biblioteca') return (await this.carpetas()).map(c => ({ id: c.id, nombre: nombreLista(c.id, c.nombre), sub: c.artista, total: c.videos.length, foto: c.portada }));
    const h = await this.trae('historial'), lk = st.likes.size; return [...(lk ? [{ id: 'likes', nombre: t('likes'), total: lk }] : []), ...st.playlists.filter(l => l.total).map(l => ({ id: l.id, nombre: l.nombre, total: l.total })), ...(h.length ? [{ id: 'historial', nombre: t('historial'), total: h.length }] : [])];
  }
  lomos(p) {
    const on = cola.items[cola.i]?.pl; return p.map(l => { const [c, i] = funda(tonoDe(l.id, l.nombre)), r = revuelto(l.id); return `<button type="button" class="tl-lomo" data-tlid="${esc(l.id)}"${l.foto ? ` data-foto="${esc(l.foto)}"` : ''}${on === l.id ? ' aria-current="true"' : ''} style="--c:${c};--i:${i};--x:${r % 7}px;--g:${(r >> 4) % 200}px"><b>${esc(l.nombre)}</b>${l.sub ? `<em>${esc(l.sub)}</em>` : ''}<small>${l.total}</small></button>`; }).join('');
  }
  async colores() {                                     // el color de cada lomo de la Biblioteca, sacado de su carátula
    const bs = [...this.cu.querySelectorAll('[data-foto]')].filter(b => !tonosMac.has(b.dataset.tlid)); let hay = false; for (const b of bs) { try { const c = await colorDeFoto(b.dataset.foto); tonosMac.set(b.dataset.tlid, c); hay = true; if (b.isConnected) { const [x, y] = funda(c); b.style.setProperty('--c', x); b.style.setProperty('--i', y); } } catch (_) { b.removeAttribute('data-foto'); } } if (hay) guardar('dpTonosMac', JSON.stringify(Object.fromEntries(tonosMac)));
  }
  fila(v, k, act, extra) { const x = tema(v), s = [x.a, extra].filter(Boolean).join(' · '); return `<li><button type="button" ${extra != null ? 'data-r' : 'data-k'}="${k}"${act ? ' aria-current="true"' : ''}><i>${act ? '<span class="eq-anim"><i></i><i></i><i></i></span>' : extra != null ? '' : k + 1}</i><span><b>${esc(x.t)}${x.v ? ` <u>${esc(x.v)}</u>` : ''}</b><small>${esc(s) || '&nbsp;'}</small></span><time>${v.duracion ? dur(v.duracion) : ''}</time></button></li>`; }
  /* la hoja impresa: un tramo por lado, que se escribe cuando está por verse (hay listas de miles) */
  hoja(d, atras) {
    this.d = d; this.ob.disconnect(); const act = this.actual(d), N = d.vs.length, tot = d.vs.reduce((a, v) => a + (+v.duracion || 0), 0), [c, i] = funda(tonoDe(d.id === 'cola' ? this.P.d.id : d.id, d.nombre)), cab = atras ? `<header class="tl-t"><button type="button" class="tl-at" data-tlatras aria-label="${esc(t('atras'))}">${svg(I.izq, 20)}</button><div><b>${esc(d.nombre)}</b><small>${esc([d.sub, textoCanciones(N), tot ? largo(tot) : ''].filter(Boolean).join(' · '))}</small></div></header>` : '';
    let cuerpo; if (this.q) { const w = limpio(this.q).split(/\s+/).filter(Boolean), r = []; for (let k = 0; k < N && r.length < 300; k++) { const x = limpio(d.vs[k].titulo + ' ' + d.vs[k].canal); if (w.every(y => x.includes(y))) r.push(k); } cuerpo = r.length ? `<section class="tl-s"><ol>${r.map(k => this.fila(d.vs[k], k, k === act)).join('')}</ol></section>` : `<p class="tl-nada">${t('vnNada', esc(this.q))}</p>`; }
    else { const [l, por] = d.k0 == null ? porLado(N) : [1, N], pt = l > 1 ? 1 : 0, TR = pt ? por : 60; cuerpo = ''; for (let a = 0; a < N; a += TR) { const b = Math.min(N, a + TR); cuerpo += `<section class="tl-s" data-a="${a}" data-b="${b}" data-l="${pt ? a / por + 1 : 0}" style="height:${(b - a) * FILA + (pt ? TITULO : 0)}px"></section>`; } if (!N) cuerpo = `<p class="tl-nada">${t('plVacia')}</p>`; }
    const antes = this.cu.scrollTop, misma = this.dib === d.id + '|' + N + '|' + this.q; this.dib = d.id + '|' + N + '|' + this.q; this.cu.innerHTML = `<div class="tl-hoja" style="--c:${c};--i:${i}">${cab}<div class="tl-pap">${cuerpo}</div></div>`; const ss = [...this.cu.querySelectorAll('[data-a]')]; this.act = act;
    if (this.q) { this.cu.scrollTop = 0; return; } const s = act >= 0 && ss.find(x => +x.dataset.b > act); if (misma) this.cu.scrollTop = antes; else if (s && act > 3) this.cu.scrollTop = Math.max(0, s.offsetTop + (+s.dataset.l ? TITULO : 0) + (act - s.dataset.a) * FILA - this.cu.clientHeight * .36); else this.cu.scrollTop = 0;
    const y = this.cu.scrollTop, h = this.cu.clientHeight; for (const x of ss) if (x.offsetTop < y + h + 300 && x.offsetTop + x.offsetHeight > y - 300) this.llena(x); else this.ob.observe(x);
  }
  llena(s) { if (s.dataset.ok || !this.d) return; s.dataset.ok = 1; this.ob.unobserve(s); const a = +s.dataset.a, b = +s.dataset.b, l = +s.dataset.l; let h = ''; for (let k = a; k < b; k++) h += this.fila(this.d.vs[k], k, k === this.act); s.innerHTML = (l ? `<h3>${t('vnLado', l)}</h3>` : '') + `<ol>${h}</ol>`; }
  hallazgos(r) {
    this.d = null; this.ob.disconnect(); this.halladas = r; const w = limpio(this.q).split(/\s+/); this.pila().then(p => {
      const ls = p.filter(l => { const x = limpio(l.nombre + ' ' + (l.sub || '')); return w.every(y => x.includes(y)); }).slice(0, 6); this.cu.innerHTML = (ls.length ? `<div class="tl-pila">${this.lomos(ls)}</div>` : '') + (r.length ? `<div class="tl-hoja" style="--c:#e9e1cf;--i:#1b1712"><div class="tl-pap"><section class="tl-s"><ol>${r.map((x, k) => this.fila(x.v, k, x.v.id === enModal?.id, nombreLista(x.l, x.nombre) || '')).join('')}</ol></section></div></div>` : ls.length ? '' : `<p class="tl-nada">${t('vnNada', esc(this.q))}</p>`); this.cu.scrollTop = 0; this.colores();
    });
  }
  /* ---- poner la aguja donde dijo ---- */
  toca(k) {
    const d = this.d, P = this.P, v = d && d.vs[k]; if (!v || P.vuelo) return; if (d.k0 != null) this.va(d.k0 + k); else { const j = cola.items[cola.i]?.pl === d.id && !cola.pls?.[d.id]?.m ? cola.items.findIndex(x => x.pl === d.id && x.pk === k && x.id === v.id) : -1; j >= 0 ? this.va(j) : this.pon(d, k); }
    if (!P.m.ancho) this.cierra();
  }
  async tocaHallada(r) { if (!r || this.P.vuelo) return; const vs = await this.trae(r.l), k = vs[r.k]?.id === r.v.id ? r.k : vs.findIndex(x => x.id === r.v.id); if (k < 0) return; this.pon({ id: r.l, nombre: nombreLista(r.l, r.nombre), vs }, k); if (!this.P.m.ancho) this.cierra(); }
  va(j) { const P = this.P, i = j - P.d.k0; if (i >= 0 && i < P.d.cs.length) { P.salta(i, 0); return; } P.finRampa(); P.ret = null; P.obj = null; P.viaje = true; tocarIndice(j); P.sucio = true; }
  pon(d, k) {
    const P = this.P, id = d.id === 'historial' ? 'x:historial' : d.id; apunta(true); P.finRampa(); P.ret = null; P.obj = null; const v = d.vs[k]; entrarEn = { id: v.id, seg: 0, t: Date.now() }; tocarLista(d.vs, k, false, { id, nombre: d.nombre, plato: true }); P.sucio = true; if (this.on && P.m.ancho) { this.tab = 'disco'; this.en = null; this.limpia(); this.dib = ''; }
  }
  /* cambió la canción: se corre la marca; si cambió el disco, se escribe la hoja nueva */
  alCambiar() {
    if (!this.on) return; const d = this.d, v = cola.items[cola.i]; if (this.tab === 'disco' && (!d || d.k0 != null || v?.pl !== d.id || cola.pls?.[v.pl]?.m)) { clearTimeout(this.ta); this.ta = setTimeout(() => this.on && this.tab === 'disco' && this.pinta(), 40); return; }
    if (!d) { for (const b of this.cu.querySelectorAll('.tl-lomo')) b.dataset.tlid === v?.pl ? b.setAttribute('aria-current', 'true') : b.removeAttribute('aria-current'); return; }
    const a = this.actual(d); if (a === this.act) return; const cam = (k, si) => { const b = this.cu.querySelector(`[data-k="${k}"]`); if (b) b.parentElement.outerHTML = this.fila(d.vs[k], k, si); }; const fo = this.cu.contains(document.activeElement) ? document.activeElement.dataset.k : null, viejo = this.act; this.act = a; if (viejo >= 0) cam(viejo, false); if (a >= 0) cam(a, true); if (fo != null) this.cu.querySelector(`[data-k="${fo}"]`)?.focus({ preventScroll: true });
  }
  /* flechas, Escape y "/" */
  tecla(ev) {
    const f = document.activeElement, k = ev.key; if (k === 'Escape' && this.on) { ev.preventDefault(); ev.stopPropagation(); if (this.q) { this.limpia(); this.pinta(); this.inp.focus(); } else this.cierra(true); return true; }
    if (k === '/' && !ev.shiftKey && !/^(input|textarea)$/i.test(f?.tagName || '')) { ev.preventDefault(); ev.stopPropagation(); this.on ? this.inp.focus() : this.abre('busca'); return true; }
    if (this.on && this.cu.contains(f) && /^(ArrowDown|ArrowUp|Home|End)$/.test(k)) {
      ev.preventDefault(); ev.stopPropagation(); let bs = [...this.cu.querySelectorAll('button')], i = bs.indexOf(f) + (k === 'ArrowDown' ? 1 : k === 'ArrowUp' ? -1 : 0); if (k === 'ArrowUp' && i < 0) { this.inp.focus(); return true; }
      if (k === 'Home' || k === 'End') { const s = [...this.cu.querySelectorAll('[data-a]')]; if (s.length) this.llena(k === 'Home' ? s[0] : s.at(-1)); bs = [...this.cu.querySelectorAll('button')]; i = k === 'Home' ? 0 : bs.length - 1; } bs[Math.max(0, Math.min(bs.length - 1, i))]?.focus({ preventScroll: true }); document.activeElement.scrollIntoView({ block: 'nearest' }); return true;
    }
    return false;
  }
}

/* =====================================================================
   6. La pared: cada playlist es un disco colgado de un clavo
   ===================================================================== */
const marcas = () => { try { return JSON.parse(leer('dpDiscos', '{}')) || {}; } catch (_) { return {}; } };
/* Recuerda dónde quedó cada disco, para seguir desde ahí */
let apunto = 0;
function apunta(ya) {
  const v = cola.items[cola.i], n = Date.now(); if (!enModal || !v || !v.pl || v.id !== enModal.id || $('#cargando').classList.contains('on') || cola.pls?.[v.pl]?.m || /^x:/.test(v.pl) || !ya && n - apunto < 5000) return; const s = Math.floor(M().currentTime || 0); if (!s && !v.pk) return;
  apunto = n; const g = marcas(); g[v.pl] = { v: v.id, k: v.pk || 0, s, t: n }; const ks = Object.keys(g); if (ks.length > 90) ks.sort((a, b) => g[a].t - g[b].t).slice(0, ks.length - 90).forEach(k => delete g[k]); guardar('dpDiscos', JSON.stringify(g));
}
const horas = s => s >= 36000 ? Math.round(s / 3600) + ' h' : largo(s), cuantosDiscos = n => n === 1 ? t('vnDisco1') : t('vnDiscos', n);
const enElPlato = () => enModal && cola.items[cola.i]?.pl || null;
class Pared {
  constructor() {
    this.cv = document.createElement('canvas'); this.cv.className = 'pa-cv'; this.cv.setAttribute('aria-hidden', 'true'); this.D = []; this.sel = null; this.hov = null; this.listas = new Map(); this.lados = {};
    this.L = new Lienzo(this.cv, l => { this.pd = l.programa(DISCO); this.pm = l.programa(MURO); this.yeso = this.haceYeso(l); for (const d of this.D) d.t1 = d.t2 = null; this.despierta(); });
    addEventListener('scroll', () => { if (this.viva) { this.tScroll = performance.now(); this.despierta(); } }, { passive: true });
    addEventListener('resize', () => { if (this.viva) { this.mide(); this.ficha(true); } });
    new MutationObserver(() => this.despierta()).observe(document.documentElement, { attributes: true, attributeFilter: ['data-tema'] });
    this.ro = new ResizeObserver(() => { if (this.viva) { this.mide(); this.ficha(true); } });
  }
  get viva() { return this.cv.isConnected && vista === 'vinilos'; }
  haceYeso(l) {                                         // la textura del yeso se calcula una sola vez
    const g = l.g, N = 1024, p = l.programa(YESO), tx = l.textura(null, N, N, { repite: true }), fb = g.createFramebuffer(); g.bindFramebuffer(g.FRAMEBUFFER, fb); g.framebufferTexture2D(g.FRAMEBUFFER, g.COLOR_ATTACHMENT0, g.TEXTURE_2D, tx, 0);
    g.viewport(0, 0, N, N); g.disable(g.BLEND); l.usa(p).pon({ uLado: N }).tri(); g.bindFramebuffer(g.FRAMEBUFFER, null); g.deleteFramebuffer(fb); g.activeTexture(g.TEXTURE7); g.bindTexture(g.TEXTURE_2D, tx); g.generateMipmap(g.TEXTURE_2D); g.texParameteri(g.TEXTURE_2D, g.TEXTURE_MIN_FILTER, g.LINEAR_MIPMAP_LINEAR); return tx;
  }
  /* ---- la vista ---- */
  async entra() {
    marcar('vinilos'); traePiezas(); alista(); if (!this.D.length) esqueleto(); const d = await api('/api/vinilos').catch(() => null); if (vista !== 'vinilos') return; await letras(); if (vista !== 'vinilos') return;
    if (!Array.isArray(d)) { pintar(`<h1 class="tit">${t('vnVinilos')}</h1><p class="vacio">${t('vnSinDatos')}</p>`, t('vnVinilos')); return; }
    const viejos = new Map(this.D.map(x => [x.id, x])); this.listas.clear();
    this.D = d.map(x => { const nombre = x.id === 'likes' ? t('likes') : x.nombre, m = numero(nombre), f = nombre + x.total + x.dur + lang + x.c.map(c => c[1] ? c[1].slice(0, 8) : '').join(), v = viejos.get(x.id), o = { ...x, nombre, num: m && m.serie ? m : null, tono: tonoDe(x.id, nombre), f, giro0: ((revuelto(x.id) % 15) - 7) * GR, al: 0, vg: 0, ent: 0 }; o.giro = o.giro0; if (v && v.f === f) { o.t1 = v.t1; o.t2 = v.t2; o.ent = v.ent; o.x = v.x; o.y = v.y; o.R = v.R; } else if (v) this.L.suelta(v.t1, v.t2); viejos.delete(x.id); return o; });
    for (const v of viejos.values()) this.L.suelta(v.t1, v.t2); this.agrupa(); const on = enElPlato(), g = marcas(), ult = Object.keys(g).filter(k => this.D.some(x => x.id === k)).sort((a, b) => g[b].t - g[a].t)[0];
    if (!this.D.some(x => x.id === this.sel)) this.sel = (this.D.find(x => x.id === on) || this.D.find(x => x.id === ult) || this.S[0]?.ds[0])?.id ?? null;
    if (this.D.length) pintar(this.html(), t('vnVinilos')); else { pintar(`<h1 class="tit">${t('vnVinilos')}</h1><p class="vacio">${t('vnVacia')}<br><button class="btn pri" type="button" data-crearpl>${t('nuevaPl')}</button></p>`, t('vnVinilos')); return; }
    const m = $('#main'); m.classList.add('con-pared'); m.prepend(this.cv); this.ro.disconnect(); this.ro.observe(m); this.enlaza(); this.mide(true); this.ficha(); this.estado();
  }
  /* series numeradas (SO&SO…) juntas y en orden; después, las demás */
  agrupa() {
    const S = new Map(), otras = []; for (const d of this.D) if (d.num) { const k = claveSerie(d.num.serie); S.has(k) ? S.get(k).push(d) : S.set(k, [d]); }
    this.S = []; for (const [k, ds] of S) if (ds.length >= 3) { const n = {}; ds.forEach(d => { n[d.num.serie] = (n[d.num.serie] || 0) + 1; }); this.S.push({ k, num: true, nombre: Object.keys(n).sort((a, b) => n[b] - n[a])[0], ds }); }
    this.S.sort((a, b) => b.ds.length - a.ds.length); const ya = new Set(this.S.flatMap(s => s.ds)); this.D.forEach(d => { if (!ya.has(d)) otras.push(d); }); otras.sort((a, b) => (b.id === 'likes') - (a.id === 'likes')); if (otras.length) this.S.push({ k: 'otras', nombre: this.S.length ? t('vnMasDiscos') : t('vnTusDiscos'), ds: otras });
    this.orden = leer('dpVinOrden', 'numero'); this.S.forEach(s => this.ordena(s));
  }
  ordena(s) { if (s.num) s.ds.sort((a, b) => this.orden === 'bajo' ? (b.bajo ?? -1) - (a.bajo ?? -1) || a.num.n - b.num.n : a.num.n - b.num.n); }
  html() {
    const seg = (k, x) => `<button type="button" data-paorden="${k}" aria-pressed="${this.orden === k}">${t(x)}</button>`;
    return `<h1 class="vh">${t('vnVinilos')}</h1><div class="pa"><aside class="pa-f" id="paF" aria-label="${esc(t('vnElegido'))}"></aside><div class="pa-m">${this.S.map((s, i) => `<section class="pa-s"><header class="pa-h"><div><h2>${esc(s.nombre)}</h2><p>${cuantosDiscos(s.ds.length)} · ${textoCanciones(s.ds.reduce((a, d) => a + d.total, 0))} · ${horas(s.ds.reduce((a, d) => a + d.dur, 0))}</p></div>${s.num && s.ds.some(d => d.bajo != null) ? `<div class="segm" role="group" aria-label="${esc(t('vnOrdenar'))}">${seg('numero', 'vnPorNumero')}${seg('bajo', 'vnConMasBajo')}</div>` : ''}</header><div class="pa-g${s.num ? ' pa-serie' : ''}" data-pas="${i}">${this.rejilla(s)}</div></section>`).join('')}</div></div>`;
  }
  rejilla(s) { return s.ds.map(d => `<button class="pa-d" type="button" data-pad="${esc(d.id)}" aria-pressed="false" aria-label="${esc(d.nombre + ', ' + textoCanciones(d.total))}"><span class="pa-o"><span class="pa-e">${d.num && s.num ? `<b>${d.num.tx.padStart(3, '0')}</b>` : ''}<i class="eq-anim"><i></i><i></i><i></i></i><small>${t('vnEnPlato')}</small></span></span>${s.num ? '' : `<span class="pa-c"><b>${esc(d.nombre)}</b><small>${textoCanciones(d.total)}</small></span>`}</button>`).join(''); }
  enlaza() {
    const r = $('#main .pa'); this.el = new Map([...r.querySelectorAll('.pa-d')].map(b => [b.dataset.pad, b])); const de = e => e.target.closest?.('.pa-d')?.dataset.pad;
    r.addEventListener('pointerover', e => { if (e.pointerType !== 'touch') { const k = de(e) || null; if (k !== this.hov) { this.hov = k; this.despierta(); } } }); r.addEventListener('pointerleave', () => { this.hov = null; this.despierta(); });
    r.addEventListener('focusin', e => { const k = de(e); this.foco = k && e.target.matches(':focus-visible') ? k : null; this.despierta(); }); r.addEventListener('focusout', () => { this.foco = null; this.despierta(); });
    r.addEventListener('pointerdown', e => { const k = de(e); if (k) this.lista(this.busca(k)); });
    r.addEventListener('click', e => {
      const k = de(e), b = e.target.closest('[data-paorden],[data-pai],[data-papon],[data-palado]'); if (k) { this.conFicha && this.sel !== k ? this.elige(k) : this.pon(k); return; } if (!b) return;
      if (b.dataset.paorden) this.reordena(b.dataset.paorden); else if (b.dataset.pai != null) this.pon(this.sel, +b.dataset.pai); else if (b.dataset.palado) { this.lados[this.sel] = (this.lados[this.sel] ?? 0) + +b.dataset.palado; this.ficha(); $(`#paF [data-palado="${b.dataset.palado}"]`)?.focus(); } else this.pon(this.sel);
    });
  }
  busca(id) { return this.D.find(d => d.id === id); }
  elige(k) { this.sel = k; this.ficha(); this.estado(); }
  reordena(o) {
    if (o === this.orden) return; this.orden = o; guardar('dpVinOrden', o); $$('#main [data-paorden]').forEach(b => b.setAttribute('aria-pressed', b.dataset.paorden === o)); const n = performance.now();
    this.S.forEach((s, i) => { if (!s.num) return; this.ordena(s); const g = $(`#main [data-pas="${i}"]`); s.ds.forEach(d => g.append(this.el.get(d.id))); }); const de = new Map(this.D.map(d => [d, [d.x, d.y, d.R]])); this.mide();
    if (!calma.matches) this.S.forEach(s => s.num && s.ds.forEach((d, i) => { const [x, y, R] = de.get(d); if (Math.hypot(x - d.x, y - d.y) > 2) d.an = { x, y, R, t0: n + i * 12, dur: 760 }; })); this.despierta();
  }
  /* ---- lo que dice de cada disco (a la izquierda, en pantallas anchas) ---- */
  get conFicha() { const f = $('#paF'); return !!f && f.offsetWidth > 0; }
  async lista(d) {                                      // las canciones de la playlist, una sola vez
    if (!d) return []; if (!this.listas.has(d.id)) this.listas.set(d.id, (d.id === 'likes' ? api('/api/mio/likes') : api('/api/playlists/' + d.id).then(l => l.videos)).then(v => { if (!Array.isArray(v)) throw 0; return v; }).catch(() => { this.listas.delete(d.id); return []; })); return this.listas.get(d.id);
  }
  marca(d, vs) { const g = marcas()[d.id]; if (!g) return null; let i = vs.findIndex((v, k) => k === g.k && v.id === g.v); if (i < 0) i = vs.findIndex(v => v.id === g.v); if (i < 0 || !i && g.s < 20 || i === vs.length - 1 && vs[i].duracion && g.s > vs[i].duracion - 15) return null; return { i, s: g.s }; }
  async ficha(solo) {
    const f = $('#paF'), d = this.busca(this.sel); if (!f || !d || !this.conFicha) return; const k = d.id + f.clientWidth + 'x' + f.clientHeight; if (solo && f.dataset.k === k) return; f.dataset.k = k; const vs = await this.lista(d); if (!f.isConnected || this.sel !== d.id) return;
    const [n, por] = [d.lados, Math.ceil(d.total / d.lados)], g = this.marca(d, vs), l = n > 1 ? Math.min(n - 1, Math.max(0, this.lados[d.id] ?? (g ? Math.floor(g.i / por) : 0))) : 0, a = l * por, sue = enElPlato() === d.id, va = n > 1 && this.lados[d.id] != null && g && Math.floor(g.i / por) !== l ? null : g; if (n > 1) this.lados[d.id] = l;
    const alto = f.clientHeight, base = (d.num ? 296 : 330) + (n > 1 ? 52 : 0) + 84, caben = Math.max(3, Math.floor((alto - base) / 32)), lado = vs.slice(a, a + por), hay = lado.length <= caben ? lado.length : caben - 1, act = sue ? enModal.id : va && vs[va.i].id;
    f.innerHTML = (d.num ? `<p class="pa-num">${esc(d.num.tx.padStart(3, '0'))}</p>` : '<p class="pa-nom"></p>') + `<p class="pa-dat">${d.num ? `<strong>${esc(d.num.serie)}</strong>` : ''}<span>${textoCanciones(d.total)}${d.dur ? ' · ' + horas(d.dur) : ''}${d.bajo != null ? ' · ' + t('vnBajo', d.bajo) : ''}</span></p>`
      + (n > 1 ? `<div class="pa-lado"><button class="ico" type="button" data-palado="-1" aria-label="${esc(t('vnLadoAntes'))}"${l ? '' : ' disabled'}>${svg(I.izq, 18)}</button><span>${ladoTx([l + 1, n])}</span><button class="ico" type="button" data-palado="1" aria-label="${esc(t('vnLadoDespues'))}"${l < n - 1 ? '' : ' disabled'}>${svg(I.der, 18)}</button></div>` : '')
      + `<ol class="pa-l">${lado.slice(0, hay).map((v, k) => { const x = tema(v); return `<li><button type="button" data-pai="${a + k}"${v.id === act ? ' aria-current="true"' : ''} title="${esc(v.titulo)}"><b>${esc(x.t)}${x.v ? ` <i>(${esc(x.v)})</i>` : ''}</b><span>${esc(x.a)}</span></button></li>`; }).join('')}${lado.length > hay ? `<li class="pa-mas">${t('vnYMas', lado.length - hay)}</li>` : ''}</ol>`
      + `<button class="btn pri pa-pon" type="button" data-papon>${svg(I.play, 18, 'currentColor')} <span>${sue ? t('vnVolverPlato') : va ? t('vnSeguir') : t('vnPoner')}</span></button>`;
    if (!d.num) { const e = f.querySelector('.pa-nom'); encaja(e, d.nombre, f.clientWidth, 236, 150, 4, 26); }
  }
  /* cuál está en el plato y cuál está elegido */
  estado() {
    if (!this.viva || !this.el) return; const on = enElPlato(), cam = on !== this.on; for (const [k, b] of this.el) { b.classList.toggle('pa-fuera', k === on); b.setAttribute('aria-pressed', this.conFicha && k === this.sel); }
    if (cam) { const v = this.on && this.busca(this.on); if (v && v.x != null && !calma.matches && this.on !== undefined) { const r = this.r0 || $('#main').getBoundingClientRect(), p = this.pip; const o = p ? { x: p.x - r.left, y: p.y - r.top, R: p.R } : { x: v.x, y: v.y, R: v.R * 1.25 }; v.an = { ...o, t0: performance.now(), dur: 760, sube: 1 }; } this.on = on; }
    if (this.conFicha && (cam || this.vid !== (enModal && enModal.id) && this.sel === on)) this.ficha(); this.vid = enModal && enModal.id;
    const a = $('#pipArt').getBoundingClientRect(); this.pip = a.width ? { x: a.left + a.width / 2, y: a.top + a.height / 2, R: a.height / 2 } : null; $('#main .pa')?.classList.toggle('pa-quieto', !enModal || M().paused); this.despierta();
  }
  /* ---- poner un disco ---- */
  async pon(k, i = null) {
    const d = this.busca(k); if (!d || this.yendo) return; const sue = enElPlato() === k; if (sue && i == null && enModal) { API.abre(API.mini()); return; } this.yendo = true; const vuelta = conFoco();
    try {
      const vs = await this.lista(d); if (!vs.length) { toast(t(sinMac || !navigator.onLine ? 'noOffline' : 'plVacia')); return; } const por = Math.ceil(d.total / d.lados), l = this.conFicha ? this.lados[k] : null, g = this.marca(d, vs); let ini = i, s = 0;
      if (i == null) { if (g && (l == null || Math.floor(g.i / por) === l)) { ini = g.i; s = g.s; } else ini = (l || 0) * por; }
      const r = $('#main').getBoundingClientRect(), v = vs[ini]; if (s) entrarEn = { id: v.id, seg: s, t: Date.now() }; const desde = this.viva && !sue && d.x != null ? { x: d.x + r.left, y: d.y + r.top, R: d.R, giro: d.giro, luz: this.luz(d.x, d.y, d.R), nuevo: true } : { ...(API.mini() || {}), nuevo: true };
      for (const c of d.c) { if (!c[1]) continue; const n = d.c.indexOf(c), id = vs[n]?.id; if (id && !ondas.has(id)) ondas.set(id, { e: Float32Array.from(bytes(c[1]), x => x / 255) }); }
      apunta(true); enOrden(); tocarLista(vs, ini, false, { id: d.id, nombre: d.nombre, plato: true }); if (cola.items[cola.i]?.pl !== d.id) return; this.sel = k; API.abre(desde.R ? { ...desde, vuelta } : null, true); this.on = k; this.estado();
    } finally { this.yendo = false; }
  }
  /* ---- medidas: los discos se dibujan justo donde están sus botones ---- */
  mide(primera) {
    if (!this.viva) return; const m = $('#main'), r = this.r0 = m.getBoundingClientRect(), W = m.clientWidth, alto = m.offsetHeight, vh = innerHeight, D = this.esc = Math.min(devicePixelRatio || 1, 2, this.tope || 9), pad = this.over = Math.round(vh * .5), H = Math.min(alto, vh + 2 * pad), cv = this.cv;
    if (this.W !== W || this.H !== H || cv.width !== Math.round(W * D)) { this.W = W; this.H = H; cv.width = Math.round(W * D); cv.height = Math.round(H * D); cv.style.height = H + 'px'; this.y0 = null; } this.alto = alto;
    for (const d of this.D) { const o = this.el.get(d.id)?.firstElementChild; if (!o) continue; const q = o.getBoundingClientRect(); d.x = q.left - r.left + q.width / 2; d.y = q.top - r.top + q.height / 2; d.R = q.width / 2 * .955; } this.despierta();
  }
  luz(x, y, R) {
    const W = this.W, a = this.a ?? 0, vh = innerHeight, o = document.documentElement.dataset.tema === 'dark', L = this.lampara(), q = (X, Y, Z) => [(X - x) / R, (Y - y) / R, Z / R], f = z => (z / R) ** 2 / 26, p = (c, k) => c.map(v => v * k);
    return { uL1: q(...L[0]), uI1: p([2.75, 2.55, 2.24], f(L[0][2]) * 2.3), uL2: q(...L[1]), uI2: p([.50, .58, .74], f(L[1][2]) * 1.5), uL3: q(W * .5, a + vh * 1.3, 900), uI3: p([.17, .21, .29], f(900) * .8), uCam: q(W * .5, a + vh * .5, 1500), uAmb: o ? 1.5 : 3.2 };
  }
  lampara() { const a = this.a ?? 0, W = this.W, vh = innerHeight; return [[W * (W > 900 ? .40 : .26), a - vh * .46, W > 900 ? 620 : 520], [W * 1.22 + 160, a + vh * 1.12, 560]]; }
  /* ---- cada cuadro ---- */
  despierta() { if (this.raf || !this.cv.isConnected) return; this.raf = requestAnimationFrame(ts => { this.raf = 0; if (!this.viva) { this.ts = 0; return; } if (TD && TD.abierto && !TD.vuelo) { this.ts = 0; return; } if (this.cuadro(ts)) this.despierta(); else this.ts = 0; }); }
  cuadro(ts) {
    const dt = this.ts ? Math.min(.05, (ts - this.ts) / 1000) : .016; this.ts = ts; if (this.L.perdido) return false; const r = $('#main').getBoundingClientRect(), a = this.a = -r.top, vh = innerHeight, vis = [], cam = calma.matches; let mas = ts - (this.tScroll || 0) < 160;
    if (this.y0 == null || a < this.y0 && this.y0 > 0 || a + vh > this.y0 + this.H && this.y0 + this.H < this.alto || Math.abs(a - this.over - this.y0) > this.over * .7) { this.y0 = Math.round(Math.max(0, Math.min(this.alto - this.H, a - this.over))); this.cv.style.transform = `translateY(${this.y0}px)`; }
    let nuevos = 0; const t0 = performance.now(); for (const d of this.D) {
      if (d.x == null) continue; if (d.id === this.on) d.f = Math.min(1, (d.f || 0) + 1); else d.f = 0; const ob = (d.id === this.hov || d.id === this.foco) && !d.f ? 1 : 0; d.al += ((ob ? 1 : this.conF && d.id === this.sel ? .7 : 0) - d.al) * Math.min(1, dt * 9); d.vg += ((ob && !cam ? 1.5 : 0) - d.vg) * Math.min(1, dt * 3.2);
      if (ob) d.giro += d.vg * dt; else { const v = 2 * Math.PI, me = Math.round((d.giro - d.giro0) / v) * v + d.giro0, df = me - d.giro; d.giro += Math.abs(df) < .0015 ? df : df * Math.min(1, dt * 3.4) + d.vg * dt * .5; if (Math.abs(df) > .0015) mas = true; } if (ob || Math.abs(d.al - (this.conF && d.id === this.sel ? .7 : 0)) > .004) mas = true;
      let x = d.x, y = d.y, R = d.R, su = 0; if (d.an) { const f = (ts - d.an.t0) / d.an.dur; if (f >= 1) d.an = null; else { const q = f <= 0 ? 0 : 1 - Math.pow(1 - f, 3) * (1 + 0 * f), e = suave(q); x = lerp(d.an.x, x, e); y = lerp(d.an.y, y, e); R = lerp(d.an.R, R, e); su = Math.sin(Math.PI * Math.max(0, Math.min(1, e))); } mas = true; }
      if (y + R * 1.6 < this.y0 || y - R * 1.6 > this.y0 + this.H) continue; if (!d.t2) { if (nuevos && performance.now() - t0 > 7) { mas = true; continue; } this.crea(d); nuevos++; } if (d.ent < 1) { d.ent = cam ? 1 : Math.min(1, d.ent + dt / .42); mas = true; } vis.push([d, x, y, R, d.al + su * 1.2]);
    }
    vis.sort((p, q) => p[4] - q[4]); this.dibuja(ts, vis); if (dt > 0 && dt < .05 && mas) { this.ema = (this.ema || dt) * .94 + dt * .06; if (++this.nc > 60 && !this.fijo) { this.nc = 0; if (this.ema > .024 && this.esc > 1) { this.tope = Math.max(1, this.esc * .75); this.ema = 0; this.mide(); if (this.tope <= 1) this.fijo = true; } } } else this.nc = this.nc || 0; return mas;
  }
  crea(d) {
    const L = this.L, z = repartir(conDuracion(d.c.map(c => c[0]))), cs = d.c.map(c => ({ e: c[1] ? Float32Array.from(bytes(c[1]), x => x / 255) : null })); d.t1 = L.textura(surcos(cs, z, 1024), 1024, 1);
    d.t2 = L.textura(etiqueta({ nombre: d.nombre, num: d.num && d.num.tx, temas: d.c.map(c => [null, c[0]]), cuantos: d.total, total: d.dur, tono: d.tono, lado: d.lados > 1 ? ladoTx([1, d.lados]) : null }, d.R * this.esc * .664 > 128 ? 384 : 256), 0, 0, { mip: true });
  }
  dibuja(ts, vis) {
    const L = this.L, g = L.g, D = this.esc, W = this.cv.width, H = this.cv.height, o = document.documentElement.dataset.tema === 'dark', [l1, l2] = this.lampara(), y0 = this.y0, enY = l => [l[0], l[1] - y0, l[2]]; this.conF = this.conFicha;
    g.viewport(0, 0, W, H); g.disable(g.SCISSOR_TEST); g.disable(g.BLEND); L.usa(this.pm); L.pega(2, this.yeso);
    L.pon({ uTam: [W, H], uOrig: [0, y0], uEsc: D, uGrano: .37, uRel: o ? .60 : .66, uYeso: 2, uL1: enY(l1), uL2: enY(l2), ...(o ? { uBase: [.088, .082, .077], uI1: [2.5, 2.24, 1.90], uI2: [.30, .36, .47], uCielo: [.15, .155, .17] } : { uBase: [.80, .752, .668], uI1: [2.9, 2.74, 2.44], uI2: [.40, .44, .52], uCielo: [.62, .615, .60] }) }).tri();
    g.enable(g.BLEND); g.blendFunc(g.ONE, g.ONE_MINUS_SRC_ALPHA); g.enable(g.SCISSOR_TEST); L.usa(this.pd); const com = { uTam: [W, H], uSurco: 0, uEtq: 1, uAlza: 1, uTinte: [0, 0, 0], uTrans: 0, uTamL: [.045, .06, .12], uLampara: [0, 0], uEstrobo: 0, uGrano: .37, uSel: [0, 0, 0], uPlato: 0, uPua: 1 };
    for (const [d, x, y, R0, al] of vis) {
      const e = sale3(d.ent), R = R0 * (1 + .055 * al + .10 * (1 - e)), z = [(x) * D, (y - y0) * D], b = R * 1.62 * D, luz = this.luz(x, y, R), s = [-luz.uL1[0], -luz.uL1[1]].map(v => v / luz.uL1[2]), h = .05 + .11 * Math.min(1.6, al) + .25 * (1 - e); g.scissor(Math.round(z[0] - b), Math.round(H - z[1] - b), Math.round(b * 2), Math.round(b * 2)); L.pega(0, d.t1); L.pega(1, d.t2);
      L.pon({ ...com, ...luz, uC: z, uR: R * D, uOro: d.id === 'likes' ? 1 : 0, uDisco: d.f ? 0 : e, uSombra: [s[0] * h, s[1] * h + .012, .022 + h * .62, (o ? .92 : .74) * (d.f ? 1 : e) * (1 - .22 * Math.min(1, al))], uGiro: d.giro % (2 * Math.PI), uPaso: d.vg / 60 }).tri();
    }
    g.disable(g.SCISSOR_TEST);
  }
}

/* =====================================================================
   7. Lo que usa la página
   ===================================================================== */
let TD = null, PA = null, puedeV = null, piezas = null;
/* el brazo, los botones y la lámpara se traen antes de que hagan falta */
const traePiezas = () => { piezas = piezas || ['brazo', 'sombra', 'boton', 'chico', 'lampara'].map(x => { const i = new Image(); i.src = RUTA + x + '.webp'; i.decode?.().catch(() => {}); return i; }); };
const puede = () => { if (puedeV == null) { const g = document.createElement('canvas').getContext('webgl2'); puedeV = !!g; g?.getExtension('WEBGL_lose_context')?.loseContext(); } return puedeV; };
const falla = e => { console.error('Vinilos:', e); puedeV = false; toast(t('vnNoPuede')); };
let conLetras = false, armando = false;
const arma = () => { if (!TD) { TD = new Plato(); TD.alMoverse = () => PA && PA.viva && PA.estado(); } };
/* con calma y antes de que haga falta: así la primera vez abre igual de suave que las demás */
const alista = () => { if (armando || TD || !puede()) return; armando = true; letras().then(() => { conLetras = true; }); const ya = window.requestIdleCallback || (f => setTimeout(f, 300)); setTimeout(() => ya(() => { try { arma(); if (TD.son.en) pideRuido(); } catch (_) { TD = null; } }, { timeout: 4000 }), 900); };
const API = {
  get abierto() { return !!(TD && TD.abierto); }, puede, get plato() { return TD; }, get muro() { return PA; },
  pared() { if (puede()) try { PA = PA || new Pared(); } catch (e) { falla(e); } if (!PA || !puedeV) { vistaPlaylists(); toast(t('vnNoPuede')); return; } PA.entra(); },
  /* de dónde sale el disco cuando la música ya está en el reproductor chiquito */
  mini() { const m = $('#modal'); if (!m.classList.contains('pip') || !enModal) return null; const r = ($('#pipArt').offsetWidth ? $('#pipArt') : $('.reprod')).getBoundingClientRect(); return r.width ? { x: r.left + r.width / 2, y: r.top + r.height / 2, R: Math.max(18, r.height / 2), giro: 0, luz: LUZ } : null; },
  abre(desde, nuevo) {
    if (!enModal && !nuevo) return false; if (!puede()) { toast(t('vnNoPuede')); return false; } if (!enModal) { let n = 0; const f = () => { if (enModal) this.abre(desde); else if (++n < 100) setTimeout(f, 80); }; f(); return true; }
    if (esPeli(enModal) && !/^(sc|loc):/.test(enModal.id)) return false; try { arma(); if (!conLetras) letras().then(() => { conLetras = true; if (TD.abierto) { TD.imprime(); TD.textos(); } }); TD.abre(desde); } catch (e) { falla(e); if (TD) { TD.el.hidden = true; TD.abierto = false; } document.body.classList.remove('con-plato'); $('#modal').inert = false; return false; } return true;
  },
  cierra(l) { TD && TD.cierra(l); },
  orden() { TD && TD.pintaOrden(); }, otraVez() { TD && TD.otraVez(); },
  /* T: del chiquito al reproductor normal, con video o solo audio, como lo tenía antes del plato (al vinilo se va con P) */
  normal() { if (TD && TD.viene && enModal) TD.comoAntes(); },
  suelta() { apunta(true); TD && TD.suelta(); },
  seCerro() { if (TD) { TD.suelta(); if (TD.abierto) TD.cierra(); } PA && PA.viva && setTimeout(() => PA.estado(), 0); },
  atras(ev) { const p = ev.state && ev.state.plato; if (TD && TD.abierto && !p) { TD.alVolver(); return true; } if (p && !this.abierto && enModal) { this.abre(this.mini()); return true; } return false; },
  tecla(ev) { if (TD && TD.abierto) return TD.tecla(ev); const f = document.activeElement; if (enModal && !ev.shiftKey && !ev.metaKey && !ev.ctrlKey && !ev.altKey && ev.key.toLowerCase() === 'v' && !$('#menu') && !$('#mAjustes').classList.contains('on') && !$('#mDlg').classList.contains('on') && !(f && (/^(input|textarea|select)$/i.test(f.tagName) || f.isContentEditable)) && !(esPeli(enModal) && !/^(sc|loc):/.test(enModal.id))) { ev.preventDefault(); ev.stopPropagation(); if (!ev.repeat) this.abre(this.mini()); return true; } return false; },
  /* "Poner en el plato" desde la página de una playlist */
  async lista(id, nombre, vs) { const g = Pared.prototype.marca({ id }, vs) || { i: 0, s: 0 }; if (g.s) entrarEn = { id: vs[g.i].id, seg: g.s, t: Date.now() }; const vuelta = conFoco(), c = $('#main .cabpl .portada'), r = c && c.getBoundingClientRect(), v = r && r.bottom > 90 && r.top < innerHeight; enOrden(); tocarLista(vs, g.i, false, { id, nombre, plato: true });
    if (cola.items[cola.i]?.pl === id) this.abre(v ? { x: r.left + r.width / 2, y: r.top + r.height / 2, R: r.height * .44, giro: 0, luz: LUZ, nuevo: true, vuelta } : null, true); }
};
for (const x of [P(), A()]) { x.addEventListener('timeupdate', () => { if (!x.paused) apunta(false); }); x.addEventListener('pause', () => apunta(true)); x.addEventListener('playing', () => { traePiezas(); alista(); }, { once: true }); }
for (const ev of ['play', 'pause', 'loadstart']) document.addEventListener(ev, () => { if (PA && PA.viva) PA.estado(); }, true);
addEventListener('pagehide', () => apunta(true));
/* la pared se dibuja detrás de la vista: al cambiar de sección desaparece con ella */
new MutationObserver(() => { const m = $('#main'); m.classList.toggle('con-pared', !!m.querySelector('.pa')); }).observe($('#main'), { childList: true });
window.Vinilos = API;
})();
