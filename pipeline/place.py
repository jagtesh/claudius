"""game.toml + what the exporter found in the scene -> level.json (read by the engine) and place.h (compiled into the shaders, so that rooms and openings cost nothing at run time)."""
import json, os, sys, math, numpy as np
sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import game
G = game.current(); BUILD, IN, OUT = game.folders(G); D = json.load(open(IN+'/scene.json')); sky = np.loadtxt(IN+'/sky.txt').tolist() if os.path.exists(IN+'/sky.txt') else [1, 1.1, 1.3]
f = lambda x: repr(round(float(x), 6))+'f'; f2 = lambda v: f'float2({f(v[0])}, {f(v[1])})'; f3 = lambda v: f'float3({", ".join(map(f, v))})'
def opening(o):
    if 'u' in o: return o
    n = np.array(o.get('normal', [0, 1, 0]), float); n /= np.linalg.norm(n); up = np.array([0, 0, 1.] if abs(n[2]) < .9 else [0, 1., 0]); u = np.cross(n, up); u /= np.linalg.norm(u); v = np.cross(u, n); return dict(center=o['center'], normal=n.tolist(), u=(u*o['half'][0]).tolist(), v=(v*o['half'][1]).tolist())
R = G['room']; O = [opening(o) for o in (G['opening'] or D.get('openings', []))] if R else []
for i, r in enumerate(R):
    if r['object']: r.update(((D.get('rooms') or [None]*99)[i]) or {})
    if not r['min']: raise SystemExit(f'the scene was exported before [[room]] {i+1} was named: ./make {G["name"]} export')
def within(r, p):
    lo, hi = np.array(r['min'], float), np.array(r['max'], float); q = np.array(p, float)-(lo+hi)/2; a = math.radians(r['turn']); q = np.array([q[0]*math.cos(a)+q[1]*math.sin(a), q[1]*math.cos(a)-q[0]*math.sin(a), q[2]]); return (abs(q) < (hi-lo)/2).all()
for o in O:        # the room it lights: the one just inside of it
    q = np.array(o['center'])-np.array(o['normal'])*.15; o['room'] = next((i for i, r in enumerate(R) if within(r, q)), -1)
    if o['room'] < 0: print('!! no room lies behind the opening at', [round(x, 2) for x in o['center']], '- it is not used')
O = [o for o in O if o['room'] >= 0]
sun = D.get('sun') or (json.load(open(IN+'/sun.json')) if os.path.exists(IN+'/sun.json') else None) or dict(dir=[0, 0, 1], e=0, col=[1, 1, 1], angle=.0093); glow = G['outside']['glow'] or [x*.6 for x in sky]
if not G['room'] and D.get('openings'): print('!! the scene has light portals but game.toml has no [[room]]: they are not used')
unit = lambda v: (np.array(v)/np.linalg.norm(v)).tolist()
L = ['// Made by pipeline/place.py from game.toml. Do not edit.', '#pragma once', f'constant float3 SUN_E = {f3([c*sun["e"] for c in sun["col"]])};                 // on a surface facing it', f'constant float SUN_ANGLE = {f(sun["angle"])};',
     f'#define ROOMS {len(R)}', f'#define OPENINGS {len(O)}', f'constant float OUT_AIR = {f(G["outside"]["air"])}; constant float3 OUT_GLOW = {f3(glow)};', f'constant float2 WIND = {f2(G["wind"]["direction"])}; constant float WINDY = {f(G["wind"]["strength"])};', f'constant float3 ROOM_WHITE = {f3(R[0]["white"] if R else [1, 1, 1])};',
     'struct Room { float3 c, h; float2 t; float air; float3 glow; int openings; }; struct Opening { float3 c, u, v, n; float2 h; int room; };']
if R: L.append(f'constant Room RM[{len(R)}] = {{ '+', '.join(f'{{ {f3([(a+b)/2 for a, b in zip(r["min"], r["max"])])}, {f3([(b-a)/2 for a, b in zip(r["min"], r["max"])])}, {f2([math.cos(math.radians(r["turn"])), math.sin(math.radians(r["turn"]))])}, {f(r["air"])}, {f3(r["glow"] or [x*.04 for x in glow])}, {sum(o["room"] == i for o in O)} }}' for i, r in enumerate(R))+' };')
if O: L.append(f'constant Opening PO[{len(O)}] = {{ '+', '.join(f'{{ {f3(o["center"])}, {f3(unit(o["u"]))}, {f3(unit(o["v"]))}, {f3(o["normal"])}, {f2([np.linalg.norm(o["u"]), np.linalg.norm(o["v"])])}, {o["room"]} }}' for o in O)+' };')
t = '\n'.join(L)+'\n'; p = BUILD+'/place.h'
if not os.path.exists(p) or open(p).read() != t: open(p, 'w').write(t)
for i, d in enumerate(G['door']):      # what game.toml leaves out comes from the scene
    s = (D.get('doors') or [None]*8)[i]
    if s: d['hinge'] = d['hinge'] or s['hinge']; d['closed'] = s['leaf']-d['posed'] if d['closed'] is None else d['closed']; d['width'] = d['width'] or s['width']
    elif d['hinge'] is None: raise SystemExit(f'[[door]] {i+1}: nothing in the scene matches parts = {d["parts"]!r}')
    d['closed'] = d['closed'] or 0; d['width'] = d['width'] or .9
c = D.get('camera'); G['view'] = G['view'] or ([dict(name='camera', at=c['at'], forward=c['forward'], up=c['up'], fov=c['fov'])] if c else []); st = dict(G['start'])
if 'seat' in st:
    k = next((i for i, s in enumerate(G['seat']) if s['name'] == st['seat']), None)
    if k is None: raise SystemExit(f'[start] seat "{st["seat"]}" is not one of the [[seat]]s')
    st['seat'] = k; st.setdefault('at', G['seat'][k]['at']); st.setdefault('facing', G['seat'][k]['facing'])
elif 'at' not in st:
    if not c: raise SystemExit('[start] needs at = [x, y]: the scene has no camera to start from')
    st.update(at=c['at'][:2], facing=math.degrees(math.atan2(-c['forward'][0], c['forward'][1])))
json.dump(dict(title=G['title'], id=G['id'], hello=G['hello'], start=dict(dict(facing=0, pitch=0, seat=None), **st), player=G['player'], seats=G['seat'], doors=[{k: v for k, v in d.items() if k != 'parts'} for d in G['door']], rooms=[dict(min=r['min'], max=r['max'], turn=r['turn'], exposure=r['exposure']) for r in R], outside=dict(exposure=G['outside']['exposure']), openings=[dict(center=o['center'], u=o['u'], v=o['v']) for o in O], sun=sun['dir'], sun_angle=sun['angle'],
    sound=G['sound'], views=[dict(dict(fov=78, doors=0, seated=False), **v) for v in G['view']], checks=G['check'], joints=json.load(open(OUT+'/scene.json')).get('joints', {})), open(OUT+'/level.json', 'w'), indent=1); print('level.json,', len(R), 'rooms,', len(O), 'openings, sun', [round(x*sun['e'], 1) for x in sun['col']])
