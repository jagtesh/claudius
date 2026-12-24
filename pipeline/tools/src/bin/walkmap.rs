//! Where one can walk, worked out from the shapes alone. usage: walkmap BUILD_DIR AREA CELL STEP HEAD X Y Z   (AREA = x0,y0,x1,y1 or "auto")
//! Every solid thing is filled into small boxes; plants block the way, but nobody can stand on them. A flood then starts where the player starts and goes on wherever there is ground within a step and room for a body above it.
use rayon::prelude::*; use std::{collections::VecDeque, sync::atomic::{AtomicU32, AtomicU64, Ordering::Relaxed}};
const DZ: f32 = 0.02;
type V = [f32; 3];
fn sub(a: V, b: V) -> V { [a[0] - b[0], a[1] - b[1], a[2] - b[2]] } fn len(a: V) -> f32 { (a[0] * a[0] + a[1] * a[1] + a[2] * a[2]).sqrt() }
struct Scene<'a> { geo: &'a [u32], mesh: Vec<(usize, usize, usize)>, inst: usize, n: usize, solid: Vec<u8> }
impl Scene<'_> {
    /// calls f(point, sound) for points spread over every solid surface inside the box, closer together than a cell
    fn points(&self, lo: V, hi: V, cell: f32, f: impl Fn(V, u8, bool) + Sync) {
        (0..self.n).into_par_iter().filter(|&i| self.solid[i * 2] > 0).for_each(|i| {
            let r = &self.geo[self.inst + i * 28..]; let m: Vec<f32> = r[..12].iter().map(|&x| f32::from_bits(x)).collect(); let (pos, idx, nt) = self.mesh[r[23] as usize]; let s = self.solid[i * 2 + 1]; let hard = self.solid[i * 2] == 1;
            let at = |v: u32| -> V { let p = &self.geo[pos + v as usize * 3..]; let p = [f32::from_bits(p[0]), f32::from_bits(p[1]), f32::from_bits(p[2])]; let q = |k: usize| m[k * 4] * p[0] + m[k * 4 + 1] * p[1] + m[k * 4 + 2] * p[2] + m[k * 4 + 3]; [q(0), q(1), q(2)] };
            (0..nt).into_par_iter().with_min_len(4096).for_each(|t| {
                let q = &self.geo[idx + t * 3..]; let (a, b, c) = (at(q[0]), at(q[1]), at(q[2])); for k in 0..3 { if a[k].min(b[k]).min(c[k]) > hi[k] || a[k].max(b[k]).max(c[k]) < lo[k] { return } }
                let (e, g) = (sub(b, a), sub(c, a)); let n = ((len(e).max(len(g)).max(len(sub(c, b))) / (cell * 0.7)).ceil() as usize).clamp(1, 20000);
                for x in 0..=n { for y in 0..=n - x { let (u, v) = (x as f32 / n as f32, y as f32 / n as f32); let p = [a[0] + e[0] * u + g[0] * v, a[1] + e[1] * u + g[1] * v, a[2] + e[2] * u + g[2] * v]; if (0..3).all(|k| p[k] >= lo[k] && p[k] < hi[k]) { f(p, s, hard) } } }
            }) }) }
}
/// removes bumps shorter than n cells in every direction (a shoe on the floor), keeps steps (long in one direction)
fn no_bumps(h: &[f32], w: usize, n: usize) -> Vec<f32> {
    let hh = h.len() / w; let line = |src: &[f32], (dx, dy): (i32, i32), low: bool| -> Vec<f32> { (0..src.len()).into_par_iter().map(|i| { let (x, y) = ((i % w) as i32, (i / w) as i32); let mut m = src[i]; if m.is_nan() { return m } for k in -(n as i32) / 2..=n as i32 / 2 { let (a, b) = (x + dx * k, y + dy * k); if a < 0 || b < 0 || a >= w as i32 || b >= hh as i32 { continue } let v = src[b as usize * w + a as usize]; if !v.is_nan() { m = if low { m.min(v) } else { m.max(v) } } } m }).collect() };
    let all: Vec<Vec<f32>> = [(1, 0), (0, 1), (1, 1), (1, -1)].iter().map(|&d| line(&line(h, d, true), d, false)).collect(); (0..h.len()).map(|i| all.iter().map(|a| a[i]).fold(f32::NAN, f32::max).min(h[i])).collect()
}
fn main() {
    let a: Vec<String> = std::env::args().collect(); let dir = &a[1]; let num = |i: usize| a[i].parse::<f32>().unwrap(); let (cell, step, head) = (num(3), num(4), num(5)); let start = [num(6), num(7), num(8)]; let read = |p: &str| std::fs::read(format!("{dir}/{p}")).unwrap_or_else(|e| panic!("{dir}/{p}: {e}"));
    let j: serde_json::Value = serde_json::from_slice(&read("package/scene.json")).unwrap(); let bytes = read("package/geo.bin"); let geo: Vec<u32> = bytes[..bytes.len() / 4 * 4].par_chunks_exact(4).map(|b| u32::from_le_bytes(b.try_into().unwrap())).collect(); drop(bytes); let u = |v: &serde_json::Value| v.as_u64().unwrap() as usize;
    let s = Scene { geo: &geo, mesh: j["meshes"].as_array().unwrap().iter().map(|m| (u(&m["pos"]), u(&m["idx"]), u(&m["nt"]))).collect(), inst: u(&j["inst"]["o"]), n: u(&j["inst"]["n"]), solid: read("solids.bin") };
    let ar: Vec<f32> = if a[2] == "auto" { vec![start[0] - 20., start[1] - 20., start[0] + 20., start[1] + 20.] } else { a[2].split(',').map(|x| x.parse().unwrap()).collect() };
    let (w, h) = (((ar[2] - ar[0]) / cell).round() as usize, ((ar[3] - ar[1]) / cell).round() as usize); let (z0, nz) = (start[2] - 6., 14 * 50usize); let words = nz.div_ceil(64); let lo = [ar[0], ar[1], z0]; let hi = [ar[0] + w as f32 * cell, ar[1] + h as f32 * cell, z0 + nz as f32 * DZ];
    let grid = || -> Vec<AtomicU64> { (0..w * h * words).map(|_| AtomicU64::new(0)).collect() }; let (vox, hard) = (grid(), grid()); /* everything solid, and what can carry a man */ let col = |p: V| ((p[1] - lo[1]) / cell) as usize * w + ((p[0] - lo[0]) / cell) as usize; let lay = |z: f32| ((z - z0) / DZ) as i32;
    s.points(lo, hi, cell, |p, _, ground| { let (c, z) = (col(p).min(w * h - 1), lay(p[2]) as usize); vox[c * words + z / 64].fetch_or(1 << (z % 64), Relaxed); if ground { hard[c * words + z / 64].fetch_or(1 << (z % 64), Relaxed); } });
    let full = |g: &[AtomicU64], c: usize, z: i32| z >= 0 && z < nz as i32 && g[c * words + z as usize / 64].load(Relaxed) >> (z % 64) & 1 == 1; 
    // ground carries a foot when most of what is around it lies at the same height: a rail or the top of a fence does not
    let foot = (0.1 / cell).round().max(1.) as i32; let carries = |c: usize, z: i32| { let (x, y) = ((c % w) as i32, (c / w) as i32); let mut n = 0; for b in -1..=1 { for a in -1..=1 { let (p, q) = (x + a * foot, y + b * foot); if p >= 0 && q >= 0 && p < w as i32 && q < h as i32 && (z - 5..=z + 5).any(|k| full(&hard, q as usize * w + p as usize, k)) { n += 1 } } } n >= 6 };
    let top = |c: usize, from: i32, to: i32| (to..=from).rev().find(|&z| full(&hard, c, z) && carries(c, z)); let (st, dn, legs, hd) = ((step / DZ) as i32, (step / DZ) as i32, (0.28 / DZ) as i32, (head / DZ) as i32);
    let free = |c: usize, z: i32| !(z + legs..z + hd).any(|k| full(&vox, c, k));
    let inside = |x: i32, y: i32| x >= 1 && y >= 1 && x < w as i32 - 1 && y < h as i32 - 1;
    // goes on wherever there is ground within a step and room for a body; small gaps between slabs are bridged
    let flood = |c0: usize, f0: i32| {
        let mut floor = vec![f32::NAN; w * h]; let mut seen = vec![false; w * h]; let mut q = VecDeque::from([(c0, f0, 0u8)]); seen[c0] = true; floor[c0] = f0 as f32; let mut count = 0;
        while let Some((c, z, gap)) = q.pop_front() { count += 1; for d in [1i32, -1, w as i32, -(w as i32)] {
            let n = (c as i32 + d) as usize; if !inside((n % w) as i32, (n / w) as i32) || seen[n] { continue }
            let (z, gap) = match top(n, z + st, z - dn) { Some(f) => (f, 0), None if gap < 3 => (z, gap + 1), None => continue };
            if free(n, z) { seen[n] = true; floor[n] = z as f32; q.push_back((n, z, gap)) } } }
        (floor, seen, count) };
    // the nearest place to the start where a body fits; from the top of a chair there is nowhere to go, then the next nearest is tried
    let (sx, sy) = (((start[0] - lo[0]) / cell) as i32, ((start[1] - lo[1]) / cell) as i32); let mut seeds: Vec<(i32, usize, i32)> = vec![]; let r = (1.5 / cell) as i32; let z = lay(start[2]);
    for y in -r..=r { for x in -r..=r { if inside(sx + x, sy + y) { let c = (sy + y) as usize * w + (sx + x) as usize; if let Some(f) = top(c, z + 50, z - 100) { if free(c, f) { seeds.push((x * x + y * y + (f - z).pow(2), c, f)) } } } } }
    if seeds.is_empty() { eprintln!("walkmap: there is no ground to stand on within 1.5 m of the start {start:?}. Set [start] at = [x, y, z]."); std::process::exit(1) }
    seeds.sort_unstable(); let (mut floor, mut most, mut from, mut tried) = (vec![], 0, 0, std::collections::HashSet::new());
    for &(_, c, f) in &seeds { if tried.contains(&(c, f)) { continue } let (fl, seen, n) = flood(c, f); tried.extend((0..w * h).filter(|&i| seen[i]).map(|i| (i, fl[i] as i32))); if n > most { most = n; floor = fl; from = c } if most as f32 * cell * cell > 4. { break } }
    let best: Vec<AtomicU32> = (0..w * h).map(|_| AtomicU32::new(0)).collect(); s.points(lo, hi, cell, |p, k, _| { let c = col(p).min(w * h - 1); let z = lay(p[2]); if (z as f32 - floor[c]).abs() < 1.5 { best[c].fetch_max((z as u32) << 8 | k as u32, Relaxed); } });
    let mut g = no_bumps(&floor, w, (0.5 / cell) as usize); let raw = g.clone(); g.par_iter_mut().enumerate().for_each(|(i, v)| if !v.is_nan() { let (x, y) = ((i % w) as i32, (i / w) as i32); let (mut s, mut n) = (0., 0.); for b in -2..=2 { for a in -2..=2 { if inside(x + a, y + b) { let q = raw[(y + b) as usize * w + (x + a) as usize]; if (q - *v).abs() < 4. { s += q; n += 1. } } } } *v = s / f32::max(n, 1.) });
    // heights also for places nobody can stand on, taken from beside, so that looking them up between cells works
    let mut out: Vec<f32> = g.iter().map(|z| z0 + (z + 1.) * DZ).collect(); let mut q: VecDeque<usize> = (0..w * h).filter(|&i| !out[i].is_nan()).collect(); let area = q.len() as f32 * cell * cell; while let Some(c) = q.pop_front() { for d in [1i32, -1, w as i32, -(w as i32)] { let n = c as i32 + d; if n >= 0 && (n as usize) < w * h && out[n as usize].is_nan() { out[n as usize] = out[c]; q.push_back(n as usize) } } }
    let block: Vec<u8> = floor.iter().map(|f| f.is_nan() as u8).collect(); let sound: Vec<u8> = best.iter().map(|b| b.load(Relaxed) as u8).collect();
    let head = serde_json::json!({ "w": w, "h": h, "cell": cell, "x0": lo[0], "y0": lo[1], "start": [lo[0] + ((from % w) as f32 + 0.5) * cell, lo[1] + ((from / w) as f32 + 0.5) * cell] }).to_string(); let mut b = (head.len() as u32).to_le_bytes().to_vec(); b.extend(head.as_bytes()); b.extend(&block); b.extend(&sound); for z in &out { b.extend(z.to_le_bytes()) } std::fs::write(format!("{dir}/package/walk.bin"), b).unwrap();
    let (mn, mx) = floor.iter().zip(&out).filter(|(f, _)| !f.is_nan()).fold((f32::MAX, f32::MIN), |(a, b), (_, z)| (a.min(*z), b.max(*z))); let tint = [[200u8, 150, 100], [190, 80, 80], [170, 170, 175], [90, 170, 80]];
    let im = image::RgbImage::from_fn(w as u32, h as u32, |x, y| { let i = (h - 1 - y as usize) * w + x as usize; if block[i] == 1 { image::Rgb([20, 20, 28]) } else { let k = 0.6 + 0.4 * (out[i] - mn) / (mx - mn).max(0.05); image::Rgb(tint[sound[i].min(3) as usize].map(|c| (c as f32 * k) as u8)) } }); im.save(format!("{dir}/walk.png")).unwrap();
    println!("walkmap: {area:.0} square metres to walk on, heights {mn:.2} to {mx:.2} m, {w} x {h} cells; see {dir}/walk.png");
}
