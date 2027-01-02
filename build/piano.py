"""The piano of the music panel: one octave of a grand's keyboard, rendered with Blender (pip install bpy, Python 3.13) in layers that the page puts together.
For each MODE of board w w0 w1 w2 b bd bl:  python piano.py DIR/MODE.png MODE
Then, with Pillow:                          python piano.py DIR sheets        (writes app/web/piano)"""
import math, sys
from pathlib import Path

def sheets(src):
    from PIL import Image
    to = Path(__file__).resolve().parents[1] / "app/web/piano"; to.mkdir(exist_ok=True); load = lambda m, kind: Image.open(Path(src) / f"{m}.png").convert(kind); save = lambda im, name: im.save(to / (name + ".webp"), quality=90, method=6)
    save(load("board", "RGB"), "board"); save(load("w", "RGB"), "up")
    down = load("w", "RGB"); w, h = down.size; p = w // 7
    for i, m in enumerate(("w0", "w1", "w0", "w1", "w0", "w1", "w2")): down.paste(load(m, "RGB").crop((i * p, 0, (i + 1) * p, h)), (i * p, 0))   # each held key from the picture in which its neighbours are up
    save(down, "down")
    for m, name in (("b", "sharp"), ("bd", "sharp-down"), ("bl", "sharp-lit")):
        im = load(m, "RGBA"); im.paste((0, 0, 0, 0), (0, h - round(43.3 * w / 164.5), w, h)); save(im, name)       # nothing below the fronts of the black keys
if sys.argv[2] == "sheets": sheets(sys.argv[1]); sys.exit()
import bpy, bmesh
from mathutils import Vector
OUT, MODE = sys.argv[1], sys.argv[2]; RES = int(sys.argv[3]) if len(sys.argv) > 3 else 840; SPP = int(sys.argv[4]) if len(sys.argv) > 4 else 64
P, OCT = 23.5, 23.5 * 7            # mm
L, LB = 150, 97                    # length of the white and of the black keys
TILT = math.radians(36)            # how far above the keys the eye is
SHARP = {1: .90, 3: 2.10, 6: 3.88, 8: 5.0, 10: 6.12}; WHITE = [0, 2, 4, 5, 7, 9, 11]
HALF, GAP, THICK = 6.9, 0.55, 15.5
EXPOSURE = .15
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene

def mat(name, color, rough, coat=0, spec=.5, sub=0):
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1); b.inputs["Roughness"].default_value = rough
    b.inputs["Coat Weight"].default_value = coat; b.inputs["Coat Roughness"].default_value = .04; b.inputs["Specular IOR Level"].default_value = spec
    if sub: b.inputs["Subsurface Weight"].default_value = sub; b.inputs["Subsurface Scale"].default_value = 1.2
    return m
white, black = mat("white", (.86, .87, .885), .22, .5, sub=.12), mat("black", (.003, .003, .0035), .26, .3, .35)
lacquer, felt = mat("lacquer", (.004, .004, .005), .08, 1), mat("felt", (.16, .012, .02), 1, 0, .1)
dark = mat("dark", (.004, .004, .004), .9, 0, 0)

def solid(name, rings, material, bevel, segs=4):
    """A body from rings of points, one above the other."""
    bm = bmesh.new(); vs = [[bm.verts.new(p) for p in r] for r in rings]; n = len(rings[0])
    bm.faces.new(vs[0][::-1]); bm.faces.new(vs[-1])
    for a, b in zip(vs, vs[1:]):
        for i in range(n): bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); o = bpy.data.objects.new(name, me); sc.collection.objects.link(o); me.materials.append(material)
    for f in me.polygons: f.use_smooth = True
    b = o.modifiers.new("b", "BEVEL"); b.width, b.segments, b.limit_method, b.angle_limit, b.harden_normals = bevel, segs, "ANGLE", math.radians(25), True
    return o
keys = {}
for o in (-1, 0, 1):
    for i, n in enumerate(WHITE):
        x0, x1 = (o * 7 + i) * P + GAP / 2, (o * 7 + i + 1) * P - GAP / 2
        l, r = x0, x1
        for s, at in SHARP.items():
            c = (o * 7 + at) * P
            if x0 - 3 < c + HALF and c < x0 + P / 2: l = max(l, c + HALF + .9)
            if x1 + 3 > c - HALF and c > x1 - P / 2: r = min(r, c - HALF - .9)
        y = L - LB - 1.2                                   # y grows away from the eye, 0 is the front of the keys
        shape = [(x0, 0)] + ([(x0, y), (l, y)] if l > x0 else []) + [(l, L + 70), (r, L + 70)] + ([(r, y), (x1, y)] if r < x1 else []) + [(x1, 0)]
        keys[(o, n)] = solid(f"w{o}{n}", [[(a, b, z) for a, b in shape] for z in (-THICK, 0)], white, 1.1)
    for s, at in SHARP.items():
        c, y = (o * 7 + at) * P, L - LB
        ring = lambda h, f, z: [(c - h, y + f, z), (c - h, L + 70, z), (c + h, L + 70, z), (c + h, y + f, z)]
        keys[(o, s)] = solid(f"b{o}{s}", [ring(HALF, 0, -6), ring(HALF, 0, 1.5), ring(HALF - 1.7, 6.5, 11.5)], black, 1.5, 6)
def box(name, a, b, material, bevel=.6):
    return solid(name, [[(a[0], a[1], z), (a[0], b[1], z), (b[0], b[1], z), (b[0], a[1], z)] for z in (a[2], b[2])], material, bevel)
W = OCT * 1.6
rail = box("rail", (-W, -40, -40), (OCT + W, -2.4, -9.5), lacquer, 2.2)
bed = box("bed", (-W, -2, -60), (OCT + W, L + 60, -40), dark)
board = box("board", (-W, L, 3.2), (OCT + W, L + 20, 70), lacquer, 2.5); board2 = box("strip", (-W, L - 2.2, 12.6), (OCT + W, L + 1, 15.2), felt, 1)

def down(n, mm=8.5):
    for o in (-1, 0, 1):
        k = keys[(o, n)]; k.location = (0, 0, 0); a = math.atan(mm / 235); k.rotation_euler = (a, 0, 0); piv = Vector((0, 235, 0)); k.location = piv - k.rotation_euler.to_matrix() @ piv
def light(name, at, to, size, power, color=(1, 1, 1)):
    d = bpy.data.lights.new(name, "AREA"); d.shape = "RECTANGLE"; d.size, d.size_y = size; d.energy = power; d.color = color
    o = bpy.data.objects.new(name, d); o.location = at; o.rotation_euler = (Vector(to) - Vector(at)).to_track_quat("-Z", "Y").to_euler(); sc.collection.objects.link(o); return o
M = OCT / 2
# the same light over every octave, so that the picture can be laid side by side: long softboxes, along the keyboard
light("sheen", (M, 560, 415), (M, 90, 0), (2600, 150), 1.0e6, (1, .99, .975))      # behind the lid: what the black keys mirror, strongest at their front end
light("soft", (M, -330, 520), (M, 40, 0), (2600, 220), 3.6e6, (1, .995, .985))
sd = bpy.data.lights.new("sun", "SUN"); sd.energy = 1.9; sd.angle = math.radians(7); sd.color = (1, .985, .96); so = bpy.data.objects.new("sun", sd); sc.collection.objects.link(so)
so.rotation_euler = (Vector((.62, -.34, -.72))).to_track_quat("-Z", "Y").to_euler()      # from the left and behind: throws the shadows of the black keys
light("fill", (M, -420, 60), (M, 0, -8), (2600, 120), 1.1e6, (.97, .985, 1))      # on the fronts of the keys
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (.75, .8, .9, 1); w.node_tree.nodes["Background"].inputs[1].default_value = .2

cam = bpy.data.cameras.new("c"); cam.type = "ORTHO"; co = bpy.data.objects.new("c", cam); sc.collection.objects.link(co); sc.camera = co
up = lambda y, z: y * math.sin(TILT) + z * math.cos(TILT)   # height in the picture
lo, hi = up(-2.4, -9.5) - 3.5, up(L, 30 if MODE in ("all", "board") else 6)

if MODE == "board": lo = up(L - 2.2, 12.6); hi = lo + 30
H = hi - lo; mid = (lo + hi) / 2
co.rotation_euler = (math.pi / 2 - TILT, 0, 0); f = Vector((0, math.cos(TILT), -math.sin(TILT))); u = Vector((0, math.sin(TILT), math.cos(TILT)))
co.location = Vector((M, 0, 0)) + u * mid - f * 900; cam.clip_end = 3000
wide = OCT * (2 if MODE == "all" else 1); cam.ortho_scale = max(wide, H)
k = RES / OCT; sc.render.resolution_x, sc.render.resolution_y = round(wide * k), round(H * k); sc.render.resolution_percentage = 100
sc.render.engine = "CYCLES"; sc.cycles.samples = SPP; sc.cycles.use_denoising = True; sc.cycles.max_bounces = 6; sc.render.threads_mode = "AUTO"
sc.view_settings.view_transform = "Standard"; sc.view_settings.exposure = EXPOSURE; sc.render.image_settings.file_format = "PNG"; sc.render.film_transparent = MODE in ("b", "bd", "bl"); sc.render.image_settings.color_mode = "RGBA"
print("FRAME", round(H, 2), "mm high; white front edge at", round(up(0, 0) - lo, 2), "black front at", round(up(L - LB, 0) - lo, 2), "rail top", round(up(-2.4, -9.5) - lo, 2), "board foot", round(up(L, 3.2) - lo, 2), "res", sc.render.resolution_x, sc.render.resolution_y)
blacks, whites = [keys[(o, n)] for o in (-1, 0, 1) for n in SHARP], [keys[(o, n)] for o in (-1, 0, 1) for n in WHITE]
if MODE.startswith("w"):                                     # w, w0, w1, w2: the white keys with the shadows of the black ones, which the eye does not see
    for b in blacks + [board, board2]: b.visible_camera = False
    board.visible_shadow = board2.visible_shadow = False
    for n in {"w": [], "w0": [0, 4, 7], "w1": [2, 5, 9], "w2": [11]}[MODE]: down(n)
elif MODE in ("b", "bd", "bl"):                                   # b, bd: the black ones alone
    for x in whites + [rail, bed, board, board2]: x.is_holdout = x in whites; x.visible_camera = x in whites or False
    board.visible_shadow = board2.visible_shadow = False
    if MODE == "bl": black.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (.8, .8, .8, 1)      # the shading of a lit key, for the page to colour
    if MODE != "b":
        for n in SHARP: down(n, 7)
elif MODE == "board": board.visible_shadow = True
elif MODE == "all":
    for n in (6, 9, 1): down(n, 8)
sc.render.filepath = OUT; bpy.ops.render.render(write_still=True)
