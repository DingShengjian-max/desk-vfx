#version 430
#include
in vec4 attr;
in vec2 dir;
in float stretch;
in float distanceToEye;
uniform sampler2D imageTex;
out vec4 col;
void main(){
    vec2 xy=(gl_PointCoord-vec2(.5)) * vec2(2.,-2.);
    vec2 uv=gl_FragCoord.xy/resolution;
    float r=dot(xy,xy);
    if(r>1.)discard;
    float alpha=attr.z;
    vec3 tint=vec3(.78,.93,.985);
    if(attr.y>1.5 && attr.y<2.5){
        col=vec4(tint,alpha*pow(1.-r,2.7));
        return;
    }
    xy-=vec2(dir.y,-dir.x)*dot(xy,vec2(dir.y,-dir.x))*(1.-stretch);
    if(attr.y>4.5)xy.y*=1.6;
    r=dot(xy,xy);
    if(r>1.)discard;
    float edge=ss(1.,.44,r);
    vec3 c;
    if(attr.x<2.7){
        c=mix(vec3(.27,.48,.57),vec3(1.),.36+.64*attr.w);
        alpha*=ss(1.,.46,r);
    }else{
        vec3 n=vec3(xy,sqrt(1.-r));
        vec3 bg=texture(imageTex,uv+n.xy*vec2(.007,.012)).rgb;
        float sun=ss(.81,.99,dot(n,normalize(vec3(.38,-.65,.8))));
        float gleam=ss(.41,1.,n.y);
        vec3 transparent=mix(bg,tint,.19)*(.69+.31*n.z);
        c=mix(transparent,vec3(.12,.29,.36),ss(.39,.91,r)*.7);
        c+=vec3(1.)*(.89*sun+.65*gleam+.215*ss(.71,1.,r));
        if(attr.y<4.5)c+=.081*tint;
        alpha*=ss(1.,.66,r);
    }
    col=vec4(c,alpha*ss(318.,545.,distanceToEye));
}
