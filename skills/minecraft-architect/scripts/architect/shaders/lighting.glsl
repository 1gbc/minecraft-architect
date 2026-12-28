uniform sampler2DShadow shadowMap;
uniform sampler2D blockerMap;
uniform mat3 sunProjection;
uniform vec3 center, sun;
uniform float texelWidth, dusk, sunDepth;
uniform bool structural;

float separation(vec3 q){
    return max(0.,q.z-textureLod(blockerMap,q.xy,0.).r)*sunDepth;
}

// The depth target fits the entire supplied volume. A physical light well can
// transmit direct sun even when its bottom receives zero lateral skylight.
float sunlight(vec3 p,vec3 normal){
    float cosine=dot(sun,normal);
    if(cosine<=.002) return 0.;
    float bias=min(.23,texelWidth*sqrt(max(0.,1.-cosine*cosine))*1.50+.003);
    vec3 projected=sunProjection*(p+normal*bias-center)*.5+.5;
    // The optional flat world outside the Build can also receive its shadow.
    if(any(lessThan(projected.xy,vec2(0.))) || any(greaterThan(projected.xy,vec2(1.)))) return cosine;
    projected.z=min(projected.z,.999999);
    // Estimate penumbra width from the existing shadow depth. Offset on the
    // receiving plane and limit the radius so a one-block opening survives.
    vec3 side=abs(normal.y)<.99 ? normalize(cross(normal,vec3(0.,1.,0.))) : vec3(1.,0.,0.);
    vec3 u=.5*(sunProjection*side), v=.5*(sunProjection*cross(normal,side));
    float gap=max(max(separation(projected+.19*u),separation(projected-.19*u)),
                  max(separation(projected+.19*v),separation(projected-.19*v)));
    float radius=max(.88*texelWidth,min(.32,gap*mix(.013,.020,dusk)));
    float angle=6.283185*fract(dot(floor(gl_FragCoord.xy),vec2(.754877666,.569840296)));
    vec2 d=vec2(cos(angle),sin(angle));
    float lit=0.;
    for(int i=0;i<8;i++){
        d=mat2(-.7374,.6755,-.6755,-.7374)*d;
        vec3 tap=projected+(u*d.x+v*d.y)*radius*sqrt((float(i)+.5)/8.);
        lit+=textureLod(shadowMap,tap,0.);
    }
    return lit*(cosine/8.);
}

vec3 lighting(vec3 p,vec3 normal,vec3 field){
    float sky=field.x, block=field.y;
    float occlusion=clamp(field.z,.15,1.);
    float up=normal.y;
    if(structural){
        // Fixed studio rig, independent of camera, openings, lamps and time.
        float key=max(0.,dot(normal,vec3(-.57,.72,.39)));
        float fill=.675+.13*up+.08*abs(normal.z)+.065*max(0.,normal.x);
        return vec3((fill+.255*key)*pow(occlusion,1.18));
    }
    // Clear sky, a restrained dark floor and the path-attenuated block field.
    // Retain face orientation even at level zero without simulating a second source.
    float hemisphere=.74+.24*up+.055*abs(normal.z);
    vec3 diffuse=mix(vec3(.335,.455,.655),vec3(.115,.165,.32),dusk)
                 *hemisphere*pow(sky,2.04);
    vec3 direct=mix(vec3(1.34,1.07,.68),vec3(1.24,.55,.21),dusk)
                *sunlight(p,normal);
    vec3 artificial=vec3(1.09,.935,.745)*(.64*block*block+.53*pow(block,6.));
    vec3 dark=vec3(.91,.99,1.20)*(.031+.013*up+.005*abs(normal.z));
    vec3 energy=dark+diffuse+artificial+direct;
    return sqrt(energy)*occlusion;
}

vec3 surfaceColor(vec3 rgb,float sky,float distance){
    if(structural) return rgb;
    // Roll off only near white. A slight aerial perspective requires real sky light.
    vec3 high=max(vec3(0.),rgb-.87);
    rgb=min(rgb,vec3(.87))+.127*(1.-exp(-high/.127));
    float mist=min(.23,.00042*max(0.,distance-35.))*sky*sky;
    return mix(rgb,mix(vec3(.78,.86,.96),vec3(.83,.57,.48),dusk),mist);
}
