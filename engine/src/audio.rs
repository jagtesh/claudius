//! All sound is made here from noise and sine waves: wind, birds, crickets, the room, his steps, the door.
use crate::{level::Sound, player::Event}; use cpal::traits::*; use std::sync::{Arc, Mutex};
#[derive(Default)] pub struct Shared { pub outside: f32, pub wind: f32, pub mute: bool, pub events: Vec<Event> }
struct Rng(u32); impl Rng { fn f(&mut self) -> f32 { self.0 ^= self.0 << 13; self.0 ^= self.0 >> 17; self.0 ^= self.0 << 5; self.0 as f32 / u32::MAX as f32 * 2. - 1. } fn u(&mut self) -> f32 { self.f() * 0.5 + 0.5 } }
#[derive(Default, Clone, Copy)] struct Svf { a: f32, b: f32 } impl Svf { fn run(&mut self, x: f32, f: f32, q: f32) -> (f32, f32) { let g = (std::f32::consts::PI * f).tan(); let k = 1. / q; let v = (x - self.a * (g + k) - self.b) / (1. + g * (g + k)); let bp = g * v + self.a; self.a = g * v + bp; let lp = g * bp + self.b; self.b = g * bp + lp; (lp, bp) } }
struct Burst { t: f32, at: f32, len: f32, f: f32, q: f32, g: f32, pan: f32, tone: f32, flt: Svf } struct Bird { t: f32, notes: Vec<(f32, f32, f32, f32, f32)>, pan: f32, g: f32 }
pub struct Audio { _s: cpal::Stream, pub shared: Arc<Mutex<Shared>> }
struct Synth { on: Sound, sh: Arc<Mutex<Shared>>, r: Rng, sr: f32, n: u64, w: [Svf; 6], bursts: Vec<Burst>, birds: Vec<Bird>, next: f32, out: f32, wind: f32, vol: f32, room: [Svf; 2], tick: f32, muff: [Svf; 2], foot: bool }
impl Synth {
    fn new(on: Sound, sh: Arc<Mutex<Shared>>, sr: f32) -> Synth { Synth { on, sh, r: Rng(0x2545F491), sr, n: 0, w: [Svf::default(); 6], bursts: vec![], birds: vec![], next: 1., out: 0., wind: 0.5, vol: 0., room: [Svf::default(); 2], tick: 0., muff: [Svf::default(); 2], foot: false } }
    fn burst(&mut self, at: f32, len: f32, f: f32, q: f32, g: f32, tone: f32) { let pan = if self.foot { 0.12 } else { -0.12 }; let v = 0.85 + 0.3 * self.r.u(); self.bursts.push(Burst { t: 0., at, len, f: f * (0.9 + 0.2 * self.r.u()), q, g: g * v, pan, tone, flt: Svf::default() }) }
    fn event(&mut self, e: Event) { match e {
        Event::Step { surface, run } => { self.foot = !self.foot; let k = if run { 1.7 } else { 1. }; match surface {
            0 => { self.burst(0., 0.09, 130., 1.6, 0.9 * k, 74.); self.burst(0.002, 0.03, 1500., 0.9, 0.16 * k, 0.); self.burst(0.10, 0.06, 420., 1., 0.22 * k, 0.); if self.r.u() < 0.06 { self.burst(0.05, 0.25, 640., 25., 0.25, 0.) } }
            1 => { self.burst(0., 0.10, 105., 1.2, 0.7 * k, 60.); self.burst(0.01, 0.09, 900., 0.5, 0.05 * k, 0.) }
            2 => { self.burst(0., 0.06, 190., 1., 0.55 * k, 0.); self.burst(0., 0.05, 2600., 0.6, 0.12 * k, 0.); self.burst(0.09, 0.09, 3400., 0.6, 0.07 * k, 0.) }
            _ => { for i in 0..7 { let a = i as f32 * 0.024 + self.r.u() * 0.02; let f = 2300. + 3200. * self.r.u(); self.burst(a, 0.06, f, 0.8, 0.17 * k, 0.) } self.burst(0., 0.09, 120., 0.9, 0.5 * k, 0.) } } }
        Event::Latch => { self.burst(0., 0.02, 2400., 3., 0.5, 0.); self.burst(0.07, 0.04, 1300., 4., 0.6, 0.) }
        Event::DoorMove => { self.burst(0.1, 1.3, 330., 0.8, 0.05, 0.); for i in 0..9 { let f = 520. + 50. * i as f32; self.burst(0.3 + i as f32 * 0.09, 0.1, f, 40., 0.10, 0.) } }
        Event::DoorShut => { self.burst(0., 0.16, 95., 1.5, 1.5, 62.); self.burst(0., 0.03, 1900., 2., 0.5, 0.); self.burst(0.03, 0.03, 2700., 4., 0.35, 0.) }
        Event::Stand | Event::Sit => { for i in 0..12 { let f = 500. + 900. * self.r.u(); self.burst(i as f32 * 0.07, 0.16, f, 0.7, 0.045, 0.) } self.burst(0.25, 0.3, 230., 18., 0.25, 0.) } } }
    fn bird(&mut self) { let k = (self.r.u() * 4.) as u32; let f = 2600. + 1900. * self.r.u(); let mut n = vec![]; let mut t = 0.;
        match k { 0 => for _ in 0..3 + (self.r.u() * 4.) as i32 { n.push((t, 0.07, f * 1.25, f, 0.)); t += 0.14 } 1 => for i in 0..9 { n.push((t, 0.05, f * (1. + 0.12 * (i % 3) as f32), f * (1.2 - 0.1 * (i % 2) as f32), 0.)); t += 0.075 } 2 => { n.push((0., 0.32, f * 0.95, f * 0.9, 0.)); n.push((0.42, 0.42, f * 0.78, f * 0.76, 0.)) } _ => for _ in 0..2 { n.push((t, 0.22, f, f * 1.1, 38.)); t += 0.36 } }
        let pan = self.r.f() * 0.85; let g = 0.012 + 0.03 * self.r.u() * self.r.u(); self.birds.push(Bird { t: 0., notes: n, pan, g }) }
    fn fill(&mut self, d: &mut [f32], ch: usize) {
        let (o, w, m, ev) = { let mut s = self.sh.lock().unwrap(); (s.outside, s.wind, s.mute, std::mem::take(&mut s.events)) }; for e in ev { self.event(e) } let dt = 1. / self.sr;
        for fr in d.chunks_mut(ch) {
            self.n += 1; let t = (self.n % (self.sr as u64 * 10)) as f64 / self.sr as f64; let osc = |f: f64| ((t * f).fract() * std::f64::consts::TAU).sin() as f32; /* 10 s loop: every tone below fits it a whole number of times */ self.out += (o - self.out) * dt * 5.; self.wind += (w - self.wind) * dt * 1.5; self.vol += (if m { 0. } else { 1. } - self.vol) * dt * 4.; let (o, sr) = (self.out, self.sr); let (a, b) = (self.r.f(), self.r.f());
            let gw = self.wind; let lo = self.w[0].run(a, (170. + 160. * gw) / sr, 0.7).0; let lo2 = self.w[1].run(b, (170. + 160. * gw) / sr, 0.7).0; let hi = self.w[2].run(a, 3100. / sr, 0.6).1; let hi2 = self.w[3].run(b, 3600. / sr, 0.6).1; let lv = gw * gw * 0.05; let (mut l, mut r) = (lo * 0.10 * gw + hi * lv, lo2 * 0.10 * gw + hi2 * lv);
            let cr = self.on.crickets as i32 as f32 * ((t * 2.3).fract() < 0.55) as i32 as f32 * osc(31.).max(0.) * 0.0035; l += cr * osc(4350.); r += cr * 0.6 * osc(4310.);
            self.next -= dt; if self.next < 0. { if self.on.birds { self.bird() } self.next = 0.5 + 4.5 * self.r.u() * self.r.u() * 1.6 }
            for q in &mut self.birds { q.t += dt; let mut s = 0.; for &(at, len, f0, f1, trill) in &q.notes { let u = (q.t - at) / len; if u > 0. && u < 1. { let x = q.t - at; let ph = f0 * x + (f1 - f0) * x * x / (2. * len) + if trill > 0. { (x * trill * 6.283).sin() * 3. } else { 0. }; s += (ph * 6.283).sin() * (u * 3.1416).sin().powf(0.7) } } l += s * q.g * (1. - q.pan.max(0.)); r += s * q.g * (1. + q.pan.min(0.)) } self.birds.retain(|q| q.t < 2.);
            let cut = (500. + 15000. * o * o).min(sr * 0.42) / sr; let g = 0.32 + 0.68 * o; l = self.muff[0].run(l, cut, 0.7).0 * g; r = self.muff[1].run(r, cut, 0.7).0 * g;
            let i = 1. - o; let hum = osc(60.) * 0.004 + osc(120.) * 0.0025 + self.room[0].run(a, 240. / sr, 0.7).0 * 0.01; self.tick = (self.tick + dt).rem_euclid(1.); let tk = self.on.clock as i32 as f32 * (-self.tick * 420.).exp() * (self.tick * 2900. * 6.283).sin() * 0.012; l += (hum + tk) * i; r += (hum + tk * 0.5) * i;
            for q in &mut self.bursts { q.t += dt; let x = q.t - q.at; if x < 0. || x > q.len { continue } let e = (1. - x / q.len).powi(3) * (x * 900.).min(1.); let mut s = q.flt.run(a, (q.f / sr).min(0.4), q.q).1 * e; if q.tone > 0. { s += (x * q.tone * 6.283 * (1. - x * 1.5)).sin() * e * 0.22 } s *= q.g * 0.42; l += s * (1. - q.pan); r += s * (1. + q.pan) } self.bursts.retain(|q| q.t < q.at + q.len);
            let v = self.vol * 1.5; for (k, x) in fr.iter_mut().enumerate() { *x = ((if k % 2 == 0 { l } else { r }) * v).tanh() }
        } }
}
impl Audio { pub fn start(on: Sound) -> Option<Audio> {
    let dev = cpal::default_host().default_output_device()?; let c = dev.default_output_config().ok()?; if c.sample_format() != cpal::SampleFormat::F32 { return None } let cfg: cpal::StreamConfig = c.into(); let ch = cfg.channels as usize; let sr = cfg.sample_rate as f32; let shared = Arc::new(Mutex::new(Shared { wind: 0.5, ..Default::default() }));
    let mut s = Synth::new(on, shared.clone(), sr);
    let st = dev.build_output_stream(cfg, move |d: &mut [f32], _: &cpal::OutputCallbackInfo| s.fill(d, ch), |e| eprintln!("sound: {e}"), None).ok()?; st.play().ok()?; Some(Audio { _s: st, shared }) } }

#[cfg(test)] #[test] fn levels() {
    use Event::*; let sh = Arc::new(Mutex::new(Shared { wind: 0.5, ..Default::default() })); let mut s = Synth::new(Sound { birds: true, crickets: true, clock: true }, sh.clone(), 48000.); let mut run = |name: &str, o: f32, late: bool, ev: fn() -> Vec<Event>| {
        { let mut q = sh.lock().unwrap(); q.outside = o; } let mut d = vec![0f32; 96000 * 2]; s.fill(&mut d, 2); if late { s.n += 48000 * 7200 } { sh.lock().unwrap().events = ev(); } s.fill(&mut d, 2);
        let pk = d.iter().fold(0f32, |a, b| a.max(b.abs())); let rms = (d.iter().map(|x| x * x).sum::<f32>() / d.len() as f32).sqrt(); println!("{name:10} peak {pk:.3} rms {rms:.4}"); assert!(pk.is_finite() && pk > 0.003 && pk < 0.95, "{name}"); };
    run("room", 0.12, false, || vec![]); run("garden", 1., false, || vec![]); run("garden 2h", 1., true, || vec![]); run("wood", 0.12, false, || vec![Step { surface: 0, run: false }]); run("rug", 0.12, false, || vec![Step { surface: 1, run: false }]); run("patio", 1., false, || vec![Step { surface: 2, run: true }]); run("grass", 1., false, || vec![Step { surface: 3, run: false }]); run("door", 0.5, false, || vec![Latch, DoorMove]); run("shut", 0.5, false, || vec![DoorShut]); run("sit", 0.12, false, || vec![Sit]);
}
