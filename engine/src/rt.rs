//! What the program tells the Metal side each frame: the camera, the doors, the legs, and how his eyes have adapted.
use crate::{level::*, player::Player}; use bytemuck::*; use glam::*; use std::ffi::{c_char, c_void, CString};
#[repr(C)] #[derive(Clone, Copy, Pod, Zeroable)] pub struct UiV { pub p: [f32; 2], pub uv: [f32; 2], pub c: [f32; 4] }
#[repr(C)] #[derive(Clone, Copy, Pod, Zeroable)] struct Uni { view: Mat4, clip: Mat4, vp: Mat4, vp0: Mat4, eye: Vec4, right: Vec4, up: Vec4, fwd: Vec4, eye0: Vec4, sun: Vec4, doors: [Vec4; 8], doors0: [Vec4; 8], feet: [Vec4; 2], jitter: Vec2, size: [u32; 2], outs: [u32; 2], t: f32, t0: f32, ev: f32, indoors: f32, haze: f32, sunvis: f32, fade: f32, step: f32, frame: u32, spp: u32, bounces: u32, debug: u32, reset: u32, ninst: u32, cache_on: u32, still: u32, pad: [u32; 2] }
extern "C" {
    fn rt_new(dir: *const c_char, view: *mut c_void) -> *mut c_void; fn rt_font(r: *mut c_void, w: u32, h: u32, px: *const u8); fn rt_size(r: *mut c_void, w: u32, h: u32, s: f32); fn rt_back(r: *mut c_void, o: *mut f32);
    fn rt_draw(r: *mut c_void, u: *const Uni, bones: *const Mat4, ui: *const UiV, n: u32); fn rt_still(r: *mut c_void, u: *const Uni, bones: *const Mat4, ui: *const UiV, n: u32, px: *mut u8, ms: *mut f64, raw: i32); fn rt_linear(r: *mut c_void, px: *mut u8, raw: i32);
}
#[derive(Clone, Copy)] pub struct Cam { pub pos: Vec3, pub fwd: Vec3, pub up: Vec3, pub tx: f32, pub ty: f32 }
impl Cam {
    /// the view of the walking man, less in a narrow window
    pub fn of(p: &Player, wide: f32, w: f32, h: f32) -> Cam { let (pos, fwd, up) = p.eye(); let half = wide / 2.; let tx = half.to_radians().tan().min((half * 0.93).to_radians().tan() * w / h); Cam { pos, fwd, up, tx, ty: tx * h / w } }
}
#[derive(Clone, Copy)] pub struct Look { pub scale: f32, pub spp: u32, pub step: u32, pub haze: f32, pub debug: u32, pub fade: f32, pub test: u32 }
pub struct Rt { r: *mut c_void, level: Level, u: Uni, pub w: u32, pub h: u32, n: u32, fast: f32, slow: f32, held: f32, stir: f32, seen: u32, pub back: [f32; 5], pub fixed_ev: Option<f32> }
impl Rt { pub fn ev(&self) -> f32 { self.u.ev } }
const NEAR: f32 = 0.04;
impl Rt {
    pub fn new(level: &Level, view: *mut c_void) -> Rt { let d = CString::new(folder().to_str().unwrap()).unwrap(); let r = unsafe { rt_new(d.as_ptr(), view) }; Rt { r, level: level.clone(), u: Zeroable::zeroed(), w: 0, h: 0, n: 0, fast: 0., slow: 0., held: 0., stir: 0., seen: 0, back: [0.; 5], fixed_ev: None } }
    pub fn linear(&self, raw: bool) -> Vec<u8> { let mut v = vec![0; (self.w * self.h * 8) as usize]; unsafe { rt_linear(self.r, v.as_mut_ptr(), raw as i32) } v }
    pub fn font(&self, w: u32, h: u32, px: &[u8]) { unsafe { rt_font(self.r, w, h, px.as_ptr()) } }
    /// the picture goes blank-minded after a jump: nothing from the last frame is reused
    pub fn cut(&mut self) { self.n = 0; self.seen = 0 }
    fn halton(mut i: u32, b: u32) -> f32 { let (mut f, mut r) = (1., 0.); while i > 0 { f /= b as f32; r += f * (i % b) as f32; i /= b } r }
    fn prepare(&mut self, w: u32, h: u32, c: &Cam, p: &Player, t: f32, dt: f32, l: &Look) {
        unsafe { rt_size(self.r, w, h, l.scale); rt_back(self.r, self.back.as_mut_ptr()) } if (w, h) != (self.w, self.h) { self.n = 0; self.w = w; self.h = h } let o = self.u; let first = self.n == 0; let r = c.fwd.cross(c.up).normalize(); let up = r.cross(c.fwd);
        let view = Mat4::from_cols(vec4(r.x, up.x, -c.fwd.x, 0.), vec4(r.y, up.y, -c.fwd.y, 0.), vec4(r.z, up.z, -c.fwd.z, 0.), vec4(-r.dot(c.pos), -up.dot(c.pos), c.fwd.dot(c.pos), 1.)); let clip = Mat4::from_cols(vec4(1. / c.tx, 0., 0., 0.), vec4(0., 1. / c.ty, 0., 0.), vec4(0., 0., 0., -1.), vec4(0., 0., NEAR, 0.)); let vp = clip * view;
        // the eye: a quick part and a slow part, both following the brightness of what he looks at (the film's own rule)
        // the place sets the level; a look around counts about half, a glance into the dark a third, a door full of daylight almost fully
        let ss = |a: f32, b: f32, x: f32| { let t = ((x - a) / (b - a)).clamp(0., 1.); t * t * (3. - 2. * t) }; let far = self.level.outside(c.pos); let out = self.level.outside.exposure; let room = self.level.room(c.pos).or_else(|| self.level.rooms.iter().min_by_key(|r| { let q = (Vec3::from(r.min) - c.pos).max(c.pos - Vec3::from(r.max)).max(Vec3::ZERO); (q.length() * 1000.) as i64 })).and_then(|r| r.exposure);
        let place = match (room, out) { (Some(a), Some(b)) => a + (b - a) * ss(-0.5, 1.1, far), (Some(a), None) if far < 0. => a, (None, Some(b)) if far >= 0. => b, _ => self.back[0] };   // without a usual brightness the eye simply follows what it sees
        if self.back[0].is_finite() && self.n > 1 { let d = self.back[0] - place; let d = if d < 0. { 0.46 * d } else { d - 0.5 * (d / 0.9).tanh() }; if self.seen < 24 { self.held = 0. } else { self.held += (d - self.held) * (1. - (-dt / 6.).exp()) } let x = place + d - 0.7 * (0.5 * (d - self.held) / 0.7).tanh();
            if self.seen < 24 { self.fast = x; self.slow = x; self.seen += 1 } else { let f = |a: f32, up: f32, dn: f32| { let d = x - a; let g = 0.3 + 0.7 * ss(0.6, 2., d.abs()); a + d * (1. - (-dt * g / if d > 0. { up } else { dn }).exp()) }; self.fast = f(self.fast, 0.22, 0.45); self.slow = f(self.slow, 1.5, 1.7).clamp(x - 1.6, x + 1.2) } }
        let x = 0.45 * self.fast + 0.55 * self.slow; let ev = self.fixed_ev.unwrap_or((0.2f32 / 1.5).log2() - 0.9 * (x - 1.5f32.log2())); let inn = ((-far + 0.35) / 0.9).clamp(0., 1.); let k = if first { 1. } else { 1. - (-dt / 2.2).exp() };
        self.stir = if first { 3. } else if p.doors.iter().any(|d| d.moving()) { 2. } else { (self.stir - dt).max(0.) };
        let mut doors = [Vec4::ZERO; 8]; for (a, d) in doors.iter_mut().zip(&p.doors) { *a = d.turned() } let i = self.n % 64 + 1; let sun = Vec3::from(self.level.sun).normalize();
        self.u = Uni { view, clip, vp, vp0: if first { vp } else { o.vp }, eye: c.pos.extend(2. * c.tx / w as f32), right: (r * c.tx).extend(0.), up: (up * c.ty).extend(0.), fwd: c.fwd.extend(0.), eye0: if first { c.pos.extend(0.) } else { o.eye }, sun: sun.extend((self.level.sun_angle / 2.).cos()), doors, doors0: if first { doors } else { o.doors }, feet: p.feet.map(|f| (f - vec3(0., 0., 0.055)).extend(0.)),
            jitter: vec2(Self::halton(i, 2) - 0.5, Self::halton(i, 3) - 0.5), t, t0: if first { t } else { o.t }, ev, indoors: o.indoors + (inn - o.indoors) * k, haze: l.haze, sunvis: o.sunvis + (self.back[1] - o.sunvis) * if self.n < 4 { 1. } else { 0.35 }, fade: l.fade, step: l.step as f32, spp: l.spp, bounces: if self.stir > 0. { 3 } else { 2 }, debug: l.debug, reset: first as u32, cache_on: 1, still: l.test, ..Zeroable::zeroed() }; self.n += 1;
    }
    pub fn draw(&mut self, w: u32, h: u32, c: &Cam, p: &Player, t: f32, dt: f32, l: &Look, ui: &[UiV]) { self.prepare(w, h, c, p, t, dt, l); unsafe { rt_draw(self.r, &self.u, p.bones.as_ptr(), ui.as_ptr(), ui.len() as u32) } }
    pub fn still(&mut self, w: u32, h: u32, c: &Cam, p: &Player, t: f32, dt: f32, l: &Look, ui: &[UiV], px: Option<&mut Vec<u8>>, ms: &mut [f64; 6]) { self.prepare(w, h, c, p, t, dt, l); let q = match px { Some(v) => { v.resize((w * h * 4) as usize, 0); v.as_mut_ptr() } None => std::ptr::null_mut() }; unsafe { rt_still(self.r, &self.u, p.bones.as_ptr(), ui.as_ptr(), ui.len() as u32, q, ms.as_mut_ptr(), (l.debug == 2) as i32) } }
}
