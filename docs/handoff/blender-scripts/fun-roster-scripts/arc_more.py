# Arcadian roster, batch 2+ (exec'd by arc.py; shares its globals).
# Each unit: build_x() -> root, SCEN['x'](n) -> scenario dict, UPD['x'](C, t, fi, tgt, rr) per-frame effects.


def ring_pts(R, z=0.0, n=16, cx=0.0, cy=0.0):
    return [(cx + R * math.cos(2 * math.pi * i / n), cy + R * math.sin(2 * math.pi * i / n), z) for i in range(n + 1)]


def glow_mat(name, s=2.0, col=None):
    return mat(name, (1, 0.8, 0.4), 0.0, 0.2, col or GOLD, s)


def charge_env(t, shots, lead=0.7, tail=0.15):
    """0..1 build-up before each shot, quick release after."""
    v = 0.0
    for s in shots:
        v = max(v, smooth(t, s - lead, s) * (1 - smooth(t, s + 0.02, s + tail)))
    return v


def kick(t, shots, dur=0.18):
    return sum(max(0, 1 - (t - s) / dur) for s in shots if 0 <= t - s < dur)


def muzzle_fx(C, m, d, rr, size=1.0):
    C['fxw'].add_sphere(m, 0.14 * size)
    for k in range(3):
        C['fx'].add_tube(jag(m, m + d * 0.7 * size + Vector((rr.uniform(-.3, .3), rr.uniform(-.3, .3), rr.uniform(-.2, .2))) * size, 3, 0.08, rr), 0.02 * size)
    C['flash'].location = m
    C['flash'].data.energy = 700 * size


def ground_path(x0, y0, vx, wob, w=0.55):
    return lambda t: (x0 + vx * t, y0 + wob * math.sin(w * t), 0)


# ------------------------------------------------------------ Lumen (light tank)
def build_lumen():
    root = empty('root')
    prof = [(-1.5, 0.0), (-1.4, 0.45), (-0.8, 0.78), (0.2, 0.82), (1.0, 0.62), (1.55, 0.25), (1.7, 0.0)]
    pf = prof_interp(prof)
    hull_body('hull', prof, root, 1.0, 0.45)
    lathe('skirt', [(-1.4, 0.0), (-1.2, 0.6), (-0.3, 0.88), (0.8, 0.8), (1.5, 0.3), (1.6, 0.0)], M['bronze'], root, sy=1.0, sz=0.3, loc=(0, 0, -0.1), a0=math.pi, a1=2 * math.pi)
    H['veins'] = hull_veins('lv', pf, 1.0, 0.45, root, -1.2, 1.2, 4, a_top=1.25, r=0.03)
    for s in (-1, 1):
        blade('sfin', [(x, s * y) for x, y in crescent_outline(0.9, 0.22, math.radians(120), math.radians(200), n=6)], 0.05, M['silver'], root, loc=(-0.5, s * 0.7, 0.05), rot=(s * math.radians(70), 0, 0))
    piv = empty('TurretPivot', root, (0.05, 0, 0.38))
    H['piv'] = piv
    lathe('dome', [(-0.55, 0.0), (-0.5, 0.3), (-0.1, 0.42), (0.35, 0.34), (0.55, 0.0)], M['silver'], piv, sz=0.62)
    H['ringm'] = glow_mat('lring', 2.5)
    tube('lring', ring_pts(0.47, 0.02, 20), 0.04, H['ringm'], piv, sides=3)
    # tall crescent horns behind the turret (Lumen signature)
    for s in (-1, 1):
        # broad flat crescent wing-horns sweeping out past the hull (reads from above)
        h = blade('horn', [(x, s * y) for x, y in crescent_outline(1.6, 0.42, math.radians(70), math.radians(170), n=8)], 0.06, M['bronze'], piv, loc=(-0.05, s * 0.2, 0.05), rot=(s * math.radians(12), 0, 0))
        tube('hg', [(1.6 * math.cos(math.radians(a)), s * 1.6 * math.sin(math.radians(a)), 0.04) for a in range(70, 171, 14)], 0.026, M['gold'], h, sides=3)
    # lance with spiral rings
    bar = empty('Barrel', piv, (0.4, 0, 0.08))
    H['bar'] = bar
    tube('lance', [(0, 0, 0), (1.5, 0, 0), (1.85, 0, 0)], [0.07, 0.05, 0.0], M['silver'], bar, sides=6)
    H['lrings'] = []
    for k in range(4):
        gm = glow_mat(f'lr{k}', 1.5)
        x = 0.25 + 0.33 * k
        tube('lr', [(x + 0.04 * math.sin(a), 0.11 * math.cos(a), 0.11 * math.sin(a)) for a in [2 * math.pi * i / 10 for i in range(11)]], 0.022, gm, bar, sides=3)
        H['lrings'].append(gm)
    H['muzzle'] = empty('muzzle', bar, (1.85, 0, 0))
    H['thr'] = [lightning_thruster(root, x, y, -0.25, 0.17) for x, y in [(-0.8, 0.45), (-0.8, -0.45), (0.7, 0.0)]]
    return root


def scen_lumen(n):
    T = Vector((8.0, 3.2, 0))
    path = lambda t: (-3.5 + 1.6 * t, -1.2 + 1.4 * math.sin(0.5 * t), 0)
    sim = Sim(path, lambda t: T if t > 0.5 else Vector(path(t + 1)), 2.2, 1.2, n)
    shots = [2.5, 4.6]

    def sched(C, fs):
        for s in shots:
            fs(int(s * FPS))
            m = world(H['muzzle'], (0, 0, 0))
            tg = T + Vector((0, 0, 0.5))
            C['projectiles'].append((s, 'bolt', m, tg, (tg - m).length / 22))
    return dict(T=T, path=path, sim=sim, shots=shots, sched=sched)


def upd_lumen(C, t, fi, tgt, rr):
    ch = charge_env(t, C['shots'], 0.9)
    for k, gm in enumerate(H['lrings']):
        lit = smooth(ch, k * 0.22, k * 0.22 + 0.25)
        set_emit(gm, 1.5 + 22 * lit)
    set_emit(H['ringm'], 2.5 + 12 * ch + 4 * math.sin(t * 9) * ch)
    for E in H['veins']:
        E.set(lambda s: 1.8 + ch * 8 * pulse(s, (t * 2) % 1.0, 0.3))
    H['bar'].location.x = 0.4 - 0.25 * kick(t, C['shots'])
    if ch > 0.4:
        a = world(H['bar'], (0.2, 0, 0))
        b = world(H['bar'], (1.6, 0, 0))
        C['fx'].add_tube(jag(a, b, 7, 0.09, rr), 0.015)
    for s in C['shots']:
        if 0 <= t - s < 0.08:
            m = world(H['muzzle'], (0, 0, 0))
            muzzle_fx(C, m, (m - world(H['bar'], (0, 0, 0))).normalized(), rr)


# ------------------------------------------------------------ Aegis (heavy tank)
def build_aegis():
    root = empty('root')
    prof = [(-1.7, 0.0), (-1.6, 0.7), (-0.9, 1.15), (0.3, 1.2), (1.2, 1.0), (1.75, 0.5), (1.9, 0.0)]
    pf = prof_interp(prof)
    hull_body('hull', prof, root, 1.0, 0.5)
    lathe('skirt', [(-1.6, 0.0), (-1.4, 0.95), (-0.4, 1.3), (0.9, 1.22), (1.7, 0.6), (1.85, 0.0)], M['bronze'], root, sy=1.0, sz=0.32, loc=(0, 0, -0.12), a0=math.pi, a1=2 * math.pi)
    H['veins'] = hull_veins('av', pf, 1.0, 0.5, root, -1.4, 1.4, 4, a_top=1.1, r=0.04)
    # front shield crescents curling forward on both sides
    for s in (-1, 1):
        # flared shield shoulders: broad crescent pauldrons standing out from the hull
        sh = blade('shield', [(x, s * y) for x, y in crescent_outline(1.55, 0.55, math.radians(-50), math.radians(60), n=8)], 0.12, M['silver'], root, loc=(0.0, s * 1.15, 0.15), rot=(s * math.radians(32), 0, 0))
        tube('sg', [(1.45 * math.cos(math.radians(a)), s * 1.45 * math.sin(math.radians(a)), 0.07) for a in range(-55, 56, 10)], 0.04, M['gold'], sh, sides=3)
    # four cores in a square on the back deck
    H['cores'] = []
    for i, (x, y) in enumerate([(-0.85, 0.42), (-0.85, -0.42), (-1.3, 0.3), (-1.3, -0.3)]):
        gm = glow_mat(f'ac{i}', 3.0, WGOLD)
        cone('cup', 0.2, 0.14, 0.12, (x, y, 0.45), M['bronze'], root, verts=8)
        sphere('core', 0.15, (x, y, 0.55), gm, root, sub=1)
        H['cores'].append((gm, (x, y)))
    piv = empty('TurretPivot', root, (0.2, 0, 0.55))
    H['piv'] = piv
    lathe('tur', [(-0.75, 0.0), (-0.7, 0.45), (-0.1, 0.62), (0.5, 0.5), (0.75, 0.0)], M['silver'], piv, sz=0.55)
    lathe('turb', [(-0.6, 0.0), (-0.58, 0.55), (0.5, 0.55), (0.55, 0.0)], M['bronze'], piv, sz=0.2, loc=(0, 0, -0.05))
    for s in (-1, 1):
        blade('thorn', [(x, s * y) for x, y in crescent_outline(0.7, 0.24, math.radians(95), math.radians(160), n=5)], 0.07, M['bronze'], piv, loc=(-0.1, s * 0.35, 0.05), rot=(s * math.radians(75), 0, 0))
    H['rails'] = [Energy('rail', [world_l for world_l in [(x - 0.2, y * 0.8, 0.58), ((x + 0.2) / 2, y * 0.4, 0.62), (0.0, 0, 0.66)]], 0.035, root, nseg=2, base=1.5) for gm, (x, y) in H['cores']]
    bar = empty('Barrel', piv, (0.55, 0, 0.12))
    H['bar'] = bar
    lathe('gun', [(0.0, 0.0), (0.0, 0.2), (0.9, 0.17), (1.05, 0.24), (1.2, 0.22), (1.22, 0.0)], M['silver'], bar, seg=10)
    H['gunm'] = glow_mat('gunm', 2.0, WGOLD)
    sphere('gmouth', 0.15, (1.2, 0, 0), H['gunm'], bar, sub=1, scale=(0.4, 1, 1))
    H['muzzle'] = empty('muzzle', bar, (1.3, 0, 0))
    H['thr'] = [lightning_thruster(root, x, y, -0.35, 0.22) for x, y in [(-1.0, 0.65), (-1.0, -0.65), (0.9, 0.6), (0.9, -0.6)]]
    return root


def scen_aegis(n):
    T = Vector((7.5, 3.0, 0))
    path = lambda t: (-3.0 + 1.0 * t, -1.5 + 1.0 * smooth(t, 0.2, 3.0), 0)
    sim = Sim(path, lambda t: T if t > 0.4 else Vector(path(t + 1)), 1.4, 0.8, n)
    shots = [2.7]

    def sched(C, fs):
        for s in shots:
            fs(int(s * FPS))
            m = world(H['muzzle'], (0, 0, 0))
            tg = T + Vector((0, 0, 0.5))
            C['projectiles'].append((s, 'slug', m, tg, (tg - m).length / 20))
    return dict(T=T, path=path, sim=sim, shots=shots, sched=sched)


def upd_aegis(C, t, fi, tgt, rr):
    ch = charge_env(t, C['shots'], 1.4, 0.2)
    for i, (gm, xy) in enumerate(H['cores']):
        lit = smooth(ch, i * 0.18, i * 0.18 + 0.2)
        set_emit(gm, 3 + 28 * lit * (0.8 + 0.2 * math.sin(t * 30 + i)))
    for i, E in enumerate(H['rails']):
        lit = smooth(ch, i * 0.18 + 0.1, i * 0.18 + 0.35)
        E.set(lambda s: 1.5 + 16 * lit * pulse(s, (t * 3 + i * 0.25) % 1.0, 0.35) + 4 * lit)
    set_emit(H['gunm'], 2 + 40 * ch)
    for E in H['veins']:
        E.set(lambda s: 1.8 + ch * 5)
    k = kick(t, C['shots'], 0.35)
    H['bar'].location.x = 0.55 - 0.35 * k
    C['root'].rotation_euler.y -= 0.08 * k
    if ch > 0.5:
        m = world(H['muzzle'], (0, 0, 0))
        for j in range(3):
            d = Vector((rr.uniform(-1, 1), rr.uniform(-1, 1), rr.uniform(-1, 1))).normalized() * 0.5
            C['fx'].add_tube(jag(m + d, m, 3, 0.06, rr), 0.014)
    for s in C['shots']:
        if 0 <= t - s < 0.1:
            m = world(H['muzzle'], (0, 0, 0))
            muzzle_fx(C, m, (m - world(H['bar'], (0, 0, 0))).normalized(), rr, 1.8)
        if 0 <= t - s < 0.35:
            q = (t - s) / 0.35
            m = world(H['muzzle'], (0, 0, 0))
            C['fx'].add_ring((m.x, m.y, 0.06), 0.4 + 2.5 * q, 0.06 * (1 - q))


# ------------------------------------------------------------ Glider (hover tank)
def build_glider():
    root = empty('root')
    prof = [(-1.3, 0.0), (-1.1, 0.25), (-0.3, 0.38), (0.6, 0.34), (1.2, 0.18), (1.45, 0.0)]
    pf = prof_interp(prof)
    hull_body('hull', prof, root, 1.0, 0.7)
    # manta wings
    wing = [(1.0, 0.0), (0.75, 0.45), (0.38, 1.0), (0.0, 1.5), (-0.38, 1.95), (-0.62, 1.88), (-0.55, 1.35), (-0.85, 0.85), (-1.2, 0.3), (-1.25, 0.0)]
    for sg in (-1, 1):
        half = [(x, sg * y) for x, y in wing]
        blade('wing', half, 0.08, M['silver'], root, loc=(0, 0, -0.02), rot=(sg * math.radians(-6), 0, 0))
        blade('wingb', [(x * 0.95 - 0.05, y * 0.97) for x, y in half], 0.1, M['bronze'], root, loc=(0, 0, -0.07), rot=(sg * math.radians(-6), 0, 0))
    H['wingE'] = []
    for s in (-1, 1):
        # veins fan out from the wing root like a ray's cartilage, curving back toward the trailing edge
        for k, (ex, ey) in enumerate([(-0.45, 1.85), (-0.7, 1.45), (-0.9, 1.0), (-1.1, 0.55)]):
            pts = [(0.2 - (0.2 - ex) * u + 0.12 * math.sin(math.pi * u), s * (0.3 + (ey - 0.3) * u), 0.05) for u in [j / 8 for j in range(9)]]
            H['wingE'].append(Energy('we', pts, 0.026 - 0.004 * k, root, nseg=4))
        # crescent winglets rising at the tips
        o = crescent_outline(0.55, 0.12, math.radians(-10), math.radians(150), n=6)
        blade('winglet', [(x - 0.45, z) for x, z in o], 0.04, M['bronze'], root, loc=(0, s * 1.9 + 0.02, 0.05), rot=(math.pi / 2, 0, 0))
    H['tips'] = []
    for s in (-1, 1):
        gm = glow_mat(f'tip{s}', 3.0, WGOLD)
        cone('tipc', 0.1, 0.06, 0.45, (-0.25, s * 1.85, 0.05), M['bronze'], root, verts=6, rot=(0, math.pi / 2, 0))
        sphere('tipg', 0.09, (0.0, s * 1.85, 0.05), gm, root, sub=1)
        H['tips'].append((gm, empty(f'mz{s}', root, (0.08, s * 1.85, 0.05))))
    sphere('canopy', 0.25, (0.4, 0, 0.2), M['bronze'], root, sub=1, scale=(1.6, 0.8, 0.6))
    tube('tail', [(-1.2, 0, 0.05), (-1.8, 0, 0.12), (-2.2, 0, 0.3)], [0.08, 0.05, 0.0], M['silver'], root, sides=5)
    H['orb'] = orb(root, (-0.6, 0, 0.3), 0.16, cage=True)
    H['thr'] = [lightning_thruster(root, x, y, -0.15, 0.13) for x, y in [(-0.5, 0.9), (-0.5, -0.9), (0.3, 0.0)]]
    return root


def scen_glider(n):
    T = Vector((8.5, 2.5, 0))
    path = lambda t: (-4.0 + 2.4 * t, -2.0 + 2.2 * math.sin(0.7 * t), 0)
    sim = Sim(path, lambda t: T, 3.0, 2.2, n)
    shots = [2.4, 2.55, 4.4, 4.55]

    def sched(C, fs):
        for j, s in enumerate(shots):
            fs(int(s * FPS))
            m = world(H['tips'][j % 2][1], (0, 0, 0))
            tg = T + Vector((0, 0, 0.5))
            C['projectiles'].append((s, 'bolt', m, tg, (tg - m).length / 24))
    return dict(T=T, path=path, sim=sim, shots=shots, sched=sched, aim=True)


def upd_glider(C, t, fi, tgt, rr):
    ch = charge_env(t, C['shots'], 0.8, 0.2)
    for E in H['wingE']:
        E.set(lambda s: 1.0 + ch * (2 + 12 * pulse(s, (t * 2.4) % 1.0, 0.2)))
    for j, (gm, mz) in enumerate(H['tips']):
        set_emit(gm, 3 + 26 * ch)
    for j, s in enumerate(C['shots']):
        if 0 <= t - s < 0.07:
            m = world(H['tips'][j % 2][1], (0, 0, 0))
            muzzle_fx(C, m, (Vector(tgt) - m).normalized(), rr)


# ------------------------------------------------------------ Sunfall (artillery)
def build_sunfall():
    root = empty('root')
    prof = [(-1.6, 0.0), (-1.5, 0.7), (-0.8, 1.05), (0.3, 1.05), (1.1, 0.8), (1.6, 0.3), (1.7, 0.0)]
    pf = prof_interp(prof)
    hull_body('hull', prof, root, 1.0, 0.55)
    lathe('skirt', [(-1.5, 0.0), (-1.3, 0.85), (-0.3, 1.15), (0.9, 1.0), (1.55, 0.4), (1.65, 0.0)], M['bronze'], root, sy=1.0, sz=0.32, loc=(0, 0, -0.12), a0=math.pi, a1=2 * math.pi)
    H['veins'] = hull_veins('sv', pf, 1.0, 0.55, root, -1.3, 1.2, 3, a_top=1.2, r=0.035)
    piv = empty('TurretPivot', root, (-0.2, 0, 0.5))
    H['piv'] = piv
    # the sun is raked forward on its cradle until half of it hangs out past the nose
    cradle = empty('Cradle', piv, (1.5, 0, 0.1))
    cradle.rotation_euler.y = 0.3
    tube('boom', [(0.0, 0, 0.05), (0.8, 0, 0.35), (1.45, 0, 0.3)], [0.12, 0.1, 0.08], M['silver'], piv, sides=5)
    H['cradle'] = cradle
    # crescent cradle arms
    for s in (-1, 1):
        blade('arm', [(x, y) for x, y in crescent_outline(0.78, 0.2, math.radians(-40), math.radians(220), n=10)], 0.07, M['silver'], cradle, loc=(0, s * 0.45, 0.78), rot=(math.pi / 2, 0, 0))
    lathe('cup', [(-0.15, 0.0), (-0.12, 0.5), (0.1, 0.45), (0.15, 0.0)], M['bronze'], cradle, rot=(0, -math.pi / 2, 0), loc=(0, 0, 0.05))
    H['sunm'] = mat('sun', (1, 0.85, 0.5), 0.0, 0.2, WGOLD, 3.0)
    H['sun'] = sphere('sun', 0.52, (0, 0, 0.78), H['sunm'], cradle, sub=2)
    H['gim'] = []
    for k in range(2):
        g = empty(f'Gimbal{k}', cradle, (0, 0, 0.78))
        tube('gr', ring_pts(0.7 + 0.1 * k, 0, 22), 0.035, M['gold'] if k == 0 else M['bronze'], g, sides=4)
        g.rotation_euler = (math.radians(70), 0, math.radians(60 * k))
        H['gim'].append(g)
    H['muzzle'] = empty('muzzle', cradle, (0, 0, 0.78))
    H['thr'] = [lightning_thruster(root, x, y, -0.35, 0.2) for x, y in [(-0.9, 0.6), (-0.9, -0.6), (0.8, 0.55), (0.8, -0.55)]]
    return root


def scen_sunfall(n):
    T = Vector((11.0, 5.0, 0))
    path = lambda t: (-2.0 + 1.3 * min(t, 1.4), -1.0 + 0.6 * smooth(t, 0.0, 1.4), 0)
    sim = Sim(path, lambda t: T if t > 0.3 else Vector((4, -1, 0)), 1.0, 1.0, n)
    shots = [2.3, 2.9, 3.5]

    def sched(C, fs):
        for s in shots:
            fs(int(s * FPS))
            m = world(H['muzzle'], (0, 0, 0.3))
            tg = T + Vector((rr_.uniform(-0.6, 0.6), rr_.uniform(-0.6, 0.6), 0.3))
            C['projectiles'].append((s, 'lob', m, tg, 1.6))
    rr_ = random.Random(5)
    return dict(T=T, path=path, sim=sim, shots=shots, sched=sched)


def upd_sunfall(C, t, fi, tgt, rr):
    shots = C['shots']
    up = smooth(t, 1.4, 2.0) * (1 - smooth(t, 4.2, 4.9))
    H['cradle'].rotation_euler.y = -0.55 * up
    ch = charge_env(t, shots, 0.55, 0.1)
    spin = 1.5 + 9 * up
    H['gim'][0].rotation_euler.z = t * spin
    H['gim'][1].rotation_euler.x = math.radians(70) + t * spin * 0.7
    # the sun shrinks as it's thrown and regrows
    since = min([t - s for s in shots if t >= s] or [9])
    grow = 0.35 + 0.65 * smooth(since, 0.05, 0.5) if since < 9 else 1.0
    H['sun'].scale = (grow * (1 + 0.12 * ch),) * 3
    set_emit(H['sunm'], 3 + 25 * ch)
    for E in H['veins']:
        E.set(lambda s: 1.8 + 6 * up * pulse(s, (t * 2) % 1.0, 0.3))
    if ch > 0.3:
        o = world(H['muzzle'], (0, 0, 0))
        for k in range(3):
            d = Vector((rr.uniform(-1, 1), rr.uniform(-1, 1), rr.uniform(-0.5, 1))).normalized()
            C['fx'].add_tube(jag(o + d * 0.55, o + d * 0.95, 3, 0.08, rr), 0.015)
    for s in shots:
        if 0 <= t - s < 0.08:
            muzzle_fx(C, world(H['muzzle'], (0, 0, 0.3)), Vector((0, 0, 1)), rr, 1.4)
    C['root'].location.z -= 0.08 * kick(t, shots, 0.25)


# ------------------------------------------------------------ Halo (fighter)
def crescent_strip(name, R, w, a0, a1, n, th, m, parent, sy=1, scale=1.0, loc=(0, 0, 0)):
    """Crescent built as a quad strip, so the concave inner edge stays open."""
    bm = bmesh.new()
    ring = []
    for i in range(n + 1):
        t = i / n
        a = a0 + (a1 - a0) * t
        ww = max(0.02, w * math.sin(math.pi * t) ** 0.8)
        o = (R * math.cos(a) * scale, sy * R * math.sin(a) * scale)
        q = ((R - ww) * math.cos(a) * scale, sy * (R - ww) * math.sin(a) * scale)
        ring.append([bm.verts.new((o[0], o[1], z)) for z in (th / 2, -th / 2)] + [bm.verts.new((q[0], q[1], z)) for z in (th / 2, -th / 2)])
    for i in range(n):
        A, B = ring[i], ring[i + 1]
        for f in ((A[0], B[0], B[2], A[2]), (A[1], A[3], B[3], B[1]), (A[0], A[1], B[1], B[0]), (A[2], B[2], B[3], A[3])):
            bm.faces.new(f)
    bm.faces.new((ring[0][0], ring[0][2], ring[0][3], ring[0][1]))
    bm.faces.new((ring[-1][0], ring[-1][1], ring[-1][3], ring[-1][2]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = new_ob(name, bm, m, parent, loc, (0, 0, 0))
    for p in ob.data.polygons:
        p.use_smooth = False
    return ob


def build_halo():
    root = empty('root')
    prof = [(-0.9, 0.0), (-0.7, 0.18), (0.0, 0.26), (0.7, 0.2), (1.1, 0.0)]
    hull_body('spine', prof, root, 1.0, 0.8)
    sphere('cock', 0.2, (0.45, 0, 0.15), M['core'], root, sub=1, scale=(1.5, 0.8, 0.7))
    H['rims'] = []
    for s in (-1, 1):
        # each crescent is its own gull wing: raised outboard, open at the nose like pincers
        wr = empty(f'Wing{s}', root, (-0.25, s * 0.2, 0.05))
        wr.rotation_euler = (s * -0.42, 0, 0)
        crescent_strip('half', 1.45, 0.42, math.radians(-38), math.radians(150), 10, 0.08, M['silver'], wr, sy=s)
        crescent_strip('halfb', 1.45, 0.42, math.radians(-38), math.radians(150), 10, 0.11, M['bronze'], wr, sy=s, scale=0.96, loc=(0, 0, -0.05))
        pts = [(1.47 * math.cos(math.radians(a)), s * 1.47 * math.sin(math.radians(a)), 0.06) for a in range(150, -39, -14)]
        H['rims'].append(Energy('rim', pts, 0.035, wr, nseg=5))
        H.setdefault('mz', []).append(empty(f'mz{s}', wr, (1.47 * math.cos(math.radians(-38)), s * 1.47 * math.sin(math.radians(-38)), 0.05)))
    # tall swept dorsal fin so the silhouette is not a disc from above
    blade('fin', [(0.3, 0.0), (-0.9, 0.0), (-1.2, 0.85), (-0.7, 0.75)], 0.06, M['bronze'], root, loc=(0, 0.03, 0.2), rot=(math.pi / 2, 0, 0))
    H['rims'].append(Energy('finedge', [(0.25, 0, 0.22), (-0.7, 0, 0.95), (-1.2, 0, 1.05)], 0.03, root, nseg=3))
    H['orb'] = orb(root, (-0.4, 0, 0.25), 0.14, cage=True)
    H['thr'] = [lightning_thruster(root, -0.8, 0, -0.05, 0.13)]
    return root


def scen_halo(n):
    T = Vector((3.0, 0.8, 0))
    path = lambda t: (-7.0 + 3.0 * t, -2.2 + 2.6 * smooth(t, 0.0, 2.8) - 0.8 * smooth(t, 3.6, 5.5), 0)
    sim = Sim(path, lambda t: T, 3.0, 2.0, n)
    shots = [2.2, 2.45]
    return dict(T=T, path=path, sim=sim, shots=shots)


def upd_halo(C, t, fi, tgt, rr):
    ch = charge_env(t, C['shots'], 0.8, 0.3)
    for E in H['rims']:
        E.set(lambda s: 0.9 + ch * (2 + 14 * pulse(s, (t * 2.6) % 1.0, 0.18)))
    set_emit(M['core'], 5 + 20 * ch)
    tg = Vector(C['T']) + Vector((0, 0, 0.5))
    for j, s in enumerate(C['shots']):
        if 0 <= t - s < 0.2:
            for mz in H['mz']:
                m = world(mz, (0, 0, 0))
                C['fxw'].add_tube(jag(m, tg, 16, 0.12, random.Random(fi * 3 + j)), 0.02)
                C['fx'].add_tube(jag(m, tg, 12, 0.16, random.Random(fi * 7 + j)), 0.03)
            C['flash'].location = world(H['mz'][0], (0, 0, 0))
            C['flash'].data.energy = 600
            C['hitl'].location = tg
            C['hitl'].data.energy = 1500
            C['fxw'].add_sphere(tg, 0.4 + 0.3 * rr.random())
        if 0.2 <= t - s < 0.6:
            q = (t - s - 0.2) / 0.4
            C['fx'].add_ring((tg.x, tg.y, 0.06), 0.4 + 2.0 * q, 0.05 * (1 - q))
            set_emit(M['evein'], 2.5 + 30 * (1 - q))


BUILD.update(lumen=build_lumen, aegis=build_aegis, glider=build_glider, sunfall=build_sunfall, halo=build_halo)
SCEN.update(lumen=scen_lumen, aegis=scen_aegis, glider=scen_glider, sunfall=scen_sunfall, halo=scen_halo)
UPD.update(lumen=upd_lumen, aegis=upd_aegis, glider=upd_glider, sunfall=upd_sunfall, halo=upd_halo)
LABEL.update(
    lumen='Lumen · light tank · spiral lance',
    aegis='Aegis · heavy tank · four-core slug cannon',
    glider='Glider · hover tank · wingtip twin bolts',
    sunfall='Sunfall · artillery · thrown suns',
    halo='Halo · fighter · twin crescent lightning',
)
AIR.update(halo=3.2)
HOVER.update(lumen=0.55, aegis=0.7, glider=0.55, sunfall=0.65)

_m2 = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'arc_more2.py')
if os.path.exists(_m2):
    exec(open(_m2).read())
