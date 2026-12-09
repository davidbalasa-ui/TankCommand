# Fun edition ore and metal deposits. The game shrinks the 'OreGem' material's part as a site runs dry,
# so each deposit exports as ONE mesh with two materials: the rock and 'OreGem'. Exec'd after as_.py.
# The light inside the gems never moves the gems: bands of light rise slowly through them (a node
# wave here, the same wave in the game's OreGem shader).
DEPOSIT = set()


def gem_wave(m, lo, hi, k=2.4, speed=1.6):
    """Emission strength = lo + hi * band^2, band = 0.5 + 0.5 sin(k z + 0.7 x + 0.5 y - speed t)."""
    nt = m.node_tree
    b = nt.nodes['Principled BSDF']
    tc = nt.nodes.new('ShaderNodeTexCoord')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['Object'], sep.inputs[0])

    def op(kind, a, b_=None, v=None):
        n = nt.nodes.new('ShaderNodeMath')
        n.operation = kind
        for i, x in enumerate((a, b_)):
            if x is None:
                continue
            if isinstance(x, (int, float)):
                n.inputs[i].default_value = x
            else:
                nt.links.new(x, n.inputs[i])
        return n.outputs[0]
    tv = nt.nodes.new('ShaderNodeValue')
    tv.name = 'T'
    ph = op('ADD', op('ADD', op('MULTIPLY', sep.outputs['Z'], k), op('MULTIPLY', sep.outputs['X'], 0.7)), op('MULTIPLY', sep.outputs['Y'], 0.5))
    ph = op('SUBTRACT', ph, op('MULTIPLY', tv.outputs[0], speed))
    band = op('ADD', op('MULTIPLY', op('SINE', ph), 0.5), 0.5)
    s = op('ADD', op('MULTIPLY', op('MULTIPLY', band, band), hi), lo)
    nt.links.new(s, b.inputs['Emission Strength'])
    H['waveT'] = H.get('waveT', []) + [tv]


def crystal(root, r, L, loc, tilt, yaw, m, verts=6, spin=0.0):
    """A faceted crystal: a slightly tapering prism capped by a pyramid tip, leaning out at `tilt`."""
    e = empty('xtal', root, loc)
    e.rotation_euler = (0, tilt, yaw)
    pl = L * 0.72
    cone('xp', r, r * 0.86, pl, (0, 0, pl / 2), m, e, verts=verts, rot=(0, 0, spin))
    cone('xt', r * 0.86, 0.0, L - pl, (0, 0, pl + (L - pl) / 2), m, e, verts=verts, rot=(0, 0, spin))
    return e


def dep_rock(root, rng, m, R=2.6, slabs=11, boulders=7):
    """A cracked, upthrust bed: a low cratered mound, a ring of tilted strata slabs, scattered boulders."""
    flat(lathe('bed', [(0.0, 0.0), (0.0, R), (0.18, R * 0.93), (0.42, R * 0.62), (0.5, R * 0.34), (0.32, R * 0.2), (0.3, 0.0)], m, root, seg=11,
               rot=(0, -math.pi / 2, 0)))
    for k in range(slabs):
        a = 2 * math.pi * k / slabs + rng.uniform(-0.18, 0.18)
        L = rng.uniform(0.7, 1.25)
        rr = R * rng.uniform(0.72, 0.9)
        # two stacked strata per slab: the upper one smaller and pushed outward
        for j in range(2):
            block('slab', (L * (1 - 0.3 * j), rng.uniform(0.45, 0.75) * (1 - 0.25 * j), rng.uniform(0.18, 0.3)),
                  ((rr + 0.12 * j) * math.cos(a), (rr + 0.12 * j) * math.sin(a), 0.22 + 0.2 * j), m, root,
                  taper_top=(0.75, 0.8), bevel=0.03, rot=(rng.uniform(-0.25, 0.25), rng.uniform(-0.55, -0.25) - 0.15 * j, a + math.pi / 2))
    for k in range(boulders):
        a = rng.uniform(0, 2 * math.pi)
        d = R * rng.uniform(0.95, 1.12)
        s = rng.uniform(0.18, 0.34)
        flat(sphere('boulder', s, (d * math.cos(a), d * math.sin(a), s * 0.35), m, root, sub=1, scale=(1.2, 0.9, 0.7)))


def build_n_ore():
    root = empty('root')
    rng = random.Random(501)
    rock = mat('OreDepositFunMat', (0.07, 0.04, 0.08), 0.1, 0.75)
    H['gem'] = mat('OreGem', (0.95, 0.2, 0.6), 0.1, 0.12, (1.0, 0.15, 0.55), 1.1)
    dep_rock(root, rng, rock)
    # the crown: one tall heart crystal, a ring of big ones bursting outward, smaller ones at their feet
    crystal(root, 0.42, 2.7, (0, 0, 0.25), 0.05, 0.0, H['gem'], spin=0.3)
    for k in range(8):
        a = 2 * math.pi * k / 8 + rng.uniform(-0.15, 0.15)
        d = rng.uniform(0.45, 0.85)
        L = rng.uniform(1.4, 2.1) * (1.1 - 0.3 * d)
        crystal(root, rng.uniform(0.2, 0.3), L, (d * math.cos(a), d * math.sin(a), 0.3), 0.25 + 0.35 * d, a, H['gem'], spin=rng.random())
    for k in range(12):
        a = 2 * math.pi * k / 12 + rng.uniform(-0.2, 0.2)
        d = rng.uniform(1.1, 1.75)
        crystal(root, rng.uniform(0.1, 0.16), rng.uniform(0.55, 1.0), (d * math.cos(a), d * math.sin(a), 0.42 - 0.1 * d), 0.35 + 0.25 * rng.random(), a,
                H['gem'], verts=5, spin=rng.random())
    return root


def build_n_metal():
    root = empty('root')
    rng = random.Random(511)
    rock = mat('OreDepositFunMat', (0.04, 0.05, 0.08), 0.3, 0.6)
    H['gem'] = mat('OreGem', (0.3, 0.55, 0.9), 0.85, 0.25, (0.15, 0.5, 1.0), 0.9)
    dep_rock(root, rng, rock, slabs=10, boulders=8)
    # a geode of hexagonal metal columns: tight basalt-like stacks, flat-topped, stepping down outward
    for k in range(19):
        if k == 0:
            d, a = 0.0, 0.0
        elif k < 7:
            d, a = 0.5, 2 * math.pi * (k - 1) / 6
        else:
            d, a = 0.98, 2 * math.pi * (k - 7) / 12 + 0.26
        d += rng.uniform(-0.05, 0.05)
        hgt = (2.2 - 1.2 * d) * rng.uniform(0.55, 1.15)
        e = empty('col', root, (d * math.cos(a), d * math.sin(a), 0.25))
        e.rotation_euler = (0, 0.22 * d + rng.uniform(-0.06, 0.06), a)
        r = rng.uniform(0.2, 0.27)
        cone('colp', r, r * 0.94, hgt, (0, 0, hgt / 2), H['gem'], e, verts=6, rot=(0, 0, 0.5))
        # a sharp slanted cut on top so each column reads as cleaved metal, not a pill
        cone('colc', r * 0.94, r * 0.5, 0.07, (0, 0, hgt + 0.035), H['gem'], e, verts=6, rot=(rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3), 0.5))
    # a few fallen ingot bars lying out on the bed
    for k in range(4):
        a = 2 * math.pi * k / 4 + 0.5 + rng.uniform(-0.2, 0.2)
        d = rng.uniform(1.45, 1.75)
        block('bar', (0.7, 0.24, 0.18), (d * math.cos(a), d * math.sin(a), 0.32), H['gem'], root, taper_top=(0.8, 0.75), bevel=0.03,
              rot=(0, rng.uniform(-0.25, 0.1), a + math.pi / 2 + rng.uniform(-0.4, 0.4)))
    return root


def upd_dep(C, t, fi, tgt, rr):
    if 'waveT' not in H:
        if UNIT == 'n_ore':
            gem_wave(H['gem'], 0.6, 5.0, k=2.2, speed=1.6)
        else:
            gem_wave(H['gem'], 0.5, 4.0, k=2.6, speed=1.2)
    for tv in H['waveT']:
        tv.outputs[0].default_value = t


for _k, _b, _l in (('n_ore', build_n_ore, 'Ore field · magenta crystal crown'), ('n_metal', build_n_metal, 'Metal field · glowing metal columns')):
    BUILD[_k] = _b
    UPD[_k] = upd_dep
    SCEN[_k] = scen_static
    LABEL[_k] = _l
    HOVER[_k] = 0.0
    STRUCT.add(_k)
    DEPOSIT.add(_k)

_f2 = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fun2.py')
if os.path.exists(_f2):
    exec(open(_f2).read())
