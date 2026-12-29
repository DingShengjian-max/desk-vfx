#version 430
#include "illum.glsl"

uniform sampler2D barkTex;
uniform vec3 eye;
uniform float exposure;
uniform int look;

in vec3 wn;
in vec3 wp;
in vec3 rgb;
in vec2 uv;
in float kind;
out vec4 color;

float hash2(vec2 p2) {
    vec3 p = fract(p2.xyx * vec3(.11369, .13787, .09987));
    p += dot(p, p.yzx + 19.19);
    return fract((p.x + p.y) * p.z);
}

float noise2D(vec2 x) {
    vec2 f = fract(x);
    vec2 q = f * f * (3. - 2. * f);
    vec2 i = floor(x);
    return mix(mix(hash2(i), hash2(i + vec2(1., 0.)), q.x),
               mix(hash2(i + vec2(0., 1.)), hash2(i + vec2(1.)), q.x), q.y);
}

void main() {
    if (look >= 2) {
        vec3 face = normalize(wn);
        float edge = abs(dot(face, normalize(eye - wp)));
        float lambert = abs(dot(face, normalize(light)));
        vec3 tint = kind < 2.5 ? vec3(1., .87, .56) : vec3(.57, 1., .81);
        vec3 base = mix(vec3(.03, .10, .12), tint * .25, edge);
        vec3 line = tint * (.23 + .40 * edge + .37 * lambert);
        color = vec4(look == 2 ? line : base, 1.);
        return;
    }
    vec3 V = normalize(eye - wp);
    vec3 N = normalize(wn);
    if (dot(V, N) < 0.) N = -N;
    vec3 c = rgb;
    float trans = 0.;
    float gloss = 0.;

    if (look == 1) {
        c = vec3(.80, .78, .73);
    } else if (kind < 1.5) {
        // Bark packs brightness, lichens and two bump gradients into RGBA.
        vec4 bark = texture(barkTex, uv);
        float flake = smoothstep(.61, .91, bark.g);
        c = mix(c, vec3(.76, .74, .681), flake * .82);
        c *= .43 + 1.34 * bark.r;
        c = mix(c, vec3(.333 * (c.r + c.g + c.b)), .39);
        c *= mix(vec3(.93, .86, .82), vec3(1.05, 1.11, 1.14), bark.g);
        vec3 t = normalize(cross(N, vec3(.14, .12, 1.)));
        N = normalize(N + t * (bark.b - .5) * 1.86 + cross(N, t) * (bark.a - .5) * .98);
        gloss = .033;
    } else if (kind < 2.5) {
        // End grain.
        float r = length(uv) + .07 * noise2D(uv * 7.);
        float line = pow(.5 + .5 * sin(51. * r), 4.);
        c *= 1. - .325 * line - .33 * smoothstep(.8, .99, r);
        c *= .72 + .41 * noise2D(uv * 19.);
    } else if (kind > 3.5 && kind < 7.5) {
        // Midrib, angled veins and light passing through a thin leaf.
        float x = abs(uv.x);
        float y = uv.y;
        float edge = smoothstep(.68, 1., x);
        float rib = 1. - smoothstep(.017, .075, x);
        float vein = pow(max(0., cos((y - .24 * x - .16 * x * x) * 34.)), 12.);
        float variation = noise2D(vec2(uv.x * 5., y * 8.));
        float highlight = rib * .25 + vein * .088 + edge * .10 + variation * .19;
        c *= mix(.78, 1.04, y) + highlight;
        c += vec3(.085, .064, .038) * rib;
        trans = .42;
        gloss = kind < 4.5 ? .062 : .037;
    } else if (kind > 7.5) {
        trans = .56;
        gloss = .037;
    }
    if (kind >= 2.5 && look == 0) {
        float gr = dot(c, vec3(.29, .56, .15));
        c = mix(c, vec3(gr * 1.03, gr * .978, gr * .939), .32);
        c *= vec3(.917, .859, .843);
    }

    // The same voxel field shades the tabletop and the branch itself.
    vec3 L = normalize(light);
    vec3 ambientAt = wp + N * 1.68;
    float skylight = sky(ambientAt, .91);
    float key = direct(wp + L * 1.18 + N * 1.05);
    float contact = traceCone(ambientAt, N, 2.2, .84, 1.76, 6);
    float h = smoothstep(.2, 26., wp.z);
    float NoL = dot(N, L);
    float bounce = (.7 + .3 * N.z) * (.57 + .43 * h);
    vec3 diff = vec3(1., .99, .965) * key * (.12 + .97 * max(NoL, 0.) + trans * max(-NoL, 0.));
    vec3 ambient = vec3(.86, .935, 1.) * (.06 + .56 * skylight) * bounce;
    ambient += vec3(1., .86, .68) * (.058 + .15 * max(0., -N.z)) * (.44 + .56 * h);
    float fres = pow(1. - clamp(dot(N, V), 0., 1.), 3.);
    float spec = pow(max(dot(N, normalize(V + L)), 0.), 15.) * gloss * key + fres * .033 * skylight;
    vec3 outc = (pow(c, vec3(2.18)) * (ambient + diff) + vec3(spec)) * (.57 + .43 * contact);
    outc *= exposure;
    vec3 tone = pow(max(outc, vec3(0.)), vec3(.46));
    tone -= .45 * max(vec3(0.), tone - .64);
    color = vec4(min(vec3(1.), tone * .98 + .012), 1.);
}
