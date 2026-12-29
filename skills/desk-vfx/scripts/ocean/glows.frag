#version 430
#include
in float intensity;
in float kind;
out vec4 col;
void main(){
   vec2 q=gl_PointCoord-.5;
   float d=length(q)*2.;
   if(d>1.)discard;
   float f=exp(-d*3.6)*1.4+ss(.43,.0,d);
   if(kind>.5)f=(1.1+.79*q.y)*exp(-260.*(d-.33)*(d-.33))+ss(.28,.08,d)*.22;
   col=vec4(vec3(.35,.97,1.)*f*intensity,1.65*intensity*f);
}
