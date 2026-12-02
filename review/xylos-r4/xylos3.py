"""Xylos round 3: refined round-2 units, animated firing (4 s @ 24 fps each).
Run: bpyenv/bin/python xylos3.py <unit> <out_dir> [preview]
  unit = wraith | manta | spire | talon
Writes <out_dir>/<unit>/####.png frames, <unit>.glb (static model), stats line.
"""
import math
import os
import random
import sys

import bpy
import bmesh
from mathutils import Vector

UNIT = sys.argv[-2] if sys.argv[-1] == 'preview' else sys.argv[-2]
args = [a for a in sys.argv if a != 'preview']
UNIT, OUTROOT = args[-2], args[-1]
PREVIEW = 'preview' in sys.argv
HERE = os.path.dirname(os.path.abspath(__file__))

src2 = open(os.path.join(HERE, 'xylos2.py')).read().rsplit('\nmain2()', 1)[0]
sys.argv = [sys.argv[0], OUTROOT]  # xylos.py reads OUT from argv[-1]
__file__ = os.path.join(HERE, 'xylos2.py')
exec(src2)

FPS = 24
END = 96
TARGET = Vector((7.5, 0.0, 0.0))


# ---------------------------------------------------------------- refined materials
def mats_v3():
    M = {
        'hull': mat('hull', (0.085, 0.065, 0.13), 0.6, 0.33),
        'plate': mat('plate', (0.16, 0.12, 0.24), 0.55, 0.4),
        'tread': mat('tread', (0.02, 0.02, 0.025), 0.2, 0.8),
        'core': mat('core', (0.9, 0.6, 1.0), 0.0, 0.2, (0.62, 0.16, 1.0), 6.0),
        'prong': mat('prong', (0.25, 0.1, 0.45), 0.4, 0.35, (0.4, 0.05, 0.9), 0.9),
    }
    M['vein'] = flow_vein()
    return M


def flow_vein():
    """Vein material whose glow travels front-ward along X: a moving band on top of a steady base glow.
    The band offset ('flow') and overall gain ('gain') are keyframed for charge/fire."""
    m = bpy.data.materials.new('vein')
    m.use_nodes = True
    nt = m.node_tree
    N = nt.nodes
    L = nt.links
    bsdf = N['Principled BSDF']
    bsdf.inputs['Base Color'].default_value = (0.35, 0.02, 0.8, 1)
    bsdf.inputs['Roughness'].default_value = 0.3
    bsdf.inputs['Emission Color'].default_value = (0.42, 0.02, 1.0, 1)
    geo = N.new('ShaderNodeNewGeometry')
    sep = N.new('ShaderNodeSeparateXYZ')
    L.new(geo.outputs['Position'], sep.inputs[0])
    flow = N.new('ShaderNodeValue'); flow.name = 'flow'; flow.outputs[0].default_value = 0.0
    gain = N.new('ShaderNodeValue'); gain.name = 'gain'; gain.outputs[0].default_value = 1.0
    sub = N.new('ShaderNodeMath'); sub.operation = 'SUBTRACT'
    L.new(sep.outputs['X'], sub.inputs[0]); L.new(flow.outputs[0], sub.inputs[1])
    # band = pingpong-ish pulse train: 0.5 + 0.5 * sin(2.2 * (x - flow))
    mul = N.new('ShaderNodeMath'); mul.operation = 'MULTIPLY'; mul.inputs[1].default_value = 2.4
    L.new(sub.outputs[0], mul.inputs[0])
    sin = N.new('ShaderNodeMath'); sin.operation = 'SINE'
    L.new(mul.outputs[0], sin.inputs[0])
    pw = N.new('ShaderNodeMath'); pw.operation = 'MULTIPLY_ADD'; pw.inputs[1].default_value = 0.5; pw.inputs[2].default_value = 0.5
    L.new(sin.outputs[0], pw.inputs[0])
    sharp = N.new('ShaderNodeMath'); sharp.operation = 'POWER'; sharp.inputs[1].default_value = 4.0
    L.new(pw.outputs[0], sharp.inputs[0])
    band = N.new('ShaderNodeMath'); band.operation = 'MULTIPLY_ADD'; band.inputs[1].default_value = 2.0; band.inputs[2].default_value = 0.85
    L.new(sharp.outputs[0], band.inputs[0])  # base 1.4 + up to 3.0 in the band
    tot = N.new('ShaderNodeMath'); tot.operation = 'MULTIPLY'
    L.new(band.outputs[0], tot.inputs[0]); L.new(gain.outputs[0], tot.inputs[1])
    L.new(tot.outputs[0], bsdf.inputs['Emission Strength'])
    return m


def key_val(m, node, frame, value):
    n = m.node_tree.nodes[node]
    n.outputs[0].default_value = value
    n.outputs[0].keyframe_insert('default_value', frame=frame)


def key_emit(m, frame, value):
    s = m.node_tree.nodes['Principled BSDF'].inputs['Emission Strength']
    s.default_value = value
    s.keyframe_insert('default_value', frame=frame)


def fx_mat(name, color, strength=0.0):
    m = mat(name, (0, 0, 0), 0.0, 1.0, color, strength)
    m.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0, 0, 0, 1)
    return m


def vis(ob, frames_on):
    """Hide in render except inside [a, b] ranges."""
    ob.hide_render = True
    ob.keyframe_insert('hide_render', frame=1)
    for a, b in frames_on:
        ob.hide_render = False
        ob.keyframe_insert('hide_render', frame=a)
        ob.hide_render = True
        ob.keyframe_insert('hide_render', frame=b)


def key_loc(ob, f, loc):
    ob.location = loc
    ob.keyframe_insert('location', frame=f)


def key_scale(ob, f, s):
    ob.scale = s if isinstance(s, tuple) else (s, s, s)
    ob.keyframe_insert('scale', frame=f)


def point_light(name, loc, color):
    li = bpy.data.lights.new(name, 'POINT')
    li.color = color
    li.energy = 0
    li.shadow_soft_size = 0.3
    ob = bpy.data.objects.new(name, li)
    bpy.context.collection.objects.link(ob)
    ob.location = loc
    return ob


def flash_light(lo, f, peak, decay=6):
    lo.data.energy = 0
    lo.data.keyframe_insert('energy', frame=f - 1)
    lo.data.energy = peak
    lo.data.keyframe_insert('energy', frame=f)
    lo.data.energy = 0
    lo.data.keyframe_insert('energy', frame=f + decay)


# ---------------------------------------------------------------- reusable effects
def muzzle(pos, f, size=0.35, color=(0.75, 0.3, 1.0)):
    fm = fx_mat('muzzle', color, 0)
    ob = sphere('muzzle', 1.0, pos, fm, sub=2)
    key_emit(fm, f - 1, 0); key_emit(fm, f, 26); key_emit(fm, f + 4, 0)
    key_scale(ob, f, size * 0.3); key_scale(ob, f + 1, size * 0.7); key_scale(ob, f + 4, size * 0.9)
    vis(ob, [(f, f + 4)])
    # star streaks: three thin crossed cylinders
    for k in range(3):
        st = cyl('streak', 0.03, 1.0, pos, fm, verts=4, axis='X')
        st.rotation_euler = (k * math.pi / 3, math.pi / 2 + 0.0, 0)
        st.rotation_euler.z = 0.0
        st.rotation_euler.x = k * math.pi / 3
        key_scale(st, f, (1, 1, size * 0.5)); key_scale(st, f + 3, (1, 1, size * 2.2))
        vis(st, [(f, f + 3)])
    lo = point_light('mflash', pos + Vector((0.3, 0, 0.2)), color)
    flash_light(lo, f, 300 * size)


def impact(pos, f, size=1.0, color=(0.7, 0.25, 1.0), ring=True, debris=8, rng=None):
    rng = rng or random.Random(f)
    fm = fx_mat('impact', color, 0)
    ob = sphere('impact', 1.0, pos + Vector((0, 0, 0.25 * size)), fm, sub=3)
    key_emit(fm, f - 1, 0); key_emit(fm, f, 30); key_emit(fm, f + 6, 0)
    key_scale(ob, f, 0.12 * size); key_scale(ob, f + 2, 0.42 * size); key_scale(ob, f + 6, 0.5 * size)
    vis(ob, [(f, f + 6)])
    if ring:
        rm = fx_mat('ring', color, 0)
        bpy.ops.mesh.primitive_torus_add(major_radius=1.0, minor_radius=0.04, major_segments=24, minor_segments=4,
                                         location=pos + Vector((0, 0, 0.05)))
        r = bpy.context.active_object
        r.data.materials.append(rm)
        key_emit(rm, f, 18); key_emit(rm, f + 14, 0)
        key_scale(r, f, (0.2 * size, 0.2 * size, 1)); key_scale(r, f + 14, (min(1.4, 1.1 * size), min(1.4, 1.1 * size), 1))
        vis(r, [(f, f + 14)])
    dm = fx_mat('spark', (0.85, 0.5, 1.0), 0)
    key_emit(dm, f, 20); key_emit(dm, f + 16, 0)
    for i in range(debris):
        a = rng.uniform(0, 2 * math.pi)
        up = rng.uniform(0.8, 1.6) * min(size, 1.2)
        out = rng.uniform(0.8, 2.0) * size
        sp = sphere('spark', 0.05 * size, pos, dm, sub=0)
        for t in range(0, 17, 4):
            tt = t / 24
            key_loc(sp, f + t, pos + Vector((math.cos(a) * out * tt * 2.2, math.sin(a) * out * tt * 2.2,
                                             0.2 + up * tt * 2.2 - 9 * tt * tt)))
        vis(sp, [(f, f + 16)])
    lo = point_light('iflash', pos + Vector((0, 0, 0.8)), color)
    flash_light(lo, f, 700 * size, decay=10)
    hit_target(f, size)


HITS = []


def hit_target(f, size):
    """Record a hit; the dummy reacts after all hits are known (see react_target)."""
    HITS.append((f, size))


def react_target():
    """Gold dummy flashes hot and jolts on every hit; big hits knock it back and tilt it."""
    d = [o for o in bpy.data.objects if o.name == 'dummy']
    if not d or not HITS:
        return
    d = d[0]
    m = d.data.materials[0]
    bs = m.node_tree.nodes['Principled BSDF']
    bs.inputs['Emission Color'].default_value = (1.0, 0.55, 0.15, 1)
    key_emit(m, 1, 0)
    base = d.location.copy()
    rot0 = d.rotation_euler.copy()
    push = 0.0
    tilt = 0.0
    d.keyframe_insert('location', frame=1)
    d.keyframe_insert('rotation_euler', frame=1)
    for f, size in sorted(HITS):
        key_emit(m, f - 1, 0); key_emit(m, f, 6 * size); key_emit(m, f + 5, 0)
        push += 0.12 * size * size
        tilt += 0.06 * size * size
        d.location = base + Vector((push * 0.4, 0, 0)); d.rotation_euler = rot0
        d.keyframe_insert('location', frame=f - 1); d.keyframe_insert('rotation_euler', frame=f - 1)
        d.location = base + Vector((push, 0, 0.05 * size)); d.rotation_euler = (rot0.x + tilt, rot0.y - tilt * 0.6, rot0.z)
        d.keyframe_insert('location', frame=f + 2); d.keyframe_insert('rotation_euler', frame=f + 2)
        d.location = base + Vector((push * 0.7, 0, 0)); d.rotation_euler = (rot0.x + tilt * 0.5, rot0.y - tilt * 0.3, rot0.z)
        d.keyframe_insert('location', frame=f + 8); d.keyframe_insert('rotation_euler', frame=f + 8)
    # the trim strip follows the hull
    t = [o for o in bpy.data.objects if o.name == 'dummytrim']
    if t:
        t[0].parent = d
        t[0].location = (0, 0, 0.25)
        t[0].rotation_euler = (0, 0, 0)


def bolt(a, b, f, travel=5, color=(0.7, 0.2, 1.0), thick=0.07, length=0.9):
    """A fast elongated plasma bolt from a to b, arriving at f + travel."""
    fm = fx_mat('bolt', color, 14)
    d = (b - a)
    ang = math.atan2(d.y, d.x)
    pitch = math.atan2(-d.z, Vector((d.x, d.y)).length)
    ob = cyl('bolt', thick, length, a, fm, verts=6, axis='X', r2=thick * 0.15)
    ob.rotation_euler = (0, math.pi / 2 + pitch, ang)
    hm = fx_mat('boltcore', (1.0, 0.85, 1.0), 30)
    hc = cyl('boltc', thick * 0.45, length * 0.7, a, hm, verts=6, axis='X', r2=thick * 0.05)
    hc.rotation_euler = ob.rotation_euler.copy()
    for t in range(travel + 1):
        key_loc(hc, f + t, a.lerp(b, t / travel))
    vis(hc, [(f, f + travel)])
    for t in range(travel + 1):
        key_loc(ob, f + t, a.lerp(b, t / travel))
    vis(ob, [(f, f + travel)])
    return f + travel


def beam(a, b, f0, f1, color=(0.75, 0.3, 1.0), width=0.12, name='beam'):
    """A straight beam from a to b, growing in over 2 frames, flickering, then collapsing."""
    fm = fx_mat(name, color, 0)
    d = b - a
    L_ = d.length
    mid = (a + b) / 2
    ob = cyl(name, 1.0, 1.0, mid, fm, verts=8, axis='X')
    ang = math.atan2(d.y, d.x)
    pitch = math.atan2(-d.z, Vector((d.x, d.y)).length)
    ob.rotation_euler = (0, math.pi / 2 + pitch, ang)
    key_scale(ob, f0, (width * 0.2, width * 0.2, L_))
    key_scale(ob, f0 + 2, (width, width, L_))
    for f in range(f0 + 3, f1, 2):
        w = width * (0.8 + 0.4 * ((f * 7919) % 10) / 10)
        key_scale(ob, f, (w, w, L_))
    key_scale(ob, f1, (width * 0.1, width * 0.1, L_))
    key_emit(fm, f0, 30); key_emit(fm, f1, 30)
    vis(ob, [(f0, f1)])
    # hot inner core
    cm = fx_mat(name + 'core', (1.0, 0.85, 1.0), 60)
    c = cyl(name + 'c', 1.0, 1.0, mid, cm, verts=6, axis='X')
    c.rotation_euler = ob.rotation_euler.copy()
    key_scale(c, f0 + 1, (width * 0.1, width * 0.1, L_))
    key_scale(c, f0 + 2, (width * 0.35, width * 0.35, L_))
    key_scale(c, f1, (width * 0.05, width * 0.05, L_))
    vis(c, [(f0 + 1, f1)])
    return ob


# ---------------------------------------------------------------- rig + per-unit animation
def make_rig():
    rig = bpy.data.objects.new('rig', None)
    bpy.context.collection.objects.link(rig)
    for ob in list(bpy.data.objects):
        if ob is rig or ob.type not in ('MESH', 'CURVE'):
            continue
        ob.parent = rig
    return rig


def hover(rig, amp=0.06, period=48, recoil=(), yaw=None, brace=None, dip=0.0):
    """Bob + sway, then authored beats on top.
    recoil: list of (frame, distance) backward kicks; yaw: {frame: radians} side twitch per shot;
    brace: (start, end, depth) hull sinks while charging; dip: extra downward kick at each recoil."""
    def base(f):
        z = amp * math.sin(2 * math.pi * f / period)
        if brace and brace[0] <= f <= brace[1] + 10:
            a, b, depth = brace
            if f <= b:
                z -= depth * min(1.0, (f - a) / max(1, (b - a) * 0.6))
            else:
                z -= depth * (1 - (f - b) / 10)
        return z
    keys = {}
    for f in range(1, END + 1, 3):
        keys[f] = ((0, 0, base(f)), (0.03 * math.sin(2 * math.pi * f / (period * 1.3)), 0.02 * math.sin(2 * math.pi * f / period + 1), 0))
    for (f, d) in recoil:
        for t in range(-2, 14):
            keys.pop(f + t, None)
        tw = (yaw or {}).get(f, 0.0)
        for t, k in ((-1, 0), (0, 0), (1, -1.0), (3, -0.8), (6, -0.4), (10, -0.1), (13, 0)):
            ff = f + t
            z = base(ff) + (0.2 * d if t in (1, 3) else 0) - (dip if t in (1, 3) else 0)
            pitch = (-0.15 * d) if t in (1, 3) else (-0.05 * d if t == 6 else 0)
            keys[ff] = ((k * d, 0, z), (0, pitch, tw * (1 if t in (1, 3) else 0.3 if t == 6 else 0)))
    for f in sorted(keys):
        if 1 <= f <= END:
            rig.location, rig.rotation_euler = keys[f]
            rig.keyframe_insert('location', frame=f)
            rig.keyframe_insert('rotation_euler', frame=f)


def jets(M):
    """Flicker the thruster glows (shared core material on 'jet' objects is the core mat, so give jets their own)."""
    jm = fx_mat('jet', (0.6, 0.2, 1.0), 6)
    for ob in bpy.data.objects:
        if ob.name.startswith('jet'):
            ob.data.materials.clear()
            ob.data.materials.append(jm)
    for f in range(1, END + 1, 2):
        key_emit(jm, f, 5 + 3 * ((f * 37) % 7) / 7)
    # a soft glow light under the unit
    lo = point_light('underglow', Vector((0, 0, 0.35)), (0.6, 0.2, 1.0))
    lo.data.energy = 50
    return jm


def vein_charge(M, f_charge, f_fire, f_end, peak=3.2):
    """Veins idle-flow, then race forward and brighten while charging, flash on fire, settle."""
    vm = M['vein']
    # idle flow: slow drift
    key_val(vm, 'flow', 1, -2.0)
    key_val(vm, 'gain', 1, 1.0)
    key_val(vm, 'gain', f_charge, 1.0)
    key_val(vm, 'flow', f_charge, -2.0 + 3.0 * (f_charge / END))
    key_val(vm, 'flow', f_fire, 4.0)
    key_val(vm, 'gain', f_fire - 1, peak)
    key_val(vm, 'gain', f_fire + 1, peak * 1.5)
    key_val(vm, 'gain', f_end, 1.0)
    key_val(vm, 'flow', END, 6.0)
    core_m = M['core']
    key_emit(core_m, 1, 6); key_emit(core_m, f_charge, 6); key_emit(core_m, f_fire - 1, 22)
    key_emit(core_m, f_fire + 2, 40); key_emit(core_m, f_end, 6)


def tips():
    return sorted([ob for ob in bpy.data.objects if ob.name.startswith('prongtip')], key=lambda o: o.location.y)


def core_obj():
    return [ob for ob in bpy.data.objects if ob.name.startswith('core')][0]


def world_pos(ob):
    bpy.context.view_layer.update()
    return ob.matrix_world.translation.copy()


def anim_wraith(M, rig, rng):
    shots = [26, 34, 42, 50, 58, 66]
    hover(rig, recoil=[(f, 0.2) for f in shots], yaw={f: (0.07 if i % 2 else -0.07) for i, f in enumerate(shots)})
    vein_charge(M, 10, 26, 84, peak=2.2)
    tp = tips()
    for t in tp:
        key_scale(t, 10, 1.0); key_scale(t, 24, 1.7); key_scale(t, 27, 1.1)
    for i, f in enumerate(shots):
        t = tp[i % 2]
        bpy.context.scene.frame_set(f)
        a = world_pos(t)
        muzzle(a, f, 0.22)
        hit = TARGET + Vector((rng.uniform(-0.2, 0.5), rng.uniform(-0.35, 0.35), 0.4))
        fa = bolt(a, hit, f, travel=4)
        impact(hit, fa, 0.5, ring=False, debris=6, rng=rng)


def anim_manta(M, rig, rng):
    hover(rig, amp=0.08, period=60, recoil=[(40, 0.15)])
    vein_charge(M, 14, 40, 84, peak=3.0)
    tp = tips()
    for t in tp:
        key_scale(t, 14, 1.0); key_scale(t, 38, 2.0); key_scale(t, 42, 1.2); key_scale(t, 64, 1.2); key_scale(t, 70, 1.0)
    bpy.context.scene.frame_set(40)
    f0, f1 = 40, 66
    def aim(f):
        u = (f - f0) / (f1 - f0)
        u = u * u * (3 - 2 * u)
        return TARGET + Vector((0.2, -1.3 + 2.6 * u, 0.1))
    for i, t in enumerate(tp):
        a = world_pos(t)
        muzzle(a, f0, 0.3)
        for nm, w, col, st in ((f'beam{i}', 0.09, (0.7, 0.25, 1.0), 24), (f'beamc{i}', 0.03, (1.0, 0.85, 1.0), 45)):
            fm = fx_mat(nm, col, st)
            ob = cyl(nm, 1.0, 1.0, a, fm, verts=8, axis='X')
            for f in range(f0, f1 + 1):
                b = aim(f)
                d = b - a
                ob.location = (a + b) / 2
                ob.rotation_euler = (0, math.pi / 2 + math.atan2(-d.z, Vector((d.x, d.y)).length), math.atan2(d.y, d.x))
                grow = min(1.0, (f - f0 + 1) / 4)
                width = w * (0.85 + 0.3 * ((f * 7919 + i) % 10) / 10) * (0.2 if f == f1 else 1.0)
                tip = a + d * grow
                ob.location = (a + tip) / 2
                ob.scale = (width, width, d.length * grow)
                ob.keyframe_insert('location', frame=f)
                ob.keyframe_insert('rotation_euler', frame=f)
                ob.keyframe_insert('scale', frame=f)
            vis(ob, [(f0, f1)])
    # continuous contact: small sparks along the sweep, one sustained hot spot
    for k, f in enumerate(range(43, 66, 5)):
        impact(aim(f) - Vector((0, 0, 0.1)), f, 0.55, ring=False, debris=5, rng=rng)
    # char line: dark burn that grows with the sweep, with a short-lived ember glow on its leading edge
    cm = mat('char', (0.008, 0.006, 0.01), 0.0, 0.95, (0.5, 0.1, 1.0), 0)
    key_emit(cm, 42, 0); key_emit(cm, 50, 2.5); key_emit(cm, 72, 0)
    ch = block('char', (0.16, 1.0, 0.004), (TARGET.x + 0.2, -1.3, 0.006), cm, bevel=0)
    for f in range(f0, f1 + 1, 2):
        y = aim(f).y
        ch.location = (TARGET.x + 0.2, (-1.3 + y) / 2, 0.006)
        ch.scale = (1, max(0.05, y + 1.3), 1)
        ch.keyframe_insert('location', frame=f)
        ch.keyframe_insert('scale', frame=f)
    vis(ch, [(f0 + 2, END)])


def anim_spire(M, rig, rng):
    hover(rig, amp=0.1, period=56, recoil=[(46, 0.12)], dip=0.22)
    vein_charge(M, 12, 46, 84, peak=3.0)
    ringo = [ob for ob in bpy.data.objects if ob.name.startswith('ring')][0]
    spin = 0.0
    for f in range(1, END + 1):
        rate = 0.05 + (0.45 * min(1, max(0, (f - 12) / 34)) if f <= 46 else 0.5 * math.exp(-(f - 46) / 14))
        spin += rate
        ringo.rotation_euler.z = spin
        ringo.keyframe_insert('rotation_euler', index=2, frame=f)
    key_scale(ringo, 40, 1.0); key_scale(ringo, 47, 1.25); key_scale(ringo, 60, 1.0)
    co = core_obj()
    key_scale(co, 12, 1.0); key_scale(co, 44, 1.9); key_scale(co, 47, 0.6); key_scale(co, 62, 1.0)
    # charge: energy spirals up around the crystal into the crown
    sm = fx_mat('spiral', (0.75, 0.3, 1.0), 16)
    for i in range(10):
        s_ = sphere('spiral', 0.05, (0, 0, 0), sm, sub=1)
        st = 14 + i * 3
        for t in range(0, 13, 2):
            u = t / 12
            a_ = i * 1.7 + u * 6.0
            r_ = 0.75 * (1 - u) + 0.1
            key_loc(s_, st + t, Vector((r_ * math.cos(a_), r_ * math.sin(a_), 0.9 + u * 1.7)))
        vis(s_, [(st, st + 12)])
    bpy.context.scene.frame_set(46)
    a = world_pos(co)
    b = TARGET + Vector((0.4, 0, 0.25))
    om = fx_mat('orb', (0.8, 0.35, 1.0), 26)
    orb = sphere('orb', 0.26, a, om, sub=2)
    oc = sphere('orbc', 0.14, a, fx_mat('orbc', (1.0, 0.9, 1.0), 50), sub=2)
    f0, f1 = 46, 68
    pts = []
    for f in range(f0, f1 + 1):
        t = (f - f0) / (f1 - f0)
        p = a.lerp(b, t) + Vector((0, 0, 1.1 * math.sin(math.pi * t)))
        key_loc(orb, f, p); key_loc(oc, f, p)
        pts.append((f, p))
    vis(orb, [(f0, f1)]); vis(oc, [(f0, f1)])
    # comet tail: a dense chain of shrinking glows at every frame and half-frame
    for k in range(len(pts) - 1):
        (fa, pa), (fb, pb) = pts[k], pts[k + 1]
        for h in (0.0, 0.5):
            p = pa.lerp(pb, h)
            tm = fx_mat('trail', (0.6, 0.15, 1.0), 0)
            s_ = sphere('trail', 0.2, p, tm, sub=1)
            key_emit(tm, fa, 10); key_emit(tm, fa + 6, 0)
            key_scale(s_, fa, 1.0); key_scale(s_, fa + 6, 0.15)
            vis(s_, [(fa, fa + 6)])
    lo = point_light('orblight', a, (0.7, 0.3, 1.0))
    for (f, p) in pts:
        lo.location = p
        lo.keyframe_insert('location', frame=f)
    lo.data.energy = 0; lo.data.keyframe_insert('energy', frame=f0 - 1)
    lo.data.energy = 300; lo.data.keyframe_insert('energy', frame=f0); lo.data.keyframe_insert('energy', frame=f1)
    lo.data.energy = 0; lo.data.keyframe_insert('energy', frame=f1 + 1)
    muzzle(a, f0, 0.35)
    impact(b - Vector((0, 0, 0.25)), f1, 1.15, ring=True, debris=14, rng=rng)
    # vertical plasma plume at the impact
    pm = fx_mat('plume', (0.7, 0.25, 1.0), 0)
    pl = cyl('plume', 0.35, 1.0, b - Vector((0, 0, 0.25)), pm, verts=10, axis='Z', r2=0.05)
    key_emit(pm, f1, 18); key_emit(pm, f1 + 10, 0)
    key_scale(pl, f1, (1, 1, 0.2)); key_scale(pl, f1 + 3, (1, 1, 2.6)); key_scale(pl, f1 + 10, (0.4, 0.4, 3.2))
    key_loc(pl, f1, b + Vector((0, 0, -0.15))); key_loc(pl, f1 + 3, b + Vector((0, 0, 1.0))); key_loc(pl, f1 + 10, b + Vector((0, 0, 1.4)))
    vis(pl, [(f1, f1 + 10)])


def anim_talon(M, rig, rng):
    hover(rig, amp=0.05, period=64, recoil=[(56, 0.45)], brace=(18, 54, 0.16))
    vein_charge(M, 10, 56, 90, peak=3.4)
    co = core_obj()
    key_scale(co, 10, 1.0); key_scale(co, 52, 1.6); key_scale(co, 55, 0.7); key_scale(co, 58, 1.3); key_scale(co, 76, 1.0)
    bpy.context.scene.frame_set(36)
    cpos = world_pos(co)
    # charge streaks: thin bright needles racing into the core
    mm = fx_mat('mote', (0.8, 0.4, 1.0), 18)
    for i in range(16):
        ang = rng.uniform(0, 2 * math.pi)
        r = rng.uniform(1.3, 2.2)
        start = rng.randint(16, 44)
        p0 = cpos + Vector((math.cos(ang) * r, math.sin(ang) * r, rng.uniform(-0.2, 0.8)))
        d = cpos - p0
        s_ = cyl('streak', 0.018, 0.45, p0, mm, verts=4, axis='X', r2=0.004)
        s_.rotation_euler = (0, math.pi / 2 + math.atan2(-d.z, Vector((d.x, d.y)).length), math.atan2(d.y, d.x))
        key_loc(s_, start, p0)
        key_loc(s_, start + 9, cpos)
        vis(s_, [(start, start + 9)])
    tp = tips()
    bpy.context.scene.frame_set(56)
    ends = [world_pos(t) for t in tp]
    merge = (ends[0] + ends[1]) / 2 + Vector((1.1, 0, 0))
    hit = TARGET + Vector((0, 0, 0.45))
    for i, a in enumerate(ends):
        muzzle(a, 56, 0.3)
        beam(a, merge, 56, 63, width=0.07, name=f'feed{i}')
    beam(merge, hit, 57, 65, width=0.24, name='lance')
    # merge-point flare
    fmm = fx_mat('merge', (0.9, 0.6, 1.0), 0)
    mo = sphere('merge', 0.22, merge, fmm, sub=2)
    key_emit(fmm, 56, 0); key_emit(fmm, 57, 30); key_emit(fmm, 65, 0)
    vis(mo, [(57, 65)])
    impact(TARGET + Vector((0, 0, 0.1)), 58, 1.3, ring=True, debris=16, rng=rng)
    # one tight self-shockwave under the hull
    sm = fx_mat('shock', (0.6, 0.2, 1.0), 0)
    bpy.ops.mesh.primitive_torus_add(major_radius=1.0, minor_radius=0.035, major_segments=24, minor_segments=4, location=(0, 0, 0.05))
    r = bpy.context.active_object
    r.data.materials.append(sm)
    key_emit(sm, 56, 10); key_emit(sm, 66, 0)
    key_scale(r, 56, (0.9, 0.9, 1)); key_scale(r, 66, (1.5, 1.5, 1))
    vis(r, [(56, 66)])


BUILD = {'wraith': (build_wraith2, anim_wraith), 'manta': (build_manta, anim_manta),
         'spire': (build_spire, anim_spire), 'talon': (build_talon, anim_talon)}


def refine(unit, M):
    if unit == 'wraith':
        # narrower, sharper dart so it never reads as a small Talon
        for o in list(bpy.data.objects):
            if o.type in ('MESH', 'CURVE'):
                o.location.y *= 0.72
                o.scale.y *= 0.72
        for s in (1, -1):
            b = block('blade', (1.3, 0.05, 0.03), (0.5, s * 0.36, 1.08), M['vein'], bevel=0)
            b.rotation_euler.z = -s * 0.12
    if unit == 'manta':
        b = [o for o in bpy.data.objects if o.name.startswith('body')][0]
        b.data.materials.clear(); b.data.materials.append(M['plate'])
        for s in (1, -1):
            e = block('edge', (0.9, 0.05, 0.04), (-0.2, s * 1.25, 0.93), M['vein'], bevel=0)
            e.rotation_euler.z = s * 0.95
    if unit == 'spire':
        for i in range(3):
            a = i * 2 * math.pi / 3
            bipyramid('orbit', 0.12, 0.35, 0.2, (0.9 * math.cos(a), 0.9 * math.sin(a), 0.95), M['plate'], seg=4)
        # armoured collar: six angled plates around the base, and a lower guide ring
        for i in range(6):
            a = i * math.pi / 3
            p = block('collar', (0.34, 0.1, 0.3), (0.52 * math.cos(a), 0.52 * math.sin(a), 0.9), M['hull'], taper_top=(0.6, 1), bevel=0.02, rot=a + math.pi / 2)
            p.rotation_euler.x = 0.0
        ring('ring2', 0.6, 0.03, (0, 0, 0.78), M['plate'])
    if unit == 'talon':
        for s in (1, -1):
            for k in range(3):
                block('rib', (0.06, 0.66, 0.05), (-0.6 + k * 0.5, s * 0.75, 1.19 - k * 0.02), M['plate'], bevel=0)
            # heavy shoulder pods outboard: the Talon's signature wide stance
            block('pod', (1.5, 0.5, 0.45), (-0.25, s * 1.35, 0.95), M['hull'], taper_top=(0.7, 0.6), wedge=0.25, bevel=0.07)
            block('podplate', (1.1, 0.06, 0.3), (-0.3, s * 1.62, 0.98), M['plate'], taper_top=(0.8, 1), bevel=0.02)
            block('podvein', (1.0, 0.04, 0.05), (-0.25, s * 1.66, 1.0), M['vein'], bevel=0)
            cyl('podjet', 0.22, 0.04, (-0.25, s * 1.35, 0.66), M['core'], verts=8, axis='Z')
            block('strut', (0.5, 0.35, 0.12), (-0.25, s * 1.05, 1.0), M['plate'], bevel=0.02)


def target_dummy(rng):
    """A simple gold Arcadian-style hull to shoot at."""
    gold = mat('gold', (0.55, 0.38, 0.12), 0.9, 0.3)
    trim = mat('goldtrim', (0.9, 0.6, 0.2), 0.0, 0.3, (1.0, 0.6, 0.15), 3.0)
    h = block('dummy', (1.4, 1.0, 0.4), (TARGET.x + 0.6, 0, 0.55), gold, taper_top=(0.7, 0.7), bevel=0.12, rot=0.5)
    block('dummytrim', (1.0, 0.05, 0.06), (TARGET.x + 0.6, 0, 0.8), trim, bevel=0, rot=0.5)
    for k in range(5):
        a = rng.uniform(0, 6.28)
        r = rng.uniform(2, 6)
        block('rock', (rng.uniform(0.3, 0.8), rng.uniform(0.3, 0.7), rng.uniform(0.2, 0.5)),
              (2 + r * math.cos(a), r * math.sin(a) * 0.8 + (3 if k % 2 else -3), 0.1), mat('rock', (0.06, 0.05, 0.07), 0, 0.9),
              taper_top=(0.6, 0.6), bevel=0.08, rot=a)


def scene_setup():
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'
    sc.cycles.samples = 6 if PREVIEW else 16
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 4
    sc.render.resolution_x, sc.render.resolution_y = (960, 540)
    sc.render.resolution_percentage = 50 if PREVIEW else 100
    sc.render.fps = FPS
    sc.frame_start, sc.frame_end = 1, END
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'AgX - Punchy'
    sc.render.motion_blur_shutter = 0.5
    sc.render.use_motion_blur = False
    w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True
    w.node_tree.nodes['Background'].inputs['Color'].default_value = (0.014, 0.011, 0.024, 1)
    gm = mat('ground', (0.03, 0.028, 0.036), 0.0, 0.8)
    bpy.ops.mesh.primitive_plane_add(size=80, location=(0, 0, 0))
    bpy.context.active_object.data.materials.append(gm)
    for nm, e, col, rot in (('key', 2.6, (0.8, 0.82, 1.0), (50, 0, -35)), ('rim', 1.5, (0.65, 0.45, 1.0), (55, 0, 160))):
        li = bpy.data.lights.new(nm, 'SUN'); li.energy = e; li.color = col
        lo = bpy.data.objects.new(nm, li); lo.rotation_euler = tuple(math.radians(v) for v in rot)
        bpy.context.collection.objects.link(lo)
    cam = bpy.data.cameras.new('cam'); cam.lens = 31
    co = bpy.data.objects.new('cam', cam); bpy.context.collection.objects.link(co); sc.camera = co
    co.location = (2.6, -9.6, 4.4)
    d = Vector((3.0, 0, 0.6)) - co.location
    co.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    # slow push-in
    co.keyframe_insert('location', frame=1)
    co.location = (2.8, -8.8, 4.0)
    co.keyframe_insert('location', frame=END)


def run():
    reset()
    build, anim = BUILD[UNIT]
    rng = random.Random({'wraith': 3, 'manta': 5, 'spire': 9, 'talon': 13}[UNIT])
    M = mats_v3()
    build(M, rng)
    refine(UNIT, M)
    to_mesh_all()
    tris = tri_count()
    os.makedirs(OUTROOT, exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=os.path.join(OUTROOT, f'xylos_{UNIT}.glb'), export_format='GLB')
    print('TRIS', UNIT, tris, flush=True)
    rig = make_rig()
    jets(M)
    target_dummy(random.Random(1))
    scene_setup()
    anim(M, rig, rng)
    react_target()
    out = os.path.join(OUTROOT, UNIT)
    os.makedirs(out, exist_ok=True)
    sc = bpy.context.scene
    frames = range(1, END + 1, 8) if PREVIEW else range(1, END + 1)
    for f in frames:
        sc.frame_set(f)
        sc.render.filepath = os.path.join(out, f'{f:04d}.png')
        bpy.ops.render.render(write_still=True)
    print('RENDERED', UNIT, flush=True)


run()
