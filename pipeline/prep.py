"""Film scene -> light meshes grouped for baking. Saves OUT/prep.blend"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from common import *
import bmesh
sc = bpy.context.scene; sc.frame_set(1)
for o in sc.objects: pass
grp = {o.name: lib(o) for o in sc.objects}
piv = bpy.data.objects['DOOR_PIVOT_leaf']; closed = piv.matrix_world.to_euler().z
sc.frame_set(600); opened = piv.matrix_world.to_euler().z; log('door', closed, opened, piv.matrix_world.translation[:])
sc.frame_set(FRAME)
# drop what the bake never needs: people, life, lawn scatter, far trees
KILL = re.compile(r'BODY_|LIFE_|LAWN_grass|LAWN_trodden|LAWN_litter|LAWN_p_|HORIZON_far|HORIZON_tuft|.*_pills$|EXTERIOR_(grit|moss|leaf|twig|tuft|weed|litter)|SHELL_crumbs|DOOR_crumbs|DOOR_straws|YARD_mat_fibres|LIVING_rug_(cord|fringe)')
for o in list(sc.objects):
    if KILL.match(o.name) or (o.hide_render and o.type == 'MESH'): bpy.data.objects.remove(o, do_unlink=True)
log('objects', len(sc.objects))
# trees beyond the fence stay as shadow casters / bounce only via their collections (instanced empties)
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.make_local(type='ALL'); log('local')
for o in sc.objects: o['grp'] = grp.get(o.name, 'main')
for c in (bpy.data.objects, bpy.data.materials, bpy.data.node_groups, bpy.data.meshes):
    n = sum(1 for x in c if x.library)
    if n: log('still linked', c, n)
# ---- materials: replace everything that depends on the object with mesh attributes
def fix(nt, horizon=False):
    for n in list(nt.nodes):
        i = n.bl_idname
        def attr(name, out, src):
            a = nt.nodes.new('ShaderNodeAttribute'); a.attribute_type = 'GEOMETRY'; a.attribute_name = name
            for l in list(src.links): nt.links.new(a.outputs[out], l.to_socket)
        def uv(src_sock=None, dst=None):
            a = nt.nodes.new('ShaderNodeUVMap'); a.uv_map = 'bk_uv'
            if src_sock:
                for l in list(src_sock.links): nt.links.new(a.outputs[0], l.to_socket)
            if dst: nt.links.new(a.outputs[0], dst)
        if i == 'ShaderNodeTexCoord':
            if n.outputs['Object'].is_linked and not n.object: attr('bk_obj', 'Vector', n.outputs['Object'])
            if n.outputs['Generated'].is_linked: attr('bk_gen', 'Vector', n.outputs['Generated'])
            if n.outputs['UV'].is_linked: uv(n.outputs['UV'])
        elif i == 'ShaderNodeUVMap' and not n.uv_map: n.uv_map = 'bk_uv'
        elif i == 'ShaderNodeNormalMap' and not n.uv_map: n.uv_map = 'bk_uv'
        elif i == 'ShaderNodeObjectInfo':
            if n.outputs['Random'].is_linked: attr('bk_rand', 'Fac' if 'Fac' in [o.name for o in n.outputs] else 'Factor', n.outputs['Random'])
            if n.outputs['Color'].is_linked: attr('bk_col', 'Color', n.outputs['Color'])
        elif i == 'ShaderNodeAttribute' and n.attribute_type == 'INSTANCER': n.attribute_type = 'GEOMETRY'
        elif i == 'ShaderNodeTexImage' and not n.inputs['Vector'].is_linked: uv(dst=n.inputs['Vector'])
        elif i.startswith('ShaderNodeTex') and i != 'ShaderNodeTexImage' and n.inputs.get('Vector') and not n.inputs['Vector'].is_linked:
            a = nt.nodes.new('ShaderNodeAttribute'); a.attribute_name = 'bk_gen'; nt.links.new(a.outputs['Vector'], n.inputs['Vector'])
        elif i == 'ShaderNodeLightPath' and horizon and n.outputs['Is Camera Ray'].is_linked:
            v = nt.nodes.new('ShaderNodeValue'); v.outputs[0].default_value = 0
            for l in list(n.outputs['Is Camera Ray'].links): nt.links.new(v.outputs[0], l.to_socket)
for m in bpy.data.materials:
    if m.node_tree: fix(m.node_tree, m.name.startswith('HORIZON'))
for g in bpy.data.node_groups:
    if g.bl_idname == 'ShaderNodeTree': fix(g, g.name.startswith('HORIZON'))
log('materials')
# ---- transparent materials are drawn live, not baked
def is_glass(m):
    if not m or not m.node_tree: return False
    if re.search(r'glass|water|drop|pane|web|screen', m.name, re.I) and not re.search(r'shade|glaze|TREES|webbing|tv_screen|cobweb', m.name): return True
    return False
def tris(me): return sum(len(p.vertices)-2 for p in me.polygons)
def sel(obs):
    bpy.ops.object.select_all(action='DESELECT')
    for o in obs: o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
def decimate_mesh(me, ratio):
    t = bpy.data.objects.new('t', me.copy()); sc.collection.objects.link(t); m = t.modifiers.new('d', 'DECIMATE'); m.ratio = ratio
    sel([t]); bpy.ops.object.modifier_apply(modifier='d'); r = t.data; bpy.data.objects.remove(t); return r
def leaf_lod(me, keep, target, seed=0):
    """keep a random share of the loose parts, grown to cover the same area, then collapse each to about `target` triangles"""
    bm = bmesh.new(); bm.from_mesh(me); bm.verts.ensure_lookup_table(); rng = np.random.default_rng(seed); seen = set(); dele = []
    for v in bm.verts:
        if v.index in seen: continue
        st = [v]; isl = []; seen.add(v.index)
        while st:
            a = st.pop(); isl.append(a)
            for e in a.link_edges:
                b = e.other_vert(a)
                if b.index not in seen: seen.add(b.index); st.append(b)
        c = sum((a.co for a in isl), Vector())/len(isl); ext = max((a.co-c).length for a in isl)
        if ext > .22: continue                      # stems stay whole
        if rng.random() > keep: dele += isl; continue
        s = keep**-.45
        for a in isl: a.co = c+(a.co-c)*s
    if dele: bmesh.ops.delete(bm, geom=dele, context='VERTS')
    bm.to_mesh(me); bm.free()
# hero tree: thin the leaf meshes that get scattered, then realise the instances
src = {}
ng = bpy.data.node_groups.new('BK_realize', 'GeometryNodeTree'); ng.interface.new_socket('G', in_out='INPUT', socket_type='NodeSocketGeometry'); ng.interface.new_socket('G', in_out='OUTPUT', socket_type='NodeSocketGeometry')
a = ng.nodes.new('NodeGroupInput'); b = ng.nodes.new('GeometryNodeRealizeInstances'); c = ng.nodes.new('NodeGroupOutput'); ng.links.new(a.outputs[0], b.inputs[0]); ng.links.new(b.outputs[0], c.inputs[0])
dg = bpy.context.evaluated_depsgraph_get(); cnt = {}
for i in dg.object_instances:
    if i.is_instance and i.parent and i.parent.original.get('grp') == 'TREES':
        o = i.object.original; k = (i.parent.original.name, o.name, len(o.data.polygons), tuple(m.name for m in o.data.materials if m)); cnt[k] = cnt.get(k, 0)+1
names = {k[1] for k in cnt}
for n in names:
    o = bpy.data.objects[n]; t = tris(o.data); tgt = 46 if 'birch' not in n.lower() else None
    if o.data.users > 1: o.data = o.data.copy()
    r = .36
    if t > 40: o.data = decimate_mesh(o.data, r)
    log('leaf', n, t, tris(o.data))
for o in [o for o in sc.objects if o['grp'] == 'TREES' and o.type == 'MESH']:
    if any(m.type == 'NODES' for m in o.modifiers): m = o.modifiers.new('bk', 'NODES'); m.node_group = ng
# ---- group assignment
def group(o):
    n, g = o.name, o['grp']
    if n.startswith('HORIZON_') : return 'near' if re.match(r'HORIZON_(house_(A|B|B4|C1|C2|C3|shed|shed2)$|trampoline|umbrella|playset)', n) else 'wires' if re.match(r'HORIZON_(wire|pole)', n) else None
    if g == 'TREES': return 'tree'
    if n.startswith('TREES_fallen'): return None
    if g == 'PLANTS': return 'yard' if re.match(r'PLANTS_(vegbox|pot_|trowel|label|bed_|vegsoil|potsoil|deadpot)', n) else 'plants'
    if n == 'LAWN_soil' or n == 'EXTERIOR_patio': return 'ground'
    if g == 'LAWN': return None
    if n in ('SHELL_floor',): return 'ground'
    if n.startswith('LIVING_rug'): return 'rug' if n == 'LIVING_rug_base' else None
    if g == 'DOOR':
        p = o.parent
        while p:
            if p.name == 'DOOR_PIVOT_leaf': return 'leaf'
            p = p.parent
        return 'shell'
    return {'SHELL': 'shell', 'LIVING': 'living', 'KITCHEN': 'kitchen', 'PROPS': 'props', 'EXTERIOR': 'house', 'YARD': 'yard'}.get(g)
CAP = dict(shell=9000, living=5000, kitchen=6000, props=1800, house=12000, yard=6000, near=5000, wires=900, leaf=1500, tree=10**9, plants=10**9, ground=10**9, rug=10**9)
groups = {}; fine = []
for o in list(sc.objects):
    if o.type in ('MESH', 'CURVE', 'CURVES') :
        g = group(o)
        if g is None or o.type == 'CURVES': 
            if o.type == 'CURVES' or not o.name.startswith('HORIZON'): bpy.data.objects.remove(o, do_unlink=True)
            continue
        groups.setdefault(g, []).append(o)
# bring the door to closed for coordinates
piv = bpy.data.objects['DOOR_PIVOT_leaf']
for e in [o for o in sc.objects if o.type == 'EMPTY' and o['grp'] == 'DOOR']: e.animation_data_clear()
piv.rotation_mode = 'XYZ'; piv.rotation_euler = (0, 0, closed); bpy.context.view_layer.update()
sc['door_open'] = opened; sc['door_closed'] = closed; sc['door_pivot'] = piv.matrix_world.translation[:]
for g, obs in groups.items():
    sel(obs); bpy.ops.object.make_single_user(object=True, obdata=True); 
    for o in obs:
        for m in list(o.modifiers):
            if m.type == 'SUBSURF': m.levels = min(m.levels, 1)
    bpy.ops.object.convert(target='MESH'); obs = [o for o in bpy.context.selected_objects if o.type == 'MESH' and len(o.data.polygons)]
    rng = np.random.default_rng(5); t0 = sum(tris(o.data) for o in obs); glass = []; keep = []
    for o in obs:
        me = o.data
        if me.shape_keys: o.shape_key_clear()
        n = len(me.vertices); co = np.empty(n*3, np.float32); me.vertices.foreach_get('co', co); q = co.reshape(-1, 3); lo, hi = q.min(0), q.max(0)
        for nm, v in (('bk_obj', q), ('bk_gen', (q-lo)/np.maximum(hi-lo, 1e-6))):
            at = me.attributes.new(nm, 'FLOAT_VECTOR', 'POINT'); at.data.foreach_set('vector', v.astype(np.float32).ravel())
        at = me.attributes.new('bk_rand', 'FLOAT', 'POINT'); at.data.foreach_set('value', np.full(n, rng.random(), np.float32))
        at = me.attributes.new('bk_col', 'FLOAT_COLOR', 'POINT'); at.data.foreach_set('color', np.tile(np.array(o.color, np.float32), n))
        L = me.uv_layers
        if len(L):
            s = next((l for l in L if l.active_render), L[0]); u = np.empty(len(me.loops)*2, np.float32); s.data.foreach_get('uv', u)
            while len(L) > 6: L.remove(L[-1])
            if g != 'plants' or True: d = L.new(name='bk_uv'); d.data.foreach_set('uv', u)
        ms = [m for m in me.materials]
        gl = [is_glass(m) for m in ms]
        t = tris(me)
        if g == 'plants':
            if re.search(r'chips', o.name): r = .10
            elif re.search(r'lav|tuft|sedge|strap', o.name): leaf_lod(me, .65, 0, len(keep)); r = .45
            elif re.search(r'leaf_', o.name): r = .12
            elif t > 3000: leaf_lod(me, .75, 0, len(keep)); r = .45
            else: r = .4
        elif t > CAP[g]: r = (CAP[g]*(t/CAP[g])**.25)/t
        elif g in ('props', 'kitchen', 'living', 'yard', 'house') and t > 500: r = .75
        else: r = 1
        if g == 'tree': r = .30 if o.name in ('TREES_hero_wood', 'TREES_birch_wood') else 1
        # thin layers over other surfaces (trim, tiles, siding, doors, boards): simplifying them uncovers the unlit surface beneath
        if g in ('shell', 'house', 'leaf', 'living') or re.search(r'PROPS_.*(hoodie|coat|cap|jacket|backpack|bag|book|mug)|KITCHEN_(tiles|base_cab|wall_cab|counter|range|hood|fridge|micro|table)|YARD_(fence|shed|gap|gate|compost_b|crate)', o.name): r = 1
        if r < 1: m = o.modifiers.new('d', 'DECIMATE'); m.ratio = r
        sc_ = o.matrix_world.to_scale(); area = sum(p.area for p in me.polygons)*abs(sc_.x*sc_.y)
        PRINT = re.search(r'book|mug|cover|hoodie|backpack|remote|jar|chukka|sneaker|plushdog|butter|towel|alarm|clock|dogbowl', o.name)      # has a picture on it: needs texture, not vertex colour
        if (g in ('props', 'yard', 'house', 'living', 'kitchen', 'shell') and t > 2500 and area/t < 1.6e-5 and not PRINT) or re.search(r'PROPS_(mat_fib|doormat|mat_)|basket', o.name):
            log('  fine', o.name, t, area/t*1e6); fine.append(o)
        elif g not in ('ground', 'leaf') and gl and all(gl): glass.append(o)
        else: keep.append(o)
    def finish(obs, name):
        sel(obs); bpy.ops.object.convert(target='MESH'); bpy.ops.object.parent_clear(type='CLEAR_KEEP_TRANSFORM')
        if len(obs) > 1: bpy.ops.object.join()
        o = bpy.context.view_layer.objects.active; bpy.ops.object.transform_apply(location=True, rotation=True, scale=True); o.name = name; o.data.name = name; o['bk'] = name; return o
    if g == 'ground':
        for o in keep: finish([o], 'G_'+o.name)
        continue
    o = finish(keep, 'B_'+g); log(g, 'objects', len(obs), 'tris', t0, '->', tris(o.data), 'uv', [l.name for l in o.data.uv_layers], 'mats', len(o.data.materials))
    if glass: q = finish(glass, 'X_'+g); log('  glass', tris(q.data), [m.name for m in q.data.materials])
o = finish(fine, 'B_fine'); log('fine', tris(o.data))
bpy.data.orphans_purge(do_recursive=True)
bpy.ops.file.make_paths_absolute()
log('missing images', [i.filepath for i in bpy.data.images if i.source == 'FILE' and not i.packed_file and not os.path.exists(i.filepath)])
bpy.ops.wm.save_as_mainfile(filepath=OUT+'/prep.blend', relative_remap=False, compress=False); log('saved')
