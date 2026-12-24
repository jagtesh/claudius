"""A small house on a mound, turned by 33 degrees, made from nothing: run by Blender before every step of the pipeline.
Run it alone to look at it:  Blender --python games/pavilion/scene.py"""
import bpy, math, random
from mathutils import Matrix, Vector
random.seed(4); D = bpy.data; bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; COL = sc.collection; TURN = Matrix.Rotation(math.radians(33), 4, 'Z'); FLOOR = .45


def material(name, color, rough=.6, noise=0, scale=4, bump=0, stretch=(1, 1, 1), **k):
    m = D.materials.new(name); t = m.node_tree if m.node_tree else (setattr(m, 'use_nodes', True), m.node_tree)[1]; p = next(n for n in t.nodes if n.type == 'BSDF_PRINCIPLED'); L = t.links.new; p.inputs['Base Color'].default_value = (*color, 1); p.inputs['Roughness'].default_value = rough
    for a, v in k.items(): p.inputs[a.replace('_', ' ')].default_value = v
    if noise or bump:
        c = t.nodes.new('ShaderNodeTexCoord'); s = t.nodes.new('ShaderNodeMapping'); s.inputs['Scale'].default_value = stretch; L(c.outputs['Object'], s.inputs[0]); n = t.nodes.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = scale; n.inputs['Detail'].default_value = 6; L(s.outputs[0], n.inputs['Vector'])
        r = t.nodes.new('ShaderNodeValToRGB'); r.color_ramp.elements[0].position = .3; r.color_ramp.elements[1].position = .7; r.color_ramp.elements[0].color = (*[x*(1-noise) for x in color], 1); r.color_ramp.elements[1].color = (*[min(x*(1+noise), .9) for x in color], 1); L(n.outputs[0], r.inputs[0]); L(r.outputs[0], p.inputs['Base Color'])
        if bump: b = t.nodes.new('ShaderNodeBump'); b.inputs['Strength'].default_value = bump; b.inputs['Distance'].default_value = .01; L(n.outputs[0], b.inputs['Height']); L(b.outputs[0], p.inputs['Normal'])
    return m


def mesh(name, verts, faces, mat, M=Matrix(), smooth=False):
    me = D.meshes.new(name); me.from_pydata(verts, [], faces); me.materials.append(mat); o = D.objects.new(name, me); COL.objects.link(o); o.matrix_world = M
    if smooth: me.polygons.foreach_set('use_smooth', [True]*len(me.polygons))
    return o


F6 = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
def box(name, lo, hi, mat, M=TURN): (a, b, c), (x, y, z) = lo, hi; return mesh(name, [(a, b, c), (x, b, c), (x, y, c), (a, y, c), (a, b, z), (x, b, z), (x, y, z), (a, y, z)], F6, mat, M)


plaster = material('plaster', (.74, .71, .65), .85, .08, 3, .25); wood = material('floor', (.36, .2, .1), .35, .45, 3, .1, (14, .8, 1)); beam = material('beam', (.2, .11, .06), .6, .3, 5, .3, (1, 8, 8)); stone = material('stone', (.42, .4, .37), .8, .3, 9, .5); red = material('paint', (.45, .05, .04), .4); blue = material('paint2', (.04, .16, .3), .4)
earth = material('earth', (.09, .13, .035), .9, .4, 1.2, .5); brass = material('brass', (.8, .55, .22), .25, Metallic=1.); glass = material('glass', (1, 1, 1), 0., Transmission_Weight=1., IOR=1.45); glow = material('lamp', (1, .7, .4), .5, Emission_Strength=12.); glow.node_tree.nodes['Principled BSDF'].inputs['Emission Color'].default_value = (1, .62, .3, 1)
# light may pass the panes on its way to a surface, as people usually set up glass for Cycles
t = glass.node_tree; lp = t.nodes.new('ShaderNodeLightPath'); tr = t.nodes.new('ShaderNodeBsdfTransparent'); mx = t.nodes.new('ShaderNodeMixShader'); mt = t.nodes.new('ShaderNodeMath'); mt.operation = 'MAXIMUM'; t.links.new(lp.outputs['Is Shadow Ray'], mt.inputs[0]); t.links.new(lp.outputs['Is Diffuse Ray'], mt.inputs[1]); t.links.new(mt.outputs[0], mx.inputs[0]); t.links.new(t.nodes['Principled BSDF'].outputs[0], mx.inputs[1]); t.links.new(tr.outputs[0], mx.inputs[2]); t.links.new(mx.outputs[0], t.nodes['Material Output'].inputs[0])
leaf = material('leaf', (.1, .24, .05), .5); t = leaf.node_tree; tr = t.nodes.new('ShaderNodeBsdfTranslucent'); tr.inputs[0].default_value = (.2, .4, .06, 1); mx = t.nodes.new('ShaderNodeMixShader'); mx.inputs[0].default_value = .4; pb = t.nodes['Principled BSDF']; t.links.new(pb.outputs[0], mx.inputs[1]); t.links.new(tr.outputs[0], mx.inputs[2]); t.links.new(mx.outputs[0], t.nodes['Material Output'].inputs[0])
# the ground: a mound, flat under the house
def ground(x, y): r = math.hypot(x, y); return .25*math.sin(x*.35+1)*math.cos(y*.3)*min(max((r-6)/5, 0), 1)+.9*max((r-13)/6, 0)**2
N = 90; S = 44/N; V = [(i*S-22, j*S-22, ground(i*S-22, j*S-22)) for j in range(N+1) for i in range(N+1)]; mesh('GROUND', V, [(j*(N+1)+i, j*(N+1)+i+1, (j+1)*(N+1)+i+1, (j+1)*(N+1)+i) for j in range(N) for i in range(N)], earth, smooth=True)
# the house: 8 x 6 m, walls .2 thick, a wall across it, two doors, three windows
box('HOUSE_base', (-4.2, -3.2, -.3), (4.2, 3.2, FLOOR), stone); box('HOUSE_floor', (-4, -3, FLOOR), (4, 3, FLOOR+.02), wood); FL = FLOOR+.02; H = 3.2
def wall(name, along, at, a, b, holes, M=TURN):       # holes: (from, to, sill, top)
    def part(i, u0, u1, z0, z1):
        if u1-u0 > 1e-3 and z1-z0 > 1e-3: box(f'{name}_{i}', *(((u0, at-.1, z0), (u1, at+.1, z1)) if along == 'x' else ((at-.1, u0, z0), (at+.1, u1, z1))), plaster, M)
    u = a
    for i, (p, q, s, t_) in enumerate(sorted(holes)): part(f'{i}a', u, p, FLOOR-.3, H); part(f'{i}b', p, q, FLOOR-.3, s); part(f'{i}c', p, q, t_, H); u = q
    part('end', u, b, FLOOR-.3, H)
DOORTOP = FL+2.1; wall('WALL_front', 'x', -3.1, -4.2, 4.2, [(-1.0, 0, FL, DOORTOP), (1.4, 3.2, 1.35, 2.75)]); wall('WALL_back', 'x', 3.1, -4.2, 4.2, [(-3, -.8, 1.2, 2.75)]); wall('WALL_left', 'y', -4.1, -3, 3, []); wall('WALL_right', 'y', 4.1, -3, 3, [(-.2, 2.2, .7, 2.85)]); wall('WALL_inner', 'y', .8, -3, 3, [(.9, 1.85, FL, DOORTOP)])
box('ROOF', (-4.6, -3.6, H), (4.6, 3.6, H+.22), beam)
for i in range(7): box(f'BEAM_{i}', (-3.8+i*1.27, -3, H-.18), (-3.68+i*1.27, 3, H), beam)
def door(name, hinge, turn, width, mat):       # the object's origin is the hinge
    M = TURN @ Matrix.Translation((*hinge, FL)) @ Matrix.Rotation(math.radians(turn), 4, 'Z'); o = box(name, (.005, -.02, .01), (width-.01, .02, 2.08), mat, M)
    for s in (-1, 1):
        k = box(name+f'_handle{s}', (width-.16, s*.045-.012, .95), (width-.04, s*.045+.012, .975), brass, Matrix()); k.parent = o
door('DOOR_front', (-1.0, -3.1), 0, 1.0, red); door('DOOR_inner', (.8, 1.85), -90, .95, blue)
def window(name, c, half, n):                   # frame, glass and a light portal
    n = Vector(n); u = n.cross(Vector((0, 0, 1))); M = TURN @ Matrix.Translation(c) @ Matrix((u, Vector((0, 0, 1)), n)).transposed().to_4x4(); w, h = half
    for i, (a, b) in enumerate((((-w, -h, -.03), (w, -h+.05, .03)), ((-w, h-.05, -.03), (w, h, .03)), ((-w, -h, -.03), (-w+.05, h, .03)), ((w-.05, -h, -.03), (w, h, .03)), ((-.02, -h, -.025), (.02, h, .025)))): box(f'{name}_{i}', a, b, beam, M)
    box(f'{name}_pane', (-w+.05, -h+.05, -.003), (w-.05, h-.05, .003), glass, M); portal(name, c, half, n)
def portal(name, c, half, n):
    n = Vector(n); u = n.cross(Vector((0, 0, 1))); l = D.lights.new(name+'_portal', 'AREA'); l.shape = 'RECTANGLE'; l.size, l.size_y = half[0]*2, half[1]*2; l.cycles.is_portal = True; o = D.objects.new(name+'_portal', l); COL.objects.link(o); o.matrix_world = TURN @ Matrix.Translation(c) @ Matrix((u, Vector((0, 0, 1)), n)).transposed().to_4x4()
window('WINDOW_a', (2.3, -3.1, 2.05), (.9, .7), (0, -1, 0)); window('WINDOW_b', (-1.9, 3.1, 1.975), (1.1, .775), (0, 1, 0)); window('WINDOW_c', (4.1, 1, 1.775), (1.2, 1.075), (1, 0, 0)); portal('FRONT', (-.5, -3.05, FL+1.05), (.5, 1.05), (0, -1, 0))
for n, a, b in (('ROOM_front', -4.1, .8), ('ROOM_side', .8, 4.1)):
    o = D.objects.new(n, None); o.empty_display_type = 'CUBE'; o.empty_display_size = 1; COL.objects.link(o); o.matrix_world = TURN @ Matrix.Translation(((a+b)/2, 0, 1.9)) @ Matrix.Diagonal(((b-a)/2, 3.1, 1.5, 1))
# things to walk around
box('TABLE_top', (-2.9, -.2, FL+.72), (-1.3, .7, FL+.76), beam)
for i, (x, y) in enumerate(((-2.85, -.15), (-1.4, -.15), (-2.85, .6), (-1.4, .6))): box(f'TABLE_leg{i}', (x, y, FL), (x+.05, y+.05, FL+.72), beam)
def ball(name, c, r, mat, squash=1, M=TURN):
    n, m = 32, 16; v = [(r*math.sin(math.pi*j/m)*math.cos(2*math.pi*i/n), r*math.sin(math.pi*j/m)*math.sin(2*math.pi*i/n), r*squash*math.cos(math.pi*j/m)) for j in range(m+1) for i in range(n)]; return mesh(name, v, [(j*n+i, (j+1)*n+i, (j+1)*n+(i+1) % n, j*n+(i+1) % n) for j in range(m) for i in range(n)], mat, M @ Matrix.Translation(c), True)
ball('BOWL', (-2.1, .25, FL+.84), .16, brass, .5); ball('LAMP', (2.6, -1.6, 2.3), .14, glow); ball('GLOBE', (-1.65, .1, FL+.85), .09, glass)
# front: steps to the door; along the side: a ramp to the same landing
box('STEP_landing', (-2.2, -4.4, -.3), (.9, -3.2, FLOOR), stone)
for i in range(2): box(f'STEP_{i}', (-1.4, -4.4-.32*(i+1), -.3), (.4, -4.4-.32*i, FLOOR*(2-i)/3), stone)
mesh('RAMP', [(-6.4, -4.4, -.15), (-2.2, -4.4, -.15), (-2.2, -3.2, -.15), (-6.4, -3.2, -.15), (-6.4, -4.4, -.02), (-2.2, -4.4, FLOOR), (-2.2, -3.2, FLOOR), (-6.4, -3.2, -.02)], F6, stone, TURN)
# a tree whose leaves and grass whose blades move in the wind: instances through geometry nodes' older cousin, plain linked copies
trunk = ball('TRUNK', (5.4, -5.6, 1.1), .16, beam, 8, Matrix()); lm = D.meshes.new('leaf'); lm.from_pydata([(0, 0, 0), (.035, .05, .01), (0, .13, 0), (-.035, .05, .01)], [], [(0, 1, 2), (0, 2, 3)]); lm.materials.append(leaf)
for i in range(2600): d = Vector((random.gauss(0, 1), random.gauss(0, 1), random.gauss(0, 1))).normalized()*random.uniform(.5, 1.)**.4; o = D.objects.new(f'PLANT_leaf{i}', lm); COL.objects.link(o); o.matrix_world = Matrix.Translation((5.4+d.x*1.5, -5.6+d.y*1.5, 3.+d.z*1.2)) @ Matrix.Rotation(random.uniform(0, 6.28), 4, 'Z') @ Matrix.Rotation(random.uniform(-1.2, .4), 4, 'X') @ Matrix.Scale(random.uniform(.9, 1.7), 4)
tufts = []
for k in range(6):
    v, f = [], []
    for b in range(26): a = random.uniform(0, 6.28); r = random.uniform(0, .13); x, y = r*math.cos(a), r*math.sin(a); h = random.uniform(.05, .15); a = random.uniform(0, 6.28); w = .003; lx, ly = math.cos(a), math.sin(a); s = random.uniform(.1, .5)*h; n = len(v); v += [(x-ly*w, y+lx*w, -.02), (x+ly*w, y-lx*w, -.02), (x+lx*s*.4+ly*w*.7, y+ly*s*.4-lx*w*.7, h*.6), (x+lx*s*.4-ly*w*.7, y+ly*s*.4+lx*w*.7, h*.6), (x+lx*s, y+ly*s, h)]; f += [(n, n+1, n+2, n+3), (n+3, n+2, n+4)]
    m = D.meshes.new(f'tuft{k}'); m.from_pydata(v, [], f); m.materials.append(leaf); tufts.append(m)
INV = TURN.inverted(); n = 0
while n < 9000:
    x, y = random.uniform(-12, 12), random.uniform(-12, 12); q = INV @ Vector((x, y, 0))
    if abs(q.x) < 4.3 and abs(q.y) < 3.3 or -6.5 < q.x < 1 and -5.1 < q.y < -3.1: continue
    o = D.objects.new(f'GRASS_{n}', random.choice(tufts)); COL.objects.link(o); o.matrix_world = Matrix.Translation((x, y, ground(x, y))) @ Matrix.Rotation(random.uniform(0, 6.28), 4, 'Z') @ Matrix.Scale(random.uniform(.8, 1.5), 4); n += 1
# a rug of real strands
nc = 26000; pts = 4; cu = D.hair_curves.new('RUG_pile'); cu.add_curves([pts]*nc); P = []
for i in range(nc): x, y = random.uniform(-3.2, -.9), random.uniform(-2.2, -1.); a = random.uniform(0, 6.28); P += [c for j in range(pts) for c in (x+math.cos(a)*.006*(j/3)**2, y+math.sin(a)*.006*(j/3)**2, FL+.014*j/3)]
cu.position_data.foreach_set('vector', P); cu.attributes.new('radius', 'FLOAT', 'POINT').data.foreach_set('value', [.0016]*(nc*pts)); wool = material('wool', (.5, .3, .12), .9); cu.materials.append(wool); o = D.objects.new('RUG_pile', cu); COL.objects.link(o); o.matrix_world = TURN; box('RUG_base', (-3.2, -2.2, FL), (-.9, -1, FL+.004), wool)
# the only light: a sky texture with the sun in it
w = D.worlds.new('world'); sc.world = w; w.node_tree or setattr(w, 'use_nodes', True); t = w.node_tree; s = t.nodes.new('ShaderNodeTexSky'); s.sun_elevation = math.radians(28); s.sun_rotation = math.radians(150); s.sun_disc = True; bg = next(n for n in t.nodes if n.type == 'BACKGROUND'); t.links.new(s.outputs[0], bg.inputs[0]); bg.inputs[1].default_value = .3
c = D.cameras.new('camera'); c.angle = math.radians(78); o = D.objects.new('camera', c); COL.objects.link(o); sc.camera = o; o.matrix_world = Matrix.Translation((-1.2, -9.5, 1.7)) @ Matrix.Rotation(math.radians(5), 4, 'Z') @ Matrix.Rotation(math.radians(90), 4, 'X'); sc.render.engine = 'CYCLES'; bpy.context.view_layer.update(); print('## pavilion:', len(sc.objects), 'objects')
