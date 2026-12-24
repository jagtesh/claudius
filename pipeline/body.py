"""The man's trousers and shoes: standing pose, bone weights merged to 7 simple bones, plain colour baked to one texture."""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from common import *
sc = bpy.context.scene; F = int(os.environ.get('BK_F', 610)); sc.frame_set(F); names = ['BODY_jeans', 'BODY_shoe_l', 'BODY_shoe_r', 'BODY_sock', 'BODY_torso']
rig = bpy.data.objects['BODY_rig']; J = {b.name: (rig.matrix_world @ b.matrix).translation[:] for b in rig.pose.bones}; log(J)
B = ['pelvis', 'thigh_l', 'shin_l', 'foot_l', 'thigh_r', 'shin_r', 'foot_r', 'toe_l', 'toe_r']
def bone(n):
    s = n[:2]; q = n[2:]
    if s in ('l_', 'r_'):
        k = s[0]
        if q.startswith('upleg'): return B.index('thigh_'+k)
        if q.startswith('lowleg'): return B.index('shin_'+k)
        if q in ('foot', 'talocrural', 'subtalar', 'transversetarsal'): return B.index('foot_'+k)
        if q.startswith('ball'): return B.index('toe_'+k)
    return 0
for o in list(sc.objects):
    if o.name not in names and o != rig: bpy.data.objects.remove(o, do_unlink=True)
bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.make_local(type='ALL'); obs = []
for n in names:
    o = bpy.data.objects[n]; o.hide_render = False; o.hide_viewport = False
    for m in o.modifiers:
        if m.type == 'SUBSURF': m.levels = m.render_levels = 1 if n == 'BODY_jeans' else 0
        log(n, m.type, len(o.data.polygons))
    if o.data.shape_keys is None and False: pass
    gi = {g.index: bone(g.name) for g in o.vertex_groups}
    dg = bpy.context.evaluated_depsgraph_get(); e = o.evaluated_get(dg); me = bpy.data.meshes.new_from_object(e, preserve_all_data_layers=True, depsgraph=dg); W = np.zeros((len(me.vertices), 9), np.float32)
    for v in me.vertices:
        for g in v.groups: W[v.index, gi.get(g.group, 0)] += g.weight
    W /= np.maximum(W.sum(1, keepdims=True), 1e-6); q = bpy.data.objects.new('E_'+n, me); q.matrix_world = o.matrix_world; sc.collection.objects.link(q)
    for b in range(9): a = me.attributes.new(f'w{b}', 'FLOAT', 'POINT'); a.data.foreach_set('value', W[:, b])
    s = next((l for l in me.uv_layers if l.active_render), None); log(n, [l.name for l in me.uv_layers], len(me.polygons)); obs.append(q)
    if n.startswith('BODY_shoe'): m = q.modifiers.new('d', 'DECIMATE'); m.ratio = .12
bpy.ops.object.select_all(action='DESELECT')
for q in obs: q.select_set(True)
bpy.context.view_layer.objects.active = obs[0]; bpy.ops.object.convert(target='MESH')
for m in bpy.data.materials:                      # Generated coordinates: from bounds
    pass
bpy.ops.object.join(); o = bpy.context.view_layer.objects.active; bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
import bake_lib as BL
for x in list(sc.objects):
    if x != o: x.hide_render = True
gpu(24); sc.cycles.use_denoising = False; o.hide_render = False
BL.albedo(o, 'a_body', 2048); BL.mesh(o, 'm_body', 'LM', extra=[f'w{b}' for b in range(9)]); np.savez(OUT+'/joints.npz', **{k: np.array(v) for k, v in J.items()})
