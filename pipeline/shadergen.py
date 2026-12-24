"""scene.json's shader graphs -> Metal functions. Materials with the same graph share one function; their numbers go into a table.
GAME = folder of the game. Started by ./make GAME shaders"""
import json, sys, math, re, struct, collections
import os; sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import game
BUILD, OUT, _ = game.folders(game.current()); D = json.load(open(OUT+'/scene.json'))
SLOT = {('uv', '*'): 0}
def slot(k): return SLOT.setdefault(k, len(SLOT))
F = lambda x: repr(float(x))+'f' if math.isfinite(x) else '1e30f'
class Gen:
    def __init__(s, name, mat): s.name = name; s.L = []; s.k = []; s.n = 0; s.memo = {}; s.root = mat['g']; s.bump = False; s.imgs = set()
    def K(s, v): s.k.append(float(v)); return f'\x01{len(s.k)-1}\x02'
    def KI(s, v): s.k.append(float(v)); return f'\x03{len(s.k)-1}\x02'
    def K3(s, v): return f'float3({s.K(v[0])}, {s.K(v[1])}, {s.K(v[2])})'
    def var(s, ty, e): s.n += 1; v = f'v{s.n}'; s.L.append(f'{"float" if ty == "f" else "float3"} {v} = {e};'); return v
    # --- a socket's value. stack: which group instance we are in. c: 0 here, 1-2 footprint, 3-4 bump offset
    def inp(s, st, n, key, c, want):
        i = next(x for x in n['i'] if x['id'] == key)
        if 'l' in i:
            r = s.out(st, i['l'][0], i['l'][1], c)
            if r is not None: return s.cast(r, want)
        v = i.get('v')
        if v is None: v = 0.
        if isinstance(v, bool): v = float(v)
        if want == 'f': return s.K(v if not isinstance(v, list) else (sum(v[:3])/3))
        return s.K3(v if isinstance(v, list) else [v]*3)
    def linked(s, n, key): i = next((x for x in n['i'] if x['id'] == key), None); return i and 'l' in i
    def src(s, st, n, key):
        """follow links through reroutes and groups to the node that really makes the value"""
        i = next(x for x in n['i'] if x['id'] == key)
        return s.follow(st, i['l']) if 'l' in i else (None, i)
    def follow(s, st, l):
        N = st[-1][0]; n = N[l[0]]; t = n['t']
        if t == 'NodeReroute':
            i = n['i'][0]; return s.follow(st, i['l']) if 'l' in i else (None, i)
        if t == 'ShaderNodeGroup':
            g = D['groups'][n['g']]; o = next(x for x in g.values() if x['t'] == 'NodeGroupOutput' and x['p'].get('is_active_output', True)); st2 = st+[(g, n, len(st))]; i = next(x for x in o['i'] if x['id'] == l[1]); return s.follow(st2, i['l']) if 'l' in i else (None, i)
        if t == 'NodeGroupInput':
            up = st[-1][1]; i = next(x for x in up['i'] if x['id'] == l[1]); return s.follow(st[:-1], i['l']) if 'l' in i else (None, i)
        return (st, l[0], l[1])
    def cast(s, r, want):
        ty, e = r
        if ty == want or (ty in 'vc' and want in 'vc'): return e
        if want == 'f': return f'lumi({e})' if ty == 'c' else f'avg({e})'
        return f'float3({e})'
    def out(s, st, node, sock, c):
        q = s.follow(st, [node, sock])
        if q[0] is None:
            v = q[1].get('v'); 
            return None if v is None else (('f', s.K(v)) if not isinstance(v, list) else ('c' if q[1]['ty'] == 'RGBA' else 'v', s.K3(v)))
        st, node, sock = q; path = tuple(id(x[1]) for x in st[1:]); m = (path, node, sock, c)
        if m not in s.memo: s.memo[m] = s.node(st, node, sock, c)
        return s.memo[m]
    def N(s, st, n, key='Normal'): return s.inp(st, n, key, 0, 'v') if s.linked(n, key) else 'h.N'
    def coord(s, st, n, c, dflt): return s.inp(st, n, 'Vector', c, 'v') if s.linked(n, 'Vector') else dflt(c)
    def node(s, st, name, sock, c):
        n = st[-1][0][name]; t = n['t'].replace('ShaderNode', ''); p = n['p']; I = lambda k, w, cc=c: s.inp(st, n, k, cc, w); V = s.var
        if t in ('TexNoise', 'TexVoronoi', 'TexWave', 'TexWhiteNoise', 'TexImage') and c in (1, 2): return s.out(st, name, sock, 0)
        if t in ('Bump', 'NormalMap', 'LayerWeight', 'Fresnel') and c: return s.out(st, name, sock, 0)
        if t == 'Value': return 'f', s.K(n['v'])
        if t == 'RGB': return 'c', s.K3(n['v'])
        if t == 'UVMap': k = slot(('uv', p['uv_map'] or '*')); return 'v', V('v', f'float3(uvat(h, {k}, {c}), 0)')
        if t == 'TexCoord':
            if sock == 'UV': return 'v', V('v', f'float3(uvat(h, 0, {c}), 0)')
            return 'v', {'Object': f'h.Pj[{c}]', 'Generated': f'gen(h, {c})', 'Normal': 'objN(h)', 'Camera': f'h.Pw[{c}]', 'Window': 'float3(0)', 'Reflection': 'reflect(-h.I, h.N)'}[sock]
        if t == 'Attribute':
            nm = p['attribute_name']
            if p['attribute_type'] == 'INSTANCER': e = {'tint': 'h.in->tint', 'age': 'float4(h.in->age)', 'glow': 'float4(h.in->glow)'}[nm]
            elif p['attribute_type'] == 'GEOMETRY': e = f'attr(h, {slot(("at", nm))}, {c})'
            else: e = 'float4(0)'
            k = (tuple(id(x[1]) for x in st[1:]), name, '#', c)
            if k not in s.memo: s.n += 1; s.L.append(f'float4 v{s.n} = {e};'); s.memo[k] = f'v{s.n}'
            v = s.memo[k]; return {'Color': ('c', v+'.xyz'), 'Vector': ('v', v+'.xyz'), 'Fac': ('f', f'avg({v}.xyz)'), 'Alpha': ('f', v+'.w')}[sock]
        if t == 'NewGeometry': return {'Position': ('v', f'h.Pw[{c}]'), 'Normal': ('v', 'h.N'), 'True Normal': ('v', 'h.Ng'), 'Incoming': ('v', 'h.I'), 'Backfacing': ('f', 'float(h.back)'), 'Random Per Island': ('f', f'attr(h, {slot(("at", "#island"))}, 0).x'), 'Pointiness': ('f', '.5f'), 'Tangent': ('v', 'h.tu'), 'Parametric': ('v', 'float3(h.b[0], 0)')}[sock]
        if t == 'ObjectInfo': return {'Location': ('v', 'float3(h.in->m[0].w, h.in->m[1].w, h.in->m[2].w)'), 'Color': ('c', 'h.in->col.xyz'), 'Alpha': ('f', 'h.in->col.w'), 'Random': ('f', 'h.in->rnd'), 'Object Index': ('f', '0.f'), 'Material Index': ('f', '0.f')}[sock]
        if t == 'LightPath': return 'f', {'Is Camera Ray': 'float(h.camera)', 'Is Shadow Ray': 'float(h.shadow)', 'Is Diffuse Ray': 'float(h.diffuse)', 'Ray Length': 'h.raylen'}.get(sock, '0.f')
        if t == 'CameraData': return {'View Distance': ('f', 'h.dist'), 'View Z Depth': ('f', 'h.dist'), 'View Vector': ('v', '-h.I')}[sock]
        if t == 'HairInfo': return 'f', {'Is Strand': '1.f', 'Intercept': f'attr(h, {slot(("at", "#along"))}, 0).x', 'Random': f'attr(h, {slot(("at", "#island"))}, 0).x'}.get(sock, '0.f')
        if t == 'Tangent': return 'v', 'h.tu'
        if t == 'LayerWeight': return 'f', V('f', f'lw{"F" if sock == "Fresnel" else "A"}(h, {I("Blend", "f")}, {s.N(st, n)})')
        if t == 'Fresnel': return 'f', V('f', f'fresd(dot(h.I, {s.N(st, n)}), h.back ? 1.f/max({I("IOR", "f")}, 1e-5f) : max({I("IOR", "f")}, 1e-5f))')
        if t == 'Mapping':
            v = I('Vector', 'v')
            if s.linked(n, 'Rotation'): raise Exception('linked rotation')
            r = next(x for x in n['i'] if x['id'] == 'Rotation')['v']; sx, cx, sy, cy, sz, cz = [f(a) for a in r for f in (math.sin, math.cos)]
            M = [[cy*cz, sy*sx*cz-cx*sz, sy*cx*cz+sx*sz], [cy*sz, sy*sx*sz+cx*cz, sy*cx*sz-sx*cz], [-sy, cy*sx, cy*cx]]; vt = p['vector_type']; idn = all(abs(a) < 1e-9 for a in r); R = lambda x, M: x if idn else f'rot3({x}, {s.K3(M[0])}, {s.K3(M[1])}, {s.K3(M[2])})'; T = [list(q) for q in zip(*M)]
            if vt == 'POINT': e = f'{R(f"({v} * {I("Scale", "v")})", M)} + {I("Location", "v")}'
            elif vt == 'TEXTURE': e = f'sdv({R(f"({v} - {I("Location", "v")})", T)}, {I("Scale", "v")})'
            elif vt == 'VECTOR': e = R(f'({v} * {I("Scale", "v")})', M)
            else: e = f'normalize({R(f"sdv({v}, {I("Scale", "v")})", M)})'
            return 'v', V('v', e)
        if t == 'TexImage':
            path = tuple(id(x[1]) for x in st[1:]); k = (path, name, '#', c)
            if k not in s.memo:
                if 'img' not in n: s.memo[k] = 'float4(1, 0, 1, 1)'
                else:
                    d = lambda cc: f'float3(uvat(h, 0, {cc}), 0)'; a = s.var('v', s.coord(st, n, c, d)); b0 = s.coord(st, n, 0, d); gk = (path, name, '#g', 0)
                    if gk not in s.memo: gx = s.var('v', f'{s.coord(st, n, 1, d)} - {b0}'); gy = s.var('v', f'{s.coord(st, n, 2, d)} - {b0}'); s.memo[gk] = (gx, gy)
                    gx, gy = s.memo[gk]; rep = 'true' if p['extension'] == 'REPEAT' else 'false'; s.n += 1; s.imgs.add(n['img']); im = s.KI(n['img'])
                    s.L.append(f'float4 v{s.n} = '+(f'tflat(h, {im}, {a}, {gx}, {gy}, {rep});' if p['projection'] == 'FLAT' else f'tbox(h, {im}, {a}, {gx}, {gy}, {s.K(p["projection_blend"])}, {rep});')); s.memo[k] = f'v{s.n}'
            v = s.memo[k]; return ('c', v+'.xyz') if sock == 'Color' else ('f', v+'.w')
        if t == 'TexNoise':
            assert p['noise_type'] == 'FBM' and p['normalize']; f3 = p['noise_dimensions'] == '3D'; co = s.coord(st, n, c, lambda cc: f'gen(h, {cc})'); a = f'{co}, {I("Scale", "f")}, {I("Detail", "f")}, {I("Roughness", "f")}, {I("Lacunarity", "f")}, {I("Distortion", "f")}'; b = 'noise3' if f3 else 'noise2'
            return ('f', V('f', f'{b}({a})')) if sock == 'Fac' else ('c', V('v', f'{b}c({a})'))
        if t == 'TexVoronoi':
            k = (tuple(id(x[1]) for x in st[1:]), name, '#', c)
            if k not in s.memo: co = s.coord(st, n, c, lambda cc: f'gen(h, {cc})'); a = f'voro3({co}, {I("Scale", "f")}, {I("Randomness", "f")})'; s.n += 1; s.L.append(f'float4 v{s.n} = {a};'); s.memo[k] = f'v{s.n}'
            return ('f', s.memo[k]+'.w') if sock == 'Distance' else ('c', s.memo[k]+'.xyz')
        if t == 'TexWave': v = V('f', f'wave({s.coord(st, n, c, lambda cc: f"gen(h, {cc})")}, {I("Scale", "f")}, {I("Distortion", "f")}, {I("Detail", "f")}, {I("Detail Scale", "f")}, {I("Detail Roughness", "f")}, {I("Phase Offset", "f")})'); return 'f', v
        if t == 'TexWhiteNoise':
            d = p['noise_dimensions']; w = I('W', 'f') if d in ('1D', '4D') else None; a = s.var('v', I('Vector', 'v')) if d != '1D' else None
            if d == '1D': w = s.var('f', w); return ('f', V('f', f'hf1({w})')) if sock == 'Value' else ('c', V('v', f'float3(hf1({w}), hf2({w}, 1.f), hf2({w}, 2.f))'))
            if d == '2D': return ('f', V('f', f'hf2({a}.x, {a}.y)')) if sock == 'Value' else ('c', V('v', f'float3(hf2({a}.x, {a}.y), hf3(float3({a}.xy, 1)), hf3(float3({a}.xy, 2)))'))
            return ('f', V('f', f'hf3({a})')) if sock == 'Value' else ('c', V('v', f'float3(hf3({a}), hf4({a}, 1.f), hf4({a}, 2.f))'))
        if t == 'Math':
            o = p['operation']; a = I('Value', 'f'); b = lambda: I('Value_001', 'f'); d = lambda: I('Value_002', 'f')
            e = {'ADD': lambda: f'{a} + {b()}', 'SUBTRACT': lambda: f'{a} - {b()}', 'MULTIPLY': lambda: f'{a} * {b()}', 'DIVIDE': lambda: f'sdv({a}, {b()})', 'MULTIPLY_ADD': lambda: f'{a} * {b()} + {d()}', 'POWER': lambda: f'spw({a}, {b()})', 'ABSOLUTE': lambda: f'fabs({a})', 'MINIMUM': lambda: f'min({a}, {b()})', 'MAXIMUM': lambda: f'max({a}, {b()})', 'LESS_THAN': lambda: f'float({a} < {b()})', 'GREATER_THAN': lambda: f'float({a} > {b()})', 'SINE': lambda: f'sin({a})', 'COSINE': lambda: f'cos({a})', 'FRACT': lambda: f'fract({a})', 'FLOOR': lambda: f'floor({a})',
                 'EXPONENT': lambda: f'exp({a})', 'SQRT': lambda: f'sqrt(max({a}, 0.f))', 'SIGN': lambda: f'sign({a})', 'ARCTAN2': lambda: f'atan2({a}, {b()})', 'SMOOTH_MIN': lambda: f'smin({a}, {b()}, {d()})', 'ROUND': lambda: f'floor({a} + .5f)', 'MODULO': lambda: f'fmod({a}, {b()})', 'LOGARITHM': lambda: f'(log({a}) / log({b()}))'}[o]()
            return 'f', V('f', f'saturate({e})' if p['use_clamp'] else e)
        if t == 'VectorMath':
            o = p['operation']; a = I('Vector', 'v'); b = lambda: I('Vector_001', 'v'); d = lambda: I('Vector_002', 'v')
            if o in ('DOT_PRODUCT', 'LENGTH', 'DISTANCE'): return 'f', V('f', {'DOT_PRODUCT': lambda: f'dot({a}, {b()})', 'LENGTH': lambda: f'length({a})', 'DISTANCE': lambda: f'distance({a}, {b()})'}[o]())
            return 'v', V('v', {'ADD': lambda: f'{a} + {b()}', 'SUBTRACT': lambda: f'{a} - {b()}', 'MULTIPLY': lambda: f'{a} * {b()}', 'DIVIDE': lambda: f'sdv({a}, {b()})', 'MULTIPLY_ADD': lambda: f'{a} * {b()} + {d()}', 'SCALE': lambda: f'{a} * {I("Scale", "f")}', 'MINIMUM': lambda: f'min({a}, {b()})', 'MAXIMUM': lambda: f'max({a}, {b()})', 'NORMALIZE': lambda: f'normalize({a})', 'ABSOLUTE': lambda: f'fabs({a})', 'FRACTION': lambda: f'fract({a})', 'FLOOR': lambda: f'floor({a})', 'CROSS_PRODUCT': lambda: f'cross({a}, {b()})'}[o]())
        if t == 'Mix':
            dt = p['data_type']
            if dt == 'FLOAT': f = I('Factor_Float', 'f'); f = f'saturate({f})' if p['clamp_factor'] else f; return 'f', V('f', f'mix({I("A_Float", "f")}, {I("B_Float", "f")}, {f})')
            f = I('Factor_Vector', 'v') if dt == 'VECTOR' and p['factor_mode'] == 'NON_UNIFORM' else I('Factor_Float', 'f'); f = s.var('v', f'float3(saturate({f}))' if p['clamp_factor'] else f'float3({f})')
            if dt == 'VECTOR': return 'v', V('v', f'mix({I("A_Vector", "v")}, {I("B_Vector", "v")}, {f})')
            a, b = s.var('v', I('A_Color', 'c')), I('B_Color', 'c'); e = {'MIX': f'mix({a}, {b}, {f})', 'MULTIPLY': f'mix({a}, {a} * {b}, {f})', 'DARKEN': f'mix({a}, min({a}, {b}), {f})', 'SCREEN': f'1 - ((1 - {f}) + {f} * (1 - {b})) * (1 - {a})', 'COLOR': f'mix({a}, colr({a}, {b}), {f})', 'ADD': f'mix({a}, {a} + {b}, {f})', 'OVERLAY': f'mix({a}, ovl({a}, {b}), {f})', 'LIGHTEN': f'mix({a}, max({a}, {b}), {f})', 'SUBTRACT': f'mix({a}, {a} - {b}, {f})'}[p['blend_type']]
            return 'c', V('v', f'saturate({e})' if p['clamp_result'] else e)
        if t == 'MapRange':
            assert p['data_type'] == 'FLOAT'; a = f'{I("Value", "f")}, {I("From Min", "f")}, {I("From Max", "f")}, {I("To Min", "f")}, {I("To Max", "f")}'; it = p['interpolation_type']
            return 'f', V('f', f'mrs({a})' if it == 'SMOOTHSTEP' else f'mr{"c" if p["clamp"] else "l"}({a})')
        if t == 'Clamp': return 'f', V('f', f'clamp({I("Value", "f")}, {I("Min", "f")}, {I("Max", "f")})')
        if t == 'ValToRGB':
            r = n['ramp']; f = s.var('f', f'saturate({I("Fac", "f")})'); e = r['e']; x = s.K3(e[0][1:]); al = s.K(e[0][4]); v = s.var('v', x)
            for a, b in zip(e, e[1:]):
                u = f'saturate(({f} - {s.K(a[0])}) * {s.K(1/max(b[0]-a[0], 1e-6))})'
                if r['i'] == 'EASE' or r['i'] == 'B_SPLINE' or r['i'] == 'CARDINAL': u = f'smoothstep(0.f, 1.f, {u})'
                if r['i'] == 'CONSTANT': u = f'float({f} >= {s.K(b[0])})'
                s.L.append(f'{v} = mix({v}, {s.K3(b[1:])}, {u});')
            return ('c', v) if sock == 'Color' else ('f', al)
        if t == 'RGBCurve':
            C = n['curve']; a = s.var('v', f'saturate({I("Color", "c")})'); v = s.var('v', a); ch = []
            for q, x in enumerate('xyz'):
                A = [C[q][min(63, max(0, round(C[3][i]*63)))] for i in range(0, 64, 9)]; s.n += 1; s.L.append(f'{{ const float c_[8] = {{{", ".join(F(z) for z in A)}}}; float t_ = {a}.{x} * 7; int i_ = min(int(t_), 6); {v}.{x} = mix(c_[i_], c_[i_ + 1], t_ - i_); }}')
            return 'c', V('v', f'mix({a}, {v}, {I("Fac", "f")})')
        if t == 'HueSaturation': return 'c', V('v', f'hsvn({I("Hue", "f")}, {I("Saturation", "f")}, {I("Value", "f")}, {I("Fac", "f")}, {I("Color", "c")})')
        if t == 'BrightContrast': return 'c', V('v', f'max((1 + {I("Contrast", "f")}) * {I("Color", "c")} + {I("Bright", "f")} - {I("Contrast", "f")} * .5f, 0.f)')
        if t == 'Gamma': return 'c', V('v', f'gam({I("Color", "c")}, {I("Gamma", "f")})')
        if t == 'Invert': a = s.var('v', I('Color', 'c')); return 'c', V('v', f'mix({a}, 1 - {a}, {I("Fac", "f")})')
        if t == 'RGBToBW': return 'f', V('f', f'lumi({I("Color", "c")})')
        if t in ('SeparateColor', 'SeparateXYZ'):
            hsv = p.get('mode', 'RGB') == 'HSV'; assert hsv or p.get('mode', 'RGB') == 'RGB'; k = (tuple(id(x[1]) for x in st[1:]), name, '#', c)
            if k not in s.memo: z = I('Color' if t == 'SeparateColor' else 'Vector', 'v'); s.memo[k] = s.var('v', f'rgb2hsv({z})' if hsv else z)
            return 'f', s.memo[k]+{'Red': '.x', 'Green': '.y', 'Blue': '.z', 'X': '.x', 'Y': '.y', 'Z': '.z'}[sock]
        if t == 'CombineColor': return 'c', V('v', f'float3({I("Red", "f")}, {I("Green", "f")}, {I("Blue", "f")})')
        if t == 'CombineXYZ': return 'v', V('v', f'float3({I("X", "f")}, {I("Y", "f")}, {I("Z", "f")})')
        if t == 'NormalMap':
            assert p['space'] == 'TANGENT'; return 'v', V('v', f'nmap(h, {I("Color", "c")}, {I("Strength", "f")})')
        if t == 'Bump':
            nn = s.N(st, n)
            if not s.linked(n, 'Height'): return 'v', nn
            # everything only the bump needs sits in one block that far-away hits skip
            keep = dict(s.memo); s.n += 1; v = f'v{s.n}'; s.L.append(f'float3 {v} = {nn}; if (!h.lite) {{'); a, x, y = I('Height', 'f', 0), I('Height', 'f', 3), I('Height', 'f', 4); s.L.append(f'{v} = bumpn(h, {a}, {x}, {y}, {I("Strength", "f")}, {"-" if p["invert"] else ""}{I("Distance", "f")}, {v}); }}'); s.memo = keep; return 'v', v
        raise Exception(f'{t} {sock}')
    # --- closures
    def closure(s, st, n, key, w):
        i = next(x for x in n['i'] if x['id'] == key)
        if 'l' not in i: return
        st, name, sock = s.follow(st, i['l'])[:3] if s.follow(st, i['l'])[0] else (None, None, None)
        if st is None: return
        n = st[-1][0][name]; t = n['t'].replace('ShaderNode', ''); I = lambda k, ty: s.inp(st, n, k, 0, ty)
        if t == 'MixShader': f = s.var('f', f'saturate({I("Fac", "f")})'); a = s.var('v', f'{w} * (1 - {f})'); b = s.var('v', f'{w} * {f}'); s.closure(st, n, 'Shader', a); s.closure(st, n, 'Shader_001', b)
        elif t == 'AddShader': s.closure(st, n, 'Shader', w); s.closure(st, n, 'Shader_001', w)
        elif t == 'Emission': s.L.append(f'm.emit += {w} * {I("Color", "c")} * {I("Strength", "f")};')
        elif t == 'BsdfTransparent': s.L.append(f'm.through += {w} * {I("Color", "c")};')
        elif t == 'BsdfDiffuse': s.L.append(f'm_diff(m, {w}, {I("Color", "c")}, {s.N(st, n)});')
        elif t == 'BsdfTranslucent': s.L.append(f'm_lucent(m, {w}, {I("Color", "c")}, {s.N(st, n)});')
        elif t == 'BsdfAnisotropic': s.L.append(f'm_spec(m, {w}, {I("Color", "c")}, {I("Roughness", "f")}, {s.N(st, n)});')
        elif t == 'BsdfGlass': s.L.append(f'm_glass(m, {w}, {I("Color", "c")}, {I("Roughness", "f")}, {I("IOR", "f")}, {s.N(st, n)});')
        elif t == 'BsdfPrincipled': s.L.append(f'm_prin(m, {w}, {I("Base Color", "c")}, {I("Metallic", "f")}, {I("Roughness", "f")}, {I("IOR", "f")}, {I("Alpha", "f")}, {s.N(st, n)}, {I("Subsurface Weight", "f")}, {I("Specular IOR Level", "f")}, {I("Specular Tint", "c")}, {I("Transmission Weight", "f")}, {I("Coat Weight", "f")}, {I("Coat Roughness", "f")}, {I("Sheen Weight", "f")}, {I("Sheen Roughness", "f")}, {I("Sheen Tint", "c")}, {I("Emission Color", "c")}, {I("Emission Strength", "f")});')
        else: raise Exception('closure '+t)
    def types(s, st, n, key, acc):
        i = next(x for x in n['i'] if x['id'] == key)
        if 'l' not in i: return
        q = s.follow(st, i['l'])
        if q[0] is None: return
        n = q[0][-1][0][q[1]]; t = n['t'].replace('ShaderNode', '')
        if t == 'BsdfPrincipled':
            a = next(x for x in n['i'] if x['id'] == 'Alpha'); acc.add('alpha' if 'l' in a and s.follow(q[0], a['l'])[0] else 'Principled' if (a if 'l' not in a else s.follow(q[0], a['l'])[1]).get('v', 1) >= .999 else 'alpha')
            tw = next(x for x in n['i'] if x['id'] == 'Transmission Weight')
            if tw.get('v', 0) > 0 or 'l' in tw: acc.add('BsdfGlass')
        else: acc.add(t)
        for k in ('Shader', 'Shader_001'):
            if any(x['id'] == k for x in n['i']): s.types(q[0], n, k, acc)
gens = {}; info = []; W = open(OUT+'/materials.h', 'w'); W.write('// Generated by pipeline/shadergen.py from the scene\'s own shader graphs. Do not edit.\n#pragma once\n#include "nodes.h"\nstatic float3 colr(float3 a, float3 b) { float3 h = rgb2hsv(b); if (h.y == 0) return a; float3 q = rgb2hsv(a); return hsv2rgb(float3(h.x, h.y, q.z)); }\n')
names = list(D['mats']); bad = 0
for name in names:
    m = D['mats'][name]; g = Gen(name, m); acc = set()
    try:
        o = next((n for n in m['g'].values() if n['t'] == 'ShaderNodeOutputMaterial' and n['p'].get('is_active_output')), None)
        if o: st = [(m['g'], None, 0)]; g.types(st, o, 'Surface', acc); g.closure(st, o, 'Surface', 'float3(1)')
        else: g.L.append('m.diff += .5f; m.N += h.N;')
    except Exception as e: bad += 1; print('FAIL', name, repr(e)); g.L = ['m.diff += .5f; m.N += h.N;']; g.k = []
    gens.setdefault('\n'.join(g.L), []).append((name, g.k)); info.append(acc)
fns = []; K = []; table = {}
for body, ms in gens.items():
    n = len(ms[0][1]); same = [all(k[i] == ms[0][1][i] for _, k in ms) for i in range(n)]; ix = {}
    for i in range(n):
        if not same[i]:
            col = tuple(k[i] for _, k in ms); ix[i] = next((ix[j] for j in ix if tuple(k[j] for _, k in ms) == col), len(set(ix.values())))
    w = len(set(ix.values())); base = len(K)
    for q, (nm, k) in enumerate(ms):
        row = [0.]*w
        for i, j in ix.items(): row[j] = k[i]
        table[nm] = (len(fns), base+q*w); K += row
    f = lambda m: F(ms[0][1][int(m[1])]) if same[int(m[1])] else f'k[{ix[int(m[1])]}]'; g = lambda m: str(int(ms[0][1][int(m[1])])) if same[int(m[1])] else f'uint(k[{ix[int(m[1])]}])'
    b = re.sub('\x03(\\d+)\x02', g, re.sub('\x01(\\d+)\x02', f, body)); W.write(f'// {ms[0][0]}{" and %d more" % (len(ms)-1) if len(ms) > 1 else ""}\n__attribute__((noinline)) static void s{len(fns)}(thread const Hit& h, device const float* k, thread Mat& m) {{\n{b}\n}}\n'); fns.append(ms)
cut = lambda a: 'alpha' in a or 'BsdfTransparent' in a
GL = re.compile(game.current()['materials']['glass'])
pane = lambda a: 'BsdfTransparent' in a and any('Glossy' in x or 'Anisotropic' in x for x in a) and not any(x in a for x in ('Principled', 'alpha', 'BsdfDiffuse', 'BsdfTranslucent', 'Emission'))      # clear with a mirror on it: a window
flags = {}
for nm, a in zip(names, info):
    fl = 0
    if cut(a) or 'BsdfGlass' in a: fl |= 4
    if 'BsdfGlass' in a or pane(a) or (cut(a) and GL.search(nm)): fl |= 2
    elif cut(a): fl |= 1
    flags[nm] = fl
def switch(name, use):
    W.write(f'static void {name}(uint fn, thread const Hit& h, device const float* k, thread Mat& m) {{ m.diff = m.lucent = m.through = m.emit = m.F0 = m.N = m.refr = 0; m.rough = m.specw = m.coat = m.sheen = m.refrr = 0; m.coatr = .03f; m.ior = 1.5f;\n switch (fn) {{\n'); [W.write(f'  case {i}: s{i}(h, k, m); break;\n') for i in range(len(fns)) if use(i)]; W.write('  default: m.diff = .5f; break; }\n m.rough = m.specw > 0 ? m.rough / m.specw : .5f; float l = length(m.N); m.N = l > 1e-4f ? m.N / l : h.N; }\n')
switch('surface', lambda i: True); switch('surface_alpha', lambda i: any(flags[n] for n, _ in fns[i])); W.write(f'constant uint SLOTS = {len(SLOT)};\n'); W.close()
K = K or [0.]; open(OUT+'/k.bin', 'wb').write(struct.pack(f'<{len(K)}f', *K)); json.dump(dict(slots=[[a, b, i] for (a, b), i in SLOT.items()], mats=[dict(name=n, fn=table[n][0], k=table[n][1], flags=flags[n]) for n in names]), open(OUT+'/mats.json', 'w'))
print('materials', len(names), 'functions', len(fns), 'constants', len(K), 'failed', bad, 'slots', SLOT); print('cut', [n for n in names if flags[n] & 1]); print('glass', [n for n in names if flags[n] & 2])
