#version 430
uniform sampler2D lit;
uniform vec2 res;
uniform float t,night;
out vec4 Out;
vec3 blur(vec2 uv,float l){
    vec2 dx=exp2(l)*.537/res;
    vec3 v=textureLod(lit,uv+dx,l).rgb+textureLod(lit,uv-dx,l).rgb;
    dx.x=-dx.x;
    v+=textureLod(lit,uv+dx,l).rgb+textureLod(lit,uv-dx,l).rgb;
    return max(vec3(0.),v*.25-mix(.535,.112,night));
}
void main(){
    vec2 uv=gl_FragCoord.xy/res;
    float up=log2(max(res.x,res.y)/1280.);
    vec3 c=textureLod(lit,uv,0.).rgb;
    vec3 bright=.182*blur(uv,1.54+up)+.25*blur(uv,3.35+up)+.225*blur(uv,5.1+up)+.29*blur(uv,7.1+up);
    c+=bright*(.279+night*.95);
    vec2 p=uv-.5;
    c*=1.018-dot(p,p)*(.51+.69*night);
    c=mix(c,c*vec3(.94,.972,1.055),night);
    c=max(c,vec3(0.));
    vec3 over=max(vec3(0.),c-.53);
    c=min(c,vec3(.53))+over/(1.+over/.497);
    float grain=fract(52.982*fract(dot(gl_FragCoord.xy+t*8.,vec2(.06711056,.00583715))));
    c=sqrt(c)+vec3(.005,.006,.012)*night+.009*(grain-.5);
    Out=vec4(c,1.);
}
