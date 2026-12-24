//! A few words on the screen.
use crate::rt::UiV; use std::collections::HashMap;
const PX: f32 = 96.; pub struct Text { px: Vec<u8>, g: HashMap<char, ([f32; 4], fontdue::Metrics)> } const W: usize = 1024;
impl Text {
    pub fn new() -> Text { let f = fontdue::Font::from_bytes(include_bytes!("../assets/font.ttf") as &[u8], fontdue::FontSettings::default()).unwrap(); let mut px = vec![0u8; W * W]; let mut g = HashMap::new(); let (mut x, mut y, mut row) = (2, 2, 0);
        for c in (32u8..127).map(|c| c as char) { let (m, b) = f.rasterize(c, PX); if x + m.width + 3 > W { x = 2; y += row + 3; row = 0 } for r in 0..m.height { px[(y + r) * W + x..(y + r) * W + x + m.width].copy_from_slice(&b[r * m.width..(r + 1) * m.width]) } let w = W as f32; g.insert(c, ([x as f32 / w, y as f32 / w, (x + m.width) as f32 / w, (y + m.height) as f32 / w], m)); x += m.width + 3; row = row.max(m.height) } Text { px, g } }
    pub fn atlas(&self) -> (u32, u32, &[u8]) { (W as u32, W as u32, &self.px) }
    fn width(&self, s: &str, z: f32) -> f32 { s.chars().filter_map(|c| self.g.get(&c)).map(|g| g.1.advance_width).sum::<f32>() * z / PX }
}
pub struct Ui { pub v: Vec<UiV>, w: f32, h: f32, s: f32 }
impl Ui {
    pub fn new(w: f32, h: f32, s: f32) -> Ui { Ui { v: vec![], w, h, s } }
    fn quad(&mut self, x: f32, y: f32, w: f32, h: f32, uv: [f32; 4], c: [f32; 4]) { let p = |a: f32, b: f32, u: f32, v: f32| UiV { p: [a / self.w * 2. - 1., 1. - b / self.h * 2.], uv: [u, v], c }; let q = [p(x, y, uv[0], uv[1]), p(x + w, y, uv[2], uv[1]), p(x + w, y + h, uv[2], uv[3]), p(x, y + h, uv[0], uv[3])]; self.v.extend([q[0], q[1], q[2], q[0], q[2], q[3]]) }
    pub fn shade(&mut self, a: f32) { let (w, h) = (self.w, self.h); self.quad(0., 0., w, h, [-1.; 4], [0., 0., 0., a]) }
    pub fn dot(&mut self, a: f32) { let r = 1.5 * self.s; let (w, h) = (self.w, self.h); self.quad(w / 2. - r, h / 2. - r, r * 2., r * 2., [-1.; 4], [1., 1., 1., a]) }
    fn run(&mut self, t: &Text, s: &str, mut x: f32, y: f32, z: f32, c: [f32; 4]) { for ch in s.chars() { if let Some((uv, m)) = t.g.get(&ch) { let k = z / PX; if m.width > 0 { self.quad(x + m.xmin as f32 * k, y - (m.height as f32 + m.ymin as f32) * k, m.width as f32 * k, m.height as f32 * k, *uv, c) } x += m.advance_width * k } } }
    pub fn text(&mut self, t: &Text, s: &str, x: f32, y: f32, z: f32, c: [f32; 4], mid: bool) { let mut z = z * self.s; let mut w = t.width(s, z); if w > self.w * 0.94 { z *= self.w * 0.94 / w; w = self.w * 0.94 } let x = self.w * x - if mid { w / 2. } else { 0. }; let y = self.h * y; let o = (z * 0.05).max(1.); self.run(t, s, x + o, y + o, z, [0., 0., 0., c[3] * 0.55]); self.run(t, s, x, y, z, c) }
    pub fn key(&mut self, t: &Text, k: &str, s: &str, x: f32, y: f32, a: f32) { let z = 20. * self.s; let b = z * 1.7; let w = b + z * 0.6 + t.width(s, z); let x0 = self.w * x - w / 2.; let y0 = self.h * y; self.quad(x0 - z * 0.5, y0 - z * 1.35, w + z * 1.1, b + z * 0.35, [-1.; 4], [0., 0., 0., 0.42 * a]); self.quad(x0 - z * 0.1, y0 - z * 1.17, b, b, [-1.; 4], [1., 1., 1., 0.95 * a]); let kw = t.width(k, z); self.run(t, k, x0 - z * 0.1 + (b - kw) / 2., y0, z, [0.05, 0.05, 0.05, a]); self.run(t, s, x0 + b + z * 0.4, y0, z, [1., 1., 1., a]) }
}
