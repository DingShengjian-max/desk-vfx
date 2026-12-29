#version 430
#include
layout(location=0) in vec3 pos;
layout(location=1) in vec3 norm;
layout(location=2) in vec3 data;
out vec3 wp;
out vec3 wn;
out vec3 attr;
void main(){
    gl_Position=proj*vec4(pos,1.);
    wp=pos;wn=norm;attr=data;
}
