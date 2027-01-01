// Studio water. The unmodified opaque pass is sampled before any transparency.
// Both the surface and its reflection use the same world-space slope.
uniform sampler2D bedColor,bedDepth;
uniform bool shortMirror,quantizeUV;
// Match the reference sampler on the tested RTX hardware: 8 fractional
// texel bits and at least 21 normalized coordinate bits.
const uint UV_GRID=8192u*256u;

ivec2 bedPixel(ivec2 p){
    return ivec2(p.x,p.y%textureSize(bedDepth,0).y);
}

vec2 waterSlope(vec2 q,float cosine){
    float t=waveTime*.031;
    vec2 footprint=fwidth(q);
    float px=max(footprint.x,footprint.y);
    vec2 warped=q+vec2(.31*sin(dot(q,vec2(1.1,-.64))-.77*t),
                       .27*sin(dot(q,vec2(.54,1.2))+.55*t));
    vec2 tips=vec2(sin(dot(warped,vec2(5.3,-4.1))+1.47*t),
                   sin(dot(warped,vec2(3.33,6.03))-1.60*t));
    vec2 front=vec2(sin(dot(q,vec2(-7.43,3.16))+1.8*warped.y+.4*t),
                    sin(dot(q,vec2(2.69,8.2))-.7*warped.x+1.7*t));
    float low=sin(dot(q,vec2(.64,.83))+t);
    float crossWave=sin(dot(q,vec2(-1.17,.57))-.88*t);
    float a=sin(dot(q,vec2(.48,2.95))+.68*crossWave-1.1*t);
    float b=sin(dot(q,vec2(3.53,1.84))+.78*low+1.37*t);
    // Let fine ripples disappear before longer ones. At grazing angles also
    // damp the normal itself, including its contribution to Fresnel.
    float fade=mix(.63,1.,smoothstep(.038,.24,cosine))/(1.+.22*px*px);
    return .0065*fade*(vec2(.54,.70)*low+vec2(-.57,.28)*crossWave
        + (vec2(.13,.66)*a+vec2(.49,.27)*b)*(1.-smoothstep(.22,.82,px))
        + (.33*tips+.26*front)*(1.-smoothstep(.085,.38,px)));
}

float waterPath(float z,vec3 ray,float cosine){
    float bottom=viewDepth(z);
    float segment=(bottom-(view*(p-eye)).z)/max(.001,(view*ray).z);
    // Snell approximation with index 4/3. Keep some straight-ray distance
    // because the actual opaque sample can be a far wall instead of the floor.
    float inside=sqrt(.4375+.5625*cosine*cosine);
    return clamp(mix(segment*cosine/inside,segment,.18),0.,18.);
}

// Adjust only transmitted detail. Reject foreground taps and depth jumps.
// Limit the offset to 1.8 pixels at 720p.
vec3 refraction(vec2 slope,float d,float z,float alpha){
    vec2 offset=(view*vec3(slope.x,0.,slope.y)).xy*.27*min(1.,.42*d);
    offset*=min(1.,.0025/max(length(offset),.000001));
    vec2 pos=gl_FragCoord.xy/frame+vec2(frame.y/frame.x,1.)*offset;
    // A single filtered depth can hide a foreground texel at a pillar edge.
    // Validate all four contributors to the bilinear colour sample.
    ivec2 a=ivec2(clamp(pos*frame-.5,vec2(0.),frame-1.));
    ivec2 b=min(a+1,ivec2(frame)-1);
    // Preserve the original sampler on this driver. On llvmpipe an extra
    // rounding step changes the filter weights even with the same row data.
    vec2 tap=pos*frame;
    if(quantizeUV){
        float extent=max(frame.x,frame.y);
        uint grid=UV_GRID*(extent>16384.?4u:extent>8192.?2u:1u);
        uvec2 uvGrid=uvec2(clamp(pos,0.,1.)*float(grid));
        ivec2 rem=ivec2(uvGrid*uvec2(frame)-uvec2(a)*grid);
        tap=vec2(a)+floor(vec2(rem)*(256./float(grid))+.5)/256.;
    }
    // Rounding near a texel centre must not introduce an unchecked foreground tap.
    pos=clamp(tap,vec2(a)+.5,vec2(b)+.5)/vec2(textureSize(bedColor,0));
    a=bedPixel(a);
    b=bedPixel(b);
    vec4 depths=vec4(texelFetch(bedDepth,a,0).r,texelFetch(bedDepth,b,0).r,
                     texelFetch(bedDepth,ivec2(a.x,b.y),0).r,texelFetch(bedDepth,ivec2(b.x,a.y),0).r);
    if(any(lessThanEqual(depths,vec4(gl_FragDepth)))) return vec3(0.);
    vec4 gap=abs(depths-z);
    float remaining=1.-z;
    if(span==0.){
        // Keep the original relative jump test in reciprocal depth.
        float k=nearZ/(1.-nearZ/farZ);
        float inv=1./viewDepth(z);
        gap=k*abs(1./viewDepth(depths)-inv);
        remaining=k*(inv-1./farZ);
    }
    float worst=max(max(gap.x,gap.y),max(gap.z,gap.w));
    float safe=1.-smoothstep(.04,.19,worst/max(.000001,remaining));
    vec3 shift=textureLod(bedColor,pos,0.).rgb-texelFetch(bedColor,bedPixel(ivec2(gl_FragCoord.xy)),0).rgb;
    return shift*safe*((1.-alpha)/alpha);
}

vec3 waterBody(out vec3 albedo,out float alpha,out vec2 slope){
    vec3 ray=span>0.?transpose(view)[2]:normalize(p-eye);
    float cosine=clamp(-ray.y,0.,1.);
    float z=texelFetch(bedDepth,bedPixel(ivec2(gl_FragCoord.xy)),0).r;
    float d=waterPath(z,ray,cosine);
    slope=waterSlope(p.xz,cosine);
    // Keep a visible cool tint in one-block pools without changing deep water.
    // Apply it before ordinary Studio lighting, never as added radiance.
    float shallow=1.-smoothstep(.85,2.45,d);
    albedo=mix(vec3(.217,.379,.650),vec3(.067,.179,.310),1.-exp(-.21*d));
    albedo+=shallow*vec3(-.036,-.011,.062);
    albedo*=1.+7.*dot(slope,solar.xz)*smoothstep(-.04,.19,solar.y)*field.x*field.x;
    alpha=1.-.790*exp(-.119*(d+.78*shallow));
    return refraction(slope,d,z,alpha);
}

// Remap only at the lookup so all tap offsets remain in full-size UVs.
vec4 sampleMirror(vec2 uv) {
    if(shortMirror) uv.y=quantizeUV?floor(uv.y*float(UV_GRID))*(2./float(UV_GRID)):uv.y*2.;
    return textureLod(mirrorTex,uv,0.);
}

// Narrow filter on the existing half-size reflection. Stay inside the bank.
vec3 filteredWater(vec2 at,vec3 original){
    vec2 pixel=1./vec2(textureSize(mirrorTex,0));
    if(shortMirror) pixel.y*=.5;
    vec2 r=vec2(.36,.64)*pixel, s=vec2(-.64,.36)*pixel;
    vec4 sides=sampleMirror(at+r)+sampleMirror(at-r)
              +sampleMirror(at+s)+sampleMirror(at-s);
    return sides.a>3.999?mix(original,.25*sides.rgb,.68):original;
}
