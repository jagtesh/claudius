"""Path-traced pictures from the untouched film scene: floors, patio, lawn, tree cards, panorama. Also grass data."""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from common import *
import json, math
want = os.environ.get('BK_VIEWS', 'grass,floor,ground,irr,cards,pano').split(','); Q = float(os.environ.get('BK_Q', 1))
sc = bpy.context.scene; sc.frame_set(FRAME); piv = bpy.data.objects['DOOR_PIVOT_leaf']
gpu(64); sc.render.use_persistent_data = True; sc.cycles.use_denoising = True
for o in sc.objects:
    if o.name.startswith(('BODY_', 'LIFE_')): o.hide_render = True
def eye(pred):
    for o in bpy.data.objects: o.visible_camera = bool(pred(o))
cam = bpy.data.objects.new('BKCAM', bpy.data.cameras.new('BKCAM')); sc.collection.objects.link(cam); sc.camera = cam; cam.data.clip_start = .01; cam.data.clip_end = 5000
def shot(name, w, h, spp, alpha=False):
    sc.render.resolution_x, sc.render.resolution_y = max(8, int(w*Q)), max(8, int(h*Q)); sc.cycles.samples = spp; sc.render.film_transparent = alpha; exr(sc, alpha)
    sc.render.filepath = f'{OUT}/{name}.exr'; bpy.ops.render.render(write_still=True); log('shot', name)
def top(name, x0, x1, y0, y1, z, w, spp):
    cam.rotation_mode = 'XYZ'; cam.data.type = 'ORTHO'; cam.data.ortho_scale = max(x1-x0, y1-y0); cam.location = ((x0+x1)/2, (y0+y1)/2, z); cam.rotation_euler = (0, 0, 0); shot(name, w, round(w*(y1-y0)/(x1-x0)), spp)
def door(deg):
    for o in bpy.data.objects:
        if o.name.startswith('DOOR_PIVOT'): o.animation_data_clear()
    piv.rotation_mode = 'XYZ'; piv.rotation_euler = (0, 0, math.radians(deg)); bpy.context.view_layer.update()
door(97.2)
if 'grass' in want:
    dg = bpy.context.evaluated_depsgraph_get(); inst = {}; meshes = {}; HOST = ('LAWN_grass', 'LAWN_trodden', 'LAWN_litter')
    for host in HOST:
        ev = bpy.data.objects[host].evaluated_get(dg); gs = ev.evaluated_geometry(); pc = gs.instances_pointcloud()
        if not pc: log('no instances', host); continue
        log(host, len(pc.points), [(a.name, a.data_type) for a in pc.attributes]); at = pc.attributes.get('tint')
        if at:
            colr = 'COLOR' in at.data_type; v = np.empty(len(pc.points)*(4 if colr else 3), np.float32); at.data.foreach_get('color' if colr else 'vector', v); inst[host+'_tint'] = v.reshape(len(pc.points), -1)
            m = np.empty(len(pc.points)*16, np.float32); pc.attributes['instance_transform'].data.foreach_get('value', m); inst[host+'_pt'] = m.reshape(-1, 16)
    rows = []; ids = {}
    for i in dg.object_instances:
        if i.is_instance and i.parent and i.parent.original.name in HOST:
            o = i.object; k = o.original.name
            if k not in ids:
                ids[k] = len(ids); me = o.data; me.calc_loop_triangles(); n = len(me.vertices); co = np.empty(n*3, np.float32); me.vertices.foreach_get('co', co)
                t = np.empty(len(me.loop_triangles)*3, np.int32); me.loop_triangles.foreach_get('vertices', t); c = me.attributes.get('Col'); col = np.ones((n, 4), np.float32)
                if c:
                    b = np.empty(len(c.data)*4, np.float32); c.data.foreach_get('color', b); b = b.reshape(-1, 4)
                    if c.domain == 'POINT': col = b
                    else: lv = np.empty(len(me.loops), np.int32); me.loops.foreach_get('vertex_index', lv); col[lv] = b
                meshes[f'v{ids[k]}'] = co.reshape(-1, 3); meshes[f't{ids[k]}'] = t.reshape(-1, 3); meshes[f'c{ids[k]}'] = col
                meshes[f'm{ids[k]}'] = np.array([k+'|'+','.join(m.name for m in me.materials if m)])
            rows.append([ids[k]]+[x for r in i.matrix_world for x in r][:12])
    np.savez_compressed(OUT+'/grass.npz', rows=np.array(rows, np.float32), **inst, **meshes); log('grass', len(rows), len(ids))
    for n in bpy.data.materials['LAWN_blade'].node_tree.nodes: log(n.bl_idname, n.name, getattr(n, 'operation', ''), getattr(n, 'blend_type', ''), [(i.name, (round(i.default_value, 3) if isinstance(i.default_value, float) else [round(x, 3) for x in i.default_value] if hasattr(i.default_value, '__len__') and not isinstance(i.default_value, str) else i.default_value)) for i in n.inputs if hasattr(i, 'default_value') and not i.is_linked][:6], [i.name+'<-'+l.from_node.name+'.'+l.from_socket.name for i in n.inputs for l in i.links], getattr(n, 'attribute_name', ''))
if 'floor' in want:
    f = lambda o: o.name.startswith(('SHELL_floor', 'SHELL_core', 'SHELL_hall_core', 'SHELL_crumbs', 'LIVING_rug', 'SHELL_hall_floor'))
    eye(f)
    for n in bpy.data.materials['SHELL_floor'].node_tree.nodes:      # no gloss: the game adds the reflection itself
        if n.type == 'BSDF_PRINCIPLED':
            for k in ('Specular IOR Level', 'Coat Weight', 'Sheen Weight'):
                for l in list(n.inputs[k].links): bpy.data.materials['SHELL_floor'].node_tree.links.remove(l)
                n.inputs[k].default_value = 0
    for nm, z in (('floor_closed', 0), ('floor_open', 97.2)): door(z); top(nm, -3.6, 4.4, -5.66, -0.16, 2.4, 4096, 128)
    top('floor_hall', -0.7, 0.3, -8.3, -5.66, 1.9, 768, 128)
if 'ground' in want:
    eye(lambda o: o.name.startswith(('LAWN_', 'TREES_fallen', 'EXTERIOR_patio', 'EXTERIOR_grit', 'EXTERIOR_moss', 'EXTERIOR_leaf', 'EXTERIOR_tuft', 'EXTERIOR_weed', 'EXTERIOR_twig', 'EXTERIOR_litter')))
    top('patio', -4, 4, 0, 3.6, 30, 4096, 64); top('lawn', -8, 8, 0, 17, 30, 6144, 48)
if 'cards' in want:
    C = Vector((0, 8, 1.6)); T = [o for o in bpy.data.objects if o.type == 'EMPTY' and o.instance_type == 'COLLECTION' and o.name.startswith('HORIZON_')]; meta = []
    cam.data.type = 'PERSP'; cam.location = C; cam.rotation_mode = 'QUATERNION'
    for o in T:
        obs = [x for x in o.instance_collection.all_objects]
        P_ = np.array([(o.matrix_world @ x.matrix_world @ Vector(c))[:] for x in obs if x.type == 'MESH' for c in x.bound_box]); mid = Vector((P_.min(0)+P_.max(0))/2)
        d = (mid-C); D = d.length; q = d.to_track_quat('-Z', 'Y'); cam.rotation_quaternion = q; L = (P_-np.array(C)) @ np.array(q.to_matrix()); u = L[:, :2]/np.maximum(-L[:, 2:3], .5); hw, hh = np.minimum(np.abs(u).max(0), 2.2)
        cam.data.sensor_fit = 'HORIZONTAL'; cam.data.lens_unit = 'FOV'; cam.data.angle = 2*math.atan(hw); w = float(np.clip(math.degrees(2*math.atan(hw))*36, 160, 2000)); h = w*hh/hw
        nm = 'card_%02d' % len(meta); ns = {x.name for x in obs}; eye(lambda x: x == o or x.name in ns); shot(nm, round(w), round(h), 32, True)
        R = q.to_matrix(); meta.append(dict(file=nm, name=o.name, c=list(mid), r=list(R.col[0]*float(hw)*D), u=list(R.col[1]*float(hh)*D), d=D)); json.dump(meta, open(OUT+'/cards.json', 'w'))
if 'pano' in want:
    NEAR = re.compile(r'HORIZON_(house_(A|B|B4|C1|C2|C3|shed|shed2)$|trampoline|umbrella|playset|wire|pole|tuft)')
    eye(lambda o: o.name.startswith('HORIZON') and not NEAR.match(o.name) and o.type != 'EMPTY')
    cam.rotation_mode = 'XYZ'; cam.data.type = 'PANO'; cam.data.panorama_type = 'EQUIRECTANGULAR'; cam.location = (0, 8, 1.6); cam.rotation_euler = (math.pi/2, 0, 0); shot('pano', 8192, 4096, 32)
if 'irr' in want:
    m = bpy.data.materials.new('BKW'); m.use_nodes = True; b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'); b.inputs['Base Color'].default_value = (1, 1, 1, 1); b.inputs['Roughness'].default_value = 1; b.inputs['Specular IOR Level'].default_value = 0
    o = bpy.data.objects['LAWN_soil']; s = bpy.data.objects.new('IRR', o.data.copy()); s.matrix_world = o.matrix_world; s.data.materials.clear(); s.data.materials.append(m); sc.collection.objects.link(s)
    for x in sc.objects:
        if x.name.startswith(('LAWN_', 'TREES_fallen')): x.hide_render = True
    eye(lambda o: o.name == 'IRR'); top('irr', -8, 8, 0, 17, 30, 1536, 96)
if 'refs' in want:
    eye(lambda o: True); cam.data.type = 'PERSP'; cam.data.lens_unit = 'FOV'; cam.data.angle = math.radians(80); cam.rotation_mode = 'XYZ'
    for nm, p, yaw, pitch in (('ref_room', (-1.7, -4.6, 1.6), -20, -12), ('ref_kitchen', (-1, -1.5, 1.6), -120, -8), ('ref_yard', (0, 1, 1.5), 0, 0), ('ref_house', (-1, 12, 1.5), 180, 0), ('ref_tree', (-1, 6, 1.5), 40, 20)): cam.location = p; cam.rotation_euler = (math.radians(90+pitch), 0, math.radians(yaw)); shot(nm, 1280, 720, 48)
