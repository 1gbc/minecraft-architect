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
    else{
        // All 1.21.1 quads span less than two blocks, including displaced fluids.
        // This gives a constant clip slope on triangles crossing nearZ.
        // At a visible point Z the interpolated bound is at most
        // (1-nearZ/Z)*sqrt(Z/(farZ-nearZ)), below the exact fragment value.
        // Tighten the bound for early rejection of nearby layers. If any
        // corner has d > 3, all have d > 1. Weighting by d, subtracting
        // 1/d covers the variance of Z (at most 1 for a span below two).
        float d=rel.z-nearZ;
        float margin=d>3.?1./d:2.;
        float slope=sqrt(max(nearZ,rel.z-margin)/(farZ-nearZ));
        gl_Position=vec4(rel.xy*scale,2.*d*slope-rel.z,rel.z);
    }
#endif
}
