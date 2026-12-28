#version 330
// One instance per visible model quad. Corners and light channels keep Java order.
uniform sampler2D models;
uniform mat3 sunProjection;
uniform ivec3 origin;
uniform vec3 center;
in ivec4 cell;
out vec2 uv;
flat out ivec4 sprite;
flat out vec4 material;
in vec4 fluid;
#ifndef SHADOW
uniform mat3 view;
uniform vec3 eye;
uniform vec2 scale;
uniform float span, nearZ, farZ;
in vec3 light0, light1, light2, light3;
out vec3 p;
out vec4 field;
flat out vec3 normal;
flat out vec4 tint;
#endif

vec4 dataAt(int i){
    int stride=textureSize(models,0).x/9;
    return texelFetch(models,ivec2((cell.w%stride)*9+i,cell.w/stride),0);
}

void main(){
    int i=gl_VertexID;
    vec4 v=dataAt(i);
    vec3 pos=vec3(cell.xyz-origin)+v.xyz;
    uv=vec2(v.w,dataAt(4)[i]);
    sprite=ivec4(dataAt(8));
    material=dataAt(7);
    if(abs(material.z)>.5 && v.y>.5){
        pos.y+=fluid[i]-v.y;
        if(abs(dataAt(6).y)<.5) uv.y=(1.-fluid[i])*.5;
    }
#ifdef SHADOW
    gl_Position=vec4(sunProjection*(pos-center),1.);
#else
    p=pos;
    tint=dataAt(5);
    vec4 n=dataAt(6);
    normal=n.xyz;
    vec3 channels[4]=vec3[4](light0,light1,light2,light3);
    // Decode before interpolation. The last component mixes warm and cool light.
    vec3 c=channels[i];
    float lamp=round(c.y*255.);
    field=min(vec4(1.),vec4(c.x*255./240.,mod(lamp,64.)/60.,c.z*n.w,floor(lamp/64.)/3.));
    vec3 rel=view*(pos-eye);
    if(span>0.)
        gl_Position=vec4(rel.xy*scale,2.*rel.z/farZ-1.,1.);
    else
        gl_Position=vec4(rel.xy*scale,((farZ+nearZ)*rel.z-2.*nearZ*farZ)/(farZ-nearZ),rel.z);
#endif
}
