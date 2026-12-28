#version 330
uniform sampler2D imageTex,zTex;
uniform ivec2 samples;
uniform float strength,span,farZ;
uniform vec2 scale,frame;
uniform mat3 view;
in vec2 screen;
out vec4 color;

vec3 position(vec2 uv){
    float z=texelFetch(zTex,ivec2(uv*frame),0).x;
    vec2 xy=(2.*uv-1.)/scale;
    if(span>0.) return vec3(xy,z*farZ);
    z=.05/(1.-z+z*(.05/farZ));
    return vec3(xy*z,z);
}

// Short-range contact complements Java's vertex AO. Distances are in blocks.
float occlusion(int id,vec3 p,vec2 uv,vec2 size){
    if(id<0) return 0.;
    vec3 n=view[id/2]*(id%2==0?1.:-1.);
    float radius=1.85;
    vec2 r=.5*scale*radius/(span>0.?1.:p.z);
    float a=6.283185*fract(52.982*fract(dot(gl_FragCoord.xy,vec2(.06711056,.00583715))));
    vec2 dir=vec2(cos(a),sin(a));
    float sum=0.;
    for(int i=0;i<12;++i){
        dir=mat2(-.7374,.6755,-.6755,-.7374)*dir;
        vec2 probe=uv+dir*r*((float(i)+.85)/12.);
        if(any(lessThan(probe,vec2(0.))) || any(greaterThanEqual(probe,vec2(1.)))) continue;
        vec3 v=position((floor(probe*size)+.5)/size)-p;
        float d2=dot(v,v);
        float angle=dot(n,v)*inversesqrt(d2+.0004);
        float weight=max(0.,1.-d2/(radius*radius));
        sum+=max(0.,angle-.07)*weight*weight;
    }
    return min(.34,sum*(1.60/12.));
}

float contact(){
    vec2 size=frame;
    vec2 pixel=clamp(floor(screen*size),vec2(0.),size-1.);
    vec2 uv=(pixel+.5)/size;
    int id=int(texelFetch(imageTex,ivec2(pixel),0).a*8.+.5)-1;
    vec3 p=position(uv);
    float ao=occlusion(id,p,uv,size);
    // Share just the occlusion term with two lanes of a 2x2 fragment quad.
    // Reject depth steps and changes of face. Texture detail stays untouched.
    vec2 side=1.-2.*mod(floor(gl_FragCoord.xy),2.);
    vec2 delta=vec2(dFdx(ao),dFdy(ao))*side;
    vec2 edge=abs(vec2(dFdx(float(id)),dFdy(float(id))))
             +abs(vec2(dFdx(p.z),dFdy(p.z)))*4.;
    ao+=dot(delta,1.-step(vec2(.5),edge))/3.;
    return id<0?1.:1.-strength*clamp(ao,0.,.34);
}

void main(){
    if(samples==ivec2(2) || samples==ivec2(1)){
        color=texture(imageTex,screen*(frame/vec2(textureSize(imageTex,0))));
    }else{
        ivec2 p=ivec2(gl_FragCoord.xy)*samples;
        vec4 sum=vec4(0.);
        for(int y=0;y<samples.y;y++)for(int x=0;x<samples.x;x++)
            sum+=texelFetch(imageTex,p+ivec2(x,y),0);
        color=sum/float(samples.x*samples.y);
    }
    color.rgb*=contact();
    color.a=1.;
}
