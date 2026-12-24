"""./make GAME [step ...] [key=value ...]: from a Blender scene to a finished game. Without steps: everything whose input has changed."""
import math, os, subprocess, sys, time, shutil, json, glob
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE); import game
STEPS = dict(export='scene -> plain arrays and shader graphs (Blender)', sky='the sky as a panorama (Blender)', shaders='shader graphs -> Metal code', textures='pictures -> compressed textures', pack='arrays -> files of the engine', level='game.toml -> level.json and constants of the shaders', walk='where one can walk', compile='shaders and engine', check='takes the walk of game.toml')
EXTRA = dict(fetch='downloads the scene, if game.toml says from where, and checks it', play='starts the game', app='dist/NAME.app to give away', compare='every [[view]] with Cycles and with the engine, difference in numbers and pictures', clean='deletes everything made for this game')
names = [a for a in sys.argv[1:] if '=' not in a]; opt = dict(a.split('=', 1) for a in sys.argv[1:] if '=' in a)
games = sorted(os.path.basename(os.path.dirname(p)) for p in glob.glob(ROOT+'/games/*/game.toml'))
if not names or names[0] not in games or any(n not in {**STEPS, **EXTRA} for n in names[1:]):
    print(__doc__, '\n\ngames:', ', '.join(games)); [print(f'  {k:9} {v}') for k, v in {**STEPS, **EXTRA}.items()]; sys.exit(names and 1)
FOLDER = os.path.join(ROOT, 'games', names[0]); os.environ['GAME'] = FOLDER; G = game.load(FOLDER); BUILD, EXPORT, PACK = game.folders(G); BL = os.environ['BLENDER']+'/Contents/MacOS/Blender'; T0 = time.time()
ENGINE = ROOT+'/target/release/engine'; CARGO = ['rustup', 'run', 'stable', 'cargo'] if shutil.which('rustup') else ['cargo']


def run(*a, keep=None, quiet=False, **k):
    """runs a program; keep = only lines with these marks are shown, the rest goes to a log"""
    if not keep: r = subprocess.run(a, cwd=k.get('cwd', ROOT)); code = r.returncode; log = ''
    else:
        log = BUILD+'/log.txt'; p = subprocess.Popen(a, cwd=k.get('cwd', ROOT), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors='replace'); f = open(log, 'w')
        for l in p.stdout:
            f.write(l)
            if any(m in l for m in keep): print('   ', l.rstrip()[:220])
        code = p.wait(); f.close(); code = code or ('Traceback' in open(log).read())
    if code: raise SystemExit(f'!! {os.path.basename(a[0])} failed. {log}')


def scene():
    s = G['scene']; b = opt.get('blend') or s.get('blend')
    if b: b = os.path.join(FOLDER, b)
    if b and not os.path.exists(b): raise SystemExit(f'!! {b} is missing. '+(f'Get it with: ./make {G["name"]} fetch' if s.get('download') else f'See {FOLDER}/README.md'))
    return ['-b', '--factory-startup', '-Y']+([b] if b else [])+(['--python-exit-code', '1'])+(['--python', os.path.join(FOLDER, s['script'])] if s.get('script') else [])


blender = lambda script: run(BL, *scene(), '--python', f'{HERE}/{script}.py', keep=['##', '!!', 'Error', 'Traceback'])
def python(script): run(sys.executable, '-B', f'{HERE}/{script}.py')
def tool(name, *a): run(*CARGO, 'build', '--release', '-q', '-p', 'tools', '--bin', name); run(f'{ROOT}/target/release/{name}', *a)
def walk():
    w = G['walk']; L = json.load(open(PACK+'/level.json')); st = L['start']; at = (st['at']+[0])[:3]; s = L['seats'][st['seat']] if st['seat'] is not None else None; at = [s['at'][0]-math.sin(math.radians(s['facing']))*.62, s['at'][1]+math.cos(math.radians(s['facing']))*.62, at[2]] if s else at; tool('walkmap', BUILD, ','.join(map(str, w['area'])) if w['area'] else 'auto', str(w['cell']), str(w['step']), str(w['head']), *map(str, at))
def compile_():
    T = BUILD+'/air'; os.makedirs(T, exist_ok=True); X = ['xcrun', '-sdk', 'macosx']; ps = [subprocess.Popen(X+['metal', '-std=metal3.2', '-O2', '-ffast-math', '-mmacosx-version-min=26.0', '-Wno-unused-function', '-Wno-unused-variable', '-Wno-unused-const-variable', '-I', BUILD, '-I', EXPORT, '-I', ROOT+'/engine/shaders', '-c', f'{ROOT}/engine/shaders/{f}.metal', '-o', f'{T}/{f}.air']) for f in ('rt', 'eye')]
    if any(p.wait() for p in ps): raise SystemExit('!! the shaders do not compile')
    run(*X, 'metallib', T+'/rt.air', T+'/eye.air', '-o', PACK+'/game.metallib'); run(*CARGO, 'build', '--release', '-q', '-p', 'engine')
def app():
    n = G['title']; A = f'{ROOT}/dist/{n}.app/Contents'; shutil.rmtree(f'{ROOT}/dist/{n}.app', ignore_errors=True); os.makedirs(A+'/MacOS'); os.makedirs(A+'/Resources'); shutil.copy(ENGINE, A+'/MacOS/game'); run('cp', '-Rc', PACK, A+'/Resources/package')
    for f in glob.glob(FOLDER+'/CREDITS*')+glob.glob(FOLDER+'/LICENSE*')+[ROOT+'/engine/assets/font-OFL.txt']: shutil.copy(f, A+'/Resources/')
    shutil.copy(ROOT+'/CREDITS.md', A+'/Resources/ENGINE-CREDITS.md'); shutil.copytree(ROOT+'/LICENSES', A+'/Resources/LICENSES')
    esc = lambda s: s.replace('&', '&amp;').replace('<', '&lt;'); open(A+'/Info.plist', 'w').write('<?xml version="1.0" encoding="UTF-8"?><!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd"><plist version="1.0"><dict>'+''.join(f'<key>{k}</key><string>{esc(v)}</string>' for k, v in dict(CFBundleExecutable='game', CFBundleIdentifier=G['id'], CFBundleName=n, CFBundlePackageType='APPL', CFBundleShortVersionString='1.0', LSMinimumSystemVersion='26.0', LSApplicationCategoryType='public.app-category.games').items())+'<key>NSHighResolutionCapable</key><true/></dict></plist>')
    run('codesign', '--force', '--deep', '-s', '-', f'{ROOT}/dist/{n}.app'); run('du', '-sh', f'{ROOT}/dist/{n}.app')
def compare():
    blender('ref')
    for v in json.load(open(PACK+'/level.json'))['views']: run(ENGINE, '--game', PACK, '--view', v['name'], f'{BUILD}/compare/{v["name"]}_game.png', f'lin={BUILD}/compare/{v["name"]}.bin', 'haze=0', keep=['!!', 'rror'])
    run(BL, '-b', '--factory-startup', '--python-exit-code', '1', '--python', f'{HERE}/compare.py', keep=['##', '!!', 'Error', 'Traceback'])
def fetch():
    """the archive is unpacked to the folder of [scene] blend; a folder around everything in the archive is dropped"""
    import hashlib, tempfile, zipfile
    s = G['scene']; url, to = s.get('download'), os.path.dirname(os.path.join(FOLDER, s.get('blend', '')))
    if not url: raise SystemExit('!! this game has no [scene] download')
    if os.path.exists(os.path.join(FOLDER, s['blend'])): print('   the scene is already there:', to); return
    if os.path.abspath(to) == os.path.abspath(FOLDER): raise SystemExit('!! [scene] blend must lie in a folder of its own, like scene/file.blend')
    os.makedirs(BUILD, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=BUILD) as t:
        z = t+'/scene.zip'; run('curl', '-L', '--fail', '--progress-bar', '-o', z, url); h = hashlib.file_digest(open(z, 'rb'), 'sha256').hexdigest()
        if s.get('sha256') and h != s['sha256']: raise SystemExit(f'!! the download is not the file this game was made with: sha256 is {h}')
        zipfile.ZipFile(z).extractall(t+'/x'); x = t+'/x'; inner = [i for i in os.listdir(x) if i != '__MACOSX']
        if len(inner) == 1 and os.path.isdir(f'{x}/{inner[0]}'): x = f'{x}/{inner[0]}'
        if not os.path.exists(f'{x}/{os.path.basename(s["blend"])}'): raise SystemExit(f'!! there is no {os.path.basename(s["blend"])} in the archive')
        os.path.isdir(to) and not os.listdir(to) and os.rmdir(to); shutil.move(x, to)
    print('   unpacked to', to)
def clean(): shutil.rmtree(BUILD)
DO = dict(export=lambda: blender('export'), sky=lambda: blender('sky'), shaders=lambda: python('shadergen'), textures=lambda: tool('texpack', EXPORT+'/scene.json', EXPORT+'/sky.exr', PACK), pack=lambda: python('pack'), level=lambda: python('place'), walk=walk, compile=compile_, check=lambda: run(ENGINE, '--game', PACK, '--check'), play=lambda: run(ENGINE, '--game', PACK), app=app, fetch=fetch, compare=compare, clean=clean)
toml = FOLDER+'/game.toml'; src = [FOLDER+'/'+G['scene'][k] for k in ('blend', 'script') if G['scene'].get(k)]; p = lambda *n: [f'{HERE}/{x}' for x in n]; glb = lambda d: glob.glob(f'{ROOT}/engine/{d}/*')
IN = dict(export=src+[toml]*0+p('export.py'), sky=src+p('sky.py'), shaders=[EXPORT+'/scene.json']+p('shadergen.py'), textures=[EXPORT+'/scene.json', EXPORT+'/sky.exr']+p('tools/src/bin/texpack.rs'), pack=[EXPORT+'/scene.json', EXPORT+'/mats.json', toml]+p('pack.py'), level=[toml, EXPORT+'/scene.json', EXPORT+'/sky.txt', PACK+'/scene.json']+p('place.py'), walk=[PACK+'/geo.bin', PACK+'/level.json']+p('tools/src/bin/walkmap.rs'), compile=[BUILD+'/place.h', EXPORT+'/materials.h']+glb('shaders')+glb('src'), check=[PACK+'/walk.bin', PACK+'/level.json', ENGINE])
stamp = lambda s: f'{BUILD}/.{s}'
def due(s): return not os.path.exists(stamp(s)) or any(not os.path.exists(f) or os.path.getmtime(f) > os.path.getmtime(stamp(s)) for f in IN[s])
want = names[1:]; auto = [s for s in STEPS if s not in want] if not want or any(s in EXTRA and s not in ('clean', 'fetch') for s in want) else []      # play, app and compare first bring the game up to date
for s in [s for s in STEPS if s in auto or s in want]+[s for s in want if s in EXTRA]:
    if s in auto and not due(s): continue
    t = time.time(); print(f'== {s}: {({**STEPS, **EXTRA})[s]}', flush=True); DO[s]()
    if s in STEPS: open(stamp(s), 'w').close()
    if s not in ('play', 'clean', 'fetch'): print(f'   {time.time()-t:.1f} s', flush=True)
