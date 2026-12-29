#version 330
uniform sampler2D imageTex,zTex,meterTex;
uniform bool structural;
uniform ivec2 samples;
uniform float span,nearZ,farZ,lift;
uniform vec2 scale,frame;
uniform mat3 view;
in vec2 screen;
out vec4 color;

vec3 position(vec2 uv){
    float z=texelFetch(zTex,ivec2(uv*frame),0).x;
    vec2 xy=(2.*uv-1.)/scale;
    if(span>0.) return vec3(xy,z*farZ);
    z=nearZ/(1.-z+z*(nearZ/farZ));
    return vec3(xy*z,z);
}

// Only a material's indirect component receives extra contact shading.
float occlusion(int id,vec3 p,vec2 uv,vec2 size){
    if(id<0) return 0.;
    vec3 n=view[id/2]*(id%2==0?1.:-1.);
    float radius=structural?1.85:3.9;
    vec2 r=.5*scale*radius/(span>0.?1.:p.z);
    float a=6.283185*fract(52.982*fract(dot(gl_FragCoord.xy,vec2(.06711056,.00583715))));
    vec2 dir=vec2(cos(a),sin(a));
    float sum=0.;
    int taps=structural?12:20;
    for(int i=0;i<taps;++i){
        dir=mat2(-.7374,.6755,-.6755,-.7374)*dir;
        float f=(float(i)+.85)/float(taps);
        vec2 probe=uv+dir*r*(structural?f:f*(.15+.85*f));
        if(any(lessThan(probe,vec2(0.))) || any(greaterThanEqual(probe,vec2(1.)))) continue;
        vec3 v=position((floor(probe*size)+.5)/size)-p;
        float d2=dot(v,v);
        float angle=dot(n,v)*inversesqrt(d2+.0004);
        float weight=max(0.,1.-d2/(radius*radius));
        sum+=max(0.,angle-.07)*weight*weight;
    }
    return structural?min(.34,sum*(1.60/12.)):min(.40,sum*(1.90/20.));
}

float contact(){
    vec2 size=frame;
    vec2 pixel=clamp(floor(screen*size),vec2(0.),size-1.);
    vec2 uv=(pixel+.5)/size;
    int packedFace=int(texelFetch(imageTex,ivec2(pixel),0).a*255.+.5);
    int id=(packedFace>>5)-1;
    if(id==6) id=-1;
    float indirect=float(packedFace&31)/31.;
    vec3 p=position(uv);
    float ao=occlusion(id,p,uv,size);
    // Share just the occlusion term with two lanes of a 2x2 fragment quad.
    // Reject depth steps and changes of face. Texture detail stays untouched.
    vec2 side=1.-2.*mod(floor(gl_FragCoord.xy),2.);
    vec2 delta=vec2(dFdx(ao),dFdy(ao))*side;
    vec2 edge=abs(vec2(dFdx(float(id)),dFdy(float(id))))
             +abs(vec2(dFdx(p.z),dFdy(p.z)))*4.;
    ao+=dot(delta,1.-step(vec2(.5),edge))/3.;
    float strength=structural?1.:.80;
    return id<0?1.:1.-strength*indirect*clamp(ao,0.,.44);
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
    if(!structural){
        vec3 c=color.rgb;
        c+=c*(1.-c)*(lift*(1.-c)+.20*(2.*c-1.));
        vec3 glow=textureLod(meterTex,screen,.3).rgb*.128
                 +textureLod(meterTex,screen,1.8).rgb*.262
                 +textureLod(meterTex,screen,3.3).rgb*.275;
        color.rgb=c+(1.-c)*glow*(.85+lift);
    }
    color.a=1.;
}
