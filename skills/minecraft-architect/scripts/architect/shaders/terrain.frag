#version 330
#include "sprites.glsl"
#include "lighting.glsl"
in vec2 uv;
flat in ivec4 sprite;
in vec3 p, field;
flat in vec3 normal;
flat in vec4 tint;
flat in vec4 material;
uniform vec4 clipPlane,waterPlane,glassPlane;
uniform sampler2D mirrorTex;
uniform vec3 eye;
uniform vec2 frame,scale;
uniform mat3 view;
uniform float span,waveTime;
out vec4 color;

#include "water.glsl"

void reflection(inout vec3 rgb,inout float alpha,vec2 slope){
    vec3 ray=span>0.?transpose(view)[2]:normalize(p-eye);
    float cosine=clamp(-dot(ray,normal),0.,1.);
    bool water=material.z>.5;
    vec2 uvMirror=(gl_FragCoord.xy/frame-.5)*.96+.5;
    vec2 rest=uvMirror;
    if(water){
        vec3 wave=normalize(vec3(slope.x,1.,slope.y));
        vec3 r=view*(reflect(ray,wave)*vec3(1.,-1.,1.));
        vec2 delta=span>0.?r.xy*.5:(.5+.48*scale*r.xy/max(.01,r.z)-rest);
        uvMirror+=.009*tanh(delta/.009)*smoothstep(.01,.09,cosine);
        cosine=clamp(-dot(ray,wave),0.,1.);
    }
    float f=water?mix(.026,.92,pow(1.-cosine,2.76)):.067+.47*pow(1.-cosine,3.);
    uvMirror.y=.5*(uvMirror.y+(water?0.:1.));
    vec4 env=sampleMirror(uvMirror);
    if(water){
        if(env.a<.999) env=sampleMirror(rest*vec2(1.,.5));
        else env.rgb=filteredWater(uvMirror,env.rgb);
    }
    if(env.a<.999) return;
    // Only the visible sun disk in the reflected sky has radiance above this threshold.
    f=mix(f,.77,smoothstep(1.35,2.8,env.g));
    float transmit=alpha*(1.-f);
    alpha=transmit+f;
    rgb=(min(env.rgb,vec3(1.))*f+rgb*transmit)/alpha;
}

void main(){
    bool mirrored=dot(clipPlane.xyz,clipPlane.xyz)>.5;
    // Retain a sliver at the seam so rounded edge samples cannot see through a sill.
    if(mirrored && dot(clipPlane,vec4(p,1.))<-.002) discard;
    float lamp=material.x;
    bool blend=material.y>1.5 || material.w<.5;
    bool cut=material.y==1.;
    bool pool=!mirrored && !structural && material.z>.5 && normal.y>.999;
    vec4 layer=pool?vec4(1.):cut?texelAt(sprite,uv,0):sampleTile(sprite,uv,uv);
    if(layer.a<(cut?.1:.5) && !blend) discard;
    if(material.w<.5 && material.y<1.5) layer.a=step(cut?.1:.5,layer.a);
    vec3 base=layer.rgb*tint.rgb;
    vec2 slope=vec2(0.);
    vec3 distortion=vec3(0.);
    if(pool) distortion=waterBody(base,layer.a,slope);
    vec3 rgb=base*lighting(p,normal,field);
    rgb=surfaceColor(rgb,field.x,span>0.?0.:length(eye-p));
    if(lamp>0. && !structural){
        // Keep the intrinsic texture contrast, including trim on luminous blocks.
        float face=.941+.046*normal.y;
        rgb=mix(rgb,pow(base,vec3(1.065))*face,clamp(lamp*1.4,0.,1.));
    }
    rgb+=distortion;
    vec4 plane=material.z>.5?waterPlane:glassPlane;
    if(blend && (material.z>.5 || material.w!=1.) &&
       dot(plane.xyz,normal)>.999 && abs(dot(plane,vec4(p,1.)))<.009)
        reflection(rgb,layer.a,slope);
    if(blend && layer.a==0.) discard;
    // The opaque target's spare channel holds the normal index for contact shading.
    float axis=mirrored || (lamp>0. && !structural) ? 0. : tint.a;
    color=vec4(min(rgb,vec3(1.)),blend?layer.a:axis);
}
