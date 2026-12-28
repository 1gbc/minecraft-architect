uniform sampler2DShadow shadowMap;
uniform sampler2D blockerMap;
uniform mat3 sunProjection;
uniform vec3 center, solar;
uniform vec2 clockPhase, shadowScale;
uniform float sunDepth, gain;
uniform bool structural;

// The signed elevation chooses which body can illuminate the scene. The clock
// controls its palette, so a photographer can move a warm evening key higher.
float daylight(){ return smoothstep(-.18,.45,solar.y); }
float amber(){
    return smoothstep(-.20,.025,solar.y)*(1.-smoothstep(.05,.57,mix(solar.y,clockPhase.x,.56)));
}
vec3 horizon(){
    vec3 base=mix(vec3(.112,.172,.305),vec3(.874,.927,.987),daylight());
    return mix(base,vec3(1.,.704+.052*clockPhase.y,.502),amber());
}

#include "contacts.glsl"

float separation(vec3 q){
    return max(0.,q.z-textureLod(blockerMap,q.xy,0.).r)*sunDepth;
}

// The depth target fits the entire supplied volume. A physical light well can
// transmit direct sun even when its bottom receives zero lateral skylight.
float sunlight(vec3 p,vec3 normal){
    vec3 sun=solar.y<0.?-solar:solar;
    float cosine=dot(sun,normal);
    if(cosine<=.002) return 0.;
    // Project one texel of each shadow axis onto the receiver normal.
    vec2 pitch=1./(shadowScale*vec2(textureSize(shadowMap,0)));
    vec2 tilt=(sunProjection*normal).xy*.5/shadowScale;
    float bias=min(.21,dot(abs(tilt),pitch)+.001);
    // Keep the filter on the original light ray, even at contact.
    float advance=min(.8,bias/cosine);
    vec3 offset=normal*bias+(sun-normal*cosine)*advance;
    vec3 projected=sunProjection*(p+offset-center)*.5+.5;
    // The optional flat world outside the Build can also receive its shadow.
    if(any(lessThan(projected.xy,vec2(0.))) || any(greaterThan(projected.xy,vec2(1.)))) return cosine;
    projected.z=min(projected.z,.999999);
    // A disk normal to the light projects to an ellipse on a grazing surface.
    // Retain the tighter limit for narrow openings under high sun.
    float radius=mix(clamp(.25/cosine,1.,2.75),.58,smoothstep(.32,.80,sun.y));
    float floorRadius=.86*max(pitch.x,pitch.y)*cosine;
    // Probe opposite points of each filter diameter. A single fixed search
    // radius can leave a hard step inside a wide penumbra. Prefer each
    // endpoint, falling back to the centre or the first pair that hit.
    float middle=separation(projected);
    float spread=mix(.024,.033,amber());
    float angle=6.283185*fract(52.982*fract(dot(gl_FragCoord.xy,vec2(.06711,.00584))));
    float ring=.06+.88*fract(dot(gl_FragCoord.xy,vec2(.754877666,.569840296)));
    vec2 d=vec2(cos(angle),sin(angle));
    float lit=0.;
    for(int i=0;i<4;i++){
        d=mat2(-.7374,.6755,-.6755,-.7374)*d;
        vec2 disk=d*sqrt((float(i)+ring)/4.);
        float slope=dot(tilt,disk)/cosine;
        vec3 dir=vec3(disk*shadowScale,slope/sunDepth);
        vec2 gap=vec2(separation(projected+dir*radius),separation(projected-dir*radius));
        // Remove the depth change of the plane itself from each blocker distance.
        gap=max(vec2(0.),gap-step(vec2(.0001),gap)*vec2(1.,-1.)*slope*radius);
        if(middle<=0.) middle=max(gap.x,gap.y);
        gap=mix(vec2(middle),gap,greaterThan(gap,vec2(0.)));
        vec2 r=max(vec2(floorRadius),min(vec2(radius),gap*spread));
        // Opposite directions contribute in proportion to their incidence.
        float weight=clamp(spread*slope,-.8,.8);
        lit+=(1.+weight)*textureLod(shadowMap,projected+dir*r.x,0.);
        lit+=(1.-weight)*textureLod(shadowMap,projected-dir*r.y,0.);
    }
    // Bound the main filter at contact without multiplying two shadows.
    float clearance=lit>0.?contactLight(p,normal,sun,d,spread):1.;
    return min(8.*clearance,lit)*(cosine/8.);
}

vec3 lighting(vec3 p,vec3 normal,vec4 field,out float contact){
    contact=1.;
    float sky=field.x, block=field.y;
    float occlusion=clamp(field.z,.15,1.);
    float up=normal.y;
    if(structural){
        // Fixed studio rig, independent of camera, openings, lamps and time.
        float key=max(0.,dot(normal,vec3(-.57,.72,.39)));
        float fill=.675+.13*up+.08*abs(normal.z)+.065*max(0.,normal.x);
        return vec3((fill+.255*key)*pow(occlusion,1.18));
    }
    // These two path levels describe openings and lamps, not display colours.
    // Ambient visibility acts on irradiance, not on direct light or emissive texels.
    float day=daylight(), warm=amber();
    float access=sky*(.59+.41*sky);
    float hemi=.5+.5*up;
    vec3 blue=mix(vec3(.037,.066,.155),vec3(.302,.45,.71),day);
    blue=mix(blue,vec3(.175,.236,.446),warm);
    vec3 bounce=mix(vec3(.013,.023,.050),vec3(.226,.228,.267),day);
    bounce+=warm*vec3(.068,.024,.006);
    float relief=1.+.25*up-.115*normal.x+.135*normal.z;
    float fill=.025+.65*day*smoothstep(0.,.27,sky);
    vec3 base=vec3(.062,.077,.103)*relief*fill;
    vec3 ambient=base+access*(hemi*blue+(1.-hemi)*bounce);
    ambient+=sky*(1.-hemi)*blue*.38;
    ambient*=mix(.29,1.,occlusion*(.49+.51*occlusion));

    vec3 key=mix(vec3(1.58,1.275,.92),vec3(1.53,.585,.191),warm);
    key*=smoothstep(.0,.18,solar.y);
    key+=vec3(.105,.168,.295)*smoothstep(0.,.37,-solar.y);
    vec3 direct=key*sunlight(p,normal);
    float power=block*block;
    vec3 bulb=mix(vec3(1.29,.877,.54),vec3(.565,1.04,1.295),field.w);
    // Roll off only the strongest nearby spill. Keep dim paths intact.
    float flux=power*(.37+1.23*power*power);
    float high=max(0.,flux-.30);
    vec3 artificial=bulb*(min(flux,.30)+high/(1.+2.*high));
    artificial*=mix(.68,1.,occlusion)*(1.-.56*day*access);
    vec3 energy=ambient+direct+artificial;
    contact=(ambient.g+.35*artificial.g)/max(.0001,energy.g);
    return sqrt(energy);
}

vec3 shoulder(vec3 rgb){
    // Compress the shoulder without turning pale wood and stone into flat white.
    vec3 high=max(vec3(0.),rgb-.667);
    return min(rgb,vec3(.667))+.333*(1.-exp(-high/.333));
}

vec3 surfaceColor(vec3 rgb,float sky,float distance,bool mirrored){
    if(structural) return rgb;
    float mist=min(.24,.00030*max(0.,distance-46.))*sky*sky;
    if(mirrored) return mix(rgb,horizon(),mist);
    // Light is square-root encoded. Gain is 2^(EV/2).
    return mix(shoulder(gain*rgb),gain*horizon(),mist);
}
