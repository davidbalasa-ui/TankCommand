# Arcadian support batch: Sifter (miner), Ferrier (tug), Weaver (repair), Seer (sensor). exec'd after arc_more.py.
EMBER = (1.0, 0.2, 0.02)
PALE = (1.0, 0.82, 0.55)


def prop_root(name, loc):
    r = bpy.data.objects.new(name, None)
    r.location = loc
    COL.objects.link(r)
    return r


def unregister(root):
    for ob in root.children_recursive:
        if ob in UNIT_OBJS:
            UNIT_OBJS.remove(ob)


def crystal_cluster(loc):
    r = prop_root('ore', loc)
    H['orem'] = mat('ore', (0.9, 0.3, 0.6), 0.1, 0.15, (1.0, 0.25, 0.6), 2.5)
    rng = random.Random(4)
    H['crystals'] = []
    for k in range(7):
        a = rng.uniform(0, 2 * math.pi)
        d = rng.uniform(0, 0.7)
        hgt = rng.uniform(0.6, 1.4)
        c = cone('cr', rng.uniform(0.15, 0.28), 0.0, hgt, (d * math.cos(a), d * math.sin(a), hgt / 2 - 0.05), H['orem'], r, verts=5,
                 rot=(rng.uniform(-0.4, 0.4), rng.uniform(-0.4, 0.4), 0))
        H['crystals'].append(c)
    unregister(r)
    return r


# ------------------------------------------------------------ Sifter (ore miner)
def build_sifter():
    root = empty('root')
    prof = [(-1.5, 0.0), (-1.4, 0.7), (-0.6, 1.05), (0.4, 1.0), (1.1, 0.7), (1.4, 0.0)]
    pf = prof_interp(prof)
    hull_body('hull', prof, root, 1.0, 0.6, m=M['bronze'])
    lathe('skirt', [(-1.4, 0.0), (-1.2, 0.9), (-0.2, 1.15), (0.9, 0.95), (1.35, 0.0)], M['dark'], root, sy=1.0, sz=0.3, loc=(0, 0, -0.1), a0=math.pi, a1=2 * math.pi)
    H['emb'] = mat('ember', (1, 0.4, 0.1), 0.0, 0.3, EMBER, 2.5)
    H['veins'] = [Energy('sv', surf_path(pf, 1.0, 0.6, [(-1.2 + 0.18 * i, s * (0.9 + 0.15 * math.sin(i))) for i in range(13)], 1.02), 0.035, root, nseg=4, color=EMBER, base=2.0) for s in (-1, 1)]
    # hopper on the back with a glowing ore window
    lathe('hop', [(-0.5, 0.0), (-0.45, 0.5), (0.35, 0.55), (0.45, 0.0)], M['silver'], root, sz=0.8, loc=(-0.6, 0, 0.5))
    H['hopm'] = mat('hopg', (1, 0.4, 0.7), 0.0, 0.2, (1.0, 0.25, 0.6), 0.5)
    sphere('hopg', 0.38, (-0.6, 0, 0.78), H['hopm'], root, sub=1, scale=(1.3, 1.0, 0.35))
    # grinder: glowing spinning drum at the nose
    gr = empty('Grinder', root, (1.35, 0, 0.15))
    H['grind'] = gr
    lathe('drum', [(-0.25, 0.0), (-0.25, 0.32), (0.25, 0.32), (0.25, 0.0)], M['dark'], gr, seg=10, rot=(0, 0, math.pi / 2))
    for k in range(6):
        a = 2 * math.pi * k / 6
        tube('tooth', [(0.33 * math.cos(a) * 0, -0.25, 0), (0, 0.25, 0)], 0.035, H['emb'], gr, sides=3).location = (0.33 * math.cos(a), 0, 0.33 * math.sin(a))
    # stag-beetle jaws
    H['jaws'] = []
    for s in (-1, 1):
        j = empty(f'Jaw{s}', root, (1.1, s * 0.55, 0.15))
        j['side'] = s
        blade('jaw', [(x, s * y) for x, y in crescent_outline(1.55, 0.5, math.radians(-90), math.radians(5), n=9)], 0.12, M['silver'], j, loc=(0, s * 1.4, 0), rot=(0, 0, 0))
        tube('jg', [(1.45 * math.cos(math.radians(a)), s * (1.4 + 1.45 * math.sin(math.radians(a))), 0.07) for a in range(-90, 6, 12)], 0.028, H['emb'], j, sides=3)
        for k in range(3):
            cone('jtooth', 0.07, 0.0, 0.3, (0.5 + 0.38 * k, s * (0.42 - 0.1 * k), 0.0), M['bronze'], j, verts=4, rot=(s * math.pi / 2, 0, 0))
        H['jaws'].append(j)
    blade('scooplip', [(x, y) for x, y in crescent_outline(1.0, 0.28, math.radians(-70), math.radians(70), n=8)], 0.08, M['bronze'], root, loc=(1.15, 0, -0.12))
    H['thr'] = [lightning_thruster(root, x, y, -0.3, 0.2) for x, y in [(-0.9, 0.55), (-0.9, -0.55), (0.6, 0.5), (0.6, -0.5)]]
    return root


def scen_sifter(n):
    T = Vector((4.2, 1.2, 0))
    path = lambda t: (-3.5 + 2.4 * min(t, 2.6) - 0.4 * smooth(t, 4.6, 5.5), -1.0 + 2.2 * smooth(t, 0.0, 2.6), 0)
    sim = Sim(path, lambda t: T, 2.0, 1.4, n)
    return dict(T=T, path=path, sim=sim, shots=[], prop=lambda: crystal_cluster((T.x, T.y, 0)))


def upd_sifter(C, t, fi, tgt, rr):
    mine = smooth(t, 2.4, 2.8) * (1 - smooth(t, 4.5, 4.8))
    chomp = mine * (0.5 + 0.5 * math.sin(t * 9))
    for j in H['jaws']:
        j.rotation_euler.z = j['side'] * (0.45 * (1 - chomp) - 0.1)
    H['grind'].rotation_euler.y = t * (3 + 25 * mine)
    set_emit(H['emb'], 2.5 + 10 * mine)
    for E in H['veins']:
        E.set(lambda s: 2 + 8 * mine * pulse(s, 1 - (t * 1.5) % 1.0, 0.25))
    fill = smooth(t, 2.6, 4.6)
    set_emit(H['hopm'], 0.5 + 8 * fill)
    # crystals shrink as they're eaten
    for k, c in enumerate(H['crystals']):
        sc = 1 - 0.6 * smooth(t, 2.7 + 0.25 * k, 3.2 + 0.25 * k)
        c.scale = (sc,) * 3
    set_emit(H['orem'], 2.5 + 3 * chomp)
    if mine > 0.3:
        g = world(H['grind'], (0, 0, 0))
        hop = world(C['root'], (-0.6, 0, 0.9))
        for k in range(4):
            u = ((t * 2.5) + k * 0.25) % 1.0
            p = g.lerp(hop, u) + Vector((0, 0, 0.9 * math.sin(math.pi * u)))
            C['fxw'].add_sphere(p, 0.07)
        for k in range(3):
            d = Vector((rr.uniform(0, 1), rr.uniform(-1, 1), rr.uniform(0, 1))).normalized()
            C['fx'].add_tube([g + d * 0.3, g + d * 0.8], 0.02)


# ------------------------------------------------------------ Ferrier (cargo tug)
def build_ferrier():
    root = empty('root')
    prof = [(-1.9, 0.0), (-1.8, 0.55), (-1.0, 0.75), (0.8, 0.75), (1.6, 0.55), (1.95, 0.0)]
    pf = prof_interp(prof)
    hull_body('hull', prof, root, 1.0, 0.45, m=M['bronze'])
    lathe('deck', [(-1.6, 0.0), (-1.55, 0.55), (1.4, 0.55), (1.5, 0.0)], M['silver'], root, sz=0.25, loc=(0, 0, 0.22))
    H['emb'] = mat('ember', (1, 0.4, 0.1), 0.0, 0.3, EMBER, 2.5)
    H['rails'] = []
    for s in (-1, 1):
        pts = [(x, s * (1.3 + 0.3 * math.sin(math.pi * (x + 1.8) / 3.6)), 0.4) for x in [-1.8 + 0.3 * i for i in range(13)]]
        for xs_ in (-1.2, 0.0, 1.2):
            tube('strut', [(xs_, s * 0.5, 0.2), (xs_, s * (1.3 + 0.3 * math.sin(math.pi * (xs_ + 1.8) / 3.6)), 0.4)], 0.05, M['bronze'], root, sides=4)
        tube('rail', pts, 0.07, M['silver'], root, sides=5)
        H['rails'].append(Energy('rl', [(x, y, z + 0.07) for x, y, z in pts], 0.03, root, nseg=6, color=EMBER, base=2.0))
        for x in (-1.2, 0.0, 1.2):
            tube('strut', [(x, s * 0.55, 0.2), (x, s * (0.95 + 0.25 * math.sin(math.pi * (x + 1.8) / 3.6)), 0.35)], 0.04, M['bronze'], root, sides=4)
    H['claws'] = []
    for s in (-1, 1):
        c = empty(f'Claw{s}', root, (0.0, s * 0.5, 0.35))
        c['side'] = s
        blade('claw', [(x, y) for x, y in crescent_outline(1.0, 0.18, math.radians(20), math.radians(110), n=7)], 0.08, M['silver'], c, rot=(math.pi / 2, 0, math.pi / 2 if s > 0 else -math.pi / 2))
        H['claws'].append(c)
    H['emit'] = []
    for x in (-0.8, 0.8):
        gm = mat(f'lift{x}', (1, 0.4, 0.1), 0.0, 0.3, EMBER, 2.0)
        sphere('lift', 0.12, (x, 0, 0.42), gm, root, sub=1)
        H['emit'].append((gm, x))
    H['thr'] = [lightning_thruster(root, x, y, -0.25, 0.18) for x, y in [(-1.3, 0.4), (-1.3, -0.4), (1.2, 0.4), (1.2, -0.4)]]
    return root


def cargo_prop(loc):
    r = prop_root('cargo', loc)
    H['crate'] = r
    lathe('pod', [(-0.7, 0.0), (-0.65, 0.4), (0.65, 0.4), (0.7, 0.0)], M['silver'], r, seg=8, sz=0.9, loc=(0, 0, 0.4))
    H['cargom'] = mat('cargog', (1, 0.3, 0.6), 0.0, 0.2, (1.0, 0.25, 0.6), 2.0)
    for k in (-0.35, 0.0, 0.35):
        tube('band', ring_pts(0.42, 0, 12), 0.03, H['cargom'], r, sides=3).location = (k, 0, 0.4)
    for ob in r.children:
        if ob.name.startswith('band'):
            ob.rotation_euler.y = math.pi / 2
    unregister(r)
    return r


def scen_ferrier(n):
    T = Vector((2.0, 0.6, 0))
    path = lambda t: (-3.5 + 2.2 * min(t, 2.5) + 1.6 * max(0, t - 3.6), -1.2 + 1.8 * smooth(t, 0.0, 2.5) + 0.9 * max(0, t - 3.6), 0)
    sim = Sim(path, lambda t: Vector(path(t + 1)), 2.0, 1.2, n)
    return dict(T=T, path=path, sim=sim, shots=[], prop=lambda: cargo_prop((T.x, T.y, 0)))


def upd_ferrier(C, t, fi, tgt, rr):
    grab = smooth(t, 2.5, 3.0)
    lift = smooth(t, 2.9, 3.6)
    for c in H['claws']:
        c.rotation_euler.x = c['side'] * (0.5 * (1 - grab))
    for E in H['rails']:
        E.set(lambda s: 2 + 10 * lift * pulse(s, (t * 2) % 1.0, 0.2) + 3 * grab)
    for gm, x in H['emit']:
        set_emit(gm, 2 + 20 * grab)
    cr = H['crate']
    if t >= 2.5:
        top = world(C['root'], (0, 0, 0.45 + 0.9 * lift))
        start = Vector(C['T'])
        cr.location = start.lerp(top, lift) if lift < 1 else top
        cr.rotation_euler.z = C['root'].rotation_euler.z
        cr.location.z += 0.05 * math.sin(t * 5)
        set_emit(H['cargom'], 2 + 4 * grab)
        if grab > 0.3:
            for gm, x in H['emit']:
                a = world(C['root'], (x, 0, 0.45))
                b = cr.location + Vector((0, 0, 0.05))
                C['fx'].add_tube(jag(a, b, 5, 0.1, rr), 0.018)
                C['fxw'].add_tube(jag(a, b, 5, 0.05, random.Random(fi + 3)), 0.008)


# ------------------------------------------------------------ Weaver (repair)
def build_weaver():
    root = empty('root')
    prof = [(-1.2, 0.0), (-1.1, 0.7), (-0.4, 1.0), (0.4, 1.0), (1.1, 0.7), (1.25, 0.0)]
    pf = prof_interp(prof)
    hull_body('hull', prof, root, 1.0, 0.55, m=M['bronze'])
    H['palem'] = mat('pale', (1, 0.9, 0.7), 0.0, 0.2, PALE, 2.0)
    H['veins'] = [Energy('wv', surf_path(pf, 1.0, 0.55, [(-1.0 + 0.17 * i, s * 0.8) for i in range(13)], 1.02), 0.03, root, nseg=4, color=PALE, base=1.8) for s in (-1, 1)]
    hub = empty('Hub', root, (0, 0, 0.55))
    H['hub'] = hub
    lathe('hubd', [(-0.3, 0.0), (-0.28, 0.35), (0.1, 0.3), (0.3, 0.0)], M['silver'], hub, rot=(0, -math.pi / 2, 0))
    H['arms'] = []
    for k in range(3):
        a = 2 * math.pi * k / 3
        arm = empty(f'Arm{k}', hub, (0, 0, 0.1))
        arm.rotation_euler.z = a
        pts = [(0.2, 0, 0), (1.0, 0, 0.5), (1.9, 0, 0.55), (2.3, 0, 0.3)]
        tube('arm', pts, [0.11, 0.09, 0.07, 0.05], M['silver'], arm, sides=5)
        blade('emitfan', [(x, y) for x, y in crescent_outline(0.45, 0.16, math.radians(-80), math.radians(80), n=6)], 0.05, M['bronze'], arm, loc=(2.0, 0, 0.35), rot=(0, 0, 0))
        blade('armfin', [(x, y) for x, y in crescent_outline(0.6, 0.14, math.radians(20), math.radians(120), n=5)], 0.04, M['bronze'], arm, loc=(0.7, 0, 0.2), rot=(math.pi / 2, 0, 0))
        gm = mat(f'atip{k}', (1, 0.9, 0.7), 0.0, 0.2, PALE, 3.0)
        sphere('tip', 0.13, (2.35, 0, 0.3), gm, arm, sub=1)
        H['arms'].append((arm, gm, empty(f'tipe{k}', arm, (2.35, 0, 0.3))))
    H['orb'] = orb(hub, (0, 0, 0.35), 0.16, cage=True)
    H['thr'] = [lightning_thruster(root, x, y, -0.3, 0.18) for x, y in [(-0.6, 0.5), (-0.6, -0.5), (0.6, 0.0)]]
    return root


def ally_prop(loc):
    """A damaged Arcadian ally (simple Lumen-like hull) that gets repaired."""
    r = prop_root('ally', loc)
    r.rotation_euler.z = 2.4
    lathe('ah', [(-1.3, 0.0), (-1.2, 0.5), (-0.4, 0.75), (0.6, 0.7), (1.3, 0.3), (1.45, 0.0)], M['silver'], r, sy=1.0, sz=0.45, loc=(0, 0, 0.55))
    sphere('at', 0.45, (0.0, 0, 0.85), M['bronze'], r, sub=1, scale=(1.2, 1, 0.6))
    tube('ab', [(0.3, 0, 0.9), (1.6, 0, 0.92)], 0.06, M['silver'], r, sides=5)
    H['allym'] = mat('allyg', (0.9, 0.5, 0.1), 0.0, 0.3, GOLD, 0.2)
    for s in (-1, 1):
        tube('av', [(-1.0, s * 0.62, 0.62), (0.0, s * 0.72, 0.68), (1.0, s * 0.5, 0.62)], 0.035, H['allym'], r, sides=3)
    unregister(r)
    return r


def scen_weaver(n):
    T = Vector((4.4, 2.6, 0))
    path = lambda t: (-3.2 + 2.6 * min(t, 2.0), -1.0 + 0.9 * smooth(t, 0.0, 2.0), 0)
    sim = Sim(path, lambda t: T, 2.0, 1.4, n)
    return dict(T=T, path=path, sim=sim, shots=[], prop=lambda: ally_prop((T.x, T.y, 0)))


def upd_weaver(C, t, fi, tgt, rr):
    rep = smooth(t, 1.9, 2.4)
    H['hub'].rotation_euler.z = t * (1.2 + 2.5 * rep)
    heal = smooth(t, 2.4, 5.0)
    for k, (arm, gm, tip) in enumerate(H['arms']):
        set_emit(gm, 3 + 18 * rep * (0.7 + 0.3 * math.sin(t * 12 + k)))
    for E in H['veins']:
        E.set(lambda s: 1.8 + 8 * rep * pulse(s, (t * 2) % 1.0, 0.25))
    set_emit(H['allym'], 0.2 + 5 * heal)
    a = Vector(C['T']) + Vector((0, 0, 0.8))
    if rep > 0.2:
        for k, (arm, gm, tip) in enumerate(H['arms']):
            p = world(tip, (0, 0, 0))
            # woven golden thread: a gently twisting arc rather than a straight beam
            mid = p.lerp(a, 0.5) + Vector((0, 0, 0.6 + 0.2 * math.sin(t * 6 + k)))
            pts = [(p.lerp(mid, u)).lerp(mid.lerp(a, u), u) + Vector((0.08 * math.sin(t * 15 + u * 12 + k), 0.08 * math.cos(t * 13 + u * 10 + k), 0)) for u in [i / 10 for i in range(11)]]
            C['fx'].add_tube(pts, 0.035 * rep)
            C['fxw'].add_tube(pts, 0.012 * rep)
        C['hitl'].location = a
        C['hitl'].data.energy = 300 * rep
    # damage sparks fade as it heals
    if rr.random() < (1 - heal):
        d = Vector((rr.uniform(-1, 1), rr.uniform(-1, 1), rr.uniform(0.2, 1))).normalized()
        C['fx'].add_tube(jag(a, a + d * 0.6, 3, 0.1, rr), 0.02)
    # ring of light rises over the ally as repair completes
    if heal > 0.05:
        C['fx'].add_ring((a.x, a.y, 0.1 + 1.2 * ((t * 0.8) % 1.0)), 1.1, 0.025 * rep, n=24)


# ------------------------------------------------------------ Seer (mobile sensor)
def build_seer():
    root = empty('root')
    prof = [(-1.4, 0.0), (-1.3, 0.4), (-0.5, 0.6), (0.5, 0.55), (1.2, 0.35), (1.55, 0.0)]
    pf = prof_interp(prof)
    hull_body('hull', prof, root, 1.0, 0.5, m=M['bronze'])
    lathe('skirt', [(-1.3, 0.0), (-1.1, 0.5), (0.0, 0.68), (1.2, 0.4), (1.45, 0.0)], M['dark'], root, sy=1.0, sz=0.3, loc=(0, 0, -0.08), a0=math.pi, a1=2 * math.pi)
    H['veins'] = [Energy('sv', surf_path(pf, 1.0, 0.5, [(-1.2 + 0.2 * i, s * 0.7) for i in range(13)], 1.02), 0.03, root, nseg=4, color=PALE, base=1.8) for s in (-1, 1)]
    mast = empty('Mast', root, (-0.2, 0.45, 0.25))
    mast.rotation_euler.x = -0.55
    H['mast'] = mast
    tube('mast', [(0, 0, 0), (0, 0, 1.6)], [0.1, 0.06], M['silver'], mast, sides=6)
    H['mastE'] = Energy('mE', [(0.07, 0, 0.1 + 0.15 * i) for i in range(10)], 0.025, mast, nseg=5, color=PALE)
    head = empty('Head', mast, (0, 0, 1.75))
    H['head'] = head
    H['eyem'] = mat('eye', (1, 0.95, 0.8), 0.0, 0.2, PALE, 1.0)
    H['eye'] = sphere('eye', 0.28, (0, 0, 0), H['eyem'], head, sub=2)
    dish = empty('Dish', head, (0, 0, 0))
    H['dish'] = dish
    blade('dish', crescent_outline(0.65, 0.2, math.radians(-110), math.radians(110), n=9), 0.05, M['silver'], dish, rot=(0, math.pi / 2, 0))
    blade('dishg', crescent_outline(0.67, 0.04, math.radians(-105), math.radians(105), n=9), 0.07, M['gold'], dish, rot=(0, math.pi / 2, 0))
    for s in (-1, 1):
        blade('lid', [(x, s * y) for x, y in crescent_outline(0.38, 0.12, math.radians(20), math.radians(160), n=6)], 0.04, M['bronze'], head, rot=(s * math.radians(75), 0, 0))
    H['thr'] = [lightning_thruster(root, x, y, -0.25, 0.16) for x, y in [(-0.8, 0.35), (-0.8, -0.35), (0.7, 0.0)]]
    return root


def scen_seer(n):
    T = Vector((7.5, 4.5, 0))
    path = lambda t: (-3.0 + 1.9 * min(t, 1.8), -1.0 + 0.6 * smooth(t, 0.0, 1.8), 0)
    sim = Sim(path, lambda t: Vector(path(t + 1)) if t < 1.6 else Vector(path(t + 1)) + Vector((1, 0, 0)), 1.5, 1.2, n)
    return dict(T=T, path=path, sim=sim, shots=[])


def upd_seer(C, t, fi, tgt, rr):
    up = smooth(t, 1.6, 2.4)
    H['mast'].scale = (1, 1, 0.45 + 0.55 * up)
    H['dish'].rotation_euler.z = t * (0.8 + 2.5 * up)
    H['head'].rotation_euler.z = 0.3 * math.sin(t * 0.9)
    H['mastE'].set(lambda s: 1.0 + 12 * up * pulse(s, (t * 1.6) % 1.0, 0.18))
    for E in H['veins']:
        E.set(lambda s: 1.8 + 4 * up)
    ping_t = [2.6, 3.9]
    blink = sum(math.exp(-((t - p) / 0.08) ** 2) for p in ping_t)
    set_emit(H['eyem'], 1.0 + 3 * up + 25 * blink)
    o = world(H['eye'], (0, 0, 0))
    reveal = 0.0
    dist = (Vector((C['T'].x, C['T'].y, 0)) - Vector((o.x, o.y, 0))).length
    for p in ping_t:
        k = (t - p) / 1.3
        if 0 <= k <= 1:
            R = 0.5 + 13 * k
            C['fx'].add_ring((o.x, o.y, 0.06), R, 0.06 * (1 - k), n=48)
            if abs(R - dist) < 1.2:
                reveal = max(reveal, 1 - abs(R - dist) / 1.2)
        if 0 <= t - p < 0.15:
            C['flash'].location = o
            C['flash'].data.energy = 700
    seen = smooth(t, 2.6 + dist / 13 * 1.3 - 0.1, 2.6 + dist / 13 * 1.3 + 0.2)
    C['enemy'].hide_render = seen < 0.05
    for ob in C['enemy'].children_recursive:
        ob.hide_render = seen < 0.05
    set_emit(M['evein'], 2.5 + 30 * reveal)
    if seen > 0.05:
        e = Vector(C['T'])
        C['fx'].add_ring((e.x, e.y, 0.06), 1.3, 0.03 + 0.04 * reveal, n=20)
        if up > 0.5:
            C['fx'].add_tube([o, e + Vector((0, 0, 0.6))], 0.01 + 0.02 * reveal, taper=lambda s: 0.3 + 0.7 * s)


BUILD.update(sifter=build_sifter, ferrier=build_ferrier, weaver=build_weaver, seer=build_seer)
SCEN.update(sifter=scen_sifter, ferrier=scen_ferrier, weaver=scen_weaver, seer=scen_seer)
UPD.update(sifter=upd_sifter, ferrier=upd_ferrier, weaver=upd_weaver, seer=upd_seer)
LABEL.update(
    sifter='Sifter · ore miner · stag-jaw grinder',
    ferrier='Ferrier · cargo tug · lightning lift',
    weaver='Weaver · repair · woven light threads',
    seer='Seer · mobile sensor · revealing ping',
)
HOVER.update(sifter=0.6, ferrier=0.6, weaver=0.6, seer=0.55)

_x = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'xyl_more.py')
if os.path.exists(_x):
    exec(open(_x).read())
