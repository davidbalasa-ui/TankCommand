# Xylos roster, Fun edition (~2,500 tris). Dark angular low-poly hulls, massive glowing purple veins.
# exec'd from arc_more2.py; unit names start with x_ so arc.py switches materials/stage to Xylos.


def block(name, size, loc, m, parent=None, taper_top=(1, 1), wedge=0.0, bevel=0.05, rot=(0, 0, 0)):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= size[0]
        v.co.y *= size[1]
        v.co.z *= size[2]
        if v.co.z > 0:
            v.co.x *= taper_top[0]
            v.co.y *= taper_top[1]
            if v.co.x > 0:
                v.co.x -= wedge
    if bevel:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=1, affect='EDGES')
    ob = new_ob(name, bm, m, parent, loc, rot)
    for p in ob.data.polygons:
        p.use_smooth = False
    return ob


def flat(ob):
    for p in ob.data.polygons:
        p.use_smooth = False
    return ob


def vein_tree(name, parent, start, heading, length, z_fn, rng, r=0.055, steps=6, branch=0.45, depth=0, nseg=3, out=None, bounds=None):
    """Thick glowing veins crawling over a surface: z_fn(x, y) gives the surface height. Returns Energy list."""
    out = [] if out is None else out
    pts = []
    x, y = start
    a = heading
    seg = length / steps
    for i in range(steps + 1):
        pts.append((x, y, z_fn(x, y)))
        a += rng.uniform(-0.35, 0.35)
        x += math.cos(a) * seg
        y += math.sin(a) * seg
        if bounds:
            x = max(bounds[0], min(bounds[1], x))
            y = max(bounds[2], min(bounds[3], y))
        if depth < 2 and i in (1, 2, 3, 4, 5) and rng.random() < (0.75 if depth == 0 else 0.4):
            side = rng.choice((-1, 1))
            vein_tree(name, parent, (x, y), a + side * rng.uniform(0.5, 1.1), length * (0.5 if depth == 0 else 0.35), z_fn, rng, r * 0.62, 4 if depth == 0 else 2, 0, depth + 1, 2, out, bounds)
    out.append(Energy(name, pts, r, parent, nseg=nseg, base=1.3))
    return out


def xpulse(E_list, t, ch, speed=2.2, base=1.3, gain=9):
    w = (t * speed) % 1.0
    for E in E_list:
        E.set(lambda s: base + ch * (1.5 + gain * pulse(s, w, 0.2)))


def emitter_prong(name, parent, p0, p1, r):
    """Emitter spike instead of a barrel: tapers to a point, glowing seam along it (no ball at the end)."""
    tube(name, [p0, (Vector(p0) + Vector(p1)) / 2, p1], [r, r * 0.7, 0.0], M['bronze'], parent, sides=5)
    return Energy(name + 'E', [Vector(p0) + Vector((0, 0, r * 0.8)), Vector(p0).lerp(Vector(p1), 0.85) + Vector((0, 0, r * 0.25))], r * 0.35, parent, nseg=4, base=2.0)


def xthr(root, spots, z):
    """Xylos hover pads: flat dark plates with a glowing purple slit; reuse lightning emitters for the hover crackle."""
    out = []
    for x, y in spots:
        block('pad', (0.45, 0.32, 0.08), (x, y, z), M['bronze'], root, bevel=0.02)
        block('padg', (0.35, 0.06, 0.03), (x, y, z - 0.05), M['gold'], root, bevel=0)
        out.append((x, y, z - 0.08))
    return out


class GlowSet:
    def __init__(self):
        self.parts = []

    def set(self, fn):
        for m, s in self.parts:
            set_emit(m, fn(s))


def shard_row(root, x0, x1, n, y_fn, z_fn, rng, side, m=None, glow_every=3, size=(0.5, 0.1, 0.035), sweep=30, lift=0.25):
    """A row of overlapping, back-swept angular plates (the layered, bristling Xylos armour).
    Every few plates gets a glowing edge strip. Returns the glow materials."""
    glows = GlowSet()
    for i in range(n):
        u = i / max(1, n - 1)
        x = x0 + (x1 - x0) * u
        L = size[0] * (0.75 + 0.5 * rng.random())
        y = y_fn(x)
        z = z_fn(x, y)
        ang = math.radians(sweep + rng.uniform(-8, 8))
        rot = (side * (lift + rng.uniform(-0.08, 0.12)), rng.uniform(-0.1, 0.05), side * (math.pi - ang) + (math.pi if side < 0 else 0) - (math.pi if side < 0 else 0))
        b = block('shard', (L, size[1], size[2]), (x, y, z), m or M['bronze'], root, taper_top=(0.6, 1.0), wedge=L * 0.25, bevel=0.008, rot=(rot[0], rot[1], side * (math.pi - ang)))
        if glow_every and i % glow_every == 0:
            gm = mat(f'shg{i}', (0.35, 0.02, 0.8), 0.0, 0.3, GOLD, 1.3)
            block('shardg', (L * 0.8, 0.018, 0.012), (0, size[1] * 0.45, size[2] * 0.4), gm, b, bevel=0)
            glows.parts.append((gm, u))
    return glows


# ------------------------------------------------------------ Wraith (raider)
def build_x_wraith():
    root = empty('root')
    rng = random.Random(21)
    block('hull', (3.4, 1.1, 0.35), (0, 0, 0), M['silver'], root, taper_top=(0.85, 0.7), wedge=0.6)
    block('keel', (2.8, 0.7, 0.25), (-0.1, 0, -0.22), M['bronze'], root, taper_top=(1.1, 1.3))
    block('nose', (1.0, 0.5, 0.2), (1.75, 0, -0.02), M['silver'], root, taper_top=(0.4, 0.5), wedge=0.3)
    # swept back blades (spiky silhouette)
    for s in (-1, 1):
        for k, (x, L, ang) in enumerate([(-0.9, 1.2, 35), (-0.2, 0.9, 25), (0.5, 0.6, 18)]):
            b = block('blade', (L, 0.12, 0.05), (x - L * 0.3, s * (0.55 + L * 0.35), 0.12 + 0.05 * k), M['bronze'], root, bevel=0.01, rot=(s * 0.25, 0, s * math.radians(180 - ang) + math.pi))
        block('fin', (0.9, 0.06, 0.5), (-1.3, s * 0.3, 0.35), M['silver'], root, taper_top=(0.3, 1), wedge=0.0, bevel=0.01, rot=(s * 0.35, 0, 0))
    H['veins'] = []
    for s in (-1, 1):
        vein_tree('wv', root, (-1.4, s * 0.15), s * 0.15, 3.0, lambda x, y: 0.19 + 0.0 * x, rng, r=0.06, out=H['veins'], bounds=(-1.5, 1.2, -0.42, 0.42))
        for k, (L, w, z, x) in enumerate([(2.2, 0.38, 0.12, -0.3), (1.5, 0.3, 0.24, -0.5)]):
            block('cheek', (L, w, 0.09), (x, s * (0.62 - 0.08 * k), z), M['bronze'], root, taper_top=(0.85, 0.7), wedge=0.35, bevel=0.02, rot=(s * 0.3, 0, s * 0.06))
        cg = GlowSet()
        gm = mat(f'chg{s}', (0.35, 0.02, 0.8), 0.0, 0.3, GOLD, 1.3)
        block('cheekg', (1.9, 0.025, 0.04), (-0.35, s * 0.82, 0.16), gm, root, bevel=0, rot=(s * 0.3, 0, s * 0.06))
        cg.parts.append((gm, 0.5))
        H['veins'].append(cg)
    H['core'] = sphere('core', 0.2, (0.05, 0, 0.32), M['core'], root, sub=1, scale=(1.3, 1, 0.8))
    piv = empty('TurretPivot', root, (0.9, 0, 0.18))
    H['piv'] = piv
    H['prongs'] = [emitter_prong('pr', piv, (0, s * 0.22, 0), (1.5, s * 0.16, 0.0), 0.08) for s in (-1, 1)]
    H['mz'] = [empty(f'mz{s}', piv, (1.55, s * 0.16, 0)) for s in (-1, 1)]
    H['thr'] = xthr(root, [(-0.9, 0.35), (-0.9, -0.35), (0.7, 0.3), (0.7, -0.3)], -0.38)
    return root


def scen_x_wraith(n):
    T = Vector((8.5, 3.0, 0))
    path = lambda t: (-4.0 + 2.6 * t, -1.5 + 2.4 * math.sin(0.6 * t), 0)
    sim = Sim(path, lambda t: T if t > 0.5 else Vector(path(t + 1)), 4.0, 2.2, n)
    shots = [2.3, 2.45, 4.3, 4.45]

    def sched(C, fs):
        for j, s in enumerate(shots):
            fs(int(s * FPS))
            m = world(H['mz'][j % 2], (0, 0, 0))
            tg = T + Vector((0, 0, 0.5))
            C['projectiles'].append((s, 'bolt', m, tg, (tg - m).length / 22))
    return dict(T=T, path=path, sim=sim, shots=shots, sched=sched)


def upd_x_wraith(C, t, fi, tgt, rr):
    ch = charge_env(t, C['shots'], 0.8, 0.25)
    xpulse(H['veins'], t, ch)
    for E in H['prongs']:
        E.set(lambda s: 2 + ch * 16 * pulse(s, (t * 3) % 1.0, 0.3) + 4 * ch)
    H['core'].scale = (1 + 0.25 * ch,) * 3
    set_emit(M['core'], 5 + 20 * ch)
    for j, s in enumerate(C['shots']):
        if 0 <= t - s < 0.07:
            m = world(H['mz'][j % 2], (0, 0, 0))
            muzzle_fx(C, m, (m - world(H['piv'], (0, 0, 0))).normalized(), rr)
    H['piv'].location.x = 0.9 - 0.15 * kick(t, C['shots'], 0.12)


# ------------------------------------------------------------ Manta (gunship)
def build_x_manta():
    root = empty('root')
    rng = random.Random(33)
    # the big wedge body: a low triangular prism plate
    bm = bmesh.new()
    pts = [(1.6, 0, 0), (-1.4, 1.5, 0), (-1.4, -1.5, 0)]
    top = [bm.verts.new((x, y, 0.45 if i == 0 else 0.25)) for i, (x, y, z) in enumerate(pts)]
    bot = [bm.verts.new((x, y, -0.15)) for x, y, z in pts]
    ridge = bm.verts.new((-0.6, 0, 0.75))
    for i in range(3):
        bm.faces.new((top[i], top[(i + 1) % 3], ridge))
        bm.faces.new((bot[i], bot[(i + 1) % 3], top[(i + 1) % 3], top[i]))
    bm.faces.new(list(reversed(bot)))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    flat(new_ob('body', bm, M['silver'], root))
    block('belly', (2.2, 1.4, 0.25), (-0.3, 0, -0.25), M['bronze'], root, taper_top=(1.1, 1.2))
    # branching veins over both slopes of the wedge
    def zf(x, y):
        # height on the wedge faces
        return 0.28 + 0.45 * max(0.0, 1 - abs(y) / 1.4) * (0.6 if x > -0.6 else 1.0) + 0.03

    H['veins'] = []
    for s in (-1, 1):
        vein_tree('mv', root, (-0.6, s * 0.05), s * 1.9 + math.pi * (0 if s > 0 else 0), 1.6, zf, rng, r=0.06, out=H['veins'], bounds=(-1.3, 1.3, -1.3, 1.3))
        vein_tree('mv', root, (-0.4, 0.0), s * 0.7 + math.pi * 0.85 * s, 1.5, zf, rng, r=0.05, out=H['veins'], bounds=(-1.3, 1.3, -1.3, 1.3))
        vein_tree('mv', root, (-0.6, 0), 0.05 * s, 2.0, zf, rng, r=0.05, out=H['veins'], bounds=(-1.3, 1.4, -1.3, 1.3))
        H['veins'].append(shard_row(root, -1.3, 0.9, 6, lambda x, s=s: s * (1.5 - (x + 1.4) / 3.0 * 1.5 + 0.1), lambda x, y: 0.2, rng, s, size=(0.55, 0.12, 0.035), sweep=50, lift=0.2))
    H['core'] = sphere('core', 0.18, (-0.6, 0, 0.8), M['core'], root, sub=1)
    # front emitter sail: a raised translucent-glowing triangle the twin beams leave from
    sm = mat('sailm', (0.5, 0.2, 0.9), 0.0, 0.3, (0.45, 0.15, 1.0), 0.8)
    blade('sail', [(0.35, 0.45), (1.5, 0.3), (0.5, 1.2)], 0.05, sm, root, rot=(math.pi / 2, 0, 0))
    H['sail'] = sm
    # sawtooth trailing fins (zigzag ribbons)
    # three overlapping violet vanes per side, rooted at the shoulder and fanning back past the tail
    H['saw'] = []
    for s in (-1, 1):
        g = GlowSet()
        for i in range(3):
            L = 2.1 - 0.3 * i
            gm = mat(f'vane{s}{i}', (0.35, 0.02, 0.8), 0.0, 0.3, GOLD, 2.0)
            vane = [(0.0, 0.0), (-L * 0.55, 0.32), (-L, 0.22), (-L * 0.8, 0.05), (-L * 0.3, -0.05)]
            vb = blade('vane', [(x, s * y) for x, y in vane], 0.04, M['bronze'], root, loc=(-0.6 - 0.12 * i, s * (0.85 + 0.3 * i), 0.34 - 0.06 * i), rot=(0, 0, s * (0.35 + 0.12 * i)))
            tube('vaneg', [(-0.1, s * 0.05, 0.035), (-L * 0.55, s * 0.29, 0.035), (-L * 0.95, s * 0.21, 0.035)], 0.03, gm, vb, sides=3)
            g.parts.append((gm, i / 2))
        H['saw'].append(g)
    piv = empty('TurretPivot', root, (1.1, 0, 0.05))
    H['piv'] = piv
    H['prongs'] = [emitter_prong('pr', piv, (0, s * 0.3, 0), (0.9, s * 0.25, 0.0), 0.08) for s in (-1, 1)]
    H['mz'] = [empty(f'mz{s}', piv, (0.92, s * 0.25, 0)) for s in (-1, 1)]
    H['thr'] = xthr(root, [(-0.9, 0.7), (-0.9, -0.7), (0.4, 0.0)], -0.42)
    return root


def scen_x_manta(n):
    T = Vector((8.0, 2.8, 0))
    path = lambda t: (-3.5 + 1.8 * t, -1.6 + 1.6 * math.sin(0.55 * t), 0)
    sim = Sim(path, lambda t: T if t > 0.5 else Vector(path(t + 1)), 2.5, 1.5, n)
    return dict(T=T, path=path, sim=sim, shots=[2.6])


def upd_x_manta(C, t, fi, tgt, rr):
    s0 = C['shots'][0]
    ch = smooth(t, s0 - 1.0, s0) * (1 - smooth(t, s0 + 1.4, s0 + 1.7))
    beam = smooth(t, s0, s0 + 0.1) * (1 - smooth(t, s0 + 1.3, s0 + 1.5))
    xpulse(H['veins'], t, ch)
    for E in H['saw']:
        E.set(lambda s: 2 + ch * 10 * pulse(s, 1 - (t * 2.5) % 1.0, 0.3))
    for E in H['prongs']:
        E.set(lambda s: 2 + 14 * ch)
    set_emit(M['core'], 5 + 20 * ch)
    set_emit(H['sail'], 0.8 + 5 * ch + 10 * beam + 2 * beam * math.sin(t * 40))
    if beam > 0.02:
        sweep = (t - s0) / 1.4
        for j, mz in enumerate(H['mz']):
            m = world(mz, (0, 0, 0))
            off = Vector((0.9 * math.cos(sweep * 4 + j), 0.9 * math.sin(sweep * 4 + j), 0)) * (1 - sweep)
            g = Vector(C['T']) + off + Vector((0, 0, 0.45))
            C['fxw'].add_tube([m, g], 0.03 * beam)
            C['fx'].add_tube([m, g], 0.08 * beam)
            C['fx'].add_tube(jag(m, g, 10, 0.12, random.Random(fi * 3 + j)), 0.015)
            C['fxw'].add_sphere(g, 0.2 + 0.1 * rr.random())
            C['fx'].add_ring((g.x, g.y, 0.06), 0.5 + 0.2 * rr.random(), 0.03)
        C['hitl'].location = Vector(C['T']) + Vector((0, 0, 0.8))
        C['hitl'].data.energy = 900 * beam
        C['flash'].location = world(H['piv'], (0.9, 0, 0))
        C['flash'].data.energy = 300 * beam
        set_emit(M['evein'], 2.5 + 25 * beam)


# ------------------------------------------------------------ Spire (artillery)
def build_x_spire():
    root = empty('root')
    rng = random.Random(44)
    block('base', (1.6, 1.6, 0.3), (0, 0, 0), M['bronze'], root, taper_top=(0.75, 0.75))
    for k in range(4):
        a = math.pi / 4 + k * math.pi / 2
        tube('leg', [(0.6 * math.cos(a), 0.6 * math.sin(a), -0.05), (1.0 * math.cos(a), 1.0 * math.sin(a), -0.25), (1.05 * math.cos(a), 1.05 * math.sin(a), -0.5)], [0.07, 0.05, 0.0], M['silver'], root, sides=4)
    piv = empty('TurretPivot', root, (0, 0, 0.2))
    H['piv'] = piv
    # the crystal: tall faceted shard; energy rises through segmented glowing facets
    H['crys'] = []
    segs = 6
    for k in range(segs):
        z0 = 0.15 + k * 0.42
        r0 = 0.42 * (1 - k / segs) ** 0.8 + 0.05
        r1 = 0.42 * (1 - (k + 1) / segs) ** 0.8 + 0.0
        gm = mat(f'cr{k}', (0.25, 0.08, 0.4), 0.2, 0.25, (0.6, 0.15, 1.0), 0.6)
        flat(cone('cry', r0, r1 if k < segs - 1 else 0.0, 0.42, (0.0, 0, z0 + 0.21), gm, piv, verts=5))
        H['crys'].append(gm)
    # vein ring / cage spiralling around the crystal
    H['veins'] = []
    for k in range(2):
        pts = [(0.6 * math.cos(a + k * math.pi), 0.6 * math.sin(a + k * math.pi), 0.2 + 0.28 * a) for a in [i * 0.35 for i in range(16)]]
        H['veins'].append(Energy('sp', pts, 0.055, piv, nseg=6, base=2.0))
    H['veins'].append(Energy('rg', ring_pts(0.85, 0.3, 18), 0.06, piv, nseg=6, base=2.0))
    for k in range(5):
        a = 2 * math.pi * k / 5
        flat(cone('shard', 0.12, 0.0, 0.55, (0.55 * math.cos(a), 0.55 * math.sin(a), 0.45), M['silver'], piv, verts=4, rot=(0.35 * math.sin(a), -0.35 * math.cos(a), 0)))
    H['mz'] = empty('mz', piv, (0, 0, 2.7))
    H['thr'] = xthr(root, [(0.5, 0.5), (-0.5, -0.5), (0.5, -0.5), (-0.5, 0.5)], -0.18)
    return root


def scen_x_spire(n):
    T = Vector((10.5, 4.0, 0))
    path = lambda t: (-2.0 + 1.2 * min(t, 1.3), -0.6 + 0.5 * smooth(t, 0, 1.3), 0)
    sim = Sim(path, lambda t: T if t > 0.3 else Vector((3, -0.6, 0)), 1.2, 1.0, n)
    shots = [2.7, 4.5]

    def sched(C, fs):
        for s in shots:
            fs(int(s * FPS))
            m = world(H['mz'], (0, 0, 0))
            C['projectiles'].append((s, 'lob', m, T + Vector((0, 0, 0.4)), 1.4))
    return dict(T=T, path=path, sim=sim, shots=shots, sched=sched)


def upd_x_spire(C, t, fi, tgt, rr):
    ch = charge_env(t, C['shots'], 1.2, 0.2)
    n = len(H['crys'])
    for k, gm in enumerate(H['crys']):
        s = k / (n - 1)
        # energy rises through the whole crystal, a front climbing from base to tip
        front = ch * 1.15
        lit = smooth(front, s - 0.05, s + 0.15)
        set_emit(gm, 0.6 + 14 * lit + 6 * lit * pulse(s, (t * 3) % 1.0, 0.2))
    xpulse(H['veins'], t, ch, speed=1.6)
    for s in C['shots']:
        if 0 <= t - s < 0.1:
            m = world(H['mz'], (0, 0, 0))
            muzzle_fx(C, m, Vector((0, 0, 1)), rr, 1.2)
    C['root'].location.z -= 0.08 * kick(t, C['shots'], 0.25)


# ------------------------------------------------------------ Talon (heavy)
def build_x_talon():
    root = empty('root')
    rng = random.Random(55)
    block('hull', (3.0, 1.7, 0.5), (0, 0, 0), M['silver'], root, taper_top=(0.8, 0.75), wedge=0.3)
    for s in (-1, 1):
        block('pod', (3.2, 0.5, 0.45), (-0.1, s * 1.05, -0.12), M['dark'], root, taper_top=(0.9, 0.8))
        block('podg', (2.6, 0.04, 0.06), (-0.1, s * 1.31, -0.1), M['gold'], root, bevel=0)
        block('armor', (1.4, 0.4, 0.15), (-0.6, s * 0.75, 0.28), M['bronze'], root, taper_top=(0.8, 0.7), rot=(s * 0.25, 0, 0))
    H['veins'] = []
    for s in (-1, 1):
        vein_tree('tv', root, (-1.3, s * 0.3), s * 0.25, 2.4, lambda x, y: 0.27, rng, r=0.065, out=H['veins'], bounds=(-1.3, 1.1, -0.7, 0.7))
        H['veins'].append(shard_row(root, -1.4, 1.0, 7, lambda x, s=s: s * 0.82, lambda x, y: 0.22, rng, s, size=(0.6, 0.14, 0.04), sweep=28, lift=0.45))
        H['veins'].append(shard_row(root, -1.5, 0.6, 5, lambda x, s=s: s * 1.3, lambda x, y: 0.12, rng, s, size=(0.7, 0.12, 0.04), sweep=40, lift=0.7))
    piv = empty('TurretPivot', root, (-0.1, 0, 0.3))
    H['piv'] = piv
    block('tbase', (1.2, 1.0, 0.25), (0, 0, 0.05), M['bronze'], piv, taper_top=(0.8, 0.8))
    # caged core: vertical bars around a big glowing sphere
    H['coreo'] = sphere('core', 0.34, (-0.1, 0, 0.55), M['core'], piv, sub=2)
    # two violet armour jaws clamp the core, leaving a narrow bright slit (they part when it fires)
    H['tjaws'] = []
    for s in (-1, 1):
        jw = empty(f'TJaw{s}', piv, (-0.1, s * 0.06, 0.2))
        jw['side'] = s
        block('tjaw', (0.95, 0.32, 0.85), (0, s * 0.22, 0.38), M['bronze'], jw, taper_top=(0.55, 0.5), bevel=0.04, rot=(s * 0.12, 0, 0))
        gm = mat(f'tjg{s}', (0.35, 0.02, 0.8), 0.0, 0.3, GOLD, 1.3)
        block('tjawg', (0.8, 0.02, 0.05), (0.0, s * 0.06, 0.62), gm, jw, bevel=0)
        H['tjaws'].append((jw, gm))
    for k in range(8):
        a = 2 * math.pi * k / 8
        tube('bar', [(-0.1 + 0.42 * math.cos(a), 0.42 * math.sin(a), 0.2), (-0.1 + 0.46 * math.cos(a), 0.46 * math.sin(a), 0.55), (-0.1 + 0.4 * math.cos(a), 0.4 * math.sin(a), 0.9)], 0.035, M['silver'], piv, sides=4)
    H['lances'] = []
    H['mz'] = []
    for s in (-1, 1):
        tube('lmount', [(0.2, s * 0.45, 0.25), (0.7, s * 0.45, 0.25)], 0.12, M['bronze'], piv, sides=5)
        H['lances'].append(emitter_prong('lance', piv, (0.6, s * 0.45, 0.25), (2.4, s * 0.38, 0.25), 0.1))
        H['mz'].append(empty(f'mz{s}', piv, (2.45, s * 0.38, 0.25)))
    H['thr'] = xthr(root, [(-0.8, 0.0), (0.8, 0.0)], -0.36)
    return root


def scen_x_talon(n):
    T = Vector((7.8, 3.0, 0))
    path = lambda t: (-3.0 + 1.0 * t, -1.4 + 1.0 * smooth(t, 0.3, 3.0), 0)
    sim = Sim(path, lambda t: T if t > 0.4 else Vector(path(t + 1)), 1.5, 0.8, n)
    return dict(T=T, path=path, sim=sim, shots=[2.8])


def upd_x_talon(C, t, fi, tgt, rr):
    s0 = C['shots'][0]
    ch = smooth(t, s0 - 1.3, s0) * (1 - smooth(t, s0 + 0.9, s0 + 1.2))
    fire = smooth(t, s0, s0 + 0.05) * (1 - smooth(t, s0 + 0.8, s0 + 1.0))
    xpulse(H['veins'], t, ch)
    for E in H['lances']:
        E.set(lambda s: 2 + ch * 18 * pulse(s, (t * 2.5) % 1.0, 0.25) + 6 * ch)
    H['coreo'].scale = (1 + 0.2 * ch + 0.08 * math.sin(t * 25) * ch,) * 3
    set_emit(M['core'], 5 + 25 * ch)
    for jw, gm in H['tjaws']:
        jw.rotation_euler.x = jw['side'] * (0.05 + 0.35 * ch + 0.15 * fire)
        set_emit(gm, 1.3 + 10 * ch)
    if ch > 0.3:
        c = world(H['coreo'], (0, 0, 0))
        for k in range(2):
            d = Vector((rr.uniform(-1, 1), rr.uniform(-1, 1), rr.uniform(-0.5, 1))).normalized()
            C['fx'].add_tube(jag(c + d * 0.36, c + d * 0.48, 2, 0.04, rr), 0.012)
    if fire > 0.02:
        g = Vector(C['T']) + Vector((0, 0, 0.5))
        for j, mz in enumerate(H['mz']):
            m = world(mz, (0, 0, 0))
            # slow, readable electric lance: crackling arcs with a steady core
            C['fxw'].add_tube(jag(m, g, 16, 0.12, random.Random(fi // 2 * 7 + j)), 0.025 * fire)
            C['fx'].add_tube(jag(m, g, 12, 0.25, random.Random(fi // 2 * 11 + j)), 0.05 * fire)
            C['fx'].add_tube(jag(m, g, 8, 0.4, random.Random(fi // 3 * 13 + j)), 0.015 * fire)
        C['fxw'].add_sphere(g, 0.35 + 0.15 * rr.random())
        C['fx'].add_ring((g.x, g.y, 0.06), 0.8 + 0.6 * ((t * 3) % 1.0), 0.04 * fire)
        C['hitl'].location = g
        C['hitl'].data.energy = 1400 * fire
        C['flash'].location = world(H['mz'][0], (0, 0, 0))
        C['flash'].data.energy = 400 * fire
        set_emit(M['evein'], 2.5 + 30 * fire)
    H['piv'].location.x = -0.1 - 0.12 * fire


BUILD.update(x_wraith=build_x_wraith, x_manta=build_x_manta, x_spire=build_x_spire, x_talon=build_x_talon)
SCEN.update(x_wraith=scen_x_wraith, x_manta=scen_x_manta, x_spire=scen_x_spire, x_talon=scen_x_talon)
UPD.update(x_wraith=upd_x_wraith, x_manta=upd_x_manta, x_spire=upd_x_spire, x_talon=upd_x_talon)
LABEL.update(
    x_wraith='Wraith · raider · twin plasma bolts',
    x_manta='Manta · gunship · sweeping twin beam',
    x_spire='Spire · artillery · lofted energy strike',
    x_talon='Talon · heavy · electric lance',
)
HOVER.update(x_wraith=0.62, x_manta=0.65, x_spire=0.55, x_talon=0.6)

_x2 = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'xyl_more2.py')
if os.path.exists(_x2):
    exec(open(_x2).read())
