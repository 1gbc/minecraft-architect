#version 330
#include "sprites.glsl"
#include "lighting.glsl"
uniform vec3 eye;
uniform mat3 view;
uniform vec2 scale;
uniform float span;
uniform ivec4 ground;
uniform vec3 surface,groundTint;
in vec2 screen;
out vec4 color;
void main(){
    vec3 start=eye;
    vec3 offset=transpose(view)*vec3((screen*2.-1.)/scale,0.);
    if(span>0.) start+=offset;
    vec3 d=normalize(transpose(view)*vec3(0.,0.,1.)+(span>0.?vec3(0.):offset));
    float k=1.-exp(-3.2*max(d.y,0.));
    float facing=max(dot(d,sun),0.);
    vec3 horizon=mix(vec3(.87,.925,.98),vec3(.91,.585,.435),dusk);
    vec3 zenith=mix(vec3(.225,.50,.855),vec3(.087,.16,.365),dusk);
    vec3 sky=mix(horizon,zenith,k);
    sky+=mix(vec3(.24,.185,.10),vec3(.75,.31,.105),dusk)*pow(facing,7.);
    sky+=vec3(.36,.30,.19)*pow(facing,130.);
    vec3 right=normalize(cross(sun,vec3(0.,1.,0.)));
    vec2 disk=abs(vec2(dot(d,right),dot(d,cross(right,sun))));
    if(facing>.99 && max(disk.x,disk.y)<.048) sky=vec3(3.4,2.85,.87);
    if(structural) sky=mix(vec3(.76,.79,.82),vec3(.50,.56,.62),k);
    if(ground.x>0 && d.y<-.00001){
        float t=(surface.y-start.y)/d.y;
        vec2 p=start.xz+d.xz*t;
        if(t>0. && (any(lessThan(p,vec2(0.))) || any(greaterThanEqual(p,surface.xz)))){
            vec3 stone=sampleTile(ground,fract(p),p).rgb*groundTint;
            vec3 light=lighting(vec3(p.x,surface.y,p.y),vec3(0.,1.,0.),vec3(1.,0.,1.));
            float beyond=length(p-clamp(p,vec2(0.),surface.xz));
            vec3 groundColor=surfaceColor(stone*light,1.,span>0.?0.:t);
            sky=mix(groundColor,sky,smoothstep(35.,385.,beyond));
        }
    }
    color=vec4(sky,0.);
}
