# ---------------------------------------------------------------- "terrifying" variant (~2,500 tris): refine, don't rebuild
# Big silhouette features (blades, scythes, serrated wing edges, caged heart, eye clusters), not lots of sticks.


def blade(name, base, d, length, width, thick, m, thin=Vector((0, 1, 0)), verts=4, tip=0.0, sink=0.04):
    """Tapered blade along d: wide across, thin along `thin` (world), pointed at the end."""
    z = d.normalized()
    x = thin.cross(z)
    if x.length < 1e-4:
        x = Vector((1, 0, 0)).cross(z)
    x.normalize()
    y = z.cross(x)
    ob = cyl(name, 1.0, length, Vector(), m, verts=verts, axis='Z', r2=tip)
    R = Matrix((x, y, z)).transposed().to_4x4()
    ob.matrix_world = Matrix.Translation(base - z * sink + z * length / 2) @ R @ Matrix.Diagonal((width, thick, 1, 1))
    return ob


def scythe(name, base, d1, d2, length, width, thick, m, thin=Vector((0, 1, 0))):
    """Curved claw/scythe from two overlapping blade segments (no gap at the bend)."""
    l1 = length * 0.6
    a = blade(name, base, d1, l1, width, thick, m, thin, tip=0.6)
    j = base + d1.normalized() * (l1 - 0.04 - 0.04)
    b = blade(name, j, d2, length * 0.55, width * 0.62, thick, m, thin, tip=0.0, sink=0.0)
    return a, b


def unit_bvh(filter_=None):
    return bvh_of([o for o in bpy.data.objects if o.type == 'MESH' and (filter_ is None or filter_(o))])


def down(bvh, x, y, z0=5.0):
    hit, n, _, _ = bvh.ray_cast(Vector((x, y, z0)), Vector((0, 0, -1)), 20.0)
    return hit, n


def edge_at(bvh, x, side, ymax=3.0):
    y = ymax
    while y > 0:
        hit, n = down(bvh, x, side * y)
        if hit is not None and hit.z > 0.5:
            return hit
        y -= 0.02
    return None


def eye_mat():
    return bpy.data.materials.get('eye') or mat('eye', (0.05, 0.0, 0.05), 0.0, 0.2, (1.0, 0.25, 0.75), 28.0)


def eye(p, r=0.035):
    return sphere('eye', r, p, eye_mat(), sub=1)


def rib_arc(name, x, w, z0, h, m, r=0.03, lean=0.0):
    crv = bpy.data.curves.new(name, 'CURVE'); crv.dimensions = '3D'; crv.bevel_depth = r; crv.bevel_resolution = 0
    sp = crv.splines.new('POLY'); n = 7; sp.points.add(n - 1)
    for i in range(n):
        t = i / (n - 1); a = math.pi * t
        sp.points[i].co = (x + lean * math.sin(a), -w * math.cos(a), z0 + h * math.sin(a), 1)
    ob = bpy.data.objects.new(name, crv); bpy.context.collection.objects.link(ob); crv.materials.append(m)
    return ob


def prongs_info():
    out = []
    for o in [o for o in bpy.data.objects if o.name.startswith('prong') and o.type == 'MESH'
              and not o.name.startswith(('prongtip', 'prongcollar', 'prongyoke', 'prongcheek'))]:
        ys = [(o.matrix_world @ Vector(c)).y for c in o.bound_box]
        out.append((o, sum(ys) / len(ys)))
    return out


def terrify(M, unit, rng):
    chit, plate = M['hull'], M['plate']
    hb = unit_bvh(lambda o: not o.name.startswith('prong'))
    Y, Z = Vector((0, 1, 0)), Vector((0, 0, 1))
    if unit == 'wraith':
        # hunting crest: three swept dorsal blades, the middle one tallest
        for x, L in ((-0.75, 0.38), (-0.4, 0.55), (-0.05, 0.42)):
            hit, _ = down(hb, x, 0.0)
            if hit is not None:
                blade('crest', hit, Vector((-0.75, 0, 1)), L, 0.13, 0.025, plate, Y)
        for s in (-1, 1):
            # mantis scythes folded along the flanks, points forward
            scythe('scythe', Vector((-0.35, s * 0.42, 0.9)), Vector((0.5, s * 0.7, 0.35)), Vector((1, s * 0.05, -0.35)),
                   1.0, 0.11, 0.03, plate, Z)
            # rear hooks
            scythe('tailhook', Vector((-1.1, s * 0.2, 1.0)), Vector((-1, s * 0.35, 0.15)), Vector((-0.3, s * 0.15, -1)), 0.7, 0.1, 0.03, plate, Z)
        for o, yc in prongs_info():
            s = 1 if yc > 0 else -1
            pb = bvh_of([o])
            for x in (1.15, 1.5):
                hit, _ = down(pb, x, yc)
                if hit is not None:
                    blade('prongbarb', hit, Vector((-0.7, s * 0.4, 0.6)), 0.2, 0.06, 0.02, plate, Vector((0, -s, 0.6)))
        for s in (-1, 1):
            for x, y in ((1.12, 0.1), (1.04, 0.19)):
                eye(Vector((x, s * y, 1.07)), 0.03)
    elif unit == 'manta':
        # serrated wing edges: flat triangular teeth in the wing plane, raking back
        for s in (-1, 1):
            for x in [-1.9, -1.6, -1.3, -1.0, -0.7, -0.4, -0.1, 0.2]:
                e = edge_at(hb, x, s)
                if e is not None:
                    blade('tooth', e, Vector((-0.8, s * 0.6, -0.12)), 0.34, 0.1, 0.02, M['prong'], Z, verts=3, sink=0.06)
            for x in (-0.7, -0.1):
                e = edge_at(hb, x, s)
                if e is not None:
                    scythe('claw', Vector((x, e.y * 0.5, e.z - 0.04)), Vector((0.3, s * 0.15, -1)), Vector((1, 0, 0.25)),
                           0.55, 0.08, 0.03, plate, Y)
        spine = unit_bvh(lambda o: o.name.startswith('spine'))
        for x, L in ((-0.7, 0.3), (-0.35, 0.42), (0.0, 0.34)):
            hit, _ = down(spine, x, 0.0)
            if hit is not None:
                blade('crest', hit, Vector((-0.7, 0, 1)), L, 0.12, 0.025, plate, Y)
        scythe('stinger', Vector((-2.2, 0, 0.95)), Vector((-1, 0, 0.45)), Vector((0.5, 0, 1)), 0.9, 0.12, 0.04, plate, Y)
        for s in (-1, 1):
            for x, y in ((0.6, 0.12), (0.55, 0.24)):
                eye(Vector((x, s * y, 1.0)), 0.03)
    elif unit == 'spire':
        for k in range(9):
            a = 2 * math.pi * k / 9 + 0.2
            c, sn = math.cos(a), math.sin(a)
            base = Vector((0.4 * c, 0.4 * sn, 0.8))
            blade('thorn', base, Vector((c * 0.7, sn * 0.7, 1.0 + 0.3 * (k % 2))), 0.5 + 0.2 * (k % 3), 0.11, 0.05, plate,
                  Vector((-sn, c, 0)), verts=4)
        for k in range(4):
            a = 2 * math.pi * k / 4 + math.pi / 4
            c, sn = math.cos(a), math.sin(a)
            scythe('talon', Vector((0.34 * c, 0.34 * sn, 0.68)), Vector((c, sn, -0.6)), Vector((-c * 0.5, -sn * 0.5, -1)),
                   0.6, 0.09, 0.035, chit, Vector((-sn, c, 0)))
        cb = unit_bvh(lambda o: o.name.startswith('crystal'))
        for z, a in ((1.3, 0.6), (1.75, 2.4), (2.15, 4.0), (1.55, 5.3)):
            d = Vector((math.cos(a), math.sin(a), 0))
            hit, n, _, _ = cb.ray_cast(Vector((0.17, 0, z)) + d * 3, -d, 6)
            if hit is not None:
                blade('shardspike', hit, n + Vector((0, 0, 0.9)), 0.4, 0.08, 0.04, plate, Vector((-d.y, d.x, 0)))
        for y in (-0.1, 0.0, 0.1):
            eye(Vector((0.44, y, 0.77)), 0.028)
    elif unit == 'talon':
        for k, x in enumerate([-0.55, -0.4, -0.25, -0.1, 0.05]):
            rib_arc('ribcage', x, 0.34 - 0.02 * abs(k - 2), 1.15, 0.5 - 0.04 * abs(k - 2), plate, lean=-0.08)
        for s in (-1, 1):
            for x, L in ((-0.7, 0.4), (-0.35, 0.55), (0.0, 0.42)):
                hit, _ = down(hb, x, s * 0.85)
                if hit is not None:
                    blade('podblade', hit, Vector((-0.6, s * 0.45, 1)), L, 0.13, 0.03, plate, Vector((0, 1, 0)))
        for o, yc in prongs_info():
            s = 1 if yc > 0 else -1
            pb = bvh_of([o])
            for x in (1.3, 1.75):
                hit, _ = down(pb, x, yc)
                if hit is not None:
                    blade('prongbarb', hit, Vector((-0.6, s * 0.5, 0.6)), 0.24, 0.07, 0.025, plate, Vector((0, -s, 0.6)))
            scythe('prongfang', Vector((1.95, yc, 0.95)), Vector((0.6, -s * 0.5, -0.3)), Vector((0.15, -s * 1, 0.05)),
                   0.55, 0.09, 0.03, plate, Z)
        for y, z in ((-0.16, 1.15), (0.16, 1.15), (-0.08, 1.24), (0.08, 1.24), (-0.22, 1.05), (0.22, 1.05)):
            eye(Vector((0.42, y, z)), 0.032)
