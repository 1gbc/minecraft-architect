#version 330
#ifdef GL_ARB_conservative_depth
#extension GL_ARB_conservative_depth : enable
layout(depth_greater) out float gl_FragDepth;
#endif
#include "sprites.glsl"
#include "lighting.glsl"
in vec2 uv;
flat in ivec4 sprite;
in vec3 p;
in vec4 field;
flat in vec3 normal;
flat in vec4 tint;
flat in vec4 material;
uniform vec4 clipPlane,waterPlane,glassPlane;
uniform sampler2D mirrorTex;
uniform vec3 eye;
uniform vec2 frame,scale;
uniform mat3 view;
uniform float waveTime,glassCoverage;
layout(location=0,index=0) out vec4 color;
layout(location=0,index=1) out vec4 opacity;

#include "depth.glsl"
#include "water.glsl"

void reflection(inout vec3 rgb,inout float alpha,vec2 slope,inout vec3 excess){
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
    // The half-float mirror is neutral. Test the solar highlight before exposure.
    f=mix(f,.77,smoothstep(1.35,2.8,env.g));
    // Ease in the reflection at the 9% coverage threshold.
    if(!water) f*=smoothstep(.085,.135,glassCoverage);
    float transmit=alpha*(1.-f);
    alpha=transmit+f;
    // Keep the neutral highlight roll-off, then expose the reflection once.
    vec3 reflectionColor=gain*shoulder(env.rgb);
    if(alpha>0.) rgb=(reflectionColor*f+rgb*transmit)/alpha;
    // RGBA8 clamps the source before blending. Carry only the lost reflected
    // light in the second source's RGB, leaving transmission on its alpha.
    excess=max(vec3(0.),min((rgb-1.)*alpha,(reflectionColor-1.)*f));
}

void main(){
    // Keep the conservative bound outside the projection branch. This also
    // lets drivers recognise early depth rejection without the extension.
    gl_FragDepth=max(gl_FragCoord.z,cameraDepth());
    float area=footprint(sprite,uv);
    bool mirrored=dot(clipPlane.xyz,clipPlane.xyz)>.5;
    // Retain a sliver at the seam so rounded edge samples cannot see through a sill.
    if(mirrored && dot(clipPlane,vec4(p,1.))<-.002) discard;
    float lamp=material.x;
    bool blend=material.y>1.5 || material.w<.5;
    bool cut=material.y==1.;
    bool pool=!mirrored && !structural && material.z>.5 && normal.y>.999;
    vec4 layer=pool?vec4(1.):cut?texelAt(sprite,uv,0):sampleTile(sprite,uv,area);
    if(layer.a<(cut?.1:.5) && !blend) discard;
    if(material.w<.5 && material.y<1.5) layer.a=step(cut?.1:.5,layer.a);
    vec3 base=layer.rgb*tint.rgb;
    vec2 slope=vec2(0.);
    vec3 distortion=vec3(0.);
    if(pool) distortion=waterBody(base,layer.a,slope);
    float contact;
    vec3 rgb=base*lighting(p,normal,field,contact);
    rgb=surfaceColor(rgb,field.x,span>0.?0.:length(eye-p),mirrored);
    if(lamp>0. && !structural){
        // Keep the intrinsic texture contrast, including trim on luminous blocks.
        float face=.925+.032*normal.y;
        vec3 emitter=pow(base,vec3(1.09))*face;
        rgb=mix(rgb,mirrored?emitter:gain*emitter,clamp(lamp*1.4,0.,1.));
    }
    rgb+=distortion;
    vec3 excess=vec3(0.);
    vec4 plane=material.z>.5?waterPlane:glassPlane;
    if(blend && (material.z>.5 || material.w!=1.) &&
       dot(plane.xyz,normal)>.999 && abs(dot(plane,vec4(p,1.)))<.009)
        reflection(rgb,layer.a,slope,excess);
    if(blend && layer.a==0.) discard;
    // Three bits of face ID and five of indirect weight in the existing RGBA8 target.
    float code=(tint.a*256.+round(31.*contact))/255.;
    if(lamp>0. && !structural) code=(224.+round(31.*lamp))/255.;
    // MAX replaces a face with 224 (no contact), but preserves a brighter lamp.
    // Opacity controls RGB independently, without another render target.
    if(blend) code=max(code,224./255.);
    if(mirrored) code=0.;
    color=vec4(mirrored?rgb:min(rgb,vec3(1.)),code);
    opacity=vec4(layer.a);
    opacity.rgb+=excess;
}
