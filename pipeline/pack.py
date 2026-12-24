"""Baked meshes -> assets/world.bin. Usage: python -I pack.py BK_OUT ASSETS"""
import sys, json, re, os, numpy as np
OUT, DST = sys.argv[1:3]; os.makedirs(DST, exist_ok=True); blobs = []; pos = 0; H = dict(meshes={}, cards=[], glass=[])
def blob(a):
    global pos; b = a.tobytes(); b += b'\0'*(-len(b) % 16); blobs.append(b); o = pos; pos += len(b); return o
def rgb9e5(c):
    c = np.clip(np.nan_to_num(c.astype(np.float32)), 0, 30); m = np.maximum(c.max(1), 1e-6); e = np.clip(np.floor(np.log2(m)).astype(int)+1, -15, 16); s = 2.0**(e-9)
    v = np.minimum(np.rint(c/s[:, None]), 511).astype(np.uint32); return v[:, 0] | v[:, 1] << 9 | v[:, 2] << 18 | ((e+15).astype(np.uint32) << 27)
def snorm(n): n = n/np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-6); q = np.zeros((len(n), 4), np.int8); q[:, :3] = np.rint(n*127); return q
load = lambda n: np.load(f'{OUT}/{n}.npz') if os.path.exists(f'{OUT}/{n}.npz') else None
def chunks(co, tri, cell):
    """sort triangles into cells, return order and [first, count, lo, hi]"""
    c = co[tri].mean(1); k = np.floor(c/cell).astype(np.int64); key = (k[:, 0]+5000)*10**8+(k[:, 1]+5000)*10**4+k[:, 2]+5000; o = np.argsort(key, kind='stable'); u, st, n = np.unique(key[o], return_index=True, return_counts=True); L = []
    for s, m in zip(st, n): p = co[tri[o[s:s+m]]].reshape(-1, 3); L.append([int(s*3), int(m*3)]+[round(float(x), 3) for x in (*p.min(0), *p.max(0))])
    return tri[o], L
def put(name, kind, vert, tri, co, cell=3.0, **kw):
    # vertices in first-use order: much better for the vertex cache
    tri, L = chunks(co, tri, cell); f = tri.ravel(); u, first, inv = np.unique(f, return_index=True, return_inverse=True); rank = np.empty(len(u), np.int64); rank[np.argsort(first)] = np.arange(len(u)); sel = u[np.argsort(first)]
    vert = vert[sel]; idx = rank[inv.ravel()].astype(np.uint32); H['meshes'][name] = dict(kind=kind, v=blob(vert), vn=len(vert), stride=vert.dtype.itemsize, i=blob(idx), n=len(idx), chunks=L, **kw); print(name, kind, 'verts', len(vert), 'tris', len(idx)//3, 'chunks', len(L))
GLASS = re.compile(r'DOOR_glass|SHELL_glass|KITCHEN_(glass|green_glass|oil_glass|water|drop)|YARD_(tumbler|bath_water|dusty_glass)|spectacles_glass|meterglass|PROPS_jar$'); DROP = re.compile(r'HORIZON_(stain|net)|ring_stain|SHELL_screen|EXTERIOR_web|DOOR_grime')
solid = []; glass = []
def split(z, leaf=False):
    ms = [str(x) for x in z['mats']]; g = np.array([bool(GLASS.search(m)) for m in ms]+[False]); d = np.array([bool(DROP.search(m)) for m in ms]+[False]); mi = np.minimum(z['mat'], len(ms)-1); a = g[mi] & ~d[mi]
    if a.any(): glass.append((leaf, z['co'][z['tri'][a]].reshape(-1, 3), z['nor'].reshape(-1, 3, 3)[a].reshape(-1, 3)))
    return ~(g[mi] | d[mi]), ms, mi
AT = np.dtype([('p', 'f4', 3), ('n', 'i1', 4), ('uv', 'f4', 2)])
for n in ('shell', 'living', 'kitchen', 'props', 'house', 'yard', 'near', 'leaf'):
    z = load('m_'+n)
    if z is None: print('MISSING', n); continue
    z['uv'].astype(np.float32).tofile(f'{OUT}/a_{n}.uv'); k, ms, _ = split(z, n == 'leaf'); t = z['tri'][k]; uv = z['uv'].reshape(-1, 3, 2)[k].reshape(-1, 2); nor = snorm(z['nor'].reshape(-1, 3, 3)[k].reshape(-1, 3).astype(np.float32)); f = t.ravel()
    key = np.zeros(len(f), [('v', 'i4'), ('u', 'i4', 2), ('n', 'i1', 4)]); key['v'] = f; key['u'] = np.rint(uv*32768); key['n'] = nor//8; _, fi, inv = np.unique(key.view(f'V{key.dtype.itemsize}'), return_index=True, return_inverse=True)
    V = np.zeros(len(fi), AT); V['p'] = z['co'][f[fi]]; V['n'] = nor[fi]; V['uv'] = np.stack((uv[fi, 0], 1-uv[fi, 1]), 1); put(n, 'atlas', V, inv.reshape(-1, 3), V['p'], tex=n)
    if n not in ('near', 'leaf'): solid.append((n, z['co'][t]))
VT = np.dtype([('p', 'f4', 3), ('a', 'u4'), ('b', 'u4'), ('w', 'u1', 4)])
for n in ('tree', 'plants', 'fine', 'wires'):
    z = load('m_'+n)
    if z is None: print('MISSING', n); continue
    k, ms, mi = split(z); t = z['tri'][k]; c0 = z['col0']; c1 = z['col1'] if 'col1' in z.files else c0; V = np.zeros(len(c0), VT); V['p'] = z['co']; V['a'] = rgb9e5(c0); V['b'] = rgb9e5(c1); co = z['co']
    if n in ('tree', 'plants'):
        lf = np.array([not re.search('bark|stem|wood|mulch|chip', m, re.I) for m in ms])[mi]; isl = np.zeros(len(co)); isl[z['tri'][lf].ravel()] = 1; h = np.clip((co[:, 2]+.2)/(8 if n == 'tree' else 1.5), 0, 1)
        V['w'][:, 0] = np.rint(isl*255*(1 if n == 'tree' else h)); V['w'][:, 1] = np.rint(h**1.5*255); c = np.floor(co/.12); V['w'][:, 2] = ((c @ np.array([127.1, 311.7, 74.7])) % 256).astype(np.uint8)
    put(n, 'vert', V, t, co, 2.0 if n != 'wires' else 500.)
    if n == 'tree':      # trunk only
        q = co[z['tri'][~lf]]; q = q[(q[:, :, 2] < 1.3).all(1)]; solid.append(('trunk', q))
    if n == 'fine': solid.append((n, co[t]))
GT = np.dtype([('p', 'f4', 3), ('n', 'i1', 4)])
for nm in ('shell', 'kitchen', 'yard', 'house'):
    z = load('m_X_'+nm); 
    if z is not None: split(z)
for lf in (False, True):
    g = [x for x in glass if x[0] == lf]
    if g: p = np.concatenate([x[1] for x in g]); V = np.zeros(len(p), GT); V['p'] = p; V['n'] = snorm(np.concatenate([x[2] for x in g]).astype(np.float32)); put('glass_leaf' if lf else 'glass', 'glass', V, np.arange(len(p)).reshape(-1, 3), V['p'])
# ---- ground: height field from the real soil, flat patio, floors
z = load('m_G_LAWN_soil'); c = z['co']; NX, NY = 161, 171; X = np.linspace(-8.3, 8.3, NX); Y = np.linspace(0, 17.3, NY); s = np.zeros((NY, NX)); w = np.zeros((NY, NX)); ix = np.rint((c[:, 0]+8.3)/16.6*(NX-1)).astype(int); iy = np.rint(c[:, 1]/17.3*(NY-1)).astype(int); m = (ix >= 0) & (ix < NX) & (iy >= 0) & (iy < NY); np.add.at(s, (iy[m], ix[m]), c[m, 2]); np.add.at(w, (iy[m], ix[m]), 1); hf = np.where(w > 0, s/np.maximum(w, 1), -.2).astype(np.float32); print('empty ground cells', (w == 0).sum())
gx, gy = np.meshgrid(X, Y); P = np.stack((gx, gy, hf), 2).reshape(-1, 3).astype(np.float32); a = (np.arange(NY-1)[:, None]*NX+np.arange(NX-1)).ravel(); T = np.concatenate((np.stack((a, a+1, a+NX+1), 1), np.stack((a, a+NX+1, a+NX), 1))); V = np.zeros(len(P), [('p', 'f4', 3)]); V['p'] = P; put('lawn', 'ground', V, T, P)
H['height'] = dict(o=blob(hf), nx=NX, ny=NY, x0=-8.3, x1=8.3, y0=0., y1=17.3)
def quad(n, x0, x1, y0, y1, z, skirt=0):
    p = [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)]; t = [(0, 1, 2), (0, 2, 3)]
    if skirt: p += [(x, y, z-skirt) for x, y, _ in p]; t += [(3, 2, 6), (3, 6, 7), (0, 3, 7), (0, 7, 4), (2, 1, 5), (2, 5, 6)]
    p = np.array(p, np.float32); V = np.zeros(len(p), [('p', 'f4', 3)]); V['p'] = p; put(n, 'ground', V, np.array(t), p, 100.)
quad('patio', -4, 4, 0, 3.6, -.149, .06); quad('floor', -3.62, 4.42, -5.66, -.14, 0); quad('floor_hall', -.7, .3, -8.3, -5.66, 0)
# ---- grass: three levels of detail made by dropping blades and widening the rest
z = load('grass'); R = z['rows']; ids = R[:, 0].astype(int); tint = np.tile(np.float32([.2, 1, .2]), (len(R), 1)); D = {}
for h in ('LAWN_grass', 'LAWN_trodden', 'LAWN_litter'):
    if h+'_pt' in z.files:
        for m, t in zip(z[h+'_pt'], z[h+'_tint']): D[tuple(np.round(m[12:15], 3))] = t[:3]
hit = 0
for i, r in enumerate(R):
    t = D.get(tuple(np.round(r[[4, 8, 12]], 3)))
    if t is not None: tint[i] = t; hit += 1
print('tints', hit, len(R))
def comps(n, t):
    p = np.arange(n)
    while True:
        q = p.copy(); m = p[t].min(1)
        for j in range(3): np.minimum.at(q, t[:, j], m)
        q = q[q]
        if (q == p).all(): return p
        p = q
GV = np.dtype([('p', 'f4', 3), ('c', 'u1', 4)]); gv = []; gi = []; types = []; nv = ni = 0; rng = np.random.default_rng(3)
for k in range(ids.max()+1):
    v, t, c = z[f'v{k}'], z[f't{k}'], z[f'c{k}']; name = str(z[f'm{k}'][0]); c = c.copy()
    for w_, q_ in dict(fallen_tan=(.24, .15, .07), fallen_brown=(.12, .06, .025), fallen_yellow=(.42, .29, .05), fallen_birch=(.36, .27, .07), fallen_twig=(.13, .10, .08)).items():
        if w_ in name.split('|')[1]: c[:, :3] = np.float32(q_)*rng.uniform(.75, 1.2); c[:, 3] = .3
    lab = comps(len(v), t); u, inv = np.unique(lab, return_inverse=True); nb = len(u); cen = np.stack([np.bincount(inv, v[:, a])/np.bincount(inv) for a in range(3)], 1); rank = rng.permutation(nb); lods = []
    # the axis across each blade: smallest horizontal spread is widened by scaling around the blade's spine
    for keep in (.62, .22, .075):
        kb = rank < max(3, round(nb*keep)); vm = kb[inv]; tm = vm[t[:, 0]]; w = min(3.2, keep**-.42); d = v-cen[inv]; vv = v.copy(); xy = d[:, :2]
        # principal horizontal direction per blade
        sxx = np.bincount(inv, xy[:, 0]**2); syy = np.bincount(inv, xy[:, 1]**2); sxy = np.bincount(inv, xy[:, 0]*xy[:, 1]); th = .5*np.arctan2(2*sxy, sxx-syy); ax = np.stack((-np.sin(th), np.cos(th)), 1)[inv]; across = (xy*ax).sum(1, keepdims=True)*ax; vv[:, :2] += across*(w-1)
        tt = t[tm]; uq, iv = np.unique(tt, return_inverse=True); G = np.zeros(len(uq), GV); G['p'] = vv[uq]; G['c'] = np.clip(np.rint(np.sqrt(np.clip(c[uq], 0, 1))*255), 0, 255); lods.append([ni, tt.size, nv]); gv.append(G); gi.append(iv.ravel().astype(np.uint32)); nv += len(uq); ni += tt.size
    types.append(dict(name=name.split('|')[0], lods=lods))
IN = np.dtype([('m', 'f4', 12), ('t', 'f4', 3), ('pad', 'f4')]); cell = 1.0; keep = np.ones(len(R), bool); o = []; ck = (np.floor(R[:, 4]/cell).astype(int)+100)*1000+np.floor(R[:, 8]/cell).astype(int)+100; o = np.lexsort((ids, ck)); I = np.zeros(len(R), IN); I['m'] = R[o, 1:]; I['t'] = tint[o]
cells = []; ko = ck[o]; io = ids[o]
for u in np.unique(ko):
    s = np.nonzero(ko == u)[0]; runs = []
    for q in np.unique(io[s]): w = s[io[s] == q]; runs.append([int(q), int(w[0]), len(w)])
    p = R[o[s]][:, [4, 8, 12]]; cells.append(dict(c=[float(x) for x in p.mean(0)], r=runs))
G = np.concatenate(gv); H['grass'] = dict(v=blob(G), vn=len(G), i=blob(np.concatenate(gi)), n=ni, inst=blob(I), count=len(R), types=types, cells=cells); print('grass verts', len(G), 'cells', len(cells), 'lod tris', [sum(t['lods'][l][1]//3*int((ids == k).sum()) for k, t in enumerate(types)) for l in range(3)])
# ---- cards
if os.path.exists(OUT+'/cards.json'): H['cards'] = json.load(open(OUT+'/cards.json'))
# ---- walking map: everything between shin and head height, 2.5 cm cells
C = .025; x0, y0, x1, y1 = -8.4, -8.4, 8.4, 17.4; W, Hh = round((x1-x0)/C), round((y1-y0)/C); G = np.zeros((Hh, W), np.uint8)
def gz(x, y): return np.where(y < 0, 0, np.where((y < 3.6) & (abs(x) < 4), -.15, -.19))
for n, t in solid:
    lo, hi = t[:, :, 2].min(1), t[:, :, 2].max(1); g = gz(t[:, :, 0].mean(1), t[:, :, 1].mean(1)); m = (hi > g+.28) & (lo < g+1.72); t = t[m]; e = np.maximum(np.linalg.norm(t[:, 1]-t[:, 0], axis=1), np.maximum(np.linalg.norm(t[:, 2]-t[:, 0], axis=1), np.linalg.norm(t[:, 2]-t[:, 1], axis=1))); N = np.clip(np.ceil(e/.018).astype(int), 1, 700)
    for s in np.unique(N):
        q = t[N == s]; u, v = np.meshgrid(np.arange(s+1)/s, np.arange(s+1)/s); k = u+v <= 1.0001; u, v = u[k], v[k]
        for z_ in np.array_split(q, max(1, len(q)*len(u)//4000000)):
            p = z_[:, None, 0]+(z_[:, 1]-z_[:, 0])[:, None]*u[None, :, None]+(z_[:, 2]-z_[:, 0])[:, None]*v[None, :, None]; p = p.reshape(-1, 3); g = gz(p[:, 0], p[:, 1]); p = p[(p[:, 2] > g+.28) & (p[:, 2] < g+1.72)]; a = ((p[:, 0]-x0)/C).astype(int); b = ((p[:, 1]-y0)/C).astype(int); m = (a >= 0) & (a < W) & (b >= 0) & (b < Hh); G[b[m], a[m]] = 1
G[:, :2] = G[:, -2:] = 1; G[:2] = G[-2:] = 1
yy = lambda y: int((y-y0)/C); xx = lambda x: int((x-x0)/C); G[yy(-.4):yy(.2), xx(-.44):xx(.44)] = 0      # the doorway itself (the door leaf is handled live)
G[yy(-8.4):yy(-8.0)] = 1; H['walk'] = dict(o=blob(G), w=W, h=Hh, x0=x0, y0=y0, cell=C)
np.save(OUT+'/walk.npy', G)
# ---- body
z = load('m_body'); J = np.load(OUT+'/joints.npz'); j = {k: J[k].astype(float) for k in J.files}
for s in 'lr': a = j[f'{s}_upleg_twist1_proc']; j[s+'_hip'] = a+(a-j[f'{s}_upleg_twist2_proc'])
fw = sum(j[s+'_ball']-j[s+'_foot'] for s in 'lr')[:2]; fw /= np.linalg.norm(fw); th = np.arctan2(-fw[0], fw[1]); Rm = np.array([[np.cos(th), np.sin(th), 0], [-np.sin(th), np.cos(th), 0], [0, 0, 1]]); o = (j['l_hip']+j['r_hip'])/2; o[2] = z['co'][:, 2].min(); loc = lambda p: (p-o) @ Rm.T
H['joints'] = {k: [round(float(x), 5) for x in loc(j[k])] for k in ('l_hip', 'r_hip', 'l_lowleg', 'r_lowleg', 'l_foot', 'r_foot', 'l_ball', 'r_ball')}; print(H['joints'])
W9 = np.stack([z[f'w{b}'] for b in range(9)], 1); t = z['tri']; keepb = np.repeat(loc(z['co'].astype(float))[t][:, :, 2].max(1) < 1.02, 3); uv = z['uv'][keepb]; nb = z['nor'][keepb]; f = t.ravel()[keepb]; key = np.zeros(len(f), [('v', 'i4'), ('u', 'i4', 2)]); key['v'] = f; key['u'] = np.rint(uv*8192); _, fi, inv = np.unique(key.view('V12'), return_index=True, return_inverse=True)
BT = np.dtype([('p', 'f4', 3), ('n', 'i1', 4), ('uv', 'f4', 2), ('j', 'u1', 4), ('w', 'u1', 4)]); V = np.zeros(len(fi), BT); V['p'] = loc(z['co'][f[fi]].astype(float)); V['n'] = snorm(nb[fi].astype(np.float32) @ Rm.T.astype(np.float32)); V['uv'] = np.stack((uv[fi, 0], 1-uv[fi, 1]), 1); w = W9[f[fi]]; ord_ = np.argsort(-w, 1)[:, :4]; ww = np.take_along_axis(w, ord_, 1); ww /= np.maximum(ww.sum(1, keepdims=True), 1e-6); V['j'] = ord_; V['w'] = np.rint(ww*255); put('body', 'body', V, inv.reshape(-1, 3), V['p'], 50.)
h = json.dumps(H, separators=(',', ':')).encode(); h += b' '*(-len(h) % 16)
with open(DST+'/world.bin', 'wb') as fo: fo.write(np.array([len(h), 0], np.uint64).tobytes()); fo.write(h); [fo.write(b) for b in blobs]
print('world.bin', round(os.path.getsize(DST+'/world.bin')/1e6), 'MB')
