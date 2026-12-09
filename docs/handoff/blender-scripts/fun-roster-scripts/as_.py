# Fun edition Arcadian structures: dark gunmetal, gold-etched crescents, lightning. Exec'd after xs.py.
# (The Arcadian radar is the Oracle unit model, already in the game.)


def as_base(root, R=1.9, h=0.3):
    """Shared foot: a stepped gunmetal plinth with a gold-etched rim and crescent fins."""
    lathe('plinth', [(0.0, 0.0), (0.0, R), (h * 0.6, R), (h, R * 0.9), (h, 0.0)], M['dark'], root, seg=12, rot=(0, -math.pi / 2, 0))
    lathe('plate', [(0.0, 0.0), (0.0, R * 0.82), (0.08, R * 0.8), (0.08, 0.0)], M['silver'], root, seg=12, loc=(0, 0, h), rot=(0, -math.pi / 2, 0))
    rim = [Energy('rim', ring_pts(R * 0.84, h + 0.1, 24), 0.035, root, nseg=8, base=1.6)]
    for k in range(6):
        a = 2 * math.pi * k / 6 + math.pi / 6
        f = empty('Fin', root, (R * 0.98 * math.cos(a), R * 0.98 * math.sin(a), 0.0))
        f.rotation_euler = (math.pi / 2, 0, a + math.pi / 2)
        crescent_strip('fin', 0.7, 0.2, math.radians(10), math.radians(120), 7, 0.08, M['bronze'], f)
    return rim


# ------------------------------------------------------------ Landing pad: a gold ring cradle with lightning pylons
def build_a_s_pad():
    root = empty('root')
    H['rim'] = as_base(root, 2.1, 0.25)
    H['ring'] = [Energy('pr', ring_pts(r, 0.38, 24), 0.04, root, nseg=8, base=1.4) for r in (0.7, 1.25)]
    H['pyl'] = []
    for k in range(4):
        a = 2 * math.pi * k / 4 + math.pi / 4
        p = empty('Pylon', root, (1.65 * math.cos(a), 1.65 * math.sin(a), 0.3))
        p.rotation_euler = (math.pi / 2, 0, a + math.pi / 2)
        crescent_strip('pyl', 1.1, 0.24, math.radians(0), math.radians(95), 9, 0.12, M['silver'], p)
        tip = empty('ptip', root, (0.75 * math.cos(a), 0.75 * math.sin(a), 1.4))
        H['pyl'].append(tip)
    pv = empty('CrownPivot', root, (0, 0, 1.75))
    H['crown'] = pv
    crescent_strip('crown', 0.55, 0.14, 0, math.radians(300), 12, 0.06, M['gold'], pv)
    H['orb'] = orb(root, (0, 0, 1.75), 0.22, cage=False)
    return root


def upd_a_s_pad(C, t, fi, tgt, rr):
    H['crown'].rotation_euler.z = t * 1.4
    for k, E in enumerate(H['ring']):
        E.set(lambda s: 1.4 + 6 * pulse((t * 0.8 + 0.5 * k) % 1.0, 0.5, 0.12))
    for E in H['rim']:
        E.set(lambda s: 1.6 + 5 * pulse(s, (t * 0.5) % 1.0, 0.1))
    o = world(C['root'], (0, 0, 1.75))
    for k, tp in enumerate(H['pyl']):
        if (fi + 3 * k) % 6 < 3:
            C['fx'].add_tube(jag(world(tp, (0, 0, 0)), o, 6, 0.1, random.Random(fi * 7 + k)), 0.015)


# ------------------------------------------------------------ Metal station: a spinning gold cutter ring over a bore
def build_a_s_metal():
    root = empty('root')
    H['rim'] = as_base(root, 1.9, 0.3)
    prof = [(-1.1, 0.0), (-1.0, 0.55), (-0.3, 0.75), (0.6, 0.65), (1.0, 0.0)]
    hull_body('hull', prof, root, 1.0, 0.55, m=M['bronze'], loc=(-0.6, 0, 0.75))
    # bore tower: two crescent arms hold a vertical spinning ring that grinds the ground
    for s in (-1, 1):
        f = empty('Arm', root, (0.8, s * 0.55, 0.3))
        f.rotation_euler = (math.pi / 2, 0, 0)
        crescent_strip('arm', 1.3, 0.22, math.radians(20), math.radians(110), 8, 0.12, M['silver'], f)
    pv = empty('FanPivot', root, (0.9, 0, 1.15))
    H['ring'] = pv
    xz_ring('cut', 0.85, 0.08, M['silver'], pv, n=18)
    H['emb'] = mat('ember', (1, 0.4, 0.1), 0.0, 0.3, EMBER, 2.5)
    xz_ring('cutg', 0.7, 0.04, H['emb'], pv, n=18)
    for k in range(8):
        a = 2 * math.pi * k / 8
        tube('tooth', [(0.9 * math.cos(a), 0, 0.9 * math.sin(a)), (1.12 * math.cos(a + 0.2), 0, 1.12 * math.sin(a + 0.2))], [0.08, 0.0], M['gold'], pv, sides=3)
    H['veins'] = [Energy('mv', [(-1.1, s * 0.4, 1.0), (-0.3, s * 0.45, 1.3), (0.5, s * 0.4, 1.25)], 0.035, root, nseg=4, color=EMBER, base=2.0) for s in (-1, 1)]
    return root


def upd_a_s_metal(C, t, fi, tgt, rr):
    H['ring'].rotation_euler.y = -t * 5.0
    set_emit(H['emb'], 2.5 + 2 * math.sin(t * 8))
    for E in H['veins']:
        E.set(lambda s: 2 + 6 * pulse(s, 1 - (t * 1.2) % 1.0, 0.2))
    for E in H['rim']:
        E.set(lambda s: 1.6 + 3 * pulse(s, (t * 0.4) % 1.0, 0.1))
    g = world(C['root'], (0.9, 0, 0.3))
    for k in range(3):
        d = Vector((rr.uniform(-1, 1), rr.uniform(-1, 1), rr.uniform(0.3, 1.2))).normalized()
        C['fx'].add_tube([g + d * 0.1, g + d * rr.uniform(0.4, 0.8)], 0.016)


# ------------------------------------------------------------ Turret: crescent-horned lance on a tall plinth
def build_a_s_turret():
    root = empty('root')
    H['rim'] = as_base(root, 1.7, 0.35)
    lathe('col', [(-0.0, 0.0), (0.0, 0.7), (0.9, 0.5), (1.5, 0.6), (1.6, 0.0)], M['bronze'], root, seg=8, loc=(0, 0, 0.35), rot=(0, -math.pi / 2, 0))
    piv = empty('TurretPivot', root, (0, 0, 2.0))
    H['tur'] = piv
    hull_body('head', [(-0.9, 0.0), (-0.8, 0.45), (0.0, 0.6), (0.7, 0.45), (1.0, 0.0)], piv, 1.0, 0.5, m=M['silver'])
    for s in (-1, 1):
        h = empty('Horn', piv, (0.0, s * 0.45, 0.1))
        crescent_strip('horn', 1.6, 0.3, math.radians(-15), math.radians(55), 9, 0.1, M['bronze'], h, sy=s, loc=(-0.4, 0, 0))
    tube('lance', [(0.8, 0, 0.1), (2.6, 0, 0.1)], [0.1, 0.03], M['silver'], piv, sides=6)
    H['coils'] = [Energy('lc', [(0.9 + 0.12 * i, 0.12 * math.cos(i * 1.4), 0.1 + 0.12 * math.sin(i * 1.4)) for i in range(14)], 0.025, piv, nseg=5, base=1.5)]
    H['orb'] = orb(piv, (-0.4, 0, 0.5), 0.16, cage=True)
    return root


def upd_a_s_turret(C, t, fi, tgt, rr):
    H['tur'].rotation_euler.z = 0.7 * math.sin(t * 0.5)
    ch = (t % 2.2) / 2.2
    for E in H['coils']:
        E.set(lambda s: 1.5 + 14 * ch * pulse(s, ch, 0.2))
    for E in H['rim']:
        E.set(lambda s: 1.6 + 4 * ch)
    if ch > 0.95:
        piv = H['tur']
        a = world(piv, (2.6, 0, 0.1))
        b = world(piv, (6.0, 0, 0.0))
        C['fxw'].add_tube(jag(a, b, 10, 0.15, rr), 0.03)


# ------------------------------------------------------------ Lab: a golden orb held in nested crescent gimbals
def build_a_s_lab():
    root = empty('root')
    H['rim'] = as_base(root, 2.0, 0.35)
    lathe('dais', [(0.0, 0.0), (0.0, 1.1), (0.4, 1.0), (0.4, 0.0)], M['bronze'], root, seg=10, loc=(0, 0, 0.35), rot=(0, -math.pi / 2, 0))
    H['gim'] = []
    for k, (r, sp) in enumerate([(1.3, 0.6), (1.0, -0.9), (0.72, 1.3)]):
        g = empty('CrownPivot' if k == 0 else f'Gimbal{k}', root if k == 0 else H['gim'][-1][0], (0, 0, 1.75) if k == 0 else (0, 0, 0))
        crescent_strip('gim', r, 0.14, math.radians(-160), math.radians(160), 16, 0.07, M['silver'] if k != 1 else M['gold'], g)
        g.rotation_euler = (math.pi / 2 * (k % 2), 0.3 * k, 0)
        H['gim'].append((g, sp))
    H['orb'] = orb(root, (0, 0, 1.75), 0.42, cage=False)
    return root


def upd_a_s_lab(C, t, fi, tgt, rr):
    for k, (g, sp) in enumerate(H['gim']):
        if k == 0:
            g.rotation_euler.z = t * sp
        else:
            g.rotation_euler.y = 0.3 * k + t * sp
    set_emit(M['core'], 5 + 6 * (0.5 + 0.5 * math.sin(t * 2.4)))
    for E in H['rim']:
        E.set(lambda s: 1.6 + 4 * pulse(s, (t * 0.7) % 1.0, 0.12))


# ------------------------------------------------------------ Air base: a crescent hangar arch over a gold runway
def build_a_s_air():
    root = empty('root')
    H['rim'] = as_base(root, 2.1, 0.25)
    for k, x in enumerate((-1.0, -0.3, 0.4)):
        a = empty('Arch', root, (x, 0, 0.2))
        a.rotation_euler = (math.pi / 2, 0, math.pi / 2)
        crescent_strip('arch', 1.35 - 0.15 * k, 0.28, math.radians(-5), math.radians(185), 14, 0.18, M['silver'] if k % 2 == 0 else M['bronze'], a)
    tube('spine', [(-1.2, 0, 1.4), (0.5, 0, 1.15)], 0.08, M['bronze'], root, sides=5)
    H['lane'] = [Energy('ln', [(-1.4, s * 0.35, 0.36), (2.0, s * 0.35, 0.36)], 0.03, root, nseg=8, base=1.0) for s in (-1, 1)]
    pv = empty('TurretPivot', root, (-1.3, 0, 1.55))
    H['dish'] = pv
    crescent_strip('dish', 0.5, 0.16, math.radians(-120), math.radians(120), 10, 0.06, M['gold'], pv)
    return root


def upd_a_s_air(C, t, fi, tgt, rr):
    H['dish'].rotation_euler.z = t * 1.0
    w = (t * 1.2) % 1.0
    for E in H['lane']:
        E.set(lambda s: 1.0 + 8 * pulse(s, w, 0.1))
    for E in H['rim']:
        E.set(lambda s: 1.6 + 3 * pulse(s, w, 0.1))


# ------------------------------------------------------------ Missile battery: two crescent-cradled pod banks
def build_a_s_missile():
    root = empty('root')
    H['rim'] = as_base(root, 1.9, 0.3)
    lathe('col', [(-0.0, 0.0), (0.0, 0.6), (0.6, 0.45), (0.9, 0.5), (1.0, 0.0)], M['bronze'], root, seg=8, loc=(0, 0, 0.3), rot=(0, -math.pi / 2, 0))
    piv = empty('TurretPivot', root, (0, 0, 1.35))
    H['tur'] = piv
    H['pods'] = []
    for s in (-1, 1):
        c = empty('Cradle', piv, (0, s * 0.75, 0.0))
        c.rotation_euler = (math.pi / 2, 0, 0)
        crescent_strip('cradle', 0.75, 0.2, math.radians(200), math.radians(340), 9, 0.9, M['silver'], c)
        for k in range(3):
            y = s * (0.5 + 0.25 * k)
            gm = mat(f'pod{s}{k}', (1, 0.8, 0.4), 0.0, 0.2, GOLD, 1.0)
            tube('pod', [(-0.6, y, 0.25), (0.6, y, 0.45)], [0.11, 0.11], M['bronze'], piv, sides=6)
            sphere('podtip', 0.08, (0.62, y, 0.45), gm, piv, sub=1)
            H['pods'].append(gm)
    return root


def upd_a_s_missile(C, t, fi, tgt, rr):
    H['tur'].rotation_euler.z = 0.5 * math.sin(t * 0.45)
    cyc = t % 3.0
    for i, gm in enumerate(H['pods']):
        ch = smooth(cyc, 0.4, 1.6)
        fire = 1.0 if 0 <= cyc - (1.7 + 0.1 * i) < 0.07 else 0.0
        set_emit(gm, 1 + 6 * ch + 25 * fire)
    for E in H['rim']:
        E.set(lambda s: 1.6 + 4 * smooth(cyc, 0.4, 1.6))


_AS = dict(a_s_pad=(build_a_s_pad, upd_a_s_pad, 'Landing pad · lightning cradle'),
           a_s_metal=(build_a_s_metal, upd_a_s_metal, 'Metal station · cutter ring'),
           a_s_turret=(build_a_s_turret, upd_a_s_turret, 'Defence turret · crescent lance'),
           a_s_lab=(build_a_s_lab, upd_a_s_lab, 'Lab · gimballed sun orb'),
           a_s_air=(build_a_s_air, upd_a_s_air, 'Air base · crescent hangar'),
           a_s_missile=(build_a_s_missile, upd_a_s_missile, 'Missile battery · twin pod banks'))
for _k, (_b, _u, _l) in _AS.items():
    BUILD[_k] = _b
    UPD[_k] = _u
    SCEN[_k] = scen_static
    LABEL[_k] = _l
    HOVER[_k] = 0.0
    STRUCT.add(_k)

_dp = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'dep.py')
if os.path.exists(_dp):
    exec(open(_dp).read())
