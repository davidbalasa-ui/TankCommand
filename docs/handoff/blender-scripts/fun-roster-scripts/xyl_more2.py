# Xylos new units: Shade (scout), Razor (fighter), Brood (bomber), Lash (missile tank),
# Leech (miner), Coil (tug), Suture (repair), Gaze (radar). exec'd from xyl_more.py.


def xwedge(name, parent, L, W, Hh, loc, m=None):
    return block(name, (L, W, Hh), loc, m or M['silver'], parent, taper_top=(0.7, 0.55), wedge=L * 0.2)


# ------------------------------------------------------------ Shade (scout)
def build_x_shade():
    root = empty('root')
    rng = random.Random(61)
    for s in (-1, 1):
        xwedge('pontoon', root, 2.6, 0.38, 0.28, (0, s * 0.42, 0))
        flat(cone('spike', 0.12, 0.0, 0.7, (1.6, s * 0.42, 0.0), M['bronze'], root, verts=4, rot=(0, math.pi / 2, 0)))
        block('fin', (0.7, 0.05, 0.45), (-1.0, s * 0.42, 0.3), M['bronze'], root, taper_top=(0.3, 1), bevel=0.01, rot=(s * 0.4, 0, 0))
    block('bridge', (0.9, 0.9, 0.12), (-0.2, 0, 0.1), M['bronze'], root)
    H['veins'] = []
    for s in (-1, 1):
        H['veins'].append(Energy('sv', [(-1.2 + 0.25 * i, s * (0.42 + 0.05 * math.sin(i * 1.7)), 0.17) for i in range(11)], 0.05, root, nseg=4, base=1.3))
        hook = [(1.0, 0.55), (0.3, 0.7), (-0.6, 0.85), (-1.4, 1.05), (-1.75, 0.75), (-1.45, 0.8), (-0.7, 0.62), (0.2, 0.52)]
        blade('hook', [(x, s * y) for x, y in hook], 0.06, M['bronze'], root, loc=(0, 0, 0.12), rot=(s * -0.18, 0, 0))
        hg = GlowSet()
        gm = mat(f'hkg{s}', (0.35, 0.02, 0.8), 0.0, 0.3, GOLD, 1.3)
        tube('hookg', [(0.9, s * 0.6, 0.17), (0.0, s * 0.76, 0.2), (-0.9, s * 0.95, 0.24), (-1.55, s * 0.95, 0.25)], 0.03, gm, root, sides=3)
        hg.parts.append((gm, 0.5))
        H['veins'].append(hg)
        vein_tree('sb', root, (-0.6, s * 0.1), s * 0.6, 0.9, lambda x, y: 0.17, rng, r=0.04, out=H['veins'], bounds=(-0.65, 0.25, -0.45, 0.45))
    H['core'] = sphere('core', 0.15, (-0.2, 0, 0.25), M['core'], root, sub=1)
    piv = empty('TurretPivot', root, (0.4, 0, 0.2))
    H['piv'] = piv
    H['prongs'] = [emitter_prong('needle', piv, (0, 0, 0), (1.5, 0, 0.0), 0.06)]
    H['mz'] = [empty('mz', piv, (1.55, 0, 0))]
    H['thr'] = xthr(root, [(-0.6, 0.42), (-0.6, -0.42), (0.6, 0.42), (0.6, -0.42)], -0.2)
    return root


def scen_x_shade(n):
    T = Vector((9.5, 3.5, 0))
    path = lambda t: (-4.5 + 2.6 * t, -1.0 + 2.6 * math.sin(0.65 * t), 0)
    sim = Sim(path, lambda t: T if t > 0.5 else Vector(path(t + 1)), 4.5, 2.6, n)
    shots = [2.2, 2.35, 2.5, 4.2, 4.35, 4.5]

    def sched(C, fs):
        for s in shots:
            fs(int(s * FPS))
            m = world(H['mz'][0], (0, 0, 0))
            tg = T + Vector((random.uniform(-.2, .2), random.uniform(-.2, .2), 0.5))
            C['projectiles'].append((s, 'bolt', m, tg, (tg - m).length / 26))
    return dict(T=T, path=path, sim=sim, shots=shots, sched=sched)


def upd_x_shade(C, t, fi, tgt, rr):
    ch = charge_env(t, C['shots'], 0.6, 0.4)
    xpulse(H['veins'], t, ch, speed=3)
    for E in H['prongs']:
        E.set(lambda s: 1.5 + 14 * ch * pulse(s, (t * 4) % 1.0, 0.3) + 3 * ch)
    set_emit(M['core'], 5 + 15 * ch)
    for s in C['shots']:
        if 0 <= t - s < 0.06:
            m = world(H['mz'][0], (0, 0, 0))
            muzzle_fx(C, m, (m - world(H['piv'], (0, 0, 0))).normalized(), rr, 0.8)


# ------------------------------------------------------------ Razor (fighter)
def build_x_razor():
    root = empty('root')
    block('spine', (2.6, 0.35, 0.3), (0, 0, 0), M['silver'], root, taper_top=(0.8, 0.6), wedge=0.4)
    flat(cone('nose', 0.18, 0.0, 0.9, (1.7, 0, 0), M['bronze'], root, verts=4, rot=(0, math.pi / 2, 0)))
    H['veins'] = []
    for s in (-1, 1):
        # forward-swept jagged blade wings
        w = [(0.3, 0.1), (1.1, 1.75), (0.55, 1.95), (0.15, 1.45), (-0.1, 1.55), (-0.35, 1.0), (-0.6, 1.05), (-0.7, 0.1)]
        blade('wing', [(x, s * y) for x, y in w], 0.06, M['silver'], root, loc=(-0.2, 0, 0.02), rot=(s * -0.12, 0, 0))
        H['veins'].append(Energy('rv', [(-0.6, s * 0.2, 0.08), (-0.1, s * 0.75, 0.12), (0.4, s * 1.25, 0.16), (0.65, s * 1.62, 0.2)], 0.05, root, nseg=4, base=1.3))
        block('tail', (0.8, 0.05, 0.5), (-1.1, s * 0.18, 0.3), M['bronze'], root, taper_top=(0.3, 1), bevel=0.01, rot=(s * 0.5, 0, 0))
        H['veins'].append(Energy('rv2', [(-0.4, s * 0.25, 0.08), (-0.35, s * 0.6, 0.1), (-0.15, s * 0.95, 0.12), (0.05, s * 1.3, 0.14)], 0.035, root, nseg=3, base=1.3))
        H['veins'].append(shard_row(root, -1.3, 0.5, 5, lambda x, s=s: s * 0.22, lambda x, y: 0.2, random.Random(7 + s), s, size=(0.55, 0.08, 0.03), sweep=18, lift=0.9))
    H['core'] = sphere('core', 0.16, (-0.3, 0, 0.22), M['core'], root, sub=1)
    H['mz'] = [empty(f'mz{s}', root, (0.75, s * 1.62, 0.15)) for s in (-1, 1)]
    H['thr'] = []
    return root


def scen_x_razor(n):
    def tpos(t):
        return Vector((7.0 + 0.8 * math.sin(t), 3.2 + 1.2 * math.sin(t * 0.7), 3.2))
    path = lambda t: (-4.0 + 2.4 * t - 0.8 * smooth(t, 2.2, 4.0) * (t - 2.2), -2.0 + 1.8 * math.sin(0.9 * t), 0)
    sim = Sim(path, tpos, 3.0, 3.0, n)
    return dict(T=tpos, path=path, sim=sim, shots=[2.3, 4.2], enemy_air=True, aim=True)


def upd_x_razor(C, t, fi, tgt, rr):
    ch = charge_env(t, C['shots'], 0.7, 0.4)
    xpulse(H['veins'], t, ch, speed=2.8)
    set_emit(M['core'], 5 + 18 * ch)
    for s in C['shots']:
        if 0 <= t - s < 0.35:
            q = (t - s) / 0.35
            for j, mz in enumerate(H['mz']):
                m = world(mz, (0, 0, 0))
                flick = 0.6 + 0.4 * math.sin(fi * 2.7 + j)
                C['fxw'].add_tube([m, tgt], 0.02 * flick)
                C['fx'].add_tube([m, tgt], 0.06 * flick * (1 - q))
            C['fxw'].add_sphere(tgt, 0.3 + 0.2 * rr.random())
            C['hitl'].location = tgt
            C['hitl'].data.energy = 1200 * (1 - q)
            set_emit(M['evein'], 2.5 + 30 * (1 - q))


# ------------------------------------------------------------ Brood (bomber)
def build_x_brood():
    root = empty('root')
    flat(lathe('sac', [(-1.6, 0.0), (-1.4, 0.6), (-0.6, 0.95), (0.4, 0.9), (1.1, 0.55), (1.5, 0.0)], M['dark'], root, seg=6, sz=0.75))
    rngb = random.Random(101)
    H['dorsal'] = GlowSet()
    for k in range(6):
        x = -1.2 + 0.45 * k
        h = 0.35 + 0.25 * math.sin(math.pi * k / 5)
        flat(cone('dspine', 0.12, 0.0, h, (x, 0, 0.68 + h * 0.4), M['bronze'], root, verts=4, rot=(0, -0.5, 0)))
    H['tend'] = []
    for k in range(5):
        a = 2 * math.pi * k / 5
        tj = empty(f'Tend{k}', root, (-0.9 + 0.1 * k, 0.45 * math.cos(a), -0.45))
        tube('tend', [(0, 0, 0), (-0.15, 0, -0.35), (-0.35, 0, -0.65)], [0.05, 0.035, 0.0], M['bronze'], tj, sides=3)
        H['tend'].append(tj)
    H['ribs'] = []
    for k in range(5):
        x = -1.1 + 0.5 * k
        r = 0.95 * math.sin(math.pi * (x + 1.6) / 3.1) + 0.05
        H['ribs'].append(Energy('rib', [(x, r * 1.03 * math.cos(a), r * 0.78 * math.sin(a)) for a in [math.radians(v) for v in range(-30, 211, 30)]], 0.06, root, nseg=3, base=0.8))
    for s in (-1, 1):
        blade('wing', [(x, s * y) for x, y in [(0.4, 0.5), (-0.3, 2.1), (-0.7, 2.0), (-0.5, 1.2), (-1.0, 0.6)]], 0.06, M['bronze'], root, loc=(0, 0, 0.1))
        H['ribs'].append(Energy('wv', [(0.2, s * 0.6, 0.16), (-0.3, s * 1.4, 0.16), (-0.5, s * 1.95, 0.16)], 0.045, root, nseg=3, base=1.3))
    for s in (-1, 1):
        H['ribs'].append(shard_row(root, -1.2, 0.4, 5, lambda x, s=s: s * (0.85 - 0.05 * x), lambda x, y: 0.2, rngb, s, size=(0.5, 0.1, 0.03), sweep=35, lift=0.6))
    H['eggs'] = []
    for k in range(4):
        gm = mat(f'egg{k}', (0.5, 0.1, 0.8), 0.0, 0.3, (0.6, 0.1, 1.0), 1.5)
        e = sphere('egg', 0.17, (-0.75 + 0.45 * k, 0, -0.62), gm, root, sub=1, scale=(1.2, 1, 1))
        H['eggs'].append((e, gm))
    H['core'] = sphere('core', 0.2, (0.6, 0, 0.6), M['core'], root, sub=1)
    H['thr'] = []
    return root


def scen_x_brood(n):
    T = Vector((3.0, 0.6, 0))
    path = lambda t: (-6.5 + 2.6 * t, -2.4 + 3.0 * smooth(t, 0.0, 3.0) - 0.4 * smooth(t, 3.6, 5.5), 0)
    sim = Sim(path, lambda t: Vector(path(t + 1)), 2.0, 1.2, n)
    return dict(T=T, path=path, sim=sim, shots=[2.75, 2.95, 3.15, 3.35])


def upd_x_brood(C, t, fi, tgt, rr):
    ch = smooth(t, 1.6, 2.7)
    for k, tj in enumerate(H['tend']):
        tj.rotation_euler = (0.35 * math.sin(t * 3.1 + k), 0.4 * math.sin(t * 2.3 + k * 1.3) - 0.3 * ch, 0)
    for k, E in enumerate(H['ribs']):
        E.set(lambda s: 1.3 + ch * (2 + 10 * pulse(k / 4, (t * 1.8) % 1.0, 0.2)))
    set_emit(M['core'], 5 + 15 * ch)
    for k, (e, gm) in enumerate(H['eggs']):
        s = C['shots'][k]
        set_emit(gm, 1.5 + 12 * ch * (0.7 + 0.3 * math.sin(t * 14 + k)))
        if t < s:
            e.hide_render = False
            continue
        e.hide_render = True
        dt = t - s
        if 'drop%d' % k not in H:
            H['drop%d' % k] = world(e, (0, 0, 0)).copy()
        p0 = H['drop%d' % k]
        z = p0.z - 4.9 * dt * dt
        tf = math.sqrt(max(0.01, (p0.z - 0.15) / 4.9))
        offs = [(-0.3, -0.2), (0.3, 0.25), (-0.1, 0.3), (0.25, -0.25)]
        gk = Vector(C['T']) + Vector((offs[k][0], offs[k][1], 0))
        if z > 0.15:
            u = dt / tf
            p = Vector((p0.x + (gk.x - p0.x) * u, p0.y + (gk.y - p0.y) * u, z))
            C['fxw'].add_sphere(p, 0.15)
            C['fx'].add_tube([p, p + Vector((-0.2, 0, 0.6))], 0.08, taper=lambda u: 1 - u)
        else:
            th = math.sqrt(max(0, (p0.z - 0.15) / 4.9))
            q = (dt - th) / 0.5
            if 0 <= q <= 1:
                g = Vector((gk.x, gk.y, 0.1))
                C['fxw'].add_sphere(g + Vector((0, 0, 0.3)), 0.6 * (1 - q) + 0.01)
                C['fx'].add_ring((g.x, g.y, 0.06), 0.4 + 2.2 * q, 0.06 * (1 - q))
                for j in range(5):
                    d = Vector((rr.uniform(-1, 1), rr.uniform(-1, 1), rr.uniform(0.3, 1))).normalized()
                    C['fx'].add_tube([g + d * (0.2 + q), g + d * (0.5 + 1.6 * q)], 0.04 * (1 - q))
                C['hitl'].location = g + Vector((0, 0, 0.6))
                C['hitl'].data.energy = 1100 * (1 - q)
                set_emit(M['evein'], 2.5 + 20 * (1 - q))


# ------------------------------------------------------------ Lash (missile tank)
def build_x_lash():
    root = empty('root')
    rng = random.Random(71)
    block('hull', (2.8, 1.6, 0.45), (0, 0, 0), M['silver'], root, taper_top=(0.8, 0.7), wedge=0.35)
    block('keel', (2.4, 1.2, 0.25), (0, 0, -0.3), M['bronze'], root, taper_top=(1.15, 1.2))
    H['veins'] = []
    for s in (-1, 1):
        vein_tree('lv', root, (1.1, s * 0.2), math.pi + s * 0.3, 2.2, lambda x, y: 0.24, rng, r=0.06, out=H['veins'], bounds=(-1.2, 1.1, -0.65, 0.65))
        H['veins'].append(shard_row(root, -1.3, 1.0, 6, lambda x, s=s: s * 0.8, lambda x, y: 0.15, rng, s, size=(0.6, 0.13, 0.035), sweep=30, lift=0.5))
    piv = empty('TurretPivot', root, (-0.3, 0, 0.25))
    H['piv'] = piv
    block('rack', (1.2, 1.1, 0.2), (0, 0, 0.05), M['bronze'], piv, taper_top=(0.8, 0.8))
    H['quills'] = []
    for i in range(6):
        x = -0.35 + 0.35 * (i % 3)
        y = 0.28 if i < 3 else -0.28
        q = empty(f'Quill{i}', piv, (x, y, 0.15))
        q.rotation_euler = (-0.65 * (1 if y > 0 else -1), -0.4, 0)
        gm = mat(f'q{i}', (0.4, 0.05, 0.8), 0.0, 0.3, (0.55, 0.08, 1.0), 1.3)
        tube('quill', [(0, 0, 0), (0, 0, 0.6), (0, 0, 0.9)], [0.08, 0.06, 0.0], M['silver'], q, sides=4)
        tube('qv', [(0.05, 0, 0.05), (0.05, 0, 0.75)], 0.03, gm, q, sides=3)
        H['quills'].append((q, gm))
    H['thr'] = xthr(root, [(-0.8, 0.5), (-0.8, -0.5), (0.8, 0.5), (0.8, -0.5)], -0.46)
    return root


def scen_x_lash(n):
    T = Vector((7.0, 3.4, 0))
    path = lambda t: (-3.0 + 1.6 * min(t, 1.8) + 0.8 * max(0, t - 4.4), -1.6 + 1.2 * smooth(t, 0.3, 1.8), 0)
    sim = Sim(path, lambda t: T if t > 0.4 else Vector((5, -1.6, 0)), 2.0, 1.3, n)
    shots = [2.6, 2.75, 2.9, 3.05, 3.2, 3.35]

    def sched(C, fs):
        for j, s in enumerate(shots):
            fs(int(s * FPS))
            m = world(H['quills'][j][0], (0, 0, 0.9))
            tg = T + Vector((0.3 * (j % 3 - 1), 0.3 * (j // 3 - 0.5), 0.4))
            C['projectiles'].append((s, 'missile', m, tg, 1.0))
    return dict(T=T, path=path, sim=sim, shots=shots, sched=sched)


def upd_x_lash(C, t, fi, tgt, rr):
    ch = smooth(t, 1.5, 2.6) * (1 - smooth(t, 3.4, 3.8))
    xpulse(H['veins'], t, ch)
    for j, (q, gm) in enumerate(H['quills']):
        s = C['shots'][j]
        lit = smooth(t, 1.6 + 0.15 * j, 1.8 + 0.15 * j)
        gone = smooth(t, s, s + 0.05) * (1 - smooth(t, 4.2 + 0.1 * j, 4.8 + 0.1 * j))
        q.scale = (1, 1, max(0.05, 1 - gone))
        set_emit(gm, 1.3 + 14 * lit * (1 - gone))
        if 0 <= t - s < 0.06:
            muzzle_fx(C, world(q, (0, 0, 0.8)), Vector((0, 0, 1)), rr, 0.8)


# ------------------------------------------------------------ Leech (miner)
def build_x_leech():
    root = empty('root')
    rng = random.Random(81)
    block('hull', (2.4, 1.7, 0.5), (0, 0, 0), M['silver'], root, taper_top=(0.75, 0.7))
    # swollen ore sac: a faceted bladder with glowing ribs that fill as it drinks
    H['sac'] = empty('Sac', root, (-0.55, 0, 0.3))
    flat(lathe('sac', [(-0.75, 0.0), (-0.6, 0.4), (-0.1, 0.62), (0.4, 0.5), (0.65, 0.0)], M['bronze'], H['sac'], seg=6, sz=0.85))
    H['sacm'] = mat('sacg', (0.4, 0.05, 0.8), 0.0, 0.3, (0.55, 0.08, 1.0), 0.5)
    for k in range(4):
        x = -0.45 + 0.3 * k
        r = 0.62 * math.sin(math.pi * (x + 0.75) / 1.4) + 0.03
        tube('sacrib', [(x, r * 1.02 * math.cos(a), r * 0.87 * math.sin(a)) for a in [math.radians(v) for v in range(-10, 191, 25)]], 0.045, H['sacm'], H['sac'], sides=3)
    for s in (-1, 1):
        for k in range(3):
            if k == 0:
                # forward grappling hooks: thick, raised, curling in toward the ore
                tube('hook', [(0.7, s * 0.7, 0.05), (1.1, s * 1.3, 0.5), (1.7, s * 1.25, 0.35), (1.9, s * 0.85, -0.05)], [0.13, 0.11, 0.08, 0.0], M['bronze'], root, sides=5)
                continue
            tube('leg', [(0.6 - 0.6 * k, s * 0.7, 0.0), (0.7 - 0.6 * k, s * 1.3, 0.3), (0.6 - 0.6 * k, s * 1.6, -0.5)], [0.06, 0.05, 0.0], M['bronze'], root, sides=4)
    H['veins'] = []
    vein_tree('lv', root, (-1.0, 0), 0.0, 2.0, lambda x, y: 0.27, rng, r=0.06, out=H['veins'], bounds=(-1.1, 1.0, -0.7, 0.7))
    for s in (-1, 1):
        H['veins'].append(shard_row(root, -1.1, 0.8, 5, lambda x, s=s: s * 0.85, lambda x, y: 0.2, rng, s, size=(0.5, 0.12, 0.035), sweep=35, lift=0.5))
    # segmented proboscis that stabs the ore
    pro = empty('Proboscis', root, (1.1, 0, 0.15))
    H['pro'] = pro
    H['proE'] = []
    par = pro
    H['proj'] = []
    for k in range(5):
        j = empty(f'P{k}', par, (0.28 if k else 0, 0, 0))
        tube('pseg', [(0, 0, 0), (0.28, 0, 0)], [0.11 - 0.015 * k, 0.1 - 0.015 * k], M['silver'], j, sides=5)
        gm = mat(f'pg{k}', (0.4, 0.05, 0.8), 0.0, 0.3, (0.55, 0.08, 1.0), 1.0)
        tube('pring', ring_pts(0.11 - 0.015 * k, 0, 8), 0.025, gm, j, sides=3).rotation_euler.y = math.pi / 2
        H['proE'].append(gm)
        H['proj'].append(j)
        par = j
    H['tip'] = empty('tip', par, (0.35, 0, 0))
    flat(cone('stab', 0.07, 0.0, 0.25, (0.4, 0, 0), M['bronze'], par, verts=4, rot=(0, math.pi / 2, 0)))
    H['thr'] = xthr(root, [(-0.6, 0.0), (0.6, 0.0)], -0.3)
    return root


def scen_x_leech(n):
    T = Vector((4.4, 1.4, 0))
    path = lambda t: (-3.2 + 2.2 * min(t, 2.6) - 0.3 * smooth(t, 4.7, 5.5), -1.0 + 2.0 * smooth(t, 0.0, 2.6), 0)
    sim = Sim(path, lambda t: T, 2.0, 1.4, n)
    return dict(T=T, path=path, sim=sim, shots=[], prop=lambda: crystal_cluster((T.x, T.y, 0)))


def upd_x_leech(C, t, fi, tgt, rr):
    reach = smooth(t, 2.3, 2.8) * (1 - smooth(t, 4.5, 5.0))
    for k, j in enumerate(H['proj']):
        j.rotation_euler.y = (0.35 if k == 0 else 0.1) * reach - 0.15 * (1 - reach) * (1 if k == 0 else 0) + 0.05 * math.sin(t * 6 + k) * reach
    suck = smooth(t, 2.8, 3.0) * (1 - smooth(t, 4.4, 4.6))
    for k, gm in enumerate(H['proE']):
        s = k / 4
        set_emit(gm, 1 + 14 * suck * pulse(s, 1 - (t * 2.2) % 1.0, 0.25))
    xpulse(H['veins'], t, suck, speed=1.5)
    set_emit(H['sacm'], 0.5 + 6 * smooth(t, 2.9, 4.5))
    fill = smooth(t, 2.9, 4.5)
    gulp = 0.05 * math.sin(t * 9) * fill
    H['sac'].scale = (1 + 0.15 * fill + gulp, 1 + 0.25 * fill + gulp, 1 + 0.3 * fill + gulp)
    for k, c in enumerate(H['crystals']):
        sc = 1 - 0.6 * smooth(t, 2.9 + 0.22 * k, 3.4 + 0.22 * k)
        c.scale = (sc,) * 3
    set_emit(H['orem'], 2.5 - 1.5 * smooth(t, 3.0, 4.5))
    if suck > 0.2:
        tip = world(H['tip'], (0, 0, 0))
        for k in range(3):
            d = Vector((rr.uniform(-1, 1), rr.uniform(-1, 1), rr.uniform(0, 1))).normalized()
            C['fx'].add_tube([tip + d * 0.5, tip + d * 0.15], 0.02)


# ------------------------------------------------------------ Coil (tug)
def build_x_coil():
    root = empty('root')
    rng = random.Random(91)
    block('hull', (3.4, 1.4, 0.35), (0, 0, 0), M['silver'], root, taper_top=(0.9, 0.75), wedge=0.3)
    block('keel', (3.0, 1.0, 0.25), (0, 0, -0.25), M['bronze'], root, taper_top=(1.15, 1.3))
    H['veins'] = []
    for s in (-1, 1):
        vein_tree('cv', root, (-1.5, s * 0.5), -s * 0.1, 3.0, lambda x, y: 0.19, rng, r=0.055, out=H['veins'], bounds=(-1.6, 1.5, -0.6, 0.6))
        H['veins'].append(shard_row(root, -1.6, 1.2, 7, lambda x, s=s: s * 0.72, lambda x, y: 0.08, rng, s, size=(0.6, 0.12, 0.03), sweep=28, lift=0.45))
    H['coils'] = []
    for k, x in enumerate((-0.95, 0.0, 0.85)):
        c = empty(f'Coil{k}', root, (x, 0, 0.2))
        rc = (0.38, 0.28, 0.2)[k]
        pts = [(rc * math.cos(a * 2.4), rc * math.sin(a * 2.4), 0.05 * a) for a in [i * 0.4 for i in range(24)]]
        gm = mat(f'cg{k}', (0.4, 0.05, 0.8), 0.0, 0.3, (0.55, 0.08, 1.0), 1.3)
        tube('coil', pts, 0.05, gm, c, sides=4)
        flat(cone('pylon', 0.2, 0.06, 0.55, (0, 0, 0.27), M['bronze'], c, verts=5))
        flat(cone('cap', rc + 0.05, 0.0, 0.18, (0, 0, 0.6), M['silver'], c, verts=5))
        H['coils'].append((c, gm))
    H['thr'] = xthr(root, [(-1.1, 0.4), (-1.1, -0.4), (1.1, 0.4), (1.1, -0.4)], -0.4)
    return root


def scen_x_coil(n):
    T = Vector((2.0, 0.6, 0))
    path = lambda t: (-3.5 + 2.2 * min(t, 2.5) + 1.6 * max(0, t - 3.6), -1.2 + 1.8 * smooth(t, 0.0, 2.5) + 0.9 * max(0, t - 3.6), 0)
    sim = Sim(path, lambda t: Vector(path(t + 1)), 2.0, 1.2, n)
    return dict(T=T, path=path, sim=sim, shots=[], prop=lambda: cargo_prop((T.x, T.y, 0)))


def upd_x_coil(C, t, fi, tgt, rr):
    grab = smooth(t, 2.5, 3.0)
    lift = smooth(t, 2.9, 3.6)
    for k, (c, gm) in enumerate(H['coils']):
        c.scale = (1, 1, 1 + 2.2 * grab * (1 - lift) + 1.4 * lift)
        c.rotation_euler.z = t * 3 * grab
        set_emit(gm, 1.3 + 4 * grab)
    xpulse(H['veins'], t, grab)
    cr = H['crate']
    if t >= 2.5:
        top = world(C['root'], (0, 0, 1.4 * lift + 0.3))
        cr.location = Vector(C['T']).lerp(top, lift)
        cr.rotation_euler.z = C['root'].rotation_euler.z
        if grab > 0.3:
            for k, (c, gm) in enumerate(H['coils']):
                a = world(c, (0, 0, 0.8))
                C['fx'].add_tube(jag(a, cr.location + Vector((0, 0, 0.2)), 4, 0.08, rr), 0.015)


# ------------------------------------------------------------ Suture (repair)
def build_x_suture():
    root = empty('root')
    block('body', (1.4, 1.2, 0.5), (0, 0, 0.1), M['silver'], root, taper_top=(0.6, 0.6))
    H['core'] = sphere('core', 0.25, (0, 0, 0.5), M['core'], root, sub=1)
    block('abdomen', (1.3, 1.0, 0.6), (-0.9, 0, 0.35), M['bronze'], root, taper_top=(0.5, 0.5), rot=(0, 0.25, 0))
    for k in range(5):
        a = 2 * math.pi * k / 5
        flat(cone('spike', 0.08, 0.0, 0.5, (0.35 * math.cos(a), 0.35 * math.sin(a), 0.6), M['silver'], root, verts=4, rot=(0.5 * math.sin(a), -0.5 * math.cos(a), 0)))
    H['veins'] = []
    H['veins'].append(Energy('ab', [(-1.4, 0, 0.5), (-1.0, 0, 0.7), (-0.5, 0, 0.62), (-0.1, 0, 0.55)], 0.05, root, nseg=3, base=1.3))
    rngs = random.Random(131)
    for s in (-1, 1):
        H['veins'].append(shard_row(root, -1.5, -0.4, 4, lambda x, s=s: s * 0.35, lambda x, y: 0.55, rngs, s, size=(0.45, 0.1, 0.03), sweep=40, lift=0.9))
        vein_tree('sv', root, (-0.5, s * 0.1), s * 0.8, 0.9, lambda x, y: 0.37, rngs, r=0.04, out=H['veins'], bounds=(-0.6, 0.6, -0.55, 0.55))
    H['arms'] = []
    for k in range(4):
        a = math.pi / 4 + k * math.pi / 2
        arm = empty(f'Arm{k}', root, (0.5 * math.cos(a), 0.5 * math.sin(a), 0.3))
        arm.rotation_euler.z = a
        tube('arm', [(0, 0, 0), (0.7, 0, 0.5), (1.3, 0, 0.3), (1.6, 0, -0.5)], [0.08, 0.06, 0.05, 0.0], M['bronze'], arm, sides=4)
        H['veins'].append(Energy('av', [(0.05, 0, 0.08), (0.7, 0, 0.58), (1.3, 0, 0.38)], 0.04, arm, nseg=3, base=1.3))
        H['arms'].append((arm, empty(f'tip{k}', arm, (1.32, 0, 0.42))))
    H['thr'] = xthr(root, [(0, 0)], -0.2)
    return root


def scen_x_suture(n):
    T = Vector((4.4, 2.6, 0))
    path = lambda t: (-3.2 + 2.6 * min(t, 2.0), -1.0 + 0.9 * smooth(t, 0.0, 2.0), 0)
    sim = Sim(path, lambda t: T, 2.0, 1.4, n)
    return dict(T=T, path=path, sim=sim, shots=[], prop=lambda: ally_prop((T.x, T.y, 0)))


def upd_x_suture(C, t, fi, tgt, rr):
    rep = smooth(t, 1.9, 2.4)
    heal = smooth(t, 2.4, 5.0)
    xpulse(H['veins'], t, rep, speed=3)
    set_emit(M['core'], 5 + 15 * rep)
    set_emit(H['allym'], 0.2 + 4 * heal)
    a = Vector(C['T']) + Vector((0, 0, 0.75))
    for k, (arm, tip) in enumerate(H['arms']):
        arm.rotation_euler.y = -0.15 * rep * math.sin(t * 8 + k * 1.6)
        if rep > 0.2 and k < 3:
            p = world(tip, (0, 0, 0))
            # stitches: zig-zag thread that hops across the wound
            pts = []
            for i in range(9):
                u = i / 8
                q = p.lerp(a + Vector((0.3 * math.sin(t * 3 + k), 0.3 * math.cos(t * 3 + k), 0)), u)
                side = (1 if i % 2 else -1) * 0.12 * math.sin(math.pi * u)
                pts.append(q + Vector((side, -side, 0.1 * math.sin(math.pi * u))))
            C['fx'].add_tube(pts, 0.025 * rep)
            C['fxw'].add_tube(pts, 0.009 * rep)
    if rr.random() < (1 - heal):
        d = Vector((rr.uniform(-1, 1), rr.uniform(-1, 1), rr.uniform(0.2, 1))).normalized()
        C['fx'].add_tube(jag(a, a + d * 0.6, 3, 0.1, rr), 0.02)
    if heal > 0.05:
        C['fx'].add_ring((a.x, a.y, 0.1 + 1.2 * ((t * 0.8) % 1.0)), 1.1, 0.025 * rep, n=24)


# ------------------------------------------------------------ Gaze (radar unit)
def build_x_gaze():
    root = empty('root')
    block('hull', (2.2, 1.2, 0.4), (0, 0, 0), M['silver'], root, taper_top=(0.75, 0.65), wedge=0.3)
    rngg = random.Random(141)
    H['veins'] = []
    for s in (-1, 1):
        vein_tree('gv', root, (-1.0, s * 0.35), -s * 0.1, 2.0, lambda x, y: 0.21, rngg, r=0.05, out=H['veins'], bounds=(-1.0, 1.0, -0.5, 0.5))
        H['veins'].append(shard_row(root, -1.1, 0.7, 5, lambda x, s=s: s * 0.65, lambda x, y: 0.1, rngg, s, size=(0.5, 0.1, 0.03), sweep=30, lift=0.5))
    stalk = empty('Stalk', root, (-0.3, 0, 0.2))
    H['stalk'] = stalk
    H['stalkE'] = Energy('st', [(0.0, 0, 0.0), (0.1, 0, 0.6), (0.0, 0, 1.2), (0.15, 0, 1.6)], 0.07, stalk, nseg=4, base=1.3)
    tube('stalkb', [(0.0, 0, 0.0), (0.1, 0, 0.6), (0.0, 0, 1.2), (0.15, 0, 1.6)], [0.14, 0.11, 0.09, 0.08], M['bronze'], stalk, sides=5)
    head = empty('Eye', stalk, (0.15, 0, 1.85))
    H['head'] = head
    H['eyem'] = mat('eye', (0.9, 0.6, 1.0), 0.0, 0.2, (0.75, 0.3, 1.0), 2.0)
    sphere('eyeball', 0.35, (0, 0, 0), H['eyem'], head, sub=2)
    for s in (-1, 1):
        lid = empty(f'Lid{s}', head, (0, 0, 0))
        lid['side'] = s
        lathe('lid', [(-0.38, 0.0), (-0.3, 0.3), (0.0, 0.4), (0.3, 0.3), (0.38, 0.0)], M['silver'], lid, seg=8, a0=0 if s > 0 else math.pi, a1=math.pi if s > 0 else 2 * math.pi, rot=(0, 0, math.pi / 2))
        H.setdefault('lids', []).append(lid)
    H['thr'] = xthr(root, [(-0.6, 0.3), (-0.6, -0.3), (0.6, 0.0)], -0.25)
    return root


def scen_x_gaze(n):
    T = Vector((7.5, 4.5, 0))
    path = lambda t: (-3.0 + 1.9 * min(t, 1.8), -1.0 + 0.6 * smooth(t, 0.0, 1.8), 0)
    sim = Sim(path, lambda t: Vector(path(t + 1)), 1.5, 1.2, n)
    return dict(T=T, path=path, sim=sim, shots=[])


def upd_x_gaze(C, t, fi, tgt, rr):
    up = smooth(t, 1.6, 2.3)
    H['stalk'].scale = (1, 1, 0.5 + 0.5 * up)
    openl = smooth(t, 2.1, 2.5)
    for lid in H['lids']:
        lid.rotation_euler.x = lid['side'] * 0.9 * openl
    look = math.atan2(C['T'].y - C['root'].location.y, C['T'].x - C['root'].location.x) - C['root'].rotation_euler.z
    H['head'].rotation_euler.z = (0.9 * math.sin(t * 1.1)) * (1 - smooth(t, 3.2, 3.6)) + look * smooth(t, 3.2, 3.6)
    H['stalkE'].set(lambda s: 1.3 + 10 * up * pulse(s, (t * 1.6) % 1.0, 0.2))
    xpulse(H['veins'], t, up, speed=1.5)
    ping_t = [2.6, 3.9]
    blink = sum(math.exp(-((t - p) / 0.08) ** 2) for p in ping_t)
    set_emit(H['eyem'], 2 + 4 * openl + 25 * blink)
    o = world(H['head'], (0, 0, 0))
    reveal = 0.0
    dist = (Vector((C['T'].x, C['T'].y, 0)) - Vector((o.x, o.y, 0))).length
    for p in ping_t:
        k = (t - p) / 1.3
        if 0 <= k <= 1:
            R = 0.5 + 13 * k
            C['fx'].add_ring((o.x, o.y, 0.06), R, 0.06 * (1 - k), n=48)
            if abs(R - dist) < 1.2:
                reveal = max(reveal, 1 - abs(R - dist) / 1.2)
    # scanning gaze cone
    if openl > 0.5:
        a = H['head'].matrix_world.to_euler().z
        for k in (-1, 1):
            d = Vector((math.cos(a + 0.12 * k), math.sin(a + 0.12 * k), 0))
            C['fx'].add_tube([o, o + d * 7 + Vector((0, 0, -o.z + 0.1))], 0.006, taper=lambda s: 1 - s)
    seen = smooth(t, 2.6 + dist / 13 * 1.3 - 0.1, 2.6 + dist / 13 * 1.3 + 0.2)
    for ob in [C['enemy']] + list(C['enemy'].children_recursive):
        ob.hide_render = seen < 0.05
    set_emit(M['evein'], 2.5 + 30 * reveal)
    if seen > 0.05:
        e = Vector(C['T'])
        C['fx'].add_ring((e.x, e.y, 0.06), 1.3, 0.03 + 0.04 * reveal, n=20)


BUILD.update(x_shade=build_x_shade, x_razor=build_x_razor, x_brood=build_x_brood, x_lash=build_x_lash,
             x_leech=build_x_leech, x_coil=build_x_coil, x_suture=build_x_suture, x_gaze=build_x_gaze)
SCEN.update(x_shade=scen_x_shade, x_razor=scen_x_razor, x_brood=scen_x_brood, x_lash=scen_x_lash,
            x_leech=scen_x_leech, x_coil=scen_x_coil, x_suture=scen_x_suture, x_gaze=scen_x_gaze)
UPD.update(x_shade=upd_x_shade, x_razor=upd_x_razor, x_brood=upd_x_brood, x_lash=upd_x_lash,
           x_leech=upd_x_leech, x_coil=upd_x_coil, x_suture=upd_x_suture, x_gaze=upd_x_gaze)
LABEL.update(
    x_shade='Shade · scout · needle darts',
    x_razor='Razor · fighter · twin lasers',
    x_brood='Brood · bomber · living bombs',
    x_lash='Lash · missile tank · launched quills',
    x_leech='Leech · ore miner · draining proboscis',
    x_coil='Coil · cargo tug · coil lift',
    x_suture='Suture · repair · stitching threads',
    x_gaze='Gaze · radar · scanning eye',
)
AIR.update(x_razor=2.8, x_brood=3.2)
HOVER.update(x_shade=0.5, x_lash=0.7, x_leech=0.6, x_coil=0.6, x_suture=0.55, x_gaze=0.55)

_mh = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'mh.py')
if os.path.exists(_mh):
    exec(open(_mh).read())
