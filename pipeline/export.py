"""Blender scene -> plain arrays: every evaluated mesh once, every instance, every shader graph, every picture's path. Nothing is simplified.
Runs inside Blender with the scene open; GAME = folder of the game. Started by ./make GAME export"""
import bpy, mathutils, json, os, sys, time, re, collections, numpy as np, math
sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import game
G = game.current(); OUT = game.folders(G)[1]; T0 = time.time(); [os.remove(os.path.join(OUT, f)) for f in os.listdir(OUT) if f.startswith('curves_')]
def log(*a): print('##', round(time.time()-T0), *a, flush=True)
sc = bpy.context.scene; FRAME = G['scene']['frame'] if G['scene']['frame'] is not None else sc.frame_current
for o in bpy.data.objects:                       # what the final render uses, not the viewport
    for m in o.modifiers:
        m.show_viewport = m.show_render
        if m.type == 'SUBSURF': m.levels = m.render_levels
sc.frame_set(FRAME); dg = bpy.context.evaluated_depsgraph_get()
# ---------------------------------------------------------------- shader graphs
images = {}
def img(i, node=None):
    p = bpy.path.abspath(i.filepath, library=i.library); k = (p, i.colorspace_settings.name)
    if i.packed_file or not os.path.exists(p):
        p = OUT+'/packed_%d.png' % len(images); i.save_render(p) if False else None
        c = i.copy(); c.filepath_raw = p; c.file_format = 'PNG'; c.save(); log('packed', i.name, p)
    if k not in images: images[k] = dict(id=len(images), path=p, srgb=i.colorspace_settings.name == 'sRGB', w=i.size[0], h=i.size[1], ch=i.channels, name=i.name, alpha=i.alpha_mode)
    return images[k]['id']
PROPS = ['operation', 'blend_type', 'data_type', 'use_clamp', 'clamp', 'clamp_factor', 'clamp_result', 'factor_mode', 'interpolation_type', 'projection', 'projection_blend', 'extension', 'interpolation', 'noise_dimensions', 'noise_type', 'normalize',
         'attribute_name', 'attribute_type', 'uv_map', 'direction_type', 'space', 'invert', 'vector_type', 'mode', 'voronoi_dimensions', 'feature', 'distance', 'wave_type', 'bands_direction', 'wave_profile', 'axis', 'distribution', 'clamp_type', 'from_instancer', 'layer_name', 'is_active_output']
def val(v):
    if hasattr(v, '__len__') and not isinstance(v, str): return [float(x) for x in v]
    return v if isinstance(v, (int, float, str, bool)) or v is None else None
def graph(nt):
    N = {}
    for n in nt.nodes:
        if n.type == 'FRAME': continue
        d = dict(t=n.bl_idname, p={k: val(getattr(n, k)) for k in PROPS if hasattr(n, k)}, i=[], o=[s.identifier for s in n.outputs], on=[s.name for s in n.outputs], mute=n.mute)
        for s in n.inputs:
            e = dict(id=s.identifier, n=s.name, ty=s.type)
            if hasattr(s, 'default_value'): e['v'] = val(s.default_value)
            if s.is_linked and s.links[0].is_valid and not s.links[0].is_muted: l = s.links[0]; e['l'] = [l.from_node.name, l.from_socket.identifier]
            d['i'].append(e)
        if n.type == 'GROUP' and n.node_tree: d['g'] = n.node_tree.name_full; groups.setdefault(n.node_tree.name_full, None)
        if n.type == 'TEX_IMAGE' and n.image: d['img'] = img(n.image)
        if n.type == 'VALTORGB': c = n.color_ramp; d['ramp'] = dict(i=c.interpolation, m=c.color_mode, e=[[e.position]+list(e.color) for e in c.elements])
        if n.type == 'CURVE_RGB': m = n.mapping; m.initialize(); d['curve'] = [[m.evaluate(m.curves[k], x/63) for x in range(64)] for k in range(4)]
        if n.type in ('VALUE', 'RGB'): d['v'] = val(n.outputs[0].default_value)
        if n.type == 'TEX_COORD' and n.object: d['obj'] = [x for r in n.object.matrix_world.inverted() for x in r]
        if n.type in ('TEX_IMAGE', 'TEX_NOISE', 'TEX_VORONOI', 'TEX_WAVE'):
            tm = n.texture_mapping; d['tm'] = dict(t=list(tm.translation), r=list(tm.rotation), s=list(tm.scale)) if (tuple(tm.translation), tuple(tm.rotation), tuple(tm.scale)) != ((0, 0, 0), (0, 0, 0), (1, 1, 1)) else None
        N[n.name] = d
    return N
groups = {}; mats = {}; mat_id = {}
def material(m):
    if m is None: return material_none()
    m = m.original; k = m.name_full
    if k not in mat_id: mat_id[k] = len(mat_id); mats[k] = dict(g=graph(m.node_tree) if m.node_tree and m.use_nodes else {}, disp=getattr(m, 'displacement_method', ''), name=m.name)
    return mat_id[k]
def material_none():
    if '' not in mat_id: mat_id[''] = len(mat_id); mats[''] = dict(g={}, name='')
    return mat_id['']
# ---------------------------------------------------------------- meshes
blob = open(OUT+'/geo.bin', 'wb'); pos = 0
def put(a):
    global pos
    a = np.ascontiguousarray(a); pad = (-pos) % 16; blob.write(b'\0'*pad); o = pos+pad; blob.write(a.tobytes()); pos = o+a.nbytes; return o
def fg(c, n, k, w=1, t=np.float32): a = np.empty(n*w, t); c.foreach_get(k, a); return a.reshape(n, w) if w > 1 else a
def islands(nv, e):
    p = np.arange(nv)
    while len(e):
        q = p.copy(); m = np.minimum(p[e[:, 0]], p[e[:, 1]]); np.minimum.at(q, e[:, 0], m); np.minimum.at(q, e[:, 1], m); np.minimum.at(q, p[e[:, 0]], m); np.minimum.at(q, p[e[:, 1]], m); q = q[q]
        if (q == p).all(): break
        p = q
    return p
NEED = set()                                     # attribute names any shader reads
def need():
    for m in bpy.data.materials:
        for t in ([m.node_tree] if m.node_tree else []): scan(t)
def scan(t, seen=set()):
    if t.name_full in seen and t.library is None and False: return
    for n in t.nodes:
        if n.type == 'ATTRIBUTE': NEED.add(n.attribute_name)
        if n.type == 'GROUP' and n.node_tree and n.node_tree.name_full not in seen: seen.add(n.node_tree.name_full); scan(n.node_tree)
need(); log('attributes', sorted(NEED))
meshes = []; mesh_id = {}
def export_mesh(o, me, name):
    me.calc_loop_triangles(); nt, nl, nv = len(me.loop_triangles), len(me.loops), len(me.vertices)
    if not nt: return -1
    co = fg(me.vertices, nv, 'co', 3); vi = fg(me.loops, nl, 'vertex_index', 1, np.int32); tl = fg(me.loop_triangles, nt, 'loops', 3, np.int32); pi = fg(me.loop_triangles, nt, 'polygon_index', 1, np.int32); nr = np.empty(nl*3, np.float32); me.corner_normals.foreach_get('vector', nr); nr = nr.reshape(-1, 3)
    mi = fg(me.polygons, len(me.polygons), 'material_index', 1, np.int32); slots = [s.material for s in o.material_slots] or [None]; ids = np.array([material(m) for m in slots], np.int32); tm = ids[np.clip(mi[pi], 0, len(ids)-1)]
    cols = [co[vi], nr]; names = []; fmt = []
    for l in me.uv_layers: a = np.empty(nl*2, np.float32); l.uv.foreach_get('vector', a); cols.append(a.reshape(-1, 2)); names.append(('uv', l.name, l.active_render)); fmt.append(2)
    for a in me.attributes:
        if a.name in NEED and a.name not in me.uv_layers and a.data_type in ('FLOAT', 'FLOAT_VECTOR', 'FLOAT_COLOR', 'BYTE_COLOR', 'INT', 'BOOLEAN', 'FLOAT2'):
            n = len(a.data); w, k = dict(FLOAT=(1, 'value'), INT=(1, 'value'), BOOLEAN=(1, 'value'), FLOAT_VECTOR=(3, 'vector'), FLOAT2=(2, 'vector'), FLOAT_COLOR=(4, 'color'), BYTE_COLOR=(4, 'color'))[a.data_type]
            v = np.empty(n*w, np.float32 if a.data_type != 'INT' and a.data_type != 'BOOLEAN' else (np.int32 if a.data_type == 'INT' else bool)); a.data.foreach_get(k, v); v = v.astype(np.float32).reshape(n, w); f = np.ones((n, 4), np.float32)
            if w == 1: f[:, :3] = v
            else: f[:, :w] = v; f[:, w:3] = 0
            if a.domain == 'POINT': f = f[vi]
            elif a.domain == 'FACE': lp = np.empty(nl, np.int32); lp[tl] = pi[:, None]; f = f[lp]
            elif a.domain == 'EDGE': f = np.zeros((nl, 4), np.float32)
            cols.append(f); names.append(('at', a.name, False)); fmt.append(4)
    isl = any(ISL.get(int(i)) for i in np.unique(tm))
    if isl: e = fg(me.edges, len(me.edges), 'vertices', 2, np.int32); lab = islands(nv, e); r = np.random.default_rng(1).random(nv).astype(np.float32); f = np.repeat(r[lab][vi][:, None], 4, 1); cols.append(f); names.append(('at', '#island', False)); fmt.append(4)
    # one vertex per distinct corner
    A = np.concatenate(cols, 1).astype(np.float32); u = tl.ravel(); B = A[u]; key = np.concatenate((vi[u][:, None].view(np.float32), B[:, 3:]), 1)+0.; h = np.ascontiguousarray(key).view(np.dtype((np.void, key.shape[1]*4))).ravel(); _, first, inv = np.unique(h, return_index=True, return_inverse=True); V = B[first]; idx = inv.reshape(-1, 3).astype(np.uint32)
    d = dict(name=name, nv=len(V), nt=nt, p=put(V[:, :3]), n=put(V[:, 3:6]), idx=put(idx), m=put(tm.astype(np.uint16)), at=[], bb=[co.min(0).tolist(), co.max(0).tolist()]); c = 6
    for nm, w in zip(names, fmt): d['at'].append([nm[0], nm[1], bool(nm[2]), put(V[:, c:c+w])]); c += w
    meshes.append(d); return len(meshes)-1
ISL = {}
def uses_island(m):
    st = [m.node_tree] if m and m.node_tree else []
    while st:
        t = st.pop()
        for n in t.nodes:
            if n.type == 'NEW_GEOMETRY' and n.outputs['Random Per Island'].is_linked: return True
            if n.type == 'GROUP' and n.node_tree: st.append(n.node_tree)
    return False
SKIP, KEEP = re.compile(G['scene']['skip']), re.compile(G['scene']['keep']); DOORS = [re.compile(d['parts']) for d in G['door']]
# instancer attributes (tint, age, glow), matched by order and checked by place
IA = {}
for o in sc.objects:
    if any(m.type == 'NODES' for m in o.modifiers) and not o.hide_render:
        try: gset = o.evaluated_get(dg).evaluated_geometry(); pc = gset.instances_pointcloud()
        except Exception as e: pc = None
        if not pc: continue
        n = len(pc.points); m = np.empty(n*16, np.float32); pc.attributes['instance_transform'].data.foreach_get('value', m); m = m.reshape(n, 16); at = {}
        for a in pc.attributes:
            if a.name in NEED:
                w, k = dict(FLOAT=(1, 'value'), FLOAT_VECTOR=(3, 'vector'), FLOAT_COLOR=(4, 'color'), BYTE_COLOR=(4, 'color'), INT=(1, 'value')).get(a.data_type, (0, 0))
                if w: v = np.empty(n*w, np.float32 if a.data_type != 'INT' else np.int32); a.data.foreach_get(k, v); v = v.astype(np.float32).reshape(n, w); f = np.ones((n, 4), np.float32); f[:, :3] = v if w == 1 else 0; f[:, :min(w, 4)] = v; at[a.name] = f
        if at: IA[o.name] = (dict((tuple(np.round(t[12:15], 3)), i) for i, t in enumerate(m)), at); log('instancer', o.name, n, list(at))
inst = []; ext = []; ex_names = []; miss = 0; counts = collections.Counter()
def pivot(o):          # part of which door? its own name or that of anything it hangs on
    while o:
        for k, d in enumerate(DOORS):
            if d.search(o.name): return k+1
        o = o.parent
    return 0
for i in dg.object_instances:
    o = i.object; oo = o.original; par = i.parent.original if i.is_instance and i.parent else None
    if o.type != 'MESH' or not (i.show_self or i.is_instance): continue
    root = par or oo
    if any(SKIP.search(q) and not KEEP.search(q) for q in (root.name, oo.name)): continue
    if root.hide_render or (not par and oo.hide_render): continue
    me = o.data; k = me.as_pointer(); mk = (k, tuple(s.material.name_full if s.material else '' for s in o.material_slots))
    if mk not in mesh_id:
        for s in o.material_slots:
            if s.material: q = material(s.material); ISL.setdefault(q, uses_island(s.material.original))
        mesh_id[mk] = export_mesh(o, me, oo.name)
    if mesh_id[mk] < 0: continue
    M = i.matrix_world; a = [-1]*1
    vis = (oo.visible_camera and root.visible_camera)*1 | (oo.visible_diffuse and root.visible_diffuse)*2 | (oo.visible_glossy and root.visible_glossy)*4 | (oo.visible_transmission and root.visible_transmission)*8 | (oo.visible_shadow and root.visible_shadow)*16
    x = [0, 0, 0, 1, 0, 0, 0, 1]                  # tint rgb a, age, glow
    if par and par.name in IA:
        L = (par.evaluated_get(dg).matrix_world.inverted() @ M).translation; j = IA[par.name][0].get(tuple(np.round(np.array(L, np.float32), 3)))
        if j is None: miss += 1
        else:
            for nm, f in IA[par.name][1].items():
                if nm == 'tint': x[:4] = f[j].tolist()
                elif nm == 'age': x[4] = float(f[j][0])
                elif nm == 'glow': x[5] = float(f[j][0])
    g = root.name.split('_')[0]; counts[g] += 1; rid = i.random_id & 0xffffffff
    inst.append([mesh_id[mk]]+[M[r][c] for r in range(3) for c in range(4)]+list(oo.color)+[rid/4294967295.]+x+[vis, pivot(oo) or pivot(root)]); ext.append(root.name if par else oo.name)
log('instances', len(inst), 'meshes', len(meshes), 'unmatched', miss, dict(counts), 'MB', pos >> 20)
# ---------------------------------------------------------------- hair-like things: rug pile and fringes, as thin 3-sided strands
curves = []
for o in sc.objects:
    if o.type == 'CURVES' and not o.hide_render:
        curves.append(o.name)
        e = o.evaluated_get(dg); d = e.data; n = len(d.points); nc = len(d.curves); p = np.empty(n*3, np.float32); d.position_data.foreach_get('vector', p); p = p.reshape(-1, 3); off = np.empty(nc+1, np.int32); d.curve_offset_data.foreach_get('value', off); r = d.attributes.get('radius'); rad = np.full(n, .0005, np.float32)
        if r: r.data.foreach_get('value', rad)
        ats = {}
        for a in d.attributes:
            if a.name in NEED or a.name == 'surface_uv_coordinate':
                w, k = dict(FLOAT=(1, 'value'), FLOAT_VECTOR=(3, 'vector'), FLOAT_COLOR=(4, 'color'), BYTE_COLOR=(4, 'color'), FLOAT2=(2, 'vector')).get(a.data_type, (0, 0))
                if w: v = np.empty(len(a.data)*w, np.float32); a.data.foreach_get(k, v); ats[a.name] = (a.domain, v.reshape(-1, w))
        np.savez(OUT+f'/curves_{o.name}.npz', p=p, off=off, rad=rad, m=np.array(o.matrix_world), mat=np.array([material(s.material) for s in o.material_slots] or [material_none()]), **{'a_'+k: v[1] for k, v in ats.items()}, **{'d_'+k: np.array(v[0]) for k, v in ats.items()}); log('curves', o.name, nc, n, float(rad.mean()), {k: v[0] for k, v in ats.items()}, [a.name for a in d.attributes])
# ---------------------------------------------------------------- the character, standing, with the weights of its rig merged to 11 simple bones
B = ['pelvis', 'thigh_l', 'shin_l', 'foot_l', 'thigh_r', 'shin_r', 'foot_r', 'toe_l', 'toe_r', 'arm_l', 'arm_r']
def bone(n):
    s, q = n[:2], n[2:]
    if s in ('l_', 'r_'):
        k = s[0]
        if q.startswith('upleg'): return B.index('thigh_'+k)
        if q.startswith('lowleg'): return B.index('shin_'+k)
        if q in ('foot', 'talocrural', 'subtalar', 'transversetarsal'): return B.index('foot_'+k)
        if q.startswith('ball'): return B.index('toe_'+k)
        if re.match('uparm|lowarm|wrist|hand|thumb|index|middle|ring|pinky|elbow', q): return B.index('arm_'+k)
    return 0
body = []; C = G['character']; bn = C.get('legs', [])+C.get('upper', [])+C.get('hidden', []); joints = {}
rig = bpy.data.objects[C['rig']] if C else None
for n in bn:
    o = bpy.data.objects[n]; o.hide_viewport = False; o.hide_render = False
    for m in o.modifiers:
        if m.type == 'SUBSURF': m.levels = 1
sc.frame_set(C.get('frame', FRAME)); dg = bpy.context.evaluated_depsgraph_get(); dg.update(); allg = set()
for n in bn:
    o = bpy.data.objects[n]; e = o.evaluated_get(dg); gi = {g.index: bone(g.name) for g in o.vertex_groups}; allg |= {g.name for g in o.vertex_groups if bone(g.name) == 0}
    me = bpy.data.meshes.new_from_object(e, preserve_all_data_layers=True, depsgraph=dg); W = np.zeros((len(me.vertices), len(B)), np.float32)
    for v in me.vertices:
        for g in v.groups: W[v.index, gi.get(g.group, 0)] += g.weight
    W /= np.maximum(W.sum(1, keepdims=True), 1e-6)
    for b in range(0, 12, 4):
        a = me.attributes.new(f'#w{b//4}', 'FLOAT_COLOR', 'POINT'); f = np.zeros((len(me.vertices), 4), np.float32); q = W[:, b:b+4]; f[:, :q.shape[1]] = q; a.data.foreach_set('color', f.ravel()); NEED.add(f'#w{b//4}')
    for s_ in o.material_slots:
        if s_.material: ISL.setdefault(material(s_.material), uses_island(s_.material.original))
    k = export_mesh(e, me, n); body.append(dict(mesh=k, name=n, m=[list(r) for r in e.matrix_world], legs=n in C['legs'], hidden=n in C.get('hidden', []), smooth=n in C.get('smooth', [])))
if C: joints = {b.name: list((rig.evaluated_get(dg).matrix_world @ b.matrix).translation) for b in rig.evaluated_get(dg).pose.bones}; log('body', [(meshes[b['mesh']]['name'], meshes[b['mesh']]['nt'], np.round(meshes[b['mesh']]['bb'], 2).tolist()) for b in body], 'on pelvis:', sorted(allg)[:60])
while any(v is None for v in groups.values()):
    for k in [k for k, v in groups.items() if v is None]: groups[k] = graph(next(g for g in bpy.data.node_groups if g.name_full == k))
np.array(inst, np.float32).tofile(OUT+'/inst.bin'); blob.close()
# ---------------------------------------------------------------- light: one sun, the sky, openings of rooms
sc.frame_set(FRAME); dg = bpy.context.evaluated_depsgraph_get(); lamps = [o for o in sc.objects if o.type == 'LIGHT' and not o.hide_render]
suns = [o for o in lamps if o.data.type == 'SUN' and G['scene']['sun'] in (None, o.name)]; portals = [o for o in lamps if o.data.type == 'AREA' and o.data.cycles.is_portal]
if len(suns) > 1: print('!! more than one sun, taking', suns[0].name, '- choose with [scene] sun = "name"')
for o in lamps:
    if o not in suns[:1] and o not in portals: print('!! the engine has no lamps yet:', o.name, 'gives no light. Glowing surfaces do.')
sun = None
if suns: e = suns[0].evaluated_get(dg); sun = dict(dir=list(e.matrix_world.to_3x3().col[2].normalized()), e=e.data.energy*2**getattr(e.data, 'exposure', 0), col=list(e.data.color), angle=max(e.data.angle, .001))
openings = []
for o in portals: M = o.evaluated_get(dg).matrix_world; d = o.data; r = M.to_3x3(); openings.append(dict(center=list(M.translation), normal=list(r.col[2].normalized()), u=list(r.col[0]*d.size/2), v=list(r.col[1]*(d.size_y if d.shape in ('RECTANGLE', 'ELLIPSE') else d.size)/2)))
rooms = []                                       # rooms drawn in Blender as an empty (or a hidden mesh) in the shape of a box
for q in G['room']:
    if not q['object']: rooms.append(None); continue
    o = bpy.data.objects.get(q['object'])
    if not o: raise SystemExit(f'!! [[room]] object "{q["object"]}" is not in the scene')
    M = o.evaluated_get(dg).matrix_world; k = o.empty_display_size; P = [mathutils.Vector(c) for c in o.bound_box] if o.type == 'MESH' else [mathutils.Vector((a, b, c))*k for a in (-1, 1) for b in (-1, 1) for c in (-1, 1)]; t = M.to_euler().z; P = [mathutils.Matrix.Rotation(-t, 3, 'Z') @ (M @ p-M.translation) for p in P]; lo, hi = [mathutils.Vector([f(p[i] for p in P) for i in range(3)]) for f in (min, max)]; c = M.translation+mathutils.Matrix.Rotation(t, 3, 'Z') @ ((lo+hi)/2); h = (hi-lo)/2
    rooms.append(dict(min=list(c-h), max=list(c+h), turn=math.degrees(t)))
doors = []                                       # where each door hangs and points, from the first object of its name: its origin is the hinge
for k, r in enumerate(DOORS):
    o = next((o for o in sc.objects if r.search(o.name) and not (o.parent and r.search(o.parent.name))), None)
    if not o: print('!! no object matches the parts of door', k+1); doors.append(None); continue
    P = [q.evaluated_get(dg).matrix_world @ mathutils.Vector(c) for q in [o]+list(o.children_recursive) if q.type == 'MESH' for c in q.evaluated_get(dg).bound_box]; h = o.evaluated_get(dg).matrix_world.translation; m = sum(P, mathutils.Vector())/max(len(P), 1)-h if P else mathutils.Vector((1, 0, 0)); m.z = 0; m.normalize()
    doors.append(dict(hinge=list(h.xy), leaf=math.degrees(math.atan2(m.y, m.x)), width=max([(p-h).dot(m) for p in P] or [.9])))
cam = sc.camera.evaluated_get(dg).matrix_world if sc.camera else None
json.dump(dict(curves=curves, body=body, joints=joints, meshes=meshes, inst_names=ext, inst_w=28, mats=mats, groups=groups, images=sorted(images.values(), key=lambda x: x['id']), sun=sun, openings=openings, doors=doors, rooms=rooms, camera=cam and dict(at=list(cam.translation), forward=[-x for x in cam.to_3x3().col[2]], up=list(cam.to_3x3().col[1]), fov=math.degrees(sc.camera.data.angle_x))), open(OUT+'/scene.json', 'w')); log('images', len(images), 'materials', len(mats), 'groups', len(groups), 'sun', sun, 'openings', len(openings))
