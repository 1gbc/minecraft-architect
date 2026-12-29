#version 330
// One small pyramid for single-frame metering and the glow around bright emitters.
uniform sampler2D imageTex,zTex;
uniform sampler2DShadow shadowMap;
uniform mat3 view,sunProjection;
uniform vec3 eye,center,solar;
uniform vec2 scale;
uniform float nearZ,farZ,span,gain;
uniform vec2 frame,grid;
in vec2 screen;
out vec4 meter;

// Integrate sunlit air only across the part of the ray inside the building bounds.
vec3 scattering(){
    if(span>0. || solar.y<=0.) return vec3(0.);
    vec3 v=transpose(view)*vec3((screen*2.-1.)/scale,1.);
    vec3 d=normalize(v);
    vec3 inv=1./mix(d,vec3(1e-7),lessThan(abs(d),vec3(1e-7)));
    vec3 a=-eye*inv,b=(2.*center-eye)*inv;
    vec3 entry=min(a,b),leave=max(a,b);
    float begin=max(0.,max(entry.x,max(entry.y,entry.z)));
    float z=texelFetch(zTex,ivec2(screen*frame),0).r;
    float end=length(v)*nearZ/(1.-z+z*(nearZ/farZ));
    float dist=min(180.,min(end,min(leave.x,min(leave.y,leave.z)))-begin);
    if(dist<=0.) return vec3(0.);
    vec3 p=(sunProjection*(eye+begin*d-center))*.5+.5;
    vec3 stepUV=(sunProjection*d)*(.5*dist/24.);
    float jitter=fract(52.982*fract(dot(gl_FragCoord.xy,vec2(.06711,.00584))));
    float lit=0.;
    for(int i=0;i<24;i++) lit+=textureLod(shadowMap,p+(float(i)+jitter)*stepUV,0.);
    lit/=24.;
    float strength=(1.-exp(-.011*dist*lit))*(1.-lit)*smoothstep(0.,.14,solar.y);
    vec3 tint=mix(vec3(1.,.52,.26),vec3(1.,.92,.79),smoothstep(.08,.65,solar.y));
    return tint*strength*(.61+.9*pow(max(dot(d,solar),0.),5.));
}

void main(){
    vec4 sum=vec4(0.);
    for(int y=0;y<4;y++)for(int x=0;x<4;x++){
        vec2 uv=screen+(vec2(x,y)-1.5)*(.25/grid);
        vec4 s=texelFetch(imageTex,ivec2(uv*frame),0);
        float light=dot(s.rgb,vec3(.2126,.7152,.0722));
        float lamp=max(0.,(s.a*255.-224.)/31.);
        float hot=max(.155*smoothstep(.74,.99,light),.7*lamp*light*light);
        sum+=vec4(s.rgb*hot,light);
    }
    meter=sum*(1./16.);
    meter.rgb+=gain*scattering();
}
