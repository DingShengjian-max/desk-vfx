#version 430
#include
layout(location=0) in vec3 coord;
layout(location=1) in vec2 seed;
out float intensity;
out float kind;
void main(){
   vec3 p=coord;
   float t=time;
   float g=seed.x;
   float a=seed.y*6.2831;
   float dt=t-8.2;
   float radius=length(coord.xy);
   float rot=.37*t+.5*sin(2.4*g+t*.39)+ss(7.3,9.76,t)*.9;
   p.xy=mat2(cos(rot),sin(rot),-sin(rot),cos(rot))*coord.xy;
   float env=ss(465.,190.,radius)*(.19+.81*pow(.5+.5*sin(a*3.1+t*(1.5+g*1.9)),4.));
   float timeMask=pulse(2.86,3.82,9.36,9.84,t);
   float depth=fract(seed.y+t*(.055+.076*g));
   kind=0.;
   if(g>.79){
      kind=1.;
      p.xy=p.xy*.33+vec2(54.,21.);
      depth=fract(seed.y+t*(.36+.34*g));
      env=ss(7.68,9.21,t);
   }
   intensity=env*ss(0.,.47,depth)*ss(1.,.91,depth)*timeMask;
   p.xy=desk(p.xy)+8.*sin(t+coord.yx*.032);
   p.z=-164.*(1.-depth)-5.;
   gl_Position=proj*vec4(p,1.);
   gl_PointSize=max(1.,max(resolution.x,resolution.y)/1280.*mix(6.,22.,g*g)*(1.-.45*kind)*1120./gl_Position.w);
}
