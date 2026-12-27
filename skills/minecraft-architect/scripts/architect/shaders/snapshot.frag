#version 330
uniform sampler2D opaqueColor,opaqueDepth;
uniform int row;
layout(location=0) out vec4 color;
layout(location=1) out float z;
void main(){
    ivec2 p=ivec2(gl_FragCoord.xy)+ivec2(0,row);
    color=texelFetch(opaqueColor,p,0);
    z=texelFetch(opaqueDepth,p,0).r;
}
