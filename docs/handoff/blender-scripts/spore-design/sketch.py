"""Quick clay sketches of alternative spore-tank shapes. python sketch.py <A|B|C|D> out.png"""
import sys, math, random
import bpy, bmesh
from mathutils import Vector, Matrix, noise

R = random.Random(3)
import os
LOOKZ = float(os.environ.get('LOOKZ', '0.55'))

def clay(name, col, rough=0.7):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*col, 1)
    b.inputs['Roughness'].default_value = rough
    return m

def setup():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'; sc.cycles.samples = 24; sc.cycles.use_denoising = True
    sc.render.resolution_x, sc.render.resolution_y = 900, 560
    sc.view_settings.view_transform = 'AgX'
    w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True
    w.node_tree.nodes['Background'].inputs[0].default_value = (0.55, 0.58, 0.62, 1)
    sun = bpy.data.lights.new('s', 'SUN'); sun.energy = 3.2; sun.angle = 0.15
    so = bpy.data.objects.new('s', sun); sc.collection.objects.link(so)
    so.rotation_euler = (math.radians(40), 0, math.radians(-40))
    bpy.ops.mesh.primitive_plane_add(size=60)
    bpy.context.active_object.data.materials.append(clay('g', (0.32, 0.3, 0.26), 1.0))
    cam = bpy.data.cameras.new('c'); co = bpy.data.objects.new('c', cam); sc.collection.objects.link(co); sc.camera = co
    co.location = (5.2, -5.6, 3.3); cam.lens = 55
    co.rotation_euler = (Vector((0, 0, LOOKZ)) - co.location).to_track_quat('-Z', 'Y').to_euler()

MATS = {}
BM = {}

def bm_for(mat):
    if mat not in BM: BM[mat] = bmesh.new()
    return BM[mat]

def ellip(mat, c, r, rot=None, wave=0.0, curl=0.0, bumpy=0.0, seed=0):
    bm = bm_for(mat)
    res = bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=16, radius=1.0)
    ph = random.Random(seed).random() * 6
    for v in res['verts']:
        x, y, z = v.co
        a = math.atan2(y, x); rad = math.sqrt(x * x + y * y)
        w = 1 + wave * math.sin(7 * a + ph) * rad
        x, y = x * w, y * w
        z -= curl * rad ** 3
        p = Vector((x * r[0], y * r[1], z * r[2]))
        if bumpy:
            p += p.normalized() * bumpy * noise.noise(p * 6 + Vector((seed, 0, 0)))
        if rot: p = rot @ p
        v.co = p + Vector(c)

def tube(mat, pts, r0, r1, ring=7):
    bm = bm_for(mat)
    rings = []
    n = len(pts)
    for i, p in enumerate(pts):
        t = (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized()
        s = t.cross(Vector((0, 0, 1)))
        if s.length < 1e-3: s = t.cross(Vector((0, 1, 0)))
        s.normalize(); u = s.cross(t)
        rr = r0 + (r1 - r0) * i / (n - 1)
        rings.append([bm.verts.new(p + (s * math.cos(2 * math.pi * k / ring) + u * math.sin(2 * math.pi * k / ring)) * rr) for k in range(ring)])
    for i in range(n - 1):
        for k in range(ring):
            bm.faces.new((rings[i][k], rings[i][(k + 1) % ring], rings[i + 1][(k + 1) % ring], rings[i + 1][k]))

def bez(p0, p1, p2, p3, n=10):
    return [p0 * (1 - t) ** 3 + p1 * 3 * (1 - t) ** 2 * t + p2 * 3 * (1 - t) * t * t + p3 * t ** 3 for t in [i / (n - 1) for i in range(n)]]

def root(p0, p3, r0, arch=0.4, out=None):
    out = out or (p3 - p0) * Vector((1, 1, 0))
    p1 = p0 + out.normalized() * 0.3 + Vector((0, 0, arch * 0.5))
    p2 = p3 + Vector((0, 0, arch)) - out.normalized() * 0.1
    pts = bez(p0, p1, p2, p3)
    pts = [p + Vector((noise.noise(p * 3), noise.noise(p * 3 + Vector((5, 0, 0)), ), 0)) * 0.05 for p in pts]
    tube('root', pts, r0, r0 * 0.15)

def underside_roots(cx, rx, ry, z, n, reach=1.35, arch=0.35, r0=0.07):
    """Branches from the whole bottom: an even scatter over the underside, splaying outward."""
    for i in range(n):
        a = R.uniform(0, 2 * math.pi); d = math.sqrt(R.random())
        p0 = Vector((cx + rx * d * math.cos(a), ry * d * math.sin(a), z))
        dirv = Vector((math.cos(a) * rx, math.sin(a) * ry, 0)).normalized()
        p3 = Vector((cx + rx * reach * (0.5 + 0.5 * d) * math.cos(a), ry * reach * (0.5 + 0.5 * d) * math.sin(a), -0.05))
        p3 += Vector((R.uniform(-.15, .15), R.uniform(-.15, .15), 0))
        root(p0, p3, r0 * R.uniform(0.6, 1.3), arch=arch * R.uniform(0.6, 1.4), out=dirv)

def shingles(cx, rx, ry, z0, rows, per_row, r, tilt=0.35, lift=0.12):
    """Staggered overlapping plates, offset row to row like roof tiles, not stacked boards."""
    for row in range(rows):
        f = row / max(1, rows - 1)
        for i in range(per_row):
            a = 2 * math.pi * (i + 0.5 * (row % 2)) / per_row
            sc = 1.0 - 0.25 * f
            c = (cx + rx * sc * math.cos(a), ry * sc * math.sin(a), z0 + lift * row + R.uniform(-.03, .03))
            rot = Matrix.Rotation(a, 3, 'Z') @ Matrix.Rotation(-tilt - 0.15 * f, 3, 'Y')
            rr = r * R.uniform(0.8, 1.2)
            ellip('cap', c, (rr * 1.1, rr, 0.07), rot=rot, wave=0.08, curl=0.04, seed=row * 50 + i)

def finish():
    for mat, bm in BM.items():
        me = bpy.data.meshes.new(mat); bm.to_mesh(me); bm.free()
        for p in me.polygons: p.use_smooth = True
        me.materials.append(MATS[mat])
        o = bpy.data.objects.new(mat, me); bpy.context.scene.collection.objects.link(o)

def pod(c, r, h, squeezed=False, seed=0):
    '''Puffball that pops up out of the body on a short neck; squeezed ones puff a jet of spores upward.'''
    c = Vector(c)
    tube('root', [c + Vector((0, 0, h * t / 5)) for t in range(6)], r * 0.45, r * 0.4)
    top = c + Vector((0, 0, h + r * 0.6))
    if squeezed:
        ellip('weapon', tuple(top - Vector((0, 0, r * 0.15))), (r * 1.15, r * 1.15, r * 0.55), bumpy=0.03, seed=seed)
        for i in range(14):
            q = random.Random(seed * 10 + i)
            d = top + Vector((q.uniform(-.1, .1), q.uniform(-.1, .1), r * 0.5 + i * 0.09))
            ellip('spore', tuple(d), (0.05 + i * 0.012,) * 3, seed=i)
    else:
        ellip('weapon', tuple(top), (r, r, r * 0.85), bumpy=0.03, seed=seed)
    ellip('cap', tuple(c + Vector((0, 0, 0.02))), (r * 0.8, r * 0.8, 0.06), wave=0.1, seed=seed + 1)   # collar it rises from

# ------------------------------------------------------------- concepts
def A():
    """Mushroom tank: tank silhouette, staggered shingle hull, root mat for tracks, puffball turret, short gill funnel."""
    ellip('cap', (0, 0, 0.55), (1.55, 0.85, 0.32))
    shingles(0, 1.35, 0.8, 0.5, 3, 11, 0.45)
    underside_roots(0, 1.3, 0.7, 0.4, 60, reach=1.2, arch=0.25)
    for c, r in (((-0.35, 0.25, 0.85), 0.3), ((-0.3, -0.28, 0.83), 0.28)):
        ellip('cap', c, (r, r, r * 0.5), bumpy=0.04, seed=int(r * 100))
    pod((0.55, 0.2, 0.9), 0.22, 0.45, squeezed=True, seed=4)
    pod((0.6, -0.3, 0.88), 0.18, 0.05, seed=5)

def B():
    """Mangrove mound: very low dome of mismatched caps grown together, dense mangrove of roots under the whole body, squeeze-sac mortar."""
    ellip('cap', (0, 0, 0.6), (1.4, 1.05, 0.3))
    for i in range(16):
        a = R.uniform(0, 2 * math.pi); d = R.uniform(0, 1)
        c = (1.1 * d * math.cos(a), 0.85 * d * math.sin(a), 0.75 + 0.25 * (1 - d) + R.uniform(-.05, .05))
        r = R.uniform(0.25, 0.5)
        tilt = Matrix.Rotation(R.uniform(-.3, .3), 3, 'X') @ Matrix.Rotation(R.uniform(-.3, .3), 3, 'Y')
        ellip('cap', c, (r, r * 0.9, 0.09), rot=tilt, wave=0.07, curl=0.08, seed=i)
    underside_roots(0, 1.2, 0.95, 0.45, 80, reach=1.6, arch=0.25, r0=0.06)
    pod((-0.2, 0, 1.0), 0.3, 0.5, squeezed=True, seed=9)
    pod((0.4, 0.35, 0.92), 0.16, 0.02, seed=10)
    pod((0.35, -0.4, 0.9), 0.14, 0.02, seed=11)

def C():
    """Shingle beetle: long low hull of offset plates down the back, compact coiled launcher (fiddlehead spring) with cup."""
    for row in range(6):
        x = 1.1 - row * 0.42
        for sd in (-1, 1):
            off = 0.18 * (row % 2)
            c = (x - off, sd * 0.42, 0.85 - 0.03 * row)
            rot = Matrix.Rotation(sd * 0.5, 3, 'X') @ Matrix.Rotation(0.25, 3, 'Y')
            ellip('cap', c, (0.38, 0.5, 0.07), rot=rot, wave=0.08, curl=0.05, seed=row * 3 + sd)
        ellip('cap', (x - 0.1, 0, 0.92), (0.3, 0.32, 0.08), wave=0.05, seed=row + 40)
    ellip('cap', (0, 0, 0.6), (1.5, 0.65, 0.3))
    for side in (-1, 1):
        for i in range(5):
            x = 1.0 - i * 0.5
            root(Vector((x, side * 0.5, 0.45)), Vector((x + 0.2, side * 1.35, -0.05)), 0.09, arch=0.5)
    underside_roots(0, 1.3, 0.55, 0.35, 30, reach=1.1, arch=0.15, r0=0.04)
    pod((-0.3, 0, 0.95), 0.2, 0.55, squeezed=True, seed=7)
    pod((0.4, 0, 0.98), 0.17, 0.03, seed=8)
    pod((-1.0, 0, 0.88), 0.15, 0.03, seed=12)

def D():
    """Fungal slab: one huge shelf fungus as the hull, staggered clusters on top, gill-lined maw at the front that spits caps."""
    ellip('cap', (0, 0, 0.62), (1.6, 1.2, 0.2), wave=0.06, curl=0.12, seed=1)
    ellip('cap', (-0.2, 0, 0.8), (1.1, 0.85, 0.2), wave=0.05, curl=0.08, seed=2)
    for i in range(22):
        a = R.uniform(0, 2 * math.pi); d = R.uniform(0.2, 1.0)
        x = -0.2 + 0.95 * d * math.cos(a); y = 0.75 * d * math.sin(a)
        if x > 0.6: continue
        r = R.uniform(0.08, 0.22)
        ellip('cap', (x, y, 0.95 + 0.12 * (1 - d) + r * 0.4), (r, r, r * 0.4), curl=0.05, seed=i + 10)
        ellip('root', (x, y, 0.9 + 0.12 * (1 - d)), (r * 0.3, r * 0.3, r * 0.7), seed=i + 60)
    pod((0.5, 0.0, 0.9), 0.24, 0.5, squeezed=True, seed=13)
    underside_roots(0, 1.4, 1.0, 0.5, 90, reach=1.5, arch=0.2, r0=0.055)


def flat_roots(cx, n, r_in, r_out, z0, r0, seed=0):
    rr = random.Random(seed)
    for i in range(n):
        a = 2 * math.pi * i / n + rr.uniform(-.15, .15)
        u = Vector((math.cos(a), math.sin(a), 0))
        p0 = Vector((cx, 0, z0)) + u * r_in
        p3 = Vector((cx, 0, -0.08)) + u * r_out * rr.uniform(0.8, 1.15)
        pts = bez(p0, p0 + u * 0.3 + Vector((0, 0, -0.05)), p3 - u * 0.3 + Vector((0, 0, 0.12)), p3, 10)
        tube('root', pts, r0 * rr.uniform(0.7, 1.2), r0 * 0.12)

def E():
    """Scout: a slender stalk gliding on a spreading slime-mould film, pale trail behind."""
    ellip('spore', (0.0, 0, 0.02), (1.1, 0.6, 0.04), wave=0.25, seed=1)            # glistening mycelium film
    for i in range(14):                                                          # trail left behind
        ellip('spore', (-1.1 - i * 0.28, R.uniform(-.1, .1), 0.01), (0.25 - i * 0.012, 0.3 - i * 0.012, 0.015), wave=0.3, seed=i)
    for i in range(18):                                                          # leading tendrils reaching forward
        a = R.uniform(-1.1, 1.1)
        p0 = Vector((0.6, 0, 0.03)); p3 = p0 + Vector((math.cos(a), math.sin(a), 0)) * R.uniform(0.4, 0.9); p3.z = 0.01
        tube('spore', bez(p0, p0 + (p3 - p0) * 0.3, p3 - (p3 - p0) * 0.3, p3, 6), 0.035, 0.008)
    pts = [Vector((0.0, 0, 0.05)) + Vector((0.05 * math.sin(t * 3), 0, t)) for t in [i / 10 * 1.3 for i in range(11)]]
    tube('cap', pts, 0.13, 0.08)
    ellip('cap', (0.06, 0, 1.38), (0.32, 0.3, 0.1), curl=0.15, wave=0.08, seed=3)
    for z in (0.5, 0.85):
        ellip('cap', (0.12, 0.08, z), (0.18, 0.14, 0.04), rot=Matrix.Rotation(-0.3, 3, 'Y'), wave=0.1, seed=int(z * 10))
    pod((0.1, -0.05, 1.42), 0.07, 0.0, seed=21)

def F():
    """Main tank: a squat rotten stump, bark plates, flat root plate; bark plates flare open to loose a thorn volley."""
    pts = [Vector((0, 0, 0.1 + z)) for z in (0, 0.3, 0.6, 0.85)]
    tube('root', pts, 0.75, 0.62, ring=12)
    ellip('root', (0, 0, 0.95), (0.62, 0.62, 0.12), bumpy=0.08, seed=4)             # broken top
    for i in range(8):                                                              # bark plates, two flared open at front
        a = 2 * math.pi * i / 8
        open_ = 0.7 if abs(math.cos(a) - 1) < 0.3 else 0.0
        c = (0.72 * math.cos(a), 0.72 * math.sin(a), 0.55)
        rot = Matrix.Rotation(a, 3, 'Z') @ Matrix.Rotation(-open_, 3, 'Y')
        ellip('cap', c, (0.08, 0.32, 0.38), rot=rot, bumpy=0.05, seed=30 + i)
    for i in range(10):                                                             # thorn volley leaving the open front
        d = Vector((1, R.uniform(-.3, .3), R.uniform(0.05, 0.35))).normalized()
        p0 = Vector((0.9, 0, 0.6)) + d * (0.4 + i * 0.12)
        tube('weapon', [p0, p0 + d * 0.25], 0.03, 0.004, ring=5)
    for i in range(9):                                                              # bracket shelves on the stump
        a = R.uniform(1.0, 5.3); z = R.uniform(0.3, 0.9)
        rot = Matrix.Rotation(a, 3, 'Z') @ Matrix.Rotation(-0.15, 3, 'Y')
        ellip('cap', (0.78 * math.cos(a), 0.78 * math.sin(a), z), (0.28, 0.3, 0.05), rot=rot, wave=0.1, curl=0.04, seed=50 + i)
    flat_roots(0, 14, 0.55, 1.9, 0.2, 0.17, seed=5)

def G():
    """Fast attacker: a puffball that rolls like a tumbleweed inside a cage of dried roots, bursts on contact."""
    ellip('weapon', (0, 0, 0.62), (0.5, 0.5, 0.48), bumpy=0.04, seed=6)
    for i in range(16):                                                             # dried root cage around it
        a = 2 * math.pi * i / 16
        axis = Vector((math.cos(a), math.sin(a), 0))
        ring = []
        for k in range(14):
            th = math.pi * 2 * k / 13
            v = Matrix.Rotation(th, 3, axis.cross(Vector((0, 0, 1))).normalized() if i % 2 else Vector((math.cos(a), math.sin(a), 0))) @ Vector((0, 0, 0.66))
            ring.append(Vector((0, 0, 0.62)) + v * (1 + 0.08 * math.sin(k * 3 + i)))
        tube('root', ring, 0.025, 0.02, ring=5)
    for i in range(10):                                                             # dust kicked up behind
        ellip('spore', (-0.6 - i * 0.12, R.uniform(-.3, .3), 0.1 + R.random() * 0.2), (0.08 + i * 0.012,) * 3, seed=i)

def H():
    """Air: a drifting spore sac like a jellyfish, bell of fungus, trailing threads; bomber drops spore clouds."""
    ellip('cap', (0, 0, 2.0), (0.7, 0.7, 0.5), curl=0.25, wave=0.1, seed=7)
    ellip('weapon', (0, 0, 1.85), (0.5, 0.5, 0.35), bumpy=0.03, seed=8)
    for i in range(10):
        a = 2 * math.pi * i / 10
        p0 = Vector((0.55 * math.cos(a), 0.55 * math.sin(a), 1.75))
        pts = [p0 + Vector((0.1 * math.sin(k * 0.8 + i), 0.08 * math.cos(k + i), -k * 0.13)) for k in range(10)]
        tube('root', pts, 0.03, 0.006, ring=5)
    for i in range(8):                                                              # bracket frills round the rim
        a = 2 * math.pi * i / 8 + 0.3
        rot = Matrix.Rotation(a, 3, 'Z') @ Matrix.Rotation(0.4, 3, 'Y')
        ellip('cap', (0.65 * math.cos(a), 0.65 * math.sin(a), 1.8), (0.2, 0.25, 0.04), rot=rot, wave=0.1, seed=60 + i)
    for i in range(10):                                                             # spore cloud falling below
        ellip('spore', (R.uniform(-.3, .3), R.uniform(-.3, .3), 0.6 - i * 0.05), (0.18 + i * 0.03,) * 3, seed=i)

if __name__ == '__main__':
    a = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
    setup()
    MATS['cap'] = clay('cap', (0.62, 0.5, 0.36))
    MATS['root'] = clay('root', (0.2, 0.13, 0.08), 0.85)
    MATS['weapon'] = clay('weapon', (0.85, 0.45, 0.12), 0.5)
    MATS['spore'] = clay('spore', (1.0, 0.8, 0.4), 1.0)
    globals()[a[0]]()
    finish()
    bpy.context.scene.render.filepath = a[1]
    bpy.ops.render.render(write_still=True)
