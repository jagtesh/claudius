// Blender's shader nodes in Metal, plus the surface description every material fills in.
// The maths of the nodes is adapted from Cycles, (c) Blender Foundation and contributors, Apache License 2.0 (LICENSES/Apache-2.0.txt): rewritten for Metal and shortened.
#pragma once
#include <metal_stdlib>
using namespace metal;
struct Mesh { uint nt, pos, nrm, idx, mat, pad0, pad1, pad2; float4 bb0, bb1; uint at[40]; };        // byte offsets into the geometry buffer / 4
struct Inst { float4 m[3]; float4 inv[3]; float4 prev[3]; float4 col; float4 tint; float age, glow, rnd; uint mesh; uint mask, kind, group, pad; float4 sway; };
struct MatRef { uint fn, k, flags, pad; };                                            // flags: 1 cut-out, 2 glass, 4 may let light through
struct Tex { texture2d<float> t; };
struct Hit {
    float3 P, Po, N, Ng, I; float3 Pw[5], Pj[5]; float2 b[5]; float3 bT, bB; float eps;   // 0 here, 1-2 pixel footprint, 3-4 bump offsets
    float4 im[3]; uint3 vi; float dist, raylen; bool back, camera, shadow, diffuse, lite; uint mat; float area;
    device const Inst* in; device const Mesh* me; device const uint* geo; device const Tex* tex; float3 tu, tv; };
struct Mat { float3 diff, lucent, through, emit, F0, N; float rough, specw, coat, coatr, sheen; float3 refr; float ior, refrr; };
constant uint HUGE_OFF = 0xffffffffu;
constexpr sampler sRep(filter::linear, mip_filter::linear, address::repeat, max_anisotropy(8));
constexpr sampler sExt(filter::linear, mip_filter::linear, address::clamp_to_edge, max_anisotropy(8));
// ---- hashes
#define rotl(x, k) (((x) << (k)) | ((x) >> (32 - (k))))
#define FINAL(a, b, c) { c ^= b; c -= rotl(b, 14); a ^= c; a -= rotl(c, 11); b ^= a; b -= rotl(a, 25); c ^= b; c -= rotl(b, 16); a ^= c; a -= rotl(c, 4); b ^= a; b -= rotl(a, 14); c ^= b; c -= rotl(b, 24); }
#define MIXH(a, b, c) { a -= c; a ^= rotl(c, 4); c += b; b -= a; b ^= rotl(a, 6); a += c; c -= b; c ^= rotl(b, 8); b += a; a -= c; a ^= rotl(c, 16); c += b; b -= a; b ^= rotl(a, 19); a += c; c -= b; c ^= rotl(b, 4); b += a; }
static inline uint hash1(uint x) { uint a, b, c; a = b = c = 0xdeadbeefu + (1u << 2) + 13u; a += x; FINAL(a, b, c); return c; }
static inline uint hash2(uint x, uint y) { uint a, b, c; a = b = c = 0xdeadbeefu + (2u << 2) + 13u; b += y; a += x; FINAL(a, b, c); return c; }
static inline uint hash3(uint x, uint y, uint z) { uint a, b, c; a = b = c = 0xdeadbeefu + (3u << 2) + 13u; c += z; b += y; a += x; FINAL(a, b, c); return c; }
static inline uint hash4(uint x, uint y, uint z, uint w) { uint a, b, c; a = b = c = 0xdeadbeefu + (4u << 2) + 13u; a += x; b += y; c += z; MIXH(a, b, c); a += w; FINAL(a, b, c); return c; }
static inline float hf(uint h) { return float(h) / 4294967295.f; }
static inline float hf1(float a) { return hf(hash1(as_type<uint>(a))); }
static inline float hf2(float a, float b) { return hf(hash2(as_type<uint>(a), as_type<uint>(b))); }
static inline float hf3(float3 p) { return hf(hash3(as_type<uint>(p.x), as_type<uint>(p.y), as_type<uint>(p.z))); }
static inline float hf4(float3 p, float w) { return hf(hash4(as_type<uint>(p.x), as_type<uint>(p.y), as_type<uint>(p.z), as_type<uint>(w))); }
// ---- Perlin noise
static inline float ng3(uint h, float x, float y, float z) { h &= 15; float u = h < 8 ? x : y; float vt = (h == 12 || h == 14) ? x : z; float v = h < 4 ? y : vt; return ((h & 1) ? -u : u) + ((h & 2) ? -v : v); }
static inline float ng2(uint h, float x, float y) { h &= 7; float u = h < 4 ? x : y; float v = 2.f * (h < 4 ? y : x); return ((h & 1) ? -u : u) + ((h & 2) ? -v : v); }
static inline float qf(float t) { return t * t * t * (t * (t * 6.f - 15.f) + 10.f); }
static float sn3(float3 p) { p = fmod(p, 100000.f); float3 fl = floor(p); int3 X = int3(fl); float3 f = p - fl; float u = qf(f.x), v = qf(f.y), w = qf(f.z); uint3 A = uint3(X), B = uint3(X + 1);
    float r = mix(mix(mix(ng3(hash3(A.x, A.y, A.z), f.x, f.y, f.z), ng3(hash3(B.x, A.y, A.z), f.x - 1, f.y, f.z), u), mix(ng3(hash3(A.x, B.y, A.z), f.x, f.y - 1, f.z), ng3(hash3(B.x, B.y, A.z), f.x - 1, f.y - 1, f.z), u), v),
                  mix(mix(ng3(hash3(A.x, A.y, B.z), f.x, f.y, f.z - 1), ng3(hash3(B.x, A.y, B.z), f.x - 1, f.y, f.z - 1), u), mix(ng3(hash3(A.x, B.y, B.z), f.x, f.y - 1, f.z - 1), ng3(hash3(B.x, B.y, B.z), f.x - 1, f.y - 1, f.z - 1), u), v), w); return r * .9820f; }
static float sn2(float2 p) { p = fmod(p, 100000.f); float2 fl = floor(p); int2 X = int2(fl); float2 f = p - fl; float u = qf(f.x), v = qf(f.y); uint2 A = uint2(X), B = uint2(X + 1);
    return mix(mix(ng2(hash2(A.x, A.y), f.x, f.y), ng2(hash2(B.x, A.y), f.x - 1, f.y), u), mix(ng2(hash2(A.x, B.y), f.x, f.y - 1), ng2(hash2(B.x, B.y), f.x - 1, f.y - 1), u), v) * .6616f; }
static float fbm3(float3 p, float det, float ro, float lac) { float fs = 1, amp = 1, mx = 0, s = 0; det = clamp(det, 0.f, 15.f); int n = int(det); for (int i = 0; i <= n; i++) { s += sn3(fs * p) * amp; mx += amp; amp *= max(ro, 0.f); fs *= lac; }
    float r = det - floor(det); if (r > 0) { float s2 = s + sn3(fs * p) * amp; return mix(.5f * s / mx + .5f, .5f * s2 / (mx + amp) + .5f, r); } return .5f * s / mx + .5f; }
static float fbm2(float2 p, float det, float ro, float lac) { float fs = 1, amp = 1, mx = 0, s = 0; det = clamp(det, 0.f, 15.f); int n = int(det); for (int i = 0; i <= n; i++) { s += sn2(fs * p) * amp; mx += amp; amp *= max(ro, 0.f); fs *= lac; }
    float r = det - floor(det); if (r > 0) { float s2 = s + sn2(fs * p) * amp; return mix(.5f * s / mx + .5f, .5f * s2 / (mx + amp) + .5f, r); } return .5f * s / mx + .5f; }
static inline float3 ro3(float s) { return 100.f + float3(hf2(s, 0), hf2(s, 1), hf2(s, 2)) * 100.f; }
static inline float2 ro2(float s) { return 100.f + float2(hf2(s, 0), hf2(s, 1)) * 100.f; }
__attribute__((noinline)) static float noise3(float3 p, float sc, float det, float ro, float lac, float dis) { p *= sc; if (dis != 0) p += float3(sn3(p + ro3(0)), sn3(p + ro3(1)), sn3(p + ro3(2))) * dis; return fbm3(p, det, ro, lac); }
__attribute__((noinline)) static float3 noise3c(float3 p, float sc, float det, float ro, float lac, float dis) { p *= sc; if (dis != 0) p += float3(sn3(p + ro3(0)), sn3(p + ro3(1)), sn3(p + ro3(2))) * dis; return float3(fbm3(p, det, ro, lac), fbm3(p + ro3(3), det, ro, lac), fbm3(p + ro3(4), det, ro, lac)); }
__attribute__((noinline)) static float noise2(float3 q, float sc, float det, float ro, float lac, float dis) { float2 p = q.xy * sc; if (dis != 0) p += float2(sn2(p + ro2(0)), sn2(p + ro2(1))) * dis; return fbm2(p, det, ro, lac); }
__attribute__((noinline)) static float3 noise2c(float3 q, float sc, float det, float ro, float lac, float dis) { float2 p = q.xy * sc; if (dis != 0) p += float2(sn2(p + ro2(0)), sn2(p + ro2(1))) * dis; return float3(fbm2(p, det, ro, lac), fbm2(p + ro2(2), det, ro, lac), fbm2(p + ro2(3), det, ro, lac)); }
static inline float3 pcg3(int3 q) { uint3 v = uint3(q) * 1664525u + 1013904223u; v.x += v.y * v.z; v.y += v.z * v.x; v.z += v.x * v.y; v = uint3(int3(v) ^ (int3(v) >> 16)); v.x += v.y * v.z; v.y += v.z * v.x; v.z += v.x * v.y; return float3(v & 0x7fffffffu) * (1.f / 2147483647.f); }
__attribute__((noinline)) static float4 voro3(float3 p, float sc, float rnd) { p *= sc; float3 c = floor(p), f = p - c; float md = 1e9; float3 col = 0; rnd = saturate(rnd);
    for (int k = -1; k <= 1; k++) for (int j = -1; j <= 1; j++) for (int i = -1; i <= 1; i++) { float3 o = float3(i, j, k); float3 h = pcg3(int3(c) + int3(i, j, k)); float d = distance(o + h * rnd, f); if (d < md) { md = d; col = h; } } return float4(col, md); }
static float wave(float3 p, float sc, float dis, float det, float ds, float dr, float ph) { p *= sc; p = (p + .000001f) * .999999f; float n = p.x * 20.f + ph; if (dis != 0) n += dis * (fbm3(p * ds, det, dr, 2.f) * 2.f - 1.f); return .5f + .5f * sin(n - 1.57079632f); }
// ---- colour and vector helpers
static inline float lumi(float3 c) { return dot(c, float3(.2126729f, .7151522f, .0721750f)); }
static inline float avg(float3 v) { return (v.x + v.y + v.z) / 3.f; }
static float3 rgb2hsv(float3 c) { float mx = max3(c.x, c.y, c.z), mn = min3(c.x, c.y, c.z), d = mx - mn; float h = 0, s = mx != 0 ? d / mx : 0; if (s != 0) { float3 q = (mx - c) / d; h = c.x == mx ? q.z - q.y : c.y == mx ? 2.f + q.x - q.z : 4.f + q.y - q.x; h /= 6.f; if (h < 0) h += 1; } return float3(h, s, mx); }
static float3 hsv2rgb(float3 c) { float h = c.x, s = c.y, v = c.z; if (s == 0) return v; if (h == 1) h = 0; h *= 6; float i = floor(h), f = h - i, p = v * (1 - s), q = v * (1 - s * f), t = v * (1 - s * (1 - f)); return i == 0 ? float3(v, t, p) : i == 1 ? float3(q, v, p) : i == 2 ? float3(p, v, t) : i == 3 ? float3(p, q, v) : i == 4 ? float3(t, p, v) : float3(v, p, q); }
static float3 hsvn(float hu, float sa, float va, float fac, float3 c) { float3 h = rgb2hsv(c); h.x = fract(h.x + hu + .5f); h.y = saturate(h.y * sa); h.z *= va; return max(mix(c, hsv2rgb(h), fac), 0.f); }
static inline float3 gam(float3 c, float g) { return select(c, pow(max(c, 1e-20f), g), c > 0.f); }
static inline float spw(float a, float b) { return a < 0 && b != floor(b) ? 0 : (a == 0 && b < 0 ? 0 : (a < 0 ? (fmod(fabs(b), 2.f) == 1.f ? -1.f : 1.f) * pow(-a, b) : pow(a, b))); }
static inline float sdv(float a, float b) { return b != 0 ? a / b : 0; }
static inline float3 sdv(float3 a, float3 b) { return select(a / b, float3(0), b == 0.f); }
static inline float mrl(float v, float a, float b, float c, float d) { return a != b ? c + (v - a) / (b - a) * (d - c) : 0.f; }
static inline float mrc(float v, float a, float b, float c, float d) { float r = mrl(v, a, b, c, d); return c > d ? clamp(r, d, c) : clamp(r, c, d); }
static inline float sst(float a, float b, float v) { float t = saturate((v - a) / (b - a)); return a == b ? (v < a ? 0.f : 1.f) : t * t * (3 - 2 * t); }
static inline float mrs(float v, float a, float b, float c, float d) { float t = a > b ? 1.f - sst(b, a, v) : sst(a, b, v); return a != b ? c + t * (d - c) : 0.f; }
static inline float smin(float a, float b, float c) { if (c != 0) { float h = max(c - fabs(a - b), 0.f) / c; return min(a, b) - h * h * h * c * (1.f / 6.f); } return min(a, b); }
static float fresd(float c, float eta) { c = fabs(c); float g = eta * eta - 1 + c * c; if (g > 0) { g = sqrt(g); float A = (g - c) / (g + c), B = (c * (g + c) - 1) / (c * (g - c) + 1); return .5f * A * A * (1 + B * B); } return 1; }
static inline float lwF(thread const Hit& h, float bl, float3 N) { float e = max(1.f - bl, 1e-5f); return fresd(dot(h.I, N), h.back ? e : 1.f / e); }
static inline float lwA(thread const Hit& h, float bl, float3 N) { float f = fabs(dot(h.I, N)); if (bl != .5f) { bl = clamp(bl, 0.f, 1.f - 1e-5f); bl = bl < .5f ? 2.f * bl : .5f / (1.f - bl); f = pow(f, bl); } return 1.f - f; }
static inline float3 rot3(float3 v, float3 a, float3 b, float3 c) { return float3(dot(a, v), dot(b, v), dot(c, v)); }
// ---- mesh data
static inline float2 uvat(thread const Hit& h, uint s, int c) { uint o = h.me->at[s]; if (o == HUGE_OFF) return 0; device const packed_float2* a = (device const packed_float2*)(h.geo + o); float2 u0 = a[h.vi.x], u1 = a[h.vi.y], u2 = a[h.vi.z]; float2 b = h.b[c]; return u0 + (u1 - u0) * b.x + (u2 - u0) * b.y; }
static inline float4 attr(thread const Hit& h, uint s, int c) { uint o = h.me->at[s]; if (o == HUGE_OFF) return float4(0, 0, 0, 0); device const half4* a = (device const half4*)(h.geo + o); float4 u0 = float4(a[h.vi.x]), u1 = float4(a[h.vi.y]), u2 = float4(a[h.vi.z]); float2 b = h.b[c]; return u0 + (u1 - u0) * b.x + (u2 - u0) * b.y; }
static inline float3 gen(thread const Hit& h, int c) { float3 a = h.me->bb0.xyz, d = max(h.me->bb1.xyz - a, 1e-6f); return (h.Pj[c] - a) / d; }
static inline float3 objN(thread const Hit& h) { return normalize(float3(dot(float3(h.in->m[0].x, h.in->m[1].x, h.in->m[2].x), h.N), dot(float3(h.in->m[0].y, h.in->m[1].y, h.in->m[2].y), h.N), dot(float3(h.in->m[0].z, h.in->m[1].z, h.in->m[2].z), h.N))); }
// ---- pictures
static inline float4 ts(thread const Hit& h, uint id, float2 uv, float2 gx, float2 gy, bool rep) { uv.y = 1 - uv.y; gx.y = -gx.y; gy.y = -gy.y; return rep ? h.tex[id].t.sample(sRep, uv, gradient2d(gx, gy)) : h.tex[id].t.sample(sExt, uv, gradient2d(gx, gy)); }
static inline float4 tflat(thread const Hit& h, uint id, float3 p, float3 dx, float3 dy, bool rep) { return ts(h, id, p.xy, dx.xy, dy.xy, rep); }
__attribute__((noinline)) static float4 tbox(thread const Hit& h, uint id, float3 p, float3 dx, float3 dy, float bl, bool rep) {
    float3 s = objN(h), N = fabs(s); N /= (N.x + N.y + N.z); float3 w = 0; float lim = .5f * (1 + bl);
    if (N.x > lim * (N.x + N.y) && N.x > lim * (N.x + N.z)) w.x = 1; else if (N.y > lim * (N.x + N.y) && N.y > lim * (N.y + N.z)) w.y = 1; else if (N.z > lim * (N.x + N.z) && N.z > lim * (N.y + N.z)) w.z = 1;
    else if (bl > 0) { if (N.z < (1 - lim) * (N.y + N.x)) { w.x = saturate((N.x / (N.x + N.y) - .5f * (1 - bl)) / bl); w.y = 1 - w.x; } else if (N.x < (1 - lim) * (N.y + N.z)) { w.y = saturate((N.y / (N.y + N.z) - .5f * (1 - bl)) / bl); w.z = 1 - w.y; } else if (N.y < (1 - lim) * (N.x + N.z)) { w.x = saturate((N.x / (N.x + N.z) - .5f * (1 - bl)) / bl); w.z = 1 - w.x; }
        else w = ((2 - lim) * N + (lim - 1)) / (2 * lim - 1); } else w.x = 1;
    float4 r = 0; if (w.x > 0) r += w.x * ts(h, id, float2(s.x < 0 ? 1 - p.y : p.y, p.z), dx.yz, dy.yz, rep); if (w.y > 0) r += w.y * ts(h, id, float2(s.y > 0 ? 1 - p.x : p.x, p.z), dx.xz, dy.xz, rep); if (w.z > 0) r += w.z * ts(h, id, float2(s.z > 0 ? 1 - p.y : p.y, p.x), float2(dx.y, dx.x), float2(dy.y, dy.x), rep); return r; }
// ---- normals
static inline float3 nmap(thread const Hit& h, float3 c, float st) { if (h.lite || dot(h.tu, h.tu) == 0) return h.N; float3 n = c * 2 - 1; n.xy *= 1; float3 t = normalize(h.tu - h.N * dot(h.N, h.tu)); float3 b = cross(h.N, t) * (dot(cross(h.N, t), h.tv) < 0 ? -1.f : 1.f); float3 q = normalize(t * n.x + b * n.y + h.N * max(n.z, .02f)); return st == 1 ? q : normalize(mix(h.N, q, max(st, 0.f))); }
static inline float3 bumpn(thread const Hit& h, float c, float x, float y, float st, float di, float3 N) { if (length_squared(N) < 1e-8f) N = h.N; float3 sg = (x - c) * h.bT + (y - c) * h.bB; float3 q = normalize(h.eps * N - di * sg); st = max(st, 0.f); float3 r = normalize(st * q + (1 - st) * N); return all(isfinite(r)) ? r : N; }
// ---- closures, gathered into one surface
static inline void m_diff(thread Mat& m, float3 w, float3 c, float3 N) { m.diff += w * c; m.N += N * lumi(w); }
static inline void m_lucent(thread Mat& m, float3 w, float3 c, float3 N) { m.lucent += w * c; }
static inline void m_spec(thread Mat& m, float3 w, float3 F0, float r, float3 N) { float k = lumi(w) * max(lumi(F0), .02f); m.F0 += w * F0; m.rough += r * k; m.specw += k; m.N += N * lumi(w); }
static inline void m_glass(thread Mat& m, float3 w, float3 c, float r, float ior, float3 N) { m.refr += w * c; m.refrr = r; m.ior = ior; m.N += N * lumi(w); }
static inline void m_prin(thread Mat& m, float3 w, float3 base, float metal, float rough, float ior, float alpha, float3 N, float sss, float spec, float3 stint, float trans, float coat, float coatr, float sheen, float shr, float3 shtint, float3 em, float es) {
    m.through += w * (1 - saturate(alpha)); w *= saturate(alpha); base = max(base, 0.f); metal = saturate(metal); trans = saturate(trans); float f = (ior - 1) / (ior + 1); f *= f * 2 * max(spec, 0.f); float3 F0 = mix(min(float3(f) * stint, 1.f), min(base, 1.f), metal);
    m.diff += w * base * (1 - metal) * (1 - trans); if (trans > 0) { m.refr += w * base * (1 - metal) * trans; m.refrr = rough; m.ior = ior; } m_spec(m, w, F0, saturate(rough), N); m.coat = max(m.coat, coat * lumi(w)); m.coatr = coatr; m.sheen += sheen * lumi(w) * lumi(shtint); m.emit += w * em * es; }
