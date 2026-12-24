// Shared by the program and the shaders.
#pragma once
#ifdef __METAL_VERSION__
#include <metal_stdlib>
using namespace metal;
typedef packed_float3 PF3;
#else
#include <simd/simd.h>
typedef simd_float4 float4; typedef simd_float2 float2; typedef simd_uint2 uint2; typedef uint32_t uint; typedef simd_float4x4 float4x4;
#endif
struct Uni {
    float4x4 view, clip, vp, vp0;      // world to view, view to clip, both, last frame's both
    float4 eye, right, up, fwd;        // right and up are scaled so that eye + fwd + x right + y up spans the picture; eye.w = pixel angle
    float4 eye0, sun;                  // sun.w = cos of its radius
    float4 doors[8], doors0[8];        // hinge x, y, how far it is turned from where the scene has it; now and last frame
    float4 feet[2];                    // where he treads
    float2 jitter; uint2 size, outs;
    float t, t0, ev, indoors, haze, sunvis, fade, step;
    uint frame, spp, bounces, debug, reset, ninst, cacheOn, still;
};
