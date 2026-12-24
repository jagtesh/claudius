"""Every [[view]] rendered by Cycles, to compare the engine with. Runs inside Blender with the scene open. A picture that is newer than the scene is kept."""
import bpy, mathutils, math, json, os, sys
sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import game
G = game.current(); BUILD, _, PACK = game.folders(G); OUT = BUILD+'/compare'; os.makedirs(OUT, exist_ok=True); sc = bpy.context.scene; r = sc.render; r.engine = 'CYCLES'; mine = os.path.getmtime(BUILD+'/.export')
try:
    pr = bpy.context.preferences.addons['cycles'].preferences; pr.compute_device_type = 'METAL'; pr.get_devices(); sc.cycles.device = 'GPU'
    for d in pr.devices: d.use = d.type == 'METAL'
except Exception as e: print('!! no graphics chip for Cycles, this will take long:', e)
r.resolution_x, r.resolution_y, r.resolution_percentage = 960, 540, 100; r.use_motion_blur = r.use_compositing = r.use_sequencer = False; r.film_transparent = False; sc.cycles.samples = 200; sc.cycles.use_adaptive_sampling = False; sc.cycles.use_denoising = True; sc.cycles.denoiser = 'OPENIMAGEDENOISE'; s = r.image_settings
if hasattr(s, 'media_type'): s.media_type = 'IMAGE'
s.file_format = 'OPEN_EXR'; s.color_depth = '16'; s.color_mode = 'RGB'; cd = bpy.data.cameras.new('view'); co = bpy.data.objects.new('view', cd); sc.collection.objects.link(co); cd.sensor_fit = 'HORIZONTAL'; cd.clip_start = .03; cd.clip_end = 5000; f0 = G['scene']['frame'] if G['scene']['frame'] is not None else sc.frame_current
for v in json.load(open(PACK+'/level.json'))['views']:
    p = f'{OUT}/{v["name"]}.exr'
    if os.path.exists(p) and os.path.getmtime(p) > mine: print('## kept', v['name']); continue
    sc.frame_set(v.get('frame', f0)); fw = mathutils.Vector(v['forward']).normalized(); rt = fw.cross(mathutils.Vector(v['up'])).normalized(); up = rt.cross(fw); co.matrix_world = mathutils.Matrix([[rt[k], up[k], -fw[k], v['at'][k]] for k in range(3)]+[[0, 0, 0, 1]]); cd.angle = math.radians(v['fov']); sc.camera = co; r.filepath = p; bpy.ops.render.render(write_still=True); print('## Cycles:', v['name'], flush=True)
