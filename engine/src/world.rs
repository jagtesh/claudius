//! Loads assets/world.bin and answers "where can I walk" and "how high is the ground".
use glam::*; use serde_json::Value; use std::path::PathBuf;
pub struct World { pub bytes: Vec<u8>, pub head: Value, base: usize, walk: Vec<f32>, w: usize, h: usize, wo: Vec2, cell: f32, height: Vec<f32>, nx: usize, ny: usize, hr: [f32; 4] }
/// next to the program, inside a Mac app bundle, or in the project folder
pub fn assets() -> PathBuf {
    let exe = std::env::current_exe().unwrap_or_default(); let d = exe.parent().map(|p| p.to_path_buf()).unwrap_or_default();
    [d.join("assets"), d.join("../Resources/assets"), d.join("../../assets"), PathBuf::from("assets")].into_iter().find(|p| p.join("world.bin").exists()).unwrap_or_else(|| { eprintln!("The assets folder is missing. Keep it next to the program."); std::process::exit(1) })
}
fn edt(f: &mut [f32], n: usize, stride: usize, at: usize) { // squared distance transform along one line
    let g: Vec<f32> = (0..n).map(|i| f[at + i * stride]).collect(); let (mut v, mut z, mut k) = (vec![0usize; n], vec![0f32; n + 1], 0); z[0] = f32::MIN; z[1] = f32::MAX;
    for q in 1..n { loop { let p = v[k]; let s = ((g[q] + (q * q) as f32) - (g[p] + (p * p) as f32)) / (2 * (q - p)) as f32; if s <= z[k] && k > 0 { k -= 1; continue } k += 1; v[k] = q; z[k] = s; z[k + 1] = f32::MAX; break } }
    k = 0; for q in 0..n { while z[k + 1] < q as f32 { k += 1 } let d = q as f32 - v[k] as f32; f[at + q * stride] = d * d + g[v[k]] }
}
impl World {
    pub fn load() -> World {
        let bytes = std::fs::read(assets().join("world.bin")).unwrap(); let n = u64::from_le_bytes(bytes[..8].try_into().unwrap()) as usize; let head: Value = serde_json::from_slice(&bytes[16..16 + n]).unwrap(); let base = 16 + n;
        let f = |v: &Value| v.as_f64().unwrap() as f32; let u = |v: &Value| v.as_u64().unwrap() as usize;
        let k = &head["walk"]; let (w, h, o) = (u(&k["w"]), u(&k["h"]), u(&k["o"])); let mut walk: Vec<f32> = bytes[base + o..base + o + w * h].iter().map(|&b| if b > 0 { 0. } else { 1e7 }).collect();
        for x in 0..w { edt(&mut walk, h, w, x) } for y in 0..h { edt(&mut walk, w, 1, y * w) } let cell = f(&k["cell"]); for v in &mut walk { *v = v.sqrt() * cell }
        let q = &head["height"]; let (nx, ny, ho) = (u(&q["nx"]), u(&q["ny"]), u(&q["o"])); let height = bytes[base + ho..base + ho + nx * ny * 4].chunks_exact(4).map(|c| f32::from_le_bytes(c.try_into().unwrap())).collect();
        World { wo: vec2(f(&k["x0"]), f(&k["y0"])), hr: [f(&q["x0"]), f(&q["x1"]), f(&q["y0"]), f(&q["y1"])], bytes, base, walk, w, h, cell, height, nx, ny, head }
    }
    pub fn blob(&self, o: usize, n: usize) -> &[u8] { &self.bytes[self.base + o..self.base + o + n] }
    /// distance to the nearest solid thing
    pub fn clear(&self, p: Vec2) -> f32 {
        let q = ((p - self.wo) / self.cell - 0.5).clamp(Vec2::ZERO, vec2(self.w as f32 - 2., self.h as f32 - 2.)); let (x, y) = (q.x as usize, q.y as usize); let (a, b) = (q.x.fract(), q.y.fract()); let g = |x: usize, y: usize| self.walk[y * self.w + x];
        (g(x, y) * (1. - a) + g(x + 1, y) * a) * (1. - b) + (g(x, y + 1) * (1. - a) + g(x + 1, y + 1) * a) * b
    }
    pub fn push(&self, mut p: Vec2, r: f32) -> Vec2 {
        for _ in 0..6 { let d = self.clear(p); if d >= r { break } let e = 0.03; let g = vec2(self.clear(p + Vec2::X * e) - self.clear(p - Vec2::X * e), self.clear(p + Vec2::Y * e) - self.clear(p - Vec2::Y * e)); if g.length() < 1e-5 { break } p += g.normalize() * (r - d).min(0.05) }
        p
    }
    pub fn ground(&self, p: Vec2) -> f32 {
        if p.y < 0.03 { return if p.y > -0.17 && p.x.abs() < 0.46 { 0.02 } else { 0. } }
        if p.y < 3.6 && p.x.abs() < 4. { return -0.149 }
        let u = ((p.x - self.hr[0]) / (self.hr[1] - self.hr[0]) * (self.nx - 1) as f32).clamp(0., self.nx as f32 - 1.01); let v = ((p.y - self.hr[2]) / (self.hr[3] - self.hr[2]) * (self.ny - 1) as f32).clamp(0., self.ny as f32 - 1.01);
        let (x, y, a, b) = (u as usize, v as usize, u.fract(), v.fract()); let g = |x: usize, y: usize| self.height[y * self.nx + x];
        (g(x, y) * (1. - a) + g(x + 1, y) * a) * (1. - b) + (g(x, y + 1) * (1. - a) + g(x + 1, y + 1) * a) * b
    }
    pub fn joint(&self, n: &str) -> Vec3 { let a = &self.head["joints"][n]; vec3(a[0].as_f64().unwrap() as f32, a[1].as_f64().unwrap() as f32, a[2].as_f64().unwrap() as f32) }
}
