#version 430
#include
layout(location=0) in vec3 pos;
layout(location=1) in vec3 vel;
layout(location=2) in vec4 props;
out vec4 attr;
out vec2 dir;
out float stretch;
out float distanceToEye;
void main(){
  gl_Position=proj*vec4(pos,1.);
  float scale=max(resolution.x,resolution.y)/1280.*1113./gl_Position.w;
  vec2 v=view(pos+.013*vel).xy-view(pos).xy;
  dir=normalize(v*resolution+vec2(.00001));
  attr=props;
  distanceToEye=gl_Position.w;
  float speed=length(v*resolution);
  stretch=(props.y>1.5 && props.y<2.5)?1.:clamp(1.+speed*.61/(props.x*scale),1.,4.8);
  if(props.y>3.5)stretch=min(stretch,2.8);
  gl_PointSize=max(1.4,scale*props.x*stretch);
}
