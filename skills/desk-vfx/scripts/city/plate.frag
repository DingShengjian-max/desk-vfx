#common
out vec4 Out;
void main(){
    vec2 xy=gl_FragCoord.xy/res*frame;
    vec2 p=tr(sky2world,xy);
    float gap=seam(p.x);
    if(gap>0. && abs(p.y)<gap+1.25){
        vec3 c=vec3(.002,.008,.033)+vec3(.012,.028,.071)*spot(length(p)/215.);
        Out=vec4(c,1.);
        gl_FragDepth=.99999;return;
    }
    vec4 depth=vp*vec4(p,0.,1.);
    gl_FragDepth=depth.w>0.?sat(.5+.5*depth.z/depth.w):.9999;
    vec3 bg=texture(shot,tr(unzoom,xy)/frame).rgb;
    float occ=occl(vec3(p,.02),.085);
    vec3 col=bg*bg*tableLight(p)*(1.-occ*.78);
    if(t>14.){
        vec2 dp=p-cab.xy;
        vec2 k=mat2(cos(yaw),-sin(yaw),sin(yaw),cos(yaw))*dp;
        float touch=1.-smoothstep(1.,46.,cab.z);
        col*=1.-.65*touch*spot(length(k/vec2(46.,23.)));
        float down=spot(length(k/vec2(62.,43.)))*exp(-cab.z*.015)*smoothstep(1.,17.,cab.z);
        col+=aqua*down*.36;
        float horn=spot((t-19.214)/.056)+spot((t-19.438)/.089);
        vec2 e=k-vec2(51.,0.);
        e.y=abs(e.y)-18.;
        col+=vec3(1.,.81,.46)*exp(-max(0.,e.x)*.022)*spot(e.y/(9.+.17*max(e.x,0.)))*smoothstep(-4.,13.,e.x)*(.076+.67*horn)*touch;
    }
    Out=vec4(col,1.);
}
