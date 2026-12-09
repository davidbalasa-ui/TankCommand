# Miners and haulers, third pass (David 2026-12-03: "Miner and hauler need a massive rework").
# Exec'd at the end of xyl_more2.py; overrides sifter, ferrier, x_leech, x_coil.


def xz_ring(name, R, r, m, parent, n=16, loc=(0, 0, 0)):
    """Ring standing upright in the XZ plane (wheel facing sideways)."""
    pts = [(R * math.cos(2 * math.pi * i / n), 0, R * math.sin(2 * math.pi * i / n)) for i in range(n + 1)]
    ob = tube(name, pts, r, m, parent, sides=4)
    ob.location = loc
    return ob


def make_leg(root, hip, pts, radii, m, side, group):
    """A rigid leg hinged at the hip, so the game can swing it as one part."""
    e = empty('Leg', root, hip)
    tube('leg', [(x - hip[0], y - hip[1], z - hip[2]) for x, y, z in pts], radii, m, e, sides=4)
    e['side'] = side
    e['group'] = group
    H.setdefault('legs', []).append(e)
    return e


def gait(C, fi, legs, stride=0.75, swing=0.3, lift=0.4, hov=0.6):
    """Alternating tripod walk driven by distance actually travelled: feet plant and push back
    while the body moves, then lift and reach forward; standing still, the legs settle."""
    fr = C['sim'].frames
    d = 0.0
    for i in range(1, fi + 1):
        d += (fr[i]['pos'] - fr[i - 1]['pos']).length
    sp = (fr[min(fi + 1, len(fr) - 1)]['pos'] - fr[max(fi - 1, 0)]['pos']).length * FPS / 2
    mv = max(0.0, min(1.0, sp / 0.8))
    bob = 0.0
    for e in legs:
        s, g = e['side'], e['group']
        ph = (d / stride + 0.5 * g) % 1.0
        if ph < 0.6:
            u = ph / 0.6
            fwd = swing * (1 - 2 * u)            # planted: foot slides back as the body passes over it
            up = 0.0
        else:
            u = (ph - 0.6) / 0.4
            fwd = -swing + 2 * swing * (3 * u * u - 2 * u * u * u)
            up = lift * math.sin(math.pi * u)
        e.rotation_euler.z = -s * fwd * mv
        e.rotation_euler.x = s * up * mv
        bob += up
    # the body dips each time a tripod plants
    C['root'].location.z = hov - 0.03 * mv * abs(math.cos(2 * math.pi * d / stride))


# ------------------------------------------------------------ Sifter v3: crescent harvester
def build_sifter():
    root = empty('root')
    prof = [(-1.6, 0.0), (-1.45, 0.6), (-0.6, 0.85), (0.5, 0.8), (1.0, 0.55), (1.2, 0.0)]
    hull_body('hull', prof, root, 1.0, 0.5, m=M['bronze'])
    H['emb'] = mat('ember', (1, 0.4, 0.1), 0.0, 0.3, EMBER, 2.5)
    # giant upright cutter wheel at the nose: the unit's whole silhouette is "a wheel that eats rock"
    gr = empty('Grinder', root, (1.55, 0, 0.05))
    H['grind'] = gr
    xz_ring('rim', 0.78, 0.09, M['silver'], gr, n=18)
    xz_ring('rimg', 0.62, 0.05, H['emb'], gr, n=18)
    xz_ring('rimg2', 0.3, 0.04, H['emb'], gr, n=12)
    lathe('hub', [(-0.22, 0.0), (-0.22, 0.2), (0.22, 0.2), (0.22, 0.0)], M['dark'], gr, seg=8, rot=(math.pi / 2, 0, 0))
    for k in range(6):
        a = 2 * math.pi * k / 6
        tube('spoke', [(0.2 * math.cos(a), 0, 0.2 * math.sin(a)), (0.74 * math.cos(a), 0, 0.74 * math.sin(a))], 0.04, M['bronze'], gr, sides=3)
    for k in range(10):
        a = 2 * math.pi * k / 10
        # hooked teeth raked in the cutting direction
        p0 = (0.82 * math.cos(a), 0, 0.82 * math.sin(a))
        p1 = (1.08 * math.cos(a + 0.22), 0, 1.08 * math.sin(a + 0.22))
        tube('tooth', [p0, p1], [0.09, 0.0], M['gold'], gr, sides=3)
    # hood: a bronze crescent arching over the top of the wheel
    hood = empty('Hood', root, (1.55, 0, 0.05))
    hood.rotation_euler = (math.pi / 2, 0, 0)
    crescent_strip('hood', 1.12, 0.18, math.radians(20), math.radians(160), 10, 0.3, M['bronze'], hood)
    # axle arms from the hull to the hub
    for s in (-1, 1):
        tube('arm', [(0.6, s * 0.45, 0.25), (1.2, s * 0.4, 0.15), (1.55, s * 0.28, 0.05)], [0.12, 0.1, 0.08], M['silver'], root, sides=4)
    # tall ore silo on the back: fills with glowing ore as it mines
    lathe('silo', [(-0.05, 0.0), (0.0, 0.5), (0.5, 0.55), (0.95, 0.45), (1.1, 0.0)], M['silver'], root, seg=8, loc=(-0.75, 0, 0.3), rot=(0, -math.pi / 2, 0))
    H['hopm'] = mat('hopg', (1, 0.4, 0.7), 0.0, 0.2, (1.0, 0.25, 0.6), 0.5)
    xz = (-0.75, 0, 0.3)
    for z in (0.35, 0.7):
        tube('band', [(xz[0] + 0.56 * math.cos(2 * math.pi * i / 12), 0.56 * math.sin(2 * math.pi * i / 12), xz[2] + z) for i in range(13)], 0.045, H['hopm'], root, sides=3)
    H['silotop'] = sphere('hopg', 0.4, (xz[0], 0, xz[2] + 1.08), H['hopm'], root, sub=1, scale=(1, 1, 0.45))
    # four crescent ribs clutching the silo
    for k in range(4):
        a = math.pi / 4 + k * math.pi / 2
        c, s_ = math.cos(a), math.sin(a)
        tube('clutch', [(xz[0] + 0.45 * c, 0.45 * s_, 0.25), (xz[0] + 0.72 * c, 0.72 * s_, 0.75), (xz[0] + 0.55 * c, 0.55 * s_, 1.35)], [0.07, 0.06, 0.0], M['bronze'], root, sides=3)
    H['veins'] = []
    for s in (-1, 1):
        H['veins'].append(Energy('sv', [(1.3, s * 0.35, 0.12), (0.6, s * 0.5, 0.42), (-0.2, s * 0.55, 0.45), (-0.75 + 0.3, s * 0.45, 0.6)], 0.035, root, nseg=5, color=EMBER, base=2.0))
    # hover skids swept forward like stag jaws, framing the wheel from above
    H['jaws'] = []
    for s in (-1, 1):
        j = empty(f'Skid{s}', root, (0.0, 0, -0.15))
        pts = [(-1.5, s * 0.6, 0.1), (-0.8, s * 1.0, 0.0), (0.2, s * 1.15, 0.0), (1.2, s * 1.0, 0.0), (1.9, s * 0.62, 0.05), (2.15, s * 0.45, 0.2)]
        tube('skid', pts, [0.08, 0.13, 0.14, 0.12, 0.08, 0.0], M['silver'], j, sides=4)
        H['veins'].append(Energy('skg', [(x, y * 1.0, z + 0.12) for x, y, z in pts[1:5]], 0.03, j, nseg=4, color=EMBER, base=2.0))
        H['jaws'].append(j)
    H['thr'] = [lightning_thruster(root, x, y, -0.3, 0.2) for x, y in [(-1.1, 0.55), (-1.1, -0.55), (0.6, 0.5), (0.6, -0.5)]]
    return root


def upd_sifter(C, t, fi, tgt, rr):
    mine = smooth(t, 2.4, 2.8) * (1 - smooth(t, 4.5, 4.8))
    H['grind'].rotation_euler.y = -(t * 1.5 + 18 * max(0.0, t - 2.4) * mine + 2.0 * smooth(t, 2.4, 2.8))
    set_emit(H['emb'], 2.5 + 12 * mine)
    for E in H['veins']:
        E.set(lambda s: 2 + 9 * mine * pulse(s, (t * 1.6) % 1.0, 0.25))
    fill = smooth(t, 2.6, 4.6)
    set_emit(H['hopm'], 0.5 + 9 * fill + 3 * mine * (0.5 + 0.5 * math.sin(t * 12)))
    H['silotop'].scale = (1, 1, 1 + 0.5 * fill)
    for k, c in enumerate(H['crystals']):
        sc = 1 - 0.65 * smooth(t, 2.7 + 0.25 * k, 3.2 + 0.25 * k)
        c.scale = (sc,) * 3
    set_emit(H['orem'], 2.5 + 3 * mine)
    if mine > 0.3:
        bite = world(H['grind'], (0.75, 0, -0.35))
        top = world(C['root'], (-0.75, 0, 1.6))
        for k in range(5):
            u = ((t * 1.8) + k * 0.2) % 1.0
            p = bite.lerp(top, u) + Vector((0, 0, 1.0 * math.sin(math.pi * u)))
            C['fxw'].add_sphere(p, 0.06 + 0.03 * (k % 2))
        for k in range(5):
            d = Vector((rr.uniform(0.2, 1), rr.uniform(-1, 1), rr.uniform(0, 1.2))).normalized()
            C['fx'].add_tube([bite + d * 0.1, bite + d * rr.uniform(0.5, 1.0)], 0.018)


# ------------------------------------------------------------ Ferrier v3: arched sky crane
def build_ferrier():
    root = empty('root')
    H['emb'] = mat('ember', (1, 0.4, 0.1), 0.0, 0.3, EMBER, 2.5)
    H['rails'] = []
    # two tall crescent arches straddle the cargo: from above it reads as an open gate, not a pod
    for x in (-0.95, 0.95):
        a = empty(f'Arch{x}', root, (x, 0, -0.2))
        a.rotation_euler = (math.pi / 2, 0, math.pi / 2)
        crescent_strip('arch', 1.3, 0.34, math.radians(-8), math.radians(188), 14, 0.22, M['silver'], a)
        crescent_strip('archb', 1.3, 0.34, math.radians(-8), math.radians(188), 14, 0.26, M['bronze'], a, scale=0.94, loc=(0, 0, 0))
        H['rails'].append(Energy('ar', [(x, 1.18 * math.cos(math.radians(v)), -0.2 + 1.18 * math.sin(math.radians(v))) for v in range(-5, 186, 15)], 0.035, root, nseg=8, color=EMBER, base=2.0))
    # spine and keel rails tie the arches into a cradle
    tube('spine', [(-1.4, 0, 1.12), (0, 0, 1.2), (1.35, 0, 1.12)], 0.11, M['bronze'], root, sides=5)
    H['rails'].append(Energy('sp', [(-1.3, 0, 1.3), (0, 0, 1.38), (1.3, 0, 1.3)], 0.03, root, nseg=5, color=EMBER, base=2.0))
    for s in (-1, 1):
        tube('skid', [(-1.5, s * 1.28, -0.25), (0, s * 1.36, -0.28), (1.6, s * 1.25, -0.2), (1.9, s * 1.0, -0.05)], [0.09, 0.09, 0.07, 0.0], M['silver'], root, sides=4)
    # cockpit pod riding the spine, prow forward
    lathe('cab', [(-0.55, 0.0), (-0.45, 0.28), (0.25, 0.3), (0.7, 0.12), (0.85, 0.0)], M['bronze'], root, seg=8, sz=0.8, loc=(1.15, 0, 1.25))
    sphere('eye', 0.12, (1.7, 0, 1.32), M['core'], root, sub=1, scale=(1.4, 1, 0.7))
    for s in (-1, 1):
        blade('vane', [(0.4, 0), (-0.5, 0), (-0.9, s * 0.6), (-0.6, s * 0.55)], 0.05, M['silver'], root, loc=(-1.25, 0, 1.2))
    # lightning emitters on the inside of each arch grab the cargo
    H['emit'] = []
    H['claws'] = []
    for x in (-0.95, 0.95):
        for s in (-1, 1):
            gm = mat(f'lift{x}{s}', (1, 0.4, 0.1), 0.0, 0.3, EMBER, 2.0)
            p = (x * 0.92, s * 0.9, 0.55)
            sphere('lift', 0.1, p, gm, root, sub=1)
            H['emit'].append((gm, p))
    H['thr'] = [lightning_thruster(root, x, y, -0.3, 0.18) for x, y in [(-1.2, 1.3), (-1.2, -1.3), (1.2, 1.3), (1.2, -1.3)]]
    return root


def upd_ferrier(C, t, fi, tgt, rr):
    grab = smooth(t, 2.5, 3.0)
    lift = smooth(t, 2.9, 3.6)
    for E in H['rails']:
        E.set(lambda s: 2 + 10 * grab * pulse(s, (t * 2) % 1.0, 0.2) + 3 * grab)
    for gm, p in H['emit']:
        set_emit(gm, 2 + 20 * grab)
    cr = H['crate']
    if t >= 2.5:
        top = world(C['root'], (0, 0, -0.15))
        start = Vector(C['T'])
        cr.location = start.lerp(top, lift)
        cr.rotation_euler.z = C['root'].rotation_euler.z * lift
        cr.location.z += 0.05 * math.sin(t * 5) * lift
        set_emit(H['cargom'], 2 + 4 * grab)
        if grab > 0.3:
            b = cr.location + Vector((0, 0, 0.4))
            for k, (gm, p) in enumerate(H['emit']):
                a = world(C['root'], p)
                C['fx'].add_tube(jag(a, b, 5, 0.1, rr), 0.018)
                if k % 2 == fi % 2:
                    C['fxw'].add_tube(jag(a, b, 5, 0.05, random.Random(fi * 5 + k)), 0.008)


# ------------------------------------------------------------ Leech v3: hunched drill tick
def build_x_leech():
    root = empty('root')
    H['legs'] = []
    rng = random.Random(81)
    # hunched carapace: tall dome, highest behind the head, so it reads as a crouching tick
    flat(lathe('shell', [(-1.4, 0.0), (-1.3, 0.55), (-0.6, 0.85), (0.2, 0.8), (0.8, 0.55), (1.05, 0.0)], M['dark'], root, seg=7, sz=0.95, loc=(0, 0, 0.0)))
    block('belly', (2.2, 1.3, 0.3), (0, 0, -0.2), M['silver'], root, taper_top=(1.1, 1.1))
    H['veins'] = []
    for s in (-1, 1):
        H['veins'].append(shard_row(root, -1.2, 0.8, 6, lambda x, s=s: s * (0.82 - 0.1 * x * x), lambda x, y: 0.15, rng, s, size=(0.55, 0.13, 0.035), sweep=40, lift=0.55))
        H['veins'].append(shard_row(root, -1.0, 0.5, 5, lambda x, s=s: s * (0.55 - 0.08 * x * x), lambda x, y: 0.55, rng, s, size=(0.45, 0.11, 0.03), sweep=30, lift=0.45))
    vein_tree('lv', root, (-1.2, 0), 0.0, 2.2, lambda x, y: 0.82 - 0.3 * abs(y), rng, r=0.06, out=H['veins'], bounds=(-1.3, 1.0, -0.6, 0.6))
    for k in range(5):
        x = -1.0 + 0.45 * k
        flat(cone('dspine', 0.1, 0.0, 0.35 + 0.12 * math.sin(math.pi * k / 4), (x, 0, 0.82), M['bronze'], root, verts=4, rot=(0, -0.55, 0)))
    # ore sac: a swelling glowing bladder slung under the rear, visible from above as a glowing tail
    H['sac'] = empty('Sac', root, (-1.55, 0, 0.15))
    flat(lathe('sac', [(-0.6, 0.0), (-0.5, 0.42), (0.0, 0.55), (0.4, 0.4), (0.5, 0.0)], M['bronze'], H['sac'], seg=6, sz=0.8))
    H['sacm'] = mat('sacg', (0.4, 0.05, 0.8), 0.0, 0.3, (0.55, 0.08, 1.0), 0.5)
    for k in range(4):
        x = -0.4 + 0.25 * k
        r = 0.55 * math.sin(math.pi * (x + 0.6) / 1.1) + 0.03
        tube('sacrib', [(x, r * 1.03 * math.cos(a), r * 0.85 * math.sin(a)) for a in [math.radians(v) for v in range(-20, 201, 30)]], 0.045, H['sacm'], H['sac'], sides=3)
    # six heavy legs with high knees: spider silhouette from above
    for s in (-1, 1):
        for k, x in enumerate((0.7, 0.05, -0.7)):
            spread = (0.35, 0.0, -0.35)[k]
            g = (k + (0 if s > 0 else 1)) % 2      # tripods: front+rear on one side with the middle of the other
            make_leg(root, (x, s * 0.6, 0.0), [(x, s * 0.6, 0.0), (x + spread * 0.6, s * 1.25, 0.65), (x + spread * 1.2, s * 1.75, 0.2), (x + spread * 1.35, s * 1.85, -0.55)],
                     [0.11, 0.08, 0.05, 0.0], M['bronze'], s, g)
    # head plate and two giant scythe claws (mantis-style) that stab the ore
    block('head', (0.6, 0.9, 0.4), (1.05, 0, 0.1), M['silver'], root, taper_top=(0.7, 0.6), wedge=0.2)
    H['claws'] = []
    H['clawm'] = []
    for s in (-1, 1):
        sh = empty(f'Shoulder{s}', root, (0.9, s * 0.5, 0.45))
        sh['side'] = s
        # thick upper arm rising to a high elbow
        tube('upper', [(0, 0, 0), (0.2, 0, 0.5), (0.45, 0, 0.8)], [0.16, 0.13, 0.11], M['bronze'], sh, sides=5)
        flat(cone('elbowspike', 0.08, 0.0, 0.4, (0.35, 0, 1.05), M['bronze'], sh, verts=4, rot=(0, -0.5, 0)))
        # long curved scythe forearm down to a needle tip that hits the ground
        blade_pts = [(0.45, 0, 0.8), (0.95, 0, 0.55), (1.2, -s * 0.08, -0.2), (1.1, -s * 0.15, -1.05)]
        tube('scythe', blade_pts, [0.12, 0.1, 0.07, 0.0], M['silver'], sh, sides=4, flat=0.45)
        for k, (x, z) in enumerate([(0.9, 0.48), (1.12, 0.15), (1.2, -0.25)]):
            flat(cone('serr', 0.05, 0.0, 0.2, (x - 0.1, 0, z), M['dark'], sh, verts=3, rot=(0, -1.9 + 0.3 * k, 0)))
        gm = mat(f'clawg{s}', (0.4, 0.05, 0.8), 0.0, 0.3, (0.55, 0.08, 1.0), 1.0)
        tube('edge', [(0.5, 0, 0.88), (1.02, 0, 0.6), (1.28, -s * 0.08, -0.2), (1.13, -s * 0.15, -0.95)], 0.025, gm, sh, sides=3)
        tip = empty(f'ctip{s}', sh, (1.1, -s * 0.15, -1.05))
        H['claws'].append((sh, tip))
        H['clawm'].append(gm)
    for s in (-1, 1):
        tube('mandible', [(1.15, s * 0.25, 0.0), (1.45, s * 0.3, -0.1), (1.6, s * 0.12, -0.2)], [0.07, 0.05, 0.0], M['bronze'], root, sides=4)
    H['thr'] = xthr(root, [(-0.6, 0.0), (0.5, 0.0)], -0.35)
    return root


def leech_claw_angle(t, off):
    """One stab cycle (0.5 s): slow deliberate wind-up, a held beat at the top, then a near-instant strike."""
    p = (((t - 2.45) / 0.5) + off) % 1.0
    if p < 0.55:
        u = smooth(p, 0.0, 0.55)
        return -1.05 * u, p, False
    if p < 0.7:
        return -1.05 - 0.05 * smooth(p, 0.55, 0.7), p, False
    if p < 0.76:
        u = (p - 0.7) / 0.06
        return -1.1 * (1 - u * u), p, False
    return 0.0, p, p < 0.84


def upd_x_leech(C, t, fi, tgt, rr):
    gait(C, fi, H['legs'], stride=0.8, swing=0.28, lift=0.35)
    mine = smooth(t, 2.3, 2.5) * (1 - smooth(t, 4.55, 4.9))
    hit_any = False
    for k, (sh, tip) in enumerate(H['claws']):
        ang, p, hit = leech_claw_angle(t, 0.5 * k)
        idle = -0.75 + 0.04 * math.sin(t * 2.0 + k)   # folded mantis pose while travelling
        sh.rotation_euler.y = idle * (1 - mine) + ang * mine
        sh.rotation_euler.x = sh['side'] * 0.08 * mine
        strike = mine * (1.0 if 0.7 <= p < 0.9 else 0.0)
        set_emit(H['clawm'][k], 1.0 + 4 * mine * smooth(p, 0.3, 0.7) + 14 * strike)
        if hit and mine > 0.5:
            hit_any = True
            tp = world(tip, (0, 0, 0))
            g = Vector((tp.x, tp.y, 0.05))
            C['fxw'].add_sphere(g + Vector((0, 0, 0.1)), 0.25 + 0.15 * (1 - (p - 0.76) / 0.08))
            C['fx'].add_ring((g.x, g.y, 0.05), 0.25 + 1.4 * (p - 0.76) / 0.08, 0.05)
            r2 = random.Random(fi * 13 + k)
            for j in range(6):
                d = Vector((r2.uniform(-1, 1), r2.uniform(-1, 1), r2.uniform(0.6, 1.4))).normalized()
                C['fx'].add_tube([g + d * 0.15, g + d * r2.uniform(0.6, 1.1)], 0.022)
            C['hitl'].location = g + Vector((0, 0, 0.4))
            C['hitl'].data.energy = 900
        # on the recovery the claw drags a shard of ore back to the mouth
        if mine > 0.5 and 0.0 <= p < 0.4:
            tp = world(tip, (0, 0, 0))
            mouth = world(C['root'], (1.4, 0, 0.0))
            C['fxw'].add_sphere(tp.lerp(mouth, smooth(p, 0.0, 0.4)), 0.07)
    if not hit_any:
        C['hitl'].data.energy = 0
    xpulse(H['veins'], t, mine, speed=1.5)
    fill = smooth(t, 2.6, 4.6)
    set_emit(H['sacm'], 0.5 + 7 * fill)
    gulp = 0.06 * math.sin(t * 12.566) * fill
    H['sac'].scale = (1 + 0.2 * fill + gulp, 1 + 0.35 * fill + gulp, 1 + 0.4 * fill + gulp)
    for k, c in enumerate(H['crystals']):
        sc = 1 - 0.65 * smooth(t, 2.6 + 0.28 * k, 2.8 + 0.28 * k)
        c.scale = (sc,) * 3
    set_emit(H['orem'], 2.5 - 1.5 * smooth(t, 2.8, 4.5))


# ------------------------------------------------------------ Coil v3: pincer crab hauler
def build_x_coil():
    root = empty('root')
    H['legs'] = []
    H['grips'] = []
    rng = random.Random(91)
    block('hull', (2.4, 1.9, 0.35), (-0.2, 0, 0), M['dark'], root, taper_top=(0.8, 0.7), wedge=0.25)
    block('keel', (2.0, 1.3, 0.25), (-0.2, 0, -0.25), M['silver'], root, taper_top=(1.15, 1.2))
    H['veins'] = []
    for s in (-1, 1):
        H['veins'].append(shard_row(root, -1.3, 0.8, 6, lambda x, s=s: s * 0.95, lambda x, y: 0.1, rng, s, size=(0.6, 0.13, 0.035), sweep=40, lift=0.5))
    vein_tree('cv', root, (-1.3, 0), 0.0, 2.2, lambda x, y: 0.2, rng, r=0.055, out=H['veins'], bounds=(-1.4, 0.9, -0.8, 0.8))
    # cargo cradle on the back: three curved coil tusks that close around whatever it carries
    H['coils'] = []
    for k in range(3):
        a = 2 * math.pi * k / 3 + math.pi / 3
        c = empty(f'Tusk{k}', root, (-0.45 + 0.55 * math.cos(a), 0.55 * math.sin(a), 0.2))
        c.rotation_euler.z = a
        gm = mat(f'cg{k}', (0.4, 0.05, 0.8), 0.0, 0.3, (0.55, 0.08, 1.0), 1.3)
        tube('tusk', [(0, 0, 0), (0.2, 0, 0.5), (0.05, 0, 0.95), (-0.3, 0, 1.15)], [0.1, 0.08, 0.05, 0.0], M['bronze'], c, sides=4)
        pts = [(0.06 + 0.1 * math.cos(u * 14), 0.1 * math.sin(u * 14), 0.05 + 0.85 * u) for u in [i / 18 for i in range(19)]]
        tube('coil', pts, 0.03, gm, c, sides=3)
        H['coils'].append((c, gm))
    # two big pincers on jointed arms out front: the crab silhouette
    H['pincers'] = []
    for s in (-1, 1):
        arm = empty(f'Arm{s}', root, (0.8, s * 0.75, 0.05))
        arm['side'] = s
        arm.scale = (1.4, 1.4, 1.4)
        tube('upper', [(0, 0, 0), (0.45, s * 0.35, 0.3), (0.9, s * 0.3, 0.15)], [0.12, 0.1, 0.09], M['silver'], arm, sides=4)
        claw = empty(f'Claw{s}', arm, (0.9, s * 0.3, 0.15))
        claw['side'] = s
        flat(cone('palm', 0.2, 0.12, 0.35, (0.15, 0, 0), M['bronze'], claw, verts=5, rot=(0, math.pi / 2, 0)))
        tube('fixed', [(0.3, 0, 0), (0.6, s * 0.12, 0.05), (0.85, -s * 0.05, 0.0)], [0.09, 0.06, 0.0], M['bronze'], claw, sides=3)
        fing = empty(f'Finger{s}', claw, (0.3, -s * 0.08, 0))
        fing['side'] = s
        tube('finger', [(0, 0, 0), (0.3, -s * 0.18, 0.0), (0.55, -s * 0.02, 0.0)], [0.08, 0.05, 0.0], M['silver'], fing, sides=3)
        H.setdefault('grips', []).append(empty(f'Grip{s}', claw, (0.62, -s * 0.04, 0.0)))
        H['pincers'].append((arm, fing))
    for s in (-1, 1):
        for k, x in enumerate((0.3, -0.4, -1.0)):
            g = (k + (0 if s > 0 else 1)) % 2
            make_leg(root, (x, s * 0.85, 0.0), [(x, s * 0.85, 0.0), (x - 0.1, s * 1.35, 0.4), (x - 0.25, s * 1.65, -0.45)], [0.07, 0.05, 0.0], M['bronze'], s, g)
    H['thr'] = xthr(root, [(-1.0, 0.0), (0.4, 0.0)], -0.4)
    return root


def scen_x_coil(n):
    T = Vector((4.85, 0.6, 0))
    path = lambda t: (-3.5 + 2.2 * min(t, 2.5) + 1.6 * max(0, t - 3.9), -1.2 + 1.8 * smooth(t, 0.0, 2.5) + 0.9 * max(0, t - 3.9), 0)
    sim = Sim(path, lambda t: Vector(path(t + 1)), 2.0, 1.2, n)
    return dict(T=T, path=path, sim=sim, shots=[], prop=lambda: cargo_prop((T.x, T.y, 0)))


def upd_x_coil(C, t, fi, tgt, rr):
    """One deliberate beat after another: raise and open on approach, reach down to the cargo's sides,
    SNAP shut, heave it up over the head, let go so it drops onto the back, tusks clamp, arms fold."""
    gait(C, fi, H['legs'], stride=0.7, swing=0.3, lift=0.4)
    reach = smooth(t, 1.9, 2.45)
    snap = smooth(t, 2.45, 2.53)
    heave = smooth(t, 2.6, 3.25)
    release = smooth(t, 3.25, 3.33)
    fold = smooth(t, 3.45, 4.1)
    for arm, fing in H['pincers']:
        s = arm['side']
        pitch = -0.25 + 0.47 * reach
        pitch += (-1.75 - 0.22) * heave
        pitch += (-0.25 + 1.75) * fold
        arm.rotation_euler.y = pitch
        arm.rotation_euler.z = -s * 0.3 * reach * (1 - fold)
        opening = 0.45 + 0.3 * reach                      # wide open while reaching
        opening = opening * (1 - snap) - 0.1 * snap       # snap shut on the cargo
        opening = opening * (1 - release) + 0.55 * release * (1 - fold) + 0.05 * fold
        fing.rotation_euler.z = s * opening
    # body braces as it grabs and heaves
    C['root'].rotation_euler.y = 0.08 * (snap - release) * (1 - fold)
    cr = H['crate']
    back = world(C['root'], (-0.45, 0, -0.25))
    if t >= 2.45 and release < 1.0:
        g = (world(H['grips'][0], (0, 0, 0)) + world(H['grips'][1], (0, 0, 0))) * 0.5
        held = g - Vector((0, 0, 0.4))
        if t < 2.53:
            cr.location = Vector(C['T']).lerp(held, snap)
        else:
            cr.location = held
        cr.rotation_euler.z = C['root'].rotation_euler.z * snap
    elif release >= 1.0:
        # dropped: falls onto the back, a small bounce, then rides with the body
        u = min(1.0, (t - 3.33) / 0.22)
        top = back + Vector((0, 0, 1.9))
        p = top.lerp(back, u * u)
        if u >= 1.0:
            p = back + Vector((0, 0, 0.06 * max(0.0, math.sin(math.pi * min(1.0, (t - 3.55) / 0.2)))))
        cr.location = p
        cr.rotation_euler.z = C['root'].rotation_euler.z
    clamp = smooth(t, 3.5, 3.62)
    for k, (c, gm) in enumerate(H['coils']):
        c.rotation_euler.y = 0.45 * (1 - clamp) - 0.2 * clamp
        set_emit(gm, 1.3 + 6 * clamp + 2 * clamp * math.sin(t * 8 + k) + 10 * snap * (1 - heave))
    xpulse(H['veins'], t, max(snap * (1 - fold), clamp))
    if 2.45 <= t < 2.62:
        for gp in H['grips']:
            g = world(gp, (0, 0, 0))
            C['fxw'].add_sphere(g, 0.18 * (1 - (t - 2.45) / 0.17))
    if 3.5 <= t < 3.75:
        q = (t - 3.5) / 0.25
        C['fx'].add_ring((back.x, back.y, back.z + 0.3), 0.4 + 0.9 * q, 0.04 * (1 - q))
    if clamp > 0.2:
        b = cr.location + Vector((0, 0, 0.45))
        for k, (c, gm) in enumerate(H['coils']):
            a = world(c, (-0.3, 0, 1.15))
            C['fx'].add_tube(jag(a, b, 4, 0.08, rr), 0.015)


BUILD.update(sifter=build_sifter, ferrier=build_ferrier, x_leech=build_x_leech, x_coil=build_x_coil)
SCEN.update(x_coil=scen_x_coil)
UPD.update(sifter=upd_sifter, ferrier=upd_ferrier, x_leech=upd_x_leech, x_coil=upd_x_coil)
LABEL.update(sifter='Sifter · ore miner · cutter wheel', ferrier='Ferrier · cargo hauler · arch crane',
             x_leech='Leech · ore miner · stabbing claws', x_coil='Coil · cargo hauler · pincer crab')
