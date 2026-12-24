//! EXR -> .tex (u32: magic, width, height, mips, format; then the mips). Format 0 = BC6H light, 1 = BC7 sRGB with alpha.
//! mktex hdr|card|srgb in.exr out.tex [scale]
use half::f16; use rayon::prelude::*; use std::io::Write;
type Px = [f32; 4];
fn read(p: &str) -> (usize, usize, Vec<Px>) {
    let im = exr::prelude::read_first_rgba_layer_from_file(p, |r, _| (r.width(), r.height(), vec![[0f32; 4]; r.width() * r.height()]), |b, at, (r, g, bl, a): (f32, f32, f32, f32)| b.2[at.y() * b.0 + at.x()] = [r, g, bl, a]).expect(p);
    im.layer_data.channel_data.pixels
}
fn down(w: usize, h: usize, s: &[Px]) -> (usize, usize, Vec<Px>) { // weighted by coverage in [3], colours stay unpremultiplied
    let (nw, nh) = ((w / 2).max(1), (h / 2).max(1));
    let o = (0..nh).into_par_iter().flat_map_iter(|y| (0..nw).map(move |x| {
        let mut c = [0f32; 4];
        for (dx, dy) in [(0, 0), (1, 0), (0, 1), (1, 1)] { let p = s[(y * 2 + dy).min(h - 1) * w + (x * 2 + dx).min(w - 1)]; for k in 0..3 { c[k] += p[k] * p[3] } c[3] += p[3]; }
        if c[3] > 0. { for k in 0..3 { c[k] /= c[3] } } c[3] /= 4.; c
    })).collect(); (nw, nh, o)
}
fn main() {
    let a: Vec<String> = std::env::args().collect(); let (mode, inp, out) = (&a[1], &a[2], &a[3]); let scale: f32 = a.get(4).map(|s| s.parse().unwrap()).unwrap_or(1.);
    let (mut w, mut h, mut px) = read(inp); let card = mode == "card"; let atlas = mode == "hdr" && std::path::Path::new(inp).file_name().unwrap().to_str().unwrap().starts_with("a_") || mode == "srgb";
    px.par_iter_mut().for_each(|p| { for k in 0..3 { if !p[k].is_finite() || p[k] < 0. { p[k] = 0. } p[k] = p[k].min(400.); }
        if card { p[3] = p[3].clamp(0., 1.); if p[3] > 0.003 { for k in 0..3 { p[k] /= p[3] } } else { p[3] = 0. } } else { p[3] = if atlas && p[0].max(p[1]).max(p[2]) <= 2.1e-5 { 0. } else { 1. } } });
    // Blender's baker stores its pictures sRGB encoded, even float ones and above 1: back to linear light
    if atlas { px.par_iter_mut().for_each(|p| for k in 0..3 { p[k] = if p[k] <= 0.04045 { p[k] / 12.92 } else { ((p[k] + 0.055) / 1.055).powf(2.4) } }) }
    // truly black surfaces: covered by a triangle, so they are not holes
    if let (true, Ok(b)) = (atlas, std::fs::read(inp.replace(".exr", ".uv").replace("_open", "").replace("_closed", ""))) {
        px.par_iter_mut().for_each(|p| p[3] = 0.); let f: Vec<f32> = b.chunks_exact(4).map(|c| f32::from_le_bytes(c.try_into().unwrap())).collect();
        for t in f.chunks_exact(6) { let p: Vec<(f32, f32)> = (0..3).map(|i| (t[i * 2] * w as f32 - 0.5, (1. - t[i * 2 + 1]) * h as f32 - 0.5)).collect();
            let (x0, x1) = (p.iter().map(|q| q.0).fold(1e9, f32::min).max(0.) as usize, p.iter().map(|q| q.0).fold(-1e9, f32::max).ceil().min(w as f32 - 1.) as usize); let (y0, y1) = (p.iter().map(|q| q.1).fold(1e9, f32::min).max(0.) as usize, p.iter().map(|q| q.1).fold(-1e9, f32::max).ceil().min(h as f32 - 1.) as usize);
            let m = (((p[0].0 + p[1].0 + p[2].0) / 3. + 0.5).clamp(0., w as f32 - 1.) as usize, ((p[0].1 + p[1].1 + p[2].1) / 3. + 0.5).clamp(0., h as f32 - 1.) as usize); px[m.1 * w + m.0][3] = 1.;
            let e = |a: (f32, f32), b: (f32, f32), x: f32, y: f32| (b.0 - a.0) * (y - a.1) - (b.1 - a.1) * (x - a.0);
            for y in y0..=y1 { for x in x0..=x1 { let (a, b, c) = (e(p[0], p[1], x as f32, y as f32), e(p[1], p[2], x as f32, y as f32), e(p[2], p[0], x as f32, y as f32)); if (a >= 0. && b >= 0. && c >= 0.) || (a <= 0. && b <= 0. && c <= 0.) { px[y * w + x][3] = 1. } } } } }
    // small unlit specks on lit surfaces (folds that touch, slivers behind trim) are baking faults: treat them as holes
    if atlas { let (bw, bh) = (w.div_ceil(8), h.div_ceil(8)); let mut n = vec![[0u32; 2]; bw * bh]; let dark = |p: &Px| p[0].max(p[1]).max(p[2]) < 2e-4;
        for (i, p) in px.iter().enumerate() { if p[3] > 0. { n[(i / w / 8) * bw + (i % w) / 8][dark(p) as usize] += 1 } }
        let hole: Vec<bool> = (0..bw * bh).into_par_iter().map(|b| { let (x, y) = (b % bw, b / bw); let mut c = [0u32; 2]; for v in y.saturating_sub(1)..(y + 2).min(bh) { for u in x.saturating_sub(1)..(x + 2).min(bw) { for k in 0..2 { c[k] += n[v * bw + u][k] } } } c[0] * 25 > c[1] }).collect();
        px.par_iter_mut().enumerate().for_each(|(i, p)| if p[3] > 0. && dark(p) && hole[(i / w / 8) * bw + (i % w) / 8] { p[3] = 0. }); }
    // the denoiser mixes the black background into the rim of every island: rebuild the two outer rings from inside, then grow outwards
    if atlas { let near = |i: usize, f: &dyn Fn(usize) -> bool, px: &[Px]| { let (x, y) = ((i % w) as i64, (i / w) as i64); let mut s = [0f32; 4]; for dy in -1..=1i64 { for dx in -1..=1i64 { let (u, v) = (x + dx, y + dy); if u < 0 || v < 0 || u >= w as i64 || v >= h as i64 { continue } let j = v as usize * w + u as usize; if f(j) { let q = px[j]; for k in 0..3 { s[k] += q[k] } s[3] += 1. } } } if s[3] > 0. { for k in 0..3 { s[k] /= s[3] } } s };
        let cov: Vec<bool> = px.par_iter().map(|p| p[3] > 0.).collect(); let depth = |i: usize, r: i64| { let (x, y) = ((i % w) as i64, (i / w) as i64); (-r..=r).all(|dy| (-r..=r).all(|dx| { let (u, v) = (x + dx, y + dy); u >= 0 && v >= 0 && u < w as i64 && v < h as i64 && cov[v as usize * w + u as usize] })) };
        let ring: Vec<u8> = (0..w * h).into_par_iter().map(|i| if !cov[i] { 0 } else if !depth(i, 1) { 1 } else if !depth(i, 2) { 2 } else { 3 }).collect();
        for t in [2u8, 1] { let new: Vec<Px> = (0..w * h).into_par_iter().map(|i| if ring[i] == t { let s = near(i, &|j| ring[j] > t, &px); if s[3] > 0. { [s[0], s[1], s[2], 1.] } else { px[i] } } else { px[i] }).collect(); px = new; }
        for _ in 0..2 { let new: Vec<Px> = (0..w * h).into_par_iter().map(|i| if px[i][3] <= 0. { let s = near(i, &|j| px[j][3] > 0., &px); if s[3] > 0. { [s[0], s[1], s[2], 1.] } else { px[i] } } else { px[i] }).collect(); px = new; } }
    let (w4, h4) = (w.div_ceil(4) * 4, h.div_ceil(4) * 4);
    if (w4, h4) != (w, h) { let q = (0..w4 * h4).map(|i| px[(i / w4).min(h - 1) * w + (i % w4).min(w - 1)]).collect(); px = q; w = w4; h = h4; }
    let mut m = vec![(w, h, px)];
    while m.last().unwrap().0 > 4 && m.last().unwrap().1 > 4 { let l = m.last().unwrap(); let d = down(l.0, l.1, &l.2); m.push(d) }
    // holes take the colour of the next coarser level, so nothing dark creeps in from between the islands
    for i in (0..m.len() - 1).rev() { let (lo, hi) = m.split_at_mut(i + 1); let (w, _, f) = &mut lo[i]; let (cw, ch, c) = &hi[0];
        let w = *w; f.par_iter_mut().enumerate().for_each(|(k, p)| if p[3] <= 0. { let q = c[((k / w) / 2).min(ch - 1) * cw + ((k % w) / 2).min(cw - 1)]; p[0] = q[0]; p[1] = q[1]; p[2] = q[2]; }); }
    // block formats store small mips in whole 4x4 blocks: repeat the edge
    let levels: Vec<(usize, usize, Vec<Px>)> = m.into_iter().map(|(w, h, p)| { let (a, b) = (w.div_ceil(4) * 4, h.div_ceil(4) * 4); if (a, b) == (w, h) { (w, h, p) } else { let q = (0..a * b).map(|i| p[(i / a).min(h - 1) * w + (i % a).min(w - 1)]).collect(); (a, b, q) } }).collect(); let n = levels.len();
    let mut f = std::io::BufWriter::new(std::fs::File::create(out).unwrap()); let bc6 = mode == "hdr";
    for v in [0x31584554u32, w as u32, h as u32, n as u32, if bc6 { 0 } else { 1 }] { f.write_all(&v.to_le_bytes()).unwrap() }
    let enc = |v: f32| { let v = (v / scale).clamp(0., 1.); ((if v <= 0.0031308 { v * 12.92 } else { 1.055 * v.powf(1. / 2.4) - 0.055 }) * 255. + 0.5) as u8 };
    for l in &levels[..n] { let rows: Vec<Vec<u8>> = l.2.par_chunks(l.0 * 64.min(l.1)).map(|c| { let hh = (c.len() / l.0) as u32;
            if bc6 { let b: Vec<u8> = c.iter().flat_map(|p| [f16::from_f32(p[0]), f16::from_f32(p[1]), f16::from_f32(p[2]), f16::ONE].map(|x| x.to_le_bytes()).concat()).collect();
                intel_tex_2::bc6h::compress_blocks(&intel_tex_2::bc6h::fast_settings(), &intel_tex_2::RgbaSurface { width: l.0 as u32, height: hh, stride: l.0 as u32 * 8, data: &b }) }
            else { let b: Vec<u8> = c.iter().flat_map(|p| [enc(p[0]), enc(p[1]), enc(p[2]), if card { (p[3] * 255. + 0.5) as u8 } else { 255 }]).collect();
                intel_tex_2::bc7::compress_blocks(&if card { intel_tex_2::bc7::alpha_very_fast_settings() } else { intel_tex_2::bc7::opaque_fast_settings() }, &intel_tex_2::RgbaSurface { width: l.0 as u32, height: hh, stride: l.0 as u32 * 4, data: &b }) } }).collect();
        for r in rows { f.write_all(&r).unwrap() } }
    println!("{out} {w}x{h} mips {n}");
}
