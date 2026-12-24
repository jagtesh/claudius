"""Reads games/<name>/game.toml and fills in what it leaves out. Used by every step of the pipeline, inside Blender and outside."""
import os, tomllib, math
DEFAULT = dict(title='Untitled', id='', hello='Click to walk around', scene={}, start={}, player={}, seat=[], door=[], room=[], outside={}, opening=[], wind={}, moves=[], materials={}, strands={}, walk={}, surface=[], character={}, sound={}, view=[], check=[])
KIND = {'grass': 1, 'leaf': 2, 'plant': 3, 'float': 4, 'tree': 5}      # what the wind does with it
SURFACE = {'wood': 0, 'carpet': 1, 'stone': 2, 'grass': 3}
KEYS = dict(scene={'download', 'sha256', 'blend', 'script', 'frame', 'skip', 'keep', 'sun', 'world_set'}, start={'seat', 'at', 'facing', 'pitch'}, player={'eye', 'seated_eye', 'walk', 'run', 'radius', 'view'}, seat={'name', 'at', 'facing'}, door={'name', 'parts', 'hinge', 'closed', 'open', 'posed', 'width'},
    room={'object', 'min', 'max', 'turn', 'exposure', 'air', 'glow', 'white'}, outside={'exposure', 'air', 'glow'}, opening={'center', 'half', 'normal'}, wind={'direction', 'strength'}, moves={'match', 'as'}, materials={'layered', 'glass'}, strands={'thickness', 'points'}, walk={'area', 'cell', 'ignore', 'furniture', 'step', 'head'}, surface={'match', 'sounds'},
    character={'rig', 'frame', 'legs', 'upper', 'hidden', 'smooth'}, sound={'birds', 'crickets', 'clock'}, view={'name', 'frame', 'at', 'forward', 'up', 'fov', 'doors', 'seated'}, check={'go', 'blocked', 'face', 'face_to', 'use', 'run'})


def load(folder):
    g = {k: (v.copy() if hasattr(v, 'copy') else v) for k, v in DEFAULT.items()}; path = os.path.join(folder, 'game.toml'); t = tomllib.load(open(path, 'rb'))
    for k, v in t.items():
        if k not in DEFAULT: raise SystemExit(f'{path}: unknown key "{k}"')
        for e in (v if isinstance(v, list) else [v] if isinstance(v, dict) else []):
            bad = set(e)-KEYS[k]
            if bad: raise SystemExit(f'{path}: [{k}] does not know {", ".join(sorted(bad))}. It knows {", ".join(sorted(KEYS[k]))}')
    g.update(t); g['folder'] = os.path.abspath(folder); g['name'] = os.path.basename(g['folder']); g['id'] = g['id'] or 'game.'+g['name']
    s = g['scene'] = dict(dict(frame=None, skip='(?!)', keep='(?!)', sun=None, world_set={}), **g['scene'])
    if not s.get('blend') and not s.get('script'): raise SystemExit(f'{path}: [scene] needs blend = "file.blend" or script = "file.py"')
    for m in g['moves']:
        if m['as'] not in KIND: raise SystemExit(f'{path}: moves as "{m["as"]}"? It can be {", ".join(KIND)}')
    for m in g['surface']:
        if m['sounds'] not in SURFACE: raise SystemExit(f'{path}: a surface sounds like {", ".join(SURFACE)}, not "{m["sounds"]}"')
    for r in g['room']:
        if not ('object' in r or 'min' in r and 'max' in r): raise SystemExit(f'{path}: a [[room]] needs object = "name of a box in the scene", or min and max')
    if len(g['door']) > 8: raise SystemExit(f'{path}: at most 8 doors')
    g['player'] = dict(dict(eye=1.68, seated_eye=1.13, walk=1.4, run=3.1, radius=.21, view=82), **g['player']); g['walk'] = dict(dict(area=None, cell=.04, ignore='(?!)', furniture='(?!)', step=.22, head=1.75), **g['walk'])
    g['door'] = [dict(dict(name='door', posed=0, open=90, hinge=None, closed=None, width=None), **d) for d in g['door']]; g['seat'] = [dict(dict(name='seat', facing=0), **d) for d in g['seat']]; g['wind'] = dict(dict(direction=[.94, -.34], strength=1), **g['wind'])
    g['outside'] = dict(dict(exposure=None, air=.0016, glow=None), **g['outside']); g['room'] = [dict(dict(exposure=None, air=.008, glow=None, white=[1, 1, 1], turn=0, object=None, min=None, max=None), **r) for r in g['room']]; g['materials'] = dict(dict(layered='(?!)', glass='(?!)'), **g['materials'])
    g['strands'] = dict(dict(thickness=1, points={}), **g['strands']); g['sound'] = dict(dict(birds=bool(True), crickets=False, clock=False), **g['sound']); return g


def folders(g):
    """(build, export, package): working files, plain data out of Blender, what the engine loads"""
    b = os.environ.get('BUILD') or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'build', g['name']); r = b, os.path.join(b, 'export'), os.path.join(b, 'package'); [os.makedirs(x, exist_ok=True) for x in r]; return r


def current(): return load(os.environ['GAME'])
