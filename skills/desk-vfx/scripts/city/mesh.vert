#common
layout(location=0) in vec3 p;
layout(location=1) in vec3 nrm;
layout(location=2) in vec3 rgb;
layout(location=3) in float mat;
layout(location=4) in vec2 detail;
layout(location=5) in vec4 timing;
out vec3 v,n,data;
out vec2 uv;
flat out int material;
out float strength;
uniform int kind,shadowMode;
void main(){
    v=p;n=nrm;data=rgb;uv=detail;
    material=kind==1?-2:int(mat+.5);
    strength=1.;
    if(kind==1)strength=mat;
    if(kind==2){
        float grow=smoothstep(timing.x,timing.x+timing.y,t);
        float delay=clamp((timing.z-170.)*.0024,0.,.86);
        float fall=smoothstep(14.31+delay*.18,16.45-delay*.46,t);
        float e=grow*(1.-fall);
        v.xy=(v.xy+vec2(45.,0.))*vec2(.881,.841)-vec2(45.,0.);
        if(v.z>0.){
            float k=timing.w>.85?.714:.835;
            v.z*=k;
        }
        v.z-=(1.-e)*timing.z;
        v.z+=timing.w*rise*smoothstep(104.,379.,p.z);
        strength=(.59+.41*smoothstep(timing.x-1.05,timing.x+.72,t))*(1.-.43*smoothstep(15.9,16.94,t));
    }
    gl_Position=shadowMode==1?vec4(shpos(v)*2.-1.,.94-v.z/392.,1.):vp*vec4(v,1.);
}
