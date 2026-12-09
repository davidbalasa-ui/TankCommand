"""Spore faction sample: a low walking fungal vehicle with root legs and a sling arm.
Everything time-dependent is a pure function of time, so any frame can be rendered alone.
Usage: python spore.py still <frame> <cam> <out.png> [res]   |   python spore.py anim <cam> <f0> <f1> <outdir> [res]
"""
import sys, math, random
import bpy, bmesh
from mathutils import Vector, Matrix, noise

FPS = 24
V = 0.55                     # body speed, units/s (+X)
S = 0.85                     # stride length
DUTY = 0.68
T = S / (V * DUTY)           # gait cycle seconds
G = 4.9
BODY_Z = 0.0                 # body object origin height (geometry is modelled in place)

rng = random.Random(7)

# ----------------------------------------------------------------- materials
def nodes(mat):
    mat.use_nodes = True
    nt = mat.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    return nt

def N(nt, kind, **kw):
    n = nt.nodes.new(kind)
    for k, v in kw.items():
        if k.startswith('in_'):
            n.inputs[k[3:].replace('_', ' ')].default_value = v
        else:
            setattr(n, k, v)
    return n

def L(nt, a, ao, b, bi):
    if a.bl_idname == 'ShaderNodeMix' and ao == 0 and a.data_type == 'RGBA':
        ao = 2
    nt.links.new(a.outputs[ao], b.inputs[bi])

def math_node(nt, op, a=None, b=None, va=0.0, vb=0.0, clamp=False):
    m = N(nt, 'ShaderNodeMath', operation=op, use_clamp=clamp)
    m.inputs[0].default_value = va
    m.inputs[1].default_value = vb
    if a is not None: L(nt, a[0], a[1], m, 0)
    if b is not None: L(nt, b[0], b[1], m, 1)
    return m

def ramp(nt, src, stops):
    r = N(nt, 'ShaderNodeValToRGB')
    cr = r.color_ramp
    while len(cr.elements) < len(stops):
        cr.elements.new(0.5)
    for e, (p, c) in zip(cr.elements, stops):
        e.position = p
        e.color = (*c, 1.0)
    L(nt, src[0], src[1], r, 0)
    return r

def mix_rgb(nt, fac, a, b, blend='MIX'):
    m = N(nt, 'ShaderNodeMix', data_type='RGBA', blend_type=blend)
    if isinstance(fac, tuple): L(nt, fac[0], fac[1], m, 0)
    else: m.inputs[0].default_value = fac
    for idx, src in ((6, a), (7, b)):
        if isinstance(src, tuple) and len(src) == 2 and not isinstance(src[0], float):
            L(nt, src[0], src[1], m, idx)
        else:
            m.inputs[idx].default_value = (*src, 1.0)
    return m

def mat_body():
    m = bpy.data.materials.new('FungusBody')
    nt = nodes(m)
    out = N(nt, 'ShaderNodeOutputMaterial')
    bsdf = N(nt, 'ShaderNodeBsdfPrincipled', in_Roughness=0.62)
    bsdf.inputs['Subsurface Weight'].default_value = 0.08
    bsdf.inputs['Subsurface Radius'].default_value = (0.05, 0.03, 0.02)
    L(nt, bsdf, 0, out, 0)
    tc = N(nt, 'ShaderNodeTexCoord')
    sep = N(nt, 'ShaderNodeSeparateXYZ'); L(nt, tc, 'Normal', sep, 0)
    under = N(nt, 'ShaderNodeMapRange', in_From_Min=-0.05, in_From_Max=-0.55, in_To_Min=0.0, in_To_Max=1.0, clamp=True)
    L(nt, sep, 2, under, 0)
    az = N(nt, 'ShaderNodeAttribute', attribute_name='zone')
    aa = N(nt, 'ShaderNodeAttribute', attribute_name='gill')
    ah = N(nt, 'ShaderNodeAttribute', attribute_name='hue')
    # noise to wobble the growth bands
    nz = N(nt, 'ShaderNodeTexNoise', in_Scale=3.0, in_Detail=4.0)
    L(nt, tc, 'Object', nz, 0)
    wob = math_node(nt, 'MULTIPLY', (nz, 'Fac'), None, vb=0.35)
    zb = math_node(nt, 'ADD', (az, 'Fac'), (wob, 0))
    bands = math_node(nt, 'MULTIPLY', (zb, 0), None, vb=15.0)
    bands = math_node(nt, 'SINE', (bands, 0))
    bands = math_node(nt, 'MULTIPLY_ADD', (bands, 0), None, vb=0.5)
    bands.inputs[2].default_value = 0.5
    top = ramp(nt, (bands, 0), [(0.0, (0.13, 0.065, 0.03)), (0.5, (0.27, 0.14, 0.06)), (1.0, (0.42, 0.27, 0.12))])
    # pale growing margin
    margin = N(nt, 'ShaderNodeMapRange', in_From_Min=0.9, in_From_Max=1.05, in_To_Min=0.0, in_To_Max=0.85, clamp=True)
    L(nt, zb, 0, margin, 0)
    top2 = mix_rgb(nt, (margin, 0), (top, 0), (0.62, 0.5, 0.34))
    # some caps carry a dusky violet-grey bloom
    hueF = N(nt, 'ShaderNodeMapRange', in_From_Min=0.62, in_From_Max=0.8, in_To_Min=0.0, in_To_Max=0.75, clamp=True)
    L(nt, ah, 'Fac', hueF, 0)
    top3 = mix_rgb(nt, (hueF, 0), (top2, 0), (0.22, 0.15, 0.19), blend='MIX')
    # mottling
    mot = N(nt, 'ShaderNodeTexNoise', in_Scale=14.0, in_Detail=6.0)
    L(nt, tc, 'Object', mot, 0)
    mr = ramp(nt, (mot, 'Fac'), [(0.35, (0.75, 0.72, 0.7)), (0.65, (1.0, 1.0, 1.0))])
    top4 = mix_rgb(nt, 1.0, (top3, 0), (mr, 0), blend='MULTIPLY')
    # gills underneath
    gl = math_node(nt, 'SINE', (aa, 'Fac'))
    gl = math_node(nt, 'ABSOLUTE', (gl, 0))
    gl = math_node(nt, 'POWER', (gl, 0), None, vb=0.6)
    gcol = ramp(nt, (gl, 0), [(0.0, (0.22, 0.11, 0.05)), (1.0, (0.80, 0.62, 0.36))])
    col = mix_rgb(nt, (under, 0), (top4, 0), (gcol, 0))
    L(nt, col, 2, bsdf, 'Base Color')
    # warm glow deep in the gills
    deep = N(nt, 'ShaderNodeMapRange', in_From_Min=0.9, in_From_Max=0.2, in_To_Min=0.0, in_To_Max=1.0, clamp=True)
    L(nt, az, 'Fac', deep, 0)
    gw = math_node(nt, 'MULTIPLY', (deep, 0), (under, 0))
    gw = math_node(nt, 'MULTIPLY', (gw, 0), (gl, 0))
    gw = math_node(nt, 'MULTIPLY', (gw, 0), None, vb=1.4)
    bsdf.inputs['Emission Color'].default_value = (1.0, 0.52, 0.14, 1)
    L(nt, gw, 0, bsdf, 'Emission Strength')
    # bump: velvet + bands + gills
    bn = N(nt, 'ShaderNodeTexNoise', in_Scale=45.0, in_Detail=8.0)
    L(nt, tc, 'Object', bn, 0)
    h = math_node(nt, 'MULTIPLY_ADD', (bands, 0), None, vb=0.3); L(nt, bn, 'Fac', h, 2)
    h2 = math_node(nt, 'MULTIPLY_ADD', (gl, 0), (under, 0)); L(nt, h, 0, h2, 2)
    bump = N(nt, 'ShaderNodeBump', in_Strength=0.35, in_Distance=0.02)
    L(nt, h2, 0, bump, 'Height')
    L(nt, bump, 0, bsdf, 'Normal')
    return m

def mat_uv_fibre(name, dark, light, streak_scale=(3.0, 26.0), tip=None, ret=None, glow=None):
    m = bpy.data.materials.new(name)
    nt = nodes(m)
    out = N(nt, 'ShaderNodeOutputMaterial')
    bsdf = N(nt, 'ShaderNodeBsdfPrincipled', in_Roughness=0.75)
    L(nt, bsdf, 0, out, 0)
    tc = N(nt, 'ShaderNodeTexCoord')
    mp = N(nt, 'ShaderNodeMapping')
    mp.inputs['Scale'].default_value = (streak_scale[0], streak_scale[1], 1.0)
    L(nt, tc, 'UV', mp, 0)
    nz = N(nt, 'ShaderNodeTexNoise', in_Scale=4.0, in_Detail=8.0, in_Roughness=0.65)
    L(nt, mp, 0, nz, 0)
    r = ramp(nt, (nz, 'Fac'), [(0.35, dark), (0.7, light)])
    col = r
    if ret:   # reticulate netting (bolete stipe)
        vo = N(nt, 'ShaderNodeTexVoronoi', feature='DISTANCE_TO_EDGE', in_Scale=9.0)
        mp2 = N(nt, 'ShaderNodeMapping'); mp2.inputs['Scale'].default_value = (2.0, 9.0, 1.0)
        L(nt, tc, 'UV', mp2, 0); L(nt, mp2, 0, vo, 0)
        e = N(nt, 'ShaderNodeMapRange', in_From_Min=0.0, in_From_Max=0.06, in_To_Min=1.0, in_To_Max=0.0, clamp=True)
        L(nt, vo, 'Distance', e, 0)
        col = mix_rgb(nt, (e, 0), (r, 0), ret)
    if tip:   # soil-caked tips
        sep = N(nt, 'ShaderNodeSeparateXYZ'); L(nt, tc, 'UV', sep, 0)
        f = N(nt, 'ShaderNodeMapRange', in_From_Min=tip[0], in_From_Max=1.0, in_To_Min=0.0, in_To_Max=0.9, clamp=True)
        L(nt, sep, 1, f, 0)
        col = mix_rgb(nt, (f, 0), (col, 0) if not isinstance(col, tuple) else col, tip[1])
    L(nt, col, 2 if col.bl_idname == 'ShaderNodeMix' else 0, bsdf, 'Base Color')
    if glow:
        bsdf.inputs['Emission Color'].default_value = (*glow[0], 1)
        bsdf.inputs['Emission Strength'].default_value = glow[1]
    bump = N(nt, 'ShaderNodeBump', in_Strength=0.6, in_Distance=0.03)
    L(nt, nz, 'Fac', bump, 'Height'); L(nt, bump, 0, bsdf, 'Normal')
    return m

def mat_cap():
    """Dense bolete-like spore cap: velvet chestnut top, glowing gold pores below."""
    m = bpy.data.materials.new('SporeCap')
    nt = nodes(m)
    out = N(nt, 'ShaderNodeOutputMaterial')
    bsdf = N(nt, 'ShaderNodeBsdfPrincipled', in_Roughness=0.7)
    L(nt, bsdf, 0, out, 0)
    tc = N(nt, 'ShaderNodeTexCoord')
    sep = N(nt, 'ShaderNodeSeparateXYZ'); L(nt, tc, 'Normal', sep, 0)
    under = N(nt, 'ShaderNodeMapRange', in_From_Min=-0.1, in_From_Max=-0.5, in_To_Min=0.0, in_To_Max=1.0, clamp=True)
    L(nt, sep, 2, under, 0)
    nz = N(nt, 'ShaderNodeTexNoise', in_Scale=9.0, in_Detail=6.0); L(nt, tc, 'Object', nz, 0)
    topc = ramp(nt, (nz, 'Fac'), [(0.3, (0.17, 0.065, 0.03)), (0.7, (0.38, 0.17, 0.07))])
    vo = N(nt, 'ShaderNodeTexVoronoi', in_Scale=60.0); L(nt, tc, 'Object', vo, 0)
    pr = ramp(nt, (vo, 'Distance'), [(0.0, (0.35, 0.18, 0.03)), (0.5, (0.95, 0.72, 0.25))])
    col = mix_rgb(nt, (under, 0), (topc, 0), (pr, 0))
    L(nt, col, 2, bsdf, 'Base Color')
    bsdf.inputs['Emission Color'].default_value = (1.0, 0.62, 0.18, 1)
    e = math_node(nt, 'MULTIPLY', (under, 0), None, vb=3.0)
    L(nt, e, 0, bsdf, 'Emission Strength')
    bump = N(nt, 'ShaderNodeBump', in_Strength=0.4, in_Distance=0.02)
    L(nt, vo, 'Distance', bump, 'Height'); L(nt, bump, 0, bsdf, 'Normal')
    return m

def mat_attr_color(name, attr, rough=0.9, emission=None):
    m = bpy.data.materials.new(name)
    nt = nodes(m)
    out = N(nt, 'ShaderNodeOutputMaterial')
    bsdf = N(nt, 'ShaderNodeBsdfPrincipled', in_Roughness=rough)
    L(nt, bsdf, 0, out, 0)
    a = N(nt, 'ShaderNodeAttribute', attribute_name=attr)
    L(nt, a, 'Color', bsdf, 'Base Color')
    return m

def mat_puff():
    m = bpy.data.materials.new('SporePuff')
    nt = nodes(m)
    out = N(nt, 'ShaderNodeOutputMaterial')
    fade = N(nt, 'ShaderNodeAttribute', attribute_name='fade')
    lw = N(nt, 'ShaderNodeLayerWeight', in_Blend=0.5)
    facing = math_node(nt, 'SUBTRACT', None, (lw, 'Facing'), va=1.0)
    facing = math_node(nt, 'POWER', (facing, 0), None, vb=1.3)
    nz = N(nt, 'ShaderNodeTexNoise', in_Scale=7.0, in_Detail=5.0)
    alpha = math_node(nt, 'MULTIPLY', (facing, 0), (fade, 'Fac'))
    alpha = math_node(nt, 'MULTIPLY', (alpha, 0), (nz, 'Fac'), clamp=True)
    alpha = math_node(nt, 'MULTIPLY', (alpha, 0), None, vb=0.75, clamp=True)
    tr = N(nt, 'ShaderNodeBsdfTransparent')
    bs = N(nt, 'ShaderNodeBsdfPrincipled', in_Roughness=1.0)
    bs.inputs['Base Color'].default_value = (0.55, 0.45, 0.2, 1)
    bs.inputs['Emission Color'].default_value = (1.0, 0.7, 0.3, 1)
    bs.inputs['Emission Strength'].default_value = 0.25
    mx = N(nt, 'ShaderNodeMixShader')
    L(nt, alpha, 0, mx, 0); L(nt, tr, 0, mx, 1); L(nt, bs, 0, mx, 2)
    L(nt, mx, 0, out, 0)
    return m

def mat_ground():
    m = bpy.data.materials.new('Ground')
    nt = nodes(m)
    out = N(nt, 'ShaderNodeOutputMaterial')
    bsdf = N(nt, 'ShaderNodeBsdfPrincipled', in_Roughness=0.95)
    L(nt, bsdf, 0, out, 0)
    tc = N(nt, 'ShaderNodeTexCoord')
    nz = N(nt, 'ShaderNodeTexNoise', in_Scale=0.35, in_Detail=6.0); L(nt, tc, 'Object', nz, 0)
    r = ramp(nt, (nz, 'Fac'), [(0.4, (0.16, 0.12, 0.07)), (0.6, (0.20, 0.21, 0.09))])
    n2 = N(nt, 'ShaderNodeTexNoise', in_Scale=8.0, in_Detail=8.0); L(nt, tc, 'Object', n2, 0)
    r2 = ramp(nt, (n2, 'Fac'), [(0.3, (0.7, 0.7, 0.7)), (0.7, (1.1, 1.1, 1.1))])
    c = mix_rgb(nt, 1.0, (r, 0), (r2, 0), blend='MULTIPLY')
    L(nt, c, 2, bsdf, 'Base Color')
    bump = N(nt, 'ShaderNodeBump', in_Strength=0.5, in_Distance=0.05)
    L(nt, n2, 'Fac', bump, 'Height'); L(nt, bump, 0, bsdf, 'Normal')
    return m

# ----------------------------------------------------------------- geometry helpers
def link(obj):
    bpy.context.scene.collection.objects.link(obj)
    return obj

def mesh_obj(name, verts, faces, mat=None, uvs=None, attrs=None, smooth=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    if uvs is not None:
        uvl = me.uv_layers.new(name='UVMap')
        for poly in me.polygons:
            for li in poly.loop_indices:
                uvl.data[li].uv = uvs[me.loops[li].vertex_index]
    if attrs:
        for an, (kind, vals) in attrs.items():
            if kind == 'FLOAT':
                at = me.attributes.new(an, 'FLOAT', 'POINT')
                at.data.foreach_set('value', vals)
            else:
                at = me.color_attributes.new(an, 'FLOAT_COLOR', 'POINT')
                flat = []
                for c in vals: flat.extend(c)
                at.data.foreach_set('color', flat)
    if smooth:
        me.shade_smooth()
    ob = bpy.data.objects.new(name, me)
    if mat: me.materials.append(mat)
    return ob

def replace_mesh(name, verts, faces, mat, uvs=None, attrs=None):
    old = bpy.data.objects.get(name)
    if old:
        me = old.data
        bpy.data.objects.remove(old)
        bpy.data.meshes.remove(me)
    if not verts:
        return None
    return link(mesh_obj(name, verts, faces, mat, uvs, attrs))

def frame_along(tan, up=Vector((0, 0, 1))):
    t = tan.normalized()
    side = t.cross(up)
    if side.length < 1e-4: side = t.cross(Vector((0, 1, 0)))
    side.normalize()
    n = side.cross(t).normalized()
    return t, side, n

def tube(path, radii, ring=8, twist=0.0, ridge=0.0, ridge_k=5, verts=None, faces=None, uvs=None, cap_end=True, gnarl=None):
    """Sweep a ring along a polyline. Returns appended verts/faces/uvs."""
    base = len(verts)
    n = len(path)
    prev_side = None
    total = 0.0
    lens = [0.0]
    for i in range(1, n):
        total += (path[i] - path[i - 1]).length
        lens.append(total)
    for i, p in enumerate(path):
        tan = (path[min(i + 1, n - 1)] - path[max(i - 1, 0)])
        t, side, nn = frame_along(tan)
        if prev_side is not None and side.dot(prev_side) < 0:
            side, nn = -side, -nn
        prev_side = side
        for k in range(ring):
            a = 2 * math.pi * k / ring + twist * i / n
            rr = radii[i] * (1.0 + ridge * math.sin(ridge_k * a + 0.7 * i))
            if gnarl:
                rr *= 1.0 + gnarl * noise.noise(Vector((p.x * 3 + k, p.y * 3, p.z * 3)))
            v = p + (side * math.cos(a) + nn * math.sin(a)) * rr
            verts.append(v)
            uvs.append((k / ring, lens[i] / max(total, 1e-6)))
    for i in range(n - 1):
        for k in range(ring):
            a = base + i * ring + k
            b = base + i * ring + (k + 1) % ring
            c = base + (i + 1) * ring + (k + 1) % ring
            d = base + (i + 1) * ring + k
            faces.append((a, b, c, d))
    if cap_end:
        tipi = len(verts)
        tv = path[-1] + (path[-1] - path[-2]).normalized() * radii[-1]
        verts.append(tv); uvs.append((0.5, 1.0))
        for k in range(ring):
            faces.append((base + (n - 1) * ring + k, base + (n - 1) * ring + (k + 1) % ring, tipi))
    return verts, faces, uvs

def bezier(p0, p1, p2, p3, n):
    pts = []
    for i in range(n):
        t = i / (n - 1)
        u = 1 - t
        pts.append(p0 * u**3 + p1 * 3 * u * u * t + p2 * 3 * u * t * t + p3 * t**3)
    return pts

def smooth01(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)

# ----------------------------------------------------------------- body (static)
SHELVES = []   # (center, radius, hue)
PIT = Vector((-0.62, 0.0, 1.02))
ARM_BASE = Vector((0.78, 0.0, 0.95))

def add_ellipsoid(bm, c, r, rot=None, wave=0.0, wave_k=7, curl=0.0, seed=0):
    res = bmesh.ops.create_uvsphere(bm, u_segments=40, v_segments=20, radius=1.0)
    vs = res['verts']
    rr = random.Random(seed)
    ph = rr.random() * 6.28
    for v in vs:
        x, y, z = v.co
        ang = math.atan2(y, x)
        rad = math.sqrt(x * x + y * y)
        w = 1.0 + wave * (math.sin(wave_k * ang + ph) * 0.6 + math.sin((wave_k * 2 + 1) * ang + ph * 2) * 0.4) * rad
        x, y = x * w, y * w
        z = z - curl * rad ** 3      # margin curls down
        v.co = Vector((x * r[0], y * r[1], z * r[2]))
        if rot: v.co = rot @ v.co
        v.co += c

def build_body():
    bm = bmesh.new()
    # low core mass
    add_ellipsoid(bm, Vector((0, 0, 0.72)), (1.2, 0.78, 0.36), seed=1)
    add_ellipsoid(bm, Vector((-0.25, 0, 0.62)), (0.9, 0.7, 0.3), seed=2)
    # tiered bracket shelves round the flanks (two tiers), growing outward and up
    k = 0
    for tier, (zc, rad, tilt) in enumerate(((0.62, 0.46, 0.18), (0.86, 0.40, 0.28))):
        count = 9 if tier == 0 else 7
        for i in range(count):
            a = 2 * math.pi * (i + 0.5 * tier + rng.uniform(-0.15, 0.15)) / count
            ex, ey = 1.05 * math.cos(a), 0.7 * math.sin(a)
            if tier == 1 and math.cos(a) > 0.75:   # keep the front clear for the sling arm
                continue
            c = Vector((ex, ey, zc + rng.uniform(-0.05, 0.05)))
            r = rad * rng.uniform(0.85, 1.15)
            rot = Matrix.Rotation(a, 3, 'Z') @ Matrix.Rotation(-tilt, 3, 'Y')
            add_ellipsoid(bm, c, (r * 1.05, r * 1.2, 0.075), rot=rot, wave=0.09, curl=0.05, seed=10 + k)
            SHELVES.append((c, r * 1.2, rng.random()))
            k += 1
    # overlapping broad caps on top, flowing into each other like a dense cluster
    tops = [((0.15, 0.25, 1.08), 0.62), ((0.3, -0.3, 1.05), 0.55), ((-0.35, 0.35, 1.0), 0.5),
            ((-0.25, -0.38, 1.02), 0.52), ((-0.05, 0.0, 1.16), 0.5), ((0.55, 0.05, 0.98), 0.4),
            ((-0.75, 0.15, 0.9), 0.38), ((-0.8, -0.25, 0.88), 0.34)]
    for i, (c, r) in enumerate(tops):
        rot = Matrix.Rotation(rng.uniform(-0.15, 0.15), 3, 'X') @ Matrix.Rotation(rng.uniform(-0.15, 0.15), 3, 'Y')
        add_ellipsoid(bm, Vector(c), (r, r * rng.uniform(0.85, 1.0), 0.14), rot=rot, wave=0.06, curl=0.11, seed=40 + i)
        SHELVES.append((Vector(c), r, rng.random()))
    # small young caps budding near the margins
    for i in range(14):
        a = rng.uniform(0, 2 * math.pi)
        c = Vector((1.15 * math.cos(a), 0.85 * math.sin(a), rng.uniform(0.45, 0.95)))
        if math.cos(a) > 0.8 and c.z > 0.8: continue
        r = rng.uniform(0.09, 0.16)
        add_ellipsoid(bm, c + Vector((0, 0, 0.05)), (r, r, r * 0.45), wave=0.04, curl=0.03, seed=80 + i)
        add_ellipsoid(bm, c - Vector((0, 0, 0.02)), (r * 0.35, r * 0.35, r * 0.6), seed=120 + i)
        SHELVES.append((c + Vector((0, 0, 0.05)), r, rng.random()))
    # fleshy collar the sling arm grows from
    add_ellipsoid(bm, ARM_BASE + Vector((0, 0, -0.05)), (0.24, 0.24, 0.2), seed=200)
    me = bpy.data.meshes.new('body')
    bm.to_mesh(me)
    bm.free()
    ob = link(bpy.data.objects.new('Body', me))
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    m = ob.modifiers.new('rm', 'REMESH'); m.mode = 'VOXEL'; m.voxel_size = 0.022
    bpy.ops.object.modifier_apply(modifier='rm')
    # the brood pit the arm reloads from
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.3, location=PIT + Vector((0, 0, 0.12)), segments=32, ring_count=16)
    cut = bpy.context.active_object
    cut.scale = (1.0, 1.15, 0.8)
    bpy.context.view_layer.objects.active = ob
    b = ob.modifiers.new('pit', 'BOOLEAN'); b.operation = 'DIFFERENCE'; b.object = cut
    bpy.ops.object.modifier_apply(modifier='pit')
    bpy.data.objects.remove(cut)
    s = ob.modifiers.new('sm', 'SMOOTH'); s.factor = 0.6; s.iterations = 3
    bpy.ops.object.modifier_apply(modifier='sm')
    d = ob.modifiers.new('dc', 'DECIMATE'); d.ratio = 0.12
    bpy.ops.object.modifier_apply(modifier='dc')
    me = ob.data
    # per-vertex growth attributes: distance from the nearest cap's centre, gill angle, hue
    zone, gill, hue = [], [], []
    for v in me.vertices:
        best, bd = None, 1e9
        for (c, r, h) in SHELVES:
            dxy = (Vector((v.co.x - c.x, v.co.y - c.y))).length
            dd = dxy / r + abs(v.co.z - c.z) * 1.5
            if dd < bd: bd, best = dd, (c, r, h)
        c, r, h = best
        d = Vector((v.co.x - c.x, v.co.y - c.y)).length / r
        zone.append(min(d, 1.2))
        gill.append(math.atan2(v.co.y - c.y, v.co.x - c.x) * (22 + 26 * r))
        hue.append(h)
    for an, vals in (('zone', zone), ('gill', gill), ('hue', hue)):
        at = me.attributes.new(an, 'FLOAT', 'POINT'); at.data.foreach_set('value', vals)
    me.shade_smooth()
    me.materials.clear()
    me.materials.append(MATS['body'])
    return ob

def cap_mesh(name, scale=1.0):
    bm = bmesh.new()
    add_ellipsoid(bm, Vector((0, 0, 0.0)), (0.2 * scale, 0.2 * scale, 0.13 * scale), wave=0.03, curl=0.02, seed=300)
    for v in bm.verts:   # flatten the underside into a pore surface
        if v.co.z < -0.03 * scale: v.co.z = -0.03 * scale - (v.co.z + 0.03 * scale) * 0.25
    add_ellipsoid(bm, Vector((0, 0, -0.06 * scale)), (0.09 * scale, 0.09 * scale, 0.08 * scale), seed=301)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    me.shade_smooth(); me.materials.append(MATS['cap'])
    return me

# ----------------------------------------------------------------- motion
def body_x(t): return V * t
def body_bob(t): return 0.035 * math.sin(2 * math.pi * t * 3 / T) + 0.015 * math.sin(2 * math.pi * t / T)

LEGS = []   # (hip_rel, side_sign, phase)
def setup_legs():
    hips = [(0.75, 1, 0.0), (0.0, 1, 0.33), (-0.75, 1, 0.66), (0.75, -1, 0.5), (0.0, -1, 0.83), (-0.75, -1, 0.16)]
    for hx, sd, ph in hips:
        LEGS.append((Vector((hx, 0.55 * sd, 0.5)), sd, ph))

FOOT_Y = 1.8
DEPTH = -0.28

def plant_x(leg, k):
    hip, sd, ph = leg
    ts = (k - ph) * T
    return hip.x + V * ts + S / 2

def foot_pos(leg, t):
    hip, sd, ph = leg
    c = t / T + ph
    k = math.floor(c); u = c - k
    ts = (k - ph) * T
    fy = sd * FOOT_Y * (1.0 + 0.06 * math.sin(k * 1.7 + hip.x))
    if u < DUTY:
        return Vector((plant_x(leg, k), fy, DEPTH)), 0.0
    s = (u - DUTY) / (1 - DUTY)
    x0, x1 = plant_x(leg, k), plant_x(leg, k + 1)
    # tear out first (up and slightly back), then swing forward and stab down hard
    xs = x0 + (x1 - x0) * smooth01((s - 0.12) / 0.8)
    lift = math.sin(math.pi * min(1.0, s * 1.08)) ** 0.6
    z = DEPTH + 0.95 * lift
    if s > 0.85: z = DEPTH + (z - DEPTH) * (1 - (s - 0.85) / 0.15)
    return Vector((xs, fy * (1 - 0.15 * lift), z)), s

def root_geometry(t, verts, faces, uvs):
    bx = body_x(t); bz = body_bob(t)
    for li, leg in enumerate(LEGS):
        hip, sd, ph = leg
        H = Vector((hip.x + bx, hip.y, hip.z + bz))
        F, s = foot_pos(leg, t)
        out = Vector((0, sd, 0))
        reach = (F - H)
        knee_up = 0.12 + 0.3 * math.sin(math.pi * s) if s > 0 else 0.12
        P1 = H + out * 0.75 + Vector((0, 0, knee_up))
        P2 = F + Vector((0, 0, 0.6)) - reach.normalized() * 0.1 * (1 if s == 0 else 0)
        if s > 0:   # dangling, trailing tip while it swings
            P2 = F + Vector((-0.25 * math.cos(math.pi * s), 0, 0.55))
        pts = bezier(H, P1, P2, F, 22)
        # gnarl: fixed kinks per root so it reads as one twisted root, not a spike
        g = []
        for i, p in enumerate(pts):
            tt = i / 21
            amp = 0.06 * math.sin(math.pi * tt)
            off = Vector((math.sin(tt * 9 + li), math.cos(tt * 7 + li * 2) * 0.6, math.sin(tt * 11 + li * 3) * 0.5)) * amp
            g.append(p + off)
        radii = [0.15 * (1 - i / 21) ** 0.9 + 0.012 for i in range(22)]
        tube(g, radii, ring=9, twist=2.5, ridge=0.12, ridge_k=4, verts=verts, faces=faces, uvs=uvs, gnarl=0.12)
        # side rootlets branching off the lower half
        for bi, (bt, ang, ln) in enumerate(((0.55, 0.9, 0.45), (0.7, -1.1, 0.38), (0.82, 0.4, 0.3))):
            i0 = int(bt * 21)
            p0 = g[i0]
            tan = (g[i0 + 1] - g[i0 - 1]).normalized()
            t_, side, nn = frame_along(tan)
            d = (tan * 0.8 + side * math.sin(ang) * 0.7 + nn * math.cos(ang) * 0.3 + Vector((0, 0, -0.5 - 1.2 * (s > 0)))).normalized()
            wig = 0.12 * math.sin(t * 6 + li + bi) if s > 0 else 0.0
            p3 = p0 + d * ln + Vector((0, 0, wig))
            if s == 0: p3.z = min(p3.z, DEPTH * 0.6)   # buried with the main root when planted
            bp = bezier(p0, p0 + tan * ln * 0.4, p3 + Vector((0, 0, 0.12)), p3, 8)
            br = [radii[i0] * 0.45 * (1 - j / 7) + 0.006 for j in range(8)]
            tube(bp, br, ring=6, verts=verts, faces=faces, uvs=uvs)
    # hairy dangling rootlets under the body: the bush pulled out of the ground
    for j in range(10):
        a = j * 2.4
        x0 = math.cos(a) * 0.7; y0 = math.sin(a) * 0.4
        p0 = Vector((x0 + bx, y0, 0.45 + bz))
        sway = 0.08 * math.sin(t * 5 + j)
        p3 = Vector((x0 + bx - 0.25 + sway, y0 * 1.3, 0.08 + 0.05 * math.sin(j)))
        bp = bezier(p0, p0 + Vector((0.05, 0, -0.2)), p3 + Vector((0.1, 0, 0.15)), p3, 8)
        tube(bp, [0.04 * (1 - k / 7) + 0.005 for k in range(8)], ring=5, verts=verts, faces=faces, uvs=uvs)

def events(t):
    """All tear-out and stab events up to time t: (time, pos, kind, seed)."""
    ev = []
    for li, leg in enumerate(LEGS):
        hip, sd, ph = leg
        kmax = math.floor(t / T + ph) + 1
        for k in range(kmax - 6, kmax + 1):
            ts = (k - ph) * T
            fy = sd * FOOT_Y * (1.0 + 0.06 * math.sin(k * 1.7 + hip.x))
            t_tear = ts + DUTY * T
            t_stab = ts   # start of stance k = stab into plant k
            p = Vector((plant_x(leg, k), fy, 0.0))
            if t_stab <= t: ev.append((t_stab, p, 'stab', li * 100 + k))
            if t_tear <= t: ev.append((t_tear, p, 'tear', li * 100 + k + 50))
    return ev

def debris_geometry(t, ev):
    verts, faces, cols = [], [], []
    hverts, hfaces, hcols = [], [], []
    soil = (0.11, 0.08, 0.05); dark = (0.02, 0.015, 0.01); turned = (0.14, 0.09, 0.05)
    holes = set()
    for (te, p, kind, seed) in ev:
        key = (round(p.x, 3), round(p.y, 3))
        if key not in holes:
            holes.add(key)
            # torn earth: dark hole with a ragged rim of turned soil
            base = len(hverts)
            hverts.append(p + Vector((0, 0, 0.006))); hcols.append((*dark, 1))
            rr = random.Random(seed)
            ring = 12
            for ri, (rad, z, c) in enumerate(((0.07, 0.01, dark), (0.12, 0.035, turned), (0.19, 0.003, soil))):
                for k in range(ring):
                    a = 2 * math.pi * k / ring
                    w = rad * (1 + 0.3 * rr.uniform(-1, 1))
                    hverts.append(p + Vector((math.cos(a) * w, math.sin(a) * w, z * rr.uniform(0.6, 1.4))))
                    hcols.append((*c, 1))
            for k in range(ring):
                hfaces.append((base, base + 1 + k, base + 1 + (k + 1) % ring))
                for ri in range(2):
                    a0 = base + 1 + ri * ring
                    hfaces.append((a0 + k, a0 + ring + k, a0 + ring + (k + 1) % ring, a0 + (k + 1) % ring))
        dt = t - te
        if dt > 2.5: continue
        rr = random.Random(seed * 7 + 1)
        n = 14 if kind == 'tear' else 7
        for i in range(n):
            vz = rr.uniform(1.4, 2.6) * (1 if kind == 'tear' else 0.6)
            ang = rr.uniform(0, 2 * math.pi)
            vh = rr.uniform(0.3, 1.1)
            v0 = Vector((math.cos(ang) * vh - (0.4 if kind == 'tear' else 0), math.sin(ang) * vh, vz))
            tl = 2 * vz / G
            tt = min(dt, tl)
            pos = p + Vector((v0.x * tt, v0.y * tt, 0.04 + v0.z * tt - 0.5 * G * tt * tt))
            if dt > tl: pos.z = 0.02
            r = rr.uniform(0.025, 0.06) * (1 - max(0, dt - 1.5))
            if r <= 0.005: continue
            b = len(verts)
            for (dx, dy, dz) in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)):
                verts.append(pos + Vector((dx, dy, dz * 0.8)) * r * rr.uniform(0.7, 1.3)); cols.append((*turned, 1))
            for f in ((0, 2, 4), (2, 1, 4), (1, 3, 4), (3, 0, 4), (2, 0, 5), (1, 2, 5), (3, 1, 5), (0, 3, 5)):
                faces.append(tuple(b + q for q in f))
    replace_mesh('Clods', verts, faces, MATS['soil'], attrs={'col': ('COLOR', cols)} if verts else None)
    replace_mesh('Holes', hverts, hfaces, MATS['soil'], attrs={'col': ('COLOR', hcols)} if hverts else None)

# ----------------------------------------------------------------- sling arm
# keyframes: time, base pitch (deg, 90 = up, 180 = back), total curl (deg), cap held?
ARM_KEYS = [(0.0, 122, 88), (1.0, 122, 88), (1.7, 129, 98), (1.98, 80, -5), (2.12, 48, -35), (2.3, 25, -70),
            (2.8, 60, -60), (3.6, 126, 100), (3.8, 128, 106), (4.0, 126, 100), (4.6, 122, 88), (7.0, 122, 88)]
FAST = (1.7, 1.98, 2.12)
RELEASE = 2.12
GRAB = 3.8
FLIGHT = 1.15
ARM_LEN = 1.6
ARM_SEG = 16

def arm_pose(t):
    for i in range(len(ARM_KEYS) - 1):
        a, b = ARM_KEYS[i], ARM_KEYS[i + 1]
        if a[0] <= t <= b[0]:
            u = (t - a[0]) / (b[0] - a[0])
            # whip segment is fast and linear-ish; others ease
            e = u if a[0] in FAST else smooth01(u)
            return a[1] + (b[1] - a[1]) * e, a[2] + (b[2] - a[2]) * e
    return ARM_KEYS[-1][1], ARM_KEYS[-1][2]

def arm_points(t):
    p, c = arm_pose(t)
    bx = body_x(t); bz = body_bob(t)
    pos = ARM_BASE + Vector((bx, 0, bz))
    pts = [pos.copy()]
    seg = ARM_LEN / ARM_SEG
    for j in range(ARM_SEG):
        ang = math.radians(p + c * (j + 0.5) / ARM_SEG)
        pos = pos + Vector((math.cos(ang), 0.06 * math.sin(j * 0.6 + t * 2), math.sin(ang))) * seg
        pts.append(pos.copy())
    return pts

def arm_geometry(t):
    pts = arm_points(t)
    verts, faces, uvs = [], [], []
    n = len(pts)
    radii = [0.16 - 0.08 * (i / (n - 1)) ** 0.7 for i in range(n)]
    tube(pts, radii, ring=12, ridge=0.05, ridge_k=9, verts=verts, faces=faces, uvs=uvs, cap_end=False, gnarl=0.05)
    replace_mesh('Arm', verts, faces, MATS['stipe'], uvs=uvs)
    # cup fungus 'hand' at the tip, opening along the arm direction
    tip = pts[-1]; tan = (pts[-1] - pts[-2]).normalized()
    t_, side, nn = frame_along(tan)
    cv, cf, cu = [], [], []
    rows, ring = 7, 16
    for r in range(rows):
        f = r / (rows - 1)
        rad = 0.06 + 0.15 * math.sin(f * math.pi / 2)
        h = -0.02 + 0.2 * f ** 1.4
        for k in range(ring):
            a = 2 * math.pi * k / ring
            wav = 1 + 0.08 * math.sin(5 * a) * f
            cv.append(tip + tan * h + (side * math.cos(a) + nn * math.sin(a)) * rad * wav)
            cu.append((k / ring, f))
    for r in range(rows - 1):
        for k in range(ring):
            a = r * ring + k; b = r * ring + (k + 1) % ring
            cf.append((a, b, b + ring, a + ring))
    ob = replace_mesh('Cup', cv, cf, MATS['cup'], uvs=cu)
    sol = ob.modifiers.new('s', 'SOLIDIFY'); sol.thickness = 0.03
    # small brackets growing along the arm so it reads as part of the same organism
    sv, sf, za, ga, ha = [], [], [], [], []
    for bi, (fr, sd, r) in enumerate(((0.22, 1, 0.2), (0.38, -1, 0.17), (0.55, 1, 0.14), (0.7, -1, 0.11))):
        i0 = int(fr * (len(pts) - 1))
        p0 = pts[i0]; tg = (pts[i0 + 1] - pts[i0 - 1]).normalized()
        t_, sdv, nv = frame_along(tg)
        outv = sdv * sd
        c = p0 + outv * (radii[i0] + r * 0.45)
        bm = bmesh.new()
        add_ellipsoid(bm, Vector((0, 0, 0)), (r, r * 1.1, 0.045), wave=0.08, curl=0.03, seed=500 + bi)
        base = len(sv)
        # local x = outward, y = along arm, z = arm's up
        for v in bm.verts:
            x, y, z = v.co
            sv.append(c + outv * x + tg * y + nv * (z + 0.25 * x * x / r))
            d = math.sqrt(x * x + y * y) / r
            za.append(min(1.2, d)); ga.append(math.atan2(y, x) * 30); ha.append(0.4)
        for f in bm.faces: sf.append(tuple(base + v.index for v in f.verts))
        bm.free()
    replace_mesh('ArmShelves', sv, sf, MATS['body'], attrs={'zone': ('FLOAT', za), 'gill': ('FLOAT', ga), 'hue': ('FLOAT', ha)})
    return tip, tan

def cap_in_hand(t):
    """Is the arm holding a cap at time t?"""
    return t < RELEASE or t >= GRAB

def place_caps(t, tip, tan):
    held = bpy.data.objects['HeldCap']
    held.hide_render = not cap_in_hand(t)
    held.location = tip + tan * 0.12
    held.rotation_mode = 'QUATERNION'
    held.rotation_quaternion = tan.to_track_quat('Z', 'X')
    # projectile
    proj = bpy.data.objects['FlyCap']
    tr = t - RELEASE
    if 0 <= tr <= FLIGHT:
        p0 = release_point()
        tgt = impact_point()
        v0 = (tgt - p0 - Vector((0, 0, -0.5 * G * FLIGHT ** 2))) / FLIGHT
        proj.location = p0 + v0 * tr + Vector((0, 0, -0.5 * G * tr * tr))
        proj.rotation_euler = (tr * 5, tr * 9, 0)
        proj.hide_render = False
    else:
        proj.hide_render = True
    # spare caps nested in the brood pit
    bx = body_x(t); bz = body_bob(t)
    for i in range(3):
        o = bpy.data.objects[f'PitCap{i}']
        o.location = PIT + Vector((bx + [0.0, -0.12, 0.1][i], [0.0, 0.13, -0.12][i], bz - 0.06 - 0.04 * i))
        o.hide_render = (i == 0 and t >= GRAB - 0.05)

def release_point():
    pts = arm_points(RELEASE)
    return pts[-1] + (pts[-1] - pts[-2]).normalized() * 0.12

def impact_point():
    p = release_point()
    return Vector((p.x + 5.0, 0.4, 0.12))

def trail_geometry(t):
    tr = t - RELEASE
    if tr < 0:
        replace_mesh('Trail', [], [], None); return
    p0 = release_point(); tgt = impact_point()
    v0 = (tgt - p0 - Vector((0, 0, -0.5 * G * FLIGHT ** 2))) / FLIGHT
    mv, mf = [], []
    rr = random.Random(9)
    for i in range(60):
        ts = rr.uniform(0, tr)
        age = tr - ts
        if age > 0.6: continue
        pos = p0 + v0 * ts + Vector((0, 0, -0.5 * G * ts * ts)) + Vector((rr.uniform(-1, 1), rr.uniform(-1, 1), rr.uniform(-0.5, 1))) * age * 0.3
        r = 0.02 * (1 - age / 0.6)
        b = len(mv)
        for (dx, dy, dz) in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)):
            mv.append(pos + Vector((dx, dy, dz)) * r)
        for f in ((0, 2, 4), (2, 1, 4), (1, 3, 4), (3, 0, 4), (2, 0, 5), (1, 2, 5), (3, 1, 5), (0, 3, 5)):
            mf.append(tuple(b + q for q in f))
    replace_mesh('Trail', mv, mf, MATS['mote'])

def burst_geometry(t):
    tb = t - (RELEASE + FLIGHT)
    if tb < 0:
        replace_mesh('Puffs', [], [], None); replace_mesh('Motes', [], [], None)
        trail_geometry(t); return
    replace_mesh('Trail', [], [], None)
    c = impact_point()
    verts, faces, fades = [], [], []
    rr = random.Random(5)
    ico = bmesh.new(); bmesh.ops.create_icosphere(ico, subdivisions=2, radius=1.0)
    iv = [v.co.copy() for v in ico.verts]; ifc = [[v.index for v in f.verts] for f in ico.faces]; ico.free()
    for i in range(40):
        ang = rr.uniform(0, 2 * math.pi)
        dist = rr.uniform(0.3, 2.6)
        delay = rr.uniform(0, 0.25)
        u = max(0.0, tb - delay)
        e = 1 - math.exp(-u * 2.2)
        pos = c + Vector((math.cos(ang) * dist * e, math.sin(ang) * dist * e * 0.8, 0.1 + rr.uniform(0.1, 0.9) * e + 0.1 * u))
        rad = (0.12 + rr.uniform(0.35, 0.7) * e) * (1 if u > 0 else 0.3)
        fade = max(0.0, min(1.0, 1.4 - u * 0.42)) * (1 if u > 0 else 0)
        b = len(verts)
        for v in iv:
            verts.append(pos + Vector((v.x, v.y, v.z * 0.65)) * rad); fades.append(fade)
        for f in ifc: faces.append(tuple(b + q for q in f))
    replace_mesh('Puffs', verts, faces, MATS['puff'], attrs={'fade': ('FLOAT', fades)})
    # glowing spore motes drifting out of the cloud
    mv, mf = [], []
    for i in range(160):
        ang = rr.uniform(0, 2 * math.pi); el = rr.uniform(0.1, 1.2)
        sp = rr.uniform(0.8, 3.2)
        u = tb
        e = (1 - math.exp(-u * 1.8)) * sp
        pos = c + Vector((math.cos(ang) * e, math.sin(ang) * e * 0.8, 0.15 + el * e * 0.5 + 0.15 * u))
        r = rr.uniform(0.012, 0.028) * max(0.0, 1 - u / 3.0)
        if r <= 0.002: continue
        b = len(mv)
        for (dx, dy, dz) in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)):
            mv.append(pos + Vector((dx, dy, dz)) * r)
        for f in ((0, 2, 4), (2, 1, 4), (1, 3, 4), (3, 0, 4), (2, 0, 5), (1, 2, 5), (3, 1, 5), (0, 3, 5)):
            mf.append(tuple(b + q for q in f))
    replace_mesh('Motes', mv, mf, MATS['mote'])
    # lingering spore stain where it hit
    st = bpy.data.objects['Stain']; st.hide_render = False; st.location = c * Vector((1, 1, 0)) + Vector((0, 0, 0.01))
    s = min(1.0, tb * 1.5); st.scale = (1.6 * s + 0.01, 1.4 * s + 0.01, 1)

# ----------------------------------------------------------------- scene
MATS = {}
def setup_scene(res):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'
    sc.cycles.samples = 40
    sc.cycles.use_denoising = True
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.fps = FPS
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'AgX - Medium High Contrast'
    w = bpy.data.worlds.new('w'); sc.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes['Background']
    bg.inputs[0].default_value = (0.42, 0.5, 0.62, 1); bg.inputs[1].default_value = 0.55
    sun = bpy.data.lights.new('sun', 'SUN'); sun.energy = 3.6; sun.color = (1.0, 0.9, 0.78); sun.angle = 0.08
    so = link(bpy.data.objects.new('sun', sun)); so.rotation_euler = (math.radians(42), math.radians(8), math.radians(-35))
    MATS['body'] = mat_body()
    MATS['root'] = mat_uv_fibre('Root', (0.06, 0.035, 0.02), (0.24, 0.15, 0.08), streak_scale=(2.0, 30.0), tip=(0.72, (0.12, 0.08, 0.045)))
    MATS['stipe'] = mat_uv_fibre('Stipe', (0.2, 0.11, 0.05), (0.42, 0.28, 0.14), streak_scale=(2.0, 18.0), ret=(0.12, 0.06, 0.03))
    MATS['cup'] = mat_uv_fibre('Cup', (0.16, 0.08, 0.035), (0.34, 0.2, 0.09), streak_scale=(6.0, 3.0), tip=(0.8, (0.36, 0.25, 0.14)), glow=((1.0, 0.5, 0.12), 0.12))
    MATS['cap'] = mat_cap()
    MATS['soil'] = mat_attr_color('Soil', 'col')
    MATS['puff'] = mat_puff()
    MATS['ground'] = mat_ground()
    mo = bpy.data.materials.new('Mote'); nt = nodes(mo)
    o = N(nt, 'ShaderNodeOutputMaterial'); em = N(nt, 'ShaderNodeEmission', in_Strength=4.0)
    em.inputs['Color'].default_value = (1.0, 0.75, 0.3, 1); L(nt, em, 0, o, 0); MATS['mote'] = mo
    bpy.ops.mesh.primitive_plane_add(size=120, location=(20, 0, 0))
    g = bpy.context.active_object; g.data.materials.append(MATS['ground'])
    stain = bpy.data.materials.new('Stain'); nt = nodes(stain)
    o = N(nt, 'ShaderNodeOutputMaterial'); b = N(nt, 'ShaderNodeBsdfPrincipled', in_Roughness=0.9)
    b.inputs['Base Color'].default_value = (0.2, 0.17, 0.07, 1)
    b.inputs['Alpha'].default_value = 0.55
    L(nt, b, 0, o, 0)
    bpy.ops.mesh.primitive_circle_add(vertices=24, radius=1.0, fill_type='NGON', location=(0, 0, -5))
    st = bpy.context.active_object
    for i, v in enumerate(st.data.vertices): v.co *= 0.75 + 0.35 * abs(math.sin(i * 2.3)) 
    st.name = 'Stain'; st.data.materials.append(stain); st.hide_render = True
    setup_legs()
    build_body()
    held = link(bpy.data.objects.new('HeldCap', cap_mesh('cap0')))
    link(bpy.data.objects.new('FlyCap', cap_mesh('cap1')))
    for i in range(3):
        link(bpy.data.objects.new(f'PitCap{i}', cap_mesh(f'pc{i}', 0.9 - 0.08 * i)))
    cam = bpy.data.cameras.new('cam'); co = link(bpy.data.objects.new('cam', cam)); sc.camera = co

CAMS = {
    # name: (offset from body, look offset, lens)
    'hero': (Vector((3.6, -4.6, 1.6)), Vector((0.1, 0.0, 0.55)), 40),
    'side': (Vector((0.0, -6.5, 0.9)), Vector((0.0, 0.0, 0.6)), 45),
    'rear': (Vector((-4.0, 3.6, 2.4)), Vector((0.0, 0.0, 0.7)), 40),
    'game': (Vector((-3.5, -5.5, 8.0)), Vector((0.3, 0.0, 0.3)), 40),
    'wide': (Vector((1.6, -9.6, 3.0)), Vector((3.0, 0.0, 0.6)), 30),
    'walk': (Vector((2.4, -4.3, 0.9)), Vector((0.0, 0.0, 0.45)), 32),
}

def set_cam(name, t):
    if name == 'film':   # close on the walk, then pull out to see the shot land
        a, b = CAMS['walk'], CAMS['wide']
        u = smooth01((t - 1.0) / 1.0)
        off = a[0].lerp(b[0], u); look = a[1].lerp(b[1], u); lens = a[2] + (b[2] - a[2]) * u
    else:
        off, look, lens = CAMS[name]
    co = bpy.data.objects['cam']
    bx = body_x(t)
    co.location = Vector((bx, 0, 0)) + off
    tgt = Vector((bx, 0, 0)) + look
    co.rotation_euler = (tgt - co.location).to_track_quat('-Z', 'Y').to_euler()
    co.data.lens = lens

def update(t):
    body = bpy.data.objects['Body']
    body.location = (body_x(t), 0, body_bob(t))
    body.rotation_euler = (0.012 * math.sin(2 * math.pi * t * 2 / T), 0.01 * math.sin(2 * math.pi * t * 3 / T + 1), 0)
    verts, faces, uvs = [], [], []
    root_geometry(t, verts, faces, uvs)
    replace_mesh('Roots', verts, faces, MATS['root'], uvs=uvs)
    debris_geometry(t, events(t))
    tip, tan = arm_geometry(t)
    place_caps(t, tip, tan)
    burst_geometry(t)

def tri_report():
    out = {}
    for n in ('Body', 'Roots', 'Arm', 'Cup', 'HeldCap'):
        o = bpy.data.objects.get(n)
        if o: out[n] = sum(len(p.vertices) - 2 for p in o.data.polygons)
    return out

if __name__ == '__main__':
    a = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
    mode = a[0]
    if mode == 'still':
        f, cam, outp = float(a[1]), a[2], a[3]
        res = tuple(int(x) for x in a[4].split('x')) if len(a) > 4 else (1280, 720)
        setup_scene(res)
        t = f / FPS
        update(t); set_cam(cam, t)
        print('TRIS', tri_report())
        bpy.context.scene.render.filepath = outp
        bpy.ops.render.render(write_still=True)
    elif mode == 'anim':
        cam, f0, f1, outd = a[1], int(a[2]), int(a[3]), a[4]
        res = tuple(int(x) for x in a[5].split('x')) if len(a) > 5 else (960, 540)
        samples = int(a[6]) if len(a) > 6 else 24
        setup_scene(res)
        bpy.context.scene.cycles.samples = samples
        for f in range(f0, f1):
            t = f / FPS
            update(t); set_cam(cam, t)
            bpy.context.scene.render.filepath = f'{outd}/f{f:04d}.png'
            bpy.ops.render.render(write_still=True)
            print('frame', f, flush=True)
