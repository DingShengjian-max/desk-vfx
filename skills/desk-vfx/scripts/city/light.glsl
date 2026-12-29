#version 430
uniform mat4 vp;
uniform mat3 sky2world, original, unzoom;
uniform vec2 res;
uniform float t,runner,night,rise,pulse;
uniform vec3 cab;uniform float yaw;
uniform vec3 eye;
uniform sampler2D shot, shadows,marks,lit;
uniform vec2 frame;
const float PI=3.14159265;
const vec3 aqua=vec3(.05,.62,1.);
const vec3 rose=vec3(1.,.11,.25);
const vec3 sun=vec3(1.,.42,.091);
float sq(float x){return x*x;}
float sat(float x){return clamp(x,0.,1.);}
float spot(float x){return exp(-x*x);}
float hash(vec2 q){
    vec3 a=fract(vec3(q.xyx)*vec3(.1031,.1030,.0973));
    a+=dot(a,a.yzx+33.33);
    return fract((a.x+a.y)*a.z);
}
vec2 tr(mat3 m,vec2 p){vec3 v=m*vec3(p,1.);return v.xy/v.z;}
float seam(float x){return 220.*smoothstep(-353.,-238.,runner)*smoothstep(-391.,-167.,x)*(1.-smoothstep(runner-236.,runner-1.,x));}
vec2 shpos(vec3 p){return (p.xy+vec2(.45,-.32)*p.z)/1620.+.5;}
vec3 tableLight(vec2 p){
    float w=seam(p.x);
    float e=abs(p.y)-w;
    float r=length((p.xy+vec2(46,0))/vec2(1.3,1.));
    float s=smoothstep(1.,86.,w);
    float shade=.52+.29*spot(r*.0021);
    vec3 bounce=(vec3(.26,.43,.84)*spot(e/166.)+mix(vec3(.49,.11,.31),vec3(.11,.59,.98),.5+.5*sin(p.x*.022+t))*spot(e/72.))*s;
    return mix(vec3(1.),vec3(.158,.249,.444)*shade+bounce,night);
}
float occl(vec3 p,float bias){
    vec2 uv=shpos(p);
    if(any(greaterThan(abs(uv-.5),vec2(.5))))return 0.;
    float a=hash(p.xy*3.7)*6.283;
    vec2 k=vec2(cos(a),sin(a));
    mat2 m=mat2(-.73736,.67549,-.67549,-.73736);
    float z=0.,mask=0.,occ=0.;
    for(int j=0;j<7;j++){
        float h=textureLod(shadows,uv+k*(float(j)+.04)*.0012,0.).r-p.z;
        z+=max(0.,h);mask+=step(.4,h);k=m*k;
    }
    float softness=min(39.,1.31+.235*z/(mask+.58));
    for(int j=0;j<18;j++){
        float h=textureLod(shadows,uv+k*sqrt((float(j)+.26)/18.)*softness/1620.,0.).r-p.z;
        occ+=smoothstep(bias,bias+1.39,h)/(1.+.0073*max(h,0.));
        k=m*k;
    }
    return occ/18.;
}
