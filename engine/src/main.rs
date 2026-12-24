//! Walks around in a scene that ./make has turned into a game. Everything about one game is in its folder; nothing here knows which one it is.
mod audio; mod level; mod player; mod rt; mod shot; mod ui; mod world;
use glam::*; use player::*; use rt::*; use std::{collections::HashSet, time::Instant}; use winit::{application::ApplicationHandler, event::*, event_loop::*, keyboard::*, raw_window_handle::*, window::*};
struct App { rt: Option<Rt>, win: Option<Window>, world: world::World, pl: Player, keys: HashSet<KeyCode>, look: Vec2, use_: bool, grab: bool, last: Instant, t: f32, audio: Option<audio::Audio>, text: ui::Text, hint: f32, moved: f32, fps: f32, show_fps: bool, quality: usize, view: usize, haze: usize, note: f32 }
/// share of the screen's pixels that are traced, and rays per pixel
const Q: [(&str, f32, u32, u32); 4] = [("fast", 0.34, 1, 2), ("balanced", 0.42, 1, 2), ("fine", 0.5, 1, 2), ("finest", 0.6, 1, 1)]; const HAZE: [(&str, f32); 4] = [("as made", 1.), ("dusty", 3.), ("very dusty", 7.), ("clean", 0.)]; const VIEW: [&str; 5] = ["The picture", "Light only", "The rays, before clean-up", "Surface directions", "Surface colours"];
impl App {
    fn grab(&mut self, on: bool) { let w = self.win.as_ref().unwrap(); if on { let _ = w.set_cursor_grab(CursorGrabMode::Locked).or_else(|_| w.set_cursor_grab(CursorGrabMode::Confined)); } else { let _ = w.set_cursor_grab(CursorGrabMode::None); self.keys.clear() } w.set_cursor_visible(!on); self.grab = on; self.look = Vec2::ZERO }
    fn frame(&mut self) {
        let now = Instant::now(); let dt = (now - self.last).as_secs_f32(); self.last = now; self.fps += (1. / dt.max(1e-4) - self.fps) * 0.05; let dt = dt.min(0.05); self.t += dt; self.note = (self.note - dt).max(0.); let k = |c| self.keys.contains(&c) as i32 as f32; use KeyCode::*;
        let mut i = Input::default(); if self.grab { i = Input { walk: vec2(k(KeyD).max(k(ArrowRight)) - k(KeyA).max(k(ArrowLeft)), k(KeyW).max(k(ArrowUp)) - k(KeyS).max(k(ArrowDown))), run: self.keys.contains(&ShiftLeft) || self.keys.contains(&ShiftRight), look: self.look * 0.0021, use_: self.use_ } } self.look = Vec2::ZERO; self.use_ = false;
        let mut ev = vec![]; self.pl.update(&self.world, &i, dt, &mut ev); if self.pl.vel.length() > 0.2 { self.moved += dt } self.hint = if self.moved > 4. { (self.hint - dt).max(0.) } else { 1. };
        if let Some(a) = &self.audio { let mut s = a.shared.lock().unwrap(); s.events.extend(ev); let far = self.world.l.outside(self.pl.pos.extend(self.pl.z + 1.)); let open = self.pl.doors.iter().map(|d| d.share()).fold(0., f32::max); s.outside = if far > -0.08 { 1. } else { 0.12 + open * (0.62 + far * 0.09).clamp(0.12, 0.6) }; s.wind = 0.5 + 0.3 * (self.t * 0.21).sin() + 0.2 * (self.t * 0.53).sin(); s.mute = !self.grab && self.t > 1. }
        let (Some(w), Some(rt)) = (&self.win, &mut self.rt) else { return }; let z = w.inner_size(); if z.width < 64 || z.height < 64 { return } let mut u = ui::Ui::new(z.width as f32, z.height as f32, w.scale_factor() as f32); let q = Q[self.quality];
        if self.grab { let p = match self.pl.prompt() { Prompt::Open(i) => format!("Open the {}", self.world.l.doors[i].name), Prompt::Close(i) => format!("Close the {}", self.world.l.doors[i].name), Prompt::Sit(_) => "Sit down".into(), _ => String::new() }; if !p.is_empty() { u.key(&self.text, "E", &p, 0.5, 0.86, 1.) }
            if self.pl.sitting { if self.moved < 0.1 && self.t > 2. { u.key(&self.text, "W", "Get up", 0.5, 0.86, ((self.t - 2.) / 1.5).min(1.)) } } else if self.hint > 0. && p.is_empty() { u.text(&self.text, "WASD to walk     Shift to run     Mouse to look     L to see the light     Esc to pause", 0.5, 0.93, 16., [1., 1., 1., 0.85 * self.hint], true) } u.dot(0.35)
        } else { u.shade(0.45); u.text(&self.text, &self.world.l.title, 0.5, 0.40, 64., [1.; 4], true); u.text(&self.text, &self.world.l.hello, 0.5, 0.49, 22., [1., 1., 1., 0.95], true); u.text(&self.text, "WASD walk     Shift run     E use     F full screen     Cmd+Q quit", 0.5, 0.90, 16., [1., 1., 1., 0.8], true); u.text(&self.text, &format!("Q quality: {}     H air: {}     L light views     F3 speed", q.0, HAZE[self.haze].0), 0.5, 0.94, 16., [1., 1., 1., 0.8], true) }
        if self.note > 0. && self.grab { let s = if self.view > 0 { VIEW[self.view].to_string() } else { format!("Quality: {}     Air: {}", q.0, HAZE[self.haze].0) }; u.text(&self.text, &s, 0.5, 0.08, 20., [1., 1., 1., self.note.min(1.)], true) }
        if self.show_fps { u.text(&self.text, &format!("{:.0} fps   light {:.1} ms   traced at {}x{}   {:.2} {:.2}", self.fps, rt.back[2], rt.back[3], rt.back[4], self.pl.pos.x, self.pl.pos.y), 0.02, 0.05, 14., [1., 1., 1., 0.9], false) }
        let c = Cam::of(&self.pl, self.world.l.player.view, z.width as f32, z.height as f32); rt.draw(z.width, z.height, &c, &self.pl, self.t, dt, &Look { scale: q.1, spp: q.2, step: q.3, haze: HAZE[self.haze].1, debug: self.view as u32, fade: (self.t / 1.6).min(1.), test: 0 }, &u.v);
    }
}
impl ApplicationHandler for App {
    fn resumed(&mut self, el: &ActiveEventLoop) {
        if self.win.is_some() { return } let w = el.create_window(Window::default_attributes().with_title(&self.world.l.title).with_inner_size(winit::dpi::LogicalSize::new(1440., 860.))).unwrap(); let RawWindowHandle::AppKit(h) = w.window_handle().unwrap().as_raw() else { panic!("needs a Mac window") };
        let rt = Rt::new(&self.world.l, h.ns_view.as_ptr()); let (fw, fh, px) = self.text.atlas(); rt.font(fw, fh, px); self.rt = Some(rt); self.win = Some(w); self.audio = audio::Audio::start(self.world.l.sound); self.last = Instant::now();
    }
    fn device_event(&mut self, _: &ActiveEventLoop, _: DeviceId, e: DeviceEvent) { if let DeviceEvent::MouseMotion { delta } = e { if self.grab { self.look += vec2(delta.0 as f32, delta.1 as f32) } } }
    fn window_event(&mut self, el: &ActiveEventLoop, _: WindowId, e: WindowEvent) { match e {
        WindowEvent::CloseRequested => el.exit(), WindowEvent::RedrawRequested => self.frame(), WindowEvent::Focused(false) => self.grab(false),
        WindowEvent::MouseInput { state: ElementState::Pressed, .. } => if self.grab { self.use_ = true } else { self.grab(true) },
        WindowEvent::KeyboardInput { event: KeyEvent { physical_key: PhysicalKey::Code(c), state, repeat, .. }, .. } => { if state == ElementState::Pressed { self.keys.insert(c); if repeat { return } let cmd = self.keys.contains(&KeyCode::SuperLeft) || self.keys.contains(&KeyCode::SuperRight); match c {
            KeyCode::Escape => self.grab(false), KeyCode::KeyE => self.use_ = true, KeyCode::Enter | KeyCode::Space if !self.grab => self.grab(true), KeyCode::F3 => self.show_fps = !self.show_fps,
            KeyCode::KeyQ if !cmd => { self.quality = (self.quality + 1) % Q.len(); self.note = 2.5 } KeyCode::KeyH if !cmd => { self.haze = (self.haze + 1) % HAZE.len(); self.note = 2.5 } KeyCode::KeyL => { self.view = (self.view + 1) % VIEW.len(); self.note = 2.5 }
            KeyCode::KeyF => { let w = self.win.as_ref().unwrap(); w.set_fullscreen(if w.fullscreen().is_some() { None } else { Some(Fullscreen::Borderless(None)) }) } _ => {} } } else { self.keys.remove(&c); } } _ => {} } }
    fn about_to_wait(&mut self, _: &ActiveEventLoop) { if let Some(w) = &self.win { w.request_redraw() } }
}
fn main() {
    let mut a: Vec<String> = std::env::args().skip(1).collect(); if let Some(i) = a.iter().position(|s| s == "--game") { a.drain(i..(i + 2).min(a.len())); } match a.first().map(|s| s.as_str()) { Some("--shot" | "--view") => return shot::run(&a), Some("--check") => std::process::exit(shot::check() as i32), Some(s) if s.starts_with("--") => { eprintln!("{}", shot::HELP); std::process::exit(1) } _ => {} }
    let world = world::World::load(); let pl = Player::new(&world); let el = EventLoop::new().unwrap(); el.set_control_flow(ControlFlow::Poll);
    let mut app = App { rt: None, win: None, pl, world, keys: HashSet::new(), look: Vec2::ZERO, use_: false, grab: false, last: Instant::now(), t: 0., audio: None, text: ui::Text::new(), hint: 1., moved: 0., fps: 60., show_fps: false, quality: 2, view: 0, haze: 0, note: 0. }; el.run_app(&mut app).unwrap();
}
