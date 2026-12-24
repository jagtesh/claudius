//! The level and its walking map: "where can I walk", "how high is the ground", "how does it sound".
use crate::level::*; use glam::*;
pub struct World { pub l: Level, /** the nearest place to the start where one can stand */ pub stand: Vec2, walk: Vec<f32>, sound: Vec<u8>, height: Vec<f32>, w: usize, h: usize, wo: Vec2, cell: f32 }
fn edt(f: &mut [f32], n: usize, stride: usize, at: usize) { // squared distance transform along one line
    let g: Vec<f32> = (0..n).map(|i| f[at + i * stride]).collect(); let (mut v, mut z, mut k) = (vec![0usize; n], vec![0f32; n + 1], 0); z[0] = f32::MIN; z[1] = f32::MAX;
    for q in 1..n { loop { let p = v[k]; let s = ((g[q] + (q * q) as f32) - (g[p] + (p * p) as f32)) / (2 * (q - p)) as f32; if s <= z[k] && k > 0 { k -= 1; continue } k += 1; v[k] = q; z[k] = s; z[k + 1] = f32::MAX; break } }
    k = 0; for q in 0..n { while z[k + 1] < q as f32 { k += 1 } let d = q as f32 - v[k] as f32; f[at + q * stride] = d * d + g[v[k]] }
}
impl World {
    pub fn load() -> World {
        let b = std::fs::read(folder().join("walk.bin")).unwrap_or_else(|e| { eprintln!("walk.bin: {e}"); std::process::exit(1) }); let k = u32::from_le_bytes(b[..4].try_into().unwrap()) as usize; let q: serde_json::Value = serde_json::from_slice(&b[4..4 + k]).unwrap(); let f = |s: &str| q[s].as_f64().unwrap() as f32; let (w, h) = (f("w") as usize, f("h") as usize); let n = w * h; let b = &b[4 + k..];
        let l = Level::load(); let s = &q["start"]; let stand = vec2(s[0].as_f64().unwrap() as f32, s[1].as_f64().unwrap() as f32); let mut o = World::new(l, w, h, f("cell"), vec2(f("x0"), f("y0")), &b[..n], b[n..2 * n].to_vec(), b[2 * n..6 * n].chunks_exact(4).map(|c| f32::from_le_bytes(c.try_into().unwrap())).collect()); o.stand = stand; o
    }
    pub fn new(l: Level, w: usize, h: usize, cell: f32, wo: Vec2, blocked: &[u8], sound: Vec<u8>, height: Vec<f32>) -> World {
        let mut walk: Vec<f32> = blocked.iter().map(|&b| if b > 0 { 0. } else { 1e7 }).collect(); for x in 0..w { edt(&mut walk, h, w, x) } for y in 0..h { edt(&mut walk, w, 1, y * w) } for v in &mut walk { *v = v.sqrt() * cell } World { stand: vec2(l.start.at[0], l.start.at[1]), l, walk, sound, height, w, h, wo, cell }
    }
    fn at(&self, f: &[f32], p: Vec2) -> f32 {
        let q = ((p - self.wo) / self.cell - 0.5).clamp(Vec2::ZERO, vec2(self.w as f32 - 1.01, self.h as f32 - 1.01)); let (x, y) = (q.x as usize, q.y as usize); let (a, b) = (q.x.fract(), q.y.fract()); let g = |x: usize, y: usize| f[y * self.w + x];
        (g(x, y) * (1. - a) + g(x + 1, y) * a) * (1. - b) + (g(x, y + 1) * (1. - a) + g(x + 1, y + 1) * a) * b
    }
    /// distance to the nearest solid thing
    pub fn clear(&self, p: Vec2) -> f32 { self.at(&self.walk, p) }
    pub fn ground(&self, p: Vec2) -> f32 { self.at(&self.height, p) }
    /// 0 wood, 1 carpet, 2 stone, 3 grass
    pub fn surface(&self, p: Vec2) -> u8 { let q = ((p - self.wo) / self.cell).clamp(Vec2::ZERO, vec2(self.w as f32 - 1., self.h as f32 - 1.)); self.sound[q.y as usize * self.w + q.x as usize] }
    pub fn push(&self, mut p: Vec2, r: f32) -> Vec2 {
        for _ in 0..6 { let d = self.clear(p); if d >= r { break } let e = 0.03; let g = vec2(self.clear(p + Vec2::X * e) - self.clear(p - Vec2::X * e), self.clear(p + Vec2::Y * e) - self.clear(p - Vec2::Y * e)); if g.length() < 1e-5 { break } p += g.normalize() * (r - d).min(0.05) }
        p
    }
}
