#version 430
// Matches botany.build's interleaved 22-float layout.
layout(location = 0) in vec3 pos;
layout(location = 1) in vec3 nor;
layout(location = 2) in vec3 alb;
layout(location = 3) in vec3 uvk;
layout(location = 4) in vec3 origin;
layout(location = 5) in vec3 progress;
layout(location = 6) in vec3 bud;
layout(location = 7) in float delay;

uniform mat4 proj;
uniform sampler2D life;
uniform int axis;
uniform float time;

out vec3 wn;
out vec3 wp;
out vec3 rgb;
out vec2 uv;
out float kind;

void main() {
    vec3 p = pos;
    vec3 color = alb / 255.;
    if (uvk.z >= 3.) {
        // Root, onset and duration are shared by a shoot. Each leaf has its
        // own bud and a separate opening delay along the length of the shoot.
        float x = progress.x;
        float strength = textureLod(life, vec2((x + 400.) / 800., .5), 0.).r;
        float u = (strength - progress.y) / progress.z;
        if (u <= .003 || (delay > 0. && u <= delay + .003)) {
            gl_Position = vec4(-3., -3., 0., 1.);
            return;
        }
        float k = smoothstep(0., 1., u);
        float op = delay > 0. ? smoothstep(delay, 1. + delay * .30, u) : k;
        vec3 expand = pos - bud;
        float a = (1. - op) * .86;
        vec3 dev = expand + vec3(-a * expand.xy * .4, a * length(expand.xy));
        p = origin + (bud - origin) * k + dev * op;

        // Press the lowest tips against the table and give taller leaves
        // a little sway. The dry wood always remains anchored to the plate.
        p.z = p.z < 4. ? max(.22, 4. * exp((p.z - 4.) * .25)) : p.z;
        float w = (p.z - origin.z) * .018;
        p += w * vec3(.99 * sin(3.5*time + .048*x) + .38 * cos(.023*x + 2.6*time),
                      .56 * sin(3.0*time + .041*x), .45 * sin(2.2*time + .046*x));
        p.z = max(.18, p.z);
        color *= mix(vec3(1.18, 1.14, .91), vec3(1.), k);
    }
    wn = nor;
    wp = p;
    rgb = color;
    uv = uvk.xy;
    kind = uvk.z;
    if (axis < 0) {
        gl_Position = proj * vec4(p, 1.);
    } else {
        // Orthographic voxel passes use the same deformation as the beauty pass.
        vec3 v = ((p + vec3(448., 192., 8.)) / vec3(896., 384., 288.)) * 2. - 1.;
        vec2 a = axis == 0 ? v.xy : (axis == 1 ? v.xz : v.yz);
        gl_Position = vec4(a, 0., 1.);
    }
}
