#version 430
layout(binding = 0, r8) writeonly uniform image3D field;
in vec3 wp;
out vec4 color;

void main() {
    // One texel covers two model units along each axis.
    ivec3 p = ivec3((wp + vec3(448., 192., 8.)) * .5);
    if (all(greaterThanEqual(p, ivec3(0))) && all(lessThan(p, imageSize(field)))) {
        imageStore(field, p, vec4(1.));
    }
    color = vec4(0.);
}
