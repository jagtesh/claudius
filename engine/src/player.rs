//! The man: walking, sitting, the door, and where his legs are.
use crate::world::World; use glam::*; use std::f32::consts::*;
pub const PIVOT: Vec2 = Vec2::new(0.4575, -0.1665); pub const CHAIR: Vec2 = Vec2::new(-1.75, -4.15);
const RADIUS: f32 = 0.21; const OPEN: f32 = 97.2 * PI / 180.; const SEAT_YAW: f32 = 8. * PI / 180.;
#[derive(Default, Clone, Copy)] pub struct Input { pub walk: Vec2, pub run: bool, pub look: Vec2, pub use_: bool }
#[derive(Clone, Copy, PartialEq)] pub enum Event { Step { surface: u8, run: bool }, Latch, DoorMove, DoorShut, Stand, Sit }
#[derive(Clone, Copy, PartialEq)] pub enum Prompt { None, Open, Close, Sit, Stand }
struct Leg { hip: Vec3, knee: Vec3, ankle: Vec3, ball: Vec3, l1: f32, l2: f32, a1: f32, a2: f32 }
pub struct Player { pub pos: Vec2, pub yaw: f32, pub pitch: f32, pub vel: Vec2, pub z: f32, pub sit: f32, pub sitting: bool, pub door: f32, pub door_to: f32, body_yaw: f32, phase: f32, amp: f32, last: i32, legs: [Leg; 2], pub feet: [Vec3; 2], pub caps: [Vec4; 14], pub bones: [Mat4; 11], arms: [Vec3; 2], t: f32, from: Vec2, crouch: f32 }
fn turn(a: f32, b: f32) -> f32 { let d = (b - a).rem_euclid(TAU); if d > PI { d - TAU } else { d } }
fn ease(t: f32) -> f32 { let t = t.clamp(0., 1.); t * t * (3. - 2. * t) }
impl Player {
    pub fn new(w: &World) -> Player {
        let leg = |s: &str| { let (hip, knee, ankle, ball) = (w.joint(&format!("{s}_hip")), w.joint(&format!("{s}_lowleg")), w.joint(&format!("{s}_foot")), w.joint(&format!("{s}_ball"))); let (a, b) = (knee - hip, ankle - knee); Leg { hip, knee, ankle, ball, l1: a.yz().length(), l2: b.yz().length(), a1: a.y.atan2(-a.z), a2: b.y.atan2(-b.z) } };
        Player { pos: CHAIR, yaw: SEAT_YAW, pitch: -0.42, vel: Vec2::ZERO, z: 0., sit: 1., sitting: true, door: 0., door_to: 0., body_yaw: SEAT_YAW, phase: 0., amp: 0., last: 0, legs: [leg("l"), leg("r")], feet: [Vec3::ZERO; 2], caps: [Vec4::ZERO; 14], bones: [Mat4::IDENTITY; 11], arms: [w.joint("l_uparm_twist0_proc"), w.joint("r_uparm_twist0_proc")], t: 0., from: CHAIR, crouch: 0. }
    }
    pub fn door_open(&self) -> f32 { ease(self.door) }
    pub fn door_angle(&self) -> f32 { ease(self.door) * OPEN }
    pub fn indoors(&self) -> bool { self.pos.y < -0.08 }
    fn surface(&self) -> u8 { let p = self.pos; if p.y < 0. { if p.x > -3. && p.x < -1.02 && p.y > -4.25 && p.y < -1.15 { 1 } else { 0 } } else if p.y < 3.6 && p.x.abs() < 4. { 2 } else { 3 } }
    fn leaf_push(&self, p: Vec2, r: f32) -> Option<Vec2> { // the door leaf as a thick line
        let a = PI + self.door_angle(); let d = vec2(a.cos(), a.sin()); let n = d.perp() * -0.0; let q = p - PIVOT - n; let t = q.dot(d).clamp(0., 0.9); let v = q - d * t; let l = v.length(); let r = r + 0.025; if l < r { Some(if l > 1e-4 { v / l * (r - l) } else { d.perp() * r }) } else { None } }
    pub fn prompt(&self) -> Prompt {
        if self.sitting { return Prompt::Stand } let f = vec2(-self.yaw.sin(), self.yaw.cos()); let near = |p: Vec2, r: f32, c: f32| { let d = p - self.pos; d.length() < r && (d.length() < 0.45 || d.normalize().dot(f) > c) };
        let a = PI + self.door_angle(); let mid = PIVOT + vec2(a.cos(), a.sin()) * 0.5; if near(mid, 1.55, 0.55) || (self.door_to > 0.5 && near(vec2(0., -0.1), 1.2, 0.6)) { return if self.door_to > 0.5 { Prompt::Close } else { Prompt::Open } }
        if near(CHAIR, 1.35, 0.4) { Prompt::Sit } else { Prompt::None }
    }
    pub fn update(&mut self, w: &World, i: &Input, dt: f32, ev: &mut Vec<Event>) {
        self.t += dt; self.yaw -= i.look.x; self.pitch = (self.pitch - i.look.y).clamp(-1.45, 1.45);
        if i.use_ { match self.prompt() { Prompt::Open => { self.door_to = 1.; ev.push(Event::Latch); ev.push(Event::DoorMove) } Prompt::Close => { self.door_to = 0.; ev.push(Event::DoorMove) } Prompt::Sit => { self.sitting = true; self.from = self.pos; self.vel = Vec2::ZERO; ev.push(Event::Sit) } Prompt::Stand => { self.sitting = false; ev.push(Event::Stand) } _ => {} } }
        else if self.sitting && self.sit > 0.99 && i.walk.y > 0. { self.sitting = false; ev.push(Event::Stand) }
        // chair
        let out = CHAIR + vec2(-SEAT_YAW.sin(), SEAT_YAW.cos()) * 0.62; let was = self.sit;
        if self.sitting { self.sit = (self.sit + dt / 1.3).min(1.) } else { self.sit = (self.sit - dt / 1.5).max(0.) }
        if self.sit > 0. || was > 0. {
            let k = ease(self.sit); self.pos = if self.sitting { self.from.lerp(out, ease(self.sit * 2.5)).lerp(CHAIR, ease((self.sit - 0.3) / 0.7)) } else { self.from = out; out.lerp(CHAIR, k) };
            self.vel = Vec2::ZERO; self.body_yaw += turn(self.body_yaw, SEAT_YAW) * (1. - (-dt * 5.).exp()); if self.sitting && self.sit < 1. { self.yaw += turn(self.yaw, SEAT_YAW) * (1. - (-dt * 4.).exp()) }
        } else {
            let (s, c) = self.yaw.sin_cos(); let dir = i.walk.clamp_length_max(1.); let sp = if i.run { 3.1 } else { 1.4 } * if dir.y < 0. { 0.75 } else { 1. }; let want = vec2(c * dir.x - s * dir.y, s * dir.x + c * dir.y) * sp;
            self.vel += (want - self.vel) * (1. - (-dt * 9.).exp()); if self.vel.length() < 0.01 { self.vel = Vec2::ZERO }
            let old = self.pos; let n = (self.vel.length() * dt / 0.05).ceil().max(1.) as i32;
            for _ in 0..n { self.pos += self.vel * dt / n as f32; self.pos = w.push(self.pos, RADIUS); if let Some(v) = self.leaf_push(self.pos, RADIUS) { self.pos = w.push(self.pos + v, RADIUS) } }
            if w.clear(self.pos) < RADIUS * 0.55 { self.pos = old } let real = (self.pos - old) / dt.max(1e-4); if real.length() < self.vel.length() { self.vel = self.vel.lerp(real, 0.5) }
            self.body_yaw += turn(self.body_yaw, self.yaw) * (1. - (-dt * if self.vel.length() > 0.2 { 7. } else if turn(self.body_yaw, self.yaw).abs() > 0.8 { 4. } else { 0. }).exp());
        }
        // door: waits for him to be out of its way
        if (self.door - self.door_to).abs() > 1e-4 { let old = self.door; self.door = if self.door_to > self.door { (self.door + dt / 1.5).min(1.) } else { (self.door - dt / 1.5).max(0.) };
            // he steps back out of the swing, straight away from the hinge; the door waits while it would touch him
            let q = self.pos - PIVOT; let ahead = q.y < -0.02 && q.length() < 0.93 + RADIUS && q.x < 0.25;
            if self.door_to > 0.5 && ahead { let away = (q.normalize() + vec2(-0.25, -0.35)).normalize(); self.pos = w.push(self.pos + away * dt * 1.7, RADIUS); self.vel = Vec2::ZERO }
            if self.leaf_push(self.pos, RADIUS - 0.03).is_some() { self.door = old }
            if self.door == 0. { ev.push(Event::DoorShut) } }
        // steps
        let v = self.vel.length(); let step = 0.42 + 0.22 * v.min(3.2); let a = (v / 0.7).min(1.); self.amp += (a - self.amp) * (1. - (-dt * 8.).exp()); self.phase += v * dt / (2. * step);
        let k = (self.phase * 2.).floor() as i32; if k != self.last { self.last = k; if v > 0.25 { ev.push(Event::Step { surface: self.surface(), run: v > 2.1 }) } } if v < 0.02 { self.phase += turn(self.phase * TAU, ((self.phase * 2.).round() / 2.) * TAU) / TAU * (1. - (-dt * 5.).exp()) }
        let g = w.ground(self.pos); self.z += (g - self.z) * (1. - (-dt * 13.).exp()); self.crouch = 0.; self.pose(w, step);
    }
    /// legs by two-bone inverse kinematics in the body's own side view, then blended with the seated pose
    fn pose(&mut self, w: &World, step: f32) {
        let (s, c) = self.body_yaw.sin_cos(); let fwd = vec2(-s, c); let side = vec2(c, s); let sit = ease(self.sit); let run = ((self.vel.length() - 1.6) / 1.4).clamp(0., 1.);
        let vf = self.vel.dot(fwd) / self.vel.length().max(1e-3); let vs = self.vel.dot(side) / self.vel.length().max(1e-3); let hip_h = self.legs[0].hip.z; let bob = -0.022 * self.amp * (0.5 + 0.5 * (self.phase * 2. * TAU).cos()) - run * 0.03;
        let hip = (hip_h - 0.012 + bob) * (1. - sit) + 0.53 * sit; let back = Vec2::ZERO; let base = Mat4::from_translation((self.pos + back).extend(self.z)) * Mat4::from_rotation_z(self.body_yaw); self.bones[0] = base * Mat4::from_translation(vec3(0., 0., hip - hip_h)) * Mat4::from_rotation_x(0.36 * sit);
        for k in 0..2 {
            let l = &self.legs[k]; let p = (self.phase + 0.5 * k as f32).rem_euclid(1.); let st = 0.6 - 0.12 * run; let (y, lift, pitch) = if p < st { let u = p / st; (0.5 - u, 0., if u < 0.15 { 0.25 * (1. - u / 0.15) } else if u > 0.7 { -(u - 0.7) / 0.3 * 0.5 } else { 0. }) } else { let u = (p - st) / (1. - st); (-0.5 + ease(u), (u * PI).sin() * (0.07 + 0.12 * run), -0.5 * (1. - u) * (1. - u) + 0.25 * u * u) };
            let travel = 2. * step * st * self.amp; let (dy, dx) = (y * travel * vf, y * travel * vs); let pitch = pitch * self.amp * vf;
            let fw = self.pos + fwd * dy + side * (dx + l.hip.x); let gz = (w.ground(fw) - self.z).clamp(-0.2, 0.2) * (1. - sit);
            let ay = (dy + l.ankle.y * 0.5) * (1. - sit) + 0.47 * sit; let az = (l.ankle.z + lift * self.amp + gz + (-pitch).max(0.) * 0.11) * (1. - sit) + l.ankle.z * sit;
            let d = vec2(ay - l.hip.y, az - hip); let mut dl = d.length(); let max = (l.l1 + l.l2) * 0.999; if dl > max { dl = max } let dir = d.y.atan2(d.x); let ca = ((l.l1 * l.l1 + dl * dl - l.l2 * l.l2) / (2. * l.l1 * dl)).clamp(-1., 1.).acos(); let th = dir + ca; // knee in front
            let kn = vec2(l.hip.y, hip) + vec2(th.cos(), th.sin()) * l.l1; let an = vec2(l.hip.y, hip) + d.normalize() * dl; let sh = an - kn; let a1 = th.cos().atan2(-th.sin()); let a2 = sh.x.atan2(-sh.y); let roll = Mat4::from_translation(vec3(l.hip.x, 0., hip)) * Mat4::from_rotation_y(-(dx / hip).clamp(-0.6, 0.6)) * Mat4::from_translation(vec3(-l.hip.x, 0., -hip)); let spread = if k == 0 { -0.05 } else { 0.05 } * sit;
            let bone = |at: Vec2, rest: Vec3, a: f32, x: f32| base * roll * Mat4::from_translation(vec3(rest.x + x, at.x, at.y)) * Mat4::from_rotation_x(a) * Mat4::from_translation(-rest);
            let b = 1 + k * 3; self.bones[b] = bone(vec2(l.hip.y, hip), l.hip, a1 - l.a1, 0.); self.bones[b + 1] = bone(kn, l.knee, a2 - l.a2, spread * 0.6); self.bones[b + 2] = bone(an, l.ankle, pitch, spread); let ball = self.bones[b + 2].transform_point3(l.ball); let toe = if pitch < 0. { 0. } else { pitch };
            self.bones[7 + k] = Mat4::from_translation(ball) * Mat4::from_rotation_z(self.body_yaw) * Mat4::from_rotation_x(toe) * Mat4::from_translation(-l.ball); let (h, kk, a) = (self.bones[b].transform_point3(l.hip), self.bones[b].transform_point3(l.knee), self.bones[b + 1].transform_point3(l.ankle));
            self.feet[k] = (a + ball) * 0.5; let q = k * 4; self.caps[q] = h.extend(0.085); self.caps[q + 1] = kk.extend(0.); self.caps[q + 2] = kk.extend(0.058); self.caps[q + 3] = a.extend(0.);
        }
        for k in 0..2 { let a = self.arms[k]; let sw = (self.phase * TAU).cos() * if k == 0 { -0.42 } else { 0.42 } * self.amp * (1. + run) * vf.abs().max(0.3) + sit * 0.5; self.bones[9 + k] = self.bones[0] * Mat4::from_translation(a) * Mat4::from_rotation_x(sw) * Mat4::from_translation(-a) }
        let up = |x: f32, y: f32, z: f32| (self.pos + side * x + fwd * y).extend(self.z + hip + z); let sw = (self.phase * TAU).cos() * 0.16 * self.amp;
        self.caps[8] = up(0., 0., 0.05).extend(0.155); self.caps[9] = up(0., 0.01, 0.42).extend(0.); self.caps[10] = up(0., 0.03, 0.70).extend(0.10); self.caps[11] = up(0., 0.03, 0.76).extend(0.); self.caps[12] = up(-0.24, 0., 0.46).extend(0.048); self.caps[13] = up(-0.27, sw, -0.10).extend(0.);
    }
    pub fn eye(&self) -> (Vec3, Vec3, Vec3) {
        let sit = ease(self.sit); let lean = (self.sit * PI).sin() * if self.sit > 0. && self.sit < 1. { 1. } else { 0. }; let b = (self.phase * 2. * TAU).cos(); let sway = (self.phase * TAU).sin(); let br = (self.t * 1.5).sin() * 0.0025; let run = (self.vel.length() / 1.4).clamp(1., 1.7);
        let h = 1.68 * (1. - sit) + 1.13 * sit - lean * 0.06 - 0.017 * run * self.amp * (0.5 + 0.5 * b) + br; let (s, c) = self.body_yaw.sin_cos(); let fw = vec2(-s, c); let sd = vec2(c, s);
        let look = self.pitch.min(0.).abs(); let p = self.pos + fw * (0.09 + 0.14 * look + lean * 0.22 - sit * 0.02) + sd * sway * 0.010 * self.amp; let (sy, cy) = self.yaw.sin_cos(); let pt = self.pitch - lean * 0.12 + b * 0.0016 * self.amp; let (sp, cp) = pt.sin_cos(); let f = vec3(-sy * cp, cy * cp, sp);
        let r = vec3(cy, sy, 0.); let up = r.cross(f); let roll = sway * 0.0028 * self.amp; (p.extend(self.z + h), f, up * roll.cos() + r * roll.sin()) }
}
#[cfg(test)] mod tests {
    use super::*;
    fn go(p: &mut Player, w: &World, to: Vec2, secs: f32, run: bool) -> bool { let mut e = vec![]; let mut t = 0.; while t < secs { let d = to - p.pos; if d.length() < 0.15 { return true } p.yaw = (-d.x).atan2(d.y); p.update(w, &Input { walk: Vec2::Y, run, ..Default::default() }, 1. / 60., &mut e); assert!(w.clear(p.pos) > 0.08 || p.sit > 0., "inside something at {:?}", p.pos); t += 1. / 60. } false }
    fn press(p: &mut Player, w: &World, secs: f32) { let mut e = vec![]; p.update(w, &Input { use_: true, ..Default::default() }, 1. / 60., &mut e); for _ in 0..(secs * 60.) as i32 { p.update(w, &Input::default(), 1. / 60., &mut e) } }
    #[test] fn out_and_back() {
        let w = World::load(); let mut p = Player::new(&w); assert!(p.prompt() == Prompt::Stand); press(&mut p, &w, 2.); assert!(p.sit == 0., "standing"); println!("up at {:?} clear {}", p.pos, w.clear(p.pos));
        for q in [vec2(-0.85, -2.7), vec2(-0.25, -1.3)] { assert!(go(&mut p, &w, q, 6., false), "way to the door, stuck at {:?}", p.pos) }
        assert!(!go(&mut p, &w, vec2(0., 1.), 3., false) && p.pos.y < -0.3, "a closed door stops him, he is at {:?}", p.pos);
        p.yaw = 0.; assert!(p.prompt() == Prompt::Open); press(&mut p, &w, 2.); assert!(p.door > 0.99, "door opened: {} at {:?}", p.door, p.pos);
        for q in [vec2(-0.1, -0.9), vec2(-0.05, 0.6), vec2(-0.35, 3.5), vec2(-1.3, 7.4), vec2(3., 9.), vec2(-2., 13.)] { assert!(go(&mut p, &w, q, 9., true), "way out, stuck at {:?} for {q:?}", p.pos) } assert!((p.z - w.ground(p.pos)).abs() < 0.05);
        assert!(!go(&mut p, &w, vec2(-2., 30.), 8., true) && p.pos.y < 17.4, "the fence stops him: {:?}", p.pos); assert!(!go(&mut p, &w, vec2(30., 9.), 8., true) && p.pos.x < 8.3, "side fence: {:?}", p.pos);
        for q in [vec2(0., 9.), vec2(-0.05, 1.2), vec2(-0.1, -0.9), vec2(-0.85, -2.7), vec2(-1.55, -3.3)] { assert!(go(&mut p, &w, q, 12., true), "way back, stuck at {:?} for {q:?}", p.pos) }
        p.yaw = (-(CHAIR - p.pos).x).atan2((CHAIR - p.pos).y); assert!(p.prompt() == Prompt::Sit); press(&mut p, &w, 2.); assert!(p.sit > 0.99); let (e, ..) = p.eye(); assert!((e.z - 1.13).abs() < 0.03);
        let mut e = vec![]; for _ in 0..300 { p.update(&w, &Input { walk: Vec2::Y, ..Default::default() }, 1. / 60., &mut e) } for b in &p.bones { assert!(b.is_finite()) }
    }
}
