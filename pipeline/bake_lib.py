from common import *
def albedo(o, out, res):
    sc = bpy.context.scene; l = o.data.uv_layers.new(name='LM'); l = o.data.uv_layers['LM']; o.data.uv_layers.active = l
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.smart_project(angle_limit=1.2, island_margin=.002, margin_method='FRACTION', correct_aspect=False, scale_to_bounds=False)
    bpy.ops.uv.select_all(action='SELECT'); bpy.ops.uv.pack_islands(rotate=True, scale=True, margin_method='FRACTION', margin=.002, shape_method='CONVEX'); bpy.ops.object.mode_set(mode='OBJECT')
    im = bpy.data.images.new(out, res, res, alpha=False, float_buffer=True); im.colorspace_settings.name = 'Linear Rec.709'
    for m in o.data.materials:
        n = m.node_tree.nodes.new('ShaderNodeTexImage'); n.image = im
        for q in m.node_tree.nodes: q.select = False
        n.select = True; m.node_tree.nodes.active = n
    b = sc.render.bake; b.use_pass_direct = b.use_pass_indirect = False; b.use_pass_color = True; b.margin = 8; b.target = 'IMAGE_TEXTURES'
    bpy.ops.object.bake(type='DIFFUSE'); im.filepath_raw = f'{OUT}/{out}.exr'; im.file_format = 'OPEN_EXR'; im.save(); log('albedo', out)
def mesh(o, out, uv, extra=()):
    me = o.data; me.calc_loop_triangles(); n = len(me.vertices); co = np.empty(n*3, np.float32); me.vertices.foreach_get('co', co); T = len(me.loop_triangles)
    lt = np.empty(T*3, np.int32); me.loop_triangles.foreach_get('loops', lt); vt = np.empty(T*3, np.int32); me.loop_triangles.foreach_get('vertices', vt)
    nn = np.empty(len(me.loops)*3, np.float32); me.corner_normals.foreach_get('vector', nn); u = np.empty(len(me.loops)*2, np.float32); me.uv_layers[uv].data.foreach_get('uv', u)
    d = dict(co=co.reshape(-1, 3), tri=vt.reshape(-1, 3), nor=nn.reshape(-1, 3)[lt].astype(np.float16), uv=u.reshape(-1, 2)[lt])
    for x in extra: v = np.empty(n, np.float32); me.attributes[x].data.foreach_get('value', v); d[x] = v
    np.savez(f'{OUT}/{out}.npz', **d); log('mesh', out, n, T)
