"""Arcadian units, Fun edition (~1,500 tri sketches and ~2,500 tri finals).
Silver-bronze curved hovering hulls, crescent fins, gold orb cores, gold etched inlays, lightning thrusters.

Run:  artenv/bin/python arc.py <unit> <mode> <out_dir>
  unit: darter | flare | dragonfly | disc | oracle
  mode: sketch (1,500 tris, two stills) | still (2,500 tris, two stills) | anim (2,500 tris, frames for both views)
Front is +X. Animated with per-frame Python state (rigid parts + emissive pulses), rendered in Cycles.
"""
import json
import math
import os
import random
import sys

import bpy
import bmesh
from mathutils import Vector, Euler, Matrix

UNIT, MODE, OUT = sys.argv[-3], sys.argv[-2], sys.argv[-1]
os.makedirs(OUT, exist_ok=True)
HI = MODE != 'sketch'
SEG = 18 if HI else 13
FPS = 24
DUR = 5.5

bpy.ops.wm.read_factory_settings(use_empty=True)
SC = bpy.context.scene
COL = SC.collection

# ---------------------------------------------------------------- materials
def mat(name, base, metal=0.5, rough=0.4, emit=None, strength=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*base, 1)
    b.inputs['Metallic'].default_value = metal
    b.inputs['Roughness'].default_value = rough
    if emit:
        b.inputs['Emission Color'].default_value = (*emit, 1)
        b.inputs['Emission Strength'].default_value = strength
    return m


def set_emit(m, s):
    m.node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value = s


GOLD = (1.0, 0.36, 0.02)
WGOLD = (1.0, 0.6, 0.18)
M = {
    'silver': mat('silver', (0.46, 0.45, 0.47), 0.9, 0.33),
    'bronze': mat('bronze', (0.42, 0.24, 0.09), 0.95, 0.38),
    'dark': mat('dark', (0.10, 0.075, 0.05), 0.8, 0.45),
    'gold': mat('gold', (0.9, 0.5, 0.1), 0.3, 0.3, GOLD, 2.2),
    'core': mat('core', (1, 0.8, 0.5), 0.0, 0.2, WGOLD, 5.0),
    'fx': mat('fx', (1, 0.8, 0.4), 0.0, 0.2, GOLD, 25.0),
    'fxw': mat('fxw', (1, 1, 1), 0.0, 0.2, (1.0, 0.93, 0.75), 40.0),
    'enemy': mat('enemy', (0.07, 0.05, 0.1), 0.5, 0.45),
    'evein': mat('evein', (0.4, 0.05, 0.9), 0.0, 0.3, (0.45, 0.05, 1.0), 2.5),
}
XYL = UNIT.startswith('x_')
if XYL:
    GOLD = (0.3, 0.03, 1.0)
    WGOLD = (0.6, 0.35, 1.0)
    M = {
        'silver': mat('hull', (0.06, 0.045, 0.09), 0.55, 0.42),
        'bronze': mat('plate', (0.1, 0.075, 0.14), 0.6, 0.45),
        'dark': mat('tread', (0.02, 0.02, 0.025), 0.2, 0.8),
        'gold': mat('vein', (0.35, 0.02, 0.8), 0.0, 0.3, GOLD, 1.4),
        'core': mat('core', (0.9, 0.6, 1.0), 0.0, 0.2, WGOLD, 5.0),
        'fx': mat('fx', (0.8, 0.4, 1), 0.0, 0.2, (0.4, 0.06, 1.0), 25.0),
        'fxw': mat('fxw', (1, 1, 1), 0.0, 0.2, (1.0, 0.82, 1.0), 40.0),
        'enemy': mat('enemy', (0.55, 0.34, 0.15), 0.9, 0.38),
        'evein': mat('evein', (0.9, 0.5, 0.1), 0.0, 0.3, (1.0, 0.45, 0.05), 2.5),
    }
UNIT_OBJS = []


def link(ob, parent=None, unit=True):
    COL.objects.link(ob)
    if parent:
        ob.parent = parent
    if unit:
        UNIT_OBJS.append(ob)
    return ob


def new_ob(name, bm, m, parent=None, loc=(0, 0, 0), rot=(0, 0, 0), unit=True):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    ob = bpy.data.objects.new(name, me)
    ob.location = loc
    ob.rotation_euler = rot
    me.materials.append(m)
    return link(ob, parent, unit)


def empty(name, parent=None, loc=(0, 0, 0)):
    ob = bpy.data.objects.new(name, None)
    ob.location = loc
    return link(ob, parent, unit=False)


# ---------------------------------------------------------------- geometry
def lathe(name, prof, m, parent=None, seg=None, sy=1.0, sz=1.0, loc=(0, 0, 0), rot=(0, 0, 0), a0=0.0, a1=2 * math.pi, flat_bottom=None):
    """Revolve profile [(x, r)] around X. Ends with r=0 close to a point."""
    seg = seg or SEG
    bm = bmesh.new()
    full = abs(a1 - a0 - 2 * math.pi) < 1e-6
    n = seg if full else seg + 1
    rings = []
    for (x, r) in prof:
        if r <= 1e-5:
            rings.append([bm.verts.new((x, 0, 0))])
            continue
        ring = []
        for i in range(n):
            a = a0 + (a1 - a0) * i / seg
            z = r * math.sin(a) * sz
            if flat_bottom is not None:
                z = max(z, -flat_bottom * r * sz)
            ring.append(bm.verts.new((x, r * math.cos(a) * sy, z)))
        rings.append(ring)
    for ra, rb in zip(rings, rings[1:]):
        if len(ra) == 1 and len(rb) == 1:
            continue
        if len(ra) == 1:
            for i in range(len(rb) - (0 if full else 1)):
                bm.faces.new((ra[0], rb[i], rb[(i + 1) % len(rb)]))
        elif len(rb) == 1:
            for i in range(len(ra) - (0 if full else 1)):
                bm.faces.new((ra[i], rb[0], ra[(i + 1) % len(ra)]))
        else:
            for i in range(len(ra) - (0 if full else 1)):
                bm.faces.new((ra[i], rb[i], rb[(i + 1) % len(rb)], ra[(i + 1) % len(ra)]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return new_ob(name, bm, m, parent, loc, rot)


def tube(name, pts, r, m, parent=None, sides=4, taper=None, flat=1.0, bm_only=False):
    """Tube along polyline; r scalar or per-point list; taper(t)->scale."""
    bm = bmesh.new()
    _tube_into(bm, pts, r, sides, taper, flat)
    if bm_only:
        return bm
    return new_ob(name, bm, m, parent)


def _tube_into(bm, pts, r, sides=4, taper=None, flat=1.0, up_hint=Vector((0, 0, 1))):
    pts = [Vector(p) for p in pts]
    if len(pts) < 2:
        return
    rings = []
    for i, p in enumerate(pts):
        d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        up = up_hint if abs(d.dot(up_hint)) < 0.95 else Vector((0, 1, 0))
        s1 = d.cross(up).normalized()
        s2 = s1.cross(d).normalized()
        t = i / (len(pts) - 1)
        rr = (r[i] if isinstance(r, (list, tuple)) else r) * (taper(t) if taper else 1.0)
        if rr <= 1e-5:
            rings.append([bm.verts.new(p)])
            continue
        rings.append([bm.verts.new(p + (s1 * math.cos(2 * math.pi * k / sides) + s2 * math.sin(2 * math.pi * k / sides) * flat) * rr) for k in range(sides)])
    for ra, rb in zip(rings, rings[1:]):
        if len(ra) == 1 and len(rb) == 1:
            continue
        if len(ra) == 1:
            for k in range(sides):
                bm.faces.new((ra[0], rb[k], rb[(k + 1) % sides]))
        elif len(rb) == 1:
            for k in range(sides):
                bm.faces.new((ra[k], rb[0], ra[(k + 1) % sides]))
        else:
            for k in range(sides):
                bm.faces.new((ra[k], rb[k], rb[(k + 1) % sides], ra[(k + 1) % sides]))
    if len(rings[0]) > 2:
        bm.faces.new(list(reversed(rings[0])))
    if len(rings[-1]) > 2:
        bm.faces.new(rings[-1])


def blade(name, outline, th, m, parent=None, loc=(0, 0, 0), rot=(0, 0, 0)):
    """Flat extruded 2D outline in the local XY plane, thickness th along Z, bevel-free low poly."""
    bm = bmesh.new()
    area = sum(outline[i][0] * outline[(i + 1) % len(outline)][1] - outline[(i + 1) % len(outline)][0] * outline[i][1] for i in range(len(outline)))
    if area < 0:
        outline = list(reversed(outline))
    top = [bm.verts.new((x, y, th / 2)) for x, y in outline]
    bot = [bm.verts.new((x, y, -th / 2)) for x, y in outline]
    ft = bm.faces.new(top)
    fb = bm.faces.new(list(reversed(bot)))
    n = len(outline)
    for i in range(n):
        bm.faces.new((bot[i], bot[(i + 1) % n], top[(i + 1) % n], top[i]))
    bmesh.ops.triangulate(bm, faces=[ft, fb], quad_method='BEAUTY', ngon_method='EAR_CLIP')
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = new_ob(name, bm, m, parent, loc, rot)
    for p in ob.data.polygons:
        p.use_smooth = False
    return ob


def crescent_outline(R, w, a0, a1, n=8, tip=0.15):
    """A crescent: outer arc radius R, max width w at middle, pointed tips."""
    out, inn = [], []
    for i in range(n + 1):
        t = i / n
        a = a0 + (a1 - a0) * t
        ww = w * max(tip * 0.0, math.sin(math.pi * t)) ** 0.8
        out.append((R * math.cos(a), R * math.sin(a)))
        inn.append(((R - ww) * math.cos(a), (R - ww) * math.sin(a)))
    return out + list(reversed(inn[1:-1]))


def sphere(name, r, loc, m, parent=None, sub=1, scale=(1, 1, 1)):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=r)
    for v in bm.verts:
        v.co = Vector((v.co.x * scale[0], v.co.y * scale[1], v.co.z * scale[2]))
    return new_ob(name, bm, m, parent, loc)


def cone(name, r1, r2, depth, loc, m, parent=None, verts=8, rot=(0, 0, 0)):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=verts, radius1=r1, radius2=r2, depth=depth)
    return new_ob(name, bm, m, parent, loc, rot)


def surf_path(prof_fn, sy, sz, pts_xa, lift=1.015):
    """Points on a lathe hull surface: [(x, angle)] -> 3D (local)."""
    out = []
    for x, a in pts_xa:
        r = prof_fn(x) * lift
        out.append((x, r * math.cos(a) * sy, r * math.sin(a) * sz))
    return out


def prof_interp(prof):
    xs = [p[0] for p in prof]

    def f(x):
        if x <= xs[0]:
            return prof[0][1]
        for (x0, r0), (x1, r1) in zip(prof, prof[1:]):
            if x0 <= x <= x1 or x1 <= x <= x0:
                t = (x - x0) / (x1 - x0 + 1e-9)
                return r0 + (r1 - r0) * t
        return prof[-1][1]
    return f


class Energy:
    """Segmented glowing inlay: each segment gets its own material so a pulse can travel along it."""

    def __init__(self, name, pts, r, parent, nseg=6, sides=3, color=GOLD, base=1.5):
        self.parts = []
        self.base = base
        pts = [Vector(p) for p in pts]
        per = max(2, len(pts) // nseg)
        i = 0
        k = 0
        while i < len(pts) - 1:
            chunk = pts[i:i + per + 1]
            m = mat(f'{name}_e{k}', (0.9, 0.6, 0.2), 0.0, 0.3, color, base)
            tube(f'{name}_{k}', chunk, r, m, parent, sides=sides)
            self.parts.append((m, (i + len(chunk) / 2) / len(pts)))
            i += per
            k += 1

    def set(self, fn):
        for m, s in self.parts:
            set_emit(m, fn(s))


def jag(p0, p1, n, amp, rng):
    p0, p1 = Vector(p0), Vector(p1)
    d = p1 - p0
    up = Vector((0, 0, 1)) if abs(d.normalized().z) < 0.9 else Vector((1, 0, 0))
    s1 = d.cross(up).normalized()
    s2 = s1.cross(d).normalized()
    pts = []
    for i in range(n + 1):
        t = i / n
        e = math.sin(math.pi * t)
        pts.append(p0 + d * t + (s1 * rng.uniform(-1, 1) + s2 * rng.uniform(-1, 1)) * amp * e)
    return pts


class Dyn:
    """A mesh rebuilt every frame (lightning, bolts, rings)."""

    def __init__(self, name, m):
        self.me = bpy.data.meshes.new(name)
        self.ob = bpy.data.objects.new(name, self.me)
        self.me.materials.append(m)
        COL.objects.link(self.ob)
        self.items = []

    def add_tube(self, pts, r, sides=3, taper=None):
        self.items.append(('t', pts, r, sides, taper))

    def add_ring(self, c, R, r, n=24):
        pts = [Vector(c) + Vector((R * math.cos(2 * math.pi * i / n), R * math.sin(2 * math.pi * i / n), 0)) for i in range(n + 1)]
        self.items.append(('t', pts, r, 3, None))

    def add_sphere(self, c, r):
        self.items.append(('s', c, r))

    def flush(self):
        bm = bmesh.new()
        for it in self.items:
            if it[0] == 't':
                _tube_into(bm, it[1], it[2], it[3], it[4])
            else:
                g = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=it[2])
                for v in g['verts']:
                    v.co += Vector(it[1])
        self.me.clear_geometry()
        bm.to_mesh(self.me)
        bm.free()
        self.items = []


def plight(name, color, energy=0.0):
    L = bpy.data.lights.new(name, 'POINT')
    L.color = color
    L.energy = energy
    L.shadow_soft_size = 0.3
    ob = bpy.data.objects.new(name, L)
    COL.objects.link(ob)
    return ob


# ---------------------------------------------------------------- shared Arcadian parts
def hull_veins(name, pf, sy, sz, root, x0, x1, n, a_top=1.35, a_bot=0.25, r=0.028, lean=0.35):
    """Bold gold veins sweeping diagonally over a lathe hull, both sides; returns Energy list."""
    out = []
    for s in (-1, 1):
        for k in range(n):
            xa = x0 + (x1 - x0) * (k + 0.5) / n
            pts = [(xa - lean * u + 0.06 * math.sin(u * 5 + k), s * (a_top + (a_bot - a_top) * u)) for u in [j / 7 for j in range(8)]]
            out.append(Energy(name, surf_path(pf, sy, sz, pts, 1.02), r, root, nseg=2, base=1.8))
    return out


def hull_body(name, prof, root, sy, sz, m=None, loc=(0, 0, 0), flat_bottom=None, armor=None):
    ob = lathe(name, prof, m or M['silver'], root, sy=sy, sz=sz, loc=loc, flat_bottom=flat_bottom)
    if armor is None:
        armor = HI and not XYL
    if armor:
        carapace(prof, root, sy, sz, loc, m)
    return ob


def carapace(prof, root, sy, sz, loc, hull_m=None):
    """Arcadian armour: overlapping crescent rib-plates curving over the hull's back, each with a
    gold-etched edge, and a dorsal row of sharp crescent spines. Breaks up the smooth pod into a
    layered, insect-like shell."""
    pf = prof_interp(prof)
    xs = [p[0] for p in prof]
    x0, x1 = min(xs), max(xs)
    L = x1 - x0
    plate_m = M['bronze'] if hull_m is not M['bronze'] else M['silver']
    # per-unit shell character: (ribs, back-sweep, rib width, wrap, spines, spine height)
    st = {'darter': (3, 0.55, 0.06, 1.0, 4, 0.22), 'flare': (6, 0.05, 0.05, 1.15, 0, 0), 'lumen': (4, 0.3, 0.06, 1.0, 5, 0.38),
          'aegis': (4, 0.0, 0.11, 1.3, 2, 0.2), 'sunfall': (5, 0.15, 0.09, 1.2, 3, 0.3), 'glider': (2, 0.6, 0.05, 0.8, 0, 0),
          'halo': (3, 0.2, 0.06, 1.0, 0, 0), 'sifter': (5, 0.0, 0.08, 1.25, 0, 0), 'ferrier': (4, 0.1, 0.07, 1.2, 0, 0),
          'weaver': (3, 0.35, 0.05, 1.0, 4, 0.18), 'seer': (3, 0.25, 0.05, 1.0, 3, 0.3)}.get(UNIT, (4, 0.12, 0.07, 1.25, 3, 0.3))
    nrib, lean, rw, wrap, nsp, sph = st
    for k in range(nrib):
        xa = x0 + L * (0.2 + 0.6 * k / max(1, nrib - 1))
        for sd in (-1, 1):
            pts = surf_path(pf, sy, sz, [(xa - lean * u, (1.57 - wrap * u) if sd > 0 else (1.57 + wrap * u)) for u in [j / 6 for j in range(7)]], 1.05)
            pts = [Vector(p) + Vector(loc) for p in pts]
            tube('rib', pts, [rw, rw, rw * 0.93, rw * 0.86, rw * 0.72, rw * 0.57, 0.0], plate_m, root, sides=4, flat=0.35)
            e = Energy('ribg', [p + Vector((rw + 0.005, 0, 0.012)) for p in pts[:-1]], 0.014, root, nseg=2, base=1.0)
            H.setdefault('auto', []).append(e)
    # dorsal crescent spines
    for k in range(nsp):
        xa = x0 + L * (0.25 + 0.5 * k / max(1, nsp - 1))
        top = pf(xa) * sz * 1.0 + loc[2]
        h = sph * (1 - 0.15 * k)
        o = [(0.0, 0.0), (-0.12, h * 0.6), (-0.32, h), (-0.2, h * 0.55), (-0.25, 0.0)]
        blade('dspine', [(xa + x, z) for x, z in o], 0.035, plate_m, root, loc=(0, 0.0175, top - 0.04), rot=(math.pi / 2, 0, 0))


def lightning_thruster(root, x, y, z, r=0.16):
    """Bronze cup with a glowing gold mouth; lightning crackles out of it each frame."""
    cone('thr', r, r * 0.65, r * 0.9, (x, y, z), M['bronze'], root, verts=8 if HI else 6)
    sphere('thrc', r * 0.55, (x, y, z - r * 0.45), M['core'], root, sub=1, scale=(1, 1, 0.5))
    return (x, y, z - r * 0.5)


def orb(root, loc, r, cage=True):
    o = sphere('orb', r, loc, M['core'], root, sub=2 if HI else 1)
    if cage:
        for k in range(2 if not HI else 3):
            a = k * math.pi / (2 if not HI else 3)
            pts = []
            for i in range(13):
                t = -0.42 + 0.84 * i / 12
                ang = math.pi * t
                pts.append((loc[0] + r * 1.3 * math.cos(ang) * math.cos(a), loc[1] + r * 1.3 * math.cos(ang) * math.sin(a), loc[2] + r * 1.3 * math.sin(ang)))
            tube('cage', pts, r * 0.09, M['bronze'], root, sides=3)
    return o


# ---------------------------------------------------------------- units
H = {}


def build_darter():
    """Scout: needle skimmer, twin silver fork past the nose, swept crescent tail fins, spine of light."""
    root = empty('root')
    # wasp waist and a long needle bow
    prof = [(-1.55, 0.0), (-1.4, 0.26), (-0.95, 0.46), (-0.45, 0.4), (-0.1, 0.27), (0.35, 0.33), (0.9, 0.24), (1.6, 0.1), (2.3, 0.025), (2.4, 0.0)]
    hull_body('hull', prof, root, 1.0, 0.55, loc=(0, 0, 0))
    # bronze keel / under-skirt
    lathe('keel', [(-1.3, 0.0), (-1.1, 0.3), (-0.3, 0.42), (0.6, 0.34), (1.3, 0.12), (1.45, 0.0)], M['bronze'], root, sy=1.08, sz=0.32, loc=(0, 0, -0.1), a0=math.pi, a1=2 * math.pi)
    pf = prof_interp(prof)
    # spine of light: runs from tail orb to nose (energy path)
    spine = surf_path(pf, 1.0, 0.55, [(x, math.pi / 2) for x in [-1.3 + 0.2 * i for i in range(15)]])
    H['spine'] = Energy('spine', spine, 0.045, root, nseg=7 if HI else 5)
    # side etched inlays
    H['veins'] = hull_veins('dv', pf, 1.0, 0.55, root, -1.1, 0.9, 4 if HI else 2)
    if HI:
        for s in (-1, 1):
            Energy('etch', surf_path(pf, 1.0, 0.55, [(-1.1 + 0.18 * i, s * (0.35 + 0.1 * math.sin(i * 0.6))) for i in range(13)]), 0.022, root, nseg=1, base=2.0)
    # canopy dome
    sphere('canopy', 0.26, (0.35, 0, 0.24), M['bronze'], root, sub=1, scale=(1.8, 0.8, 0.55))
    # swept crescent tail fins (signature)
    for s in (-1, 1):
        f = blade('fin', [(x, s * y) for x, y in crescent_outline(1.1, 0.34, math.radians(95), math.radians(175), n=7 if HI else 5)], 0.05, M['silver'], root, loc=(-0.2, s * 0.25, 0.05), rot=(s * math.radians(65), 0, 0))
        tube('finrim', [Vector((1.1 * math.cos(math.radians(a)), s * 1.1 * math.sin(math.radians(a)), 0)) for a in range(95, 176, 16)], 0.035, M['gold'], f, sides=3)
    if HI:
        for s in (-1, 1):
            w = blade('winglet', [(x, s * y) for x, y in crescent_outline(0.8, 0.22, math.radians(200), math.radians(270), n=6)], 0.04, M['bronze'], root, loc=(0.75, s * 0.5, -0.02), rot=(0, 0, 0))
            tube('wlg', [(0.8 * math.cos(math.radians(a)), s * 0.8 * math.sin(math.radians(a)), 0.03) for a in range(200, 271, 14)], 0.022, M['gold'], w, sides=3)
    # tail orb
    H['orb'] = orb(root, (-1.35, 0, 0.18), 0.14, cage=HI)
    # weapon: fork on a small pivot at the nose
    piv = empty('TurretPivot', root, (0.55, 0, 0.32))
    H['piv'] = piv
    lathe('mount', [(-0.3, 0.0), (-0.25, 0.16), (0.15, 0.17), (0.3, 0.0)], M['bronze'], piv, seg=8, sz=0.6)
    H['prongs'] = []
    for s in (-1, 1):
        pts = [(0.0, s * 0.1, 0.02), (0.55, s * 0.24, 0.03), (1.2, s * 0.2, 0.02), (1.95, s * 0.08, 0.0)]
        p = tube('prong', pts, [0.06, 0.055, 0.045, 0.0], M['silver'], piv, sides=5 if HI else 4)
        H['prongs'].append(p)
        H.setdefault('prongE', []).append(Energy('prE', [(0.05, s * 0.1, 0.07), (0.55, s * 0.24, 0.075), (1.2, s * 0.2, 0.06), (1.8, s * 0.1, 0.03)], 0.02, piv, nseg=3))
    H['muzzle'] = empty('muzzle', piv, (1.9, 0, 0.02))
    # lightning thrusters under the hull
    H['thr'] = [lightning_thruster(root, x, y, -0.18) for x, y in ([(-0.8, 0.0), (0.4, 0.0)] if not HI else [(-0.9, 0.22), (-0.9, -0.22), (0.5, 0.0)])]
    return root


def build_flare():
    """Missile tank: broad oval hull, arch of six fat pods with glowing noses on a turret mount."""
    root = empty('root')
    prof = [(-1.5, 0.0), (-1.4, 0.55), (-0.8, 0.95), (0.2, 1.02), (1.0, 0.85), (1.5, 0.45), (1.62, 0.0)]
    pf = prof_interp(prof)
    hull_body('hull', prof, root, 1.0, 0.42)
    lathe('skirt', [(-1.45, 0.0), (-1.3, 0.7), (-0.5, 1.08), (0.6, 1.08), (1.35, 0.7), (1.55, 0.0)], M['bronze'], root, sy=1.0, sz=0.3, loc=(0, 0, -0.12), a0=math.pi, a1=2 * math.pi)
    # gold etched rings round the deck (energy flows from rear core to turret)
    for s in (-1, 1):
        Energy('deck', surf_path(pf, 1.0, 0.42, [(-1.2 + 0.2 * i, s * (0.55 - 0.03 * i)) for i in range(12)]), 0.03, root, nseg=1 if not HI else 3, base=1.6)
    # crescent side fins
    for s in (-1, 1):
        f = blade('fin', [(x, s * y) for x, y in crescent_outline(0.9, 0.26, math.radians(110), math.radians(200), n=6 if HI else 4)], 0.06, M['silver'], root, loc=(-0.2, s * 0.95, 0.0), rot=(s * math.radians(80), 0, s * math.radians(10)))
    H['veins'] = hull_veins('fv', pf, 1.0, 0.42, root, -1.2, 1.2, 4 if HI else 2, a_top=1.2, r=0.035)
    if HI:
        lathe('collar', [(-0.62, 0.0), (-0.6, 0.62), (0.6, 0.62), (0.62, 0.0)], M['bronze'], root, seg=SEG, sz=0.3, loc=(0, 0, 0.32))
    if HI:
        for s in (-1, 1):
            m = blade('mandible', [(x, s * y) for x, y in crescent_outline(0.9, 0.25, math.radians(-80), math.radians(-10), n=7)], 0.08, M['silver'], root, loc=(1.0, s * 0.15, 0.05), rot=(0, 0, 0))
            tube('mg', [(0.9 * math.cos(math.radians(a)), s * 0.9 * math.sin(math.radians(a)), 0.05) for a in range(-80, -9, 10)], 0.025, M['gold'], m, sides=3)
            blade('rfin', [(x, s * y) for x, y in crescent_outline(0.7, 0.2, math.radians(150), math.radians(215), n=6)], 0.05, M['bronze'], root, loc=(-0.9, s * 0.2, 0.3), rot=(s * math.radians(50), 0, 0))
    H['corerear'] = orb(root, (-1.15, 0, 0.32), 0.16, cage=False)
    piv = empty('TurretPivot', root, (0.0, 0, 0.42))
    H['piv'] = piv
    lathe('ring', [(-0.5, 0.0), (-0.45, 0.45), (0.45, 0.45), (0.5, 0.0)], M['bronze'], piv, seg=SEG, sz=0.35)
    # the arch: a crescent rib over the hull carrying the six pods
    # two outboard launcher banks on crescent pylons, three pods each
    H['archE'] = []
    bank = []
    for s2 in (-1, 1):
        pyl = [Vector((-0.1, s2 * 0.35, 0.05)), Vector((-0.1, s2 * 0.85, 0.35)), Vector((-0.1, s2 * 1.35, 0.42))]
        tube('pylon', pyl, [0.1, 0.09, 0.07], M['silver'], piv, sides=5, flat=0.7)
        blade('bankplate', [(-0.55, -0.32), (0.45, -0.28), (0.5, 0.28), (-0.55, 0.32)], 0.06, M['bronze'], piv, loc=(0.05, s2 * 1.35, 0.4), rot=(s2 * 0.25, 0, 0))
        H['archE'].append(Energy('archE', [p + Vector((0.1, 0, 0.06)) for p in pyl], 0.03, piv, nseg=3))
        for yy, zz in [(-0.22, 0.58), (0.22, 0.58), (0.0, 0.78)]:
            bank.append(Vector((0.12, s2 * 1.35 + yy, zz)))
    H['pods'] = []
    H['podglow'] = []
    for i, c in enumerate([bank[0], bank[3], bank[1], bank[4], bank[2], bank[5]]):
        pe = empty(f'Pod{i}', piv, tuple(c))
        H['pods'].append(pe)
        lathe('pod', [(-0.4, 0.0), (-0.37, 0.12), (0.15, 0.14), (0.3, 0.1), (0.36, 0.0)], M['bronze'], pe, seg=8 if HI else 6)
        gm = mat(f'podnose{i}', (1, 0.8, 0.4), 0.0, 0.2, GOLD, 2.0)
        sphere('nose', 0.11, (0.3, 0, 0), gm, pe, sub=1, scale=(0.8, 1, 1))
        H['podglow'].append(gm)
    # lightning thrusters (4)
    H['thr'] = [lightning_thruster(root, x, y, -0.32, 0.2) for x, y in [(-0.8, 0.55), (-0.8, -0.55), (0.8, 0.5), (0.8, -0.5)]]
    return root


def build_dragonfly():
    M['wing'] = mat('wingm', (0.16, 0.11, 0.06), 0.85, 0.25)
    """Anti-air interceptor: slim thorax, four long barbed blade wings, segmented tail ending in a sting."""
    root = empty('root')
    prof = [(-0.5, 0.0), (-0.4, 0.2), (0.1, 0.27), (0.6, 0.22), (0.95, 0.12), (1.05, 0.0)]
    hull_body('thorax', prof, root, 1.0, 0.85)
    H['veins'] = hull_veins('gv', prof_interp(prof), 1.0, 0.85, root, -0.4, 0.9, 3 if HI else 1, r=0.022, lean=0.15)
    sphere('head', 0.24, (1.0, 0, 0.04), M['bronze'], root, sub=1, scale=(1.1, 1.0, 0.85))
    if HI:
        for s in (-1, 1):
            tube('ant', [(1.15, s * 0.08, 0.15), (1.45, s * 0.25, 0.4), (1.6, s * 0.45, 0.42)], [0.03, 0.02, 0.0], M['bronze'], root, sides=3)
            for j in range(3):
                tube('leg', [(0.3 - 0.25 * j, s * 0.18, -0.1), (0.35 - 0.25 * j, s * 0.4, -0.3), (0.2 - 0.25 * j, s * 0.45, -0.5)], [0.03, 0.025, 0.0], M['bronze'], root, sides=3)
    for s in (-1, 1):
        sphere('eye', 0.12, (1.08, s * 0.15, 0.08), M['core'], root, sub=1)
    # four blade wings on rigid hinges (rotated each frame)
    H['wings'] = []
    for i, (x, s, sweep, L) in enumerate([(0.45, 1, 8, 2.1), (0.45, -1, 8, 2.1), (0.05, 1, -12, 1.9), (0.05, -1, -12, 1.9)]):
        hinge = empty(f'Wing{i}', root, (x, s * 0.18, 0.16))
        hinge['side'] = s
        H['wings'].append(hinge)
        w = 0.72
        n = 6 if HI else 4
        out = [(0.0, 0.0)]
        for k in range(1, n + 1):
            t = k / n
            out.append((w * 0.5 * math.sin(math.pi * t) + 0.05 - 0.25 * t + 0.22 * (1 - t) ** 2, s * L * t))
        out += [(-0.08 - 0.35 * t - 0.25 * (1 - t) ** 2 - (0.06 if (k % 2 == 0 and HI) else 0.0), s * L * t) for k, t in reversed(list(enumerate([j / n for j in range(1, n)], 1)))]
        out.append((-0.08, s * 0.05))
        b = blade('wing', out, 0.02, M['wing'], hinge, rot=(0, 0, math.radians(sweep * s)))
        tube('wvein', [(0.02 - 0.2 * t, s * L * t * 0.97, 0.02) for t in [j / 6 for j in range(7)]], 0.025, M['gold'], b, sides=3)
        if HI:
            tube('wvein2', [(-0.05 - 0.3 * t, s * L * t * 0.8, 0.02) for t in [j / 5 for j in range(6)]], 0.018, M['gold'], b, sides=3)
            for q, (t, sk) in enumerate([(0.18, 0.06), (0.37, -0.04), (0.55, 0.09), (0.74, 0.02)]):
                mid = (-0.04 - 0.27 * t, s * L * (t + sk * 0.5), 0.015)
                tube('xvein', [(0.02 - 0.2 * t, s * L * t, 0.015), mid, (-0.1 - 0.36 * t, s * L * (t + sk), 0.015)], 0.006, M['gold'], b, sides=3)
    # living tail: a long chain of overlapping, smoothly tapering segments (an eel-like spine)
    H['tail'] = []
    H['joints'] = []
    segs = 12 if HI else 6
    step = 0.26 if HI else 0.5
    par = empty('TailJ0', root, (-0.42, 0, 0.02))
    for k in range(segs):
        r0 = 0.16 * (1 - 0.72 * k / segs)
        r1 = 0.16 * (1 - 0.72 * (k + 1) / segs)
        H['joints'].append(par)
        # each segment overlaps the next a little so the spine never shows gaps when it bends
        lathe('seg', [(-step - 0.06, 0.0), (-step - 0.04, r1 * 0.95), (-step * 0.5, (r0 + r1) * 0.55), (-0.02, r0), (0.04, r0 * 0.6), (0.05, 0.0)],
              M['silver'] if k % 2 == 0 else M['bronze'], par, seg=8 if HI else 6)
        if HI and k % 2 == 0:
            # dorsal ridge spine, swept back
            cone('spine', 0.03, 0.0, 0.14 * (1 - k / segs) + 0.05, (-step * 0.4, 0, r0 + 0.04), M['bronze'], par, verts=4, rot=(0, -0.6, 0))
        gm = mat(f'tailg{k}', (1, 0.8, 0.4), 0.0, 0.2, GOLD, 1.2)
        # glowing dorsal nerve: one continuous line down the spine, plus two faint side lines
        tube('nerve', [(0.03, 0, r0 * 1.02), (-step * 0.5, 0, (r0 + r1) * 0.57), (-step - 0.03, 0, r1 * 1.02)], 0.022 * (1 - 0.5 * k / segs), gm, par, sides=3)
        if HI:
            for sd in (-1, 1):
                tube('lat', [(0.0, sd * r0 * 0.95, 0.0), (-step - 0.02, sd * r1 * 0.95, 0.0)], 0.01, gm, par, sides=3)
        H['tail'].append(gm)
        par = empty(f'TailJ{k + 1}', par, (-step, 0, 0))
    tube('stingb', [(0.0, 0, 0), (-0.25, 0, 0.0), (-0.45, 0, 0.0)], [0.05, 0.035, 0.0], M['silver'], par, sides=5 if HI else 4)
    H['fins'] = []
    for s in (-1, 1):
        fh = empty(f'Fin{s}', par, (0, s * 0.03, 0))
        fh['side'] = s
        H['fins'].append(fh)
        blade('tailfin', [(0.0, 0.0), (-0.3, s * 0.42), (-0.48, s * 0.4), (-0.36, s * 0.15), (-0.3, 0.0)], 0.025, M['silver'], fh)
    # front blasters: twin gold-tipped emitters under the head (quick bolts)
    H['guns'] = []
    for s in (-1, 1):
        tube('gun', [(0.9, s * 0.13, -0.12), (1.35, s * 0.13, -0.14), (1.5, s * 0.12, -0.14)], [0.05, 0.04, 0.03], M['bronze'], root, sides=5 if HI else 4)
        gm = mat(f'gunt{s}', (1, 0.8, 0.4), 0.0, 0.2, GOLD, 2.0)
        sphere('gtip', 0.035, (1.5, s * 0.12, -0.14), gm, root, sub=1, scale=(1.8, 1, 1))
        H['guns'].append((empty(f'muz{s}', root, (1.55, s * 0.12, -0.14)), gm))
    H['thr'] = [lightning_thruster(root, -0.2, 0, -0.18, 0.12)]
    return root


def build_disc():
    """Bomber: wide saucer of stacked crescents, underside lens, concentric gold rings that spiral energy inward."""
    root = empty('root')
    prof = [(-0.05, 0.0), (0.0, 1.65), (0.12, 1.75), (0.28, 1.4), (0.42, 0.75), (0.5, 0.0)]
    # lathe around X then rotate so axis is Z
    top = lathe('saucer', [(p[0], p[1]) for p in prof], M['silver'], root, seg=SEG + (4 if HI else 2), rot=(0, -math.pi / 2, 0))
    lathe('belly', [(0.0, 1.62), (-0.12, 1.5), (-0.3, 0.9), (-0.36, 0.0)], M['bronze'], root, seg=SEG + (4 if HI else 2), rot=(0, -math.pi / 2, 0))
    # crescent wings: two big crescents on each side (the Halo/Disc signature)
    for s in (-1, 1):
        o = crescent_outline(2.15, 0.45, math.radians(-55) + (0 if s > 0 else math.pi), math.radians(55) + (0 if s > 0 else math.pi), n=8 if HI else 5)
        o = [(y, x) for x, y in o]
        blade('cres', o, 0.12, M['bronze'], root, loc=(0, 0, 0.06))
        o2 = crescent_outline(2.17, 0.06, math.radians(-50) + (0 if s > 0 else math.pi), math.radians(50) + (0 if s > 0 else math.pi), n=8 if HI else 5)
        blade('cresg', [(y, x) for x, y in o2], 0.14, M['gold'], root, loc=(0, 0, 0.06))
    if HI:
        for s in (-1, 1):
            o = crescent_outline(1.85, 0.3, math.radians(-40) + (math.pi / 2 if s > 0 else -math.pi / 2), math.radians(40) + (math.pi / 2 if s > 0 else -math.pi / 2), n=7)
            blade('cres2', [(y, x) for x, y in o], 0.09, M['bronze'], root, loc=(0, 0, -0.08))
        H['spin'] = empty('Spin', root, (0, 0, -0.3))
        lathe('spinring', [(-0.06, 0.9), (0.0, 1.1), (0.06, 0.9), (0.0, 0.85)], M['bronze'], H['spin'], seg=20, rot=(0, -math.pi / 2, 0))
    # concentric rings on top: energy spirals inward to the core
    H['rings'] = []
    for k, R in enumerate([1.45, 1.05, 0.65] if HI else [1.35, 0.8]):
        gm = mat(f'ring{k}', (1, 0.8, 0.4), 0.0, 0.2, GOLD, 1.5)
        n = 20 if HI else 14
        tube('ring', [(R * math.cos(2 * math.pi * i / n), R * math.sin(2 * math.pi * i / n), 0.32 + (1.45 - R) * 0.28 * 0.62) for i in range(n + 1)], 0.03, gm, root, sides=3)
        H['rings'].append(gm)
    H['spokes'] = []
    for k in range(6 if HI else 3):
        a = 2 * math.pi * k / (6 if HI else 3)
        pts = [((1.55 - 0.9 * u) * math.cos(a + 0.6 * u), (1.55 - 0.9 * u) * math.sin(a + 0.6 * u), 0.33 + 0.18 * u) for u in [j / 6 for j in range(7)]]
        H['spokes'].append(Energy('sp', pts, 0.025, root, nseg=3))
    H['dome'] = orb(root, (0, 0, 0.6), 0.28, cage=True)
    # underside lens + emitter claws (bomb beam)
    H['lensm'] = mat('lens', (1, 0.9, 0.6), 0.0, 0.2, WGOLD, 3.0)
    sphere('lens', 0.32, (0, 0, -0.36), H['lensm'], root, sub=2 if HI else 1, scale=(1, 1, 0.45))
    H['claws'] = []
    for k in range(3):
        a = 2 * math.pi * k / 3 + 0.5
        hg = empty(f'Claw{k}', root, (0.85 * math.cos(a), 0.85 * math.sin(a), -0.2))
        hg['a'] = a
        H['claws'].append(hg)
        tube('claw', [(0, 0, 0), (-0.3 * math.cos(a), -0.3 * math.sin(a), -0.3), (-0.6 * math.cos(a), -0.6 * math.sin(a), -0.42)], [0.08, 0.06, 0.0], M['bronze'], hg, sides=4)
        H.setdefault('clawtips', []).append(empty(f'ClawTip{k}', hg, (-0.6 * math.cos(a), -0.6 * math.sin(a), -0.42)))
    H['lens'] = bpy.context.view_layer.objects.get('lens') or [o for o in UNIT_OBJS if o.name.startswith('lens')][-1]
    H['muzzle'] = empty('muzzle', root, (0, 0, -0.5))
    H['thr'] = [lightning_thruster(root, 1.2 * math.cos(a), 1.2 * math.sin(a), -0.12, 0.13) for a in [math.radians(v) for v in (150, 210)]]
    return root


def build_oracle():
    """Radar station: bronze ring base, two crescent arches rising to a gold orb, a crescent dish sweeping round it."""
    root = empty('root')
    lathe('base', [(0.0, 0.0), (0.0, 1.5), (0.18, 1.45), (0.32, 1.1), (0.38, 0.0)], M['bronze'], root, seg=SEG + 6, rot=(0, -math.pi / 2, 0))
    lathe('plate', [(0.37, 0.0), (0.37, 1.0), (0.45, 0.9), (0.5, 0.0)], M['silver'], root, seg=SEG + 6, rot=(0, -math.pi / 2, 0))
    # glowing etched rings on the base
    H['baseE'] = []
    for k, R in enumerate([1.28, 0.72]):
        gm = mat(f'bring{k}', (1, 0.8, 0.4), 0.0, 0.2, GOLD, 1.5)
        n = 22 if HI else 14
        tube('br', [(R * math.cos(2 * math.pi * i / n), R * math.sin(2 * math.pi * i / n), 0.36 + 0.06 * (1.3 - R)) for i in range(n + 1)], 0.03, gm, root, sides=3)
        H['baseE'].append(gm)
    # arches: two crescent ribs crossing (rises from base to orb at top)
    mast = empty('Mast', root, (0, 0, 0.45))
    H['mast'] = mast
    H['archE'] = []
    for k, a in enumerate([0, math.pi / 2] if HI else [0]):
        for s in (-1, 1):
            pts = [Vector((s * 0.85 * (1 - t) ** 1.4 * math.cos(a), s * 0.85 * (1 - t) ** 1.4 * math.sin(a), 2.4 * t)) for t in [i / 8 for i in range(9)]]
            tube('arch', pts, [0.2 - 0.1 * i / 8 for i in range(9)], M['silver'], mast, sides=6 if HI else 5, flat=0.55)
            H['archE'].append(Energy('aE', [p + Vector((0, 0, 0.02)) + (Vector((-s * math.cos(a), -s * math.sin(a), 0)) * 0.1) for p in pts], 0.03, mast, nseg=6 if HI else 4))
    H['orb'] = orb(mast, (0, 0, 2.55), 0.3, cage=False)
    H['orbm'] = M['core']
    halo = empty('Halo', mast, (0, 0, 2.55))
    H['halo'] = halo
    hm = mat('halo', (1, 0.8, 0.4), 0.0, 0.2, GOLD, 3.0)
    H['halom'] = hm
    tube('halo', [(0.62 * math.cos(2 * math.pi * i / 24), 0.62 * math.sin(2 * math.pi * i / 24), 0) for i in range(25)], 0.04, hm, halo, sides=4)
    if HI:
        for k in range(3):
            a = 2 * math.pi * k / 3 + 1.2
            blade('pylon', [(x, y) for x, y in crescent_outline(0.9, 0.22, math.radians(0), math.radians(80), n=6)], 0.06, M['silver'], root, loc=(1.05 * math.cos(a), 1.05 * math.sin(a), 0.3), rot=(math.pi / 2, 0, a + math.pi / 2))
    # crown cap
    cone('cap', 0.32, 0.0, 0.35, (0, 0, 3.05), M['bronze'], mast, verts=8)
    # sweeping crescent dish around the orb
    dish = empty('Dish', mast, (0, 0, 2.55))
    H['dish'] = dish
    o = crescent_outline(1.0, 0.3, math.radians(-75), math.radians(70), n=8 if HI else 5)
    d = blade('dish', o, 0.05, M['silver'], dish, rot=(math.pi / 2, 0.5, 0))
    o2 = crescent_outline(1.02, 0.05, math.radians(-70), math.radians(70), n=8 if HI else 5)
    blade('dishg', o2, 0.07, M['gold'], dish, rot=(math.pi / 2, 0.5, 0))
    # small counter crescent on the other side
    o3 = crescent_outline(0.55, 0.12, math.radians(150), math.radians(210), n=5)
    blade('dish2', o3, 0.05, M['bronze'], dish, rot=(math.pi / 2, 0, 0))
    # three bronze feet with lightning anchors
    H['thr'] = []
    for k in range(3 if HI else 0):
        a = 2 * math.pi * k / 3 + 0.3
        tube('foot', [(1.2 * math.cos(a), 1.2 * math.sin(a), 0.3), (1.7 * math.cos(a), 1.7 * math.sin(a), 0.05)], [0.1, 0.05], M['bronze'], root, sides=4)
    return root


BUILD = {'darter': build_darter, 'flare': build_flare, 'dragonfly': build_dragonfly, 'disc': build_disc, 'oracle': build_oracle}
LABEL = {
    'darter': 'Darter · scout · fork autocannon burst',
    'flare': 'Flare · missile tank · six-pod lightning missiles',
    'dragonfly': 'Dragonfly · interceptor · anti-air rapid blasters',
    'disc': 'Disc · bomber · ground beam run',
    'oracle': 'Oracle · radar station · heartbeat pulse + sweep',
}
AIR = {'dragonfly': 2.6, 'disc': 3.0}
STRUCT = set()
HOVER = {'darter': 0.5, 'flare': 0.62, 'oracle': 0.0}
SCEN, UPD = {}, {}
_more = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'arc_more.py')
if os.path.exists(_more):
    exec(open(_more).read())


def tri_count():
    n = 0
    dg = bpy.context.evaluated_depsgraph_get()
    for ob in UNIT_OBJS:
        if ob.type == 'MESH':
            me = ob.evaluated_get(dg).to_mesh()
            me.calc_loop_triangles()
            n += len(me.loop_triangles)
    return n


# ---------------------------------------------------------------- stage
def stage():
    SC.render.engine = 'CYCLES'
    SC.cycles.device = 'CPU'
    SC.cycles.use_denoising = True
    SC.view_settings.view_transform = os.environ.get('VT', 'Filmic' if XYL else 'AgX')
    SC.view_settings.look = os.environ.get('LOOK', 'High Contrast' if XYL else 'AgX - High Contrast')
    SC.render.fps = FPS
    w = bpy.data.worlds.new('w')
    SC.world = w
    w.use_nodes = True
    w.node_tree.nodes['Background'].inputs['Color'].default_value = (0.012, 0.01, 0.02, 1) if XYL else (0.018, 0.014, 0.012, 1)
    gm = mat('ground', (0.045, 0.04, 0.055) if XYL else (0.06, 0.05, 0.045), 0.0, 0.85)
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=80)
    g = new_ob('ground', bm, gm, unit=False)
    rng = random.Random(3)
    for i in range(26):
        sphere('rock', rng.uniform(0.15, 0.4), (rng.uniform(-30, 30), rng.uniform(-30, 30), 0.0), mat('rk', (0.08, 0.07, 0.06), 0, 0.9), sub=1, scale=(1.3, 1, 0.5)).parent = None
        UNIT_OBJS.pop()
    key = bpy.data.lights.new('key', 'SUN')
    key.energy = 3.2 if UNIT != 'oracle' else 1.3
    key.color = (0.85, 0.85, 1.0) if XYL else (1.0, 0.93, 0.85)
    key.angle = math.radians(3)
    ko = bpy.data.objects.new('key', key)
    ko.rotation_euler = (math.radians(48), 0, math.radians(-35))
    COL.objects.link(ko)
    rim = bpy.data.lights.new('rim', 'SUN')
    rim.energy = 1.4
    rim.color = (0.7, 0.55, 1.0) if XYL else (0.75, 0.8, 1.0)
    ro = bpy.data.objects.new('rim', rim)
    ro.rotation_euler = (math.radians(62), 0, math.radians(155))
    COL.objects.link(ro)
    cam = bpy.data.cameras.new('cam')
    co = bpy.data.objects.new('cam', cam)
    COL.objects.link(co)
    SC.camera = co
    return co


def aim(co, loc, target, lens):
    co.location = loc
    co.data.lens = lens
    co.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()


def enemy_dummy(loc, air=False):
    """A dark Xylos-style target with purple veins (enemy reads at a glance)."""
    root = empty('enemy', loc=loc)
    if air:
        tube('eb', [(-0.7, 0, 0), (0.0, 0, 0.05), (0.7, 0, 0)], [0.0, 0.3, 0.0], M['enemy'], root, sides=5)
        for s in (-1, 1):
            blade('ew', [(0.2, 0), (-0.4, s * 1.0), (-0.55, s * 0.9), (-0.3, 0)], 0.05, M['enemy'], root)
            tube('ev', [(0.15, 0, 0.05), (-0.4, s * 0.9, 0.05)], 0.035, M['evein'], root, sides=3)
    else:
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        for v in bm.verts:
            v.co = Vector((v.co.x * 1.6, v.co.y * 1.1, v.co.z * 0.7 + 0.35))
            if v.co.z > 0.4:
                v.co.x *= 0.75
                v.co.y *= 0.8
        new_ob('eb', bm, M['enemy'], root)
        for s in (-1, 1):
            tube('ev', [(-0.7, s * 0.56, 0.3), (-0.1, s * 0.57, 0.45), (0.4, s * 0.56, 0.25), (0.75, s * 0.4, 0.5)], 0.04, M['evein'], root, sides=3)
        tube('egun', [(0.2, 0, 0.75), (1.3, 0, 0.8)], 0.07, M['enemy'], root, sides=5)
    for ob in root.children_recursive:
        UNIT_OBJS.remove(ob)
    return root


# ---------------------------------------------------------------- animation helpers
def smooth(t, a, b):
    if t <= a:
        return 0.0
    if t >= b:
        return 1.0
    x = (t - a) / (b - a)
    return x * x * (3 - 2 * x)


def wrap(a):
    while a > math.pi:
        a -= 2 * math.pi
    while a < -math.pi:
        a += 2 * math.pi
    return a


def approach(cur, tgt, maxd):
    d = wrap(tgt - cur)
    return cur + max(-maxd, min(maxd, d))


def pulse(s, center, width):
    return math.exp(-((s - center) / width) ** 2)


class Sim:
    """Precomputes a moving unit's path with hull lag and a weapon that leads the turn."""

    def __init__(self, path, target, turret_rate, hull_rate, n):
        self.frames = []
        dt = 1 / FPS
        yaw = None
        tyaw = None
        prev = None
        for f in range(n):
            t = f * dt
            p = Vector(path(t))
            p2 = Vector(path(t + 0.25))
            hdg = math.atan2(p2.y - p.y, p2.x - p.x) if (p2 - p).length > 1e-4 else (yaw or 0.0)
            if yaw is None:
                yaw = hdg
                tyaw = hdg
            ny = approach(yaw, hdg, hull_rate * dt)
            rate = wrap(ny - yaw) / dt
            yaw = ny
            # weapon: looks toward the new heading early, then locks on the target once in arc
            tg = Vector(target(t))
            want = math.atan2(tg.y - p.y, tg.x - p.x)
            tyaw = approach(tyaw, want, turret_rate * dt)
            self.frames.append(dict(t=t, pos=p, yaw=yaw, tyaw=tyaw, rate=rate, tgt=tg))


# ---------------------------------------------------------------- scenarios
def lightning_down(dyn, rng, pts_world, length, t, strength=1.0):
    for p in pts_world:
        if rng.random() < 0.75 * strength:
            end = p + Vector((rng.uniform(-0.25, 0.25), rng.uniform(-0.25, 0.25), -length * rng.uniform(0.6, 1.0)))
            dyn.add_tube(jag(p, end, 5, 0.09, rng), 0.018, taper=lambda u: 1 - 0.7 * u)


def world(ob, local):
    return ob.matrix_world @ Vector(local)


ATLAS_N = 16   # cells per side
ATLAS_PX = 256


def _srgb(c):
    c = max(0.0, min(1.0, c))
    return 12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055


def atlas_materials():
    """One shared atlas material per faction: every flat colour becomes a 16px cell of a 256px
    palette (base colour, emission, metal/rough), and faces get UVs at their cell's centre."""
    import json
    import numpy as np
    from PIL import Image
    fac = 'xylos' if UNIT.startswith('x_') else 'arcadian'
    pp = os.path.join(OUT, 'palette_%s.json' % fac)
    pal = json.load(open(pp)) if os.path.exists(pp) else []

    def key(m):
        I = m.node_tree.nodes['Principled BSDF'].inputs
        es = I['Emission Strength'].default_value
        if es > 0:
            em = [round(min(1.0, c), 2) for c in I['Emission Color'].default_value[:3]]
            return em + em + [0.0, 0.4]
        base = [round(c, 2) for c in I['Base Color'].default_value[:3]]
        return base + [0.0, 0.0, 0.0] + [round(I['Metallic'].default_value, 1), round(I['Roughness'].default_value, 1)]
    meshes = [ob for ob in UNIT_OBJS if ob.type == 'MESH']
    for ob in meshes:
        for m in ob.data.materials:
            k = key(m)
            if k not in pal:
                pal.append(k)
    assert len(pal) <= ATLAS_N * ATLAS_N
    json.dump(pal, open(pp, 'w'))
    cs = ATLAS_PX // ATLAS_N
    imgs = {n: np.zeros((ATLAS_PX, ATLAS_PX, 3), np.uint8) for n in ('base', 'emis', 'mr')}
    for i, k in enumerate(pal):
        y, x = (i // ATLAS_N) * cs, (i % ATLAS_N) * cs
        imgs['base'][y:y + cs, x:x + cs] = [round(_srgb(c) * 255) for c in k[0:3]]
        imgs['emis'][y:y + cs, x:x + cs] = [round(_srgb(c) * 255) for c in k[3:6]]
        imgs['mr'][y:y + cs, x:x + cs] = [0, round(k[7] * 255), round(k[6] * 255)]
    paths = {}
    for n, a in imgs.items():
        paths[n] = os.path.join(OUT, 'atlas_%s_%s.png' % (fac, n))
        Image.fromarray(a).save(paths[n], optimize=True)
    am = bpy.data.materials.new('atlas_' + fac)
    am.use_nodes = True
    nt = am.node_tree
    b = nt.nodes['Principled BSDF']

    def tex(n, data):
        t = nt.nodes.new('ShaderNodeTexImage')
        t.image = bpy.data.images.load(paths[n])
        t.interpolation = 'Closest'
        if data:
            t.image.colorspace_settings.name = 'Non-Color'
        return t
    nt.links.new(tex('base', False).outputs['Color'], b.inputs['Base Color'])
    nt.links.new(tex('emis', False).outputs['Color'], b.inputs['Emission Color'])
    b.inputs['Emission Strength'].default_value = 1.0
    sep = nt.nodes.new('ShaderNodeSeparateColor')
    nt.links.new(tex('mr', True).outputs['Color'], sep.inputs['Color'])
    nt.links.new(sep.outputs['Green'], b.inputs['Roughness'])
    nt.links.new(sep.outputs['Blue'], b.inputs['Metallic'])
    for ob in meshes:
        me = ob.data
        idx = [pal.index(key(m)) for m in me.materials]
        while me.uv_layers:
            me.uv_layers.remove(me.uv_layers[0])
        uv = me.uv_layers.new(name='UVMap').data
        for poly in me.polygons:
            i = idx[poly.material_index]
            u = ((i % ATLAS_N) + 0.5) / ATLAS_N
            v = 1 - ((i // ATLAS_N) + 0.5) / ATLAS_N
            for li in poly.loop_indices:
                uv[li].uv = (u, v)
        me.materials.clear()
        me.materials.append(am)
    return pal


UP_ = [0, 1, 0]
GAME_ANIM = {
    'x_s_pad': {'ScannerPivot': dict(type='spin', axis=UP_, speed=1.2, when='always')},
    'x_s_metal': {'FanPivot': dict(type='slide', axis=UP_, amp=0.3, speed=0.9, when='always')},
    'x_s_radar': {'TurretPivot': dict(type='spin', axis=UP_, speed=0.8, when='always')},
    'x_s_lab': {'CrownPivot': dict(type='spin', axis=UP_, speed=0.9, when='always')},
    'x_s_air': {'DishPivot': dict(type='spin', axis=UP_, speed=0.8, when='always')},
    'a_s_pad': {'CrownPivot': dict(type='spin', axis=UP_, speed=1.4, when='always')},
    'a_s_metal': {'FanPivot': dict(type='spin', axis=[0, 0, 1], speed=5.0, when='always')},
    'a_s_lab': {'CrownPivot': dict(type='spin', axis=UP_, speed=1.4, when='always')},
    'a_s_air': {'TurretPivot': dict(type='spin', axis=UP_, speed=1.0, when='always')},
}


def export_game(root):
    """Game export: shared glow materials, static parts joined into Hull, turret parts into Turret (under TurretPivot)."""
    bpy.context.view_layer.update()
    if UNIT in globals().get('DEPOSIT', ()):
        # deposits: one mesh, two materials (rock + OreGem), no atlas
        obs = [ob for ob in UNIT_OBJS if ob.type == 'MESH']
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
        j.name = 'OreDeposit_fun'
        j.scale = (1.35, 1.35, 1.35)  # match the Classic sites' footprint (about 7 m across)
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        for ob in list(bpy.data.objects):
            if ob != j:
                bpy.data.objects.remove(ob)
        bpy.ops.object.select_all(action='SELECT')
        bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, 'deposit_' + UNIT[2:] + '_fun.glb'), export_format='GLB', use_selection=True)
        print('GAME', UNIT, tri_count_all(), 2, flush=True)
        return
    if UNIT in STRUCT and 'EXPORT_STRUCT' in globals():
        EXPORT_STRUCT(root, packed=(MODE == 'packed'))
        return
    glow = atlas_materials()
    piv = bpy.data.objects.get('TurretPivot')

    def under(ob, anc):
        p = ob.parent
        while p:
            if p == anc:
                return True
            p = p.parent
        return False
    groups = {'Hull': [], 'Turret': []}
    legs = list(H.get('legs', []))
    leg_anims = {}
    for i, e in enumerate(legs):
        e.rotation_euler = (0, 0, 0)
        e.name = f'Leg{i}Pivot'
        lift = bpy.data.objects.new(f'Leg{i}Lift', None)
        bpy.context.collection.objects.link(lift)
        lift.parent = e
        groups[f'Leg{i}'] = []
        s_, g_ = e['side'], e['group']
        # stepping: yaw swing (glTF Y is Blender Z) with tripods half a cycle apart, and a lift that peaks mid-reach
        leg_anims[e.name] = dict(type='swing', axis=[0, 1, 0], amp=-s_ * 0.28, speed=1.6, when='moving', phase=math.pi * g_)
        leg_anims[lift.name] = dict(type='swing', axis=[1, 0, 0], amp=s_ * 0.22, speed=1.6, when='moving', phase=math.pi * g_ + math.pi / 2)
    # structure moving parts: each named pivot keeps its own mesh and carries a game anim
    spins = {}
    for pn, spec in GAME_ANIM.get(UNIT, {}).items():
        po = bpy.data.objects.get(pn)
        if po is None:
            continue
        if pn == 'FanPivot' and UNIT == 'x_s_metal':
            po.location.z = 0.3
        spins[pn] = po
        groups[pn[:-5] + 'Part'] = []
        leg_anims[pn] = spec
    bpy.context.view_layer.update()
    for ob in UNIT_OBJS:
        if ob.type != 'MESH':
            continue
        li = next((i for i, e in enumerate(legs) if under(ob, e)), None)
        sp = next((pn for pn, po in spins.items() if under(ob, po)), None)
        if li is not None:
            groups[f'Leg{li}'].append(ob)
        elif sp is not None and not (sp != 'TurretPivot' and piv and under(spins[sp], piv)):
            groups[sp[:-5] + 'Part'].append(ob)
        else:
            groups['Turret' if piv and under(ob, piv) else 'Hull'].append(ob)
    for name, obs in groups.items():
        if not obs:
            continue
        par = piv if name == 'Turret' else (bpy.data.objects[name + 'Lift'] if name.startswith('Leg') else spins[name[:-4] + 'Pivot'] if name.endswith('Part') else root)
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
        mw = j.matrix_world.copy()
        j.parent = par
        j.matrix_parent_inverse = par.matrix_world.inverted()
    bpy.context.view_layer.update()
    # delete empties that no longer hold meshes (keep TurretPivot and root)
    for ob in list(bpy.data.objects):
        if ob.type == 'EMPTY' and ob not in (root, piv) and ob not in spins.values() and not any(c.type == 'MESH' for c in ob.children_recursive):
            bpy.data.objects.remove(ob)
    root.name = UNIT
    bpy.ops.object.select_all(action='SELECT')
    tris = tri_count_all()
    bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, UNIT.replace('x_', 'xylos_') + '.glb'), export_format='GLB', use_selection=True)
    if leg_anims:
        import struct
        gp = os.path.join(OUT, UNIT.replace('x_', 'xylos_') + '.glb')
        d = open(gp, 'rb').read()
        jl = struct.unpack('<I', d[12:16])[0]
        j = json.loads(d[20:20 + jl])
        rest = d[20 + jl:]
        for n in j['nodes']:
            if n.get('name') in leg_anims:
                n.setdefault('extras', {})['anim'] = leg_anims[n['name']]
                n['extras'].pop('side', None)
                n['extras'].pop('group', None)
        js = json.dumps(j, separators=(',', ':')).encode()
        js += b' ' * (-len(js) % 4)
        open(gp, 'wb').write(b'glTF' + struct.pack('<II', 2, 12 + 8 + len(js) + len(rest)) + struct.pack('<I', len(js)) + b'JSON' + js + rest)
    print('GAME', UNIT, tris, len(glow), flush=True)


def tri_count_all():
    n = 0
    for ob in bpy.data.objects:
        if ob.type == 'MESH':
            ob.data.calc_loop_triangles()
            n += len(ob.data.loop_triangles)
    return n


def run():
    root = BUILD[UNIT]()
    bpy.context.view_layer.update()
    tris = tri_count()
    # export model alone first
    if MODE in ('game', 'packed'):
        export_game(root)
        return
    if MODE == 'names':
        import collections
        cnt = collections.Counter()
        for ob in UNIT_OBJS:
            nm = ob.name.split('.')[0]
            nm = nm.rsplit('_', 1)[0] if nm.rsplit('_', 1)[-1].isdigit() else nm
            cnt[(nm, ob.parent.name.split('.')[0] if ob.parent else '-', ob.type)] += 1
        for k, v in sorted(cnt.items()):
            print('NAME', k, v)
        return
    if MODE != 'anim':
        bpy.ops.object.select_all(action='DESELECT')
        for ob in UNIT_OBJS:
            ob.select_set(True)
        bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, f'{UNIT}_{"1500" if not HI else "2500"}.glb'), export_format='GLB', use_selection=True)
    co = stage()
    fx = Dyn('fx', M['fx'])
    fxw = Dyn('fxw', M['fxw'])
    fxs = Dyn('fxs', mat('fxs', (1, 0.6, 0.2), 0.0, 0.3, GOLD, 4.0))
    flash = plight('flash', GOLD)
    hitl = plight('hit', (1.0, 0.7, 0.35))
    air = AIR.get(UNIT, 0)
    hov = HOVER.get(UNIT, 0.5)
    n = int(DUR * FPS)
    rng = random.Random(11)

    # --- per-unit scenario setup
    if UNIT == 'darter':
        T = Vector((10.0, 3.6, 0))
        path = lambda t: (-4 + 2.3 * t, 2.6 * math.sin(0.55 * t) - 1.0, 0)
        sim = Sim(path, lambda t: T if t > 0.6 else Vector(path(t + 1)), 4.0, 1.9, n)
        shots = [2.4, 2.55, 2.7, 4.2, 4.35, 4.5]
    elif UNIT == 'flare':
        T = Vector((5.8, 3.4, 0))
        path = lambda t: (-3 + 1.7 * min(t, 1.7) + 0.8 * max(0, t - 4.4), -1.8 + 1.3 * smooth(t, 0.4, 1.9) + 0.6 * max(0, t - 4.4), 0)
        sim = Sim(path, lambda t: T if t > 0.5 else Vector((5, -1.8, 0)), 2.0, 1.3, n)
        shots = [2.6, 2.8, 3.0, 3.2]
    elif UNIT == 'dragonfly':
        def tpos(t):
            return Vector((6.5 + 0.8 * math.sin(t * 0.9), 3.0 + 1.5 * math.sin(t * 0.6), air + 0.4))
        T = tpos
        path = lambda t: (-3.5 + 2.2 * t - 0.9 * smooth(t, 2.0, 3.8) * (t - 2.0), -2.0 + 1.6 * math.sin(0.9 * t), 0)
        sim = Sim(path, lambda t: tpos(t), 3.0, 3.0, n)
        shots = [2.3, 2.4, 2.5, 2.6, 4.3, 4.4, 4.5, 4.6]
    elif UNIT == 'disc':
        T = Vector((2.5, 0.6, 0))
        path = lambda t: (-6.5 + 2.6 * t, -2.6 + 3.3 * smooth(t, 0.0, 3.0) - 0.4 * smooth(t, 3.6, 5.5), 0)
        sim = Sim(path, lambda t: Vector(path(t + 1)), 2.0, 1.4, n)
        shots = [2.95, 3.12, 3.29, 3.46]
    elif UNIT in SCEN:
        SC_ = SCEN[UNIT](n)
        T, path, sim, shots = SC_['T'], SC_['path'], SC_['sim'], SC_['shots']
    else:  # oracle
        T = Vector((9.0, 5.5, 0))
        path = lambda t: (0, 0, 0)
        sim = Sim(path, lambda t: T, 1.0, 1.0, n)
        shots = []
    if UNIT in SCEN and SC_.get('prop'):
        enemy = SC_['prop']()
    else:
        enemy = enemy_dummy(tuple(T(0)) if callable(T) else tuple(T), air=(UNIT == 'dragonfly' or (UNIT in SCEN and SC_.get('enemy_air'))))
    for ob in [enemy] + list(enemy.children_recursive):
        if UNIT == 'oracle':
            pass

    projectiles = []  # (t0, start, end, kind)
    projectiles_disc = []
    C = {}
    st = {'hit': [], 'last_shot': -9}
    C.update(fx=fx, fxw=fxw, flash=flash, hitl=hitl, root=root, sim=sim, shots=shots, projectiles=projectiles, T=T, enemy=enemy)

    def frame_state(fi):
        fr = sim.frames[fi]
        t = fr['t']
        # hull
        bob = 0.06 * math.sin(t * 2.6) if hov or air else 0.0
        z = (air if air else hov) + bob
        root.location = (fr['pos'].x, fr['pos'].y, z)
        bank = max(-0.45, min(0.45, -fr['rate'] * (0.25 if air else 0.12)))
        if UNIT == 'oracle':
            bank = 0.0
        yaw = fr['yaw']
        if UNIT == 'dragonfly' or (UNIT in SCEN and SC_.get('aim')):
            aimf = max(smooth(t, 1.5, 2.1) * (1 - smooth(t, 2.8, 3.3)), smooth(t, 3.5, 4.1) * (1 - smooth(t, 4.8, 5.3)))
            yaw = yaw + wrap(fr['tyaw'] - yaw) * aimf
        root.rotation_euler = Euler((bank, (0.06 if air else 0.0) * math.sin(t * 1.7), yaw), 'XYZ')
        if UNIT == 'disc':
            root.rotation_euler = Euler((bank * 0.6, 0.12 * smooth(t, 2.0, 2.9) - 0.12 * smooth(t, 3.5, 4.3), fr['yaw']), 'XYZ')
            root.location.z += sum(0.22 * math.exp(-(t - s) * 9) for s in shots if t >= s)
        if 'piv' in H:
            H['piv'].rotation_euler.z = wrap(fr['tyaw'] - fr['yaw'])
        if callable(T):
            enemy.location = T(t)
            enemy.rotation_euler.z = math.pi + 0.3 * math.sin(t)
        bpy.context.view_layer.update()
        fx.items.clear()
        fxw.items.clear()
        fxs.items.clear()
        flash.data.energy = 0
        hitl.data.energy = 0
        tgt_world = Vector(T(t)) if callable(T) else Vector(T) + Vector((0, 0, 0.5))
        # lightning thrusters
        for p in H.get('thr', []):
            wp = world(root, p)
            lightning_down(fx, random.Random(fi * 7 + int(wp.x * 100)), [wp], 0.45 if not air else 0.7, t)
        unit_update(t, fi, tgt_world)
        if H.get('auto'):
            chg = charge_env(t, shots, 0.8, 0.3) if shots else 0.0
            w = (t * 1.3) % 1.0
            for E in H['auto']:
                E.set(lambda s_: 1.0 + 1.5 * pulse(s_, w, 0.3) + chg * (3 + 8 * pulse(s_, w, 0.25)))
        # projectiles
        for (t0, kind, p0, p1, dur) in projectiles:
            u = (t - t0) / dur
            if 0 <= u <= 1:
                if kind == 'bolt':
                    a = p0.lerp(p1, u)
                    b = p0.lerp(p1, max(0, u - 0.12))
                    fxw.add_tube([b, a], 0.05, sides=4, taper=lambda s: 0.4 + 0.6 * s)
                    fx.add_tube([p0.lerp(p1, max(0, u - 0.25)), a], 0.09, sides=4, taper=lambda s: s)
                elif kind == 'slug':
                    a = p0.lerp(p1, u)
                    fxw.add_tube([p0.lerp(p1, max(0, u - 0.08)), a], 0.11, sides=5, taper=lambda s: 0.5 + 0.5 * s)
                    fx.add_tube([p0.lerp(p1, max(0, u - 0.3)), a], 0.2, sides=5, taper=lambda s: s)
                elif kind in ('missile', 'lob'):
                    def mp(uu):
                        mid = (p0 + p1) / 2 + Vector((0, 0, 2.0 if kind == 'missile' else 7.0))
                        return (p0.lerp(mid, uu)).lerp(mid.lerp(p1, uu), uu)
                    a = mp(u)
                    trail = [mp(max(0, u - 0.03 * k)) for k in range(8)]
                    fxw.add_sphere(a, 0.16 if kind == 'missile' else 0.3)
                    fx.add_tube(trail, 0.11, taper=lambda s: 1 - s)
                    rr = random.Random(fi * 13 + int(t0 * 100))
                    for k in range(2):
                        q = trail[min(len(trail) - 1, 3 + k * 2)]
                        fx.add_tube(jag(q, q + Vector((rr.uniform(-0.6, 0.6), rr.uniform(-0.6, 0.6), rr.uniform(-0.5, 0.2))), 3, 0.12, rr), 0.015)
            if 0 <= (t - t0 - dur) < 0.45:
                k = (t - t0 - dur) / 0.45
                c = p1
                fxw.add_sphere(c, 0.25 + 0.6 * k if k < 0.3 else 0.0001)
                fx.add_ring(Vector((c.x, c.y, 0.05 if not air or UNIT == 'disc' else c.z)), 0.3 + 2.2 * k, 0.05 * (1 - k))
                rr = random.Random(int(t0 * 1000) + fi)
                for j in range(5):
                    d = Vector((rr.uniform(-1, 1), rr.uniform(-1, 1), rr.uniform(0, 1))).normalized()
                    fx.add_tube([c + d * (0.2 + 1.2 * k), c + d * (0.5 + 1.8 * k)], 0.035 * (1 - k))
                hitl.location = c + Vector((0, 0, 0.6))
                hitl.data.energy = 900 * (1 - k)
        if not fx.items:
            fx.add_sphere((0, 0, -50), 0.01)
        if not fxw.items:
            fxw.add_sphere((0, 0, -50), 0.01)
        if not fxs.items:
            fxs.add_sphere((0, 0, -50), 0.01)
        fx.flush()
        fxw.flush()
        fxs.flush()
        return fr

    def unit_update(t, fi, tgt):
        rr = random.Random(fi * 31)
        if UNIT in UPD:
            return UPD[UNIT](C, t, fi, tgt, rr)
        if UNIT == 'darter':
            # charge: energy runs from tail orb along the spine, into the fork, for each burst
            for k, ts in enumerate([2.4, 4.2]):
                pass
            ch = max(smooth(t, 1.6, 2.4) * (1 - smooth(t, 2.8, 3.1)), smooth(t, 3.5, 4.2) * (1 - smooth(t, 4.6, 4.9)))
            wave = ((t * 2.2) % 1.0)
            H['spine'].set(lambda s: 1.2 + ch * 10 * pulse(s, wave, 0.18) + ch * 3)
            for E in H['prongE']:
                E.set(lambda s: 1.0 + ch * 12 * pulse(s, (t * 3) % 1.0, 0.3) + ch * 3)
            for E in H['veins']:
                E.set(lambda s: 1.8 + ch * 6 * pulse(s, wave, 0.3))
            set_emit(M['core'], 5 + ch * 25)
            if ch > 0.2:
                for P in H['prongs']:
                    pass
                a = world(H['piv'], (0.4, 0.17, 0.06))
                b = world(H['piv'], (0.4, -0.17, 0.06))
                for k in range(2):
                    q0 = world(H['piv'], (0.2 + 0.4 * k + 0.3 * rr.random(), 0.15, 0.04))
                    q1 = world(H['piv'], (0.3 + 0.4 * k + 0.4 * rr.random(), -0.15, 0.04))
                    fx.add_tube(jag(q0, q1, 4, 0.06, rr), 0.014)
            for s in shots:
                if 0 <= t - s < 0.06:
                    flash.location = world(H['muzzle'], (0.1, 0, 0))
                    flash.data.energy = 700
                if 0 <= t - s < 0.09:
                    m = world(H['muzzle'], (0, 0, 0))
                    fxw.add_sphere(m, 0.16)
                    for k in range(3):
                        fx.add_tube(jag(m, m + (m - world(H['piv'], (0, 0, 0))).normalized() * 0.7 + Vector((rr.uniform(-.3, .3), rr.uniform(-.3, .3), rr.uniform(-.2, .2))), 3, 0.08, rr), 0.02)
            # recoil kick on the fork
            kick = sum(max(0, 1 - (t - s) / 0.12) for s in shots if 0 <= t - s < 0.12)
            H['piv'].location.x = 0.55 - 0.12 * kick
        elif UNIT == 'flare':
            ch = smooth(t, 1.5, 2.6) * (1 - smooth(t, 3.3, 3.8))
            wave = (t * 1.8) % 1.0
            for E in H['archE']:
                E.set(lambda s: 1.0 + ch * 10 * pulse(s, wave, 0.2) + ch * 2.5)
            for E in H['veins']:
                E.set(lambda s: 1.8 + ch * 6 * pulse(s, wave, 0.3))
            set_emit(M['core'], 5 + 20 * ch)
            order = [2, 3, 1, 4, 0, 5]
            fired = [0, 1, 2, 3]
            for i, gm in enumerate(H['podglow']):
                rank = order.index(i)
                lit = smooth(t, 1.6 + rank * 0.14, 1.75 + rank * 0.14)
                spent = any(i == order[j] and t > shots[j] for j in fired)
                flick = 0.75 + 0.25 * math.sin(t * 40 + i)
                set_emit(gm, (2 + 22 * lit * flick) * (0.15 if spent and t < 4.6 else 1.0))
            for j, s in enumerate(shots):
                pe = H['pods'][order[j]]
                k = max(0, 1 - (t - s) / 0.25) if t >= s else 0
                pe.location.x = 0.15 - 0.18 * k
                if 0 <= t - s < 0.07:
                    flash.location = world(pe, (0.5, 0, 0))
                    flash.data.energy = 900
                    fxw.add_sphere(world(pe, (0.45, 0, 0)), 0.2)
            if ch > 0.3:
                for k in range(2):
                    a = world(H['piv'], (-0.1, 0.9 * math.cos(math.radians(20 + 140 * rr.random())), 0.2 + 0.85 * rr.random()))
                    b = world(H['piv'], (0.1, 0.9 * math.cos(math.radians(20 + 140 * rr.random())), 0.2 + 0.85 * rr.random()))
                    if rr.random() < 0.6:
                        fx.add_tube(jag(a, b, 4, 0.1, rr), 0.014)
        elif UNIT == 'dragonfly':
            for wi, hg in enumerate(H['wings']):
                ph = t * 26 + (0 if wi < 2 else 1.4)
                hg.rotation_euler.x = hg['side'] * 0.35 * math.sin(ph)
            # tail whips (more on turns) - it is the engine; power runs from the tail tip forward to the guns
            ch = max(smooth(t, 1.5, 2.3) * (1 - smooth(t, 2.7, 2.9)), smooth(t, 3.5, 4.3) * (1 - smooth(t, 4.7, 4.9)))
            # David 2026-12-03: tail is stiff, straight out the back (no swimming motion)
            for j in H['joints']:
                j.rotation_euler = (0, 0, 0)
                j.scale = (1, 1, 1)
            for fh in H.get('fins', []):
                fh.rotation_euler.x = fh['side'] * 0.2
            nseg = len(H['tail'])
            wave = 1 - ((t * 2.5) % 1.0)
            for k, gm in enumerate(H['tail']):
                s_ = 1 - k / max(1, nseg - 1)
                set_emit(gm, 1.2 + ch * (3 + 22 * pulse(s_, wave, 0.18)))
            set_emit(M['core'], 5 + 20 * ch)
            for mz, gm in H['guns']:
                set_emit(gm, 2 + 18 * ch + 30 * sum(max(0, 1 - (t - s) / 0.08) for s in shots if t >= s))
            for j, s in enumerate(shots):
                if 0 <= t - s < 0.05:
                    mz = H['guns'][j % 2][0]
                    m = world(mz, (0, 0, 0))
                    flash.location = m
                    flash.data.energy = 450
                    fxw.add_sphere(m, 0.1)
            set_emit(M['evein'], 2.5 + sum(25 * max(0, 1 - (t - s - 0.25) / 0.4) for s in shots if t >= s + 0.25))
        elif UNIT == 'disc':
            ch = smooth(t, 1.6, 2.9) * (1 - smooth(t, 3.5, 3.9))
            nr = len(H['rings'])
            wave = (t * (1.6 + 2.5 * ch)) % 1.0
            for k, gm in enumerate(H['rings']):
                s = k / max(1, nr - 1)
                set_emit(gm, 0.6 + ch * (1 + 4 * pulse(s, wave, 0.25)))
            for E in H['spokes']:
                E.set(lambda s: 0.4 + ch * (0.6 + 3.5 * pulse(s, wave, 0.2)))
            if 'spin' in H:
                H['spin'].rotation_euler.z = t * (2 + 14 * ch)
            # claws open as it charges, snap wider on each shot, close after
            fire = sum(math.exp(-(t - s) * 12) for s in shots if t >= s)
            for hg in H['claws']:
                ang = 0.6 * ch + 0.25 * min(1, fire)
                hg.rotation_euler = Euler((-math.sin(hg['a']) * ang, math.cos(hg['a']) * ang, 0), 'XYZ')
            H['lens'].scale = (1 + 0.35 * ch + 0.2 * min(1, fire), 1 + 0.35 * ch + 0.2 * min(1, fire), 0.45 * (1 + 0.5 * ch))
            bpy.context.view_layer.update()
            set_emit(H['lensm'], 3 + 40 * ch + 30 * min(1, fire))
            set_emit(M['core'], 5 + 6 * ch)
            lens_w = world(root, (0, 0, -0.45))
            if ch > 0.05:
                # energy pours off the rim rings, down the underside into the lens
                for k in range(int(3 + 9 * ch)):
                    a = rr.uniform(0, 2 * math.pi)
                    R = rr.choice([1.6, 1.3])
                    p = world(root, (R * math.cos(a), R * math.sin(a), -0.05))
                    q = world(root, (0.55 * R * math.cos(a + 0.4), 0.55 * R * math.sin(a + 0.4), -0.75 - 0.3 * rr.random()))
                    (fx if k % 3 else fxw).add_tube(jag(p, q, 4, 0.12, rr)[:-1] + jag(q, lens_w, 4, 0.1, rr), 0.016 + 0.016 * ch)
                fxw.add_sphere(lens_w, 0.08 + 0.22 * ch)
                # sparks spiral inward along the top rings to the dome
                for k in range(8):
                    u = ((t * 1.3 + k / 8) % 1.0)
                    a = 2 * math.pi * k / 8 + 3.0 * u
                    R = 1.5 * (1 - u) + 0.2
                    fxw.add_sphere(world(root, (R * math.cos(a), R * math.sin(a), 0.4 + 0.2 * u)), 0.035 + 0.04 * ch)
                # claw tips arc to the lens
                for tip in H['clawtips']:
                    if rr.random() < 0.3 + 0.7 * ch:
                        fx.add_tube(jag(world(tip, (0, 0, 0)), lens_w, 4, 0.08, rr), 0.015)
            for j, s in enumerate(shots):
                age = t - s
                if 0 <= age < 0.16:
                    m = world(H['muzzle'], (0, 0, 0))
                    g = projectiles_disc[j]
                    k = 1 - age / 0.16
                    fxw.add_tube([m, g], 0.05 * k + 0.015, sides=6)
                    fx.add_tube([m, g], 0.12 * k + 0.03, sides=6)
                    fxs.add_tube([m, g], 0.3 * k + 0.05, sides=8)
                    ax = (g - m).normalized()
                    side = ax.cross(Vector((0, 0, 1))).normalized()
                    up = side.cross(ax)
                    for strand in range(2):
                        pts = []
                        for i in range(17):
                            u = i / 16
                            ph = u * 14 + t * 40 + strand * math.pi
                            pts.append(m.lerp(g, u) + (side * math.cos(ph) + up * math.sin(ph)) * (0.42 * k + 0.1))
                        fx.add_tube(pts, 0.02)
                    for kk in range(2):
                        fx.add_tube(jag(m, g, 8, 0.3, random.Random(fi + kk * 77)), 0.02)
                    flash.location = m
                    flash.data.energy = 900
                # scorched, crackling ground where each strike landed
                if 0.1 <= age < 1.6:
                    g = projectiles_disc[j]
                    k = 1 - (age - 0.1) / 1.5
                    fx.add_ring(Vector((g.x, g.y, 0.03)), 0.35, 0.05 * k, n=16)
                    fxw.add_sphere(Vector((g.x, g.y, 0.02)), 0.12 * k)
                    rg = random.Random(int(s * 100) + fi)
                    for kk in range(3):
                        d = Vector((rg.uniform(-1, 1), rg.uniform(-1, 1), 0)).normalized()
                        fx.add_tube(jag(Vector((g.x, g.y, 0.04)), Vector((g.x, g.y, 0.04)) + d * (0.4 + 0.8 * rg.random()) , 4, 0.1, rg), 0.012 * k + 0.004)
        elif UNIT == 'oracle':
            # unfold: arches rise from the base during the first second
            u = smooth(t, 0.0, 1.0)
            H['mast'].scale = (1, 1, 0.25 + 0.75 * u)
            H['dish'].rotation_euler.z = t * 2.2 * u
            H['halo'].rotation_euler = (0.5 * math.sin(t * 1.3), 0.5 * math.cos(t * 1.1), 0)
            set_emit(H['halom'], 3 + 18 * pulse(((t * 1.2) % 1.0), 0.95, 0.08) * u)
            wave = (t * 1.2) % 1.0
            for E in H['archE']:
                E.set(lambda s: 1.0 + 12 * pulse(s, wave, 0.15) * u)
            for k, gm in enumerate(H['baseE']):
                set_emit(gm, 1.5 + 8 * pulse(((t * 1.2) % 1.0), 0.05 + 0.1 * k, 0.08))
            set_emit(M['core'], 8 + 25 * pulse(((t * 1.2) % 1.0), 0.95, 0.06) * u)
            # radar ping: ring expands when the wave reaches the orb
            for ph in [1.0 / 1.2 * kk + 0.8 for kk in range(6)]:
                k = (t - ph) / 1.4
                if 0 <= k <= 1 and t > 1.0:
                    fx.add_ring((0, 0, 0.06), 1.6 + 12 * k, 0.07 * (1 - k), n=48)
                    if k < 0.25:
                        o = world(H['orb'], (0, 0, 0))
                        flash.location = o
                        flash.data.energy = 500 * (1 - k * 4)
            # ominous heartbeat: a double thump every 1.2 s; orb throbs, aura swells, tendrils lash the ground
            ph = (t % 1.2)
            hb = (math.exp(-((ph - 0.05) / 0.07) ** 2) + 0.7 * math.exp(-((ph - 0.3) / 0.08) ** 2)) * u
            H['orb'].scale = (1 + 0.3 * hb,) * 3
            set_emit(M['core'], 4 + 30 * hb)
            for gm2 in H['baseE']:
                set_emit(gm2, 1.0 + 14 * hb)
            for E in H['archE']:
                E.set(lambda s: 0.6 + 12 * pulse(s, wave, 0.15) * u + 6 * hb)
            o = world(H['orb'], (0, 0, 0))
            hitl.location = o
            hitl.data.energy = 120 + 1400 * hb
            for j in range(3):
                Ra = 1.7 + 0.5 * j + 0.6 * hb
                fx.add_ring((0, 0, 0.05), Ra, (0.012 + 0.03 * hb) * (1 - 0.25 * j), n=40)
            if hb > 0.35:
                for k in range(3):
                    a = rr.uniform(0, 2 * math.pi)
                    g = Vector((2.2 * math.cos(a), 2.2 * math.sin(a), 0.05))
                    fx.add_tube(jag(o, g, 10, 0.25, rr), 0.02 * hb)
            # lightning arcs crawl over the orb
            for k in range(2):
                d = Vector((rr.uniform(-1, 1), rr.uniform(-1, 1), rr.uniform(-0.3, 1))).normalized()
                fx.add_tube(jag(o + d * 0.32, o + d.cross(Vector((0, 0, 1))).normalized() * 0.4 + Vector((0, 0, 0.2)), 4, 0.07, rr), 0.012)
            # sweep beam: a gold fan following the dish
            dang = H['dish'].rotation_euler.z
            if u > 0.8:
                for k in range(1, 2):
                    a = dang + 0.06 * (k - 1)
                    fx.add_tube([o, o + Vector((math.cos(a) * 14, math.sin(a) * 14, -o.z + 0.1))], 0.012 * (1 - 0.3 * abs(k - 1)), taper=lambda s: 1 - s)
            # the enemy blip: revealed when a ping passes it
            dist = Vector(T).length
            reveal = 0
            for ph in [1.0 / 1.2 * kk + 0.8 for kk in range(6)]:
                rr2 = 1.6 + 12 * (t - ph) / 1.4
                if t > 1.0 and abs(rr2 - dist) < 1.5:
                    reveal = max(reveal, 1 - abs(rr2 - dist) / 1.5)
            set_emit(M['evein'], 2.5 + 30 * reveal)
            if reveal > 0.05:
                fx.add_ring((T.x, T.y, 0.06), 1.4, 0.05 * reveal, n=20)

    # projectile scheduling for kinds with travel
    if UNIT in SCEN and 'sched' in SC_:
        SC_['sched'](C, frame_state)
    if UNIT == 'darter':
        for s in shots:
            fi = int(s * FPS)
            frame_state(fi)
            m = world(H['muzzle'], (0, 0, 0))
            tg = Vector(T) + Vector((0, 0, 0.5)) + Vector((random.uniform(-.2, .2), random.uniform(-.2, .2), 0))
            projectiles.append((s, 'bolt', m, tg, (tg - m).length / 18))
    if UNIT == 'dragonfly':
        for j, s in enumerate(shots):
            frame_state(int(s * FPS))
            m = world(H['guns'][j % 2][0], (0, 0, 0))
            tg = Vector(T(s + 0.2)) + Vector((random.uniform(-.15, .15), random.uniform(-.15, .15), random.uniform(-.1, .1)))
            projectiles.append((s, 'bolt', m, tg, (tg - m).length / 30))
    if UNIT == 'flare':
        order = [2, 3, 1, 4, 0, 5]
        for j, s in enumerate(shots):
            frame_state(int(s * FPS))
            m = world(H['pods'][order[j]], (0.4, 0, 0))
            tg = Vector(T) + Vector((0.3 * (j - 1.5), 0.25 * (j % 2), 0.4))
            projectiles.append((s, 'missile', m, tg, 1.1))
    if UNIT == 'disc':
        offs = [(-0.3, -0.2), (0.3, 0.25), (-0.1, 0.3), (0.25, -0.25)]
        for j, s in enumerate(shots):
            g = Vector(T) + Vector((offs[j][0], offs[j][1], 0.05))
            projectiles_disc.append(g)
            projectiles.append((s, 'none', g, g, 0.06))

    def cams(fr, close):
        p = root.location.copy()
        if UNIT in globals().get('FIRE_SET', ()):
            c = Vector((0, 0, 1.0)).lerp(Vector((T.x, T.y, 0.6)), 0.45)
            if close:
                return (c + Vector((0.3, -0.85, 0.42)).normalized() * 15.0, c, 40)
            return (c + Vector((0, -5.0, 15.0)), c, 40)
        if UNIT in STRUCT:
            if close:
                c = Vector((0, 0, 1.0 if UNIT != 'x_s_lab' else 1.7))
                return (c + Vector((0.5, -0.85, 0.42)).normalized() * (9.5 if UNIT != 'x_s_lab' else 10.5), c, 40)
            return (Vector((0, -4.0, 11.5)), Vector((0, 0, 0)), 40)
        tg = fr['tgt'] if UNIT != 'oracle' else Vector(T)
        if UNIT == 'oracle':
            c = Vector((1.0, 0.6, 1.4)) if close else Vector((3.5, 2.2, 0))
            if close:
                return (c + Vector((5.2, -6.6, 3.2)), c, 40)
            return (c + Vector((0, -7, 20)), c, 32)
        if close:
            c = p.lerp(Vector((tg.x, tg.y, p.z * 0.6)), 0.32 if UNIT != 'flare' else 0.3)
            spread = (Vector((p.x, p.y, 0)) - Vector((tg.x, tg.y, 0))).length
            d = 5.0 + spread * 0.7
            if UNIT == 'dragonfly':
                hd = Vector((math.cos(root.rotation_euler.z), math.sin(root.rotation_euler.z), 0))
                c = c - hd * 1.8
                d += 2.4
            if UNIT == 'disc':
                c = p.lerp(Vector((tg.x, tg.y, 0)), 0.35)
                c.z = 1.1
                d = 11.0
            CX = {'sunfall': (0.25, 3.0, 0.8), 'seer': (0.3, 2.5, 1.3), 'ferrier': (0.3, 2.0, 1.0), 'x_spire': (0.3, 2.5, 1.0), 'x_gaze': (0.3, 2.5, 1.2), 'x_coil': (0.25, 5.0, 0.6), 'x_talon': (0.15, 1.5, 0.2), 'oracle': (0.3, 0, 0)}
            if UNIT in CX:
                lf, dd, zz = CX[UNIT]
                c = p.lerp(Vector((tg.x, tg.y, p.z * 0.6)), lf)
                c.z += zz
                d += dd
            off = (Vector((0.45, -0.85, 0.42)) if UNIT != 'flare' else Vector((0.8, -0.75, 0.55))).normalized() * d
            if UNIT == 'disc':
                off = Vector((0.45, -0.85, 0.3)).normalized() * d
            return (c + off, c + Vector((0, 0, 0.2)), 40)
        c = p.lerp(Vector((tg.x, tg.y, 0)), 0.4)
        c.z = 0
        return (c + Vector((0, -6.5, 17.5)), c, 40)

    sm = {}

    def smooth_cam(key, loc, tgt, alpha=0.12):
        if key not in sm:
            sm[key] = [Vector(loc), Vector(tgt)]
        else:
            sm[key][0] = sm[key][0].lerp(Vector(loc), alpha)
            sm[key][1] = sm[key][1].lerp(Vector(tgt), alpha)
        return sm[key]

    info = {'unit': UNIT, 'mode': MODE, 'tris': tris, 'label': LABEL[UNIT]}
    json.dump(info, open(os.path.join(OUT, f'{UNIT}_{MODE}.json'), 'w'))
    print('TRIS', UNIT, MODE, tris, flush=True)

    if MODE in ('sketch', 'still'):
        fi = int((2.35 if UNIT != 'oracle' else 2.4) * FPS)
        for j in range(fi):
            frame_state(j)  # warm the cameras
            for close in (True, False):
                L, Tt, lens = cams(sim.frames[j], close)
                smooth_cam(close, L, Tt)
        fr = frame_state(fi)
        for close in (True, False):
            L, Tt, lens = cams(fr, close)
            if close and UNIT != 'oracle' and UNIT not in STRUCT:
                # pure model 3/4 close-up
                c = root.location.copy()
                off = Vector((4.2, -4.6, 2.6)) if UNIT != 'flare' else Vector((5.6, -1.2, 2.8))
                L, Tt, lens = c + off * float(os.environ.get('STILLD', 1.45 if XYL else (1.0 if UNIT not in ('disc', 'halo', 'sunfall', 'aegis') else 1.3))), c, 45
            aim(co, L, Tt, lens)
            SC.render.resolution_x, SC.render.resolution_y = 960, 720
            SC.cycles.samples = 32
            SC.render.filepath = os.path.join(OUT, f'{UNIT}_{MODE}_{"34" if close else "top"}.png')
            bpy.ops.render.render(write_still=True)
        return
    # anim
    SC.render.resolution_x, SC.render.resolution_y = 960, 540
    fdir = os.path.join(OUT, 'frames')
    os.makedirs(fdir, exist_ok=True)
    start = int(os.environ.get('START', 0))
    step = int(os.environ.get('STEP', 1))
    for fi in range(n):
        fr = frame_state(fi)
        for close in (True, False):
            L, Tt, lens = cams(fr, close)
            L, Tt = smooth_cam(close, L, Tt, 1.0 if fi == 0 else 0.15)
        if fi < start or (fi - start) % step:
            continue
        for close in (True, False):
            L, Tt = sm[close]
            aim(co, L, Tt, cams(fr, close)[2])
            SC.cycles.samples = 9 if close else 6
            SC.render.filepath = os.path.join(fdir, f'{"c" if close else "g"}{fi:04d}.png')
            if os.path.exists(SC.render.filepath):
                continue
            bpy.ops.render.render(write_still=True)
        print('FRAME', fi, flush=True)


run()
