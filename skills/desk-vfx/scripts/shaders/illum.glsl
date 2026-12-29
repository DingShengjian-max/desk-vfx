uniform sampler3D volume;
const vec3 light = vec3(.31, .245, 1.);
const float TAU = 6.283185;

float sampleVol(vec3 p, float lod) {
    vec3 uvw = (p + vec3(448., 192., 8.)) / vec3(896., 384., 288.);
    return textureLod(volume, uvw, lod).r;
}

// Trace widening cones through occupied voxels. Near samples resolve contact,
// while coarser levels at longer distances soften the silhouettes of leaves.
float traceCone(vec3 o, vec3 d, float start, float k, float strength, int n) {
    float transmit = 1.;
    float distanceAlong = start;
    for (int i = 0; i < n; ++i) {
        float b = max(2., distanceAlong * k);
        float v = sampleVol(o + d * distanceAlong, log2(b * .5));
        transmit *= max(0., 1. - v * strength);
        if (transmit < .012 || distanceAlong > 310.) break;
        distanceAlong += b * .67;
    }
    return transmit;
}

float direct(vec3 p) {
    float k = 0.;
    for (int j = 0; j < 6; j++) {
        float a = (float(j) + .23) * TAU / 6.;
        vec3 dir = light + vec3(cos(a), sin(a), 0.) * .21;
        k += traceCone(p, dir, 2.2, .285, 2.15, 22);
    }
    return k / 6.;
}

float sky(vec3 p, float cone) {
    float k = 0.;
    for (int j = 0; j < 8; j++) {
        float a = (float(j) + .6) * TAU / 8.;
        vec3 dir = vec3(cos(a) * .73, sin(a) * .73, .71);
        k += traceCone(p, dir, 2.2, cone, 2.4, 10);
    }
    return k * .125;
}
