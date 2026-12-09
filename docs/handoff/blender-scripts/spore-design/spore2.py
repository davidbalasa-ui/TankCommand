"""Spore sample 2: low root crawler. Reuses spore.py's materials/helpers, replaces body, roots and weapon.
Usage like spore.py: still <frame> <cam> <out> [res] | anim <cam> <f0> <f1> <dir> [res] [samples]
"""
import sys, math, random
import bpy, bmesh
from mathutils import Vector, Matrix, noise
import spore as S
from spore import add_ellipsoid, tube, bezier, frame_along, smooth01, replace_mesh, link, MATS

V = 0.5
STRIDE = 0.7
DUTY = 0.66
T = STRIDE / (V * DUTY)
G = S.G
S.V = V
rng = random.Random(11)

PODS = [Vector((0.42, 0.3, 0.62)), Vector((0.38, -0.34, 0.6)), Vector((-0.42, 0.02, 0.66))]
SHOTS = [(2.1, 0, Vector((5.0, 0.6, 0.06))), (5.0, 1, Vector((4.6, -0.7, 0.06)))]   # release time, pod, impact offset from pod
FLIGHT = 1.0

def body_x(t): return V * t
def body_bob(t): return 0.012 * math.sin(2 * math.pi * t * 2 / T)
S.body_x = body_x
S.body_bob = body_bob

# ------------------------------------------------------------------ body
def build_body():
    SH = S.SHELVES
    bm = bmesh.new()
    add_ellipsoid(bm, Vector((0, 0, 0.36)), (1.25, 0.85, 0.24), seed=1)
    add_ellipsoid(bm, Vector((-0.2, 0, 0.33)), (1.0, 0.78, 0.22), seed=2)
    # staggered shelves: irregular heights, sizes and angles, overlapping like a bracket-fungus log
    for i in range(26):
        a = rng.uniform(0, 2 * math.pi)
        e = rng.uniform(0.82, 1.05)
        c = Vector((1.15 * e * math.cos(a), 0.8 * e * math.sin(a), rng.uniform(0.28, 0.6)))
        r = rng.uniform(0.22, 0.48)
        rot = Matrix.Rotation(a + rng.uniform(-0.4, 0.4), 3, 'Z') @ Matrix.Rotation(-rng.uniform(0.05, 0.45), 3, 'Y') \
            @ Matrix.Rotation(rng.uniform(-0.25, 0.25), 3, 'X')
        add_ellipsoid(bm, c, (r * 1.05, r * rng.uniform(0.9, 1.3), 0.06), rot=rot, wave=0.1, curl=0.05, seed=10 + i)
        SH.append((c, r * 1.2, rng.random()))
    # broad low caps grown together over the top, offset from each other
    for i in range(9):
        a = rng.uniform(0, 2 * math.pi); d = rng.uniform(0.0, 0.75)
        c = Vector((0.9 * d * math.cos(a) - 0.1, 0.6 * d * math.sin(a), 0.55 + 0.08 * (1 - d) + rng.uniform(-0.03, 0.03)))
        r = rng.uniform(0.3, 0.5)
        rot = Matrix.Rotation(rng.uniform(-0.2, 0.2), 3, 'X') @ Matrix.Rotation(rng.uniform(-0.2, 0.2), 3, 'Y')
        add_ellipsoid(bm, c, (r, r * rng.uniform(0.8, 1.0), 0.1), rot=rot, wave=0.07, curl=0.1, seed=40 + i)
        SH.append((c, r, rng.random()))
    # budding young caps
    for i in range(16):
        a = rng.uniform(0, 2 * math.pi)
        c = Vector((1.15 * math.cos(a), 0.82 * math.sin(a), rng.uniform(0.3, 0.6)))
        r = rng.uniform(0.07, 0.13)
        add_ellipsoid(bm, c + Vector((0, 0, 0.04)), (r, r, r * 0.45), curl=0.03, seed=80 + i)
        SH.append((c + Vector((0, 0, 0.04)), r, rng.random()))
    # raised lips round the pod sockets
    for p in PODS:
        add_ellipsoid(bm, p + Vector((0, 0, -0.03)), (0.27, 0.27, 0.12), wave=0.12, seed=int(p.x * 100) + 300)
        SH.append((p, 0.27, 0.5))
    me = bpy.data.meshes.new('body'); bm.to_mesh(me); bm.free()
    ob = link(bpy.data.objects.new('Body', me))
    bpy.context.view_layer.objects.active = ob; ob.select_set(True)
    m = ob.modifiers.new('rm', 'REMESH'); m.mode = 'VOXEL'; m.voxel_size = 0.02
    bpy.ops.object.modifier_apply(modifier='rm')
    for i, p in enumerate(PODS):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.2, location=p + Vector((0, 0, 0.06)), segments=24, ring_count=12)
        cut = bpy.context.active_object
        bpy.context.view_layer.objects.active = ob
        b = ob.modifiers.new('pit', 'BOOLEAN'); b.operation = 'DIFFERENCE'; b.object = cut
        bpy.ops.object.modifier_apply(modifier='pit')
        bpy.data.objects.remove(cut)
    s = ob.modifiers.new('sm', 'SMOOTH'); s.factor = 0.6; s.iterations = 3
    bpy.ops.object.modifier_apply(modifier='sm')
    d = ob.modifiers.new('dc', 'DECIMATE'); d.ratio = 0.12
    bpy.ops.object.modifier_apply(modifier='dc')
    me = ob.data
    zone, gill, hue = [], [], []
    for v in me.vertices:
        best, bd = None, 1e9
        for (c, r, h) in SH:
            dd = Vector((v.co.x - c.x, v.co.y - c.y)).length / r + abs(v.co.z - c.z) * 1.5
            if dd < bd: bd, best = dd, (c, r, h)
        c, r, h = best
        zone.append(min(Vector((v.co.x - c.x, v.co.y - c.y)).length / r, 1.2))
        gill.append(math.atan2(v.co.y - c.y, v.co.x - c.x) * (22 + 26 * r))
        hue.append(h)
    for an, vals in (('zone', zone), ('gill', gill), ('hue', hue)):
        at = me.attributes.new(an, 'FLOAT', 'POINT'); at.data.foreach_set('value', vals)
    me.shade_smooth(); me.materials.clear(); me.materials.append(MATS['body'])
    return ob

# ------------------------------------------------------------------ roots
ROOTS = []   # angle, size, phase, reach
def setup_roots():
    n = 11
    for k in range(n):
        a = 2 * math.pi * k / n + rng.uniform(-0.12, 0.12)
        big = k % 2 == 0
        ROOTS.append((a, 1.0 if big else 0.7, ((k * 4) % n) / n, 1.95 if big else 1.6))

DEPTH = -0.18

def plant_x(i, k):
    a, sz, ph, reach = ROOTS[i]
    ts = (k - ph) * T
    return V * ts + reach * math.cos(a) + STRIDE / 2

def tip_pos(i, t):
    a, sz, ph, reach = ROOTS[i]
    c = t / T + ph; k = math.floor(c); u = c - k
    y = reach * math.sin(a) * (1 + 0.05 * math.sin(k * 1.3 + i))
    if u < DUTY:
        return Vector((plant_x(i, k), y, DEPTH)), 0.0
    s = (u - DUTY) / (1 - DUTY)
    x0, x1 = plant_x(i, k), plant_x(i, k + 1)
    xs = x0 + (x1 - x0) * smooth01((s - 0.1) / 0.85)
    lift = math.sin(math.pi * s) ** 0.7
    z = DEPTH + 0.36 * lift * sz          # never more than a hand's height out of the ground
    return Vector((xs, y, z)), s

def root_geometry(t, verts, faces, uvs):
    bx = body_x(t); bz = body_bob(t)
    for i, (a, sz, ph, reach) in enumerate(ROOTS):
        u = Vector((math.cos(a), math.sin(a), 0))
        H = Vector((bx + 0.55 * u.x, 0.4 * u.y, 0.3 + bz))
        F, s = tip_pos(i, t)
        lift = math.sin(math.pi * s) if s > 0 else 0.0
        P1 = H + u * 0.55 + Vector((0, 0, -0.12))
        P2 = F + Vector((0, 0, 0.32 + 0.12 * lift)) - u * 0.45
        pts = bezier(H, P1, P2, F, 24)
        g = []
        for j, p in enumerate(pts):
            tt = j / 23
            amp = 0.07 * math.sin(math.pi * tt) * sz
            g.append(p + Vector((math.sin(tt * 8 + i), math.cos(tt * 6 + 2 * i), 0.4 * math.sin(tt * 10 + i))) * amp)
        radii = [0.21 * sz * (1 - j / 23) ** 1.1 + 0.014 for j in range(24)]
        tube(g, radii, ring=10, twist=2.0, ridge=0.14, ridge_k=4, verts=verts, faces=faces, uvs=uvs, gnarl=0.12)
        # forks that dive into the soil beside the main tip, or trail loose when it is lifted
        for bi, (bt, side) in enumerate(((0.5, 1), (0.68, -1), (0.82, 1))):
            j0 = int(bt * 23); p0 = g[j0]
            perp = Vector((-u.y, u.x, 0)) * side
            ln = (0.55 - 0.1 * bi) * sz
            if s == 0:
                p3 = p0 + u * ln * 0.6 + perp * ln * 0.55
                p3.z = DEPTH * 0.8
                c1 = p0 + u * ln * 0.3 + perp * 0.1
                c2 = p3 + Vector((0, 0, 0.18))
            else:
                p3 = p0 + u * ln * 0.3 + perp * ln * 0.4 + Vector((-0.1, 0, -0.05 - 0.15 * lift))
                p3.z = max(p3.z, 0.02)
                c1 = p0 + u * ln * 0.2; c2 = p3 + Vector((0.05, 0, 0.08))
            bp = bezier(p0, c1, c2, p3, 9)
            br = [radii[j0] * 0.5 * (1 - q / 8) + 0.006 for q in range(9)]
            tube(bp, br, ring=6, verts=verts, faces=faces, uvs=uvs)
        if s > 0.05:   # frayed hair roots hanging off a torn-out tip
            for q in range(5):
                rr = random.Random(i * 31 + q)
                p0 = g[-3 - q % 3]
                p3 = p0 + Vector((rr.uniform(-0.15, 0.1), rr.uniform(-0.1, 0.1), -0.15 - 0.1 * rr.random()))
                p3.z = max(p3.z, 0.01)
                tube(bezier(p0, p0 + Vector((0, 0, -0.05)), p3 + Vector((0.03, 0, 0.05)), p3, 6),
                     [0.018 * (1 - w / 5) + 0.004 for w in range(6)], ring=4, verts=verts, faces=faces, uvs=uvs)
    # a dense fringe of small roots dragging along the ground under the whole rim (not individually animated)
    for j in range(28):
        a = 2 * math.pi * j / 28 + 0.11 * math.sin(j * 7)
        u = Vector((math.cos(a), math.sin(a), 0))
        H = Vector((bx + 0.95 * u.x, 0.62 * u.y, 0.22 + bz))
        ln = 0.45 + 0.3 * abs(math.sin(j * 2.7))
        wig = 0.04 * math.sin(t * 4 + j)
        F = H + u * ln + Vector((-0.12 + wig, wig, 0)); F.z = 0.02
        tube(bezier(H, H + u * 0.15 + Vector((0, 0, -0.08)), F + Vector((0, 0, 0.06)) - u * 0.1, F, 8),
             [0.05 * (1 - w / 7) + 0.006 for w in range(8)], ring=5, verts=verts, faces=faces, uvs=uvs)

def events(t):
    ev = []
    for i, (a, sz, ph, reach) in enumerate(ROOTS):
        kmax = math.floor(t / T + ph) + 1
        for k in range(kmax - 3, kmax + 1):
            ts = (k - ph) * T
            y = reach * math.sin(a) * (1 + 0.05 * math.sin(k * 1.3 + i))
            p = Vector((plant_x(i, k), y, 0.0))
            if ts <= t: ev.append((ts, p, 'stab', i * 100 + k))
            if ts + DUTY * T <= t: ev.append((ts + DUTY * T, p, 'tear', i * 100 + k + 50))
    return ev

# ------------------------------------------------------------------ puffball pods
def pod_state(i, t):
    """(rise 0..1, squeeze 0..1, fullness 0..1) for pod i at time t."""
    rise, sq, full = 0.0, 0.0, 1.0
    for (tr, pi, off) in SHOTS:
        if pi != i: continue
        d = t - tr
        if -0.5 <= d < 0: rise = smooth01((d + 0.5) / 0.4)
        elif 0 <= d < 0.6: rise = 1.0
        elif 0.6 <= d < 1.2: rise = 1 - smooth01((d - 0.6) / 0.6)
        if -0.08 <= d < 0.07: sq = smooth01((d + 0.08) / 0.12)
        elif 0.07 <= d < 0.6: sq = 1.0 - 0.25 * smooth01((d - 0.07) / 0.5)
        elif 0.6 <= d < 2.4: sq = 0.75 * (1 - smooth01((d - 0.6) / 1.8))
        if d >= 0.0 and d < 2.4: full = 0.4 + 0.6 * smooth01((d - 0.6) / 1.8)
    return rise, sq, full

def pods(t):
    bx = body_x(t); bz = body_bob(t)
    nv, nf, nu = [], [], []
    tops = []
    for i, p in enumerate(PODS):
        rise, sq, full = pod_state(i, t)
        base = p + Vector((bx, 0, bz - 0.04))
        h = 0.18 * rise
        top = base + Vector((0, 0, 0.12 + h))
        o = bpy.data.objects[f'Pod{i}']
        o.location = top
        sxy = 1.0 + 0.22 * sq
        sz = 1.0 - 0.45 * sq
        o.scale = (sxy, sxy, sz)
        tops.append(top + Vector((0, 0, 0.16 * sz)))
        if h > 0.01:
            tube([base + Vector((0, 0, 0.1 + h * q / 5)) for q in range(6)], [0.15, 0.13, 0.12, 0.12, 0.13, 0.14],
                 ring=10, ridge=0.08, ridge_k=7, verts=nv, faces=nf, uvs=nu, cap_end=False)
    replace_mesh('Necks', nv, nf, MATS['stipe'], uvs=nu)
    return tops

def ball_traj(k, t):
    tr, pi, off = SHOTS[k]
    p0 = pods(tr)[pi] if False else None
    return None

POD_TOP_AT = {}
def pod_top_at(k):
    if k not in POD_TOP_AT:
        tr, pi, off = SHOTS[k]
        bx = body_x(tr); bz = body_bob(tr)
        POD_TOP_AT[k] = PODS[pi] + Vector((bx, 0, bz - 0.04 + 0.12 + 0.18 + 0.16 * 0.55))
    return POD_TOP_AT[k]

def impact_of(k):
    tr, pi, off = SHOTS[k]
    p = pod_top_at(k)
    return Vector((p.x + off.x, p.y + off.y, off.z))

def shots(t):
    rr = random.Random(5)
    ico = bmesh.new(); bmesh.ops.create_icosphere(ico, subdivisions=2, radius=1.0)
    iv = [v.co.copy() for v in ico.verts]; ifc = [[v.index for v in f.verts] for f in ico.faces]; ico.free()
    pv, pf, pfade = [], [], []
    mv, mf = [], []
    def mote(pos, r):
        b = len(mv)
        for (dx, dy, dz) in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)):
            mv.append(pos + Vector((dx, dy, dz)) * r)
        for f in ((0, 2, 4), (2, 1, 4), (1, 3, 4), (3, 0, 4), (2, 0, 5), (1, 2, 5), (3, 1, 5), (0, 3, 5)):
            mf.append(tuple(b + q for q in f))
    def puff(pos, rad, fade, flat=0.65):
        b = len(pv)
        for v in iv:
            pv.append(pos + Vector((v.x, v.y, v.z * flat)) * rad); pfade.append(fade)
        for f in ifc: pf.append(tuple(b + q for q in f))
    stains = []
    for k, (tr, pi, off) in enumerate(SHOTS):
        ball = bpy.data.objects[f'Ball{k}']
        d = t - tr
        p0 = pod_top_at(k); tgt = impact_of(k)
        v0 = (tgt - p0 - Vector((0, 0, -0.5 * G * FLIGHT ** 2))) / FLIGHT
        if 0 <= d <= FLIGHT:
            ball.hide_render = False
            ball.location = p0 + v0 * d + Vector((0, 0, -0.5 * G * d * d))
            ball.rotation_euler = (d * 6, d * 4, 0)
            for q in range(40):   # spore trail
                ts = rr.uniform(0, d); age = d - ts
                if age > 0.5: continue
                pos = p0 + v0 * ts + Vector((0, 0, -0.5 * G * ts * ts)) + Vector((rr.uniform(-1, 1), rr.uniform(-1, 1), rr.uniform(-.3, 1))) * age * 0.25
                mote(pos, 0.018 * (1 - age / 0.5))
        else:
            ball.hide_render = True
        # the squeeze: a short dusty jet out of the pod's mouth
        if 0 <= d < 1.4:
            top = p0
            for q in range(12):
                rq = random.Random(k * 100 + q)
                e = 1 - math.exp(-d * 3)
                pos = top + Vector((rq.uniform(-0.15, 0.15) + 0.3 * e * rq.random(), rq.uniform(-0.15, 0.15), 0.1 + e * rq.uniform(0.2, 0.7)))
                puff(pos, (0.06 + 0.18 * e) * rq.uniform(0.7, 1.2), max(0.0, 0.9 - d * 0.7), flat=1.0)
        tb = d - FLIGHT
        if tb >= 0:
            c = impact_of(k)
            stains.append((c, min(1.0, tb * 1.5)))
            rb = random.Random(7 + k)
            for q in range(36):
                ang = rb.uniform(0, 2 * math.pi); dist = rb.uniform(0.3, 2.3); delay = rb.uniform(0, 0.25)
                u = max(0.0, tb - delay); e = 1 - math.exp(-u * 2.2)
                pos = c + Vector((math.cos(ang) * dist * e, math.sin(ang) * dist * e * 0.8, 0.1 + rb.uniform(0.1, 0.8) * e + 0.08 * u))
                rad = (0.12 + rb.uniform(0.3, 0.6) * e) * (1 if u > 0 else 0.3)
                fade = max(0.0, min(1.0, 1.3 - u * 0.45)) * (1 if u > 0 else 0)
                if fade > 0: puff(pos, rad, fade)
            for q in range(120):
                ang = rb.uniform(0, 2 * math.pi); el = rb.uniform(0.1, 1.2); sp = rb.uniform(0.8, 3.0)
                e = (1 - math.exp(-tb * 1.8)) * sp
                r = rb.uniform(0.012, 0.026) * max(0.0, 1 - tb / 3.0)
                if r > 0.002:
                    mote(c + Vector((math.cos(ang) * e, math.sin(ang) * e * 0.8, 0.15 + el * e * 0.5 + 0.15 * tb)), r)
    replace_mesh('Puffs', pv, pf, MATS['puff'], attrs={'fade': ('FLOAT', pfade)} if pv else None)
    replace_mesh('Motes', mv, mf, MATS['mote'])
    for k in range(len(SHOTS)):
        st = bpy.data.objects[f'Stain{k}']
        if k < len(stains):
            c, s = stains[k]
            st.hide_render = False; st.location = (c.x, c.y, 0.01); st.scale = (1.5 * s + 0.01, 1.3 * s + 0.01, 1)
        else:
            st.hide_render = True

def mat_puffball():
    m = bpy.data.materials.new('Puffball'); nt = S.nodes(m)
    out = S.N(nt, 'ShaderNodeOutputMaterial')
    b = S.N(nt, 'ShaderNodeBsdfPrincipled', in_Roughness=0.8); S.L(nt, b, 0, out, 0)
    b.inputs['Subsurface Weight'].default_value = 0.1
    tc = S.N(nt, 'ShaderNodeTexCoord')
    vo = S.N(nt, 'ShaderNodeTexVoronoi', in_Scale=22.0); S.L(nt, tc, 'Object', vo, 0)
    nz = S.N(nt, 'ShaderNodeTexNoise', in_Scale=5.0, in_Detail=5.0); S.L(nt, tc, 'Object', nz, 0)
    base = S.ramp(nt, (nz, 'Fac'), [(0.35, (0.24, 0.16, 0.09)), (0.7, (0.42, 0.31, 0.18))])
    wart = S.N(nt, 'ShaderNodeMapRange', in_From_Min=0.05, in_From_Max=0.3, in_To_Min=1.0, in_To_Max=0.0, clamp=True)
    S.L(nt, vo, 'Distance', wart, 0)
    col = S.mix_rgb(nt, (wart, 0), (base, 0), (0.22, 0.14, 0.07))
    # the mouth on top glows when loaded
    sep = S.N(nt, 'ShaderNodeSeparateXYZ'); S.L(nt, tc, 'Normal', sep, 0)
    mouth = S.N(nt, 'ShaderNodeMapRange', in_From_Min=0.93, in_From_Max=0.99, in_To_Min=0.0, in_To_Max=1.0, clamp=True)
    S.L(nt, sep, 2, mouth, 0)
    col2 = S.mix_rgb(nt, (mouth, 0), (col, 0), (0.08, 0.04, 0.02))
    S.L(nt, col2, 0, b, 'Base Color')
    b.inputs['Emission Color'].default_value = (1.0, 0.6, 0.18, 1)
    em = S.math_node(nt, 'MULTIPLY', (mouth, 0), None, vb=3.0); S.L(nt, em, 0, b, 'Emission Strength')
    bump = S.N(nt, 'ShaderNodeBump', in_Strength=0.5, in_Distance=0.02)
    S.L(nt, wart, 0, bump, 'Height'); S.L(nt, bump, 0, b, 'Normal')
    return m

def pod_mesh(name):
    bm = bmesh.new()
    add_ellipsoid(bm, Vector((0, 0, 0)), (0.17, 0.17, 0.16), seed=7)
    for v in bm.verts:   # pinched mouth on top
        if v.co.z > 0.12: v.co.z -= (v.co.z - 0.12) * 0.6
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); me.shade_smooth()
    me.materials.append(MATS['puffball'])
    return me

def ball_mesh(name):
    bm = bmesh.new()
    res = bmesh.ops.create_icosphere(bm, subdivisions=3, radius=0.13)
    for v in bm.verts: v.co *= 1 + 0.12 * noise.noise(v.co * 30)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); me.shade_smooth()
    me.materials.append(MATS['ballmat'])
    return me

# ------------------------------------------------------------------ scene
_orig_setup = S.setup_scene
def setup_scene(res):
    S.build_body = build_body
    S.setup_legs = setup_roots
    _orig_setup(res)
    for n in ('HeldCap', 'FlyCap', 'PitCap0', 'PitCap1', 'PitCap2'):
        bpy.data.objects.remove(bpy.data.objects[n])
    MATS['puffball'] = mat_puffball()
    bm_ = bpy.data.materials.new('Ball'); nt = S.nodes(bm_)
    o = S.N(nt, 'ShaderNodeOutputMaterial'); b = S.N(nt, 'ShaderNodeBsdfPrincipled', in_Roughness=0.9)
    b.inputs['Base Color'].default_value = (0.3, 0.19, 0.08, 1)
    b.inputs['Emission Color'].default_value = (1.0, 0.6, 0.2, 1); b.inputs['Emission Strength'].default_value = 0.2
    S.L(nt, b, 0, o, 0); MATS['ballmat'] = bm_
    for i in range(len(PODS)):
        link(bpy.data.objects.new(f'Pod{i}', pod_mesh(f'pod{i}')))
    st0 = bpy.data.objects['Stain']
    for k in range(len(SHOTS)):
        c = st0.copy(); c.name = f'Stain{k}'; link(c)
        link(bpy.data.objects.new(f'Ball{k}', ball_mesh(f'ball{k}')))

S.CAMS.update({
    'hero': (Vector((3.3, -3.9, 1.3)), Vector((0.2, 0.0, 0.3)), 40),
    'side': (Vector((0.0, -6.0, 0.7)), Vector((0.0, 0.0, 0.35)), 45),
    'rear': (Vector((-3.6, 3.2, 2.0)), Vector((0.0, 0.0, 0.4)), 40),
    'game': (Vector((-3.0, -5.0, 7.5)), Vector((0.3, 0.0, 0.2)), 40),
    'wide': (Vector((1.6, -9.0, 2.6)), Vector((2.8, 0.0, 0.4)), 30),
    'walk': (Vector((2.6, -3.6, 0.75)), Vector((-0.1, 0.0, 0.25)), 32),
    'low': (Vector((1.4, -2.6, 0.35)), Vector((-0.3, -0.6, 0.15)), 28),
})

def update(t):
    body = bpy.data.objects['Body']
    body.location = (body_x(t), 0, body_bob(t))
    body.rotation_euler = (0.01 * math.sin(2 * math.pi * t * 2 / T), 0.008 * math.sin(2 * math.pi * t * 3 / T + 1), 0)
    verts, faces, uvs = [], [], []
    root_geometry(t, verts, faces, uvs)
    replace_mesh('Roots', verts, faces, MATS['root'], uvs=uvs)
    S.debris_geometry(t, events(t))
    pods(t)
    shots(t)

def set_cam(name, t):
    if name == 'film':
        a, b = S.CAMS['walk'], S.CAMS['wide']
        u = smooth01((t - 1.0) / 1.0)
        if t > 3.6:   # back in close for the second shot
            u = 1 - smooth01((t - 3.6) / 1.0)
        off = a[0].lerp(b[0], u); look = a[1].lerp(b[1], u); lens = a[2] + (b[2] - a[2]) * u
        S.CAMS['_f'] = (off, look, lens)
        S.set_cam('_f', t)
    else:
        S.set_cam(name, t)

if __name__ == '__main__':
    a = sys.argv[1:]
    mode = a[0]
    if mode == 'still':
        f, cam, outp = float(a[1]), a[2], a[3]
        res = tuple(int(x) for x in a[4].split('x')) if len(a) > 4 else (1280, 720)
        setup_scene(res)
        t = f / S.FPS
        update(t); set_cam(cam, t)
        tr = {n: sum(len(p.vertices) - 2 for p in bpy.data.objects[n].data.polygons) for n in ('Body', 'Roots', 'Pod0')}
        print('TRIS', tr)
        bpy.context.scene.render.filepath = outp
        bpy.ops.render.render(write_still=True)
    else:
        cam, f0, f1, outd = a[1], int(a[2]), int(a[3]), a[4]
        res = tuple(int(x) for x in a[5].split('x')) if len(a) > 5 else (960, 540)
        setup_scene(res)
        bpy.context.scene.cycles.samples = int(a[6]) if len(a) > 6 else 24
        for f in range(f0, f1):
            t = f / S.FPS
            update(t); set_cam(cam, t)
            bpy.context.scene.render.filepath = f'{outd}/f{f:04d}.png'
            bpy.ops.render.render(write_still=True)
            print('frame', f, flush=True)
