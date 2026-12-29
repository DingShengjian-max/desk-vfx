#version 430
#include
uniform sampler2D imageTex;
in vec3 wn;
in vec3 wp;
in vec3 attr;
out vec4 col;
void main(){
    if(wp.z<.3)discard;
    float s=attr.x;
    float f=attr.y;
    float age=attr.z;
    vec2 uv=gl_FragCoord.xy/resolution;
    vec2 tex=vec2(s*2.,f*.296-age*.137);
    vec4 nn=noise4(tex);
    vec4 grain=noise4(tex*3.2);
    float lumps=nn.b*.55+nn.g*.35+.22*grain.r;
    float dens=ss(.23,.63,lumps-.26*f*f-.23*age);
    float edge=ss(.945,1.,f);
    float opac=ss(.14,.52,dens)*ss(1.,.81,f)+edge*.22;
    if(opac<.012)discard;
    vec3 N=normalize(wn+(nn.rgb-.5)*.89+(grain.rgb-.5)*.51);
    vec3 O=normalize(eye-wp);
    vec3 reflectance=reflect(-O,N);
    float sky=ss(-.7,1.,reflectance.z);
    vec3 under=texture(imageTex,uv+N.xy*.024).rgb;
    float face=abs(dot(O,N));
    vec3 c=mix(vec3(.05,.24,.33),vec3(.70,.91,.98),sky);
    c=mix(c,under,.44*face);
    float foam=ss(.50,.84,nn.g+.29*grain.g);
    c=mix(c,vec3(.89,.97,1.),foam*.82+edge*.34);
    c+=ss(.8,1.,dot(normalize(key),reflectance))*.63;
    c+=ss(.37,.0,face)*.31;
    col=vec4(c,opac*(.44+.37*foam)*pulse(0.,.1,.70,.95,age));
}
