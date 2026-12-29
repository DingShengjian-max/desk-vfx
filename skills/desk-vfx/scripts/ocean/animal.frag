#version 430
#include
in vec3 wp;
in vec3 wn;
in vec3 mat;
in float side;
out vec4 col;
uniform int passId;
vec3 skin(vec3 nor,vec3 v){
    vec2 q=mat.xy;
    float s=q.x,a=q.y,k=mat.z;
    vec2 tex=vec2(s*1.9,a*.16);
    if(k>.5)tex=vec2(s*.83,a*.095);
    vec4 fine=noise4(tex*2.3);
    vec4 mot=noise4(tex*.57);
    float pattern=(mot.g-.5)*.33+(mot.b-.5)*.153+(fine.g-.5)*.07;
    vec3 n=normalize(nor+.08*(fine.rga-.5)+.047*(mot.bgr-.5));
    float dors=.0,barn=0.,flesh=0.,crease=0.,under=0.,shine=1.;
    vec3 dark=mix(vec3(.045,.073,.092),vec3(.235,.289,.32),.37+.28*mot.g);
    dark*=.68+mot.b*.51+fine.g*.17;
    vec3 ivory=vec3(.85,.863,.83)*(.84+.27*mot.g+.08*fine.g);
    float wet=1.;
    if(k<.5){
        float theta=abs(a);
        float jaw=1.45+.52*ss(0.,.264,s);
        float front=ss(.323,.23,s);
        float d=theta-jaw;
        float ridges=ss(.60,.34,s)*ss(1.74,2.,theta);
        float argument=(3.141593-theta)*34.+.14*sin(s*30.)+.07*cos(theta*15.);
        float fold=pow(.5+.5*cos(argument),5.);
        crease=fold*ridges;
        float gap=abs(d-.006*sin(s*113.));
        float eyeLine=front*ss(.047,.008,gap);
        float lip=front*ss(.078,.002,abs(d-.073));
        float patches=ss(.44,.67,s);
        under=ss(2.02,2.27,theta+pattern-ss(.28,.12,s)*.09+patches*.07)*ss(.9,.58,s);
        under*=mix(1.,ss(.40,.57,mot.g+.13*fine.g),ss(.30,.67,s));
        flesh=ss(.02,.15,d)*front;
        dark*=1.-.39*flesh;
        dark=mix(dark,vec3(.46,.49,.48),lip*(.25+.34*mot.g));
        barn=ss(.59,.81,mot.r+.11*fine.b)*(.19+.72*ss(.38,.12,s));
        dark=mix(dark,vec3(.59,.625,.59),barn);
        ivory*=1.-.42*crease;
        dark*=1.-.22*crease;
        dark*=1.-eyeLine*.86;
        shine*=1.-eyeLine*.8;
        dark+=ss(1.06,.1,theta)*.038;
        // curved flanks, slender pale scratches
        float scar=ss(.018,.001,abs(mot.g+.12*s-.60))*ss(.54,.89,mot.b);
        dark+=.13*scar;
    }else if(k<1.5){
        under=ss(.03,.35,s+pattern)*(.88+.12*ss(.25,.8,mot.g));
        under*=1.-ss(.57,.76,mot.g+.13*fine.g)*.96;
        under*=1.-ss(.87,.99,s)*.45;
        ivory*=.96-.21*pow(abs(cos(a)),9.);
    }else if(k<2.5){
        under=ss(-.2,.36,-sin(a)+pattern)*.84;
        under*=ss(.14,.58,mot.g+.28)*ss(.994,.71,s);
        under*=ss(.88,.29,cos(a));
        dark+=.047*ss(.85,1.,cos(a))*mot.g;
    }else if(k<3.5){dark*=.75+mot.r*.3;}
    else if(k<4.5){dark=vec3(.115,.079,.049);}
    else if(k<5.5){dark=vec3(.009,.013,.017);wet=1.8;}
    else if(k<6.5){dark=vec3(.71,.687,.572)*(.48+.67*mot.g);}
    else {under=.7;ivory=vec3(.74,.89,.94)*(.66+.36*n.z);shine=1.3;}
    vec3 base=mix(dark,ivory,under);
    vec3 L=normalize(key);
    vec3 env=reflect(-v,n);
    float facing=sat(dot(n,v));
    float fres=pow(1.-facing,4.);
    float wrap=sat((dot(n,L)+.24)/1.24);
    float sky=sat(.5+.5*n.z);
    float shadow=0.;
    if(passId==0){
        vec2 lv=lightUV(wp);
        for(int i=0;i<7;i++){
            float t=float(i)*2.4;
            float z=540.*textureLod(shadows,lv+.003*vec2(cos(t),sin(t)),0.).r;
            shadow+=ss(wp.z+7.,wp.z+22.,z)/7.;
        }
    }
    vec3 H=normalize(L+v);
    float spot=pow(sat(dot(n,H)),95.)*.46+pow(sat(dot(n,H)),21.)*.107;
    float glint=ss(.74,.95,dot(env,normalize(vec3(-.75,-.44,.88))));
    float streak=pow(sat(dot(env,normalize(vec3(.17,-.8,1.)))),10.);
    vec3 rglow=vec3(.33,.67,.86)*ss(.52,.96,-env.z)*.094;
    float aow=1.-.56*shadow;
    vec3 rgb=base*base*(vec3(.19,.22,.27)+vec3(.25,.22,.176)*sky+wrap*vec3(.68,.66,.59)*aow);
    rgb+=vec3(.95,.97,1.)*wet*shine*aow*(spot*.68+glint*.11+streak*.064)*(1.-.54*under)*(1.-.63*crease);
    rgb+=wet*shine*(rglow+vec3(.29,.48,.62)*(.048+.31*fres)*(.2+.8*sky));
    rgb+=vec3(.022,.16,.24)*max(0.,-n.z)*(.75+.25*mot.g)*(1.-ss(40.,396.,wp.z));
    return sqrt(rgb+.0003);
}
void main(){
    if(passId==3){if(wp.z<0.)discard;col=vec4(vec3(wp.z/540.),1.);return;}
    if(passId==1 && wp.z>2.)discard;
    if(passId!=1 && wp.z < -1.)discard;
    if(passId!=1 && (time<8.9||time>12.7))discard;
    vec3 V=normalize(eye*(passId==2?vec3(1.,1.,-1.):vec3(1.))-wp);
    vec3 N=normalize(wn);
    if(dot(N,V)<0.)N=-N;
    if (mat.z>6.5){
        float d=-wp.z;
        float alpha=ss(254.,79.,d);
        float shine=pow(sat(dot(N,normalize(V+normalize(key)))),7.);
        float rim=1.-sat(dot(N,V));
        vec3 c;
        if(mat.z<9.5){
            c=mix(vec3(.01,.10,.15),vec3(.65,.97,.95),sat(.10+.82*shine+.46*rim));
            c+=vec3(.13,.21,.29)*ss(.5,.8,mat.x);
            if(mat.z>7.5)c*=.63;
        }else{
            float gold=ss(.72,.14,mat.x);
            float speck=noise4(mat.xy*.15).b;
            c=mix(vec3(.78,.146,.008),vec3(1.,.74,.19),sat(shine+.61*rim+.76*speck-.19));
            c=mix(c,vec3(.99,.899,.665),ss(.64,.739,speck+mat.x*.058));
            c*=.89+.18*noise4(mat.xy*.75).r;
            if(mat.z>10.5)c=mix(c,vec3(1.,.84,.51),.51);
            if(mat.z>11.5)c=vec3(.05,.021,.003);
        }
        if(alpha<.008)discard;
        col=vec4(c,alpha);return;
    }
    vec3 c=skin(N,V);
    if(passId==1){
        float d=max(0.,-wp.z);
        vec2 p=wp.xy+wp.z*vec2(.2,-.19);
        float caustic=textureLod(surf,p*.003+vec2(time*.034,.0)+noise4(p*.0014+time*.02).xy*.1,0.).b;
        float up=sat(dot(N,normalize(key))+.2);
        c=(c*vec3(.33,.89,1.04)+vec3(.01,.10,.132))*mix(.69,1.09,up)+vec3(.035,.48,.57)*up*caustic;
        c=mix(c,vec3(.005,.124,.225),ss(9.,334.,d)*.85);
        float alpha=ss(441.,199.,d);
        if(time<3.1)c=vec3(.035,.099,.145);
        col=vec4(c,alpha);
    }else if(passId==2)col=vec4(c,1.);
    else{
        float spray=ss(13.,1.,wp.z+noise4(wp.xy*.025).g*8.);
        c=mix(c,vec3(.66,.9,.99),spray*.66);
        col=vec4(c,1.);
    }
}
