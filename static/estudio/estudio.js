/* YOTENGO — estudio: el Inicio en 3D, el pasador de discos y los estantes curvos.
   Aquí solo se dibuja; lo que suena y lo que se guarda sigue siendo de la app. */
(() => {
'use strict';
/* =====================================================================
   1. Cuentas de espacio (vectores, giros y curvas)
   ===================================================================== */
const mas3 = (a, b, k = 1) => [a[0] + b[0] * k, a[1] + b[1] * k, a[2] + b[2] * k], res3 = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]], pt3 = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const cz3 = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]], nm3 = a => { const l = Math.hypot(a[0], a[1], a[2]) || 1; return [a[0] / l, a[1] / l, a[2] / l]; }, mz3 = (a, b, t) => [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t];
const mz = (a, b, t) => a + (b - a) * t, tope = (x, a = 0, b = 1) => x < a ? a : x > b ? b : x, suave = x => { x = tope(x); return x * x * x * (x * (x * 6 - 15) + 10); }, tramo = (x, a, b) => tope((x - a) / (b - a)), sale3 = x => 1 - Math.pow(1 - tope(x), 3);
const qEje = (e, g) => { const s = Math.sin(g / 2); return [e[0] * s, e[1] * s, e[2] * s, Math.cos(g / 2)]; };
const qPor = (a, b) => [a[3] * b[0] + a[0] * b[3] + a[1] * b[2] - a[2] * b[1], a[3] * b[1] - a[0] * b[2] + a[1] * b[3] + a[2] * b[0], a[3] * b[2] + a[0] * b[1] - a[1] * b[0] + a[2] * b[3], a[3] * b[3] - a[0] * b[0] - a[1] * b[1] - a[2] * b[2]];
const qGira = (q, v) => { const [x, y, z, w] = q, a = y * v[2] - z * v[1] + w * v[0], b = z * v[0] - x * v[2] + w * v[1], c = x * v[1] - y * v[0] + w * v[2]; return [v[0] + 2 * (y * c - z * b), v[1] + 2 * (z * a - x * c), v[2] + 2 * (x * b - y * a)]; };
const qBase = (X, Y, Z) => {                                  // giro que lleva los ejes del mundo a X, Y, Z
  const t = X[0] + Y[1] + Z[2]; let s;
  if (t > 0) { s = .5 / Math.sqrt(t + 1); return [(Y[2] - Z[1]) * s, (Z[0] - X[2]) * s, (X[1] - Y[0]) * s, .25 / s]; }
  if (X[0] > Y[1] && X[0] > Z[2]) { s = 2 * Math.sqrt(1 + X[0] - Y[1] - Z[2]); return [.25 * s, (Y[0] + X[1]) / s, (Z[0] + X[2]) / s, (Y[2] - Z[1]) / s]; }
  if (Y[1] > Z[2]) { s = 2 * Math.sqrt(1 + Y[1] - X[0] - Z[2]); return [(Y[0] + X[1]) / s, .25 * s, (Z[1] + Y[2]) / s, (Z[0] - X[2]) / s]; }
  s = 2 * Math.sqrt(1 + Z[2] - X[0] - Y[1]); return [(Z[0] + X[2]) / s, (Z[1] + Y[2]) / s, .25 * s, (X[1] - Y[0]) / s];
};
const qMz = (a, b, t) => { let d = a[0] * b[0] + a[1] * b[1] + a[2] * b[2] + a[3] * b[3], s = 1; if (d < 0) { d = -d; s = -1; } let u = 1 - t, v = t * s; if (d < .9995) { const o = Math.acos(d), z = 1 / Math.sin(o); u = Math.sin((1 - t) * o) * z; v = Math.sin(t * o) * z * s; } const q = [a[0] * u + b[0] * v, a[1] * u + b[1] * v, a[2] * u + b[2] * v, a[3] * u + b[3] * v], l = Math.hypot(...q); return [q[0] / l, q[1] / l, q[2] / l, q[3] / l]; };
const giro = (y = 0, x = 0, z = 0) => qPor(qPor(qEje([0, 1, 0], y), qEje([1, 0, 0], x)), qEje([0, 0, 1], z));
const X3 = [1, 0, 0], Y3 = [0, 1, 0], Z3 = [0, 0, 1];
const mPor = (a, b) => { const o = new Float32Array(16); for (let c = 0; c < 4; c++) for (let f = 0; f < 4; f++) { let s = 0; for (let k = 0; k < 4; k++) s += a[k * 4 + f] * b[c * 4 + k]; o[c * 4 + f] = s; } return o; };

/* Un camino en el espacio, recorrido a paso parejo (por largo, no por punto de control) */
class Camino {
  constructor(ps, n = 520) {
    const P = i => ps[tope(i, 0, ps.length - 1)], c = (i, t) => { const a = P(i - 1), b = P(i), d = P(i + 1), e = P(i + 2), t2 = t * t, t3 = t2 * t, o = [0, 0, 0, 0]; for (let k = 0; k < 4; k++) o[k] = .5 * (2 * (b[k] || 0) + ((d[k] || 0) - (a[k] || 0)) * t + (2 * (a[k] || 0) - 5 * (b[k] || 0) + 4 * (d[k] || 0) - (e[k] || 0)) * t2 + (3 * (b[k] || 0) - (a[k] || 0) - 3 * (d[k] || 0) + (e[k] || 0)) * t3); return o; };
    this.v = []; this.l = [0]; const m = ps.length - 1;
    for (let j = 0; j <= n; j++) { const u = j / n * m, i = Math.min(m - 1, u | 0); this.v.push(c(i, u - i)); if (j) this.l.push(this.l[j - 1] + Math.hypot(...res3(this.v[j], this.v[j - 1]))); }
    this.largo = this.l[n]; this.n = n;
  }
  punto(s) {                                                   // fuera del camino sigue derecho
    const { l, v, n } = this; if (s <= 0) { const d = nm3(res3(v[1], v[0])); return [...mas3(v[0], d, s), v[0][3]]; } if (s >= this.largo) { const d = nm3(res3(v[n], v[n - 1])); return [...mas3(v[n], d, s - this.largo), v[n][3]]; }
    let a = 0, b = n; while (b - a > 1) { const m = (a + b) >> 1; if (l[m] <= s) a = m; else b = m; } const t = (s - l[a]) / (l[b] - l[a] || 1); return [0, 1, 2, 3].map(k => mz(v[a][k], v[b][k], t));
  }
  /* dónde y cómo va una carta: el eje X sigue el camino, la cara mira al eje de la espiral, y se dobla lo que dobla el camino */
  marco(s, w = .5) {
    const p = this.punto(s), h = w * .5, a = this.punto(s - h), b = this.punto(s + h), T = nm3(res3(b, a)), Ta = nm3(res3(p, a)), Tb = nm3(res3(b, p));
    let Z = nm3(cz3(T, Y3)); if (p[3]) Z = qGira(qEje(T, p[3]), Z); const Y = cz3(Z, T), k = pt3(res3(Tb, Ta), Z) / h; return { p: mz3(p, mz3(a, b, .5), .34), q: qBase(T, Y, Z), k };
  }
}

/* =====================================================================
   2. El estudio: tarjeta gráfica, luces y fotos
   ===================================================================== */
const LUZ = `
uniform vec3 uCam, uL, uLc, uAr, uAb; uniform float uLs; uniform vec4 uO[24]; uniform int uNo; uniform vec4 uS[9]; uniform vec4 uE; uniform vec3 uEc, uEl; uniform float uPi;
float ef(float x){ x=clamp(x,-1.,1.); return x*(1.5-.5*x*x); }
/* cuánto tapa una carta (rectángulo) la luz de tamaño r puesta en L, vista desde P: sombra suave y sin ruido, nítida donde se tocan */
float tapa(vec3 P, vec3 L, float r, vec4 a, vec4 b, vec4 c){
  vec3 Z=cross(b.xyz,c.xyz), D=L-P; float dz=dot(D,Z); if(abs(dz)<1e-4) return 0.; float t=dot(a.xyz-P,Z)/dz; if(t<=.0005||t>=1.) return 0.;
  vec3 q=P+D*t-a.xyz; float x=dot(q,b.xyz), y=dot(q,c.xyz), w=max(r*t,.002); if(b.w<0.) return c.w*.5*(ef((a.w-length(vec2(x,y)))/w)+1.)*ef(a.w/w);
  return c.w*.25*(ef((x+a.w)/w)-ef((x-a.w)/w))*(ef((y+b.w)/w)-ef((y-b.w)/w));
}
vec3 aLin(vec3 c){ return mix(c/12.92,pow((c+.055)/1.055,vec3(2.4)),step(.04045,c)); }
vec3 aPan(vec3 c){ c=max(c,0.); return mix(c*12.92,1.055*pow(c,vec3(1./2.4))-.055,step(.0031308,c)); }
vec3 hombro(vec3 c){ vec3 e=max(c-.78,0.); return min(c,.78)+.22*(1.-exp(-e/.22)); }
float ruido(vec2 p){ return fract(52.9829189*fract(dot(p,vec2(.06711056,.00583715)))); }
`;
const V_CARTA = `#version 300 es
precision highp float; precision highp int;
in vec4 a; uniform mat4 uVP; uniform vec3 uP; uniform vec4 uQ, uK; uniform vec2 uT; uniform float uM, uG; uniform int uModo; out vec2 vL; out vec3 vW, vN, vX, vY; out float vG;
vec3 gira(vec4 q, vec3 v){ return v+2.*cross(q.xyz,cross(q.xyz,v)+q.w*v); }
void main(){
  vec2 l, bo=vec2(0.); float g=0.; if(uModo==0) l=(a.xy-.5)*(uT+2.*uM); else { l=a.xy*uT.y; bo=a.zw; bool ar=bo.x>1.5; if(ar) bo.x-=4.; g=ar?.5:-.5; }
  vL=l; vG=g; vec2 d=uK.yz; float s=dot(l,d), k=uK.x, ks=k*s, sn=sin(ks), cs=cos(ks); vec2 r=l-s*d; bool c=abs(k)>1e-3;
  vec3 n=vec3(-sn*d,cs), p=vec3(r+(c?sn/k:s)*d,c?(1.-cs)/k:.5*k*s*s)+n*(uModo==0?uK.w:g*uG);
  if(uModo!=0){ float bd=dot(bo,d); n=vec3((bo-bd*d)+bd*cs*d,bd*sn); }
  vec3 tb=vec3(cs*d,sn), tr=vec3(-d.y,d.x,0.); vX=gira(uQ,tb*d.x+tr*(-d.y)); vY=gira(uQ,tb*d.y+tr*d.x);
  vN=gira(uQ,n); vW=uP+gira(uQ,p); gl_Position=uVP*vec4(vW,1.);
}`;
const F_CARTA = `#version 300 es
precision highp float; precision highp int; precision highp sampler2D;
in vec2 vL; in vec3 vW, vN, vX, vY; in float vG; out vec4 o; uniform sampler2D uF, uRu; uniform vec2 uT; uniform float uR, uB, uA, uSe, uBri, uOsc, uFoto, uDis; uniform int uModo; uniform vec4 uTx; uniform vec3 uCanto, uPapel;
${LUZ}
float caja(vec2 p, vec2 b, float r){ vec2 q=abs(p)-b+r; return min(max(q.x,q.y),0.)+length(max(q,0.))-r; }
vec3 foto(vec2 uv, float b){
  if(b<.0015) return texture(uF,uv,-.45).rgb;
  vec2 e=vec2(b)/uT; float lod=log2(max(1.,b/uT.x*uTx.x*.42)), g0=ruido(gl_FragCoord.xy)*6.2832; vec3 s=vec3(0.);
  for(int i=0;i<12;i++){ float r=sqrt((float(i)+.5)/12.), g=float(i)*2.39996+g0; s+=textureLod(uF,clamp(uv+e*r*vec2(cos(g),sin(g)),.002,.998),lod).rgb; } return s/12.;
}
void main(){
  vec3 V=normalize(uCam-vW), N=normalize(vN); float al=1., d=0.; bool atras=uModo==0&&dot(N,V)<0.; if(atras) N=-N;
  vec3 c; float brillo=uBri;
  if(uModo==0){
    d=caja(vL,uT*.5,uR); float w=max(fwidth(d)*.72,uB); al=(1.-smoothstep(-w,w,d))*uA; if(al<.004) discard;
    vec2 uv=vL/uT; if(atras) uv.x=-uv.x; uv=vec2(uv.x+.5,.5-uv.y);
    vec3 pap=uPapel*(.94+.06*texture(uRu,vL*3.1+uSe).b); if(uDis>.5) uv=vec2(.5)+vec2(atras?-vL.x:vL.x,-vL.y)/(uT.y*.34); c=uFoto<.999?mix(pap,foto(uv,uB),uFoto):foto(uv,uB);
    /* el filo impreso se gasta: asoma el cartón, apenas, y más en las esquinas */
    vec4 ru=texture(uRu,vL*2.3+uSe*7.); vec2 es=abs(vL)/(uT*.5); float esq=smoothstep(.93,1.,es.x)*smoothstep(.86,1.,es.y); float gas=texture(uRu,vL*.9+uSe*3.).b; c=mix(c,uCanto*.9,smoothstep(-.003-.004*esq,-.0002,d)*smoothstep(.5-.24*esq,.8,ru.b*.45+gas*.62)*(.2+.34*esq)*(1.-smoothstep(0.,.01,uB))*(1.-uDis));
  } else { al=uA*(1.-smoothstep(0.,.012,uB)); if(al<.004) discard; c=uCanto*(.86+.2*texture(uRu,vec2(vL.x+vL.y,vG)*4.+uSe).b); brillo=0.; }
  /* la lámina no es un espejo perfecto: tiene ondas y piel fina */
  vec3 n0=N; if(uModo==0&&uDis<.5){ vec4 r1=texture(uRu,vL*.55+uSe), r2=texture(uRu,vL*9.+uSe*3.); vec3 tx=normalize(vX), ty=normalize(vY); vec2 q=abs(vL)-uT*.5+uR, g=max(q.x,q.y)<0.||min(q.x,q.y)<0.?(q.x>q.y?vec2(sign(vL.x),0.):vec2(0.,sign(vL.y))):normalize(max(q,0.))*sign(vL);
    /* el borde está apenas vencido, como todo cartón cortado: por eso agarra un hilo de luz */
    float ve=smoothstep(-.0095,-.0002,d)*(1.-smoothstep(0.,.006,uB)); N=normalize(N+tx*((r1.r-.5)*.030+(r2.r-.5)*.014+g.x*ve*.40)+ty*((r1.g-.5)*.030+(r2.g-.5)*.014+g.y*ve*.40)); n0=normalize(mix(n0,N,ve*.7)); }
  vec3 D=uL-vW; float dl=length(D), nl=max(0.,(dot(n0,D)/dl+.22)/1.22), som=0., oc=0.; vec3 La=vW+n0*.75+vec3(0.,.25,0.);
  for(int i=0;i<uNo;i++){ vec4 a=uO[i*3], b=uO[i*3+1], e=uO[i*3+2]; som=max(som,tapa(vW,uL,uLs,a,b,e)); oc=oc+(1.-oc)*tapa(vW,La,.62,a,b,e); }
  if(uPi>-50.) oc=oc+(1.-oc)*.42*(1.-smoothstep(0.,.34,vW.y-uPi)); float cae=min(1.6,30./(dl*dl)); vec3 luz=uLc*nl*cae*(1.-som)+mix(uAb,uAr,n0.y*.5+.5)*(1.-.72*oc);
  vec3 De=uE.xyz-vW; float de=length(De); vec3 le=De/de; float el=uE.w*uE.w/(de*de); luz+=uEl*max(0.,(dot(n0,le)+.15)/1.15)*el*2.6;
  vec3 R=reflect(-V,N), sp=vec3(0.); float ru=.115, F=.042+.958*pow(1.-max(0.,dot(N,V)),5.);
  for(int i=0;i<3;i++){ vec4 a=uS[i*3], b=uS[i*3+1], e=uS[i*3+2]; vec3 Z=cross(b.xyz,e.xyz); float t=dot(a.xyz-vW,Z)/dot(R,Z); if(t>0.){ vec3 q=vW+R*t-a.xyz; float x=dot(q,b.xyz), y=dot(q,e.xyz), w=ru*t; sp+=e.w*.25*(ef((x+a.w)/w)-ef((x-a.w)/w))*(ef((y+b.w)/w)-ef((y-b.w)/w)); } }
  sp=sp*uLc+mix(uAb,uAr,smoothstep(-.35,.6,R.y))*.42; float an=max(dot(R,le),0.), ta=uE.w/de; sp+=uEc*smoothstep(1.-ta*ta*1.6-.05,1.-ta*ta*.2,an)*1.4;
  if(uDis>.5&&uModo==0){
    float q=length(vL)/(uT.y*.5), eti=1.-smoothstep(.336,.340,q), hoyo=1.-smoothstep(.020,.024,q), lisa=smoothstep(.405,.395,q); vec3 ra=normalize(vX*vL.x+vY*vL.y+1e-5), T=normalize(cross(N,ra)); float gap=lisa; for(int i=0;i<5;i++) gap=max(gap,1.-smoothstep(.0012,.0052,abs(q-(.482+float(i)*.098+.018*sin(float(i)*2.3+uSe*19.)))));
    float su=texture(uRu,vec2(q*5.1+uSe,.31)).b*.55+texture(uRu,vec2(q*17.3,.77+uSe)).b*.45, st=0.; for(int i=0;i<3;i++){ vec4 a=uS[i*3], b=uS[i*3+1]; vec3 Lb=a.xyz-vW; float lb=length(Lb); vec3 L2=Lb/lb; float dh=dot(T,normalize(L2+V)), w=.045+.10*a.w/lb; st+=uS[i*3+2].w*(exp(-dh*dh/(w*w))+.30*exp(-dh*dh/(w*w*9.)))*max(dot(N,L2)+.1,0.); }
    vec3 vin=vec3(.0068,.0067,.0072)*luz+uLc*st*.050*(.45+1.1*su)*(1.-.80*gap)*(1.-.75*som)+sp*F*.55*(1.-.35*som); vin+=uLc*.05*smoothstep(.975,.99,q)*(1.-som); c=mix(vin,mix(c*luz*.94+sp*F*.25,vec3(.004),hoyo),eti); c*=uOsc;
  } else { c=c*luz*(1.-F*brillo)+sp*F*brillo*(1.-.6*oc)*(1.-.35*som); c*=uOsc; }
  c=aPan(hombro(c))+(ruido(gl_FragCoord.xy+7.)-.5)/255.; o=vec4(c*al,al);
}`;
/* la pared del estudio, del color exacto de la página, con su poza de luz y las sombras que caen en ella */
const V_TODO = `#version 300 es
in vec4 a; out vec2 v; void main(){ v=a.xy; gl_Position=vec4(a.xy*2.-1.,.99999,1.); }`;
const F_SOMBRA = `#version 300 es
precision highp float; precision highp int; in vec2 v; out vec4 o; uniform vec3 uFx, uFy, uFz; uniform float uZ; uniform vec4 uW[96]; uniform int uNw;
${LUZ}
void main(){ vec3 r=uFz+uFx*(v.x*2.-1.)+uFy*(v.y*2.-1.), P=uCam+r*((uZ-uCam.z)/r.z); if(P.y<uPi&&r.y<0.) P=uCam+r*((uPi-uCam.y)/r.y); float s=0., m=0.; for(int i=0;i<uNw;i++){ float t=tapa(P,uL,uLs*1.7,uW[i*3],uW[i*3+1],uW[i*3+2]); m=max(m,t); s=s+(1.-s)*t; } o=vec4(mix(s,m,.55),0.,0.,1.); }`;
const F_PARED = `#version 300 es
precision highp float; precision highp int; in vec2 v; out vec4 o; uniform vec3 uFx, uFy, uFz, uFo, uPc; uniform float uZ, uFs, uBa, uNe, uTe, uLa; uniform vec4 uPo; uniform sampler2D uSo; uniform vec2 uPan;
${LUZ}
void main(){
  vec3 r=uFz+uFx*(v.x*2.-1.)+uFy*(v.y*2.-1.), P=uCam+r*((uZ-uCam.z)/r.z); if(P.y<uPi&&r.y<0.) P=uCam+r*((uPi-uCam.y)/r.y); float s=texture(uSo,v).r, q=length((P.xy-uPo.xy)*vec2(.78,1.))/uPo.z, poza=exp(-q*q*1.6)*uPo.w;
  vec3 c=uFo+uPc*poza; c*=1.-uFs*s; c=mix(c,uFo,max(uBa*smoothstep(.22,0.,v.y),uTe*smoothstep(.8,1.,v.y))); c=mix(c,uFo,uLa*smoothstep(.30,.97,length((v-vec2(.5,.47))*vec2(2.,2.05))));
  if(uE.w>0.){                                                 // el globo de luz del fondo del túnel, con su halo
    vec3 rd=normalize(r), d=uE.xyz-uCam; float tc=dot(d,rd), b2=dot(d,d)-tc*tc, R=uE.w, x=sqrt(max(b2,0.))/R; vec3 cl=uEc/max(max(uEc.r,uEc.g),max(uEc.b,.001)), c2=mix(cl*cl,cl,.45);
    float cue=1.-smoothstep(.93,1.05,x), halo=exp(-max(x-.7,0.)*2.3)*.34+.030*exp(-max(x-.4,0.)*.55); vec3 nuc=mix(c2*.6,mix(cl,vec3(1.),.62),pow(max(0.,1.-x*x*.92),1.15)); nuc=mix(c2*.42,nuc,smoothstep(.25,.95,uNe)); c=c*(1.-.4*uNe)+c2*halo*uNe*(1.-cue)+nuc*cue*uNe; c=hombro(c);
  }
  o=vec4(aPan(c)+(ruido(gl_FragCoord.xy)+ruido(gl_FragCoord.yx+31.)-1.)*.85/255.,1.);
}`;
const V_TEXTO = `#version 300 es
precision highp float; precision highp int; in vec4 a; uniform mat4 uVP; uniform vec4 uRe; uniform float uZt; out vec2 v; out vec3 vW; void main(){ v=vec2(a.x,1.-a.y); vW=vec3(uRe.xy+(a.xy-.5)*uRe.zw,uZt); gl_Position=uVP*vec4(vW,1.); }`;
const F_TEXTO = `#version 300 es
precision highp float; precision highp int; in vec2 v; in vec3 vW; out vec4 o; uniform sampler2D uF; uniform float uA, uBl, uLb;
${LUZ}
void main(){ vec4 c=vec4(0.); if(abs(uBl)<.0004) c=texture(uF,v,-.3); else { float g=ruido(gl_FragCoord.xy)-.5; for(int i=0;i<18;i++){ float t=(float(i)+.5+g)/18.-.5, w=1.-t*t*2.2; c+=textureLod(uF,v+vec2(t*uBl,0.),uLb)*w/14.7; } c=min(c,1.); }
  if(c.a*uA<.004) discard; float som=0.; for(int i=0;i<uNo;i++) som=max(som,tapa(vW,uL,uLs,uO[i*3],uO[i*3+1],uO[i*3+2])); c.rgb*=1.-.62*som; o=c*uA; }`;

const aLineal = h => { const n = parseInt(h.replace('#', ''), 16); return [n >> 16 & 255, n >> 8 & 255, n & 255].map(x => { x /= 255; return x <= .04045 ? x / 12.92 : Math.pow((x + .055) / 1.055, 2.4); }); };
const aHex = s => { s = (s || '').trim(); if (/^#[0-9a-f]{6}$/i.test(s)) return s; if (/^#[0-9a-f]{3}$/i.test(s)) return '#' + [...s.slice(1)].map(x => x + x).join(''); const m = s.match(/[\d.]+/g); return m ? '#' + m.slice(0, 3).map(x => Math.round(+x).toString(16).padStart(2, '0')).join('') : '#888888'; };

/* un solo taller para todo: el Inicio y los discos usan la misma tarjeta gráfica, nunca a la vez */
let _E = null;
const taller = () => { if (!_E) { const cv = document.createElement('canvas'); cv.className = 'i3-cv'; cv.setAttribute('aria-hidden', 'true'); _E = new Estudio(cv); } return _E; };
class Estudio {
  constructor(cv) {
    this.cv = cv; this.fotos = new Map(); this.cola = []; this.bajando = 0; this.perdido = false; this.w = this.h = 0; this.dpr = 1; this.cel = false; this.arma();
    cv.addEventListener('webglcontextlost', e => { e.preventDefault(); this.perdido = true; }); cv.addEventListener('webglcontextrestored', () => { this.perdido = false; this.arma(); this.alVolver?.(); });
  }
  arma() {
    const g = this.g = this.cv.getContext('webgl2', { alpha: false, antialias: true, powerPreference: 'high-performance', preserveDrawingBuffer: false }); if (!g) throw new Error('sin WebGL2');
    this.an = g.getExtension('EXT_texture_filter_anisotropic'); this.flo = g.getExtension('EXT_color_buffer_half_float') || g.getExtension('EXT_color_buffer_float'); g.getExtension('OES_texture_half_float_linear');
    this.pC = this.programa(V_CARTA, F_CARTA); this.pS = this.programa(V_TODO, F_SOMBRA); this.pP = this.programa(V_TODO, F_PARED); this.pT = this.programa(V_TEXTO, F_TEXTO);
    const NX = 28, NY = 10, v = [], ix = []; for (let y = 0; y <= NY; y++) for (let x = 0; x <= NX; x++) v.push(x / NX, y / NY, 0, 0); for (let y = 0; y < NY; y++) for (let x = 0; x < NX; x++) { const i = y * (NX + 1) + x; ix.push(i, i + 1, i + NX + 1, i + 1, i + NX + 2, i + NX + 1); }
    this.malla = this.bufer(v, ix); this.cantos = new Map(); this.ruido(); this.fb = null; g.disable(g.CULL_FACE); g.pixelStorei(g.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false);
    for (const f of this.fotos.values()) { f.tex = null; f.alta = null; f.ve = 0; if (f.lienzo) this.pinta(f, f.lienzo); else if (f.pide) this.trae(f); }
  }
  programa(vs, fs) {
    const g = this.g, pr = g.createProgram(); for (const [t, s] of [[g.VERTEX_SHADER, vs], [g.FRAGMENT_SHADER, fs]]) { const o = g.createShader(t); g.shaderSource(o, s); g.compileShader(o); if (!g.getShaderParameter(o, g.COMPILE_STATUS) && !g.isContextLost()) throw new Error(g.getShaderInfoLog(o)); g.attachShader(pr, o); }
    g.bindAttribLocation(pr, 0, 'a'); g.linkProgram(pr); if (!g.getProgramParameter(pr, g.LINK_STATUS) && !g.isContextLost()) throw new Error(g.getProgramInfoLog(pr));
    const u = {}, n = g.getProgramParameter(pr, g.ACTIVE_UNIFORMS) || 0; for (let i = 0; i < n; i++) { const a = g.getActiveUniform(pr, i); u[a.name.replace('[0]', '')] = [g.getUniformLocation(pr, a.name), a.type]; } return { pr, u };
  }
  bufer(v, ix) { const g = this.g, vao = g.createVertexArray(); g.bindVertexArray(vao); g.bindBuffer(g.ARRAY_BUFFER, g.createBuffer()); g.bufferData(g.ARRAY_BUFFER, new Float32Array(v), g.STATIC_DRAW); g.enableVertexAttribArray(0); g.vertexAttribPointer(0, 4, g.FLOAT, false, 0, 0); g.bindBuffer(g.ELEMENT_ARRAY_BUFFER, g.createBuffer()); g.bufferData(g.ELEMENT_ARRAY_BUFFER, new Uint16Array(ix), g.STATIC_DRAW); g.bindVertexArray(null); return { vao, n: ix.length }; }
  /* el canto del cartón: una cinta que sigue el borde redondeado (medidas en altos de carta) */
  canto(asp, r) {
    const cl = asp.toFixed(3) + '|' + r.toFixed(3); if (this.cantos.has(cl)) return this.cantos.get(cl); const p = [], X = asp / 2 - r, Y = .5 - r;
    [[1, 1, 0], [-1, 1, 1], [-1, -1, 2], [1, -1, 3]].forEach(([sx, sy, c]) => { for (let i = 0; i <= 6; i++) { const a = (c + i / 6) * Math.PI / 2; p.push([sx * X + r * Math.cos(a), sy * Y + r * Math.sin(a), Math.cos(a), Math.sin(a)]); } });
    const v = [], ix = [], q = []; for (let i = 0; i < p.length; i++) { const a = p[i], b = p[(i + 1) % p.length], largo = Math.hypot(b[0] - a[0], b[1] - a[1]), n = Math.max(1, Math.ceil(largo / .07)); for (let k = 0; k < n; k++) q.push(a.map((x, j) => mz(x, b[j], k / n))); }
    q.forEach(([x, y, nx, ny]) => { v.push(x, y, nx, ny, x, y, nx + 4, ny); }); const m = q.length * 2; for (let i = 0; i < m; i += 2) ix.push(i, i + 1, (i + 2) % m, i + 1, (i + 3) % m, (i + 2) % m); const o = this.bufer(v, ix); this.cantos.set(cl, o); return o;
  }
  /* piel del papel: relieve grueso y fino que se repite sin costura */
  ruido() {
    const T = 256, capa = (paso) => { const m = T / paso, r = Float32Array.from({ length: m * m }, () => Math.random()), o = new Float32Array(T * T); for (let y = 0; y < T; y++) for (let x = 0; x < T; x++) { const fx = x / paso, fy = y / paso, i = fx | 0, j = fy | 0, sx = suave(fx - i), sy = suave(fy - j), a = r[j * m + i], b = r[j * m + (i + 1) % m], c = r[((j + 1) % m) * m + i], d = r[((j + 1) % m) * m + (i + 1) % m]; o[y * T + x] = mz(mz(a, b, sx), mz(c, d, sx), sy); } return o; };
    const c1 = capa(32), c2 = capa(16), c3 = capa(8), c4 = capa(4), c5 = capa(2), H = c1.map((x, i) => x * .5 + c2[i] * .27 + c3[i] * .14 + c4[i] * .09), px = new Uint8Array(T * T * 4); for (let y = 0; y < T; y++) for (let x = 0; x < T; x++) { const i = y * T + x, dx = H[y * T + (x + 1) % T] - H[y * T + (x + T - 1) % T], dy = H[((y + 1) % T) * T + x] - H[((y + T - 1) % T) * T + x]; px[i * 4] = tope(.5 + dx * 3.2) * 255; px[i * 4 + 1] = tope(.5 + dy * 3.2) * 255; px[i * 4 + 2] = tope(c3[i] * .35 + c4[i] * .35 + c5[i] * .3) * 255; px[i * 4 + 3] = 255; }
    const g = this.g; this.tRu = g.createTexture(); g.bindTexture(g.TEXTURE_2D, this.tRu); g.texImage2D(g.TEXTURE_2D, 0, g.RGBA, T, T, 0, g.RGBA, g.UNSIGNED_BYTE, px); g.generateMipmap(g.TEXTURE_2D); this.filtro(g.LINEAR_MIPMAP_LINEAR, g.REPEAT);
  }
  filtro(min, orilla) { const g = this.g; g.texParameteri(g.TEXTURE_2D, g.TEXTURE_MIN_FILTER, min); g.texParameteri(g.TEXTURE_2D, g.TEXTURE_MAG_FILTER, g.LINEAR); g.texParameteri(g.TEXTURE_2D, g.TEXTURE_WRAP_S, orilla); g.texParameteri(g.TEXTURE_2D, g.TEXTURE_WRAP_T, orilla); if (min === g.LINEAR_MIPMAP_LINEAR && this.an) g.texParameterf(g.TEXTURE_2D, this.an.TEXTURE_MAX_ANISOTROPY_EXT, 8); }
  mide(w, h, dpr) { this.w = w; this.h = h; this.dpr = dpr; const W = Math.round(w * dpr), H = Math.round(h * dpr); if (this.cv.width !== W || this.cv.height !== H) { this.cv.width = W; this.cv.height = H; this.fb = null; } }

  /* ---- fotos ---- */
  foto(urls, asp) { urls = [].concat(urls).filter(Boolean); const cl = urls[0] + '|' + asp.toFixed(2); let f = this.fotos.get(cl); if (!f) { f = { cl, urls, asp, tex: null, alta: null, ve: 0, uso: 0, pide: false }; this.fotos.set(cl, f); } f.uso = this.nUso = (this.nUso || 0) + 1; return f; }
  pide(f, urgente) { if (f.pide) return; f.pide = true; this.trae(f, urgente); }
  trae(f, urgente, alta) { this.cola[urgente ? 'unshift' : 'push']([f, alta]); this.sigue(); }
  sigue() { while (this.bajando < 6 && this.cola.length) { const [f, alta] = this.cola.shift(); this.bajando++; this.baja(f, alta).catch(() => { f.mala = !f.tex; }).finally(() => { this.bajando--; this.sigue(); }); } }
  /* la fila se rehace según lo que hace falta ahora, en ese orden; lo que quedó atrás sin bajar se olvida */
  ordena(fotos, cartas) {
    const ven = new Set(cartas.map(c => c.foto)), alta = []; for (const x of this.cola) { if (!x[1]) x[0].pide = false; else if (ven.has(x[0])) alta.push(x); else x[0].pideAlta = false; } this.cola = alta;
    for (const f of fotos) { if (this.fotos.get(f.cl) !== f) this.fotos.set(f.cl, f); if (!f.pide && !f.mala) { f.pide = true; this.cola.push([f, false]); } } this.sigue();
  }
  /* las que hace más rato no se ven sueltan su foto, para no llenar la memoria de la tarjeta gráfica */
  recoge(usan, cartas, max) {
    const g = this.g, ven = new Set(cartas.map(c => c.foto)), l = []; let n = 0; for (const f of this.fotos.values()) { if (f.alta && !ven.has(f)) { g.deleteTexture(f.alta.t); f.alta = null; f.pideAlta = false; } if (f.tex) { n++; if (!usan.has(f) && !f.lienzo) l.push(f); } } l.sort((a, b) => (a.hora || 0) - (b.hora || 0)); for (const f of l) { if (n <= max) break; this.suelta(f); n--; }
  }
  async baja(f, alta) {
    if (f.hace) { const c = await f.hace(this); (this.listas ||= []).push([f, c, false]); this.alLlegar?.(); return; }
    let b = null; for (const u of f.urls) { try { const r = await fetch(u, { mode: 'cors', credentials: 'omit' }); if (!r.ok) continue; b = await createImageBitmap(await r.blob()); if (b.width > 130 || f.urls.length === 1) break; b.close(); b = null; } catch (_) { b = null; } } if (!b) throw new Error('sin foto');
    const base = this.cel ? 512 : f.chica ? 576 : 768, [sx, sy, sw, sh] = f.rec || (f.rec = this.recorte(b, f)), W = Math.min(alta ? 1280 : base, Math.max(320, b.width)) * (f.asp < 1.2 ? .75 : 1) | 0, H = Math.round(W / f.asp), w2 = Math.min(W, Math.round(sw * 1.05)), h2 = Math.round(w2 / f.asp);
    let im; try { im = await createImageBitmap(b, sx, sy, sw, sh, { resizeWidth: w2, resizeHeight: h2, resizeQuality: 'high' }); if (im.width !== w2) throw 0; } catch (_) { im = document.createElement('canvas'); im.width = w2; im.height = h2; im.getContext('2d').drawImage(b, sx, sy, sw, sh, 0, 0, w2, h2); }
    b.close?.(); (this.listas ||= []).push([f, im, alta]); this.alLlegar?.();
  }
  /* quita las franjas negras que traen muchas miniaturas y encuadra al tamaño de la carta */
  recorte(b, f) {
    let asp = f.asp;
    const w = 96, h = Math.max(8, Math.round(96 * b.height / b.width)), c = document.createElement('canvas'); c.width = w; c.height = h; const x = c.getContext('2d', { willReadFrequently: true }); x.drawImage(b, 0, 0, w, h); const d = x.getImageData(0, 0, w, h).data, os = (i) => Math.max(d[i], d[i + 1], d[i + 2]);
    const fila = y => { let m = 0; for (let k = 2; k < w - 2; k++) m += os((y * w + k) * 4) > 26 ? 1 : 0; return m < w * .03; }, col = q => { let m = 0; for (let k = 2; k < h - 2; k++) m += os((k * w + q) * 4) > 26 ? 1 : 0; return m < h * .03; };
    let a = 0, e = 0, l = 0, r = 0; while (a < h * .3 && fila(a)) a++; while (e < h * .3 && fila(h - 1 - e)) e++; while (l < w * .3 && col(l)) l++; while (r < w * .3 && col(w - 1 - r)) r++; if (Math.abs(a - e) > 3 || Math.min(a, e) < 2) a = e = 0; else { a += .8; e += .8; } if (Math.abs(l - r) > 3 || Math.min(l, r) < 2) l = r = 0; else { l += .8; r += .8; }
    /* carátula cuadrada con franjas lisas a los lados (así vienen los discos en YouTube): se queda solo la carátula */
    if (asp > 1.5) { const lisa = (q0, q1) => { const m = [0, 0, 0]; let n = 0, s = 0; for (let y = Math.ceil(a) + 1; y < h - e - 1; y++) for (let q = q0; q < q1; q++, n++) for (let k = 0; k < 3; k++) m[k] += d[(y * w + q) * 4 + k]; for (let y = Math.ceil(a) + 1; y < h - e - 1; y++) for (let q = q0; q < q1; q++) for (let k = 0; k < 3; k++) s += Math.abs(d[(y * w + q) * 4 + k] - m[k] / n); return s / n / 3 < 3.2; }; const an = (h - a - e) / h * b.height / b.width, bo = (1 - an) / 2 * w; if (bo > 8 && lisa(1, Math.floor(bo) - 1) && lisa(Math.ceil(w - bo) + 1, w - 1)) { asp = f.asp = 1; l = r = 0; } }
    let X = l / w * b.width, Y = a / h * b.height, W = b.width * (1 - (l + r) / w), H = b.height * (1 - (a + e) / h); if (W / H > asp) { const n = H * asp; X += (W - n) / 2; W = n; } else { const n = W / asp; Y += (H - n) / 2; H = n; } return [X, Y, W, H].map(Math.round);
  }
  sube(max = 2) {                                              // unas pocas por cuadro, para que no se trabe
    let n = 0; while (this.listas?.length && n++ < max) { const [f, im, alta] = this.listas.shift(), g = this.g; if (alta ? !f.pideAlta : !f.pide) { im.close?.(); n--; continue; } const vieja = alta ? f.alta : f.tex; if (vieja) g.deleteTexture(vieja.t); const t = g.createTexture(); g.activeTexture(g.TEXTURE0); g.bindTexture(g.TEXTURE_2D, t); g.texImage2D(g.TEXTURE_2D, 0, g.SRGB8_ALPHA8, g.RGBA, g.UNSIGNED_BYTE, im); g.generateMipmap(g.TEXTURE_2D); this.filtro(g.LINEAR_MIPMAP_LINEAR, g.CLAMP_TO_EDGE); const o = { t, w: im.width }; if (alta) { f.alta = o; } else f.tex = o; im.close?.(); } return n;
  }
  limpia(usan, max = 90) { const l = [...this.fotos].filter(([, f]) => f.pide); if (l.length <= max) return; l.sort((a, b) => a[1].uso - b[1].uso); let n = l.length - max; for (const [cl, f] of l) { if (n <= 0) break; if (usan.has(f)) continue; this.suelta(f); this.fotos.delete(cl); n--; } }
  pinta(f, dib, lado = 512) { const c = document.createElement('canvas'); c.width = c.height = lado; dib(c.getContext('2d'), lado); f.pide = true; f.lienzo = dib; (this.listas ||= []).push([f, c, false]); }
  suelta(f) { const g = this.g; for (const k of ['tex', 'alta']) if (f[k]) { g.deleteTexture(f[k].t); f[k] = null; } f.pide = f.pideAlta = false; f.ve = 0; }

  /* ---- letreros ---- */
  letrero(dib, w, h, viejo) {                                  // dib(ctx,w,h) pinta en puntos de pantalla
    const c = document.createElement('canvas'), k = this.dpr; c.width = Math.ceil(w * k); c.height = Math.ceil(h * k); const x = c.getContext('2d'); x.scale(k, k); dib(x, w, h); const g = this.g, t = viejo?.t && !viejo.muerto ? viejo.t : g.createTexture(); g.activeTexture(g.TEXTURE0); g.bindTexture(g.TEXTURE_2D, t); g.pixelStorei(g.UNPACK_PREMULTIPLY_ALPHA_WEBGL, true); g.texImage2D(g.TEXTURE_2D, 0, g.RGBA, g.RGBA, g.UNSIGNED_BYTE, c); g.pixelStorei(g.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false); g.generateMipmap(g.TEXTURE_2D); this.filtro(g.LINEAR_MIPMAP_LINEAR, g.CLAMP_TO_EDGE); return { t, w, h };
  }

  /* ---- cámara ---- */
  camara({ fov = 35, x = 0, y = 0, dz = 0, tx = 0, ty = 0, gira = 0, sx = 0, sy = 0 }) {   // a z=0 el alto visible siempre es 2
    const f = Math.tan(fov * Math.PI / 360), D = 1 / f + dz, p = [x, y, D], Z = nm3(res3(p, [tx, ty, 0])), X0 = nm3(cz3(Y3, Z)), Y0 = cz3(Z, X0), c = Math.cos(gira), s = Math.sin(gira), X = mas3([X0[0] * c, X0[1] * c, X0[2] * c], Y0, s), Y = cz3(Z, X), A = this.w / this.h, n = .04, l = 30;
    const V = [X[0], Y[0], Z[0], 0, X[1], Y[1], Z[1], 0, X[2], Y[2], Z[2], 0, -pt3(X, p), -pt3(Y, p), -pt3(Z, p), 1], P = [1 / (f * A), 0, 0, 0, 0, 1 / f, 0, 0, -sx, -sy, (l + n) / (n - l), -1, 0, 0, 2 * l * n / (n - l), 0];
    return this.cam = { p, X, Y, Z, f, A, VP: mPor(P, V), fx: X.map(v => v * f * A), fy: Y.map(v => v * f), fz: Z.map((v, i) => -v - X[i] * f * A * sx - Y[i] * f * sy) };
  }
  aPantalla(q) { const m = this.cam.VP, x = m[0] * q[0] + m[4] * q[1] + m[8] * q[2] + m[12], y = m[1] * q[0] + m[5] * q[1] + m[9] * q[2] + m[13], w = m[3] * q[0] + m[7] * q[1] + m[11] * q[2] + m[15]; return [(x / w * .5 + .5) * this.w, (.5 - y / w * .5) * this.h, w]; }
  /* borde de la carta en pantalla, ya doblada: sirve para saber sobre cuál está el dedo */
  borde(c) { const W = c.h * c.asp / 2, H = c.h / 2, o = [], pt = (x, y) => { const k = c.k, ks = k * x, sx = Math.abs(k) > 1e-3 ? Math.sin(ks) / k : x, z = Math.abs(k) > 1e-3 ? (1 - Math.cos(ks)) / k : .5 * k * x * x; o.push(this.aPantalla(mas3(c.p, qGira(c.q, [sx, y, z])))); }; for (let i = 0; i <= 5; i++) pt(mz(-W, W, i / 5), H); for (let i = 0; i <= 5; i++) pt(mz(W, -W, i / 5), -H); return o; }
  bajoEl(x, y, cs) {
    let m = null; for (const c of cs) { if (c.a < .35 || c.bl > .03 || c.sorda) continue; const b = this.borde(c); if (b.some(p => p[2] < .05)) continue; let d = false; for (let i = 0, j = b.length - 1; i < b.length; j = i++) if ((b[i][1] > y) !== (b[j][1] > y) && x < (b[j][0] - b[i][0]) * (y - b[i][1]) / (b[j][1] - b[i][1]) + b[i][0]) d = !d; if (d) { const z = this.lejos(c); if (!m || z < m.z) m = { c, z }; } } return m && m.c;
  }
  lejos(c) { return pt3(res3(this.cam.p, c.p), this.cam.Z); }

  /* ---- un cuadro ---- */
  pon(p, o) { const g = this.g, U = p.u; for (const k in o) { const u = U[k]; if (!u) continue; const x = o[k], t = u[1]; if (t === g.FLOAT) g.uniform1f(u[0], x); else if (t === g.FLOAT_VEC2) g.uniform2fv(u[0], x); else if (t === g.FLOAT_VEC3) g.uniform3fv(u[0], x); else if (t === g.FLOAT_VEC4) g.uniform4fv(u[0], x); else if (t === g.FLOAT_MAT4) g.uniformMatrix4fv(u[0], false, x); else g.uniform1i(u[0], x); } }
  tapador(c, o, i) { const X = qGira(c.q, X3), Y = qGira(c.q, Y3), W = c.h * c.asp / 2; o.set([c.p[0], c.p[1], c.p[2], Math.abs(c.k) > .05 ? Math.sin(Math.min(1.5, Math.abs(c.k) * W)) / Math.abs(c.k) : W, X[0], X[1], X[2], c.dis ? -1 : c.h / 2, Y[0], Y[1], Y[2], c.a * (c.som ?? 1)], i * 12); }
  dibuja(e) {
    const g = this.g, { cam } = this; if (this.perdido || !cam) return; const L = e.luz, comun = { uCam: cam.p, uL: L.p, uLs: L.r, uLc: L.c, uAr: L.arriba, uAb: L.abajo, uS: L.cajas, uE: L.globo || [0, 0, -9, 0], uPi: e.pared.piso ?? -99, uEc: L.globoC || [0, 0, 0], uEl: L.globoL || L.globoC || [0, 0, 0] };
    const vis = e.cartas.filter(c => c.a > .004 && c.h > .001), W = this.cv.width, H = this.cv.height;
    /* 1) sombras en la pared, a un cuarto de tamaño: son suaves, no hace falta más */
    if (!this.fb) { const w = Math.max(8, W >> 2), h = Math.max(8, H >> 2), t = g.createTexture(); g.activeTexture(g.TEXTURE0); g.bindTexture(g.TEXTURE_2D, t); if (this.flo) g.texImage2D(g.TEXTURE_2D, 0, g.RGBA16F, w, h, 0, g.RGBA, g.HALF_FLOAT, null); else g.texImage2D(g.TEXTURE_2D, 0, g.RGBA, w, h, 0, g.RGBA, g.UNSIGNED_BYTE, null); this.filtro(g.LINEAR, g.CLAMP_TO_EDGE); const f = g.createFramebuffer(); g.bindFramebuffer(g.FRAMEBUFFER, f); g.framebufferTexture2D(g.FRAMEBUFFER, g.COLOR_ATTACHMENT0, g.TEXTURE_2D, t, 0); if (g.checkFramebufferStatus(g.FRAMEBUFFER) !== g.FRAMEBUFFER_COMPLETE && this.flo) { this.flo = null; g.bindFramebuffer(g.FRAMEBUFFER, null); return this.dibuja(e); } this.fb = { f, t, w, h }; }
    g.disable(g.DEPTH_TEST); g.disable(g.BLEND); g.bindVertexArray(this.malla.vao); const pared = e.pared.z, tw = new Float32Array(32 * 12), po = vis.filter(c => c.p[2] > pared + .02).sort((a, b) => b.h * b.asp * b.a - a.h * a.asp * a.a).slice(0, 32); po.forEach((c, i) => this.tapador(c, tw, i));
    const vista = { uFx: cam.fx, uFy: cam.fy, uFz: cam.fz, uZ: pared };
    g.bindFramebuffer(g.FRAMEBUFFER, this.fb.f); g.viewport(0, 0, this.fb.w, this.fb.h); g.useProgram(this.pS.pr); this.pon(this.pS, { ...comun, ...vista, uW: tw, uNw: e.pared.sombra > .004 ? po.length : 0, uNo: 0 }); g.drawElements(g.TRIANGLES, this.malla.n, g.UNSIGNED_SHORT, 0);
    /* 2) la pared */
    g.bindFramebuffer(g.FRAMEBUFFER, null); g.viewport(0, 0, W, H); g.clear(g.DEPTH_BUFFER_BIT); g.useProgram(this.pP.pr); g.activeTexture(g.TEXTURE0); g.bindTexture(g.TEXTURE_2D, this.fb.t); this.pon(this.pP, { ...comun, ...vista, uSo: 0, uFo: e.pared.c, uPc: e.pared.pc, uPo: e.pared.poza, uFs: e.pared.sombra, uBa: e.pared.baja || 0, uTe: e.pared.techo || 0, uLa: e.pared.lados || 0, uNe: e.pared.noche || 0, uPan: [W, H] }); g.drawElements(g.TRIANGLES, this.malla.n, g.UNSIGNED_SHORT, 0);
    /* 3) cartas y letreros, de lo más lejano a lo más cercano */
    g.enable(g.BLEND); g.blendFunc(g.ONE, g.ONE_MINUS_SRC_ALPHA); g.enable(g.DEPTH_TEST); g.depthFunc(g.LEQUAL);
    const todo = [...vis.map(c => ({ c, z: c.tras ? this.lejos(c.tras) + .002 : this.lejos(c) })), ...(e.letreros || []).filter(t => t.a > .004 && t.im).map(t => ({ t, z: cam.p[2] - t.z }))].filter(x => x.z > .03).sort((a, b) => b.z - a.z), toc = new Float32Array(24 * 4); let en = null; const usa = p => { if (en !== p) { en = p; g.useProgram(p.pr); this.pon(p, { ...comun, uVP: cam.VP, uF: 0, uRu: 1 }); } }; g.activeTexture(g.TEXTURE1); g.bindTexture(g.TEXTURE_2D, this.tRu);
    /* lo que queda fuera de la pantalla no se dibuja ni se toma en cuenta */
    const kp = this.h / (2 * cam.f); for (const x of todo) { if (!x.c) continue; const c = x.c, r = c.h * Math.hypot(c.asp, 1) / 2, q = this.aPantalla(c.p), R = x.z > r + .06 ? r * kp / (x.z - r) : 1e9; x.f = Math.max(-q[0] - R, q[0] - this.w - R, -q[1] - R, q[1] - this.h - R); }
    const cer = todo.filter(x => x.c && x.f < this.h * .3), tapan = (P, r, yo) => { const o = []; for (const { c } of cer) { if (c === yo || c.a < .05) continue; const Dl = res3(L.p, P), t = pt3(res3(c.p, P), Dl) / pt3(Dl, Dl); if (t <= -.02 || t > .9) continue; const q = mas3(P, Dl, t), d = Math.hypot(...res3(q, c.p)), al = c.h * c.asp * .55 + r + L.r * Math.max(0, t); if (d < al) o.push([d / al + t * .6, c]); } return o.sort((a, b) => a[0] - b[0]).slice(0, 8); };
    for (const x of todo) {
      if (x.c && x.f > 4) continue;
      if (x.t) { const t = x.t; usa(this.pT); const ta = tapan([t.x, t.y, t.z], t.w * .55, null); ta.forEach(([, c], i) => this.tapador(c, toc, i)); g.activeTexture(g.TEXTURE0); g.bindTexture(g.TEXTURE_2D, t.im.t); g.bindVertexArray(this.malla.vao); g.depthMask(false); this.pon(this.pT, { uRe: [t.x, t.y, t.w, t.h], uZt: t.z, uA: t.a, uBl: t.bl || 0, uLb: Math.min(4, Math.abs(t.bl || 0) * 26), uO: toc, uNo: ta.length }); g.drawElements(g.TRIANGLES, this.malla.n, g.UNSIGNED_SHORT, 0); g.depthMask(true); continue; }
      const c = x.c, w = c.h * c.asp, r = c.r ?? .045 * c.h, gr = c.g ?? .012 * c.h, f = c.foto, tx = f?.alta || f?.tex, ve = tx ? f.ve : 0; usa(this.pC); const ta = tapan(c.p, w * .5, c); ta.forEach(([, k], i) => this.tapador(k, toc, i));
      const V = nm3(res3(cam.p, c.p)), N = qGira(c.q, Z3), de = pt3(V, N) >= 0; g.activeTexture(g.TEXTURE0); g.bindTexture(g.TEXTURE_2D, tx ? tx.t : this.tRu);
      const u = { uP: c.p, uQ: c.q, uT: [w, c.h], uK: [c.k || 0, c.ej ? Math.cos(c.ej) : 1, c.ej ? Math.sin(c.ej) : 0, 0], uG: gr, uM: Math.max(c.bl * 1.6, .004), uR: r, uB: c.bl, uA: c.a, uSe: c.se || 0, uBri: c.bri ?? 1, uOsc: c.osc ?? 1, uFoto: ve, uDis: c.dis ? 1 : 0, uTx: [tx ? tx.w : 256, 0, 0, 0], uCanto: e.canto, uPapel: e.papel, uO: toc, uNo: ta.length };
      if (c.bl < .012) { const cn = this.canto(c.asp, r / c.h); g.bindVertexArray(cn.vao); this.pon(this.pC, { ...u, uModo: 1 }); g.drawElements(g.TRIANGLES, cn.n, g.UNSIGNED_SHORT, 0); }
      g.bindVertexArray(this.malla.vao); const dobla = Math.abs(c.k) * w > .9; if (dobla) { u.uK = [...u.uK]; u.uK[3] = de ? -gr / 2 : gr / 2; this.pon(this.pC, { ...u, uModo: 0 }); g.drawElements(g.TRIANGLES, this.malla.n, g.UNSIGNED_SHORT, 0); } u.uK[3] = de ? gr / 2 : -gr / 2; this.pon(this.pC, { ...u, uModo: 0 }); g.drawElements(g.TRIANGLES, this.malla.n, g.UNSIGNED_SHORT, 0);
    }
    g.bindVertexArray(null);
  }
}

/* =====================================================================
   3. Acomodos: dónde va cada carta en cada escena.  A = ancho/alto del escenario
   ===================================================================== */
const DOSPI = Math.PI * 2, GRA = Math.PI / 180;
/* 1ª escena: una espiral alrededor del título. Entra por abajo a la izquierda, pasa por detrás, da la vuelta por la derecha, cruza grande por delante y se va hacia arriba por detrás */
function espiral(A, cel) {
  const x = Math.max(.52, A / 1.43), y = cel ? .82 : 1; const c = [
    [-2.75, -2.7, -.75, .0], [-2.32, -1.42, -.95, -.05], [-1.6, -.36, -1.18, -.1], [-.55, -.06, -1.34, -.06], [.55, .02, -1.4, .0], [1.6, .11, -1.08, .05], [2.15, .1, -.2, .05], [1.66, .05, .62, 0], [.62, .0, .95, 0],
    [-.62, .0, .95, 0], [-1.68, .06, .58, 0], [-2.16, .24, -.24, .04], [-1.62, .47, -1.08, .12], [-.3, .77, -1.4, .16], [1.25, 1.14, -1.52, .16], [2.9, 1.6, -1.6, .14], [4.5, 2.08, -1.66, .12]];
  return new Camino(c.map(p => [p[0] * x, p[1] * y + (cel ? .04 : 0), p[2], p[3]]));
}
/* la segunda cinta, más al fondo: pasa por arriba, da la vuelta por la derecha y regresa por abajo hacia los montones, justo donde la primera deja vacío */
function serpentina(A, cel) {
  const x = Math.max(.52, A / 1.43), y = cel ? .9 : 1; const c = [
    [-4.3, 1.62, -1.9, 0], [-3.1, 1.36, -1.8, .02], [-1.9, 1.21, -1.72, .03], [-.6, 1.17, -1.68, .02], [.7, 1.17, -1.64, -.02], [1.95, 1.06, -1.5, -.06], [2.85, .66, -1.1, -.06], [2.95, .06, -.72, -.02], [2.2, -.36, -.62, .02],
    [1.1, -.5, -.7, .02], [0, -.52, -.86, 0], [-1.1, -.66, -.92, -.03], [-2.1, -1.0, -.8, -.05], [-3.0, -1.6, -.7, -.05]];
  return new Camino(c.map(p => [p[0] * x, p[1] * y, p[2], p[3]]));
}
/* 2ª: dos montones, como discos parados en un cajón y apilados contra la pared */
function monton(lado, j, n, A, cel) {
  const x = Math.max(.5, A / 1.43), u = n > 1 ? j / (n - 1) : 0, r = (Math.sin(j * 12.9898 + lado * 78.2) * 43758.5453) % 1;
  if (lado < 0) return { p: mz3([-2.75 * x, -1.95, 1.18], [-.4 * x, -.52, -1.0], u), q: giro(56 * GRA + r * .05, -19 * GRA + r * .03, -4 * GRA + r * .03), h: cel ? .36 : .5 };
  return { p: cel ? mz3([.36, .3, .2], [1.75, 1.62, -2.1], u) : mz3([.52 * x, .5, .28], [3.1 * x, 2.02, -2.1], u), q: giro(-35 * GRA + r * .07, 13 * GRA, -13 * GRA + r * .06), h: cel ? .34 : .48 };
}
/* las que salen del montón: de frente, en dos columnas, al centro */
function afuera(j, n, A, cel, asp) {
  const col = n === 1 ? 1 : 2, fi = Math.ceil(n / col), gx = .034, gy = cel ? .086 : .05, an = (cel ? .92 : .485) * 2 * A / 1.456, h = Math.min(cel ? .3 : .36, (cel ? .56 : fi > 2 ? 1 : .84) / fi - gy, (an - gx * (col - 1)) / col / asp), w = h * asp, f = j / col | 0, c = j % col, x0 = cel ? 0 : (fi > 2 ? -.045 : .012) * A, enFila = f === fi - 1 && n % col ? 1 : col;
  return { p: [x0 + (c - (enFila - 1) / 2) * (w + gx), (cel ? -.05 : .03) + ((fi - 1) / 2 - f) * (h + gy), .86], q: giro(0, 0, 0), h };
}
/* 3ª: un anillo visto desde adentro: grandes a los lados, chicas al fondo */
function anillo(i, n, vuelta, A, cel, alza) {
  const R = cel ? 1.7 : 2.25, zc = cel ? .32 : .12, g = (i + .5 - n / 2) * DOSPI / n + vuelta, s = Math.sin(g), c = Math.cos(g);
  return { p: [R * s, (cel ? .02 : -.05) + alza, zc - R * c], q: qBase([c, 0, s], [0, 1, 0], [-s, 0, c]), h: cel ? .36 : .42, k: 1 / R, ang: g };
}
/* 4ª: el mismo anillo, acostado y estirado en un túnel hacia la luz */
function tunel(i, vuelta, avance, cel) {
  const R = cel ? 1.12 : 1.36, por = cel ? 7 : 9, g = i * DOSPI / por + vuelta, s = Math.sin(g), c = Math.cos(g), z = .72 - i * (cel ? .15 : .128) + avance;
  return { p: [(cel ? 0 : .12) + R * s, (cel ? -.05 : 0) - R * c, z], q: qBase([c, s, 0], [0, 0, -1], [-s, c, 0]), h: cel ? .5 : .46, k: 1 / R };
}
/* de un acomodo a otro: la carta se levanta hacia la cámara y llega con peso, sin rebotar */
function cruza(a, b, t, alza = .35) {
  const e = suave(t), arco = Math.sin(Math.PI * e) * alza; return { p: mas3(mz3(a.p, b.p, e), Z3, arco), q: qMz(a.q, b.q, e), h: mz(a.h, b.h, e), k: mz(a.k || 0, b.k || 0, e), a: mz(a.a ?? 1, b.a ?? 1, e), bl: mz(a.bl || 0, b.bl || 0, e), osc: mz(a.osc ?? 1, b.osc ?? 1, e) };
}

/* =====================================================================
   4. Luces: el estudio de día (tema claro), de noche (oscuro) y el túnel
   ===================================================================== */
const caja3 = (c, w, h, f, mira = [0, 0, 0]) => { const Z = nm3(res3(mira, c)), X = nm3(cz3(Math.abs(Z[1]) > .95 ? Z3 : Y3, Z)), Y = cz3(Z, X); return [...c, w, ...X, h, ...Y, f]; };
const LUCES = {
  light: { p: [-2.3, 3.3, 4.3], r: 1.25, c: [.80, .785, .76], arriba: [.40, .405, .415], abajo: [.27, .262, .25], cajas: [...caja3([-2.4, 3.4, 3.4], 1.5, 1.0, 1.9), ...caja3([-1.75, .7, 3.5], .34, 2.3, 2.3), ...caja3([3.7, .6, 2.3], .42, 2.2, 2.2)], sombra: .34, pc: [.055, .058, .062], poza: [-.1, .25, 2.3, 1], canto: [.80, .775, .72], papel: [.79, .765, .71] },
  dark: { p: [-2.0, 3.2, 3.9], r: 1.1, c: [.80, .775, .74], arriba: [.17, .175, .19], abajo: [.075, .07, .066], cajas: [...caja3([-2.5, 3.3, 3.0], 1.35, .8, 2.3), ...caja3([-1.75, .8, 3.4], .24, 2.3, 1.7), ...caja3([3.6, .7, 2.1], .32, 2.2, 2.3)], sombra: .82, pc: [.0185, .0172, .0155], poza: [-.15, .2, 1.9, 1], canto: [.62, .59, .54], papel: [.42, .40, .37] },
};
const mzL = (a, b, t) => { const o = {}; for (const k in a) o[k] = Array.isArray(a[k]) ? a[k].map((x, i) => mz(x, b[k][i], t)) : mz(a[k], b[k], t); return o; };

/* =====================================================================
   5. Textos propios (lo demás sale de los textos de la app)
   ===================================================================== */
const TX = {
  es: { hoy: 'hoy suena', tuyo: 'lo tuyo.', masPor: 'Más portadas', sigPag: 'Siguiente página', antPor: 'Portadas anteriores', sigPor: 'Portadas siguientes', finA: 'Y hay más,', finB: 'sigue', finC: 'hacia arriba.', unaPl: 'Playlist', unArt: 'Artista', tuyas: '{p} canciones tuyas', e_descargas: 'Lo que descargaste', partes: 'Partes del inicio', nPor: 'Portadas', nMon: 'Montones', nBus: 'Buscar', nEst: 'Estantes', mezcla: 'Poner mi mezcla', miMezcla: 'Mi mezcla de hoy',
    monton: 'Todo empieza con un montón de portadas. Señala un nombre y *salen las suyas.*', montonT: 'Todo empieza con un montón de portadas. Toca un nombre y *salen las suyas.*', paraHoy: '{p} para hoy', ver: 'Ver los {p}', oir: '¿Qué quieres *oír?*', oirD: 'Un artista, un disco, una canción o un link.', buscarAqui: 'Buscar música', ej: 'Escribe aquí',
    tunel: 'Esta mezcla sale de *lo que escuchas,* de lo que te gusta y de la gente que sigues. Mientras más la usas, *más se parece a ti.*', cGusta: 'me gusta', cListas: 'playlists', cSigues: 'que sigues', estantes: 'Tus *estantes*', volver: 'Volver a los montones', pasa: 'Pasa los discos', de: '{p} de {q}', abreDisco: 'Abrir', tocaDisco: 'Reproducir', discos: 'Discos', gira: 'Arrastra para girar' },
  en: { hoy: 'today it plays', tuyo: 'your music.', masPor: 'More covers', sigPag: 'Next page', antPor: 'Previous covers', sigPor: 'Next covers', finA: 'There’s more,', finB: 'now', finC: 'swipe up.', unaPl: 'Playlist', unArt: 'Artist', tuyas: '{p} songs of yours', e_descargas: 'What you downloaded', partes: 'Parts of home', nPor: 'Covers', nMon: 'Piles', nBus: 'Search', nEst: 'Shelves', mezcla: 'Play my mix', miMezcla: 'My mix for today',
    monton: 'It all starts with a pile of covers. Point at a name and *its own come out.*', montonT: 'It all starts with a pile of covers. Tap a name and *its own come out.*', paraHoy: '{p} for today', ver: 'See all {p}', oir: 'What do you want to *hear?*', oirD: 'An artist, an album, a song or a link.', buscarAqui: 'Search music', ej: 'Type here',
    tunel: 'This mix comes from *what you listen to,* what you like and the people you follow. The more you use it, *the more it sounds like you.*', cGusta: 'likes', cListas: 'playlists', cSigues: 'following', estantes: 'Your *shelves*', volver: 'Back to the piles', pasa: 'Flip through the records', de: '{p} of {q}', abreDisco: 'Open', tocaDisco: 'Play', discos: 'Albums', gira: 'Drag to spin' },
  pt: { hoy: 'hoje toca', tuyo: 'o seu som.', masPor: 'Mais capas', sigPag: 'Próxima página', antPor: 'Capas anteriores', sigPor: 'Próximas capas', finA: 'E tem mais,', finB: 'siga', finC: 'para cima.', unaPl: 'Playlist', unArt: 'Artista', tuyas: '{p} músicas suas', e_descargas: 'O que você baixou', partes: 'Partes do início', nPor: 'Capas', nMon: 'Pilhas', nBus: 'Buscar', nEst: 'Estantes', mezcla: 'Tocar minha mistura', miMezcla: 'Minha mistura de hoje',
    monton: 'Tudo começa com uma pilha de capas. Aponte um nome e *saem as dele.*', montonT: 'Tudo começa com uma pilha de capas. Toque em um nome e *saem as dele.*', paraHoy: '{p} para hoje', ver: 'Ver os {p}', oir: 'O que você quer *ouvir?*', oirD: 'Um artista, um disco, uma música ou um link.', buscarAqui: 'Buscar música', ej: 'Escreva aqui',
    tunel: 'Esta mistura vem *do que você escuta,* do que você curte e de quem você segue. Quanto mais você usa, *mais se parece com você.*', cGusta: 'curtidas', cListas: 'playlists', cSigues: 'seguindo', estantes: 'Suas *estantes*', volver: 'Voltar às pilhas', pasa: 'Passe os discos', de: '{p} de {q}', abreDisco: 'Abrir', tocaDisco: 'Tocar', discos: 'Discos', gira: 'Arraste para girar' },
};
const tx = (k, p, q) => ((TX[lang] || TX.es)[k] ?? TX.es[k] ?? k).replace('{p}', p ?? '').replace('{q}', q ?? '');
/* "todo *esto*" → palabras sueltas, con lo marcado en cursiva; cada palabra se enciende al ir bajando */
const palabras = s => { let it = false; return s.split(' ').map(w => { const a = w.startsWith('*'), z = w.endsWith('*'); if (a) it = true; const x = esc(w.replace(/\*/g, '')), h = `<span class="i3-w">${it ? `<em>${x}</em>` : x}</span>`; if (z) it = false; return h; }).join(' '); };
const llano = s => s.replace(/\*/g, ''), realza = s => esc(s).replace(/\*([^*]+)\*/g, '<em>$1</em>');
/* de dónde salió una portada: «Tus Me gusta», «De tu playlist …» */
const deDonde = g => TX.es['e_' + g.clave] ? tx('e_' + g.clave, g.param) : t('e_' + g.clave, g.param);

/* =====================================================================
   6. Portadas propias: la carátula de cada playlist y el afiche de cada artista, impresos con las fotos de sus canciones
   ===================================================================== */
/* una miniatura ya sin franjas: su imagen, qué parte sirve y si por dentro es una carátula cuadrada */
async function mini(E, id) {
  const m = /^https:/.test(id) ? id : `https://i.ytimg.com/vi/${id}/hqdefault.jpg`, y = /^https:\/\/i\.ytimg\.com\/vi\/([\w-]{11})\//.exec(m);
  for (const u of y ? [`https://i.ytimg.com/vi/${y[1]}/hq720.jpg`, `https://i.ytimg.com/vi/${y[1]}/hqdefault.jpg`] : [m]) try { const r = await fetch(u, { mode: 'cors', credentials: 'omit' }); if (!r.ok) continue; const b = await createImageBitmap(await r.blob()); if (b.width <= 130) { b.close(); continue; } const f = { asp: 16 / 9 }, rec = E.recorte(b, f); return { b, rec, disco: f.asp === 1 }; } catch (_) { }
  return null;
}
const cubre = (g, m, x, y, w, h) => { let [X, Y, W, H] = m.rec; const a = w / h; if (W / H > a) { const n = H * a; X += (W - n) / 2; W = n; } else { const n = W / a; Y += (H - n) / 2; H = n; } g.drawImage(m.b, X, Y, W, H, x, y, w, h); };
/* el color de la obra, oscuro y con cuerpo, para que el fondo salga de la misma foto */
const tinte = (c, x, y, w, h) => { const t = document.createElement('canvas'); t.width = t.height = 6; const g = t.getContext('2d', { willReadFrequently: true }); g.drawImage(c, x, y, w, h, 0, 0, 6, 6); const d = g.getImageData(0, 0, 6, 6).data; let r = 0, v = 0, a = 0, s = 0; for (let i = 0; i < d.length; i += 4) { const q = Math.max(d[i], d[i + 1], d[i + 2]) - Math.min(d[i], d[i + 1], d[i + 2]) + 12; r += d[i] * q; v += d[i + 1] * q; a += d[i + 2] * q; s += q; } const k = 46 / Math.max(46, Math.max(r, v, a) / s); return `rgb(${[r, v, a].map(z => Math.round(z / s * k)).join()})`; };
/* el nombre en una o dos líneas, tan grande como quepa */
function letrasDe(g, txt, ancho, max, min, lineas = 2) {
  const parte = f => { g.font = `${f}px ${LETRA}`; if ('letterSpacing' in g) g.letterSpacing = -f * .045 + 'px'; const l = ['']; for (const w of txt.split(/\s+/)) { const p = l.at(-1) ? l.at(-1) + ' ' + w : w; if (!l.at(-1) || g.measureText(p).width <= ancho) l[l.length - 1] = p; else l.push(w); } return l; };
  let f = max, l = parte(f); while (f > min && (l.length > lineas || l.some(x => g.measureText(x).width > ancho))) l = parte(f -= 2);
  if (l.length > lineas) { l = l.slice(0, lineas); l[lineas - 1] += '…'; } l = l.map(x => { if (g.measureText(x).width <= ancho) return x; while (x.length > 2 && g.measureText(x + '…').width > ancho) x = x.slice(0, -1); return x.replace(/…?$/, '…'); }); return { f, l };
}
const lienzo = (w, h) => { const c = document.createElement('canvas'); c.width = w; c.height = h; const g = c.getContext('2d'); g.imageSmoothingQuality = 'high'; g.textBaseline = 'alphabetic'; return [c, g]; };
/* playlist: cuatro de sus portadas y una etiqueta de papel pegada encima, como la de un disco nuevo */
async function caratula(E, nombre, pie, ids) {
  await conLetra; const L = 768, ms = (await Promise.all(ids.map(i => mini(E, i)))).filter(Boolean); if (!ms.length) throw new Error('sin fotos'); const [c, g] = lienzo(L, L), m = L / 2;
  if (ms.length < 4) cubre(g, ms[0], 0, 0, L, L); else ms.forEach((x, k) => cubre(g, x, k % 2 * m, (k >> 1) * m, m, m)); ms.forEach(x => x.b.close());
  const { f, l } = letrasDe(g, nombre, 540, 66, 34), W = Math.max(...l.map(x => g.measureText(x).width)), alto = l.length * f * 1.08 + 92, x = 34, w = Math.min(L - 68, Math.max(W, 210) + 64), y = L - 34 - alto;
  g.save(); g.shadowColor = 'rgba(0,0,0,.5)'; g.shadowBlur = 26; g.shadowOffsetY = 7; const pa = g.createLinearGradient(0, y, 0, y + alto); pa.addColorStop(0, '#f8f4ea'); pa.addColorStop(1, '#ece6d8'); g.fillStyle = pa; g.beginPath(); g.roundRect(x, y, w, alto, 13); g.fill(); g.restore();
  g.fillStyle = '#16130f'; l.forEach((t, k) => g.fillText(t, x + 30, y + 22 + f * (.84 + k * 1.08))); if ('letterSpacing' in g) g.letterSpacing = '0px'; g.font = '27px Arial,sans-serif'; g.fillStyle = 'rgba(22,19,15,.66)'; g.fillText(pie, x + 31, y + alto - 27); return c;
}
/* artista: su foto a todo lo ancho con el nombre encima; si lo que hay es la carátula de un disco, va entera a la derecha */
async function afiche(E, nombre, pie, fotos) {
  await conLetra; const W = 1024, H = 576; let m = null; for (const u of fotos) { const x = await mini(E, u); if (!x) continue; if (!m) m = x; if (!x.disco) { if (m !== x) m.b.close(); m = x; break; } if (m !== x) x.b.close(); } if (!m) throw new Error('sin fotos'); const [c, g] = lienzo(W, H);
  let ancho = 860, y = H - 86; if (m.disco) { cubre(g, m, W - H, 0, H, H); const t = tinte(c, W - H, 0, H, H); g.fillStyle = t; g.fillRect(0, 0, W - H, H); const d = g.createLinearGradient(W - H - 1, 0, W - H + 150, 0); d.addColorStop(0, t); d.addColorStop(1, t.replace('rgb', 'rgba').replace(')', ',0)')); g.fillStyle = d; g.fillRect(W - H - 1, 0, 151, H); ancho = 520; }
  else { cubre(g, m, 0, 0, W, H); const d = g.createLinearGradient(0, H, W * .28, H * .1); d.addColorStop(0, 'rgba(8,7,9,.9)'); d.addColorStop(.5, 'rgba(8,7,9,.5)'); d.addColorStop(1, 'rgba(8,7,9,0)'); g.fillStyle = d; g.fillRect(0, 0, W, H); } m.b.close();
  const { f, l } = letrasDe(g, nombre, ancho, m.disco ? 88 : 112, 40); g.fillStyle = '#fff'; g.shadowColor = 'rgba(0,0,0,.45)'; g.shadowBlur = 18; l.forEach((t, k) => g.fillText(t, 44, y - (l.length - 1 - k) * f * 1.04)); g.shadowBlur = 0; if ('letterSpacing' in g) g.letterSpacing = '0px'; g.font = '29px Arial,sans-serif'; g.fillStyle = 'rgba(255,255,255,.84)'; g.fillText(pie, 46, H - 40); return c;
}

/* =====================================================================
   6. El Inicio: una sola escena fija que cambia mientras se baja
   ===================================================================== */
const TM = { mon: [.1, 1.02], ani: [2.14, 2.82], tun: [3.48, 4.24], fin: [5.14, 5.68], total: 5.74 }, IRA = [0, 1.4, 3.2];
/* cuántas portadas hay para pasar de lado, entre las dos cintas; la separación entre una y otra; y cuántas de cada estante quedan a mano en los montones */
const EN_CINTAS = 400, EN_CINTAS_CEL = 200, HUECO = .045, CUANTAS = 6, POR_FILA = 15, LETRA = '"Arial Black","Archivo Black",Arial,sans-serif', AP = .048;
/* en el iPhone no viene Arial Black: ahí entra una casi igual, y el título se vuelve a pintar cuando llega */
const hayNegra = (() => { const g = document.createElement('canvas').getContext('2d'); g.font = '40px monospace'; const a = g.measureText('Buenos').width; g.font = '40px "Arial Black",monospace'; return g.measureText('Buenos').width !== a; })();
const conLetra = hayNegra ? null : document.fonts.load('40px "Archivo Black"', 'Aáñ¿').catch(() => { });
const EN_LISTA = 14;                                          // cuántos estantes caben en la lista de los montones; los demás están abajo
const urlsDe = v => { const m = v.miniatura || '', y = /^https:\/\/i\.ytimg\.com\/vi\/([\w-]{11})\//.exec(m); return y ? [`https://i.ytimg.com/vi/${y[1]}/hq720.jpg`, `https://i.ytimg.com/vi/${y[1]}/hqdefault.jpg`, m] : [m]; };
const MANDO = 'button,form,a,.i3-riel';                       // lo que se toca por su cuenta: ahí no se arrastra la cinta
const cuadrada = v => /^(loc|sc):/.test(v.id || ''), colorDe = k => aHex(getComputedStyle(document.documentElement).getPropertyValue(k));
const tapada = () => { const m = $('#modal'); return document.hidden || !!window.Vinilos?.abierto || (m.classList.contains('on') && !m.classList.contains('pip')); };

const esYT = id => /^[\w-]{11}$/.test(id || '');
/* dos del mismo artista suelen traer la misma carátula: que no queden una junto a la otra */
const separa = l => { const de = x => (x.v.canal || x.v.titulo || '').toLowerCase().replace(/\s*-\s*topic$/, ''); for (let i = 1; i < l.length; i++) { const cer = new Set(l.slice(Math.max(0, i - 5), i).map(de)); if (!cer.has(de(l[i]))) continue; const k = l.findIndex((x, q) => q > i && !cer.has(de(x))); if (k > 0) l.splice(i, 0, l.splice(k, 1)[0]); } return l; };
/* el dibujito del gesto: un punto que corre por su carril (de lado o hacia arriba, según el estilo) */
const GESTO = '<svg width="28" height="16" viewBox="0 0 28 16" fill="none" stroke="currentColor" stroke-width="1.4" aria-hidden="true"><rect x=".7" y=".7" width="26.6" height="14.6" rx="7.3"/><circle cx="20" cy="8" r="2.6" fill="currentColor" stroke="none"/></svg>';

class Casa {
  constructor() {
    this.E = taller(); this.cv = this.E.cv;
    this.cs = []; this.t = this.tv = 0; this.px = this.py = this.cx = this.cy = 0; this.vuelta = 0; this.vg = 0; this.base = []; this.tA = []; this.tB = []; this.vA = []; this.vB = []; this.elenco = null; this.vez = 0; this.alSaludo(true); this.sel = -1; this.entra = 0; this.sobre = null; this.quieto = performance.now(); this.vida = 1; this.lento = 0; this.tope = 2;
    this.fr = ts => this.cuadro(ts); this.ob = new ResizeObserver(() => { this.mide(); this.despierta(); });
    addEventListener('scroll', () => { if (this.activo) { this.despierta(); this.asienta(); } }, { passive: true }); for (const k of ['touchstart', 'touchend', 'touchcancel']) addEventListener(k, ev => { this.dedo = ev.touches.length > 0; if (this.activo && !this.dedo) this.asienta(); }, { passive: true }); addEventListener('pointermove', () => { if (this.activo) this.despierta(); }, { passive: true }); addEventListener('keydown', () => this.activo && this.despierta());
    document.addEventListener('visibilitychange', () => this.activo && this.despierta()); addEventListener('focus', () => this.activo && this.despierta());
    addEventListener('keydown', ev => { if (ev.key !== 'Escape' || !this.activo || this.abto == null || $('#menu') || tapada()) return; ev.preventDefault(); ev.stopImmediatePropagation(); this.cierra(); }, true);
    /* sin nada sonando, las flechas de lado también pasan portadas (con el reproductor abierto adelantan la canción) */
    addEventListener('keydown', ev => { const n = { ArrowLeft: -1, ArrowRight: 1 }[ev.key]; if (!n || !this.activo || enModal || !this.enPortadas() || ev.metaKey || ev.ctrlKey || ev.altKey || ev.shiftKey || ev.defaultPrevented || $('#menu') || $('#mAjustes').classList.contains('on') || $('#mDlg').classList.contains('on') || tapada() || document.activeElement?.closest?.('input,textarea,select')) return; ev.preventDefault(); this.corre(n * (ev.repeat ? 1.1 : 2.6)); });
  }
  /* ---- armar la página ---- */
  html(d) {
    const nav = [['nPor', 0], ['nMon', 1], ['nBus', 2], ['nEst', 3]], es = d ? d.estantes || [] : [], tot = new Set(es.flatMap(e => e.videos.map(v => v.id))).size, cif = [[st.likes.size, 'cGusta', 'likes'], [st.playlists.length, 'cListas', 'playlists'], [st.siguiendo.length, 'cSigues', 'siguiendo']].filter(x => x[0]);
    return `<div class="i3" id="i3"><div class="i3-pista"><div class="i3-fijo">
      <h1 class="vh">${esc(saludo())}, ${esc(tx('hoy') + ' ' + tx('tuyo'))}</h1>
      <nav class="i3-nav" aria-label="${esc(tx('partes'))}">${nav.map(([k, i]) => `<button type="button" data-i3="ir" data-n="${i}"${i ? '' : ' aria-current="true"'}>${esc(tx(k))}</button>`).join('')}</nav>
      <button class="i3-mez" type="button" data-i3="mezcla">${svg(I.play, 14, 'currentColor')}<span>${esc(tx('mezcla'))}</span></button>
      <div class="i3-b i3-por"><p class="i3-sub">${esc(t('subInicio'))}</p>
        <div class="i3-pas"><p class="i3-dice"><span class="i3-delado">${GESTO}${esc(tx('masPor'))}</span><button type="button" class="i3-arriba" data-i3="ir" data-n="1">${GESTO}${esc(tx('sigPag'))}</button></p>
          <div class="i3-riel"><button type="button" data-i3="pasa" data-n="-1" aria-label="${esc(tx('antPor'))}">${svg(I.izq, 17)}</button><input type="range" min="0" max="1000" value="0" aria-label="${esc(tx('nPor'))}"><button type="button" data-i3="pasa" data-n="1" aria-label="${esc(tx('sigPor'))}">${svg(I.der, 17)}</button><span class="i3-van"></span></div></div></div>
      <section class="i3-b i3-mon" inert><p class="i3-hora"><time></time><span>${tot ? esc(tx('paraHoy', tot)) : ''}</span></p><p class="i3-gr">${palabras(tx(matchMedia('(hover:hover)').matches ? 'monton' : 'montonT'))}</p>
        <div class="i3-todo" tabindex="-1" role="region" hidden></div><div class="i3-tt" hidden><h2></h2><button type="button" data-i3="cierra">${svg(I.izq, 16)}<span>${esc(tx('volver'))}</span></button></div>
        <div class="i3-li" role="group" aria-label="${esc(tx('nEst'))}">${es.slice(0, EN_LISTA).map((e, i) => `<button type="button" data-i3="est" data-n="${i}" aria-pressed="false"><span>${esc(t('e_' + e.clave, e.param))}</span><sup>${e.videos.length}</sup></button>`).join('')}</div><button class="i3-ver" type="button" data-i3="ver" hidden></button><div class="i3-pies" aria-hidden="true">${'<p></p>'.repeat(6)}</div></section>
      <section class="i3-b i3-bus" inert><h2>${realza(tx('oir'))}</h2><form class="i3-fo" role="search"><svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.6-3.6"/></svg><input type="search" autocomplete="off" spellcheck="false" enterkeyhint="search" aria-label="${esc(tx('buscarAqui'))}" placeholder="${esc(tx('ej'))}"><button type="submit" aria-label="${esc(tx('buscarAqui'))}">${svg(I.der, 18)}</button><div class="i3-su" role="listbox" hidden></div></form><p class="i3-bd">${esc(tx('oirD'))}</p><div class="i3-ch">${(d?.chips || []).filter(c => c.length < 27).slice(0, 10).map(c => `<button type="button" data-i3="chip" data-q="${esc(c)}">${esc(c)}</button>`).join('')}</div></section>
      <section class="i3-b i3-tun" inert><p class="i3-gt">${palabras(tx('tunel'))}</p><ul class="i3-ci">${cif.map(([n, k, v]) => `<li><button type="button" data-v="${v}"><b data-n="${n}">${n}</b><span>${esc(tx(k))}</span></button></li>`).join('')}</ul></section>
      <div class="i3-rot" aria-hidden="true"><b></b><span></span></div></div></div>
      <div class="i3-est" id="i3est">${this.luego ? '' : this.estantes(d)}</div></div>`;
  }
  estantes(d) { if (!d) return ''; const [h, ...l] = this.repisas(d); return h + (l.join('') || `<p class="vacio">${t('sinNada')}</p>`); }
  repisas(d) {
    const v = d.destacado;
    return [`<h2 class="i3-et">${realza(tx('estantes'))}</h2>`, ...(d.estantes || []).map((e, k) => `<section class="est arco" aria-labelledby="eh${k}"><div class="cab"><span class="num" aria-hidden="true">${String(k + 1).padStart(2, '0')}</span><h2 id="eh${k}">${esc(t('e_' + e.clave, e.param))}</h2><div class="flechas"><button type="button" data-mov="-1" data-f="f${k}" aria-label="${t('anterior')}">${svg(I.izq, 16)}</button><button type="button" data-mov="1" data-f="f${k}" aria-label="${t('siguiente')}">${svg(I.der, 16)}</button></div></div><div class="fila" id="f${k}">${(k === 0 && v ? [v, ...e.videos.filter(x => x.id !== v.id)] : e.videos).map(x => card(x)).join('')}</div></section>`)];
  }
  monta(d) {
    const antes = this.el?.isConnected ? { y: scrollY } : null; this.d = d; this.luego = !antes && !!d; pool = []; if (d) ultimosChips = d.chips || [];
    const f = document.activeElement?.closest?.('.i3-fo') ? [this.inp.value, this.inp.selectionStart] : null, sel = this.sel, tenia = this.abto != null && d ? this.todo.scrollTop : null; this.abto = null; this.hojas = []; const previo = sinSalto; if (antes) sinSalto = true; pintar(this.html(d)); sinSalto = previo;
    const el = this.el = $('#i3'), q = s => el.querySelector(s); this.fijo = q('.i3-fijo'); this.pista = q('.i3-pista'); this.fijo.prepend(this.cv); this.B = { por: q('.i3-por'), mon: q('.i3-mon'), bus: q('.i3-bus'), tun: q('.i3-tun') }; this.rot = q('.i3-rot'); this.inp = q('.i3-fo input'); this.su = q('.i3-su'); this.ver = q('.i3-ver'); this.todo = q('.i3-todo'); this.tt = q('.i3-tt'); this.pies = [...q('.i3-pies').children]; this.navs = [...q('.i3-nav').children]; this.lis = [...q('.i3-li').children]; this.pal = { mon: [...el.querySelectorAll('.i3-gr .i3-w')], tun: [...el.querySelectorAll('.i3-gt .i3-w')] }; this.nums = [...el.querySelectorAll('.i3-ci b')]; this.sub = q('.i3-sub'); this.riel = q('.i3-riel input'); this.van = q('.i3-van'); this.viaje = null; this.sosten = 0; this.hora = q('.i3-hora time'); this.puesto = {}; this.lt = null; this.sel = -1; this.osc = this.nv = this._ab = this.hh = this.pasa = this._q = this._n = this._z = null; this.salta = performance.now() + 700; $('#main').classList.add('con3d');
    if (d) { this.reparte(d); if (sel >= 0 && sel < this.lis.length) { this.elige(sel); if (tenia != null) { this.abre(); this.todo.scrollTop = tenia; } } } this.oye(); this.ob.disconnect(); this.ob.observe(this.fijo); this.activo = true; this.E.alVolver = () => { this.lt = null; this.despierta(); }; this.E.alLlegar = () => this.despierta(); this.mide(); if (antes) scrollTo(0, antes.y); if (f) { this.inp.value = f[0]; this.inp.focus({ preventScroll: true }); this.inp.setSelectionRange(f[1], f[1]); }
    if (this.luego) { this.luego = false; const E = q('#i3est'), l = this.repisas(d); if (l.length < 2) E.innerHTML = this.estantes(d); else if (document.hidden) { E.innerHTML = l.join(''); arcos.mira(el); } else { const pone = () => { if (this.el !== el || !el.isConnected) return; E.insertAdjacentHTML('beforeend', l.shift()); arcos.mira(el); if (l.length) requestAnimationFrame(pone); }; requestAnimationFrame(() => requestAnimationFrame(pone)); } } else arcos.mira(el); this.despierta(); conLetra?.then(() => { this.lt = null; this.despierta(); });
  }
  desmonta() { if (!this.activo) return; this.activo = false; clearTimeout(this.asi); this.ob.disconnect(); cancelAnimationFrame(this.raf); this.raf = 0; clearTimeout(this.rev); clearInterval(this.esc); $('#main').classList.remove('con3d'); this.sobre = null; }
  /* qué portada va en cada carta. Las de los montones: una de cada estante por vuelta, para que haya de todo */
  reparte(d) {
    const cel = innerWidth < 700, cl = lang + cel; if (d === this.dR && cl === this.clR) { this.elenco = null; return; } if (d !== this.dR) this.alSaludo(true); this.dR = d; this.clR = cl; this.elenco = null;
    const es = (d.estantes || []).slice(0, EN_LISTA).map(e => e.videos.filter(v => v.miniatura)), N = this.N = cel ? 64 : 130, k = tope(Math.ceil(N / Math.max(1, es.length)) + 2, 4, 40), ya = new Set(), l = [], viejas = new Map([...this.base, ...this.tA, ...this.tB].map(c => [c.v.id, c]));
    const mete = (v, e, j) => { if (l.length < N && !ya.has(v.id)) { ya.add(v.id); l.push({ v, e, j }); } }; const doble = es.map((_, e) => /^(gusta|historial|youtube)$/.test(d.estantes[e].clave) ? 2 : 1); for (let j = 0; j < k; j++) es.forEach((vs, e) => { for (let q = 0; q < doble[e]; q++) { const v = vs[j * doble[e] + q]; if (v) mete(v, e, j); } });
    const carta = (v, de) => { const asp = v.asp || (cuadrada(v) ? 1 : 16 / 9), c = viejas.get(v.id) || { p: [0, 0, 0], q: [0, 0, 0, 1], sal: 0, enf: 0 }; viejas.set(v.id, c); const foto = this.E.foto(v.hace ? v.id + lang : urlsDe(v), asp); if (v.hace) foto.hace = v.hace; return Object.assign(c, { v, de, e: -1, j: 99, m: null, tira: -1, n: 0, s: 0, asp: foto.asp, foto, se: (this.se = ((this.se || 0) + .381) % 1), k: 0, a: 0, bl: 0, h: .5, osc: 1 }); };
    const cu = es.map(() => 0); this.base = separa(l).map(({ v, e }) => Object.assign(carta(v, d.estantes[e]), { e, j: cu[e]++ })); this.otras = es.map(vs => vs.filter(v => !ya.has(v.id)));
    /* las cintas: una de sus estantes, una de las de más (de cada playlist, de cada artista, lo que bajó, lo que no suena hace rato) y, cada tantas, la carátula de una playlist o el afiche de un artista */
    const T = cel ? EN_CINTAS_CEL : EN_CINTAS, vistas_ = new Set(this.base.map(c => c.v.id)), nueva = (v, de) => { if (vistas_.has(v.id)) return null; vistas_.add(v.id); return carta(v, de); };
    const deEst = [...this.base], resto = []; for (let j = 0, hay = true; hay; j++) { hay = false; for (const e of d.estantes || []) { const v = e.videos[j]; if (v) { hay = true; if (v.miniatura && !vistas_.has(v.id)) resto.push([v, e]); } } }
    const gr = d.mas?.grupos || [], extra = []; for (let j = 0, hay = true; hay; j++) { hay = false; for (const g of gr) { const v = g.videos[j]; if (v) { hay = true; if (v.miniatura) extra.push([v, g]); } } }
    const obra = this.obras(d), todas = []; let i = 0, x = 0, o = 0; while (todas.length < T) { const antes = todas.length; if (o < obra.length && todas.length % 7 === 4) todas.push(carta(obra[o], obra[o++])); let c = null; if (i < deEst.length) c = deEst[i++]; else while (!c && i - deEst.length < resto.length) c = nueva(...resto[i++ - deEst.length]); if (c && todas.length < T) todas.push(c); c = null; while (!c && x < extra.length) c = nueva(...extra[x++]); if (c && todas.length < T) todas.push(c); if (todas.length === antes && o >= obra.length) break; if (todas.length === antes) todas.push(carta(obra[o], obra[o++])); }
    this.sobra = [...resto.slice(Math.max(0, i - deEst.length)), ...extra.slice(x)].filter(([v]) => !vistas_.has(v.id));
    const A = [], B = []; todas.forEach((c, k) => (k % 4 === 0 || k % 4 === 3 ? A : B).push(c)); [this.tA, this.tB] = [A, B].map((t, k) => separa(t).map((c, n) => Object.assign(c, { tira: k, n })));
    this.cs = []; this.E.limpia(new Set([...this.base, ...this.tA, ...this.tB].map(c => c.foto))); this.surte(true);
  }
  /* sus playlists y sus artistas también son portadas: una carátula impresa por playlist y un afiche por artista */
  obras(d) {
    const pl = (st.playlists || []).filter(l => (l.ids || []).filter(esYT).length >= 4).map(l => { const y = l.ids.filter(esYT), p = Math.max(1, Math.floor(y.length / 4)); return { id: 'pl:' + l.id, asp: 1, titulo: l.nombre, canal: tx('unaPl'), pie: textoCanciones(l.total), abre: () => ir('pl:' + l.id), hace: E => caratula(E, l.nombre, textoCanciones(l.total), [0, 1, 2, 3].map(k => y[k * p])) }; });
    const ar = (d.mas?.artistas || []).map(a => ({ id: 'ar:' + a.nombre, asp: 16 / 9, titulo: a.nombre, canal: tx('unArt'), pie: tx('tuyas', a.total), abre: () => canal(a.nombre, a.url, a.vid), hace: E => afiche(E, a.nombre, tx('tuyas', a.total), a.fotos) }));
    /* las playlists salen salteadas, pero siempre en el mismo orden mientras el Inicio sea el mismo */
    const paso = pl.length > 40 ? 7 : 3, l = []; for (let k = 0; k < pl.length; k++) l.push(pl[k * paso % pl.length]); const lp = [...new Set([...l, ...pl])], out = []; for (let k = 0; k < Math.max(lp.length, ar.length); k++) { if (ar[k]) out.push(ar[k]); if (lp[k]) out.push(lp[k]); } return out.slice(0, 64);
  }
  mide() {
    if (!this.fijo?.isConnected) return; const w = this.fijo.clientWidth, h = this.fijo.clientHeight; if (!w || !h) return; this.tp = null; this.yEst = null; this.W = w; this.H = h; this.A = w / h; this.cel = w < 700; this.E.cel = innerWidth < 700; this.E.mide(w, h, Math.min(devicePixelRatio || 1, this.tope)); this.pista.style.height = Math.round(h * (TM.total + 1)) + 'px'; this.cam = espiral(this.A, this.cel); this.cam2 = serpentina(this.A, this.cel); this.orillas(); this.lt = null; this.puesto = {};
  }
  /* ---- título: se dibuja dentro de la escena, así las portadas le hacen sombra de verdad ---- */
  letras(deFin) {
    const ace = colorDe('--acento'), tin = colorDe('--tinta'), cl = [this.W, this.H, this.E.dpr, tin, ace, lang, saludo()].join(), k = deFin ? 'lf' : 'lt'; if (this[k]?.cl === cl) return; const lin = deFin ? [[tx('finA'), ''], [tx('finB') + ' ', tx('finC')]] : [[saludo() + ',', ''], [tx('hoy') + ' ', tx('tuyo')]], m = document.createElement('canvas').getContext('2d'); m.font = `100px ${LETRA}`; const an = (a, b) => m.measureText(a + b).width / 100 - AP * (a + b).length, mx = Math.max(...lin.map(l => an(...l))), fs = Math.min(this.H * (this.cel ? .13 : .16), this.W * (this.cel ? .91 : .84) / mx), U = 2 / this.H;
    const im = lin.map(([a, b], i) => this.E.letrero((g, w, h) => { g.textBaseline = 'alphabetic'; g.font = `${fs}px ${LETRA}`; const ls = 'letterSpacing' in g; if (ls) g.letterSpacing = -fs * AP + 'px'; const wa = g.measureText(a).width, x = (w - wa - (b ? g.measureText(b).width : 0)) / 2; g.fillStyle = tin; g.fillText(a, x, h * .7); if (b) { g.fillStyle = ace; g.fillText(b, x + wa, h * .7); } }, an(a, b) * fs + fs * .5, fs * 1.35, this[k]?.im?.[i]));
    const s = this.cel ? 0 : Math.max(0, (this.A - an(...lin[1]) * fs * U / 2) * .34); this[k] = { cl, im, fs, y: this.cel ? [.44, -.335] : [.385, -.43], x: this.cel ? [0, 0] : [-Math.max(0, (this.A - an(...lin[0]) * fs * U / 2) * .34), s] };
  }
  /* ---- bucle ---- */
  despierta() { this.quieto = performance.now(); if (this.activo && !this.raf) { this.ts = 0; this.raf = requestAnimationFrame(this.fr); } }
  cuadro(ts) {
    this.raf = 0; if (!this.activo) return; if (!this.el?.isConnected) { this.desmonta(); return; }
    const r = this.pista.getBoundingClientRect(), alto = this.H, ar = r.top - this.fijo.offsetTop; if (tapada() || r.bottom < 40) { clearTimeout(this.rev); this.rev = setTimeout(() => this.activo && !this.raf && (this.ts = 0, this.raf = requestAnimationFrame(this.fr)), 350); return; }
    const dt = this.ts ? Math.min(.05, (ts - this.ts) / 1000) : .016; if (this.ts) this.ritmo(ts - this.ts); this.ts = ts; const E = this.E; E.sube(this.cel ? 1 : 2); this.ajusta(dt); for (const c of this.cs) if (c.foto.mala) this.cambia(c); for (const c of this.cs) if (c.foto.tex && c.foto.ve < 1) c.foto.ve = Math.min(1, c.foto.ve + dt * 2.6);
    this.tv = tope(-(r.top - this.fijoTop()) / alto, 0, TM.total); const V = this.viaje; if (V && Math.abs(this.tv - V.a) > .05) this.viaje = null; else if (V) { V.k = Math.min(1, V.k + dt * 1000 / V.ms); this.t = mz(V.de, V.a, V.k < .5 ? 4 * V.k ** 3 : 1 - Math.pow(2 - 2 * V.k, 3) / 2); if (V.k >= 1) this.viaje = null; }
    if (!this.viaje) { if (ts < this.salta && Math.abs(this.tv - this.t) > .25) this.t = this.tv; this.t += (this.tv - this.t) * (1 - Math.exp(-dt * 9.5)); if (Math.abs(this.tv - this.t) < .0004) this.t = this.tv; }
    const ocioso = (ts - this.quieto) / 1000; this.vida += ((ocioso > 45 ? 0 : 1) - this.vida) * (1 - Math.exp(-dt * 1.6)); const vida = this.vida; this.reloj = (this.reloj || 0) + dt * vida;
    const listas = this.tA.slice(0, 9).filter(c => c.foto.tex || c.foto.mala).length; if (this.tA.length && this.entra < 1 && (this.entra > 0 || listas >= Math.min(8, this.tA.length) || (this.espera = (this.espera || 0) + dt) > 2.4)) this.entra = Math.min(1, this.entra + dt / 2.7); this.tit = Math.min(1, (this.tit || 0) + dt / 1.15);
    this.cx += (this.px - this.cx) * (1 - Math.exp(-dt * 4)); this.cy += (this.py - this.cy) * (1 - Math.exp(-dt * 4)); if (!this.arr) { this.vuelta += (this.vg + (this.inp === document.activeElement ? .012 : .05) * vida) * dt; this.vg *= Math.exp(-dt * 1.9); } this.pasea(dt); this.surte();
    this.letras(); if (this.x > this.X - 14) this.letras(true); const e = this.escena(this.t, dt); E.camara(e.cam); this.nitidez(ts); E.dibuja(e); this.encima(this.t, dt); this.apunta(dt);
    if (vida < .02 && !E.listas?.length && Math.abs(this.tv - this.t) < .001 && Math.abs(this.xm - this.x) < .001) return; this.raf = requestAnimationFrame(this.fr);
  }
  /* las que pasan cerca piden su foto grande; las que ya se alejaron la sueltan */
  nitidez(ts) {
    if (this.cel || (this.cu = (this.cu || 0) + 1) % 8 || Math.abs(this.vel) > 7) return;   /* pasando rápido no hace falta: ya no estarán cuando llegue */ const E = this.E, k = this.H * E.dpr / (2 * E.cam.f), con = []; for (const c of this.cs) { const f = c.foto; if (!f.tex || f.hace) continue; const z = E.lejos(c), px = c.a > .3 && z > .05 ? c.h * c.asp * k / z : 0; if (px > f.tex.w * .95) { f.vista = ts; if (!f.pideAlta) { f.pideAlta = true; E.trae(f, true, true); } } if (f.alta) con.push(f); }
    if (con.length > 12) { con.sort((a, b) => (a.vista || 0) - (b.vista || 0)); for (const f of con.slice(0, con.length - 12)) if (ts - f.vista > 2500) { E.g.deleteTexture(f.alta.t); f.alta = null; f.pideAlta = false; } }
  }
  fijoTop() { return this.tp ??= parseFloat(getComputedStyle(this.fijo).top) || 0; }
  /* si el equipo no da para tanto, baja un poco la nitidez en vez de trabarse */
  ritmo(ms) {
    if (ms > 100 || this.ahorro) return; this.lento = this.lento * .96 + ms * .04; this.nR = (this.nR || 0) + 1; if (this.nR <= 90) return;
    /* con poca batería Chrome muestra la mitad de los cuadros aunque sobre equipo: si bajar la nitidez no ayudó, se devuelve y no se toca más */
    if (this.antes && this.lento > this.antes.ms - 3) { this.tope = this.antes.tope; this.antes = null; this.ahorro = true; setTimeout(() => { this.ahorro = false; this.nR = 0; this.lento = 16; }, 240000); this.mide(); return; }
    this.antes = null; if (this.lento > 24 && this.tope > 1) { this.antes = { ms: this.lento, tope: this.tope }; this.tope = Math.max(1, Math.min(this.tope, devicePixelRatio || 1) - .35); this.nR = 0; this.lento = 16; this.mide(); }
  }

  /* ---- la primera página: la cinta se recorre de lado ----
     x: cuánto se ha pasado (0 = el saludo, X = ya no quedan); xm: hasta dónde pidió llegar; vx: con cuánto impulso va; y: lo mismo de la cinta de atrás */
  alSaludo(ya) { this.xm = this.vx = this.vs = 0; this.sosten = 0; if (ya || !this.enPortadas()) this.x = this.y = 0; else this.despierta(); }
  enPortadas() { return !this.viaje && this.t < .06 && this.tv < .12; }
  /* dónde queda la primera al empezar (asomada por la derecha, invitando a halarla) y la última al terminar (saliendo por la izquierda) */
  orillas() {
    const { A, cel } = this, D = 1 / Math.tan(25 * GRA), C = this.cam, lado = j => { const p = C.v[j]; return p[0] * D / (D - p[2]); }, n = C.n; let a = Math.round(n * .3), b; while (a < n * .55 && !(C.v[a][2] > .5 && lado(a) < A * (cel ? .9 : .87))) a++; b = a; while (b < n * .75 && lado(b) > -A * .95) b++; while (b < n - 1 && lado(b) < A * .45) b++;
    this.repA = C.l[a]; this.finA = C.l[b]; this.repB = this.cam2.largo * .47; this.finB = this.cam2.largo * 1.02;
  }
  largo(T, h) { let l = 0; for (const c of T) l += c.asp * h + HUECO; return l; }
  corre(n) { this.vx = 0; this.xm = tope(this.xm + n, 0, this.X); this.despierta(); }
  /* con los dedos: lo que se mueven en la pantalla, llevado a la fila de adelante. Despacio la sigue; rápido, pasa muchas de una vez */
  empuja(px, ms) {
    const v = Math.abs(px) / Math.max(6, ms) * 1000, fuera = Math.max(0, -this.xm, this.xm - this.X), q = px * 1.11 / this.H * mz(2, 6, tramo(v, 400, 3600)) / (1 + fuera * 9); this.xm += q; this.vx = 0; this.suave = 22; this.despierta();
  }
  pasea(dt) {
    const h0 = this.cel ? .36 : .45, h2 = this.cel ? .33 : .4; this.X = this.tA.length ? Math.max(0, this.largo(this.tA, h0) + this.finA - this.repA) : 0; this.Y = this.tB.length ? Math.max(0, this.largo(this.tB, h2) + this.finB - this.repB) : 0;
    if (this.t > TM.mon[0]) { this.xm = tope(this.x, 0, this.X); this.vx = this.sosten = 0; }
    if (this.sosten) { this.vs = Math.min(20, (this.vs || 5) + dt * 9); this.xm = tope(this.xm + this.sosten * this.vs * dt, 0, this.X); }
    if (!this.arr?.mueve) { this.xm += this.vx * dt; this.vx *= Math.exp(-dt * 2.1); if (Math.abs(this.vx) < .02) this.vx = 0; const f = tope(this.xm, 0, this.X); if (f !== this.xm) { this.vx *= Math.exp(-dt * 9); this.xm += (f - this.xm) * (1 - Math.exp(-dt * 8)); if (Math.abs(f - this.xm) < .002) this.xm = f; } }
    const lejos = this.xm - this.x, x0 = this.x; if (Math.abs(lejos) > 30) this.lleva(this.xm - Math.sign(lejos) * 30);      // un salto largo en la barra no pasa las cien del medio
    this.lleva(Math.abs(this.xm - this.x) < .0008 ? this.xm : this.x + (this.xm - this.x) * (1 - Math.exp(-dt * (this.suave || 9)))); this.vel = (this.x - x0) / dt;
  }
  /* la cinta de atrás va a su paso, pero las dos empiezan y terminan juntas */
  lleva(x) { const x0 = this.x, dx = x - x0; if (dx > 0 && this.X - x0 > .01) this.y += dx * Math.max(0, this.Y - this.y) / (this.X - x0); else if (dx < 0 && x0 > 0) this.y += dx * this.y / x0; if (x <= 0) this.y = x; this.x = x; }
  /* pone en su camino la parte de la cinta que se ve; lo demás espera fuera */
  tiende(T, cam, cab, h) { const l = []; let y = cab; for (const c of T) { const w = h * c.asp; y -= w; c.s = y + w / 2; if (y < -w - .9) break; if (y < cam.largo + 1.4) { c.vez = this.vez; l.push(c); } y -= HUECO; } return l; }
  cintas() {
    const en = 1 - Math.pow(1 - this.entra, 4); this.vez++; this.vA = this.tiende(this.tA, this.cam, mz(-.4, this.repA, en) + this.x, this.cel ? .36 : .45); this.vB = this.tiende(this.tB, this.cam2, mz(-.4, this.repB, en) + this.y, this.cel ? .33 : .4);
  }
  /* al pasar a la segunda página los montones se hacen con lo que se está viendo, más lo que cada estante necesita a mano */
  arma() {
    if (!this.vA.length && !this.vB.length) this.cintas(); const ven = [...this.vA, ...this.vB], v = new Set(ven), l = this.base.filter(c => c.j < CUANTAS || v.has(c)), S = new Set(l), otras = ven.filter(c => !S.has(c)); for (const c of this.base) if (l.length + otras.length < this.N && !S.has(c)) { S.add(c); l.push(c); }
    for (const c of [...this.base, ...this.tA, ...this.tB]) c.m = null; this.elenco = [...l, ...otras];
    /* cada una vuela al montón que le queda más cerca y cae encima; las que no se veían llegan por debajo */
    const li = [], ld = []; l.filter(c => !v.has(c)).forEach((c, k) => (k % 2 ? ld : li).push(c)); ven.sort((a, b) => a.p[0] / this.A + a.p[1] - b.p[0] / this.A - b.p[1]).forEach((c, k) => (k < ven.length / 2 ? li : ld).push(c)); li.forEach((c, j) => c.m = [-1, j, li.length]); ld.forEach((c, j) => c.m = [1, ld.length - 1 - j, ld.length]);
  }

  /* ---- las fotos de la cinta: solo están cargadas las que se ven y las que vienen ---- */
  /* al llegar una foto se sabe si la carátula es cuadrada: a la vista se angosta poco a poco; fuera de la vista, de una vez y sin mover lo que se ve */
  ajusta(dt) {
    for (const [T, V, k, h] of [[this.tA, this.vA, 'x', this.cel ? .36 : .45], [this.tB, this.vB, 'y', this.cel ? .33 : .4]]) { const a = V.length ? V[0].n : 0; for (let i = Math.max(0, a - 26); i < Math.min(T.length, a + 80); i++) { const c = T[i], d = c.foto.asp - c.asp; if (!d) continue; if (c.vez === this.vez && this.entra && Math.abs(d) >= .03) { c.asp += Math.sign(d) * Math.max(.02, Math.round(Math.abs(d) * 7) / 50); continue; } c.asp = c.foto.asp; if (i < a) { this[k] += d * h; if (k === 'x') this.xm += d * h; } } }
    for (const c of this.base) if (c.tira < 0 && c.asp !== c.foto.asp) { const d = c.foto.asp - c.asp; c.asp = Math.abs(d) < .03 || !c.a ? c.foto.asp : c.asp + Math.sign(d) * Math.max(.02, Math.round(Math.abs(d) * 7) / 50); }
  }
  /* la fila de descargas se rehace sola: primero lo que se ve, luego lo que viene en la dirección en que vas y al final lo que espera en los montones */
  surte(ya) {
    if (!ya && (this.nS = (this.nS || 0) + 1) % 6) return; const l = [], pon = c => { if (c && c.foto.mala) this.cambia(c); if (c) { l.push(c.foto); c.foto.hora = this.nS || 0; } }, ade = this.vx < -.2 || this.xm < this.x - .2 ? -1 : 1, T = [[this.tA, this.vA, this.cel ? 7 : 14, 13], [this.tB, this.vB, this.cel ? 6 : 11, 11]];
    if (this.t < 1) { for (const [t, v, , n] of T) (v.length ? v : t.slice(0, n)).forEach(pon); for (const [t, v, n] of T) { const a = v[0]?.n ?? 0, b = v.at(-1)?.n ?? 12; for (let k = 1; k <= n; k++) pon(ade > 0 ? t[b + k] : t[a - k]); } for (const [t, v] of T) for (let k = 1; k <= 4; k++) pon(ade > 0 ? t[(v[0]?.n ?? 0) - k] : t[(v.at(-1)?.n ?? 0) + k]); }
    this.elenco?.forEach(pon); this.base.forEach(c => c.j < CUANTAS && pon(c)); if (this.t > .5 || this.x < 6) this.base.forEach(pon); const S = new Set(l); this.E.ordena(S, this.cs); if (!(this.nS % 30)) this.E.recoge(S, this.cs, this.cel ? 90 : 190);
  }
  /* una portada que ya no existe (video borrado): entra otra del mismo estante, o de las que quedaron sin salir */
  cambia(c) { const v = (c.e >= 0 && this.otras?.[c.e]?.shift()) || null, x = v ? [v, c.de] : this.sobra?.shift(); if (!x || c.v.hace) return; c.v = x[0]; c.de = x[1]; c.asp = cuadrada(c.v) ? 1 : 16 / 9; c.foto = this.E.foto(urlsDe(c.v), c.asp); }

  /* ---- dónde está todo en el momento t ---- */
  helice(i, p) {
    const { cel } = this, R = mz(cel ? 1.7 : 2.25, cel ? 1.12 : 1.38, p), F = cel ? 13 : POR_FILA, fila = i % 2, en = i < F * 2, gA = ((i >> 1) + (fila ? .5 : 0) - (F - 1) / 2) * DOSPI / F, gT = (i - 6) * DOSPI / (cel ? 7 : 9), dif = gT - gA, g = gA + (dif - DOSPI * Math.round(dif / DOSPI)) * suave(tramo(p, .34, 1)) + this.vuelta, s = Math.sin(g), c = Math.cos(g), sp = suave(tramo(p, 0, .6)), a = i * (cel ? .15 : .13) * (en ? sp : 1) + (en ? (fila ? -1 : 1) * (cel ? .235 : .285) * (1 - sp) : 5.4 * (1 - suave(p))), in_ = -Math.PI / 2 * suave(p), q0 = qBase([c, 0, s], Y3, [-s, 0, c]), qi = qEje(X3, in_), cen = mz3([0, cel ? .1 : .03, cel ? .32 : .12], [0, 0, .78 + (this.avance || 0)], suave(p));
    return { p: mas3(cen, qGira(qi, [R * s, a, -R * c])), q: qPor(qi, q0), h: mz(cel ? .4 : .5, cel ? .5 : .47, suave(p)), k: 1 / R, a: 1 };
  }
  escena(t, dt) {
    const { A, cel } = this, tema = document.documentElement.dataset.tema === 'dark' ? 'dark' : 'light', p1 = tramo(t, ...TM.mon), p2 = tramo(t, ...TM.ani), p3 = tramo(t, ...TM.tun), fin = tramo(t, ...TM.fin), noche = suave(tramo(p3, .1, .85)) * (1 - suave(tramo(fin, .35, 1))); this.noche = noche;
    this.avance = p3 > 0 ? Math.pow(tramo(t, TM.tun[0] + .3, TM.fin[0] + .38), 1.35) * 6.2 : 0; const fov = p2 <= 0 ? mz(50, 40, suave(p1)) : p3 <= 0 ? mz(40, 92, suave(p2)) : mz(92, 75, suave(p3)), h0 = cel ? .36 : .45, h2 = cel ? .33 : .4, re = this.reloj, CU = cel ? 4 : CUANTAS;
    if (p1 < 1) this.cintas(); else this.vA = this.vB = []; if (p1 > 0) { if (!this.elenco) this.arma(); } else this.elenco = null;
    const cs = this.cs = p1 <= 0 ? [...this.vA, ...this.vB] : p1 < 1 ? [...new Set([...this.elenco, ...this.vA, ...this.vB])] : this.elenco;
    /* cuánto sale cada portada de su montón */
    const abierto = p1 >= .92 && p2 < .04; for (const c of cs) { const va = abierto && this.abto == null && c.e === this.sel && c.j < CU; c.dem = va ? (c.dem || 0) + dt : 0; c.sal = tope(c.sal + (va ? (c.dem > c.j * .055 ? 1 : 0) : -1) * dt / .72); }
    const hay = cs.filter(c => c.e === this.sel && c.j < CU).length;
    cs.forEach((c, i) => {
      let o = null; const cinta = p1 < 1 && c.vez === this.vez;
      if (cinta) { const cam = c.tira ? this.cam2 : this.cam, h = c.tira ? h2 : h0; o = { ...cam.marco(c.s, h * c.asp), h, a: 1 }; o.p = [o.p[0], o.p[1] + .010 * Math.sin(re * .7 + c.n * .9), o.p[2] + .012 * Math.sin(re * .53 + c.n * 1.7)]; o.bl = this.desenfoca(o.p[2], t); }
      if (p1 > 0 && p2 < 1 && !c.m) { if (o) o.a = 1 - suave(tramo(p1, 0, .4)); }
      else if (p1 > 0 && p2 < 1) {
        const [lado, j, n] = c.m, m = monton(lado, j, n, A, cel); m.p = [m.p[0], m.p[1] + .004 * Math.sin(re * .8 + i), m.p[2]];
        /* primero salen las que van más adelante en la cinta: se deshace como un hilo que se hala; las de cerca vuelan bajito para no tapar todo */
        if (o) { const f = .46 * (1 - tope(c.s / (c.tira ? this.cam2 : this.cam).largo)); o = cruza(o, { ...m, a: 1 }, tramo(p1, f, f + .54), mz(.55, .08, tramo(o.p[2], -.7, .5))); } else if (p1 < 1) { const u = suave(tramo(p1, .1, .8)); o = { ...m, p: mas3(m.p, [lado * 1.3, lado * .9, 0], 1 - u), a: p1 > .004 ? 1 : 0 }; } else o = m;
        if (c.sal > 0) { const f = afuera(c.j, hay, A, cel, c.asp); f.p = [f.p[0], f.p[1] + .006 * Math.sin(re * .9 + c.j * 1.4), f.p[2]]; o = cruza(o, f, c.sal, .42); }
      }
      if (p2 > 0) { const he = this.helice(i, p3); if (p2 < 1) { const L = .5, pi = tope(p2 * (1 + L) - L * (i * .618034 % 1)); o = cruza(o, he, pi, .1); } else o = he; if (p3 > 0) { const d = 1 / Math.tan(fov * Math.PI / 360) - o.p[2]; o.a *= suave(tramo(d, .12, .5)) * (1 - suave(tramo(fin, .2, .7))); o.bl = .03 * (1 - suave(tramo(d, .3, 1.1))); o.osc = 1; } }
      /* la que señalas se acerca a ti */
      c.enf += ((c === this.sobre ? 1 : 0) - c.enf) * (1 - Math.exp(-dt * 10)); if (c.enf > .001) { const D = 1 / Math.tan(fov * Math.PI / 360), d = nm3(res3([0, 0, D], o.p)), dentro = p1 > .9 && p2 < .1 && c.sal < .5 && c.m; o.p = mas3(o.p, dentro ? nm3([d[0] * .4 - c.m[0] * .25, .9, .35]) : d, c.enf * (dentro ? .16 : .1)); if (!dentro) o.h *= 1 + .045 * c.enf; }
      c.p = o ? o.p : [9, 9, 0]; c.q = o ? o.q : c.q; c.h = o ? o.h : .5; c.k = o?.k || 0; c.a = o ? o.a ?? 1 : 0; c.bl = o?.bl || 0; c.osc = o?.osc ?? 1;
    });
    const L0 = LUCES[tema], L = noche > .001 ? mzL(L0, LUCES.dark, noche) : L0, ac = this.ace ??= aLineal(colorDe('--acento')), fo = this.fon ??= aLineal(colorDe('--fondo')), luz = { ...L, globo: [0, 0, -9, 0], globoC: [0, 0, 0], globoL: [0, 0, 0] }, neg = [.0032, .003, .0036];
    if (p3 > 0) { const av = this.avance, r = mz(.15, cel ? .86 : 1.28, suave(tramo(p3, .2, 1))) + Math.pow(tramo(t, TM.fin[0] - .5, TM.fin[1]), 2) * (cel ? 3 : 2.4); luz.globo = [0, 0, -5 + av * .74, r]; const br = noche; luz.globoC = ac.map(x => x * 2.2 * br); luz.globoL = ac.map(x => (x * .55 + .45 * Math.max(...ac)) * 2.6 * br); luz.c = L.c.map(x => x * mz(1, .62, noche)); }
    /* el saludo se abre hacia los lados cuando ya vienen las portadas por delante, y al terminar la cinta entra lo que sigue */
    const lets = [], U = 2 / this.H, sube = suave(tramo(t, .04, .6)), pone = (f, e, en, corre) => f.im.forEach((im, i) => { const d = i ? -1 : 1, x = f.x[i] + d * (corre + e * (A + 1.2)) - d * (1 - en) * .5, a = en * (1 - suave(tramo(e, .5, .95))); if (a > .004) lets.push({ im, x, y: f.y[i], z: 0, w: im.w * U, h: im.h * U, a, bl: d * ((1 - en) * .16 + .2 * Math.sin(Math.PI * tope(e * 1.1))) }); });
    if (t < .7) { pone(this.lt, Math.max(suave(tramo(this.x, 3.4, 12)), sube), 1 - Math.pow(1 - this.tit, 3), Math.max(0, this.x) * .012); if (this.lf && this.X > 14) pone(this.lf, Math.max(1 - suave(tramo(this.x, this.X - 7, this.X - .8)), sube), 1, 0); }
    const pz = [...L.poza]; pz[0] += this.cx * .12; pz[1] -= this.cy * .08;
    return { cam: { fov, x: this.cx * .11 * (1 - .5 * p3), y: -this.cy * .07 * (1 - .5 * p3), gira: p3 > 0 ? -.05 * Math.sin(p3 * 3) : 0, sx: cel ? 0 : .21 * suave(p3) * (1 - suave(fin)), sy: cel ? -.13 * suave(p3) * (1 - suave(fin)) : 0 }, cartas: cs, letreros: lets, canto: L.canto, papel: L.papel, luz, pared: { z: mz(-2.3, -1.9, p1) - p2 * .5 - p3 * 30, c: mz3(fo, neg, noche), pc: L.pc.map(x => x * (1 - noche)), poza: pz, sombra: L.sombra * (1 - tramo(p3, 0, .4)), noche, baja: 1 } };
  }
  desenfoca(z, t) { const F = mz(1.35, -.95, suave(tramo(this.x, 1.4, 5)) * (1 - suave(tramo(this.x, 11, 16))) * (1 - suave(tramo(t, .05, .3)))), d = 2.14 - z, f = 2.14 + F; return this.cel ? 0 : tope(.0042 * Math.abs(d - f) / f - .0016, 0, .02); }

  /* ---- lo escrito encima ---- */
  estilo(k, el, o, extra) { const v = Math.round(o * 500) / 500; if (this.puesto[k] === v && !extra) return; this.puesto[k] = v; el.style.opacity = v; const inv = v < .02; if (el._inv !== inv) { el._inv = inv; el.style.visibility = inv ? 'hidden' : 'visible'; } const act = v > .5; if (el._act !== act) { el._act = act; el.toggleAttribute('inert', !act); } }
  encima(t) {
    if (this.abto != null && (t < TM.mon[1] - .45 || t > TM.ani[0] + .1)) this.cierra(false);
    const B = this.B, ve = (a, b, c, d) => suave(tramo(t, a, b)) * (1 - suave(tramo(t, c, d))), en = 1 - Math.pow(1 - (this.tit || 0), 3);
    this.estilo('por', B.por, en * (1 - suave(tramo(t, .04, .26)))); this.marcha(t); const { mon, ani, tun, fin } = TM; this.estilo('mon', B.mon, ve(mon[1] - .34, mon[1] + .04, ani[0] - .08, ani[0] + .18)); this.estilo('bus', B.bus, ve(ani[1] - .26, ani[1] + .06, tun[0] - .06, tun[0] + .18)); this.estilo('tun', B.tun, ve(tun[1] - .26, tun[1] + .08, fin[0] - .1, fin[0] + .16));
    const pasa = t > .24; if (pasa !== this.pasa) { this.pasa = pasa; this.fijo.classList.toggle('ido', pasa); } const osc = this.noche > .45; if (osc !== this.osc) { this.osc = osc; this.fijo.classList.toggle('oscuro', osc); }
    const lee = (l, p, k) => { const n = l.length; l.forEach((w, i) => { const o = Math.round((.2 + .8 * suave(tramo(p * (n + 5), i, i + 5))) * 50) / 50; if (w._o !== o) { w._o = o; w.style.opacity = o; } }); }; if (t > mon[0] && t < ani[1]) lee(this.pal.mon, tramo(t, mon[1] - .3, mon[1] + .22)); if (t > tun[0] && t < fin[1]) lee(this.pal.tun, tramo(t, tun[1] - .1, tun[1] + .55));
    if (t > tun[0] && t < fin[1]) { const p = suave(tramo(t, tun[1] - .1, tun[1] + .4)); this.nums.forEach(b => { const x = Math.round(b.dataset.n * p); if (b._x !== x) { b._x = x; b.textContent = x.toLocaleString(lang); } }); }
    const n = scrollY + this.fijoTop() + 40 > (this.yEst ??= this.el.querySelector('.i3-est').offsetTop + this.el.offsetTop) - this.H * .4 ? 3 : t < mon[1] - .35 ? 0 : t < (ani[0] + ani[1]) / 2 ? 1 : t < tun[0] + .3 ? 2 : 3; if (n !== this.nv) { this.nv = n; this.navs.forEach((b, i) => i === n ? b.setAttribute('aria-current', 'true') : b.removeAttribute('aria-current')); }
    const seg = Date.now() / 1000 | 0; if (seg !== this.segH || !this.hora.textContent) { this.segH = seg; const hh = new Date().toLocaleString(lang, { weekday: 'long', hour: 'numeric', minute: '2-digit' }); if (hh !== this.hh || !this.hora.textContent) { this.hh = hh; this.hora.textContent = hh; } }
    /* nombres al pie de las que salieron, y el botón para ver el estante completo */
    const af = t > mon[1] - .25 && t < ani[1] ? this.cs.filter(c => c.sal > .02 && c.e === this.sel) : []; this.pies.forEach((p, k) => { const c = af.find(x => x.j === k); if (!c || c.sal < .7) { if (p._v) { p._v = 0; p.style.opacity = 0; } return; } if (p._id !== c.v.id) { p._id = c.v.id; p.textContent = c.v.titulo; } const w = c.h * c.asp / 2, a = this.E.aPantalla(mas3(c.p, [-w, -c.h / 2, 0])), b = this.E.aPantalla(mas3(c.p, [w, -c.h / 2, 0])); p.style.transform = `translate(${a[0].toFixed(1)}px,${(a[1] + 7).toFixed(1)}px)`; p.style.width = (b[0] - a[0]).toFixed(1) + 'px'; p.style.opacity = tramo(c.sal, .8, 1); p._v = 1; });
    const abre = this.sel >= 0 && af.length && af.every(c => c.sal > .6); if (abre !== this._ab) { this._ab = abre; this.ver.hidden = !abre; } if (abre) { const ab = Math.max(...af.map(c => this.E.aPantalla(mas3(c.p, [0, -c.h / 2, 0]))[1])), cx = this.E.aPantalla([afuera(0, 1, this.A, this.cel, 1).p[0], 0, .86])[0]; this.ver.style.transform = `translate(calc(${cx.toFixed(1)}px - 50%),${(ab + 40).toFixed(1)}px)`; }
    /* si llega y no señala nada, sale solo el primero: así se entiende para qué es la lista */
    if (this.sel < 0 && t > mon[1] + .02 && t < ani[0] - .1 && this.lis.length) { this.solo = (this.solo || 0) + 1; if (this.solo > 28) this.elige(0, true); } else this.solo = 0;
  }
  /* por dónde va la cinta: la barra, cuántas van y qué gesto toca */
  marcha(t) {
    if (t > .5) return; const n = this.tA.length + this.tB.length, X = this.X || 1, f = tope(this.x / X), q = Math.round(f * 1000), s = Math.round((1 - suave(tramo(this.x, 1, 4.5))) * 100) / 100; if (s !== this._s || this.sub.style.opacity === '') { this._s = s; this.sub.style.opacity = s; }
    if (q !== this._q) { this._q = q; if (!this.jalaRiel) this.riel.value = q; this.riel.style.setProperty('--p', (f * 100).toFixed(1) + '%'); }
    const v = n ? f > .996 ? n : Math.min(n, (this.vA.at(-1)?.n ?? -1) + (this.vB.at(-1)?.n ?? -1) + 2) : 0; if (v !== this._n) { this._n = v; const x = n ? tx('de', v, n) : ''; this.van.textContent = x; this.riel.setAttribute('aria-valuetext', x); } const z = n && f > .97 ? 'fin' : this.x > 1.2 ? 'va' : ''; if (z !== this._z) { this._z = z; this.fijo.dataset.va = z; }
  }
  /* ---- mano: señalar, tocar, arrastrar ---- */
  apunta() {
    if (this.arr?.mueve || !this.dentro || this.abto != null) { if (this.sobre && !this.arr) this.señala(null); return; } if (this.fin) { this.señala(null); return; }
    this.señala(this.E.bajoEl(this.mx, this.my, this.cs));
  }
  señala(c) {
    if (c !== this.sobre) { this.sobre = c; this.fijo.style.cursor = c ? 'pointer' : ''; if (c) { const q = c.v; this.rot.firstChild.textContent = q.titulo; this.rot.lastChild.textContent = [q.canal, q.pie || (q.estado === 'vivo' ? t('vivoB') : q.duracion ? dur(q.duracion) : ''), c.de?.clave ? deDonde(c.de) : ''].filter(Boolean).join(' · '); } this.rot.classList.toggle('on', !!c && !this.toque); this.lis.forEach((b, i) => b.classList.toggle('es', !!c && this.t > TM.mon[1] - .3 && this.t < TM.ani[0] + .1 && c.e === i)); }
    if (c && !this.toque) { const w = this.rot.offsetWidth, x = this.mx + 18 + w > this.W - 10 ? this.mx - w - 14 : this.mx + 18, y = Math.min(this.my + 20, this.H - 64); this.rot.style.transform = `translate(${x}px,${y}px)`; }
  }
  elige(i, solo) { if (this.sel === i) return; this.sel = i; this.lis.forEach((b, k) => b.setAttribute('aria-pressed', k === i)); const e = this.d?.estantes[i]; if (e) this.ver.textContent = tx('ver', e.videos.length); if (this.cel && !solo) this.lis[i]?.scrollIntoView({ inline: 'center', block: 'nearest', behavior: 'smooth' }); if (this.abto != null && this.abto !== i) this.abre(); this.despierta(); }
  /* el estante entero ahí mismo: los montones se apagan detrás y la lista se recorre hacia abajo, sin mover la página */
  abre() {
    const i = this.sel, e = this.d?.estantes[i], x = this.todo; if (!e) return; const ya = this.abto != null; this.abto = i; this.señala(null); const n = t('e_' + e.clave, e.param);
    x.innerHTML = this.hojas[i] ??= `<div class="i3-rej">${e.videos.map(v => card(v)).join('')}</div>`; x.setAttribute('aria-label', n); this.tt.firstElementChild.textContent = n; x.hidden = this.tt.hidden = false; x.scrollTop = 0; this.fijo.classList.add('todos'); if (!ya) x.focus({ preventScroll: true });
    x.firstElementChild.animate([{ opacity: 0, transform: 'translateY(26px)' }, { opacity: 1, transform: 'none' }], { duration: 420, easing: 'cubic-bezier(.2,.8,.2,1)' }); this.despierta();
  }
  cierra(foco = true) { if (this.abto == null) return; const i = this.abto; this.abto = null; this.todo.hidden = this.tt.hidden = true; this.todo.innerHTML = ''; this.fijo.classList.remove('todos'); if (foco) this.lis[i]?.focus({ preventScroll: true }); this.despierta(); }
  toca(c) { if (c.v.abre) { this.señala(null); c.v.abre(); return; } if (c.v.estado === 'estreno') { toast(t('estrenoB')); return; } this.señala(null); abrir(c.v); }
  menu(c, x, y) { if (c.v.hace) return; menuMas(c.v, { closest: () => ({ set hidden(_) { } }) }, x, y, { h: enlaceV(c.v) }); }
  mezcla() { const ya = new Set(), vs = []; for (const e of this.d?.estantes || []) if (e.clave !== 'subs_yt') for (const v of e.videos) if (!v.estado && !ya.has(v.id)) { ya.add(v.id); vs.push(v); } if (vs.length) tocarLista(vs, 0, true, { id: 'x:mezcla', nombre: tx('miMezcla') }); }
  yDe(t) { return Math.round(scrollY + this.pista.getBoundingClientRect().top - this.fijoTop() + t * this.H); }
  baja(i) { if (i < 2 && this.t < IRA[1] + .1) { if (!i && this.t < .06) this.alSaludo(); else this.viaja(IRA[i]); } else if (i < 3) scrollTo({ top: this.yDe(IRA[i]), behavior: 'smooth' }); else this.aEstante(-1); }
  /* de las portadas a los montones (y al revés) en un solo movimiento: la escena está quieta en la pantalla, así que la página salta de una vez y las portadas vuelan a su paso */
  viaja(a, ms = 1150) { this.vx = 0; this.xm = tope(this.x, 0, this.X); this.sosten = 0; this.arr = null; this.señala(null); const de = this.t; this.viaje = { de, a, k: 0, ms: Math.max(420, ms * Math.min(1, Math.abs(a - de) / 1.1)) }; scrollTo({ top: this.yDe(a), behavior: 'instant' }); this.despierta(); }
  /* nadie se queda a medio camino entre las dos primeras páginas: si se detiene ahí, termina de pasar hacia donde iba */
  asienta() { const y = scrollY; if (y !== this.yA) { this.va = y > (this.yA ?? 0) ? 1 : -1; this.yA = y; } clearTimeout(this.asi); this.asi = setTimeout(() => { if (!this.activo || this.viaje || this.dedo || tapada() || !this.fijo.isConnected) return; const t = (scrollY - this.yDe(0)) / this.H; if (t > .008 && t < TM.mon[1] - .01) this.viaja(this.va > 0 ? IRA[1] : 0); }, 150); }
  aEstante(i) { const el = i < 0 ? this.el.querySelector('.i3-et') : this.el.querySelectorAll('.i3-est .est')[i]; if (el) scrollTo({ top: el.getBoundingClientRect().top + scrollY - this.fijoTop() - 18, behavior: 'smooth' }); }
  oye() {
    const f = this.fijo, pos = ev => { const r = f.getBoundingClientRect(); this.mx = ev.clientX - r.left; this.my = ev.clientY - r.top; this.px = this.mx / this.W * 2 - 1; this.py = this.my / this.H * 2 - 1; this.toque = ev.pointerType === 'touch'; const libre = !ev.target.closest?.(MANDO); this.dentro = libre && !this.toque; };
    f.addEventListener('pointermove', ev => {
      pos(ev); const a = this.arr; if (!a || a.id !== ev.pointerId) return; const dx = ev.clientX - a.x; if (!a.mueve && Math.hypot(dx, ev.clientY - a.y) > 7) { if (this.toque && Math.abs(ev.clientY - a.y) > Math.abs(dx)) { this.arr = null; clearTimeout(a.lar); return; } a.mueve = true; clearTimeout(a.lar); f.setPointerCapture?.(ev.pointerId); f.classList.add('jala'); this.señala(null); }
      if (a.mueve) { const paso = (ev.clientX - a.u) / this.H * 2, dtt = Math.max(8, ev.timeStamp - a.ts) / 1000; if (this.t < .3) { const fuera = Math.max(0, -this.xm, this.xm - this.X), q = -paso * .62 / (1 + fuera * 9); this.xm += q; this.suave = 30; a.v = a.v * .6 + q / dtt * .4; } else { const q = paso * (this.t > TM.tun[0] + .3 ? (this.my > this.H / 2 ? .8 : -.8) : .5); this.vuelta += q; a.v = a.v * .6 + q / dtt * .4; } a.u = ev.clientX; a.ts = ev.timeStamp; this.despierta(); }
    });
    f.addEventListener('pointerdown', ev => { pos(ev); this.tocada = null; this.despierta(); if (this.abto != null || ev.button || ev.target.closest(MANDO)) return; if (this.t < .3) { this.vx = 0; this.xm = this.x; } const c = this.E.bajoEl(this.mx, this.my, this.cs), a = this.arr = { id: ev.pointerId, x: ev.clientX, y: ev.clientY, u: ev.clientX, ts: ev.timeStamp, c, v: 0 }; if (this.toque && c) a.lar = setTimeout(() => { if (this.arr === a && !a.mueve) { this.arr = null; navigator.vibrate?.(8); this.menu(c, ev.clientX, ev.clientY); /* al levantar el dedo no se toca nada del menú que acaba de salir debajo */ const nada = e => { e.preventDefault(); e.stopPropagation(); }, ya = () => setTimeout(() => document.removeEventListener('click', nada, true), 320); document.addEventListener('click', nada, true); addEventListener('pointerup', ya, { once: true }); addEventListener('pointercancel', ya, { once: true }); } }, 520); });
    const fin = ev => { const a = this.arr; if (!a || a.id !== ev.pointerId) return; this.arr = null; clearTimeout(a.lar); f.classList.remove('jala'); if (a.mueve) { const v = tope(ev.timeStamp - a.ts > 90 ? 0 : a.v, -7, 7); if (this.t < .3) { this.vx = v * mz(1.3, 5, tramo(Math.abs(v), 1.2, 6)); this.suave = 22; } else this.vg = tope(v, -4, 4); this.hizo = performance.now(); return; } if (ev.type === 'pointerup' && a.c) this.tocada = a.c; };
    f.addEventListener('click', ev => { const c = this.tocada; this.tocada = null; if (c && !ev.target.closest(MANDO)) { ev.stopPropagation(); this.toca(c); } });
    f.addEventListener('pointerup', fin); f.addEventListener('pointercancel', fin); f.addEventListener('pointerleave', () => { this.dentro = false; this.px = this.py = 0; }); f.addEventListener('contextmenu', ev => { if (this.abto != null || ev.target.closest(MANDO)) return; const r = f.getBoundingClientRect(), c = this.E.bajoEl(ev.clientX - r.left, ev.clientY - r.top, this.cs); if (c) { ev.preventDefault(); clearTimeout(this.arr?.lar); this.arr = null; if (!$('#menu')) this.menu(c, ev.clientX, ev.clientY); } });
    /* dos dedos o la rueda. En la primera página cada gesto hace una sola cosa hasta que termina: de lado pasa las portadas; hacia arriba, lleva a la página que sigue.
       eje: '' (todavía no se sabe) · 'lado' · 'salto' (ya cambió de página: lo que queda del impulso no cuenta) · 'libre' (baja como siempre) */
    const G = { eje: 'libre', ult: 0, x: 0, y: 0, f: 0, t0: 0 };
    f.addEventListener('wheel', ev => {
      if (this.abto != null) { if (!ev.ctrlKey && !this.todo.contains(ev.target)) { ev.preventDefault(); this.todo.scrollTop += ev.deltaY * (ev.deltaMode ? 32 : 1); } return; } if (ev.ctrlKey) return;
      const u = ev.deltaMode === 1 ? 32 : ev.deltaMode === 2 ? this.H : 1; let dx = ev.deltaX * u, dy = ev.deltaY * u; if (ev.shiftKey && !dx) { dx = dy; dy = 0; } const ya = ev.timeStamp, van = ya - G.ult, fuerza = Math.hypot(dx, dy) / tope(ya - G.ult, 8, 60) * 16; if (van > 140) G.rueda = !dx && Math.abs(ev.wheelDeltaY || 0) >= 120 && Math.abs(ev.wheelDeltaY) % 120 === 0; const rueda = G.rueda; G.ult = ya;
      const otro = van > 140 || (G.eje === 'salto' && ya - G.t0 > 700 && (rueda || (fuerza > 14 && fuerza > G.f * 1.8))); G.f = fuerza; if (otro) { G.x = G.y = 0; G.eje = this.enPortadas() ? '' : 'libre'; }
      if (G.eje === 'salto') { ev.preventDefault(); return; }
      if (G.eje === '') { G.x += dx; G.y += dy; ev.preventDefault(); if (Math.abs(G.x) + Math.abs(G.y) < 5) return; if (Math.abs(G.x) >= Math.abs(G.y) * .8) { G.eje = 'lado'; this.empuja(G.x, van > 140 ? 16 : van); } else if (Math.abs(G.y) >= (rueda ? 5 : 26)) { if (G.y > 0) { G.eje = 'salto'; G.t0 = ya; this.viaja(IRA[1]); } else G.eje = 'libre'; } return; }
      if (G.eje === 'lado') { ev.preventDefault(); if (this.enPortadas()) this.empuja(dx, van); return; }
      if (Math.abs(dx) > Math.abs(dy) * 1.2) { ev.preventDefault(); if (this.t > TM.mon[1]) this.vg = tope(this.vg - dx * .006, -2.6, 2.6); this.despierta(); }
    }, { passive: false });
    /* la barra y sus flechas: un toque pasa tres; sostenida, corre cada vez más rápido */
    const suelta = () => { this.sosten = 0; clearTimeout(this.sos); }, R = this.riel; R.addEventListener('input', () => { this.jalaRiel = true; this.vx = 0; this.suave = 12; this.xm = R.value / 1000 * this.X; this.despierta(); }); for (const k of ['change', 'pointerup', 'pointercancel', 'blur']) R.addEventListener(k, ev => { this.jalaRiel = false; if (ev.type === 'pointerup') R.blur(); this.despierta(); });
    for (const b of f.querySelectorAll('.i3-riel button')) { b.addEventListener('pointerdown', ev => { if (ev.button) return; this.sostuvo = false; clearTimeout(this.sos); this.sos = setTimeout(() => { this.sostuvo = true; this.vs = 5; this.suave = 14; this.sosten = +b.dataset.n; this.despierta(); }, 320); }); for (const k of ['pointerup', 'pointerleave', 'pointercancel']) b.addEventListener(k, suelta); }
    const li = f.querySelector('.i3-li'); li.addEventListener('pointerover', ev => { const b = ev.target.closest('button'); if (b && ev.pointerType !== 'touch' && this.abto == null) this.elige(+b.dataset.n); }); li.addEventListener('focusin', ev => { const b = ev.target.closest('button'); if (b && this.abto == null && b.matches(':focus-visible')) this.elige(+b.dataset.n); });
    this.el.addEventListener('click', ev => { const b = ev.target.closest('[data-i3]'); if (!b) return; const k = b.dataset.i3, n = +b.dataset.n; if (k === 'ir') { this.cierra(false); this.baja(n); } else if (k === 'pasa') { if (!this.sostuvo) { this.suave = 7; this.corre(n * 2.6); } this.sostuvo = false; } else if (k === 'cierra') this.cierra(); else if (k === 'mezcla') this.mezcla(); else if (k === 'est') { if (this.sel === n && this._ab) this.abre(); else this.elige(n); } else if (k === 'ver') this.abre(); else if (k === 'chip') buscar(b.dataset.q); });
    new Lupa(this.el.querySelector('.i3-fo'), (this.d?.chips || []).filter(c => c.length < 25), () => this.t > TM.ani[1] - .3 && this.t < TM.tun[0] + .1);
  }
}

/* =====================================================================
   7. El buscador grande: escribe solo unos ejemplos y sugiere mientras escribes
   ===================================================================== */
class Lupa {
  constructor(f, ej, visible) {
    this.f = f; this.i = f.querySelector('input'); this.su = f.querySelector('.i3-su'); this.s = []; this.n = -1; this.q = 0; let k = 0, c = 0, d = 1, pausa = 0;
    const paso = () => { if (!f.isConnected) { clearInterval(this.tm); return; } if (!ej.length || !visible() || this.i.value || document.activeElement === this.i) return; if (pausa-- > 0) return; const w = ej[k % ej.length]; c += d; if (c >= w.length) { d = -1; pausa = 26; } else if (c <= 0) { d = 1; k++; pausa = 5; } this.i.placeholder = w.slice(0, Math.max(0, c)) || ' '; }; this.tm = setInterval(paso, 62);
    f.addEventListener('submit', ev => { ev.preventDefault(); const v = this.n >= 0 ? this.s[this.n]?.texto : this.i.value.trim(); if (v) { this.cierra(); buscar(v); } else this.i.focus(); });
    this.i.addEventListener('focus', () => { this.i.placeholder = tx('ej'); this.pide(); }); this.i.addEventListener('input', () => { clearTimeout(this.t); this.t = setTimeout(() => this.pide(), 120); }); this.i.addEventListener('blur', () => setTimeout(() => !f.contains(document.activeElement) && this.cierra(), 160));
    this.i.addEventListener('keydown', ev => { if (this.su.hidden) return; if (ev.key === 'ArrowDown' || ev.key === 'ArrowUp') { ev.preventDefault(); const m = this.s.length + 1; this.n = (this.n + 1 + (ev.key === 'ArrowDown' ? 1 : -1) + m) % m - 1; this.marca(); } else if (ev.key === 'Escape') { ev.stopPropagation(); this.cierra(); } });
    this.su.addEventListener('pointerdown', ev => { const b = ev.target.closest('button'); if (b) { ev.preventDefault(); this.cierra(); buscar(this.s[+b.dataset.k].texto); } });
  }
  async pide() { const q = this.i.value.trim(), n = ++this.q; try { const d = await api('/api/sugerencias?q=' + encodeURIComponent(q)); if (n !== this.q || document.activeElement !== this.i || !Array.isArray(d)) return; this.s = d.slice(0, 6); this.n = -1; const ql = q.toLowerCase(); this.su.innerHTML = this.s.map((s, k) => `<button type="button" role="option" tabindex="-1" data-k="${k}">${svg(s.propia ? I.reloj : I.lupa, 15)}<span>${ql && s.texto.toLowerCase().startsWith(ql) ? esc(s.texto.slice(0, q.length)) + '<b>' + esc(s.texto.slice(q.length)) + '</b>' : esc(s.texto)}</span></button>`).join(''); this.su.hidden = !this.s.length; } catch (_) { } }
  marca() { [...this.su.children].forEach((b, k) => b.setAttribute('aria-selected', k === this.n)); if (this.n >= 0) this.i.value = this.s[this.n].texto; }
  cierra() { this.su.hidden = true; this.n = -1; this.q++; }
}

/* =====================================================================
   8. Paredes curvas: las filas y las parrillas dejan de ser planas; los lados vienen hacia ti
   ===================================================================== */
const calma = matchMedia('(prefers-reduced-motion:reduce)');
const arcos = {
  filas: new Set(), ve: null, raf: 0, sy: 0, vy: 0,
  mira(raiz = document) {
    if (calma.matches) return; this.ve ??= new IntersectionObserver(es => { es.forEach(e => { e.target._ve = e.isIntersecting; }); this.pide(); }, { rootMargin: '240px 0px' });
    raiz.querySelectorAll('.arco .fila,.curvo .fila,.curvo .rejilla,.curvo .albs').forEach(f => { if (f._arco || f.getAttribute('aria-hidden')) return; f._arco = { v: 0, x: f.scrollLeft, muro: !f.classList.contains('fila') }; this.filas.add(f); this.ve.observe(f); if (!f._arco.muro) f.addEventListener('scroll', () => this.pide(), { passive: true }); else new MutationObserver(() => { f._med = null; this.pide(); }).observe(f, { childList: true }); });
    if (!this.oye) { this.oye = true; addEventListener('resize', () => { for (const f of this.filas) f._med = null; this.pide(); }); addEventListener('scroll', () => this.filas.size && this.pide(), { passive: true }); }
  },
  pide() { if (!this.raf) this.raf = requestAnimationFrame(() => { this.raf = 0; this.dobla(); }); },
  mide(f, W) { const b = f.offsetLeft, a = f.offsetTop, p = f.offsetParent; return f._med = { n: f.children.length, W, c: [...f.children].map(c => { const s = c.offsetParent === p; return [c, c.offsetLeft - (s ? b : 0) + c.offsetWidth / 2, c.offsetTop - (s ? a : 0) + c.offsetHeight / 2]; }) }; },
  pon(c, k, t, br) { if (c._u === k) return; c._u = k; c.style.transform = t; if (br != null) c.style.setProperty('--br', br.toFixed(1) + '%'); },
  dobla() {
    let sigue = false; const dy = tope((scrollY - this.sy) / 70, -1, 1); this.sy = scrollY; this.vy += (dy - this.vy) * .2; if (Math.abs(this.vy) > .005) sigue = true; else this.vy = 0;
    for (const f of this.filas) {
      if (!f.isConnected) { this.filas.delete(f); this.ve.unobserve(f); continue; } if (!f._ve) continue; const o = f._arco, W = f.clientWidth; if (!W) continue; const M = f._med && f._med.n === f.children.length && f._med.W === W ? f._med : this.mide(f, W), cel = W < 700;
      if (o.muro) {                                            // parrilla: una pared cóncava; se inclina un poco con el impulso al bajar
        const top = f.getBoundingClientRect().top, vh = innerHeight, P = cel ? 1100 : 1700, gi = cel ? 7 : 15; for (const [c, m, n] of M.c) { const y = top + n - vh / 2, w = y / (vh / 2); if (Math.abs(w) > 1.7) { this.pon(c, 9, ''); continue; } const d = m - W / 2, u = d / (W / 2), v = tope(w, -1.25, 1.25), k = Math.round((v * v * v + this.vy * .6) * 500) / 500, a = -u * gi, z = u * u * (cel ? 12 : 62) - Math.max(0, Math.abs(v) - .55) * 60, x = k * (cel ? 3 : 5.5); this.pon(c, k, `translate(${(-d).toFixed(1)}px,${(-y).toFixed(1)}px) perspective(${P}px) translate(${d.toFixed(1)}px,${y.toFixed(1)}px) translateZ(${z.toFixed(1)}px) rotateY(${a.toFixed(2)}deg) rotateX(${x.toFixed(2)}deg)`, 50 + u * 40 + k * 14); } continue;
      }
      const x = f.scrollLeft, dv = tope((x - o.x) / 60, -1, 1); o.x = x; o.v += (dv - o.v) * .22; if (Math.abs(o.v) > .004) sigue = true; else o.v = 0; const cen = x + W / 2, gi = cel ? 15 : 24, P = cel ? 900 : 1500;
      for (const [c, m] of M.c) { const d = m - cen, u = d / (W / 2); if (Math.abs(u) > 1.75) { this.pon(c, 9, ''); continue; } const k = Math.round((u + o.v * .13) * 1000) / 1000, a = -u * gi - o.v * 9, z = u * u * (cel ? 34 : 96) - Math.abs(o.v) * 16; this.pon(c, k, `translateX(${(-d).toFixed(1)}px) perspective(${P}px) translateX(${d.toFixed(1)}px) translateZ(${z.toFixed(1)}px) rotateY(${a.toFixed(2)}deg)`, 50 + u * 46 + o.v * 30); }
    } if (sigue) this.pide();
  },
};

/* =====================================================================
   10. El pasador: los discos parados en una mesa redonda; se van pasando con la mano
   ===================================================================== */
const PISO = -.7, modu = (a, n) => ((a % n) + n) % n;
/* «Disco (Remastered) [feat. Fulano]» → el nombre en grande y lo demás en chico */
const nomDisco = s => { const m = /^(.{3,}?)\s*[([](.+)$/.exec(s || ''); if (!m) return [s || '', '']; return [m[1].replace(/[\s:–-]+$/, ''), m[2].replace(/\s*[)\]]\s*[([]\s*/g, ' · ').replace(/[)\]]/g, '').trim()]; };
class Pasador {
  constructor() {
    this.E = taller(); this.mem = new Map(); this.px = this.py = this.cx = this.cy = 0; this.fr = ts => this.cuadro(ts); this.ob = new ResizeObserver(() => { this.mide(); this.despierta(); });
    addEventListener('scroll', () => this.activo && this.despierta(), { passive: true }); document.addEventListener('visibilitychange', () => this.activo && this.despierta()); addEventListener('focus', () => this.activo && this.despierta());
  }
  /* o = { clave, tit, grupos: [[clave, título, discos]], ver }   ·   { clave, uno: disco } */
  html(o) {
    this.o = o; if (o.uno) return `<div class="pasa uno" id="pasa"><div class="pasa-c"></div></div>`;
    const m = this.memoria(o), g = o.grupos; if (!m.mano) m.g = g[0][0]; const G = g.find(x => x[0] === m.g) || g[0];
    return `<section class="pasa" id="pasa" aria-label="${esc(o.tit)}"><div class="pasa-c" tabindex="0" role="group" aria-roledescription="carrusel" aria-label="${esc(tx('pasa'))}">
      ${g.length > 1 ? `<div class="pasa-g" role="group" aria-label="${esc(o.tit)}">${g.map(x => `<button type="button" data-pg="${x[0]}" aria-pressed="${x === G}">${esc(x[1])}<small>${x[2].length}</small></button>`).join('')}</div>` : ''}
      <button class="pasa-f" type="button" data-pd="-1" aria-label="${esc(t('anterior'))}">${svg(I.izq, 20)}</button><button class="pasa-f der" type="button" data-pd="1" aria-label="${esc(t('siguiente'))}">${svg(I.der, 20)}</button></div>
      <div class="pasa-i"><div class="pasa-t" aria-live="polite"><h2></h2><p class="re"></p><p></p></div><div class="pasa-b"><button class="btn pri" type="button" data-pa="toca">${svg(I.play, 15, 'currentColor')} <span>${esc(tx('tocaDisco'))}</span></button><button class="btn" type="button" data-pa="abre">${esc(tx('abreDisco'))}</button></div><p class="pasa-n"><span></span>${o.ver ? `<button class="lnk" type="button" ${o.ver}>${esc(t('verTodos'))}</button>` : ''}</p></div></section>`;
  }
  memoria(o) { let m = this.mem.get(o.clave); if (!m) { m = { g: o.grupos?.[0]?.[0], x: {}, en: 0 }; this.mem.set(o.clave, m); if (this.mem.size > 24) this.mem.delete(this.mem.keys().next().value); } return m; }
  pon(el) {
    const o = this.o; if (!el || !o) return; const foco = this.foco; this.fo = null; this.el = el; this.caja = el.querySelector('.pasa-c'); this.m = this.memoria(o); this.uno = !!o.uno; if (!this.uno && !o.grupos.some(x => x[0] === this.m.g)) this.m.g = o.grupos[0][0];
    this.caja.prepend(this.E.cv); this.G = this.uno ? ['uno', '', [o.uno]] : o.grupos.find(x => x[0] === this.m.g); this.pone(this.G, true); this.ob.disconnect(); this.ob.observe(this.caja); this.activo = true; this.E.alVolver = this.E.alLlegar = () => this.despierta(); this.mide(); this.oye(); if (foco) this.caja.focus({ preventScroll: true });
    if (this.W && !tapada()) { this.E.sube(8); this.pinta(0); } this.despierta();
  }
  desmonta() { if (!this.activo) return; this.foco = document.activeElement === this.caja; this.guarda(); this.activo = false; this.ob.disconnect(); cancelAnimationFrame(this.raf); this.raf = 0; this.sobre = null; this.arr = null; }
  guarda() { if (this.G && this.m) this.m.x[this.G[0]] = this.cual(); }
  cual(x = this.meta) { return this.gira ? modu(Math.round(x), this.n) : tope(Math.round(x), 0, this.n - 1); }
  /* un grupo de discos sobre la mesa; se conserva el que tenías al frente aunque lleguen más */
  pone(G, igual) {
    const viejas = new Map((this.cs || []).map(c => [c.a.id, c])), antes = igual && this.clave === this.o.clave + G[0] ? this.cs?.[this.cual()]?.a.id : null; this.clave = this.o.clave + G[0]; this.n = G[2].length; this.gira = this.n > 4; this.lado = this.gira ? Math.min(8, (this.n - .02) / 2) : 8;
    this.cs = G[2].map((a, i) => viejas.get(a.id) || { a, i, asp: 1, foto: this.foto(a), se: (i * .381) % 1, saca: 0, p: [0, 0, 0], q: [0, 0, 0, 1], h: .8, a_: 0 }); this.cs.forEach((c, i) => { const f = this.foto(c.a); if (f !== c.foto) c.foto = f; c.a = G[2][i]; c.i = i; });
    let x = antes != null ? this.cs.findIndex(c => c.a.id === antes) : -1; if (x < 0) x = tope(this.m.x[G[0]] ?? 0, 0, this.cs.length - 1); else if (this.x != null) { this.x += x - this.meta; this.meta = x; } if (antes == null) { this.x = this.meta = x; this.v = 0; this.en = this.m.en && !this.uno ? .35 : 0; this.m.en = 1; } this.dice = -1;
  }
  foto(a) {
    if (a.portada) return this.E.foto([a.portada, a.portada.replace('600x600', '300x300')], 1); const f = this.E.foto(['sin:' + a.id], 1); if (!f.pide) this.E.pinta(f, (g, n) => { /* funda blanca con el nombre escrito */
      g.fillStyle = '#e9e3d6'; g.fillRect(0, 0, n, n); g.fillStyle = '#26211b'; g.textAlign = 'center'; const L = (s, y, px, it, max) => { let q = px; do { g.font = `${q}px ${it ? 'Arial,"Helvetica Neue",sans-serif' : LETRA}`; q -= 2; } while (g.measureText(s).width > n * .82 && q > 16); g.fillText(s, n / 2, y); }; const w = (a.titulo || '').split(' '), m = Math.ceil(w.length / 2); if ((a.titulo || '').length > 18 && w.length > 1) { L(w.slice(0, m).join(' '), n * .44, 54); L(w.slice(m).join(' '), n * .57, 54); } else L(a.titulo || '', n * .52, 58); L(a.artista || '', n * .72, 30, 1);
    }); return f;
  }
  mide() { if (!this.caja?.isConnected) return; const w = this.caja.clientWidth, h = this.caja.clientHeight; if (!w || !h) return; this.W = w; this.H = h; this.A = w / h; this.cel = w < 700 && !this.uno; this.E.cel = innerWidth < 700; this.E.mide(w, h, Math.min(devicePixelRatio || 1, 2)); }
  despierta() { this.quieto = performance.now(); if (this.activo && !this.raf) { this.ts = 0; this.raf = requestAnimationFrame(this.fr); } }
  cuadro(ts) {
    this.raf = 0; if (!this.activo) return; if (!this.el.isConnected) { this.desmonta(); return; } const r = this.caja.getBoundingClientRect(); if (tapada() || r.bottom < -20 || r.top > innerHeight + 40) return;
    const dt = this.ts ? Math.min(.04, (ts - this.ts) / 1000) : .016; this.ts = ts; const llego = this.E.sube(2); let vivo = llego > 0 || !!this.E.listas?.length; for (const c of this.cs) if (c.foto.tex && c.foto.ve < 1 && c.u < 9) { c.foto.ve = Math.min(1, c.foto.ve + dt * 3.2); vivo = true; }
    if (this.en < 1) { if (this.en > 0 || this.cs[this.cual()]?.foto.ve > .3 || (this.esp = (this.esp || 0) + dt) > 1.2) this.en = Math.min(1, this.en + dt / 1.25); vivo = true; }
    if (!this.arr?.mueve) { const k = 62, a = -k * (this.x - this.meta) - 2 * Math.sqrt(k) * .94 * this.v; this.v += a * dt; this.x += this.v * dt; if (Math.abs(this.v) < .003 && Math.abs(this.x - this.meta) < .0006) { this.x = this.meta; this.v = 0; } else vivo = true; }
    const s = 1 - Math.exp(-dt * 5); this.cx += (this.px - this.cx) * s; this.cy += (this.py - this.cy) * s; if (Math.abs(this.px - this.cx) + Math.abs(this.py - this.cy) > .004) vivo = true;
    if (this.pinta(dt)) vivo = true; const i = this.cual(this.x); if (i !== this.dice) this.info(i); if (!this.arr?.mueve && this.dentro) { const c = this.E.bajoEl(this.mx, this.my, this.vis); if (c !== this.sobre) { this.sobre = c; this.caja.style.cursor = c ? 'pointer' : ''; vivo = true; } }
    if (vivo || this.arr || ts - this.quieto < 250) this.raf = requestAnimationFrame(this.fr);
  }
  pinta(dt) {
    const { A, cel, uno } = this, tema = document.documentElement.dataset.tema === 'dark' ? 'dark' : 'light', L = LUCES[tema], R = cel ? 2.3 : 4.6, lim = cel ? 4 : 6, hl = cel ? .70 : .86, hc = uno ? 1.3 : cel ? 1.02 : 1.2, dg = (hl + .05) / R, en = 1 - Math.pow(1 - this.en, 4), giraEn = (1 - en) * (uno ? 0 : 1.15), vis = [], todo = []; let vivo = false;
    const la = this.lado, x0 = Math.ceil(this.x - la), x1 = Math.floor(this.x + la); for (const c of this.cs) c.u = 99;
    for (let i = x0; i <= x1; i++) {
      const c = this.cs[this.gira ? modu(i, this.n) : i]; if (!c) continue; const u = i - this.x, m = Math.abs(u); c.u = m; c.j = i; const s = Math.sign(u), fr = 1 - suave(Math.min(1, m)), a = u * dg + s * suave(Math.min(1, m)) * (s > 0 ? (cel ? .506 : .82) : (cel ? .276 : .42)) / R + giraEn; if (!c.foto.pide) this.E.pide(c.foto, m < 3); if (m >= lim || Math.abs(a) > 1.95) continue;
      const cerca = m < .4 && Math.abs(this.v) < 2.2 && en > .55 ? 1 : 0; const q = c.saca + (cerca - c.saca) * (1 - Math.exp(-dt * (cerca ? 3.6 : 9))); if (Math.abs(q - c.saca) > .0004) vivo = true; c.saca = q; const al = (c === this.sobre ? 1 : 0); c.lev = (c.lev || 0) + (al - (c.lev || 0)) * (1 - Math.exp(-dt * 9)); if (Math.abs(al - c.lev) > .004) vivo = true;
      const h = mz(hl, hc, fr), sn = Math.sin(a), cs = Math.cos(a), incl = -.055 - .02 * fr, z = -.12 + R * (cs - 1) + .34 * fr, giro_ = a * mz(.84, 1, fr) + (fr ? this.cx * .16 * fr : 0);
      c.p = [R * sn + (uno ? -.46 : cel ? -.12 * fr : -.16 * fr), PISO + h * .5 * Math.cos(incl) + c.lev * .028 + (uno ? 0 : 0), z]; c.q = qPor(giro(0, giro_, 0), giro(incl - this.cy * .05 * fr, 0, 0)); c.h = h; c.k = 0; c.g = .016 * h; c.r = .006; const d = 1 / Math.tan(Math.PI / 180 * 17) + .1 - z; c.bl = tope((d - 4.2) * .0046, 0, .02); c.osc = mz(1, .74, suave(tramo(-z, .1, 3.4))) * mz(.9, 1, fr);
      const carta = Object.assign(c.carta ||= {}, { c, foto: c.foto, asp: 1, p: c.p, q: c.q, h, k: 0, g: c.g, r: c.r, bl: c.bl, osc: c.osc, se: c.se, a: suave(tramo(Math.abs(a), 1.95, 1.75)) * suave(tramo(m, lim, lim - .6)) * (this.gira ? suave(tramo(m, la, la - .45)) : 1) * tope(en * 3) }); vis.push(carta); todo.push(carta);
      if (c.saca > .012) { const X = qGira(c.q, X3), hd = h * .955, sal = c.saca * h * (uno ? .56 : .42) + c.lev * h * .03, di = Object.assign(c.disco ||= { dis: 1, asp: 1, sorda: 0, se: c.se }, { c, tras: carta, foto: c.foto, h: hd, r: hd / 2, g: .005, k: 0, bl: 0, a: carta.a, som: .8, p: mas3(mas3(c.p, X, sal), qGira(c.q, Z3), -.001), q: qPor(c.q, giro(0, 0, -sal / (hd / 2) * 1.0 + .5)) }); todo.push(di); vis.push(di); }
    }
    this.vis = vis; const fo = this.fo ||= aLineal(colorDe('--fondo')), E = this.E; E.camara({ fov: 34, x: this.cx * .14, y: (uno ? .5 : cel ? .62 : .78) - this.cy * .06, ty: uno ? -.06 : cel ? -.08 : -.1, tx: 0, dz: .1 });
    E.dibuja({ cartas: todo, letreros: [], canto: L.canto, papel: L.papel, luz: { ...L, p: [-1.15, 3.1, 4.5], c: L.c.map(x => x * (tema === 'dark' ? 1.32 : 1.1)), r: tema === 'dark' ? .85 : .95, globo: [0, 0, -9, 0] }, pared: { z: -6.4, c: fo, pc: L.pc.map(x => x * (tema === 'dark' ? 1.5 : 1)), poza: [0, -.35, uno ? 1.5 : 2.5, 1], sombra: L.sombra * 1.12, piso: PISO, baja: 1, techo: 1, lados: uno ? 1 : 0 } }); return vivo;
  }
  info(i) { this.dice = i; if (this.uno) return; const a = this.cs[i]?.a; if (!a) return; const T = this.el.querySelector('.pasa-t'); const [tt, resto] = nomDisco(a.titulo); T.firstElementChild.textContent = tt; T.children[1].textContent = resto; T.lastElementChild.textContent = [a.artista, a.anio, a.pistas ? textoCanciones(a.pistas) : ''].filter(Boolean).join(' · '); this.el.querySelector('.pasa-n span').textContent = tx('de', i + 1, this.cs.length); T.classList.remove('va'); void T.offsetWidth; T.classList.add('va'); this.el.querySelector('[data-pd="-1"]').disabled = !this.gira && i <= 0; this.el.querySelector('[data-pd="1"]').disabled = !this.gira && i >= this.n - 1; }
  ve(i) { this.meta = this.gira ? i : tope(i, 0, this.n - 1); this.guarda(); this.despierta(); }
  abre(a) { ir('album:' + a.id); }
  async toca(a, b) {
    if (this.pide === a.id) return; this.pide = a.id; b?.classList.add('carga'); const q = String(a.id).startsWith('yt-') ? '?artista=' + encodeURIComponent(a.artista || '') : '?pais=' + encodeURIComponent(a.pais || '');
    try { const d = await api('/api/album/' + a.id + q), vs = d && !d.error ? disponibles(d) : []; if (!vs.length) { toast(t('noDisponible')); return; } enOrden(); tocarLista(vs, 0, false, { id: 'x:' + d.titulo, nombre: d.titulo }); } catch (_) { toast(t('noDisponible')); } finally { this.pide = null; b?.classList.remove('carga'); }
  }
  oye() {
    const C = this.caja, pos = ev => { const r = C.getBoundingClientRect(); this.mx = ev.clientX - r.left; this.my = ev.clientY - r.top; this.px = this.mx / this.W * 2 - 1; this.py = this.my / this.H * 2 - 1; this.dentro = ev.pointerType !== 'touch' && !ev.target.closest('button'); };
    C.addEventListener('pointermove', ev => { pos(ev); this.despierta(); const a = this.arr; if (!a || a.id !== ev.pointerId || this.uno) return; const dx = ev.clientX - a.x; if (!a.mueve && Math.hypot(dx, ev.clientY - a.y) > 7) { if (ev.pointerType === 'touch' && Math.abs(ev.clientY - a.y) > Math.abs(dx)) { this.arr = null; return; } a.mueve = true; C.setPointerCapture?.(ev.pointerId); C.classList.add('jala'); this.sobre = null; } if (a.mueve) { const p = -(ev.clientX - a.u) / (this.H * (this.cel ? .46 : .54)), d = Math.max(8, ev.timeStamp - a.ts) / 1000, fuera = !this.gira && (this.x < 0 || this.x > this.n - 1); this.x += p * (fuera ? .3 : 1); a.v = a.v * .55 + p / d * .45; a.u = ev.clientX; a.ts = ev.timeStamp; } });
    C.addEventListener('pointerdown', ev => { pos(ev); this.tocada = null; if (ev.button || ev.target.closest('button')) return; this.arr = { id: ev.pointerId, x: ev.clientX, y: ev.clientY, u: ev.clientX, ts: ev.timeStamp, v: 0, c: this.E.bajoEl(this.mx, this.my, this.vis || []) }; this.despierta(); });
    const fin = ev => { const a = this.arr; if (!a || a.id !== ev.pointerId) return; this.arr = null; C.classList.remove('jala'); if (a.mueve) { const v = ev.timeStamp - a.ts > 90 ? 0 : tope(a.v, -16, 16); this.v = v; this.ve(Math.round(this.x + v * .24)); return; } if (ev.type === 'pointerup' && a.c) this.tocada = a.c.c; };
    C.addEventListener('click', ev => { const c = this.tocada; this.tocada = null; if (!c || ev.target.closest('button')) return; ev.stopPropagation(); if (this.uno) $('#main [data-alba="todo"]')?.click(); else if (c.i === this.cual()) this.abre(c.a); else this.ve(c.j); });
    C.addEventListener('pointerup', fin); C.addEventListener('pointercancel', fin); C.addEventListener('pointerleave', () => { this.dentro = false; this.sobre = null; this.px = this.py = 0; this.despierta(); }); if (this.uno) return;
    C.addEventListener('wheel', ev => { if (Math.abs(ev.deltaX) <= Math.abs(ev.deltaY) * 1.15) return; ev.preventDefault(); this.meta = this.rue ?? this.x; this.rue = this.meta + ev.deltaX * .0052; if (!this.gira) this.rue = tope(this.rue, -.35, this.n - .65); this.meta = this.rue; clearTimeout(this.tr); this.tr = setTimeout(() => { this.rue = null; this.ve(Math.round(this.meta)); }, 110); this.despierta(); }, { passive: false });
    C.addEventListener('keydown', ev => { const i = Math.round(this.meta), y = this.cual(), k = { ArrowRight: i + 1, ArrowLeft: i - 1, PageDown: i + 5, PageUp: i - 5, Home: i - y, End: i - y + this.n - 1 }[ev.key]; if (k != null) { ev.preventDefault(); this.ve(k); } else if (ev.key === 'Enter' && ev.target === C) { ev.preventDefault(); this.abre(this.cs[y].a); } });
    this.el.addEventListener('click', ev => { const b = ev.target.closest('button'); if (!b) return; const i = Math.round(this.meta), a = this.cs[this.cual()]?.a; if (b.dataset.pd) this.ve(i + +b.dataset.pd); else if (b.dataset.pa === 'toca') this.toca(a, b); else if (b.dataset.pa === 'abre') this.abre(a); else if (b.dataset.pg) { this.guarda(); this.m.g = b.dataset.pg; this.m.mano = true; this.el.querySelectorAll('[data-pg]').forEach(x => x.setAttribute('aria-pressed', x === b)); this.G = this.o.grupos.find(x => x[0] === this.m.g); this.pone(this.G); this.en = 0; this.esp = 1; this.despierta(); } });
  }
}

/* =====================================================================
   11. La puerta: lo que la app llama
   ===================================================================== */
let casa = null, pasa = null, puede = null;
const sirve = () => { if (puede === null) { try { const g = document.createElement('canvas').getContext('webgl2'); puede = !!g && !calma.matches && CSS.supports('overflow', 'clip'); g?.getExtension('WEBGL_lose_context')?.loseContext(); } catch (_) { puede = false; } } return puede; };
const falla = e => { console.warn('Estudio en 3D:', e); puede = false; casa?.desmonta(); pasa?.desmonta(); casa = pasa = null; };
window.Estudio3D = {
  sirve,
  espera(d) { try { casa ??= new Casa(); casa.monta(d || casa.d || null); } catch (e) { falla(e); esqueleto(true); } },
  inicio(d) { try { casa ??= new Casa(); casa.monta(d); return true; } catch (e) { falla(e); return false; } },
  /* la casita y el logo vuelven al saludo: las portadas, desde la primera */
  saludo() { casa?.alSaludo(true); },
  /* la vista que había se va; la que llega engancha lo suyo */
  sale(html) { if (!html || !html.startsWith('<div class="i3"')) casa?.desmonta(); pasa?.desmonta(); },
  llega() { const m = $('#main'); try { const p = $('#pasa'); if (p && pasa) pasa.pon(p); if (/^(buscar|canal:|album:)/.test(vista)) { m.classList.add('curvo'); arcos.mira(m); } else m.classList.remove('curvo'); } catch (e) { falla(e); rerender(); } },
  /* discos para pasar: devuelve la pieza, o '' si el equipo no puede (y la app pone la fila de siempre) */
  discos(clave, tit, grupos, ver) { grupos = grupos.filter(g => g[2].length); if (!grupos.length || !sirve()) return ''; try { pasa ??= new Pasador(); return pasa.html({ clave, tit, grupos, ver }); } catch (e) { falla(e); return ''; } },
  disco(a) { if (!sirve()) return ''; try { pasa ??= new Pasador(); return pasa.html({ clave: 'uno:' + a.id, uno: a }); } catch (e) { falla(e); return ''; } },
  tema() { if (casa) { casa.ace = casa.fon = null; casa.lt = null; casa.despierta(); } if (pasa) { pasa.fo = null; pasa.despierta(); } }, get casa() { return casa; }, get pasa() { return pasa; }, arcos,
};
})();
