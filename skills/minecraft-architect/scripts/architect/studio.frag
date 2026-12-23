#version 330
// Each cell indexes a palette of block-local boxes. No mesh export or texture pack.
uniform usampler3D grid;
uniform sampler2D atlas, lamps;
uniform vec3 origin, rightDir, downDir, frontDir;
uniform ivec3 dims;
uniform vec2 resolution;
uniform float span, lens, dusk;
uniform int seq;
out vec4 color;

const float EPS=0.00035;
vec3 sun;
uint seed;
float rand() {
    seed=1664525u*seed+1013904223u;
    uint a=seed;
    a=(a^(a>>16u))*2246822519u;
    a=(a^(a>>13u))*3266489917u;
    return float(a^(a>>16u))/4294967296.;
}
float hash(vec3 q){
    vec3 p=fract(q*vec3(.1031,.1030,.0973));
    p+=dot(p,p.yzx+33.33);
    return fract((p.x+p.y)*p.z);
}
vec3 hemisphere(vec3 n){
    float a=rand()*6.283185, z=rand()*2.-1.;
    return normalize(n+vec3(sqrt(1.-z*z)*vec2(cos(a),sin(a)),z));
}
ivec2 tab(int k){return ivec2(k&255,k>>8);}
vec4 at(int k){return texelFetch(atlas,tab(k),0);}
float min3(vec3 v){return min(v.x,min(v.y,v.z));}
float max3(vec3 v){return max(v.x,max(v.y,v.z));}
vec3 face(vec3 t, vec3 rd){
    return -sign(rd)*(t.x>=max(t.y,t.z)?vec3(1,0,0):t.y>=t.z?vec3(0,1,0):vec3(0,0,1));
}

struct Hit{
    float t;
    float leaveCell;
    vec3 p;
    vec3 n;
    int state;
    int kind;
    int part;
};

bool trace(vec3 ro, vec3 rd, float limit, bool shadow, out Hit hit){
    vec3 rr=mix(rd,vec3(.0000001),lessThan(abs(rd),vec3(.0000001)));
    vec3 inv=1./rr;
    vec3 a=-ro*inv,b=(vec3(dims)-ro)*inv;
    vec3 nearT=min(a,b);
    float enter=max(0.,max3(nearT));
    float farT=min(limit,min3(max(a,b)));
    if(enter>=farT) return false;
    ivec3 cell=ivec3(clamp(floor(ro+rd*(enter+EPS)),vec3(0.),vec3(dims-1)));
    ivec3 stepDir=ivec3(sign(rr));
    vec3 edge=(vec3(cell)+step(vec3(0.),rr)-ro)*inv;
    vec3 delta=abs(inv);
    vec3 normal=face(edge-delta,rr);
    for(int i=0;i<dims.x+dims.y+dims.z+3;i++){
        float endT=min3(edge);
        int id=int(texelFetch(grid,cell.xzy,0).r);
        if(id>0){
            int kind=int(at(id*2).w);
            if(kind>=0 && !(shadow && (kind==9 || kind==10))){
                vec4 meta=at(id*2+1);
                float t=enter;
                vec3 n=normal;
                int part=0;
                if(meta.y>0.){
                    t=farT;
                    vec3 local=ro-vec3(cell);
                    for(int j=0;j<int(meta.y);j++){
                        int k=int(meta.x)+j*2;
                        vec3 l=(at(k).xyz-local)*inv, r=(at(k+1).xyz-local)*inv;
                        vec3 tn=min(l,r);
                        float t0=max3(tn);
                        if(t0>=-EPS && t0<t && t0<min3(max(l,r))){
                            n=face(tn,rr); t=max(0.,t0); part=j;
                        }
                    }
                }
                vec3 p=ro+t*rd;
                bool leafHole=kind==8 && hash(floor((p-n*.002)*16.))<.155;
                if(t<farT && !leafHole){
                    hit=Hit(t,endT,p,n,id,kind,part);
                    return true;
                }
            }
        }
        if(endT>=farT)break;
        vec3 adv=vec3(lessThanEqual(edge,vec3(endT)));
        cell+=ivec3(adv)*stepDir;
        if(any(lessThan(cell,ivec3(0))) || any(greaterThanEqual(cell,dims)))break;
        normal=face(-edge,rr);
        edge+=adv*delta;
        enter=endT;
    }
    return false;
}

// Axis-aligned face marks at a fixed pixel pitch. The seed stays in world space.
vec3 baseColor(Hit h){
    int m=h.kind;
    vec3 p=h.p-h.n*.001;
    vec3 c=at(2*h.state).rgb;
    vec4 meta=at(2*h.state+1);
    vec3 n=abs(h.n),v=fract(p);
    vec2 uv=n.x>.5?p.zy:n.y>.5?p.xz:p.xy;
    vec2 px=floor(uv*16.);
    vec2 q=mod(px,16.);
    float grit=hash(floor(p*16.))-.5;
    float block=hash(floor(p))-.5;
    float f=1.+.09*grit+.055*block;
    if(m==1 || m==2 || m==15){
        int axis=int(meta.z);
        bool endgrain=m==1 && n[axis]>.5;
        if(endgrain){
            float ring=floor(max(abs(q.x-7.5),abs(q.y-7.5)));
            f*=1.12+.16*sin(ring*2.);
        }else{
            bool vertical=(m==1 && (axis==1 || (axis==2 && n.y>.5))) || m==15;
            vec2 g=vertical?px.yx:px;
            float stripe=hash(vec3(floor(g.x/6.),g.y,1.));
            f*=.93+.15*stripe+.085*grit;
            if(m==2){
                vec2 r=mod(g+vec2(floor(g.y/4.)*8.,0.),vec2(16.,4.));
                if(r.y==0. || r.x==0.)f*=.78;
                if(r.y==3.)f*=1.06;
            }
            if(m==15){
                if(min(q.x,15.-q.x)<2. || q.y<2. || q.y>13.)f*=.65;
                if(q.x==2. || q.y==2.) f*=1.2;
            }
        }
    }else if(m==3 || m==4 || m==5){
        vec2 size=m==3?vec2(16.):m==4?vec2(12.,6.):vec2(8.,4.);
        vec2 r=px+vec2(m==3?0.:floor(px.y/size.y)*size.x*.5,0.);
        vec2 st=mod(r,size);
        f*=1.+.15*grit+.14*(hash(vec3(floor(r/size),1.))-.5);
        if(st.x==0. || st.y==0.)f*=m==3?.84:.65;
        else if(st.y==size.y-1.)f*=1.11;
    }else if(m==6){
        f*=1.+.045*grit;
    }else if(m==7 && n.y<.5){
        float t=mod(q.y,8.);
        float book=floor(q.x/2.);
        float j=hash(vec3(floor(uv.x)*8.+book,floor(uv.y*2.),floor(p.x+p.z)));
        if(t<1. || q.y>=15.)c=vec3(.74,.49,.27);
        else if(t>4.+floor(j*3.))c=vec3(.20,.11,.065);
        else{
            c=j<.2?vec3(.69,.24,.16):j<.39?vec3(.14,.44,.42):j<.61?vec3(.26,.35,.51):
              j<.76?vec3(.68,.46,.21):j<.89?vec3(.40,.22,.24):vec3(.53,.57,.32);
            if(mod(q.x,2.)==0.) f*=.75;
            if(t==4. && j>.42)c=vec3(.87,.67,.36);
        }
    }else if(m==8){
        f*=1.+.38*grit+.22*(hash(floor(p*5.))-.5);
        if(meta.w>.5 && hash(floor(p*4.))<.18)c=vec3(.96,.59,.76);
    }else if(m==11){
        f*=1.+.115*grit;
        if(mod(q.x+q.y,2.)==0.)f*=.94;
    }else if(m==13 && h.part!=0){
        c=vec3(.26,.23,.22);
    }else if(m==14 && h.part>=2){
        c=vec3(.34,.58,.26);
    }else if(m==16){
        if(n.y<.5 && q.y<11.+floor(grit*4.))c=vec3(.49,.34,.22);
        f*=1.+.18*grit;
    }else if(m==17 && h.part==0){
        c=vec3(.31,.53,.18);
    }
    return clamp(f*c,.025,1.);
}

vec3 sky(vec3 rd){
    float y=smoothstep(-.32,.49,rd.y);
    vec3 high=mix(vec3(.15,.51,1.),vec3(.024,.045,.185),dusk);
    vec3 horizon=mix(vec3(1.57,1.64,1.58),vec3(.98,.46,.30),dusk);
    return mix(horizon,high,y)+vec3(1.,.58,.31)*pow(max(0.,dot(sun,rd)),7.)*.42;
}

vec3 lighting(Hit h, vec3 rd, bool secondary){
    vec3 base=baseColor(h);
    if(h.kind==12) return base*base*vec3(4.3,2.9,1.25);
    if(h.kind==13 && h.part==0){
        vec3 local=fract(h.p-h.n*.001);
        float y=local.y-.18*at(2*h.state+1).w;
        float u=abs((abs(h.n.x)>.5?local.z:local.x)-.5);
        if(y>.065 && y<.475 && u<.183)
            return base*base*vec3(5.2,2.13,1.)*(1.-u*1.85);
        base=vec3(.30,.22,.16);
    }
    vec3 n=h.n;
    vec3 ro=h.p+EPS*n;
    Hit blocker;
    vec3 lightDir=normalize(sun+(.014+.018*dusk)*hemisphere(sun));
    float cosSun=max(dot(n,lightDir),0.);
    if(cosSun>.0 && trace(ro,lightDir,120.,true,blocker))cosSun=0.;
    vec3 direct=mix(vec3(1.16,1.,.77),vec3(.42,.17,.065),dusk)*cosSun;
    // Directional ambient visibility from the actual surrounding blocks.
    float ambient=1.;
    if(!secondary){
        for(int i=0;i<2;i++){
            vec3 probe=hemisphere(n);
            if(trace(ro,probe,10.,true,blocker))
                ambient-=.44/(1.+.22*blocker.t);
        }
    }
    vec3 indirect=mix(vec3(.51,.61,.77),vec3(.19,.25,.48),dusk)
                  *(.78+.22*n.y)*ambient;
    if(!secondary){
        ivec3 buckets=(dims+3)/4;
        ivec3 key=clamp(ivec3(h.p)/4,ivec3(0),buckets-1);
        int idx=8*((key.z*buckets.y+key.y)*buckets.x+key.x);
        for(int i=0;i<8;i++){
            vec4 lamp=texelFetch(lamps,tab(idx+i),0);
            if(lamp.w==0.)break;
            vec3 toLamp=lamp.xyz-ro;
            float d=length(toLamp);
            vec3 l=toLamp/max(.02,d);
            float cosine=dot(n,l);
            if(d>10. || cosine<=0.)continue;
            float power=(1.-smoothstep(5.,10.,d))*(.86*cosine+.14)/(1.+.36*d*d);
            vec3 area=normalize(toLamp+.12*hemisphere(l));
            float target=d-.51/max3(abs(area));
            if(target>.0 && trace(ro,area,target,true,blocker))power*=.085;
            direct+=power*(lamp.w>0.?vec3(2.2,1.16,.41):vec3(.5,1.4,2.2))*(1.+dusk);
        }
    }
    return base*base*(direct+indirect+vec3(.033,.026,.025));
}
vec3 scene(vec3 ro,vec3 rd){
    vec3 sum=vec3(0.),through=vec3(1.);
    bool reflected=false;
    for(int i=0;i<10;i++){
        Hit h;
        if(!trace(ro,rd,100000.,false,h))return sum+through*sky(rd);
        if(h.kind!=9 && h.kind!=10) return sum+through*lighting(h,rd,false);
        bool water=h.kind==10;
        vec3 tint=at(2*h.state).rgb;
        vec3 n=h.n;
        if(water && n.y>.5){
            vec2 q=floor(h.p.xz*16.)/16.;
            n=normalize(n+vec3(.035*sin(5.*q.x+q.y),0.,.05*sin(q.x+q.y*9.)));
        }
        float grazing=pow(1.-abs(dot(rd,n)),4.);
        float fresnel=water?.16+.52*grazing:.065+.36*grazing;
        if(!reflected){
            vec3 ref=reflect(rd,n);
            Hit other;
            vec3 env=sky(ref);
            if(trace(h.p+h.n*EPS,ref,80.,false,other) && other.kind!=9 && other.kind!=10)
                env=lighting(other,ref,true);
            sum+=through*env*fresnel;
            through*=1.-fresnel;
            reflected=true;
        }
        if(water){
            sum+=through*mix(vec3(.033,.28,.36),vec3(.025,.095,.16),dusk)*.65;
            through*=vec3(.29,.44,.48);
        }else{
            vec3 q=abs(fract(h.p-h.n*EPS)-.5)*(1.-abs(h.n));
            bool stained=at(2*h.state+1).w>.5;
            float opacity=max3(q)>.445?.20:stained?.155:.042;
            sum+=through*opacity*tint*tint*(1.-dusk*.67);
            through*=mix(vec3(1.),tint,stained?.55:.20)*(1.-opacity);
        }
        ro+=rd*(h.leaveCell+EPS);
    }
    return sum+through*sky(rd);
}

void main(){
    seed=uint(gl_FragCoord.x)*16777619u+uint(gl_FragCoord.y)*14821u+uint(seq)*831733u;
    vec2 p=gl_FragCoord.xy+(vec2(rand(),rand())-.5)-resolution*.5;
    vec3 offset=(p.x*rightDir-p.y*downDir)/resolution.x;
    vec3 rd=normalize(frontDir+(span>0.?0.:lens)*offset);
    sun=normalize(mix(vec3(-.67,1.,.79),vec3(-.89,.29,.60),dusk));
    vec3 rgb=scene(origin+offset*span,rd);
    color=vec4(rgb,1.);
}
