"""Exported arrays -> what the engine loads: geo.bin (memory-mapped), scene.json (tables), k.bin; and solids.bin for the walking map.
GAME = folder of the game. Started by ./make GAME pack"""
import json, sys, re, shutil, numpy as np, struct, os
sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import game
G = game.current(); BUILD, IN, OUT = game.folders(G); D = json.load(open(IN+'/scene.json')); M = json.load(open(IN+'/mats.json')); src = np.memmap(IN+'/geo.bin', np.uint8, 'r'); names = list(D['mats']); flags = np.array([m['flags'] for m in M['mats']], np.int32)
out = open(OUT+'/geo.bin', 'wb'); pos = 0; NS = 40
def put(a):
    global pos
    a = np.ascontiguousarray(a); pad = (-pos) % 16; out.write(b'\0'*pad+a.tobytes()); o = pos+pad; pos = o+a.nbytes; return o//4
def rd(o, n, t, w): return np.frombuffer(src, t, n*w, o).reshape(n, w)
def oct16(n):
    n = n/np.maximum(np.abs(n).sum(1, keepdims=True), 1e-12); p = n[:, :2].copy(); neg = n[:, 2] < 0; q = (1-np.abs(p[:, ::-1]))*np.where(p >= 0, 1, -1); p[neg] = q[neg]; return np.rint(np.clip(p, -1, 1)*32767).astype(np.int16)
slot = {(a, b): i for a, b, i in M['slots']}; meshes = []
def add(name, P, N, idx, mat, ats, bb, extra=None):
    f = flags[mat]; o = np.argsort(f > 0, kind='stable'); idx, mat = idx[o], mat[o]; at = [0xffffffff]*NS
    for (kind, nm, active), a in ats:
        for k in ([(kind, nm)] if (kind, nm) in slot else [])+([('uv', '*')] if active else []): at[slot[k]] = put(a.astype(np.float32 if kind == 'uv' else np.float16))
    meshes.append(dict(name=name, nv=len(P), nt=len(idx), op=int((f == 0).sum()), pos=put(P.astype(np.float32)), nrm=put(oct16(N)), idx=put(idx.astype(np.uint32)), mat=put(np.concatenate((mat, mat[-1:]*(len(mat) % 2))).astype(np.uint16) if len(mat) % 2 else mat.astype(np.uint16)), bb=bb, at=at, **(extra or {}))); return len(meshes)-1
wts = {}
for i, m in enumerate(D['meshes']):
    uvs = [a for a in m['at'] if a[0] == 'uv']; act = next((a for a in uvs if a[2]), uvs[0] if uvs else None); ats = []
    for a in m['at']:
        v = rd(a[3], m['nv'], np.float32, 2 if a[0] == 'uv' else 4)
        if a[1].startswith('#w'): wts.setdefault(i, {})[a[1]] = v
        else: ats.append(((a[0], a[1], a is act), v))
    add(m['name'], rd(m['p'], m['nv'], np.float32, 3), rd(m['n'], m['nv'], np.float32, 3), rd(m['idx'], m['nt'], np.uint32, 3), rd(m['m'], m['nt'], np.uint16, 1)[:, 0].astype(np.int32), ats, m['bb'])
I = np.fromfile(IN+'/inst.bin', np.float32).reshape(-1, D['inst_w']); inst = []; nm = D['inst_names']
MOVES = [(re.compile(m['match']), game.KIND[m['as']]) for m in G['moves']]; KIND = lambda n: next((k for r, k in MOVES if r.search(n)), 0)
SOUNDS = [(re.compile(m['match']), game.SURFACE[m['sounds']]) for m in G['surface']]; SOUND = lambda n: next((k for r, k in SOUNDS if r.search(n)), 0); IGNORE = re.compile(G['walk']['ignore']); FURN = re.compile(G['walk']['furniture']); LAYER = re.compile(G['materials']['layered'])
R = [('i', 'f4', 12), ('col', 'f4', 4), ('tint', 'f4', 4), ('age', 'f4'), ('glow', 'f4'), ('rnd', 'f4'), ('mesh', 'u4'), ('mask', 'u4'), ('kind', 'u4'), ('group', 'u4'), ('pad', 'u4')]; T = np.zeros(len(I), R); T['i'] = I[:, 1:13]; T['col'] = I[:, 13:17]; T['rnd'] = I[:, 17]; T['tint'] = I[:, 18:22]; T['age'] = I[:, 22]; T['glow'] = I[:, 23]; T['mask'] = I[:, 26]; T['group'] = I[:, 27]; T['mesh'] = I[:, 0]; T['kind'] = [KIND(n) for n in nm]
rows = [T]
for f in sorted((f[7:-4] for f in os.listdir(IN) if f.startswith('curves_')), key=lambda f: D.get('curves', []).index(f) if f in D.get('curves', []) else 0):
    z = np.load(f'{IN}/curves_{f}.npz'); p, off, rad = z['p'], z['off'], z['rad']; nc = len(off)-1; n = np.diff(off); k = int(n[0]); s = 3; want = G['strands']['points'].get(f)
    if not (n == k).all():       # strands of different length: the same number of points on each
        k = int(np.clip(np.median(n), 2, 12)); u = off[:-1, None]+np.linspace(0, 1, k)[None]*(n-1)[:, None]; a = np.floor(u).astype(int); b = np.minimum(a+1, (off[1:]-1)[:, None]); q = (u-a); p = p[a]*(1-q[..., None])+p[b]*q[..., None]; r = rad[a]*(1-q)+rad[b]*q
    else: p = p.reshape(nc, k, 3); r = rad.reshape(nc, k)
    r = r*G['strands']['thickness']
    if want and want < k: st = np.linspace(0, k-1, want).round().astype(int); p, r, k = p[:, st], r[:, st], want
    t = np.gradient(p, axis=1); t /= np.maximum(np.linalg.norm(t, axis=2, keepdims=True), 1e-9); a = np.cross(t, np.float32([.31, .87, .4])); a /= np.linalg.norm(a, axis=2, keepdims=True); b = np.cross(t, a); ang = np.arange(s)*2*np.pi/s; N = a[:, :, None]*np.cos(ang)[None, None, :, None]+b[:, :, None]*np.sin(ang)[None, None, :, None]; V = p[:, :, None]+N*r[:, :, None, None]
    q = []; base = np.arange(nc)[:, None]*k*s
    for j in range(k-1):
        for e in range(s): a0, a1, b0, b1 = j*s+e, j*s+(e+1) % s, (j+1)*s+e, (j+1)*s+(e+1) % s; q += [[a0, a1, b1], [a0, b1, b0]]
    idx = (base[:, None]+np.array(q)[None]).reshape(-1, 3); w = nc*k*s; ats = []
    rnd = np.random.default_rng(2).random(nc); al = np.linspace(0, 1, k); ats.append((('at', '#island', False), np.repeat(np.repeat(rnd, k*s)[:, None], 4, 1))); ats.append((('at', '#along', False), np.repeat(np.tile(np.repeat(al, s), nc)[:, None], 4, 1)))
    if 'a_tint' in z.files: c = np.ones((nc, 4)); ti = z['a_tint']; c[:, :ti.shape[1]] = ti; ats.append((('at', 'tint', False), np.repeat(c, k*s, 0)))
    g = add(f, V.reshape(-1, 3), N.reshape(-1, 3), idx, np.full(len(idx), int(z['mat'][0]), np.int32), ats, [V.min((0, 1, 2)).tolist(), V.max((0, 1, 2)).tolist()]); x = np.zeros(1, R); x['i'] = z['m'][:3].ravel(); x['col'] = 1; x['tint'] = 1; x['mask'] = 31; x['mesh'] = g; x['kind'] = 6; x['glow'] = 2.2*float(r.mean()); rows.append(x); print(f, len(idx), 'tris')
# the character: into the walking rig's own space, feet on the ground, facing +Y
def person():
    global joints
    J = {k: np.array(v, float) for k, v in D['joints'].items()}
    for s in 'lr': a = J[f'{s}_upleg_twist1_proc']; J[s+'_hip'] = a+(a-J[f'{s}_upleg_twist2_proc'])
    fw = sum(J[s+'_ball']-J[s+'_foot'] for s in 'lr')[:2]; fw /= np.linalg.norm(fw); th = np.arctan2(-fw[0], fw[1]); Rm = np.array([[np.cos(th), np.sin(th), 0], [-np.sin(th), np.cos(th), 0], [0, 0, 1]]); W4 = {b['name']: np.array(b['m']) for b in D['body']}
    world = lambda b: (rd(D['meshes'][b['mesh']]['p'], D['meshes'][b['mesh']]['nv'], np.float32, 3) @ W4[b['name']][:3, :3].T)+W4[b['name']][:3, 3]
    o = (J['l_hip']+J['r_hip'])/2; o[2] = min(world(b)[:, 2].min() for b in D['body']); loc = lambda p: (p-o) @ Rm.T; SK = np.dtype([('p', 'f4', 3), ('n', 'f4', 3), ('j', 'u1', 4), ('w', 'u1', 4)])
    ss = lambda a, b, x: (lambda t: t*t*(3-2*t))(np.clip((x-a)/(b-a), 0, 1))
    def clean(p, w):    # cloth from the hips down: which bone moves it follows from where it is, without the seams of the film's rig
        x, z = p[:, 0], p[:, 2]; W = np.zeros((len(p), 11)); hip, knee, ank = .963, .537, .103; r = ss(-.02, .02, x)*(z > .80)+(x > 0)*(z <= .80); th = 1-ss(hip-.13, hip+.05, z); th *= np.where(z > .82, ss(.0, .05, abs(x)+np.maximum(.90-z, 0)*.5), 1); sh = 1-ss(knee-.085, knee+.085, z); ft = 1-ss(ank-.03, ank+.05, z); W[:, 0] = 1-th
        for k, q in ((0, 1-r), (1, r)): W[:, 1+3*k] = th*(1-sh)*q; W[:, 2+3*k] = th*sh*(1-ft)*q; W[:, 3+3*k] = th*sh*ft*q
        return W
    for b in D['body']:
        i = b['mesh']; m = D['meshes'][i]; w = np.concatenate([wts[i][f'#w{q}'] for q in range(3)], 1)[:, :11]; oj = np.argsort(-w, 1)[:, :4]; ww = np.take_along_axis(w, oj, 1); ww /= np.maximum(ww.sum(1, keepdims=True), 1e-6); s = np.zeros(m['nv'], SK); s['p'] = loc(world(b))
        if b['smooth']: w = clean(s['p'], w); oj = np.argsort(-w, 1)[:, :4]; ww = np.take_along_axis(w, oj, 1); ww /= np.maximum(ww.sum(1, keepdims=True), 1e-6)
        s['n'] = rd(m['n'], m['nv'], np.float32, 3) @ W4[b['name']][:3, :3].T @ Rm.T; s['j'] = oj; s['w'] = np.rint(ww*255); body.append(dict(mesh=i, legs=b['legs'], hidden=b['hidden'], name=b['name'], skin=put(s), nv=m['nv']))
    jn = [k for k in D['joints'] if k.startswith(('l_uparm', 'r_uparm'))]; print(jn[:6]); joints = {k: [round(float(x), 5) for x in loc(J[k])] for k in ['l_hip', 'r_hip', 'l_lowleg', 'r_lowleg', 'l_foot', 'r_foot', 'l_ball', 'r_ball']+jn}
body = []; joints = {}
if D['body']: person()
inst = np.concatenate(rows); io = put(np.frombuffer(inst.tobytes(), np.uint8)); out.write(b'\0'*((-pos) % 65536)); out.close()
json.dump(dict(meshes=meshes, inst=dict(o=io, n=len(inst), stride=inst.itemsize), mats=[dict(fn=m['fn'], k=m['k'], flags=m['flags'] | (8 if LAYER.search(n) else 0)) for m, n in zip(M['mats'], names)], mat_names=names, body=body, joints=joints), open(OUT+'/scene.json', 'w'), separators=(',', ':')); shutil.copy(IN+'/k.bin', OUT+'/k.bin')
# what one can bump into and stand on, and how it sounds: one byte each per instance (0 = air, 1 = solid, 2 = blocks, but carries nobody)
solid = np.zeros((len(inst), 2), np.uint8)
for i, n in enumerate(nm): solid[i] = (2 if FURN.search(n) else {0: 1, 3: 2, 5: 2}.get(int(T['kind'][i]), 0))*(T['group'][i] == 0 and bool(int(T['mask'][i]) & 1) and not IGNORE.search(n)), SOUND(n)
solid.tofile(BUILD+'/solids.bin'); print('geo MB', pos >> 20, 'instances', len(inst), 'tris', sum(m['nt'] for m in meshes), 'kinds', np.unique(inst['kind'], return_counts=True), 'solid', int((solid[:, 0] > 0).sum()))
