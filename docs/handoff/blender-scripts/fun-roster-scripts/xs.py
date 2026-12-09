# Fun edition Xylos structures (they replace the human buildings). Exec'd after mh.py.
# Ground is z = 0; each building sits on a roughly square footprint about 4 units across.


def scen_static(n):
    T = Vector((40.0, 40.0, 0))
    path = lambda t: (0, 0, 0)
    sim = Sim(path, lambda t: T, 1.0, 1.0, n)
    return dict(T=T, path=path, sim=sim, shots=[], prop=lambda: prop_root('none', (40, 40, -5)))


def xs_base(root, R=1.9, h=0.35, rng=None, plates=10):
    """Shared foot: a low faceted mound with a ring of overlapping shard plates and ground veins."""
    flat(lathe('mound', [(0.0, 0.0), (0.0, R), (h * 0.6, R * 0.92), (h, R * 0.6), (h, 0.0)], M['dark'], root, seg=10, rot=(0, -math.pi / 2, 0)))
    glows = GlowSet()
    for k in range(plates):
        a = 2 * math.pi * k / plates + rng.uniform(-0.1, 0.1)
        L = 0.9 + 0.3 * rng.random()
        b = block('foot', (L, 0.16, 0.05), (R * 0.95 * math.cos(a), R * 0.95 * math.sin(a), 0.18), M['bronze'], root, taper_top=(0.6, 1.0), wedge=L * 0.25, bevel=0.01,
                  rot=(0, -0.55, a + math.pi))
        if k % 2 == 0:
            gm = mat(f'fg{k}', (0.35, 0.02, 0.8), 0.0, 0.3, GOLD, 1.3)
            block('footg', (L * 0.8, 0.02, 0.012), (0, 0.07, 0.03), gm, b, bevel=0)
            glows.parts.append((gm, k / plates))
    veins = []
    # radial roots: jagged glowing tendrils crawling out from the mound into the ground
    for k in range(7):
        a = 2 * math.pi * k / 7 + rng.uniform(-0.2, 0.2)
        pts = []
        for j in range(6):
            r = R * 0.35 + (R * 1.05 - R * 0.35) * j / 5
            aa = a + 0.12 * math.sin(j * 1.7 + k)
            z = h + 0.02 if r < R * 0.6 else 0.03 + h * max(0.0, 1 - (r - R * 0.6) / (R * 0.4))
            pts.append((r * math.cos(aa), r * math.sin(aa), z))
        veins.append(Energy('gv', pts, 0.05 * (1.0 if k % 2 else 0.7), root, nseg=4, base=1.3))
    return glows, veins


# ------------------------------------------------------------ Landing pad: a crater ringed by claw ribs
def build_x_s_pad():
    root = empty('root')
    rng = random.Random(301)
    H['glow'], H['veins'] = xs_base(root, 2.1, 0.25, rng, plates=12)
    lathe('dish', [(0.0, 0.0), (0.0, 1.45), (0.32, 1.4), (0.2, 0.6), (0.12, 0.0)], M['silver'], root, seg=12, loc=(0, 0, 0.05), rot=(0, -math.pi / 2, 0))
    H['ring'] = [Energy('pr', ring_pts(r, 0.3 + 0.02 * k, 20), 0.04, root, nseg=6, base=1.6) for k, r in enumerate((0.55, 1.05))]
    # six claw ribs arching in over the pad like a ribcage
    for k in range(6):
        a = 2 * math.pi * k / 6
        c, s_ = math.cos(a), math.sin(a)
        pts = [(1.85 * c, 1.85 * s_, 0.1), (2.0 * c, 2.0 * s_, 0.9), (1.65 * c, 1.65 * s_, 1.6), (1.15 * c, 1.15 * s_, 1.75)]
        tube('rib', pts, [0.16, 0.13, 0.08, 0.0], M['bronze'], root, sides=5)
        H['veins'].append(Energy('rv', [(x * 1.03, y * 1.03, z + 0.06) for x, y, z in pts[:3]], 0.03, root, nseg=4, base=1.3))
    sc = empty('ScannerPivot', root, (0, 0, 0.35))
    H['scan'] = sc
    flat(cone('beacon', 0.18, 0.0, 0.7, (0, 0, 0.35), M['core'], sc, verts=5))
    return root


def upd_x_s_pad(C, t, fi, tgt, rr):
    H['scan'].rotation_euler.z = t * 1.2
    xpulse(H['veins'], t, 0.6, speed=0.8)
    H['glow'].set(lambda s: 1.3 + 4 * pulse(s, (t * 0.5) % 1.0, 0.15))
    for k, E in enumerate(H['ring']):
        E.set(lambda s: 1.6 + 6 * pulse((t * 0.9 + 0.5 * k) % 1.0, 0.5, 0.15))


# ------------------------------------------------------------ Metal station: a pumping tick that stabs the ground
def build_x_s_metal():
    root = empty('root')
    rng = random.Random(311)
    H['glow'], H['veins'] = xs_base(root, 1.9, 0.3, rng)
    flat(lathe('body', [(-1.2, 0.0), (-1.1, 0.65), (-0.3, 0.95), (0.6, 0.8), (1.1, 0.0)], M['dark'], root, seg=7, sz=0.9, loc=(-0.3, 0, 0.35)))
    for s in (-1, 1):
        H['veins'].append(shard_row(root, -1.3, 0.6, 5, lambda x, s=s: s * 0.75, lambda x, y: 0.8, rng, s, size=(0.6, 0.13, 0.035), sweep=40, lift=0.6))
    # four braced legs splayed out
    for k in range(4):
        a = math.pi / 4 + k * math.pi / 2
        c, s_ = math.cos(a), math.sin(a)
        tube('leg', [(0.5 * c - 0.3, 0.5 * s_, 0.6), (1.3 * c - 0.3, 1.3 * s_, 1.1), (1.75 * c - 0.3, 1.75 * s_, 0.0)], [0.12, 0.09, 0.0], M['bronze'], root, sides=4)
    # the pump: a heavy piston spike in a rib collar at the front; FanPivot slides it up and down
    collar = empty('Collar', root, (0.9, 0, 0.0))
    for k in range(5):
        a = 2 * math.pi * k / 5
        tube('collar', [(0.6 * math.cos(a), 0.6 * math.sin(a), 0.0), (0.5 * math.cos(a), 0.5 * math.sin(a), 1.7), (0.25 * math.cos(a), 0.25 * math.sin(a), 2.2)], [0.12, 0.09, 0.0], M['bronze'], collar, sides=3)
    pv = empty('FanPivot', root, (0.9, 0, 0.0))
    H['pump'] = pv
    flat(cone('piston', 0.32, 0.0, 2.4, (0, 0, 1.0), M['silver'], pv, verts=6, rot=(math.pi, 0, 0)))
    tube('pcap', [(0, 0, 2.2), (0, 0, 2.7)], [0.42, 0.25], M['dark'], pv, sides=6)
    H['pm'] = mat('pumpg', (0.4, 0.05, 0.8), 0.0, 0.3, (0.55, 0.08, 1.0), 1.0)
    tube('pseam', [(0.16, 0, 0.0), (0.24, 0, 1.6)], 0.035, H['pm'], pv, sides=3)
    H['sacm'] = mat('sacg', (0.4, 0.05, 0.8), 0.0, 0.3, (0.55, 0.08, 1.0), 1.0)
    H['sac'] = empty('Sac', root, (-1.0, 0, 1.0))
    flat(lathe('sacs', [(-0.6, 0.0), (-0.45, 0.45), (0.2, 0.55), (0.6, 0.0)], M['dark'], H['sac'], seg=6, sz=0.8))
    for k in range(3):
        x = -0.3 + 0.3 * k
        tube('sacr', [(x, 0.5 * math.cos(v), 0.4 * math.sin(v)) for v in [math.radians(d) for d in range(-20, 201, 30)]], 0.045, H['sacm'], H['sac'], sides=3)
    return root


def upd_x_s_metal(C, t, fi, tgt, rr):
    p = (t / 1.1) % 1.0
    # slow lift, held, then a hard stab down
    y = 0.6 * smooth(p, 0.0, 0.6) if p < 0.8 else 0.6 * (1 - smooth(p, 0.8, 0.86))
    H['pump'].location.z = y
    hit = 1.0 if 0.86 <= p < 0.95 else 0.0
    set_emit(H['pm'], 1 + 3 * smooth(p, 0.3, 0.8) + 12 * hit)
    set_emit(H['sacm'], 1 + 6 * pulse(p, 0.95, 0.08))
    H['sac'].scale = (1, 1 + 0.12 * pulse(p, 0.97, 0.06), 1 + 0.12 * pulse(p, 0.97, 0.06))
    xpulse(H['veins'], t, 0.5 + 0.5 * hit, speed=0.9)
    if hit:
        g = world(C['root'], (0.9, 0, 0.05))
        C['fx'].add_ring((g.x, g.y, 0.05), 0.3 + 1.2 * (p - 0.86) / 0.09, 0.05)


# ------------------------------------------------------------ Turret: armoured hive bulb with an electric lance
def build_x_s_turret():
    root = empty('root')
    rng = random.Random(321)
    H['glow'], H['veins'] = xs_base(root, 1.8, 0.35, rng)
    flat(lathe('bulb', [(-0.9, 0.0), (-0.7, 0.85), (0.2, 1.05), (0.8, 0.7), (0.95, 0.0)], M['dark'], root, seg=8, loc=(0, 0, 1.15), rot=(0, -math.pi / 2, 0)))
    for k in range(4):
        a = math.pi / 4 + k * math.pi / 2
        tube('brace', [(1.6 * math.cos(a), 1.6 * math.sin(a), 0.1), (1.05 * math.cos(a), 1.05 * math.sin(a), 1.1), (0.6 * math.cos(a), 0.6 * math.sin(a), 1.9)], [0.14, 0.11, 0.0], M['bronze'], root, sides=4)
    piv = empty('TurretPivot', root, (0, 0, 2.15))
    H['tur'] = piv
    block('head', (2.0, 1.4, 0.6), (0.1, 0, 0.1), M['silver'], piv, taper_top=(0.7, 0.6), wedge=0.4)
    for s in (-1, 1):
        H['veins'].append(shard_row(piv, -0.8, 0.6, 4, lambda x, s=s: s * 0.6, lambda x, y: 0.2, rng, s, size=(0.55, 0.12, 0.035), sweep=35, lift=0.55))
        tube('prong', [(0.6, s * 0.35, 0.15), (1.6, s * 0.3, 0.2), (2.4, s * 0.12, 0.15)], [0.1, 0.07, 0.0], M['bronze'], piv, sides=4)
    H['lance'] = Energy('lance', [(0.5, 0, 0.3), (1.5, 0, 0.3), (2.3, 0, 0.2)], 0.05, piv, nseg=6, base=1.5)
    return root


def upd_x_s_turret(C, t, fi, tgt, rr):
    H['tur'].rotation_euler.z = 0.6 * math.sin(t * 0.5)
    ch = (t % 2.0) / 2.0
    H['lance'].set(lambda s: 1.5 + 12 * ch * pulse(s, ch, 0.25))
    xpulse(H['veins'], t, ch)


# ------------------------------------------------------------ Radar: a giant eye on a stalk inside a cage of ribs
def build_x_s_radar():
    root = empty('root')
    rng = random.Random(331)
    H['glow'], H['veins'] = xs_base(root, 1.6, 0.3, rng, plates=8)
    tube('stalk', [(0, 0, 0.3), (0.15, 0, 1.4), (0, 0, 2.6)], [0.35, 0.22, 0.25], M['dark'], root, sides=6)
    for k in range(4):
        a = 2 * math.pi * k / 4 + 0.4
        c, s_ = math.cos(a), math.sin(a)
        tube('cage', [(1.4 * c, 1.4 * s_, 0.1), (1.3 * c, 1.3 * s_, 1.8), (0.9 * c, 0.9 * s_, 3.2), (0.3 * c, 0.3 * s_, 3.75)], [0.14, 0.11, 0.08, 0.0], M['bronze'], root, sides=4)
    piv = empty('TurretPivot', root, (0, 0, 2.9))
    H['tur'] = piv
    flat(lathe('lid', [(-0.55, 0.0), (-0.45, 0.45), (0.2, 0.55), (0.55, 0.3), (0.6, 0.0)], M['silver'], piv, seg=8, rot=(0, 0, 0)))
    H['eyem'] = mat('eye', (0.6, 0.2, 1.0), 0.0, 0.2, (0.7, 0.15, 1.0), 4.0)
    sphere('eye', 0.36, (0.38, 0, 0.0), H['eyem'], piv, sub=2, scale=(0.6, 1, 1))
    sphere('pupil', 0.16, (0.55, 0, 0.0), M['dark'], piv, sub=1, scale=(0.4, 0.5, 1.3))
    return root


def upd_x_s_radar(C, t, fi, tgt, rr):
    # a slow sweep, a pause, then a snap to a new direction: it is looking, not spinning
    seg = int(t / 1.6)
    u = (t / 1.6) % 1.0
    a0 = random.Random(seg).uniform(-2.5, 2.5)
    a1 = random.Random(seg + 1).uniform(-2.5, 2.5)
    H['tur'].rotation_euler.z = a0 + (a1 - a0) * smooth(u, 0.75, 0.85)
    set_emit(H['eyem'], 4 + 10 * pulse(u, 0.86, 0.05))
    xpulse(H['veins'], t, 0.6, speed=0.7)
    if 0.85 <= u < 0.98:
        o = world(C['root'], (0, 0, 0.1))
        q = (u - 0.85) / 0.13
        C['fx'].add_ring((o.x, o.y, 0.05), 0.5 + 3.5 * q, 0.04 * (1 - q), n=24)


# ------------------------------------------------------------ Lab: a glowing crystal brain
def build_x_s_lab():
    root = empty('root')
    rng = random.Random(341)
    H['glow'], H['veins'] = xs_base(root, 2.0, 0.35, rng, plates=12)
    H['brainm'] = mat('brain', (0.05, 0.01, 0.1), 0.3, 0.35, (0.5, 0.08, 1.0), 0.15)
    for s in (-1, 1):
        flat(lathe('lobe', [(-1.0, 0.0), (-0.9, 0.55), (-0.2, 0.8), (0.6, 0.7), (1.0, 0.0)], H['brainm'], root, seg=7, sy=0.75, sz=1.1, loc=(0, s * 0.45, 0.35)))
    vein_tree('bv', root, (-1.0, 0), 0.0, 2.2, lambda x, y: 0.35 + 1.0 * math.sqrt(max(0.0, 1 - (x / 1.05) ** 2 - ((abs(y) - 0.45) / 0.65) ** 2)) * 0.85, rng, r=0.06, out=H['veins'], bounds=(-1.0, 1.0, -0.9, 0.9))
    # crystal spires growing out of it
    H['spires'] = []
    for k in range(7):
        a = rng.uniform(0, 2 * math.pi)
        d = rng.uniform(0.3, 0.9)
        hgt = rng.uniform(0.8, 1.6)
        gm = mat(f'sp{k}', (0.5, 0.1, 0.9), 0.1, 0.15, (0.6, 0.1, 1.0), 1.0)
        flat(cone('spire', 0.16, 0.0, hgt, (d * math.cos(a), d * math.sin(a), 1.0 + hgt / 2), gm, root, verts=5, rot=(rng.uniform(-0.35, 0.35), rng.uniform(-0.35, 0.35), 0)))
        H['spires'].append(gm)
    pv = empty('CrownPivot', root, (0, 0, 2.7))
    H['crown'] = pv
    for k in range(3):
        a = 2 * math.pi * k / 3
        flat(cone('orbit', 0.1, 0.0, 0.45, (0.75 * math.cos(a), 0.75 * math.sin(a), 0), H['spires'][k], pv, verts=4))
    return root


def upd_x_s_lab(C, t, fi, tgt, rr):
    H['crown'].rotation_euler.z = t * 0.9
    think = 0.5 + 0.5 * math.sin(t * 3.1)
    set_emit(H['brainm'], 0.15 + 0.6 * think)
    for k, gm in enumerate(H['spires']):
        set_emit(gm, 1 + 8 * pulse((t * 0.7 + k / 7) % 1.0, 0.5, 0.08))
    xpulse(H['veins'], t, 0.8, speed=1.5)


# ------------------------------------------------------------ Air base: a ribbed hangar mouth with a landing tongue
def build_x_s_air():
    root = empty('root')
    rng = random.Random(351)
    H['glow'], H['veins'] = xs_base(root, 2.0, 0.25, rng, plates=10)
    # a hood of ribs arching over a long tongue, open toward +X
    for k in range(5):
        x = -1.2 + 0.55 * k
        r = 1.25 - 0.12 * k
        pts = [(x, -r, 0.1)] + [(x - 0.15 * math.sin(math.radians(a)), r * math.cos(math.radians(a)) * -1, 0.1 + r * 1.1 * math.sin(math.radians(a))) for a in range(20, 161, 35)] + [(x, r, 0.1)]
        tube('hood', pts, 0.12 - 0.01 * k, M['bronze'], root, sides=4)
        H['veins'].append(Energy('hv', [(px, py * 0.97, pz - 0.04) for px, py, pz in pts[1:-1]], 0.03, root, nseg=4, base=1.3))
    block('tongue', (3.6, 1.1, 0.12), (0.4, 0, 0.3), M['silver'], root, taper_top=(0.95, 0.9), wedge=0.3, bevel=0.03)
    H['lane'] = [Energy('ln', [(-1.2, s * 0.35, 0.38), (2.0, s * 0.3, 0.38)], 0.03, root, nseg=8, base=1.0) for s in (-1, 1)]
    pv = empty('DishPivot', root, (-1.5, 0, 1.55))
    H['dish'] = pv
    for k in range(3):
        a = 2 * math.pi * k / 3
        tube('frond', [(0, 0, 0), (0.45 * math.cos(a), 0.45 * math.sin(a), 0.5), (0.7 * math.cos(a), 0.7 * math.sin(a), 0.4)], [0.06, 0.04, 0.0], M['bronze'], pv, sides=3)
    return root


def upd_x_s_air(C, t, fi, tgt, rr):
    H['dish'].rotation_euler.z = t * 0.8
    w = (t * 1.2) % 1.0
    for E in H['lane']:
        E.set(lambda s: 1.0 + 8 * pulse(s, w, 0.1))
    xpulse(H['veins'], t, 0.5, speed=0.9)


# ------------------------------------------------------------ Missile battery: a mound with a back of quills
def build_x_s_missile():
    root = empty('root')
    rng = random.Random(361)
    H['glow'], H['veins'] = xs_base(root, 1.9, 0.3, rng)
    flat(lathe('hump', [(-1.3, 0.0), (-1.1, 0.7), (-0.2, 1.0), (0.8, 0.8), (1.3, 0.0)], M['dark'], root, seg=8, sz=0.9, loc=(0, 0, 0.3)))
    piv = empty('TurretPivot', root, (0, 0, 1.0))
    H['tur'] = piv
    H['quills'] = []
    for row in range(3):
        for k in range(4):
            x = -0.7 + 0.45 * k
            y = (row - 1) * 0.42
            q = empty(f'Quill{row}{k}', piv, (x, y, 0.1 - 0.08 * abs(row - 1)))
            q.rotation_euler = (-(row - 1) * 0.35, -0.55, 0)
            flat(cone('quill', 0.09, 0.0, 1.4, (0, 0, 0.7), M['bronze'], q, verts=4))
            gm = mat(f'qg{row}{k}', (0.4, 0.05, 0.8), 0.0, 0.3, (0.55, 0.08, 1.0), 1.0)
            tube('qseam', [(0.06, 0, 0.1), (0.03, 0, 1.2)], 0.022, gm, q, sides=3)
            H['quills'].append((q, gm, row * 4 + k))
    return root


def upd_x_s_missile(C, t, fi, tgt, rr):
    H['tur'].rotation_euler.z = 0.4 * math.sin(t * 0.4)
    cyc = (t % 3.0)
    for q, gm, i in H['quills']:
        fire_at = 1.6 + 0.08 * i
        ch = smooth(cyc, 0.3, 1.6)
        set_emit(gm, 1 + 8 * ch * pulse((t * 2 + i / 12) % 1.0, 0.5, 0.2) + 20 * (1.0 if 0 <= cyc - fire_at < 0.06 else 0.0))
    xpulse(H['veins'], t, smooth(cyc, 0.3, 1.6))


_XS = dict(x_s_pad=(build_x_s_pad, upd_x_s_pad, 'Hive landing pad · claw-ribbed crater'),
           x_s_metal=(build_x_s_metal, upd_x_s_metal, 'Metal station · stabbing pump'),
           x_s_turret=(build_x_s_turret, upd_x_s_turret, 'Defence turret · electric lance'),
           x_s_radar=(build_x_s_radar, upd_x_s_radar, 'Radar · the watching eye'),
           x_s_lab=(build_x_s_lab, upd_x_s_lab, 'Lab · crystal brain'),
           x_s_air=(build_x_s_air, upd_x_s_air, 'Air base · ribbed hangar mouth'),
           x_s_missile=(build_x_s_missile, upd_x_s_missile, 'Missile battery · quill mound'))
for _k, (_b, _u, _l) in _XS.items():
    BUILD[_k] = _b
    UPD[_k] = _u
    SCEN[_k] = scen_static
    LABEL[_k] = _l
    HOVER[_k] = 0.0
    STRUCT.add(_k)

_as = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'as_.py')
if os.path.exists(_as):
    exec(open(_as).read())
