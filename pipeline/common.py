import bpy, re, sys, os, time, numpy as np
from mathutils import Matrix, Vector
OUT = os.environ['BK_OUT']; T0 = time.time()
def log(*a): print('##', round(time.time()-T0), *a, flush=True)
FRAME = 1200
def lib(o): return o.library.filepath.split('/')[-1][:-6] if o.library else 'main'
def gpu(samples=64):
    sc = bpy.context.scene; p = bpy.context.preferences.addons['cycles'].preferences
    p.compute_device_type = 'METAL'; p.refresh_devices()
    for d in p.devices: d.use = d.type == 'METAL'
    sc.render.engine = 'CYCLES'; sc.cycles.device = 'GPU'; sc.cycles.samples = samples
    sc.render.use_compositing = False; sc.render.use_sequencer = False; sc.render.use_motion_blur = False
    sc.render.resolution_percentage = 100
    sc.view_settings.view_transform = 'Raw'; sc.view_settings.look = 'None'
    if sc.animation_data: sc.animation_data_clear()
    sc.view_settings.exposure = 0
def exr(sc, alpha=False):
    s = sc.render.image_settings; s.file_format = 'OPEN_EXR'; s.color_depth = '16'; s.color_mode = 'RGBA' if alpha else 'RGB'; s.exr_codec = 'ZIP'
