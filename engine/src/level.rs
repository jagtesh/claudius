//! What makes one game different from another: level.json, written by the pipeline from game.toml. Metres, degrees, Z up; 0 degrees looks along +Y for people and lies along +X for doors.
use serde::Deserialize; use std::{collections::HashMap, path::PathBuf, sync::OnceLock};
#[derive(Deserialize, Clone)] pub struct Start { pub at: Vec<f32>, pub facing: f32, pub pitch: f32, pub seat: Option<usize> }
#[derive(Deserialize, Clone)] pub struct Body { pub eye: f32, pub seated_eye: f32, pub walk: f32, pub run: f32, pub radius: f32, pub view: f32 }
#[derive(Deserialize, Clone)] pub struct Seat { pub at: [f32; 2], pub facing: f32 }
#[derive(Deserialize, Clone)] pub struct Door { pub name: String, pub hinge: [f32; 2], pub closed: f32, pub open: f32, pub posed: f32, pub width: f32 }
#[derive(Deserialize, Clone)] pub struct Room { pub min: [f32; 3], pub max: [f32; 3], #[serde(default)] pub turn: f32, pub exposure: Option<f32> }
#[derive(Deserialize, Clone, Default)] pub struct Outside { pub exposure: Option<f32> }
#[derive(Deserialize, Clone)] pub struct Opening { pub center: [f32; 3], pub u: [f32; 3], pub v: [f32; 3] }
#[derive(Deserialize, Clone, Copy, Default)] pub struct Sound { pub birds: bool, pub crickets: bool, pub clock: bool }
#[derive(Deserialize, Clone)] pub struct View { pub name: String, pub at: [f32; 3], pub forward: [f32; 3], pub up: [f32; 3], pub fov: f32, pub doors: f32, pub seated: bool }
#[derive(Deserialize, Clone, Default)] #[serde(default)] pub struct Check { pub go: Option<[f32; 2]>, pub blocked: Option<[f32; 2]>, pub face: Option<f32>, pub face_to: Option<[f32; 2]>, pub r#use: bool, pub run: bool }
#[derive(Deserialize, Clone)] pub struct Level { pub title: String, pub hello: String, pub start: Start, pub player: Body, pub seats: Vec<Seat>, pub doors: Vec<Door>, pub rooms: Vec<Room>, pub outside: Outside, pub openings: Vec<Opening>, pub sun: [f32; 3], pub sun_angle: f32, pub sound: Sound, pub views: Vec<View>, pub checks: Vec<Check>, pub joints: HashMap<String, [f32; 3]> }
impl Room { /// distance to its walls from outside, 0 inside
    pub fn away(&self, p: glam::Vec3) -> f32 { use glam::*; let (a, b) = (Vec3::from(self.min), Vec3::from(self.max)); let q = p - (a + b) / 2.; let r = Vec2::from_angle(-self.turn.to_radians()).rotate(q.xy()); (r.extend(q.z).abs() - (b - a) / 2.).max(Vec3::ZERO).length() } }
static DIR: OnceLock<PathBuf> = OnceLock::new();
/// the folder of the game: --game DIR, or next to the program, or inside a Mac app bundle
pub fn folder() -> &'static PathBuf {
    DIR.get_or_init(|| { let a: Vec<String> = std::env::args().collect(); let exe = std::env::current_exe().unwrap_or_default(); let d = exe.parent().map(|p| p.to_path_buf()).unwrap_or_default();
        let said = a.iter().position(|s| s == "--game").and_then(|i| a.get(i + 1)).map(PathBuf::from); let all = match said { Some(p) => vec![p], None => vec![d.join("../Resources/package"), d.join("package"), PathBuf::from("package")] };
        all.iter().find(|p| p.join("level.json").exists()).cloned().unwrap_or_else(|| { eprintln!("No game found. Say where it is: engine --game FOLDER   (a folder made by ./make, with level.json in it). Looked in: {all:?}"); std::process::exit(1) }) })
}
impl Level {
    pub fn load() -> Level { let p = folder().join("level.json"); serde_json::from_slice(&std::fs::read(&p).unwrap()).unwrap_or_else(|e| { eprintln!("{}: {e}. Build the game again with this version: ./make GAME", p.display()); std::process::exit(1) }) }
    /// metres to the open air: below 0 inside a room (how far the nearest opening is), above 0 outside
    pub fn outside(&self, p: glam::Vec3) -> f32 {
        use glam::*; let inn = self.room(p).is_some(); if self.rooms.is_empty() { return 1e9 }
        let mut d = 1e9f32; for o in &self.openings { let (c, u, v) = (Vec3::from(o.center), Vec3::from(o.u), Vec3::from(o.v)); let q = p - c; let on = |a: Vec3| a * (q.dot(a) / a.length_squared().max(1e-9)).clamp(-1., 1.); d = d.min((q - on(u) - on(v)).length()) }
        if self.openings.is_empty() { for o in &self.doors { let h = Vec2::from(o.hinge); let e = Vec2::from_angle(o.closed.to_radians()) * o.width; let q = p.xy() - h; d = d.min((q - e * (q.dot(e) / e.length_squared()).clamp(0., 1.)).length()) } }
        if inn { -d } else { d }
    }
    pub fn room(&self, p: glam::Vec3) -> Option<&Room> { self.rooms.iter().find(|r| r.away(p) <= 0.) }
}
