#version 430
#include "illum.glsl"

uniform mat3 world;
out vec4 color;

void main() {
    // Inverse-project each output pixel onto the table's z=0 plane.
    vec3 a = world * vec3(gl_FragCoord.xy, 1.);
    vec3 p = vec3(a.xy / a.z, 0.);
    if (abs(p.x) > 565. || abs(p.y) > 355.) {
        color = vec4(0.);
        return;
    }
    float key = 0.;
    for (int i = 0; i < 11; i++) {
        float theta = (float(i) + .16) * TAU / 11.;
        vec3 dir = light * vec3(.73, .8, 1.) + vec3(cos(theta), sin(theta), 0.) * .154;
        key += traceCone(p, dir, .78, .211, 2.67, 30);
    }
    key /= 11.;
    float amb = sky(p, .91);
    float nearContact = traceCone(p, vec3(.04, .03, 1.), .64, 1., 2., 9);
    float luma = .038 + .669 * key + .204 * amb + .089 * nearContact;
    float k = 1. - pow(luma, .645);
    color = vec4(vec3(k), k);
}
