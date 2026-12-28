// Native Java sprite layout shared by Studio's opaque, shadow and translucent passes.
// Nearest texel within a mip, linear between the original gamma-correct mip levels.
uniform sampler2D sprites;

vec4 texelAt(ivec4 tile,vec2 uv,int mip){
    ivec2 size=tile.xy>>mip;
    ivec2 ij=clamp(ivec2(uv*size),ivec2(0),size-1);
    int at=tile.w+4*(tile.x*tile.y-size.x*size.y)/3+ij.y*size.x+ij.x;
    return texelFetch(sprites,ivec2(at&1023,at>>10),0);
}

// Evaluate derivatives before clipping or branching on the world boundary.
float footprint(ivec4 tile,vec2 unwrapped){
    vec2 dx=dFdx(unwrapped)*vec2(tile.xy),dy=dFdy(unwrapped)*vec2(tile.xy);
    return max(dot(dx,dx),dot(dy,dy));
}

vec4 sampleTile(ivec4 tile,vec2 uv,float area){
    if(area<=1. || tile.z==0) return texelAt(tile,uv,0);
    float lod=min(.5*log2(area),float(tile.z));
    int mip=int(lod);
    vec4 a=texelAt(tile,uv,mip);
    if(mip==tile.z) return a;
    return mix(a,texelAt(tile,uv,mip+1),fract(lod));
}
