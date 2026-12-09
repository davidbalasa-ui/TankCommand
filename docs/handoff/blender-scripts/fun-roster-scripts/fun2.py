# Fun edition structures, round 2 (exec'd after dep.py):
#  - unfolding: every deployable building arrives as a packed carrier and folds out part by part
#    (the same order and easing as the game's unfold.ts), and exports with `packed` poses plus a
#    packed-vehicle model for the game
#  - turrets charge up visibly before each shot and fire at a target; missile batteries launch
#    their quills / pods for real
#  - a new Xylos lab, and the Xylos air base's rib hoops sway and light in sequence
from mathutils import Quaternion, Matrix

T_ARRIVE = 1.3    # carrier crawls in
T_UNFOLD = 1.6    # fold-out after it stops (game: 1.5 s)
T_OPEN = T_ARRIVE + T_UNFOLD
FOLD = {}         # unit -> list of fold specs
FOLD_NODES = []   # (empty, deployed basis, packed basis, rank)
FIRE_T = Vector((8.0, 3.2, 0.0))
FIRE_SET = set()


def S(names, **kw):
    return dict(names=set(names), **kw)


XB = ['mound', 'foot', 'footg', 'gv']
AB = ['plate', 'plinth', 'rim', 'fin']
FOLD.update({
    'x_s_turret': [S(XB, node='Base', kind='shrink', s=0.3), S(['bulb', 'bs'], node='Bulb', kind='drop', dz=-0.7, s=0.55),
                   S(['brace'], node='Brace', kind='radial', ang=-0.9, s=0.8), S([], node='TurretPivot', kind='drop', dz=-1.25, s=0.7, yaw=math.pi)],
    'x_s_missile': [S(XB, node='Base', kind='shrink', s=0.3), S(['hump'], node='Hump', kind='drop', dz=-0.5, s=0.6),
                    S([], node='TurretPivot', kind='drop', dz=-0.45, s=0.65, yaw=math.pi)],
    'x_s_radar': [S(XB, node='Base', kind='shrink', s=0.3), S(['stalk'], node='Stalk', kind='squash', hinge=(0, 0, 0.3), sz=0.25),
                  S(['cage'], node='Cage', kind='radial', ang=-1.0, s=0.75), S([], node='TurretPivot', kind='drop', dz=-2.05, s=0.75)],
    'x_s_metal': [S(XB, node='Base', kind='shrink', s=0.3), S(['body', 'sacs', 'sacr'], node='Body', kind='drop', dz=-0.35, s=0.7),
                  S(['leg'], node='Leg', kind='radial', ang=1.2, s=0.7), S(['shard', 'shardg'], node='Shards', kind='drop', dz=-0.5, s=0.6),
                  S(['collar'], node='Collar', kind='squash', hinge=(0.9, 0, 0), sz=0.3), S([], node='FanPivot', kind='drop', dz=-1.0, s=0.6)],
    'x_s_air': [S(XB, node='Base', kind='shrink', s=0.3), S(['tongue', 'ln'], node='Tongue', kind='slide', dx=-1.2, s=0.45),
                S([], node='Rib', kind='ribs', sz=0.2), S([], node='DishPivot', kind='drop', dz=-1.1, s=0.6)],
    'a_s_turret': [S(AB, node='Base', kind='shrink', s=0.3), S(['col'], node='Column', kind='squash', hinge=(0, 0, 0.35), sz=0.25),
                   S([], node='TurretPivot', kind='drop', dz=-1.35, s=0.7, yaw=math.pi)],
    'a_s_missile': [S(AB, node='Base', kind='shrink', s=0.3), S(['col'], node='Column', kind='squash', hinge=(0, 0, 0.3), sz=0.3),
                    S([], node='TurretPivot', kind='drop', dz=-0.75, s=0.7, yaw=math.pi)],
    'a_s_metal': [S(AB, node='Base', kind='shrink', s=0.3), S(['hull', 'rib', 'ribg', 'dspine', 'mv'], node='Body', kind='drop', dz=-0.4, s=0.7),
                  S(['arm'], node='Arms', kind='squash', hinge=(0.8, 0, 0.3), sz=0.3), S([], node='FanPivot', kind='drop', dz=-0.8, s=0.5)],
    'a_s_air': [S(AB, node='Base', kind='shrink', s=0.3), S(['spine', 'ln'], node='Spine', kind='drop', dz=-0.6, s=0.6),
                S(['arch'], node='Arch', kind='arches'), S([], node='TurretPivot', kind='drop', dz=-1.1, s=0.6)],
})
NODE_RANK = {'Base': 0, 'TurretPivot': 2}


def basis(loc, q, s):
    return Matrix.Translation(Vector(loc)) @ q.to_matrix().to_4x4() @ Matrix.Diagonal((*s, 1.0))


def top_parent_ok(ob, root, sel):
    """A mesh is grabbed by a fold if its name matches and no ancestor below root also matches."""
    p = ob.parent
    while p and p != root:
        if p.type == 'MESH' and p.name.split('.')[0].rsplit('_', 1)[0] in sel or p.name.split('.')[0] in sel:
            return False
        if p.type == 'EMPTY' and p.name in ('TurretPivot', 'FanPivot', 'DishPivot', 'CrownPivot'):
            return False
        p = p.parent
    return True


def base_name(ob):
    nm = ob.name.split('.')[0]
    return nm.rsplit('_', 1)[0] if nm.rsplit('_', 1)[-1].isdigit() else nm


def adopt(F, ob):
    mw = ob.matrix_world.copy()
    ob.parent = F
    ob.matrix_parent_inverse = F.matrix_world.inverted()
    ob.matrix_world = mw


def lowest_point(ob):
    mw = ob.matrix_world
    pts = [mw @ v.co for v in ob.data.vertices]
    return min(pts, key=lambda p: p.z)


def apply_folds(root):
    """Sort the finished building into fold groups (named nodes) and record each one's packed pose."""
    FOLD_NODES.clear()
    bpy.context.view_layer.update()
    for spec in FOLD.get(UNIT, []):
        kind = spec['kind']
        sel = spec['names']
        obs = [ob for ob in UNIT_OBJS if ob.type == 'MESH' and base_name(ob) in sel and top_parent_ok(ob, root, sel)]
        # anything under an empty that is itself a named group (Collar, Sac, Arm, Fin, Arch) moves with it
        if kind == 'radial':
            for i, ob in enumerate(obs):
                lp = lowest_point(ob)
                F = empty(f"{spec['node']}{i}", root, (lp.x, lp.y, lp.z))
                bpy.context.view_layer.update()
                adopt(F, ob)
                a = math.atan2(lp.y, lp.x)
                tang = Vector((-math.sin(a), math.cos(a), 0))
                q = Quaternion(tang, spec['ang'])
                FOLD_NODES.append((F, F.matrix_basis.copy(), basis(F.location, q, (spec['s'],) * 3), 1))
            continue
        if kind == 'ribs':
            for F in sorted([o for o in bpy.data.objects if o.name.startswith('Rib') and o.parent == root], key=lambda o: o.location.x):
                FOLD_NODES.append((F, F.matrix_basis.copy(), basis(F.location, Quaternion(), (1, 1, spec['sz'])), 1))
            continue
        if kind == 'arches':
            for F in sorted([o for o in bpy.data.objects if o.name.startswith('Arch') and o.type == 'EMPTY' and o.parent == root], key=lambda o: o.location.x):
                q0 = F.rotation_euler.to_quaternion()
                q = Quaternion((0, 1, 0), -1.45) @ q0
                FOLD_NODES.append((F, F.matrix_basis.copy(), basis(F.location, q, (0.8, 0.8, 0.8)), 1))
            continue
        name = spec['node']
        F = bpy.data.objects.get(name)
        if F is None:
            hinge = spec.get('hinge', (0, 0, 0))
            F = empty(name, root, hinge)
            bpy.context.view_layer.update()
            # named sub-empties (Collar, Sac, Arm, Fin) whose meshes all belong here move whole
            for e in [o for o in bpy.data.objects if o.type == 'EMPTY' and o.parent == root and o.name.split('.')[0] in ('Collar', 'Sac', 'Arm', 'Fin', 'Horn')]:
                kids = [c for c in e.children if c.type == 'MESH']
                if kids and all(base_name(c) in sel for c in kids):
                    adopt(F, e)
            bpy.context.view_layer.update()
            for ob in obs:
                if ob.parent == root:
                    adopt(F, ob)
        loc = F.location.copy()
        q0 = F.rotation_euler.to_quaternion()
        if kind == 'shrink':
            pk = basis(loc, q0, (spec['s'],) * 3)
        elif kind == 'drop':
            q = Quaternion((0, 0, 1), spec.get('yaw', 0.0)) @ q0
            pk = basis(loc + Vector((0, 0, spec['dz'])), q, (spec['s'],) * 3)
        elif kind == 'squash':
            pk = basis(loc, q0, (1, 1, spec['sz']))
        elif kind == 'slide':
            pk = basis(loc + Vector((spec['dx'], 0, 0)), q0, (spec['s'], spec['s'], spec['s']))
        FOLD_NODES.append((F, F.matrix_basis.copy(), pk, NODE_RANK.get(name, 1)))
    if FOLD.get(UNIT):
        build_carrier(root)


def build_carrier(root):
    """The packed vehicle the building rides in on: hidden once deployed (shrinks away in the game)."""
    c = empty('Carrier', root, (0, 0, 0))
    H['carrier'] = c
    if UNIT.startswith('x_'):
        # a segmented Xylos crawler: dark carapace plates over six short spiked legs, glowing seams
        for k, (x, r) in enumerate([(-1.1, 0.75), (-0.35, 0.95), (0.4, 0.95), (1.1, 0.7)]):
            flat(lathe('cara', [(-0.42, 0.0), (-0.35, r * 0.75), (0.0, r), (0.35, r * 0.8), (0.42, 0.0)], M['dark'], c, seg=7, sz=0.85, loc=(x, 0, 0.75)))
        H['cseam'] = [Energy('cs', [(x, s * 0.1, 0.75 + 0.74) for x in (-1.4, -0.4, 0.6, 1.4)], 0.04, c, nseg=3, base=1.6) for s in (-1, 1)]
        for k in range(3):
            for s in (-1, 1):
                x = -0.8 + 0.8 * k
                tube('cleg', [(x, s * 0.7, 0.6), (x + 0.1, s * 1.25, 0.55), (x + 0.2, s * 1.4, 0.0)], [0.09, 0.07, 0.0], M['bronze'], c, sides=4)
        flat(cone('chead', 0.45, 0.0, 0.7, (1.75, 0, 0.7), M['bronze'], c, verts=5, rot=(0, math.pi / 2, 0)))
    else:
        # an Arcadian hover sled: a curved etched hull on a gold rim, crescent fins, lightning skids
        hull_body('chull', [(-1.6, 0.0), (-1.5, 0.5), (-0.4, 0.8), (0.9, 0.7), (1.7, 0.0)], c, 1.0, 0.5, m=M['bronze'], loc=(0, 0, 0.75))
        H['cseam'] = [Energy('cs', [(-1.4, s * 0.72, 0.6), (0.0, s * 0.85, 0.6), (1.4, s * 0.55, 0.6)], 0.035, c, nseg=3, base=1.8) for s in (-1, 1)]
        for s in (-1, 1):
            f = empty('CFin', c, (-0.6, s * 0.5, 1.0))
            crescent_strip('cfin', 0.9, 0.22, math.radians(10), math.radians(80), 7, 0.06, M['silver'], f, sy=s)
    return c


def fold_progress(t):
    return (t - T_ARRIVE) / T_UNFOLD


def ease(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def back_out(x):
    t = min(1.0, max(0.0, x))
    c = 1.4
    u = t - 1
    return 1 + (c + 1) * u * u * u + c * u * u


def pose_folds(t):
    """Same order and easing as the game: base first, the rest overlapping, the gun last."""
    u = fold_progress(t)
    moving = sorted(range(len(FOLD_NODES)), key=lambda i: (FOLD_NODES[i][3], i))
    n = len(moving)
    first, span = 0.15, 0.5
    step = (1 - first - span) / (n - 1) if n > 1 else 0
    for order, i in enumerate(moving):
        F, dep, pk, rank = FOLD_NODES[i]
        a = first + order * step
        loc_ = (u - a) / span
        turn = ease(loc_)
        fold = turn if rank == 0 else back_out(loc_)
        if u >= 1:
            F.matrix_basis = dep
            continue
        l0, q0, s0 = pk.decompose()
        l1, q1, s1 = dep.decompose()
        F.matrix_basis = basis(l0.lerp(l1, fold), q0.slerp(q1, turn), s0.lerp(s1, turn))
    c = H.get('carrier')
    if c:
        shrink = 1 - ease((u - 0.7) / 0.3)
        c.scale = (max(shrink, 0.001),) * 3
        c.hide_render = shrink < 0.02


def carrier_motion(C, t, rr):
    """Root pose while the carrier crawls in, then the yaw settles to north during the fold-out."""
    root = C['root']
    a = smooth(t, 0.0, T_ARRIVE)
    p0 = Vector((-3.6, -2.2, 0))
    root.location = p0.lerp(Vector((0, 0, 0)), a)
    hd = math.atan2(2.2, 3.6)
    body = ease(fold_progress(t) / 0.35) if t > T_ARRIVE else 0.0
    root.rotation_euler = (0, 0, hd * (1 - body))
    if t < T_ARRIVE and UNIT.startswith('a_'):
        root.location.z = 0.12 + 0.05 * math.sin(t * 9)
        g = world(root, (0, 0, 0.2))
        for k in range(2):
            C['fx'].add_tube(jag(g + Vector((rr.uniform(-1, 1), rr.uniform(-0.5, 0.5), 0)), g + Vector((rr.uniform(-1.2, 1.2), rr.uniform(-0.6, 0.6), -0.2)), 3, 0.1, rr), 0.012)
    for E in H.get('cseam', []):
        E.set(lambda s: 1.6 + 6 * pulse(s, (t * 1.5) % 1.0, 0.2))


def wrap_fold(unit):
    b0, u0 = BUILD[unit], UPD[unit]

    def b():
        root = b0()
        apply_folds(root)
        return root

    def u(C, t, fi, tgt, rr):
        if t >= T_OPEN:
            pose_folds(t)
            u0(C, t, fi, tgt, rr)
        else:
            u0(C, t, fi, tgt, rr)
            pose_folds(t)
            carrier_motion(C, t, rr)
        if t >= T_OPEN:
            C['root'].location = (0, 0, 0)
            C['root'].rotation_euler = (0, 0, 0)
    BUILD[unit] = b
    UPD[unit] = u


# ------------------------------------------------------------ firing scenarios
def arc_target(loc):
    """An Arcadian hover tank as the target (so Xylos fire reads as hitting the enemy)."""
    r = empty('enemy', loc=loc)
    hull_body('th', [(-1.0, 0.0), (-0.9, 0.35), (0.0, 0.55), (0.7, 0.4), (1.1, 0.0)], r, 1.0, 0.5, m=M['bronze'], loc=(0, 0, 0.6))
    for s in (-1, 1):
        f = empty('tf', r, (-0.2, s * 0.35, 0.8))
        crescent_strip('tfin', 0.6, 0.15, math.radians(10), math.radians(80), 6, 0.05, M['silver'], f, sy=s)
    return r


def xyl_target(loc):
    return enemy_dummy(loc)


def scen_fire(n):
    T = FIRE_T
    path = lambda t: (0, 0, 0)
    sim = Sim(path, lambda t: T, 1.0, 1.0, n)
    shots = SHOTS[UNIT]
    d = dict(T=T, path=path, sim=sim, shots=shots, prop=lambda: (arc_target if UNIT.startswith('x_') else xyl_target)((T.x, T.y, 0)))
    if UNIT in MISSILE_TIPS:
        def sched(C, fs):
            for j, s in enumerate(shots):
                fs(int(s * FPS))
                m = MISSILE_TIPS[UNIT](j)
                tg = T + Vector((0.5 * ((j * 7) % 5 - 2) / 2, 0.5 * ((j * 3) % 5 - 2) / 2, 0.5))
                C['projectiles'].append((s, 'missile', m, tg, 1.15))
        d['sched'] = sched
    return d


SHOTS = {
    'x_s_turret': [4.5, 6.5],
    'a_s_turret': [4.5, 6.5],
    'x_s_missile': [4.6 + 0.11 * i for i in range(12)],
    'a_s_missile': [4.6 + 0.16 * i for i in range(6)],
}
MISSILE_TIPS = {
    'x_s_missile': lambda j: world(H['quills'][QUILL_ORDER[j]][0], (0, 0, 1.4)),
    'a_s_missile': lambda j: world(H['pod_tips'][POD_ORDER[j]], (0, 0, 0)),
}
QUILL_ORDER = [5, 6, 1, 10, 2, 9, 4, 7, 0, 11, 3, 8]
POD_ORDER = [0, 3, 1, 4, 2, 5]


def aim_yaw(t, t0=T_OPEN + 0.2, t1=T_OPEN + 1.0):
    want = math.atan2(FIRE_T.y, FIRE_T.x)
    return want * smooth(t, t0, t1)


def lance_bolt(C, m, g, fire, fi, j=0, col='fx'):
    C['fxw'].add_tube(jag(m, g, 16, 0.12, random.Random(fi // 2 * 7 + j)), 0.03 * fire)
    C['fx'].add_tube(jag(m, g, 12, 0.28, random.Random(fi // 2 * 11 + j)), 0.055 * fire)
    C['fx'].add_tube(jag(m, g, 8, 0.45, random.Random(fi // 3 * 13 + j)), 0.016 * fire)
    C['fxw'].add_sphere(g, 0.3 + 0.15 * fire)
    C['fx'].add_ring((g.x, g.y, 0.06), 0.8 + 0.8 * fire, 0.045 * fire)
    C['hitl'].location = g + Vector((0, 0, 0.5))
    C['hitl'].data.energy = 1500 * fire
    C['flash'].location = m
    C['flash'].data.energy = 500 * fire


def upd_x_s_turret2(C, t, fi, tgt, rr):
    shots = C['shots']
    piv = H['tur']
    piv.rotation_euler.z = aim_yaw(t)
    ch = charge_env(t, shots, 1.4, 0.25)
    fire = sum(smooth(t, s, s + 0.04) * (1 - smooth(t, s + 0.45, s + 0.6)) for s in shots)
    kickb = kick(t, shots, 0.35)
    piv.location.x = -0.25 * kickb
    # energy is drawn up out of the ground: roots, then the bulb seams climb, then arcs run up the
    # braces into the head, the prongs crackle together and the lance fills from base to tip
    xpulse(H['veins'], t, 0.4 + 0.6 * ch, speed=1.2 + 2.5 * ch)
    climb = ch
    for E in H['bseams']:
        E.set(lambda s: 1.0 + 14 * smooth(climb * 1.15, s - 0.15, s) + 4 * fire)
    H['lance'].set(lambda s: 1.5 + 16 * smooth(ch * 1.2 - 0.25, s - 0.2, s) + 20 * fire)
    if ch > 0.25:
        for k, top in enumerate(H['brace_pts']):
            h = min(1.0, (ch - 0.25) / 0.5)
            a, b = Vector(top[0]), Vector(top[0]).lerp(Vector(top[1]), h)
            if (b - a).length > 0.05:
                C['fx'].add_tube(jag(a, b, 5, 0.08, random.Random(fi * 5 + k)), 0.012 + 0.012 * ch)
    if ch > 0.55:
        for s_ in (-1, 1):
            a = world(piv, (2.3, s_ * 0.13, 0.17))
            b = world(piv, (1.2 + 1.0 * ch, -s_ * 0.3, 0.2))
            C['fx'].add_tube(jag(a, b, 4, 0.1, random.Random(fi * 3 + s_)), 0.012 + 0.02 * (ch - 0.55))
        tip = world(piv, (2.45, 0, 0.17))
        for k in range(2):
            d = Vector((rr.uniform(-1, 1), rr.uniform(-1, 1), rr.uniform(-0.6, 0.6))).normalized()
            C['fx'].add_tube(jag(tip - d * 0.05, tip + d * (0.15 + 0.3 * ch), 3, 0.05, rr), 0.01)
    if fire > 0.02:
        m = world(piv, (2.45, 0, 0.17))
        g = Vector(FIRE_T) + Vector((0, 0, 0.6))
        lance_bolt(C, m, g, min(1.0, fire), fi)
    H['glow'].set(lambda s: 1.3 + 3 * ch)


def upd_a_s_turret2(C, t, fi, tgt, rr):
    shots = C['shots']
    piv = H['tur']
    piv.rotation_euler.z = aim_yaw(t)
    ch = charge_env(t, shots, 1.4, 0.25)
    fire = sum(smooth(t, s, s + 0.04) * (1 - smooth(t, s + 0.45, s + 0.6)) for s in shots)
    piv.location.x = -0.22 * kick(t, shots, 0.35)
    # the rim drinks power, the caged orb flares, the coil spins up along the lance and the two horns
    # throw arcs that converge on the lance as it fires
    w = (t * (1.0 + 4 * ch)) % 1.0
    for E in H['coils']:
        E.set(lambda s: 1.5 + 18 * ch * pulse(s, w, 0.15) + 6 * ch + 15 * fire)
    for E in H['rim']:
        E.set(lambda s: 1.6 + 6 * ch * pulse(s, (t * 2) % 1.0, 0.2))
    set_emit(M['core'], 5 + 30 * ch + 20 * fire)
    if ch > 0.35:
        for s_ in (-1, 1):
            a = world(piv, (1.15, s_ * 0.55, 0.85))
            b = world(piv, (1.3 + 0.9 * ch, 0, 0.12))
            C['fx'].add_tube(jag(a, b, 5, 0.12, random.Random(fi * 7 + s_)), 0.012 + 0.025 * (ch - 0.35))
    if fire > 0.02:
        m = world(piv, (2.6, 0, 0.1))
        g = Vector(FIRE_T) + Vector((0, 0, 0.6))
        lance_bolt(C, m, g, min(1.0, fire), fi)


def upd_x_s_missile2(C, t, fi, tgt, rr):
    shots = C['shots']
    piv = H['tur']
    piv.rotation_euler.z = aim_yaw(t)
    ch = smooth(t, shots[0] - 1.4, shots[0]) * (1 - smooth(t, shots[-1] + 0.2, shots[-1] + 0.8))
    xpulse(H['veins'], t, ch, speed=1.0 + 2 * ch)
    for j, s in enumerate(shots):
        q, gm, i = H['quills'][QUILL_ORDER[j]]
        gone = smooth(t, s, s + 0.03) * (1 - smooth(t, s + 1.6, s + 2.4))
        q.scale = (1, 1, max(0.03, 1 - gone))
        lit = smooth(t, shots[0] - 1.4 + 0.08 * j, shots[0] - 0.6 + 0.08 * j)
        set_emit(gm, 1 + 12 * lit * (1 - gone) + 4 * pulse((t * 3 + j / 12) % 1.0, 0.5, 0.15) * lit)
        if 0 <= t - s < 0.07:
            muzzle_fx(C, world(q, (0, 0, 1.3)), (world(q, (0, 0, 2.0)) - world(q, (0, 0, 1.0))).normalized(), rr, 0.7)
    H['glow'].set(lambda s: 1.3 + 3 * ch)


def upd_a_s_missile2(C, t, fi, tgt, rr):
    shots = C['shots']
    piv = H['tur']
    piv.rotation_euler.z = aim_yaw(t)
    ch = smooth(t, shots[0] - 1.4, shots[0]) * (1 - smooth(t, shots[-1] + 0.2, shots[-1] + 0.8))
    for E in H['rim']:
        E.set(lambda s: 1.6 + 5 * ch)
    for j, s in enumerate(shots):
        k = POD_ORDER[j]
        gm = H['pods'][k]
        tip = H['pod_tips'][k]
        gone = smooth(t, s, s + 0.03) * (1 - smooth(t, s + 1.6, s + 2.3))
        tip.scale = (max(0.02, 1 - gone),) * 3
        set_emit(gm, 1 + 10 * smooth(t, shots[0] - 1.2 + 0.1 * j, shots[0] - 0.5 + 0.1 * j) * (1 - gone))
        if 0 <= t - s < 0.07:
            muzzle_fx(C, world(tip, (0, 0, 0)), (world(piv, (1, 0, 0.2)) - world(piv, (0, 0, 0))).normalized(), rr, 0.6)


# the Xylos turret gets climbing seams on its bulb and remembers its braces for the climbing arcs
_b_xt = BUILD['x_s_turret']


def build_x_s_turret2():
    root = _b_xt()
    H['bseams'] = []
    for k in range(5):
        a = 2 * math.pi * k / 5 + 0.3
        prof = [(-0.9, 0.0), (-0.7, 0.85), (0.2, 1.05), (0.8, 0.7), (0.95, 0.0)]
        pts = []
        for x, r in [(-0.78, 0.6), (-0.6, 0.92), (-0.2, 1.02), (0.2, 1.06), (0.55, 0.9), (0.8, 0.68)]:
            pts.append((r * 1.02 * math.cos(a), r * 1.02 * math.sin(a), 1.15 + x))
        H['bseams'].append(Energy('bs', pts, 0.035, root, nseg=5, base=1.0))
    H['brace_pts'] = []
    for k in range(4):
        a = math.pi / 4 + k * math.pi / 2
        H['brace_pts'].append(((1.6 * math.cos(a), 1.6 * math.sin(a), 0.2), (0.62 * math.cos(a), 0.62 * math.sin(a), 1.95)))
    return root


_b_am = BUILD['a_s_missile']


def build_a_s_missile2():
    root = _b_am()
    # each pod's glowing tip gets its own node so it can leave and reload
    H['pod_tips'] = []
    tips = [ob for ob in UNIT_OBJS if ob.type == 'MESH' and base_name(ob) == 'podtip']
    for k, ob in enumerate(tips):
        e = empty(f'PodTip{k}', H['tur'], tuple(ob.location))
        bpy.context.view_layer.update()
        adopt(e, ob)
        H['pod_tips'].append(e)
    return root


# ------------------------------------------------------------ Xylos lab: a crystal chrysalis held in talons
def build_x_s_lab2():
    root = empty('root')
    rng = random.Random(345)
    H['glow'], H['veins'] = xs_base(root, 2.0, 0.35, rng, plates=12)
    # the chrysalis: a tall faceted crystal egg, dark violet glass over a lit heart
    H['eggm'] = mat('egg', (0.09, 0.02, 0.17), 0.3, 0.12, (0.5, 0.08, 1.0), 0.0)
    flat(lathe('egg', [(0.0, 0.0), (0.0, 0.3), (0.5, 0.72), (1.4, 0.88), (2.25, 0.62), (2.8, 0.18), (2.95, 0.0)], H['eggm'], root, seg=8,
               loc=(0, 0, 0.35), rot=(0, -math.pi / 2, 0)))
    # vertical seams on the egg: the light inside climbs them like a heartbeat
    H['eseams'] = []
    for k in range(8):
        a = 2 * math.pi * k / 8 + math.pi / 8
        pts = [(r * 1.03 * math.cos(a), r * 1.03 * math.sin(a), 0.35 + h) for h, r in [(0.15, 0.45), (0.5, 0.72), (1.0, 0.84), (1.4, 0.88), (1.9, 0.78), (2.3, 0.6), (2.7, 0.25)]]
        H['eseams'].append(Energy('es', pts, 0.03, root, nseg=6, base=1.0))
    # five talons rise from the mound, curl over the egg and meet above it
    for k in range(5):
        a = 2 * math.pi * k / 5
        c, s_ = math.cos(a), math.sin(a)
        tube('talon', [(1.75 * c, 1.75 * s_, 0.2), (1.45 * c, 1.45 * s_, 1.4), (1.15 * c, 1.15 * s_, 2.6), (0.55 * c, 0.55 * s_, 3.45), (0.12 * c, 0.12 * s_, 3.7)],
             [0.17, 0.14, 0.1, 0.06, 0.0], M['bronze'], root, sides=4)
        H['veins'].append(Energy('tv', [(1.78 * c, 1.78 * s_, 0.35), (1.5 * c, 1.5 * s_, 1.4), (1.2 * c, 1.2 * s_, 2.6), (0.6 * c, 0.6 * s_, 3.4)], 0.035, root, nseg=4, base=1.3))
        # a barbed spur on each talon
        flat(cone('spur', 0.08, 0.0, 0.5, (1.62 * c, 1.62 * s_, 1.05), M['bronze'], root, verts=4, rot=(0, -1.0, a)))
    # crystal shards orbit the egg's waist
    pv = empty('CrownPivot', root, (0, 0, 1.75))
    H['crown'] = pv
    H['orbm'] = mat('orbs', (0.5, 0.1, 0.9), 0.1, 0.15, (0.6, 0.1, 1.0), 2.0)
    for k in range(5):
        a = 2 * math.pi * k / 5
        flat(cone('orbit', 0.12, 0.0, 0.55, (1.25 * math.cos(a), 1.25 * math.sin(a), 0.15 * math.sin(3 * a)), H['orbm'], pv, verts=4,
                  rot=(0.5 * math.sin(a), 0.5 * math.cos(a), a)))
    return root


def upd_x_s_lab2(C, t, fi, tgt, rr):
    H['crown'].rotation_euler.z = t * 0.9
    beat = (t / 1.4) % 1.0
    # heartbeat: a double pulse climbs the seams; the egg glows from inside on the beat
    for E in H['eseams']:
        E.set(lambda s: 1.0 + 9 * pulse(s, beat * 1.3 - 0.1, 0.12) + 5 * pulse(s, beat * 1.3 - 0.35, 0.1))
    set_emit(H['eggm'], 0.08 + 0.5 * pulse(beat, 0.08, 0.06) + 0.3 * pulse(beat, 0.25, 0.06))
    set_emit(H['orbm'], 2 + 4 * pulse(beat, 0.12, 0.1))
    xpulse(H['veins'], t, 0.8, speed=1.4)
    if pulse(beat, 0.08, 0.04) > 0.5:
        c = Vector((0, 0, 3.7))
        for k in range(3):
            d = Vector((rr.uniform(-1, 1), rr.uniform(-1, 1), rr.uniform(-1, 0.2))).normalized()
            C['fx'].add_tube(jag(c, c + d * 0.6, 3, 0.08, rr), 0.012)


# ------------------------------------------------------------ Xylos air base: rib hoops on their own nodes
def build_x_s_air2():
    root = BUILD_X_AIR0()
    hoods = sorted([ob for ob in UNIT_OBJS if ob.type == 'MESH' and base_name(ob) in ('hood', 'hv')], key=lambda o: o.name)
    groups = {}
    for ob in hoods:
        bb = [ob.matrix_world @ Vector(v) for v in ob.bound_box]
        x = sum(p.x for p in bb) / 8
        k = int(round((x + 1.2 + 0.1) / 0.55))
        groups.setdefault(k, []).append(ob)
    H['ribs'] = []
    for k in sorted(groups):
        e = empty(f'Rib{k}', root, (-1.2 + 0.55 * k, 0, 0.1))
        bpy.context.view_layer.update()
        for ob in groups[k]:
            adopt(e, ob)
        H['ribs'].append(e)
    return root


def upd_x_s_air2(C, t, fi, tgt, rr):
    UPD_X_AIR0(C, t, fi, tgt, rr)
    # the hoops sway like gills, each a beat behind the one in front, and light in a landing chase
    for k, e in enumerate(H['ribs']):
        e.rotation_euler.x = RIB_AMP * math.sin(2 * math.pi * RIB_HZ * t - k * RIB_PHASE)
    w = (t * 0.9) % 1.0
    hv = [E for E in H['veins'] if E.parts and E.parts[0][0].name.startswith('hv')]
    for k, E in enumerate(hv):
        E.set(lambda s, k=k: 1.3 + 10 * pulse((w * 1.4 - 0.2) % 1.4, (len(hv) - 1 - k) / max(1, len(hv) - 1), 0.12))


RIB_AMP, RIB_HZ, RIB_PHASE = 0.07, 0.45, 0.7
BUILD_X_AIR0, UPD_X_AIR0 = BUILD['x_s_air'], UPD['x_s_air']
BUILD.update(x_s_turret=build_x_s_turret2, a_s_missile=build_a_s_missile2, x_s_lab=build_x_s_lab2, x_s_air=build_x_s_air2)
UPD.update(x_s_turret=upd_x_s_turret2, a_s_turret=upd_a_s_turret2, x_s_missile=upd_x_s_missile2, a_s_missile=upd_a_s_missile2,
           x_s_lab=upd_x_s_lab2, x_s_air=upd_x_s_air2)
LABEL.update(x_s_turret='Defence turret · charge-up and electric lance', a_s_turret='Defence turret · horn arcs and gold lance',
             x_s_missile='Missile battery · quill volley', a_s_missile='Missile battery · pod volley', x_s_lab='Lab · crystal chrysalis',
             x_s_air='Air base · swaying rib hoops')
for _u in SHOTS:
    SCEN[_u] = scen_fire
    FIRE_SET.add(_u)
for _u in FOLD:
    wrap_fold(_u)
if UNIT in FOLD:
    DUR = 7.6
elif UNIT in ('x_s_lab',):
    DUR = 5.5


# ------------------------------------------------------------ game export (structures with nodes, packed vehicles)
def gl_trs(m):
    l, q, s = m.decompose()
    return dict(p=[round(l.x, 5), round(l.z, 5), round(-l.y, 5)], r=[round(q.x, 6), round(q.z, 6), round(-q.y, 6), round(q.w, 6)],
                s=[round(s.x, 5), round(s.z, 5), round(s.y, 5)])


def struct_nodes(root):
    names = {'TurretPivot', 'FanPivot', 'DishPivot', 'CrownPivot', 'ScannerPivot', 'Carrier'}
    nodes = [o for o in bpy.data.objects if o.type == 'EMPTY' and o.name in names]
    nodes += [F for F, *_ in FOLD_NODES if F not in nodes]
    nodes += [o for o in bpy.data.objects if o.type == 'EMPTY' and (o.name.startswith('Rib') or o.name.startswith('PodTip')) and o not in nodes]
    if UNIT == 'x_s_missile':
        nodes += [q for q, gm, i in H['quills']]
    return nodes


def join_into(obs, name):
    for ob in obs:
        mw = ob.matrix_world.copy()
        ob.parent = None
        ob.matrix_world = mw
    bpy.ops.object.select_all(action='DESELECT')
    for ob in obs:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
    bpy.ops.object.join()
    j = bpy.context.view_layer.objects.active
    j.name = name
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    return j


def patch_glb(path, extras):
    import struct
    d = open(path, 'rb').read()
    jl = struct.unpack('<I', d[12:16])[0]
    j = json.loads(d[20:20 + jl])
    rest = d[20 + jl:]
    for n in j['nodes']:
        if n.get('name') in extras:
            n.setdefault('extras', {}).update(extras[n['name']])
    js = json.dumps(j, separators=(',', ':')).encode()
    js += b' ' * (-len(js) % 4)
    open(path, 'wb').write(b'glTF' + struct.pack('<II', 2, 12 + 8 + len(js) + len(rest)) + struct.pack('<I', len(js)) + b'JSON' + js + rest)


def game_name():
    return UNIT.replace('x_s_', 'xylos_s_').replace('a_s_', 'arcadian_s_')


def export_struct(root, packed=False):
    """Structure: one mesh per moving node (fold groups, spinners, the turret, missile tubes) on a
    shared faction atlas, `packed` poses for the fold-out and the carrier hidden once deployed.
    packed=True instead writes the packed vehicle: the folded building inside its carrier, one mesh."""
    bpy.context.view_layer.update()
    for F, dep, pk, rank in FOLD_NODES:
        F.matrix_basis = pk if packed else dep
    if H.get('carrier'):
        H['carrier'].scale = (1, 1, 1)
        H['carrier'].hide_render = False
    bpy.context.view_layer.update()
    glow = atlas_materials()
    meshes = [ob for ob in UNIT_OBJS if ob.type == 'MESH']
    extras = {}
    if packed:
        join_into(meshes, 'Hull').parent = root
        for ob in list(bpy.data.objects):
            if ob.type == 'EMPTY' and ob != root:
                bpy.data.objects.remove(ob)
        out = os.path.join(OUT, game_name() + '_packed.glb')
    else:
        nodes = struct_nodes(root)
        groups = {n.name: [] for n in nodes}
        groups['Hull'] = []
        nodeset = set(nodes)
        for ob in meshes:
            p = ob.parent
            while p and p not in nodeset:
                p = p.parent
            groups[p.name if p else 'Hull'].append(ob)
        for name, obs in groups.items():
            if not obs:
                continue
            par = bpy.data.objects[name] if name != 'Hull' else root
            j = join_into(obs, name + 'Mesh' if name != 'Hull' else 'Hull')
            j.parent = par
            j.matrix_parent_inverse = par.matrix_world.inverted()
        bpy.context.view_layer.update()
        for F, dep, pk, rank in FOLD_NODES:
            extras[F.name] = {'packed': gl_trs(pk)}
        if H.get('carrier'):
            extras['Carrier'] = {'packed': gl_trs(H['carrier'].matrix_basis), 'hideWhenDeployed': True}
        for pn, spec in GAME_ANIM.get(UNIT, {}).items():
            extras.setdefault(pn, {})['anim'] = spec
        for k, e in enumerate(H.get('ribs', [])):
            extras.setdefault(e.name, {})['anim'] = dict(type='swing', axis=[1, 0, 0], amp=RIB_AMP, speed=RIB_HZ, when='always', phase=-k * RIB_PHASE)
        if UNIT in ('x_s_turret', 'a_s_turret'):
            extras[UNIT] = {'charge': True}
        if UNIT == 'x_s_missile':
            for j_, qi in enumerate(QUILL_ORDER):
                q = H['quills'][qi][0]
                extras[q.name] = {'anim': dict(type='launch', axis=[0, 1, 0], delay=0.11 * j_, travel=1.4, dur=0.3, reload=4.5)}
        if UNIT == 'a_s_missile':
            for j_, k in enumerate(POD_ORDER):
                extras[H['pod_tips'][k].name] = {'anim': dict(type='launch', axis=[1, 0, 0], delay=0.16 * j_, travel=0.8, dur=0.3, reload=4.0)}
        for ob in list(bpy.data.objects):
            if ob.type == 'EMPTY' and ob != root and ob not in nodeset and not any(c.type == 'MESH' for c in ob.children_recursive):
                bpy.data.objects.remove(ob)
        out = os.path.join(OUT, game_name() + '.glb')
    root.name = UNIT
    bpy.ops.object.select_all(action='SELECT')
    tris = tri_count_all()
    bpy.ops.export_scene.gltf(filepath=out, export_format='GLB', use_selection=True)
    if extras:
        patch_glb(out, extras)
    print('GAME', UNIT, 'packed' if packed else 'struct', tris, len(glow), flush=True)


EXPORT_STRUCT = export_struct
