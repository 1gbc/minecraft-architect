// One depth encoding for visibility, reflections, and screen-space effects.
uniform float span,nearZ,farZ;

float cameraDepth(){
    if(span>0.) return gl_FragCoord.z;
    // Recover perspective Z per fragment, including on clipped triangles.
    // A square root keeps fine steps near the eye and sub-block steps for kilometres.
    float z=(1./gl_FragCoord.w-nearZ)/(farZ-nearZ);
    return sqrt(max(0.,z));
}

vec4 viewDepth(vec4 z){
    return span>0.?z*farZ:nearZ+z*z*(farZ-nearZ);
}

float viewDepth(float z){
    return viewDepth(vec4(z)).x;
}
