// The drawings of Apex, as formulas for the graphics card. ascii.ts turns their light into characters.
// p is the place (the middle is 0,0 and y goes up), T the seconds.

/** What every formula may use. */
export const common = `
uniform vec2 R;uniform float T;uniform vec2 U,O;uniform int STEPS;out vec4 o;
#define S(a,b,v) smoothstep(a,b,v)
float h(vec2 p){p=fract(p*vec2(123.34,456.21));p+=dot(p,p+45.32);return fract(p.x*p.y);}
float hs(vec2 p){return h(p*.731+3.17);}
float n(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h(i),h(i+vec2(1,0)),f.x),mix(h(i+vec2(0,1)),h(i+vec2(1,1)),f.x),f.y);}
float fb(vec2 p){float s=0.,a=.5;for(int k=0;k<3;k++){s+=a*n(p);p*=2.03;a*=.5;}return s;}
float sat(float v){return clamp(v,0.,1.);}
// an engraved line where v is whole: thick where there is light, thin where there is little. g: how fast v changes for each point
float thin(float v,float w){float g=max(length(vec2(dFdx(v),dFdy(v))),1e-5);return sat(w-abs(v-round(v))/g+.5)*sat(1.8-g*4.4);}
float engrave(float v,float g,float tone,float most){g=max(g,1e-5);float d=abs(v-round(v))/g,w=min(tone,1.)*most*.5/g;return sat(w-d+.5)*sat(1.8-g*4.4)*sat(tone*2.2);}
float slope(float v){return length(vec2(dFdx(v),dFdy(v)));}
float eng(float v,float tone,float most){return engrave(v,slope(v),tone,most);}
// body: the smooth light on the surface that carries the lines. A drawing sets it. brushed: metal polished along the line, a = along, v = across
float body=0.;float brushed(float a,float v){return n(vec2(a,v*7.))*.40+n(vec2(a*1.7+9.,v*23.))*.35+n(vec2(a*2.6+4.,v*71.))*.25;}
float dust(vec2 p,float v){vec2 q=p*160.;return step(v,h(floor(q)))*S(.35,.1,length(fract(q)-.5));}
`;

/** The inside of the vessel, for the first screen: a ring-shaped chamber. Seen from within, its middle is two curved walls, the shape of the logo. */
const chamber = `
const float SEAM=.98;float pw(float a,float e){return pow(max(a,1e-5),e);}
// the wall as one number: below 0 inside
float wall(vec3 q){float r=length(q.xy)-6.,a=r<0.?2.42:2.2;return (pw(pw(abs(r)/a,2.5)+pw(abs(q.z)/1.3,2.5),.4)-1.);}
vec3 look(vec3 from,vec3 to,float roll,vec2 p){vec3 f=normalize(to-from),r=normalize(cross(f,vec3(0,0,1))),u=cross(r,f);float c=cos(roll),s=sin(roll);p=mat2(c,s,-s,c)*p;return normalize(f+r*p.x+u*p.y);}
struct Hit{vec3 q,n;float u,v,far;};
Hit meet(vec3 o,vec3 d){float t=.05;for(int k=0;k<STEPS;k++){float w=-wall(o+d*t);if(w<.0006)break;t+=w*1.05;}
 Hit h;h.q=o+d*t;h.far=t;float r=length(h.q.xy)-6.,a=r<0.?2.42:2.2;vec2 g=vec2(sign(r)*pw(abs(r)/a,1.5)/a,sign(h.q.z)*pw(abs(h.q.z)/1.3,1.5)/1.3);
 h.n=-normalize(vec3(normalize(h.q.xy)*g.x,g.y));h.u=atan(pw(abs(h.q.z)/1.3,1.25),pw(abs(r)/a,1.25)*-sign(r))*sign(h.q.z);h.v=atan(h.q.y,h.q.x);return h;}
// the plates run from seam to seam, and the power runs along them to the light. cool, warm: how much light of each kind falls here
vec2 plates(Hit h,float many,float cool,float warm,float line){float k=h.v*many/6.28319,id=floor(k+.5),du=abs(h.u)-SEAM,near=exp(-abs(du)*4.6);
 float go=S(.28,.72,n(vec2(abs(du)*2.6+T*.34+hs(vec2(id,1.))*40.,id*3.7))),plate=.62+.76*hs(vec2(id,5.)),br=brushed(du*3.,k*.21);
 float pulse=.55+.75*n(vec2(h.v*2.2-T*.5,2.+sign(h.u))),hot=warm*(near*.62+.05)*pulse,all=cool*plate+hot;
 float l=engrave(k,slope(k),all*(.40+1.05*go),.62)*1.12;body=all*(.34+.60*br)*(.62+.38*go);l=max(l,all*(.08+.66*S(.4,.8,br)));
 float dp=abs(du)/max(slope(h.u),1e-5),ring=exp(-dp*dp*line)*(.45+.55*pulse);l=max(l*(1.-ring),ring*1.7*warm);body+=ring*warm*.9+warm*exp(-abs(du)*30.)*.30;
 return vec2(l,sat(hot*1.7/(all+.04)*(.30+.85*near)+ring*warm*1.4));}
`;

// each gives the light and the heat (how much of the power is there), both 0 to 1
export const drawings = {
  // the first screen: straight into the vessel. The middle stays dark, for words
  vessel: `${chamber}vec2 art(vec2 p){vec3 o=vec3(7.9,0,.05);Hit h=meet(o,look(o,vec3(0,0,.05),0.,p*vec2(.995,1.184)));float r=length(h.q.xy),side=abs(h.q.y)/r,inner=S(6.4,5.6,r);
   float top=S(.60,.44,p.y),low=S(1.9,1.2,abs(h.u)),cool=pow(S(.30,.90,side),1.35)*inner*(1.75-.95*S(.9,1.45,abs(h.u)))*S(5.4,2.6,abs(h.q.y))*top,front=S(1.,.35,side);
   return plates(h,420.,cool,(inner*(.40+.30*front)*(.35+.65*low)+(1.-inner)*.10)*(.25+.75*top),.11);}`,
  // the end: the wall of the vessel from very near, soft folds of metal with light sliding over them, a little warm at the lower edge. It stays behind the words
  folds: `float hgt(vec2 q){return n(vec2(q.x*1.35+q.y*1.1-T*.035,q.y*.9+T*.02))*.75+n(vec2(q.x*2.7-q.y*1.3+T*.03,q.y*1.6+7.))*.25;}
   vec2 art(vec2 p){float e=.01,a=hgt(p),dx=(hgt(p+vec2(e,0))-a)/e,dy=(hgt(p+vec2(0,e))-a)/e,k=(p.y+a*.24)*88.,id=floor(k+.5),al=p.x*1.4-T*.2,go=S(.22,.80,n(vec2(al+hs(vec2(id,1.))*40.,id*3.7))),br=brushed(al*.8,k*.17);
   float light=pow(sat(.42-dx*.34+dy*.22),1.6),low=exp(-(p.y+.21)*8.5)*(.50+.50*S(.25,.75,n(vec2(p.x*1.2+T*.05,2.)))),warm=low*(.17+.16*light),all=(light+.10)*max(1.-.75*low,0.)+warm;
   body=all*(.42+.50*br)*(.75+.25*go);return vec2(max(eng(k,all*(.62+.70*go),.56),all*.42*S(.45,.8,br)),sat(warm*1.75/(all+.03)));}`,
  // one curve again and again, light sliding over it
  fan: `vec2 art(vec2 p){vec2 c=vec2(p.x-.95,-p.y-.78);float r=length(c),a=atan(c.y,c.x),f=(a+1.15*log(r+.25)+.18*sin(r*3.))/6.28318*46.,i=floor(f),u=f-i,at=1.00+.15*sin(T*.22)-.07*sin(i*.55-T*.4);
   float sw=exp(-pow((r-at)/.40,2.)),wave_=.72+.28*sin(i*.42+r*2.3-T*.3),b=pow(1.-u,1.9)*(.10+1.05*sw)*wave_;
   float l=b*(.80+.34*fb(vec2(r*30.,f*1.2)));l=max(l,eng(f*6.,.62*(1.-u)*sw*S(.10,.45,u),.62)*.6);l+=eng(f,.14+.32*sw,.40)*(.22+1.05*sw)+pow(S(.80,1.,u),2.)*.10*sw;
   float br=brushed(r*1.1+i*3.7,u*1.1+i);body=(pow(1.-u,1.5)*(.12+1.15*sw)*wave_*(.35+1.05*S(.25,.75,br))+pow(S(.86,1.,u),2.)*.12*sw)*S(.0,.05,u)*S(.28,.66,r);
   float run=exp(-pow((r-at-.02)/.05,2.))*exp(-u*9.)*S(.2,.9,sin(i*.9+T*.3));return vec2((l+run*.5)*S(.28,.66,r),sat(pow(1.-u,1.8)*exp(-pow((r-at)/.27,2.))*1.12*wave_+run*.5+.05));}`,
  // many lanes, one narrow place, and out as one
  waves: `vec2 art(vec2 p){float x=p.x,w=.035+.30*pow(S(.28,-.46,x),1.1),s=p.y/w,k=floor(s*2.5+.5),in_=S(.40,.26,abs(s*2.5-k))*step(abs(k),2.5)*S(-.66,-.50,x),run=x*4.-T*(.35+.25*h(vec2(k,3)))+h(vec2(k,5))*30.,go=S(.30,.62,n(vec2(run,k*9.1)));
   float tight=S(-.55,.32,x),l=eng(s*2.5*7.,(.46+.85*go)*(.55+.7*tight),.62)*in_;l=max(l,in_*S(-.22,.12,x)*(.22+.75*go));l=mix(l,exp(-pow(p.y/.022,2.))*(.42+.35*n(vec2(x*9.-T*2.,1.))),S(.20,.32,x));
   float y=abs(p.y),gate=exp(-abs(x-.29)*80.)*S(.36,.03,y)*(.45+.55*S(.35,.65,fract(p.y*22.))),burst=exp(-length(vec2((x-.29)*1.2,p.y))*16.),ray=exp(-abs(p.y)*260.)*exp(-abs(x-.29)*3.)*.5;
   body=in_*(.10+.42*go)*(.4+.8*tight)+exp(-pow(p.y/.034,2.))*S(.16,.32,x)*.26+burst*.40+exp(-pow(s/1.0,2.)*1.2)*.20*S(-.35,.25,x)*S(.42,.30,x);
   float sp=dust(p-vec2(T*.03,0),.975)*exp(-pow(p.y/.07,2.))*S(.30,.40,x);return vec2(l+gate*.55+burst*.28+ray+sp*.7,sat(tight*in_*.8*go+S(.24,.34,x)*exp(-pow(p.y/.05,2.))+gate*.55+burst*.7+sp*.5));}`,
} as const;

export type DrawingName = keyof typeof drawings;
