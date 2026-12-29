#version 430
#include
layout(location=0) in vec3 pos;
layout(location=1) in vec3 normal;
layout(location=2) in vec3 data;
layout(location=3) in float aux;
uniform int passId;
out vec3 wp;
out vec3 wn;
out vec3 mat;
out float side;
void main(){
    vec3 p=pos;wp=p;wn=normal;mat=data;side=aux;
    if(passId==1)p.z*=.60;
    if(passId==2)p.z=-p.z;
    gl_Position=proj*vec4(p,1.);
    if(passId==3)gl_Position=vec4(lightUV(p)*2.-1.,.98-p.z/360.,1.);
}
