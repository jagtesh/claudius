//! The one who walks: walking, sitting, doors, and where the legs are.
use crate::{level, world::World}; use glam::*; use std::f32::consts::*;
#[derive(Default, Clone, Copy)] pub struct Input { pub walk: Vec2, pub run: bool, pub look: Vec2, pub use_: bool }
#[derive(Clone, Copy, PartialEq)] pub enum Event { Step { surface: u8, run: bool }, Latch, DoorMove, DoorShut, Stand, Sit }
#[derive(Clone, Copy, PartialEq, Debug)] pub enum Prompt { None, Open(usize), Close(usize), Sit(usize), Stand }
struct Leg { hip: Vec3, knee: Vec3, ankle: Vec3, ball: Vec3, l1: f32, l2: f32, a1: f32, a2: f32 }
/// a door: k = share of the way it is open, to = where it goes
#[derive(Clone)] pub struct Door { pub k: f32, pub to: f32, hinge: Vec2, closed: f32, open: f32, posed: f32, width: f32 }
impl Door {
    fn of(d: &level::Door) -> Door { Door { k: 0., to: 0., hinge: d.hinge.into(), closed: d.closed.to_radians(), open: d.open.to_radians(), posed: d.posed.to_radians(), width: d.width } }
    pub fn share(&self) -> f32 { ease(self.k) }
    pub fn moving(&self) -> bool { (self.k - self.to).abs() > 1e-4 }
    /// for the picture: hinge, and how far it is turned from where the scene has it
    pub fn turned(&self) -> Vec4 { vec4(self.hinge.x, self.hinge.y, self.share() * self.open - self.posed, self.share()) }
    fn leaf(&self) -> Vec2 { Vec2::from_angle(self.closed + self.share() * self.open) }
    /// how far to step back so that the leaf does not touch a man at p
    fn push(&self, p: Vec2, r: f32) -> Option<Vec2> { let d = self.leaf(); let q = p - self.hinge; let v = q - d * q.dot(d).clamp(0., self.width); let l = v.length(); let r = r + 0.025; if l < r { Some(if l > 1e-4 { v / l * (r - l) } else { d.perp() * r }) } else { None } }
    /// in the way of the opening door: the way out of it, away from the hinge
    fn dodge(&self, p: Vec2, r: f32) -> Option<Vec2> { let e = Vec2::from_angle(self.closed); let side = e.perp() * self.open.signum(); let q = p - self.hinge; if q.dot(side) > 0.02 && q.length() < self.width + 0.03 + r && q.dot(e) > -0.25 { Some((q.normalize() + e * 0.25 + side * 0.35).normalize()) } else { None } }
}
pub struct Player { pub pos: Vec2, pub yaw: f32, pub pitch: f32, pub vel: Vec2, pub z: f32, pub sit: f32, pub sitting: bool, pub seat: usize, pub doors: Vec<Door>, body: level::Body, seats: Vec<(Vec2, f32)>, body_yaw: f32, phase: f32, amp: f32, last: i32, legs: [Leg; 2], pub feet: [Vec3; 2], pub bones: [Mat4; 11], arms: [Vec3; 2], t: f32, from: Vec2 }
/// the joints of a grown man, for games without a character of their own (his feet still press down the grass)
const MAN: [(&str, [f32; 3]); 10] = [("l_hip", [-0.085, 0., 0.963]), ("r_hip", [0.085, 0., 0.963]), ("l_lowleg", [-0.09, 0.065, 0.535]), ("r_lowleg", [0.09, 0.065, 0.535]), ("l_foot", [-0.086, 0.022, 0.102]), ("r_foot", [0.086, 0.022, 0.102]), ("l_ball", [-0.116, 0.161, 0.047]), ("r_ball", [0.116, 0.161, 0.047]), ("l_uparm_twist0_proc", [-0.18, 0.016, 1.424]), ("r_uparm_twist0_proc", [0.18, 0.016, 1.424])];
fn turn(a: f32, b: f32) -> f32 { let d = (b - a).rem_euclid(TAU); if d > PI { d - TAU } else { d } }
fn ease(t: f32) -> f32 { let t = t.clamp(0., 1.); t * t * (3. - 2. * t) }
impl Player {
    pub fn new(w: &World) -> Player {
        let l = &w.l; let joint = |n: &str| Vec3::from(*l.joints.get(n).unwrap_or_else(|| &MAN.iter().find(|m| m.0 == n).unwrap().1));
        let leg = |s: &str| { let (hip, knee, ankle, ball) = (joint(&format!("{s}_hip")), joint(&format!("{s}_lowleg")), joint(&format!("{s}_foot")), joint(&format!("{s}_ball"))); let (a, b) = (knee - hip, ankle - knee); Leg { hip, knee, ankle, ball, l1: a.yz().length(), l2: b.yz().length(), a1: a.y.atan2(-a.z), a2: b.y.atan2(-b.z) } };
        let pos = vec2(l.start.at[0], l.start.at[1]); let yaw = l.start.facing.to_radians(); let sitting = l.start.seat.is_some(); let pos = if sitting { pos } else { w.push(if w.clear(pos) < 0.05 { w.stand } else { pos }, l.player.radius) };
        Player { pos, yaw, pitch: l.start.pitch.to_radians(), vel: Vec2::ZERO, z: w.ground(pos), sit: sitting as i32 as f32, sitting, seat: l.start.seat.unwrap_or(0), doors: l.doors.iter().map(Door::of).collect(), body: l.player.clone(), seats: l.seats.iter().map(|s| (s.at.into(), s.facing.to_radians())).collect(), body_yaw: yaw, phase: 0., amp: 0., last: 0, legs: [leg("l"), leg("r")], feet: [Vec3::ZERO; 2], bones: [Mat4::IDENTITY; 11], arms: [joint("l_uparm_twist0_proc"), joint("r_uparm_twist0_proc")], t: 0., from: pos }
    }
    /// what the use key would do here
    pub fn prompt(&self) -> Prompt {
        if self.sitting { return Prompt::Stand } let f = vec2(-self.yaw.sin(), self.yaw.cos()); let near = |p: Vec2, r: f32, c: f32| { let d = p - self.pos; if d.length() < r && (d.length() < 0.45 || d.normalize().dot(f) > c) { d.length() } else { f32::MAX } }; let mut best = (f32::MAX, Prompt::None);
        for (i, d) in self.doors.iter().enumerate() { let open = d.to > 0.5; let mut s = near(d.hinge + d.leaf() * d.width * 0.55, 1.55, 0.55); if open { s = s.min(near(d.hinge + Vec2::from_angle(d.closed) * d.width * 0.5, 1.2, 0.6)) } if s < best.0 { best = (s, if open { Prompt::Close(i) } else { Prompt::Open(i) }) } }
        if best.1 == Prompt::None { for (i, s) in self.seats.iter().enumerate() { let d = near(s.0, 1.35, 0.4); if d < best.0 { best = (d, Prompt::Sit(i)) } } } best.1
    }
    /// steps out of the way of every door leaf
    fn clear_doors(&self, w: &World, mut p: Vec2, r: f32) -> Vec2 { for d in &self.doors { if let Some(v) = d.push(p, r) { p = w.push(p + v, r) } } p }
    pub fn update(&mut self, w: &World, i: &Input, dt: f32, ev: &mut Vec<Event>) {
        self.t += dt; self.yaw -= i.look.x; self.pitch = (self.pitch - i.look.y).clamp(-1.45, 1.45);
        if i.use_ { match self.prompt() { Prompt::Open(i) => { self.doors[i].to = 1.; ev.push(Event::Latch); ev.push(Event::DoorMove) } Prompt::Close(i) => { self.doors[i].to = 0.; ev.push(Event::DoorMove) } Prompt::Sit(i) => { self.sitting = true; self.seat = i; self.from = self.pos; self.vel = Vec2::ZERO; ev.push(Event::Sit) } Prompt::Stand => { self.sitting = false; ev.push(Event::Stand) } _ => {} } }
        else if self.sitting && self.sit > 0.99 && i.walk.y > 0. { self.sitting = false; ev.push(Event::Stand) }
        let (radius, was) = (self.body.radius, self.sit);
        if self.sitting { self.sit = (self.sit + dt / 1.3).min(1.) } else { self.sit = (self.sit - dt / 1.5).max(0.) }
        if self.sit > 0. || was > 0. {
            let (chair, facing) = self.seats[self.seat]; let out = chair + vec2(-facing.sin(), facing.cos()) * 0.62; let k = ease(self.sit); self.pos = if self.sitting { self.from.lerp(out, ease(self.sit * 2.5)).lerp(chair, ease((self.sit - 0.3) / 0.7)) } else { self.from = out; out.lerp(chair, k) };
            self.vel = Vec2::ZERO; self.body_yaw += turn(self.body_yaw, facing) * (1. - (-dt * 5.).exp()); if self.sitting && self.sit < 1. { self.yaw += turn(self.yaw, facing) * (1. - (-dt * 4.).exp()) }
        } else {
            let (s, c) = self.yaw.sin_cos(); let dir = i.walk.clamp_length_max(1.); let sp = if i.run { self.body.run } else { self.body.walk } * if dir.y < 0. { 0.75 } else { 1. }; let want = vec2(c * dir.x - s * dir.y, s * dir.x + c * dir.y) * sp;
            self.vel += (want - self.vel) * (1. - (-dt * 9.).exp()); if self.vel.length() < 0.01 { self.vel = Vec2::ZERO }
            let old = self.pos; let n = (self.vel.length() * dt / 0.05).ceil().max(1.) as i32;
            for _ in 0..n { self.pos += self.vel * dt / n as f32; self.pos = w.push(self.pos, radius); self.pos = self.clear_doors(w, self.pos, radius) }
            if w.clear(self.pos) < radius * 0.55 { self.pos = old } let real = (self.pos - old) / dt.max(1e-4); if real.length() < self.vel.length() { self.vel = self.vel.lerp(real, 0.5) }
            self.body_yaw += turn(self.body_yaw, self.yaw) * (1. - (-dt * if self.vel.length() > 0.2 { 7. } else if turn(self.body_yaw, self.yaw).abs() > 0.8 { 4. } else { 0. }).exp());
        }
        // doors: one steps back out of the swing, and the door waits while it would touch
        for k in 0..self.doors.len() { if !self.doors[k].moving() { continue } let d = &mut self.doors[k]; let old = d.k; d.k = if d.to > d.k { (d.k + dt / 1.5).min(1.) } else { (d.k - dt / 1.5).max(0.) };
            if d.to > 0.5 { if let Some(v) = d.dodge(self.pos, radius) { self.pos = w.push(self.pos + v * dt * 1.7, radius); self.vel = Vec2::ZERO } }
            if d.push(self.pos, radius - 0.03).is_some() { d.k = old } if d.k == 0. { ev.push(Event::DoorShut) } }
        // steps
        let v = self.vel.length(); let step = 0.42 + 0.22 * v.min(3.2); let a = (v / 0.7).min(1.); self.amp += (a - self.amp) * (1. - (-dt * 8.).exp()); self.phase += v * dt / (2. * step);
        let k = (self.phase * 2.).floor() as i32; if k != self.last { self.last = k; if v > 0.25 { ev.push(Event::Step { surface: w.surface(self.pos), run: v > 2.1 }) } } if v < 0.02 { self.phase += turn(self.phase * TAU, ((self.phase * 2.).round() / 2.) * TAU) / TAU * (1. - (-dt * 5.).exp()) }
        let g = w.ground(self.pos); self.z += (g - self.z) * (1. - (-dt * 13.).exp()); self.pose(w, step);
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
            self.bones[7 + k] = Mat4::from_translation(ball) * Mat4::from_rotation_z(self.body_yaw) * Mat4::from_rotation_x(toe) * Mat4::from_translation(-l.ball); let a = self.bones[b + 1].transform_point3(l.ankle);
            self.feet[k] = (a + ball) * 0.5;
        }
        for k in 0..2 { let a = self.arms[k]; let sw = (self.phase * TAU).cos() * if k == 0 { -0.42 } else { 0.42 } * self.amp * (1. + run) * vf.abs().max(0.3) + sit * 0.5; self.bones[9 + k] = self.bones[0] * Mat4::from_translation(a) * Mat4::from_rotation_x(sw) * Mat4::from_translation(-a) }
    }
    pub fn eye(&self) -> (Vec3, Vec3, Vec3) {
        let sit = ease(self.sit); let lean = (self.sit * PI).sin() * if self.sit > 0. && self.sit < 1. { 1. } else { 0. }; let b = (self.phase * 2. * TAU).cos(); let sway = (self.phase * TAU).sin(); let br = (self.t * 1.5).sin() * 0.0025; let run = (self.vel.length() / 1.4).clamp(1., 1.7);
        let h = self.body.eye * (1. - sit) + self.body.seated_eye * sit - lean * 0.06 - 0.017 * run * self.amp * (0.5 + 0.5 * b) + br; let (s, c) = self.body_yaw.sin_cos(); let fw = vec2(-s, c); let sd = vec2(c, s);
        let look = self.pitch.min(0.).abs(); let p = self.pos + fw * (0.09 + 0.14 * look + lean * 0.22 - sit * 0.02) + sd * sway * 0.010 * self.amp; let (sy, cy) = self.yaw.sin_cos(); let pt = self.pitch - lean * 0.12 + b * 0.0016 * self.amp; let (sp, cp) = pt.sin_cos(); let f = vec3(-sy * cp, cy * cp, sp);
        let r = vec3(cy, sy, 0.); let up = r.cross(f); let roll = sway * 0.0028 * self.amp; (p.extend(self.z + h), f, up * roll.cos() + r * roll.sin()) }
}
#[cfg(test)] mod tests {
    use super::*;
    /// two rooms with a wall between them and a door in it, turned a quarter each time: nothing may depend on the compass
    #[test] fn doors_and_seats_in_every_direction() {
        for q in 0..4 { for open in [95f32, -95.] {
            let a = q as f32 * 90.; let r = Vec2::from_angle(a.to_radians()); let at = |x: f32, y: f32| r.rotate(vec2(x, y)); let l: level::Level = serde_json::from_value(serde_json::json!({ "title": "", "hello": "", "start": { "at": at(0., -2.).to_array(), "facing": a, "pitch": 0, "seat": null }, "player": { "eye": 1.68, "seated_eye": 1.13, "walk": 1.4, "run": 3.1, "radius": 0.21, "view": 82 },
                "seats": [{ "at": at(-1.5, -2.5).to_array(), "facing": a }], "doors": [{ "name": "door", "hinge": at(0.45, 0.).to_array(), "closed": 180. + a, "open": open, "posed": 0, "width": 0.9 }], "rooms": [], "outside": {}, "openings": [], "sun": [0, 0, 1], "sun_angle": 0.01, "sound": { "birds": false, "crickets": false, "clock": false }, "views": [], "checks": [], "joints": {} })).unwrap();
            let (n, c) = (200usize, 0.04f32); let wo = Vec2::splat(-4.); let block: Vec<u8> = (0..n * n).map(|i| { let p = vec2(r.x, -r.y).rotate(wo + vec2((i % n) as f32 + 0.5, (i / n) as f32 + 0.5) * c); ((p.y.abs() < 0.06 && p.x.abs() > 0.47) || p.abs().max_element() > 3.8) as u8 }).collect(); let w = World::new(l, n, n, c, wo, &block, vec![0; n * n], vec![0.; n * n]);
            let mut p = Player::new(&w); let mut e = vec![]; let mut go = |p: &mut Player, to: Vec2, secs: f32| { let mut t = 0.; while t < secs { let d = to - p.pos; if d.length() < 0.15 { return true } p.yaw = (-d.x).atan2(d.y); p.update(&w, &Input { walk: Vec2::Y, ..Default::default() }, 1. / 60., &mut e); t += 1. / 60. } false }; let mut e2 = vec![]; let mut press = |p: &mut Player| { p.update(&w, &Input { use_: true, ..Default::default() }, 1. / 60., &mut e2); for _ in 0..150 { p.update(&w, &Input::default(), 1. / 60., &mut e2) } };
            assert!(!go(&mut p, at(0., 1.5), 4.), "shut {a} {open}"); p.yaw = a.to_radians(); assert_eq!(p.prompt(), Prompt::Open(0)); press(&mut p); assert!(p.doors[0].k > 0.99, "opens {a} {open}: {}", p.doors[0].k);
            assert!(go(&mut p, at(-0.05, -0.9), 4.) && go(&mut p, at(-0.05, 0.9), 4.) && go(&mut p, at(-0.1, 2.), 4.), "through {a} {open}: {}", p.pos); assert!(go(&mut p, at(-0.05, 0.9), 4.) && go(&mut p, at(-0.1, -1.4), 4.) && go(&mut p, at(-1.3, -1.7), 4.));
            let d = at(-1.5, -2.5) - p.pos; p.yaw = (-d.x).atan2(d.y); assert_eq!(p.prompt(), Prompt::Sit(0)); press(&mut p); assert!(p.sit > 0.99 && (p.eye().0.z - 1.13).abs() < 0.03); for b in &p.bones { assert!(b.is_finite()) } } }
    }
}
