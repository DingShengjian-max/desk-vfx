#common
in vec3 v,n,data;
in vec2 uv;
flat in int material;
in float strength;
out vec4 Out;
uniform int kind;
vec3 reflectCity(vec3 R){
    float h=R.z;
    vec3 sky=mix(vec3(.045,.052,.071),vec3(.60,.72,.84),smoothstep(.03,.59,h));
    sky+=1.4*spot((h-.42)/.068)+.39*spot((h-.71)/.12);
    sky*=.26+.74*smoothstep(-.52,.01,R.x-.42*R.y);
    sky+=vec3(1.,.91,.79)*.97*spot((R.x+.62)/.18)*smoothstep(.0,.4,h);
    if(h<-.05)sky+=vec3(.37,.249,.153)*smoothstep(.05,.6,-h);
    vec3 city=vec3(.028,.05,.112)+mix(aqua,rose,.5+.5*cos(R.x*12.+R.y*6.))*spot((h-.09)/.28)*(.21+.65*pow(abs(cos(13.*R.x+5.*R.y)),3.));
    return mix(sky,city,.87*night);
}
vec3 towers(vec3 N,vec3 V,int m){
    float facet=.34+.43*abs(N.x)+.33*N.y;
    vec3 R=reflect(-V,N);
    vec3 albedo=data*data;
    float a=4.84+.38*float(m%3);
    vec2 u=uv/vec2(a*.71,a);
    vec2 q=floor(u),p=fract(u);
    float seed=hash(vec2(q.y*.83,float(m)));
    float row=hash(vec2(floor(q.x*.23),q.y));
    float g=hash(q+vec2(13.,float(m)));
    float lum=smoothstep(.29,.71,g+row*.35-.15+seed*.15);
    vec2 aa=min(fwidth(u)*.58,vec2(.49));
    vec2 glass=1.-smoothstep(vec2(.41,.318)-aa,vec2(.41,.318)+aa,abs(p-.5));
    float dist=sat(abs(N.z)*10.);
    float panes=glass.x*glass.y;
    vec3 col=albedo*(.43+facet)+.21*reflectCity(R)*(.33+.5*hash(vec2(q.x*.23,12.1)));
    vec3 glow=m==0?vec3(.55,.9,1.):m==1?vec3(.275,.53,1.):m==2?vec3(.98,.63,.26):m==3?vec3(1.,.76,.47):m==4?vec3(.33,.77,1.):vec3(.44,.6,1.);
    if(row>.78)glow=mix(glow,vec3(1.,.56,.20),.73);
    float f=.09+.59*pow(lum,2.5)+1.5*pow(g,12.);
    if(m==3)f*=.43+.57*step(.38,seed);
    if(m==1||m==5)f*=.41;
    col*=.59+panes*.54;
    col+=glow*strength*panes*f*(.36+.77*row)*(.98+.02*sin(t*4.+g*61.));
    if(m==5||m==2)col+=aqua*.42*spot((p.x-.07)/.091)*step(.93,hash(vec2(q.x,2.3)));
    if(m==1||m==4)col+=glow*(.068+.38*step(.94,seed))*spot((p.y-.15)/.096);
    return col;
}
void main(){
    vec3 N=normalize(n),V=normalize(eye-v);
    if(length(n)<.0001)N=vec3(0.,0.,1.);
    vec3 L=normalize(vec3(-.45,.32,1.));
    vec3 R=reflect(-V,N);
    float f=pow(sat(1.-dot(N,V)),4.);
    float diffuse=sat(dot(N,L));
    float spec=pow(sat(dot(reflect(-L,N),V)),56.);
    vec3 col=vec3(.0);
    if(kind==1){
        float d=data.z;
        if(strength<.005)discard;
        vec3 under=texture(shot,tr(original,data.xy)/frame).rgb;
        float oc=occl(v+N*1.46,1.);
        vec3 base=under*under*tableLight(v.xy)*(.57+.52*diffuse);
        float x=data.x;
        float filaments=(.46+.54*hash(floor(data.xy*1.5)))*(.66+.26*cos(x*4.1+d*2.));
        vec3 tape=vec3(.024,.023,.027)*(.47+filaments+diffuse);
        if(d<1.5)tape+=vec3(.006,.033,.065)*night;
        tape+=vec3(.14,.085,.028)*spot((d-13.9)/1.15)+vec3(.021,.025,.032)*spot((d-17.4)/1.1);
        tape+=vec3(.56,.326,.116)*spot((d-21.)/.79)*smoothstep(-.62,.23,cos(x*.97));
        tape+=vec3(.028,.022,.019)*spot((d-24.8)/.47);
        float open=1.-smoothstep(25.8,27.3,d);
        col=mix(base,tape,open*strength);
        col*=1.-oc*.7;
        col=mix(col,under*under*tableLight(v.xy),smoothstep(60.,96.,d));
        col+=night*(aqua+.53*rose)*spot((d-14.)/1.)*.139;
        if(d<0.){
            float lamp=smoothstep(.19,.76,hash(floor(vec2(x*.071,d*.31))));
            lamp*=spot((fract(d*.31)-.52)/.211)*spot((fract(x*.071)-.5)/.26);
            col=mix(vec3(.005,.011,.025),vec3(.072,.18,.35),exp(d*.171))+.004;
            col+=mix(aqua,sun,hash(floor(vec2(x*.071,d*.11))))*.35*lamp*(1.-smoothstep(-35.,-9.,d));
        }
    }else if(material>=40){
        int idx=material-40;
        vec2 coord=(vec2(idx%4,idx/4)+uv)/vec2(4.,2.);
        float ink=texture(marks,coord).r;
        col=data*data*(ink*.91+.035)*strength;
    }else if(material>=10){
        col=towers(N,V,material-10);
    }else if(material==4){
        col=data*data*strength;
    }else{
        vec3 base=data*data;
        float occ=kind==2?.19:occl(v+N*1.,1.47);
        col=base*(.358+.72*diffuse)*mix(vec3(1.),vec3(.39,.59,.91),night*(kind==2?1.:.58));
        if(material==1)col+=(.087+.29*f)*reflectCity(R)+spec*.6;
        if(material==2){
            col=base*(.21+.82*reflectCity(R)+.19*diffuse)+vec3(1.,.89,.75)*spec*1.15;
            col+=f*.237;
            float gleam=spot((v.x+383.-(t-.378)/.00173)/23.)+spot((v.x+380.-(18.71-t)/.00037)/54.);
            gleam+=.66*spot((v.x-runner-88.+152.*(t-1.16))/23.)*spot((t-1.42)/.435);
            gleam+=.79*spot((v.x-runner-70.+168.*(t-5.59))/22.)*spot((t-5.73)/.214);
            col+=vec3(1.,.67,.31)*gleam*(.47+1.9*diffuse);
            col+=vec3(.9,.66,.38)*spot((R.z-.80)/.072)*.33;
        }
        if(material==3)col=base*.6+reflectCity(R)*(.16+.5*f)+spec*.57;
        col*=1.-.68*occ;
        col+=night*(aqua*.13*sat(-N.x+.1)+rose*.067*sat(-N.y))*f;
    }
    if(kind==2){
        float air=.29*exp(-max(0.,v.z+80.)/93.)+.41*(1.-smoothstep(-186.,0.,v.z));
        air*=sat(.92+.32*sin(v.x*.024+t*.73)+.15*sin(v.y*.045));
        col=mix(col,vec3(.008,.042,.126)+.042*rose*sat(sin(v.x*.038)),sat(air));
        col*=.53+.50*strength;
    }
    Out=vec4(max(col,vec3(0.)),1.);
}
