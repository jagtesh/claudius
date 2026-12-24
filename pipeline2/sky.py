"""The film's sky as a panorama, without the sun's disc (the game draws and samples the sun itself)."""
import bpy, os, math
sc = bpy.context.scene; sc.frame_set(1200)
for o in list(sc.objects):
    if o != sc.camera: o.hide_render = True
w = sc.world.node_tree; w.nodes['Background.001'].inputs['Strength'].default_value = 0; w.nodes['Mix Shader'].inputs[0].default_value = 0
for l in list(w.links):
    if l.to_node.name == 'Mix Shader' and l.to_socket.name == 'Factor': w.links.remove(l)
cam = sc.camera
if cam.library or cam.data.library: cd = bpy.data.cameras.new('p'); cam = bpy.data.objects.new('p', cd); sc.collection.objects.link(cam); sc.camera = cam
cam.animation_data_clear(); cam.parent = None; cam.constraints.clear(); cam.data.type = 'PANO'; cam.data.panorama_type = 'EQUIRECTANGULAR'; cam.data.dof.use_dof = False; cam.location = (0, 8, 1.6); cam.rotation_mode = 'XYZ'; cam.rotation_euler = (math.pi/2, 0, 0)
sc.cycles.samples = 16; sc.cycles.use_denoising = False; sc.render.use_motion_blur = False; sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 4096, 2048, 100; sc.render.use_compositing = False; sc.render.use_sequencer = False
s = sc.render.image_settings; s.file_format = 'OPEN_EXR'; s.color_depth = '16'; s.color_mode = 'RGB'; sc.render.filepath = os.environ['RT_OUT']+'/sky.exr'; bpy.ops.render.render(write_still=True)
import numpy as np
i = bpy.data.images.load(sc.render.filepath); a = np.empty(4096*2048*4, np.float32); i.pixels.foreach_get(a); a = a.reshape(2048, 4096, 4); print('## sky max', a[:, :, :3].max(), 'mean up', a[1024:, :, :3].mean((0, 1)), 'mean down', a[:1024, :, :3].mean((0, 1)))
