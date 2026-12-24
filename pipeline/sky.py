"""The world of the scene as a panorama, without the sun's disc (the engine draws and samples the sun itself). Runs inside Blender with the scene open. [scene] world_set turns a sun off that is built from other nodes."""
import bpy, json, os, sys, math, numpy as np
sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import game
G = game.current(); OUT = game.folders(G)[1]; sc = bpy.context.scene; sc.frame_set(G['scene']['frame'] if G['scene']['frame'] is not None else sc.frame_current)
for o in sc.objects: o.hide_render = True
w = sc.world.node_tree if sc.world else None
discs = [n for n in (w.nodes if w else []) if n.type == 'TEX_SKY' and getattr(n, 'sun_disc', False)]; lamp = any(o.type == 'LIGHT' and o.data.type == 'SUN' for o in sc.objects)
for k, v in G['scene']['world_set'].items():
    n, s = k.rsplit('.', 1); i = next((i for i in w.nodes[n].inputs if s in (i.name, i.identifier)), None) or next(i for i in w.nodes[n].inputs if i.name in ('Factor', 'Fac') and s in ('Factor', 'Fac'))
    for l in list(i.links): w.links.remove(l)
    i.default_value = v
cd = bpy.data.cameras.new('sky'); cam = bpy.data.objects.new('sky', cd); sc.collection.objects.link(cam); sc.camera = cam; cd.type = 'PANO'; cd.panorama_type = 'EQUIRECTANGULAR'; cam.location = (0, 0, 1.6); cam.rotation_euler = (math.pi/2, 0, 0)
r = sc.render; r.engine = 'CYCLES'; sc.cycles.samples = 16; sc.cycles.use_denoising = False; r.use_motion_blur = False; r.resolution_x, r.resolution_y, r.resolution_percentage = 4096, 2048, 100; r.use_compositing = False; r.use_sequencer = False; r.film_transparent = False
s = r.image_settings
if hasattr(s, 'media_type'): s.media_type = 'IMAGE'
s.file_format = 'OPEN_EXR'; s.color_depth = '16'; s.color_mode = 'RGB'; 
def shoot(name):
    r.filepath = OUT+'/'+name; bpy.ops.render.render(write_still=True); i = bpy.data.images.load(r.filepath); a = np.empty(4096*2048*4, np.float32); i.pixels.foreach_get(a); return a.reshape(2048, 4096, 4)
s.color_depth = '32'; full = shoot('sky_sun.exr') if discs and not lamp else None; s.color_depth = '16'      # a scene whose only sun is the disc in its sky texture: measured from the difference
for n in discs: n.sun_disc = False
a = shoot('sky.exr'); p = OUT+'/sun.json'; os.path.exists(p) and os.remove(p)
if full is not None:
    d = np.maximum(full-a, 0)[..., :3]; el = ((np.arange(2048)+.5)/2048-.5)*np.pi; W = np.cos(el)[:, None, None]*(np.pi/2048)**2; E = (d*W).sum((0, 1)); y, x = np.unravel_index(d.sum(2).argmax(), d.shape[:2]); q = d[:, :, 0:3].sum(2)*W[..., 0]; az = ((np.arange(4096)+.5)/4096-.5)*2*np.pi
    v = np.array([(q*(np.cos(el)[:, None]*np.sin(az)[None])).sum(), (q*(np.cos(el)[:, None]*np.cos(az)[None])).sum(), (q*np.sin(el)[:, None]).sum()]); v /= max(np.linalg.norm(v), 1e-9); e = float(E.max())
    if e > 0: json.dump(dict(dir=v.tolist(), e=e, col=(E/e).tolist(), angle=float(discs[0].sun_size)), open(p, 'w')); print('## sun of the sky texture', v.round(3), 'light', E.round(2))
m = a[1024:, :, :3].mean((0, 1)); np.savetxt(OUT+'/sky.txt', m); print('## sky max', a[:, :, :3].max(), 'mean up', m)
