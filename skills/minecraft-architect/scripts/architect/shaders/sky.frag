#version 330
#include "sprites.glsl"
#include "lighting.glsl"
uniform vec3 eye;
uniform mat3 view;
uniform vec2 scale;
uniform float span;
uniform bool mirrored;
uniform ivec4 ground;
uniform vec3 surface,groundTint;
in vec2 screen;
out vec4 color;
// Stable points in sky directions, with a footprint in screen pixels to avoid glitter.
float stars(vec3 d){
    vec2 p=d.xz*(122./(1.+max(0.,d.y)));
    vec2 cell=floor(p);
    uvec2 n=uvec2(ivec2(cell));
    uint h=n.x*1597334677u+n.y*3812015801u;
    h=(h^(h>>16))*2246822519u;
    h=h^(h>>13);
    vec2 center=vec2(h&255u,(h>>8)&255u)*(.72/255.)+.14;
    float size=clamp(length(fwidth(p))*.43,.075,.39);
    float star=1.-smoothstep(.015,size,length(fract(p)-center));
    return star*step(.953,float(h>>16)/65535.)*(.18+.65*center.y)*smoothstep(.02,.31,d.y);
}

void main(){
    vec3 start=eye;
    vec3 offset=transpose(view)*vec3((screen*2.-1.)/scale,0.);
    if(span>0.) start+=offset;
    vec3 d=normalize(transpose(view)*vec3(0.,0.,1.)+(span>0.?vec3(0.):offset));
    float k=1.-exp(-3.2*max(d.y,0.));
    vec3 sky=mix(vec3(.76,.79,.82),vec3(.50,.56,.62),k);
    if(!structural){
        float day=daylight(), warm=amber();
        vec3 zenith=mix(vec3(.021,.036,.097),vec3(.125,.356,.755),day);
        zenith=mix(zenith,vec3(.11,.206,.468),warm);
        float facing=max(0.,dot(d,solar)), moon=max(0.,dot(d,-solar));
        vec3 rim=horizon();
        rim*=1.-warm*.16*(1.-facing);
        sky=mix(rim,zenith,k);
        vec3 glare=mix(vec3(.25,.195,.076),vec3(.62,.276,.101),warm);
        float disk=smoothstep(-.09,.055,solar.y);
        sky+=glare*disk*(pow(facing,8.)+.57*pow(facing,124.));
        float night=smoothstep(.0,.29,-solar.y);
        sky+=vec3(.11,.18,.28)*night*pow(moon,18.);
        if(span==0. && night>0.) sky+=stars(d)*night*vec3(.847,.912,1.);
        // Camera-independent square sun and moon. Preserve the HDR signal for water.
        vec3 side=length(solar.xz)>.0001?normalize(vec3(-solar.z,0.,solar.x)):vec3(1.,0.,0.);
        vec2 coord=abs(vec2(dot(d,side),dot(d,cross(side,solar))));
        float radius=max(coord.x,coord.y);
        if(span==0. && facing>.99 && radius<.042)
            sky=mix(sky,vec3(3.4,2.88-.75*warm,1.34-.61*warm),disk);
        if(span==0. && moon>.99 && radius<.033)
            sky=mix(sky,vec3(.77,.86,1.),night);
    }
    if(!mirrored) sky*=gain;
    if(ground.x>0){
        float t=(surface.y-start.y)/min(d.y,-.00001);
        vec2 p=start.xz+d.xz*t;
        float area=footprint(ground,p);
        bool outside=any(lessThan(p,vec2(0.))) || any(greaterThanEqual(p,surface.xz));
        if(d.y<-.00001 && t>0. && outside){
            vec3 stone=sampleTile(ground,fract(p),area).rgb*groundTint;
            float contact;
            vec3 light=lighting(vec3(p.x,surface.y,p.y),vec3(0.,1.,0.),vec4(1.,0.,1.,0.),contact);
            float beyond=length(p-clamp(p,vec2(0.),surface.xz));
            vec3 groundColor=surfaceColor(stone*light,1.,span>0.?0.:t,mirrored);
            // Meet the sky only at the horizon. A fixed distance from the edge
            // makes a long structure float above a second strip of sky.
            float fade=(1.-smoothstep(0.,.17,-d.y))*smoothstep(0.,.42,beyond/t);
            sky=mix(groundColor,sky,span>0.?0.:fade);
        }
    }
    color=vec4(sky,0.);
}
