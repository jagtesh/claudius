"""Cycles light baked into texture atlases and vertex colours. BK_BAKE=names  BK_RES  BK_SPP"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from common import *
import math
want = os.environ['BK_BAKE'].split(','); RES = int(os.environ.get('BK_RES', 4096)); SPP = int(os.environ.get('BK_SPP', 64))
sc = bpy.context.scene; sc.frame_set(FRAME); gpu(SPP); sc.cycles.use_denoising = True; sc.cycles.use_adaptive_sampling = True; sc.cycles.adaptive_threshold = .03; sc.cycles.caustics_reflective = sc.cycles.caustics_refractive = False
g = bpy.data.materials.new('BK_green'); g.use_nodes = True; b = next(n for n in g.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'); b.inputs['Base Color'].default_value = (.075, .11, .03, 1); b.inputs['Roughness'].default_value = 1
s = bpy.data.objects['G_LAWN_soil']; s.data.materials.clear(); s.data.materials.append(g)
p = Vector(sc['door_pivot'])
def door(deg): bpy.data.objects['B_leaf'].matrix_world = Matrix.Translation(p) @ Matrix.Rotation(-math.radians(deg) if sc['door_open'] < 0 else -math.radians(deg)*(-1 if sc['door_open'] > 0 else 1), 4, 'Z') @ Matrix.Translation(-p); bpy.context.view_layer.update()
def pick(o): 
    bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active = o
used = lambda o: {n.uv_map for m in o.data.materials if m for t in [m.node_tree]+[x.node_tree for x in m.node_tree.nodes if x.type == 'GROUP' and x.node_tree] for n in t.nodes if n.bl_idname in ('ShaderNodeUVMap', 'ShaderNodeNormalMap', 'ShaderNodeTangent')} | {'bk_uv'}
def unwrap(o):
    if 'LM' in o.data.uv_layers: return
    u = used(o)
    for n in [l.name for l in o.data.uv_layers if l.name not in u]: o.data.uv_layers.remove(o.data.uv_layers[n])
    l = o.data.uv_layers.new(name='LM'); o.data.uv_layers.active = l
    face_out(o); l = o.data.uv_layers['LM']; box_unwrap(o.data, l, RES); log('unwrapped', o.name)
TREE = []
def face_out(o):
    """Turn every connected piece so its front looks into open space. Many source faces point inwards (Cycles never cared), and a bake only sees the front."""
    from mathutils.bvhtree import BVHTree
    if not TREE:
        V, T, k = [], [], 0
        for q in sc.objects:
            if q.name.startswith(('B_', 'G_')) and q.name not in ('B_tree', 'B_plants', 'B_fine'):
                m = q.data; m.calc_loop_triangles(); c = np.empty(len(m.vertices)*3, np.float32); m.vertices.foreach_get('co', c); t = np.empty(len(m.loop_triangles)*3, np.int32); m.loop_triangles.foreach_get('vertices', t); V.append(c.reshape(-1, 3)); T.append(t.reshape(-1, 3)+k); k += len(m.vertices)
        TREE.append(BVHTree.FromPolygons(np.concatenate(V).tolist(), np.concatenate(T).tolist())); log('ray tree')
    me = o.data; F = len(me.polygons); L = len(me.loops); g = lambda c, n, k, t: (lambda a: (c.foreach_get(n, a), a)[1])(np.empty(k, t))
    ls, lt = g(me.polygons, 'loop_start', F, np.int32), g(me.polygons, 'loop_total', F, np.int32); vi, ei = g(me.loops, 'vertex_index', L, np.int32), g(me.loops, 'edge_index', L, np.int32); N, C, A = g(me.polygons, 'normal', F*3, np.float32).reshape(-1, 3), g(me.polygons, 'center', F*3, np.float32).reshape(-1, 3), g(me.polygons, 'area', F, np.float32)
    lf = np.repeat(np.arange(F), lt); par = list(range(F))
    def root(a):
        while par[a] != a: par[a] = par[par[a]]; a = par[a]
        return a
    od = np.argsort(ei, kind='stable'); same = np.flatnonzero((ei[od][1:] == ei[od][:-1]) & (vi[od][1:] != vi[od][:-1]))      # neighbours wound the same way
    for a, b in zip(lf[od][same].tolist(), lf[od][same+1].tolist()):
        a, b = root(a), root(b)
        if a != b: par[a] = b
    comp = np.unique(np.array([root(a) for a in range(F)]), return_inverse=True)[1]; rng = np.random.default_rng(3); key = rng.random(F)**(1/np.maximum(A, 1e-12)**.5); order = np.lexsort((-key, comp)); start = np.r_[0, np.flatnonzero(np.diff(comp[order]))+1, F]; flip = np.zeros(len(start)-1, bool)
    def room(c, n):
        s = 0.; x = n.orthogonal().normalized(); y = n.cross(x)
        for d in (n, n*.6+x*.8, n*.6-x*.8, n*.6+y*.8, n*.6-y*.8): h = TREE[0].ray_cast(c+n*2e-4, d, 1.5); s += h[3] if h[0] else 1.5
        return s
    for k in range(len(flip)):
        f = b = 0.
        for i in order[start[k]:min(start[k+1], start[k]+14)].tolist(): n = Vector(N[i].tolist()); c = Vector(C[i].tolist()); f += room(c, n); b += room(c, -n)
        flip[k] = f < .5*b
    P_ = me.polygons
    for i in np.flatnonzero(flip[comp]).tolist(): P_[i].flip()
    me.update(); log('turned', o.name, int(flip.sum()), 'of', len(flip), 'pieces,', round(float(A[flip[comp]].sum()/A.sum()), 3), 'of the area')
WEIGHT = {'EXTERIOR_shingle': .5, 'EXTERIOR_dark': .1, 'SHELL_subfloor': .15, 'SHELL_gap': .15, 'EXTERIOR_conc': .6}      # hidden or far: fewer texels
def box_unwrap(me, layer, res, pad=4):
    """Every connected patch facing the same way becomes one flat rectangle. Even density, no overlaps (Blender's packer squashed and stacked the long boards)."""
    F = len(me.polygons); L = len(me.loops); nor = np.empty(F*3, np.float32); me.polygons.foreach_get('normal', nor); nor = nor.reshape(-1, 3); ls = np.empty(F, np.int32); me.polygons.foreach_get('loop_start', ls); lt = np.empty(F, np.int32); me.polygons.foreach_get('loop_total', lt)
    vi = np.empty(L, np.int32); me.loops.foreach_get('vertex_index', vi); ei = np.empty(L, np.int32); me.loops.foreach_get('edge_index', ei); co = np.empty(len(me.vertices)*3, np.float32); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3)[vi]; mi = np.empty(F, np.int32); me.polygons.foreach_get('material_index', mi)
    lf = np.repeat(np.arange(F), lt); ax = np.abs(nor).argmax(1); side = ax*2+(nor[np.arange(F), ax] < 0)
    par = list(range(F))
    def root(a):
        while par[a] != a: par[a] = par[par[a]]; a = par[a]
        return a
    od = np.argsort(ei, kind='stable'); e, f = ei[od], lf[od]; same = np.flatnonzero((e[1:] == e[:-1]) & (side[f[1:]] == side[f[:-1]]) & (mi[f[1:]] == mi[f[:-1]]))
    for a, b in zip(f[same].tolist(), f[same+1].tolist()):
        a, b = root(a), root(b)
        if a != b: par[a] = b
    isl = np.unique(np.array([root(a) for a in range(F)]), return_inverse=True)[1]; N = isl.max()+1; li = isl[lf]; a = ax[lf]
    uv = np.stack([np.where(a == 0, co[:, 1], co[:, 0]), np.where(a == 2, co[:, 1], co[:, 2])], 1).astype(np.float64)
    w = np.ones(N); w[isl] = np.array([WEIGHT.get(m.name.split('.')[0], 1.) if m else 1. for m in me.materials] or [1.])[mi]; uv *= w[li][:, None]
    lo = np.full((N, 2), 1e9); hi = np.full((N, 2), -1e9); np.minimum.at(lo, li, uv); np.maximum.at(hi, li, uv); sz = hi-lo; turn = sz[:, 1] > sz[:, 0]; uv -= lo[li]; uv[turn[li]] = uv[turn[li]][:, ::-1]; sz[turn] = sz[turn][:, ::-1]
    fy = np.full(N, -1e9); np.maximum.at(fy, li, co[:, 1]); s0 = np.zeros(N, int); s0[isl] = side; mid = np.zeros((N, 3)); np.add.at(mid, li, co); mid /= np.bincount(li)[:, None]; cell = np.floor(mid/.3).astype(int)+200; zone = (((fy > -.12)*400+cell[:, 0])*400+cell[:, 1])*2400+cell[:, 2]*6+s0      # neighbours in the atlas are neighbours in the room: slivers too thin for a texel borrow a likely colour
    def pack(d):
        px = np.maximum(sz*d, 3); q = np.ceil(px).astype(int)+pad
        if q[:, 0].max() > res: return None
        order = np.lexsort((-q[:, 0], zone, -q[:, 1])); at = np.zeros((N, 2)); shelves = []; y = 0; first = 0
        for i in order.tolist():
            bw, bh = q[i].tolist()
            for k in range(first, len(shelves)):
                s_ = shelves[k]
                if s_[0]+bw <= res: at[i] = s_[0], s_[1]; s_[0] += bw; break
            else:
                if y+bh > res: return None
                shelves.append([bw, y]); at[i] = 0, y; y += bh
            while first < len(shelves) and shelves[first][0] > res-pad-2: first += 1
        return at, px
    a_, b_ = 1., 4000.; best = None
    for _ in range(14):
        d = (a_*b_)**.5; r = pack(d)
        if r: best = r; a_ = d; dens = d
        else: b_ = d
    at, px = best; uv = (uv*(px/np.maximum(sz, 1e-9))[li]+at[li]+pad/2)/res; layer.data.foreach_set('uv', uv.astype(np.float32).ravel()); log('islands', N, 'texels per metre', round(dens))
def atlas(name, out, res):
    o = bpy.data.objects['B_'+name]; unwrap(o); o.data.uv_layers.active = o.data.uv_layers['LM']
    im = bpy.data.images.new(out, res, res, alpha=False, float_buffer=True); im.colorspace_settings.name = 'Linear Rec.709'
    for m in o.data.materials:
        n = m.node_tree.nodes.new('ShaderNodeTexImage'); n.name = 'BKT'; n.image = im
        for q in m.node_tree.nodes: q.select = False
        n.select = True; m.node_tree.nodes.active = n
    pick(o); b = sc.render.bake; b.target = 'IMAGE_TEXTURES'; b.margin = 2; b.margin_type = 'EXTEND'; b.use_clear = True; b.view_from = 'ABOVE_SURFACE'
    def go(kind):
        bpy.ops.object.bake(type=kind); v = np.empty(res*res*4, np.float32); im.pixels.foreach_get(v); return v.reshape(-1, 4)[:, :3]
    v = go('COMBINED'); sc.cycles.samples = max(16, SPP//2); o.data.flip_normals(); w = go('COMBINED'); o.data.flip_normals(); sc.cycles.samples = 1; b.normal_space = 'OBJECT'; cover = (np.abs(go('NORMAL')-np.float32([.5, .5, 1])).max(1) > .002) | (v.max(1) > 2e-5) | (w.max(1) > 2e-5); sc.cycles.samples = SPP
    # many source faces point inwards (Cycles never cared): where the front is black next to the back, take the back. Compared, not tested for zero: the denoiser smears a little light into black areas
    dark = v.max(1) < np.maximum(2e-5, .004*w.max(1)); v[dark] = w[dark]; k = cover & (v.max(1) < 2e-5); v[k] = 2e-5; v[~cover] = 0; q = np.ones((res*res, 4), np.float32); q[:, :3] = v; im.pixels.foreach_set(q.ravel()); im.update()
    im.filepath_raw = f'{OUT}/{out}.exr'; im.file_format = 'OPEN_EXR'; im.save()
    for m in o.data.materials: m.node_tree.nodes.remove(m.node_tree.nodes['BKT'])
    bpy.data.images.remove(im); log('baked', out, 'mean', v.mean(0), 'covered', cover.mean(), 'flipped', (dark & cover).mean(), 'black', k.mean())
def verts(name, both):
    o = bpy.data.objects['B_'+name]; res = []
    for k in range(2 if both else 1):
        if k: o.data.flip_normals(); bpy.context.view_layer.update()
        c = o.data.color_attributes.new(f'BK{k}', 'FLOAT_COLOR', 'POINT'); o.data.color_attributes.active_color = c; pick(o); sc.render.bake.target = 'VERTEX_COLORS'
        bpy.ops.object.bake(type='COMBINED'); n = len(o.data.vertices); v = np.empty(n*4, np.float32); o.data.color_attributes[f'BK{k}'].data.foreach_get('color', v); res.append(v.reshape(-1, 4)[:, :3].astype(np.float16)); log('verts', name, k, n, v.reshape(-1, 4).mean(0))
    if both: o.data.flip_normals()
    mesh(o, 'm_'+name, col=res)
def mesh(o, out, uv=None, col=None):
    me = o.data; me.calc_loop_triangles(); n = len(me.vertices); co = np.empty(n*3, np.float32); me.vertices.foreach_get('co', co); T = len(me.loop_triangles); d = dict(co=co.reshape(-1, 3))
    lt = np.empty(T*3, np.int32); me.loop_triangles.foreach_get('loops', lt); vt = np.empty(T*3, np.int32); me.loop_triangles.foreach_get('vertices', vt); d['tri'] = vt.reshape(-1, 3)
    nn = np.empty(len(me.loops)*3, np.float32); me.corner_normals.foreach_get('vector', nn); d['nor'] = nn.reshape(-1, 3)[lt].astype(np.float16)
    mi = np.empty(T, np.int32); me.loop_triangles.foreach_get('material_index', mi); d['mat'] = mi; d['mats'] = np.array([m.name if m else '' for m in me.materials])
    if uv: u = np.empty(len(me.loops)*2, np.float32); me.uv_layers[uv].data.foreach_get('uv', u); d['uv'] = u.reshape(-1, 2)[lt]
    if col is not None:
        for i, c in enumerate(col): d[f'col{i}'] = c
    np.savez(f'{OUT}/{out}.npz', **d); log('mesh', out, n, T)
door(math.degrees(sc['door_open']))
if 'static' in want:
    for o in sc.objects:
        if o.name.startswith(('G_', 'X_')): mesh(o, 'm_'+o.name)
for w in want:
    if w in ('tree', 'plants', 'fine'): verts(w, True)
    elif w == 'wires': verts(w, False)
    elif w == 'leaf': atlas('leaf', 'a_leaf_open', min(RES, 2048)); door(0); atlas('leaf', 'a_leaf_closed', min(RES, 2048)); mesh(bpy.data.objects['B_leaf'], 'm_leaf', uv='LM'); door(math.degrees(sc['door_open']))
    elif w != 'static': atlas(w, 'a_'+w, RES); mesh(bpy.data.objects['B_'+w], 'm_'+w, uv='LM')
