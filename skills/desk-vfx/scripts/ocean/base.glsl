uniform float time;
uniform vec3 eye;
uniform mat4 proj;
uniform sampler2D noises;
uniform sampler2D shadows;
uniform sampler2D surf;
uniform sampler2D plate;
uniform sampler2D sub;
uniform sampler2D mirrored;
uniform vec2 resolution;
uniform vec2 baseSize;
uniform mat3 toWorld;
const vec2 axis=vec2(.827,-.562);
const vec2 ortho=vec2(.562,.827);
const vec2 mid=vec2(-54.,44.);
const vec3 key=vec3(.26,.24,1.);
const float tau=6.2831853;
float sat(float a){return clamp(a,0.,1.);}
float ss(float a,float b,float x){float y=sat((x-a)/(b-a));return y*y*(3.-2.*y);}
float pulse(float a,float b,float c,float d,float x){return ss(a,b,x)*ss(d,c,x);}
vec2 desk(vec2 uv){return mid+axis*uv.x+ortho*uv.y;}
vec2 sea(vec2 p){return vec2(dot(p-mid,axis),dot(p-mid,ortho));}
vec3 tone(vec3 x){return sqrt(x/(.82+x));}
vec3 view(vec3 pos){vec4 c=proj*vec4(pos,1.);return vec3(c.xy/c.w*.5+.5,c.w);}
vec2 lightUV(vec3 p){return (p.xy-p.z*key.xy)/1420.+.5;}
vec4 noise4(vec2 x){return textureLod(noises,x,0.);}
float sd(float t){return smoothstep(0.,1.,t);}
vec3 shadowData(vec3 p){
    vec2 uv=lightUV(p);
    float op=0.;
    float far=0.;
    for(int j=0;j<5;j++){
        float a=float(j)*2.4;
        float z=textureLod(shadows,uv+vec2(cos(a),sin(a))*.021,0.).r*540.;
        far=max(far,z);
    }
    if(far<.1)return vec3(0.);
    float l=max(far-p.z,0.);
    float radius=min(.049,.0018+l*.00016);
    for(int i=0;i<30;i++){
        float a=float(i)*2.4;
        float d=sqrt((float(i)+.3)/30.)*radius;
        float v=textureLod(shadows,uv+d*vec2(cos(a),sin(a)),0.).r;
        op+=ss(p.z+1.,p.z+7.,v*540.);
    }
    return vec3(op/30.,l,0.);
}
