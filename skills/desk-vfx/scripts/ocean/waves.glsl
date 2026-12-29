float wave(float d,float age,float speed,float width){
    float r=d-age*speed;
    float a=exp(-pow(abs(r+width*1.45)/(width*2.17),2.));
    return sin(r*.157*22./width)*a*pulse(-.01,.12,1.03,1.95,age);
}
float bell(float d,float width){return exp(-d*d/(width*width));}
vec2 current(vec2 p,float t){
    vec2 u=vec2(t*.028,t*.015),q=p*.00132;
    vec2 n=(textureLod(surf,q+u,0.).rg-.5)*.9;
    n+=(textureLod(surf,vec2(q.y,-q.x)*1.42-u*1.3,0.).gr-.5)*.65;
    n+=(textureLod(surf,q*3.1+u*1.32,0.).rg-.5)*.37;
    return n;
}
vec2 caustics(vec2 p,float t){
    vec2 u=p*.0021+vec2(t*.025,-t*.02);
    return vec2(textureLod(surf,u,0.).b,textureLod(surf,u*.574-vec2(t*.031,0.),0.).b);
}
vec2 hslope(vec2 q,float a,float v,float w){
    float d=length(q);
    return q/max(d,1.)*wave(d,a,v,w);
}
vec4 refractBody(vec2 uv,vec2 n,float d){
    vec2 u=uv+n*vec2(.018,.028)*d;
    vec2 px=vec2(.0009,.0014)*max(.5,d);
    vec4 a=texture(sub,u)*.24;
    for(int i=0;i<8;i++){
        float j=2.4*float(i);
        a+=.095*texture(sub,u+px*vec2(sin(j),cos(j))*sqrt(float(i)+.1));
    }
    return a;
}
vec3 foamColor(vec3 a,float foam,float lightAmt,float brightness){
    return mix(a,vec3(.80,.953,1.)*brightness*lightAmt,sat(foam));
}
void main(){
    vec2 uv=gl_FragCoord.xy/resolution;
    vec2 screen=uv*baseSize;
    vec3 a=toWorld*vec3(screen,1.);
    vec2 p=a.xy/a.z;
    vec3 V=normalize(eye-vec3(p,0.));
    vec2 loc=sea(p);
    float t=time;
    vec3 original=texture(plate,uv).rgb;
    float rad=length(loc/vec2(375.,266.));
    float mobil=pulse(.0,.27,14.16,14.9,t);
    if(rad>1.89||a.z<0.){col=vec4(original,1.);return;}
    vec2 q=loc;
    vec2 outPos=vec2(59.,23.), inPos=vec2(-141.,-26.);
    vec2 qout=q-outPos,qin=q-inPos;
    float exitAge=t-9.59, hitAge=t-11.94;
    float crest1=exitAge*.60,crest2=hitAge;
    float d0=length(qout),d1=length(qin);
    float first=wave(length(q),t-.09,250.,24.)+.51*wave(length(q),t-.46,217.,24.);
    float surge=wave(d0,crest1,270.,32.)+wave(d1,crest2,340.,32.);
    float ring1=bell((d0-crest1*265.)+21.,27.)*pulse(.0,.14,1.,1.95,crest1);
    float ring2=bell((d1-crest2*340.)+19.,34.)*pulse(.0,.16,1.04,1.84,crest2);
    float ring3=bell(d0-(t-8.8)*140.,21.)*pulse(.0,.21,.65,1.3,t-8.8);
    float rings=ring1+ring2;
    vec2 wobble=(noise4(q*.0012+t*.017).ga-.5);
    float edgeN=wobble.x*.112+(noise4(q*.00125-vec2(t*.012,0.)).a-.5)*.21;
    edgeN+=.031*(noise4(q*.0066+t*.019).g-.5);
    float open=ss(1.37,3.58,t)*ss(14.56,13.06,t);
    float r=rad+edgeN*ss(.02,.40,rad)-surge*.045-rings*.067;
    float depth=(open-r)*280.;
    float edgeMask=ss(-7.,16.,depth)*ss(.002,.09,open);
    float clearWater=ss(.001,.16,open);
    float wet=ss(-38.,5.,depth)*clearWater;
    vec2 sw=current(p*.78,t*.79);
    vec2 radial=normalize(q+.0001);
    vec2 ripple=radial*(first*.39+.10*wave(length(q),t-13.71,195.,16.));
    vec2 change=ripple;
    change+=hslope(qout,crest1,270.,32.)*.42+hslope(qin,crest2,340.,32.)*.55+hslope(qout,t-8.81,140.,19.)*.13;
    change+=hslope(qin,t-12.28,290.,26.)*.26;
    float whirl=ss(7.23,9.42,t)*ss(10.07,9.61,t);
    float swirl=whirl*bell(d0,166.);
    vec2 ds=normalize(qout+.0001);
    change+=.22*swirl*(ds*cos(.092*d0-14.*t)+vec2(ds.y,-ds.x));
    float fracture=ss(1.44,.92,rad)*mobil;
    float spray=sat(bell(d0-65.,90.)*pulse(9.42,9.83,10.56,12.13,t)+bell(d1-80.,128.)*pulse(11.79,12.13,12.81,13.99,t));
    vec2 grad=change+(wet+.54*spray+.63*rings)*sw*.415;
    vec2 bump=axis*grad.x+ortho*grad.y;
    vec3 N=normalize(vec3(bump,1.));
    vec3 R=reflect(-V,N);
    float gl=pow(sat(dot(R,normalize(vec3(.06,.73,.90)))),19.);
    float spec=pow(sat(dot(R,normalize(vec3(.53,.32,.64)))),182.);
    float reflection=pow(1.-sat(dot(N,V)),3.35);
    float fl=ss(.1,.42,length(grad));
    vec2 offset=vec2(bump.x,-bump.y)*vec2(.013,.021);
    vec2 disp=view(vec3(p+14.*bump,0.)).xy-uv;
    vec3 sky=texture(plate,clamp(vec2(.5+.53*R.x,.25-.53*R.z),vec2(.002),vec2(.998))).rgb;
    sky=mix(sky,vec3(.61,.80,.98),.27);
    vec3 tint=sky*(.21*gl+.54*reflection)+vec3(.92,.97,1.)*(.63*spec+.012);
    float affected=ss(1.28,.94,rad)*mobil;
    vec3 bg=texture(plate,uv+disp*max(wet,affected)).rgb;
    vec3 c=mix(original,bg,fracture);
    if(t<3.08){
        vec4 whale=vec4(0.);
        for (int i=0;i<64;++i){
            float a=float(i)*2.4;
            whale.a+=textureLod(sub,uv+bump*.009+.002*vec2(cos(a),1.77*sin(a))*sqrt(float(i)),0.).a/64.;
        }
        float shadow=whale.a*ss(1.19,.72,rad)*pulse(.25,.89,2.28,2.91,t);
        c*=1.-shadow*.53;
        c=mix(c,vec3(.027,.156,.189),.175*shadow);
    }
    c=mix(c,bg*vec3(.65,.76,.78),wet*.69);
    c+=.91*affected*fl*(tint-.051)+.062*wet*sky;
    float occl=0.;
    if(t>9.45 && t<12.9){
       occl=shadowData(vec3(p,0.)).x;
       c*=1.-.51*occl;
    }
    float fleck=noise4(loc*.009-t*.063).r;
    vec2 ca=caustics(p+sw*16.,t);
    float caust=ca.x+.54*ca.y;
    if(edgeMask>.0){
        // Underwater light attenuates through a turquoise shelf to a blue abyss.
        vec2 deepLoc=loc+sw*12.;
        float turb=noise4(deepLoc*.0012+vec2(t*.019,-t*.008)).g;
        float shelf=ss(138.,-18.,depth+(turb-.5)*98.);
        float angle=atan(deepLoc.y-315.,deepLoc.x-91.);
        float shaft=noise4(vec2(angle*.34+t*.007,.39-t*.007)).b;
        float beam=ss(.13,.97,shaft)*ss(-285.,239.,deepLoc.y);
        float abyss=ss(302.,42.,depth)*(.52+.73*turb);
        vec3 water=mix(vec3(.006,.048,.131),vec3(.019,.33,.467),abyss);
        water+=beam*vec3(.049,.255,.27);
        vec3 foam=vec3(.76,.965,.992);
        vec3 shallows=mix(vec3(.015,.378,.493),vec3(.11,.70,.67),turb);
        water=mix(water,shallows,shelf*.77);
        water+=vec3(.15,.325,.265)*caust*(shelf+.14);
        water+=vec3(.006,.041,.061)*sw.y;
        float trace=ss(.16,.82,noise4(p*.0045+sw*.12+t*.025).g);
        float bright=(.2+trace)*shelf;
        water+=bright*vec3(.018,.066,.067);
        water+=vec3(.015,.20,.27)*swirl;
        vec4 result=refractBody(uv,bump,.36+.61*swirl);
        water=mix(water,result.rgb,result.a*ss(3.,39.,depth)*.94);
        water*=1.-.57*occl;
        if(t>9.44 && t<12.83){
            vec4 mirror=texture(mirrored,uv+offset*3.);
            water=mix(water,mirror.rgb,mirror.a*sat(.15+reflection*.8));
        }
        water+=tint*(1.-.73*occl)*(.7+.53*fl);
        // Foam is carried along the expanding waves and collects at the edge.
        float froth=ss(.35,.88,.48*trace+.6*fleck+.32*sw.x);
        float curl=ss(.14,.71,noise4(q*.014+sw*.19+t*.031).g+.09*fleck);
        float shore=bell(depth-7.-sw.y*26.,12.+fleck*12.);
        float white=shore*(.12+.34*curl+.37*froth);
        white+=rings*(.11+froth*.71+curl*.34)+ring3*froth*.39;
        white+=spray*(.18+froth*.7+curl*.37)*ss(.15,.48,turb);
        water=foamColor(water,white,1.-.36*occl,1.);
        water+=vec3(.13,.24,.27)*ss(.79,.97,fleck)*ss(.21,.54,turb);
        c=mix(c,water,edgeMask);
    }
    c-=wet*bell(depth+9.,9.)*vec3(.157,.126,.087);
    c+=wet*bell(depth+3.,5.)*vec3(.045,.084,.078)*(.66+fleck+gl);
    c+=vec3(-.014,.041,.048)*ss(-105.,-15.,depth)*clearWater*(.4+caust)*ss(.58,1.,rad);
    c+=vec3(.11,.19,.21)*rings*fracture*ss(.41,.84,fleck);
    if(t>13.34){
        vec4 gold=texture(sub,uv+bump*.0024);
        vec4 shadow=texture(sub,uv+vec2(.003,-.008));
        float tail=ss(13.64,14.09,t)*ss(.75,.42,rad);
        c*=1.-.22*tail*shadow.a;
        c=mix(c,gold.rgb*(original*vec3(.54,.43,.32)+.66),tail*gold.a*.835);
        vec2 fish=loc-vec2(-131.+(t-13.49)*168.,-11.+sin((t-13.66)*4.11)*53.);
        float ring=length(fish*vec2(.61,1.));
        float trail=sat(1.-length(fish*vec2(.64,1.))/126.)*tail;
        float fishWake=sin(.186*ring-6.2*t)*trail;
        c+=fishWake*vec3(.039,.041,.042);
        c+=texture(plate,uv+bump*.026+normalize(fish+.1)*fishWake*.003).rgb*trail*.46-original*trail*.46;
        c+=vec3(.075,.066,.04)*tail*bell(ring-43.,6.)*ss(32.,-9.,fish.x);
    }
    col=vec4(c,1.);
}
