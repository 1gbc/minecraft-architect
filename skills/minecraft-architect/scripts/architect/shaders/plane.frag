#version 330
// Coarse coverage of the nearest water surface or vertical glazing, after opaque depth.
#include "depth.glsl"
uniform sampler2D opaqueDepth;
uniform vec2 grid,frame;
uniform vec4 maskPlane;
in vec3 p;
flat in vec3 normal;
flat in vec4 material,tint;
out vec4 coverage;

void main(){
    gl_FragDepth=max(gl_FragCoord.z,cameraDepth());
    if(maskPlane.y<-.5){
        if(material.z<.5 || normal.y<=.999) discard;
        coverage=vec4(0.);
        return;
    }
    // Ice, slime and honey may share the wall plane but are not glazing.
    if(material.z<.5 && material.w==1.) discard;
    if(dot(maskPlane.xyz,maskPlane.xyz)>.5){
        if((maskPlane.y>.5)!=(material.z>.5)) discard;
        if(dot(maskPlane.xyz,normal)<.999 || abs(dot(maskPlane,vec4(p,1.)))>.009) discard;
        coverage=vec4(0.,0.,0.,1.);
        return;
    }
    if(gl_FragDepth>=texelFetch(opaqueDepth,ivec2(gl_FragCoord.xy/grid*frame),0).r) discard;
    int face=int(round(tint.a*8.));
    float h=p[(face-1)/2];
    if(material.z>.5){
        if(face!=3 || abs(fract(h)-.888)>.008) discard;
        h=floor(h);
    }else if(face==3 || face==4) discard;
    coverage=vec4(round(h*16.)*8.+float(face),0.,0.,0.);
}
