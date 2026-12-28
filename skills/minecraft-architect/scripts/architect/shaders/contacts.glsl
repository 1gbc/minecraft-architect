// The shadow filter is biased away from its receiver. Bound it with short
// rays through the actual model quads, irrespective of the atlas texel size.
uniform isampler2D contactGrid;
uniform int contactShift;
uniform sampler2D models;

// Six cell bits, one paired-face flag and a 24-bit quad index.
int contactAt(int i){
    ivec2 texel=ivec2(i&((1<<contactShift)-1),i>>contactShift);
    return texelFetch(contactGrid,texel,0).r;
}

vec4 cornerData(int q,int i){
    int stride=textureSize(models,0).x/9;
    return texelFetch(models,ivec2((q%stride)*9+i,q/stride),0);
}

// Solve for the two coordinates on the parallelogram and the ray distance.
// Use the cutout facing each light sample, not the union of both patterns.
float intersectQuad(int q,bool paired,vec3 origin,vec3 ray,float nearest){
    vec4 a=cornerData(q,0),b=cornerData(q,1),c=cornerData(q,3);
    vec3 e=b.xyz-a.xyz,f=c.xyz-a.xyz;
    vec3 o=origin-a.xyz,h=cross(ray,f),g=cross(o,e);
    float det=dot(e,h);
    // det = -dot(ray,cross(e,f)). Unpaired faces still cast both ways.
    if(abs(det)<1e-10 || (paired && det>0.)) return nearest;
    vec3 hit=vec3(dot(o,h),dot(ray,g),dot(f,g))/det;
    if(hit.z<=0. || hit.z>=nearest || min(hit.x,hit.y)<0. || max(hit.x,hit.y)>1.) return nearest;
    vec4 t=cornerData(q,4);
    vec2 uv=vec2(a.w,t.x)+hit.x*vec2(b.w-a.w,t.y-t.x)+hit.y*vec2(c.w-a.w,t.w-t.x);
    if(cornerData(q,7).w>1.5 || texelAt(ivec4(cornerData(q,8)),uv,0).a>=.5) return hit.z;
    return nearest;
}

float cellHit(ivec3 cell,vec3 origin,vec3 ray,float nearest){
    ivec3 size=ivec3(2.*center);
    if(any(lessThan(cell,ivec3(0))) || any(greaterThanEqual(cell,size))) return nearest;
    ivec3 tiles=(size+3)/4,b=cell/4,c=cell&3;
    int index=b.x+tiles.x*(b.z+tiles.z*b.y);
    int low=contactAt(index),end=contactAt(index+1),high=end;
    int key=(c.x+4*c.z+16*c.y)<<25;
    while(low<high){
        int mid=(low+high)/2;
        if(contactAt(mid)<key) low=mid+1;
        else high=mid;
    }
    for(int i=low;i<end;i++){
        int q=contactAt(i)-key;
        if(q>=0x2000000) break;
        nearest=intersectQuad(q&0xffffff,q>=0x1000000,origin-vec3(cell),ray,nearest);
    }
    return nearest;
}

// Fully cover the diagonal of two adjacent cells (2 x 1 x 1), then fade
// to the diagonal of a 2 x 2 x 2 cube. At most nine boundaries are crossed.
float localLight(vec3 p,vec3 ray){
    float diagonal=sqrt(3.);
    float nearest=2.*diagonal;
    ivec3 cell=ivec3(floor(p));
    vec3 dir=sign(ray),stride=1./max(abs(ray),vec3(1e-10));
    vec3 next=(.5+dir*(.5-fract(p)))*stride;
    for(int i=0;i<10;i++){
        nearest=cellHit(cell,p,ray,nearest);
        float t=min(next.x,min(next.y,next.z));
        if(t>=nearest) break;
        vec3 crossed=step(next,vec3(t));
        cell+=ivec3(crossed*dir);
        next+=crossed*stride;
    }
    return smoothstep(sqrt(6.),2.*diagonal,nearest);
}

float contactLight(vec3 p,vec3 normal,vec3 sun,vec2 d,float spread){
    // Move just a few float spacings off the receiving plane.
    p+=normal*max(1.,dot(abs(normal),abs(p)))*exp2(-21.);
    // Two opposite pairs at the RMS radii of equal-area disk annuli.
    float light=0.,total=0.;
    for(int i=0;i<2;i++){
        vec2 disk=d*spread*sqrt((float(i)+.5)*.5);
        vec3 delta=transpose(sunProjection)*vec3(disk*.5/shadowScale,0.);
        for(int side=-1;side<=1;side+=2){
            vec3 ray=sun+float(side)*delta;
            float weight=max(0.,dot(ray,normal));
            light+=weight*localLight(p,ray);
            total+=weight;
        }
        d=vec2(-d.y,d.x);
    }
    return light/total;
}
