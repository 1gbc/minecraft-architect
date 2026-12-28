#version 330
#include "sprites.glsl"
in vec2 uv;
flat in ivec4 sprite;
flat in vec4 material;
void main(){
    // Ordinary glazing transmits sunlight. Tinted glass blocks it even at partial alpha.
    if(material.w<.5) discard;
    if(material.w<1.5 && texelAt(sprite,uv,0).a<.5) discard;
}
