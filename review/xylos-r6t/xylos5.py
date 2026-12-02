"""Xylos round 6: weapons AND movement, every motion with a purpose. Two views per unit:
the close 3/4 view and the gameplay (top-down, ~60 degree) view.

Movement (new): each unit drives in on an S-curve and stops to fight.
  - the weapon (prongs) swings toward the new heading BEFORE the hull turns, then locks on the target
    while the hull is still finishing its turn (turret moves without the vehicle);
  - the hull banks into turns (twist) and dips its nose when it brakes; heavy units bank less;
  - Spire's gyro ring tilts into the turn like a gyroscope.
  - vein pulses are now in the unit's own space, so the energy build-up can start while it is still moving.

Weapon reworks (David, round 5 notes):
  Manta  no ball at the emitters: a hair-thin targeting filament locks first, then the beam opens from a
         narrow throat; the contact is a splash ON the target hull with sparks and a glowing scorch trail.
  Spire  energy rises up THROUGH the whole crystal: each pulse is a bright band climbing the body and
         the crystal stays lit up to a rising fill line; at full charge the light surges to the tip and
         the orb lofts out. No blob growing at the tip.
  Talon  electric and refined, and slower to read: arcs crackle between the prongs while it compresses;
         on release, jagged arcs feed a merge node and a lance with a white-hot core, a breathing sheath
         and lightning wrapped around it travels out and holds for almost a second.

Run: bpyenv/bin/python xylos5.py <unit> <out_dir> [preview]   (env FRAMES=a,b  CAMS=34,top)
"""
import math
import os
import random
import sys

import bpy
from mathutils import Vector, Matrix

HERE5 = os.path.dirname(os.path.abspath(__file__))
_src4 = open(os.path.join(HERE5, 'xylos4.py')).read().rsplit('\nrun()', 1)[0]
__file__ = os.path.join(HERE5, 'xylos4.py')
exec(_src4)

OFF = 36            # original 96-frame firing animations start here
D = OFF + 22        # the drive ends (unit parked, weapon locked) before any world-space effect
END2 = END + OFF    # 132 frames = 5.5 s
RIG = None

# ---------------------------------------------------------------- veins in the unit's own space
_pulse_vein4 = pulse_vein


def pulse_vein(name, mode, centre=(0.0, 0.0), width=0.18, base=0.4, color=(0.42, 0.02, 1.0)):
    m = _pulse_vein4(name, mode, centre, width, base, color)
    N, L = m.node_tree.nodes, m.node_tree.links
    geo = [n for n in N if n.bl_idname == 'ShaderNodeNewGeometry'][0]
    sep = [n for n in N if n.bl_idname == 'ShaderNodeSeparateXYZ'][0]
    tc = N.new('ShaderNodeTexCoord')
    tc.object = RIG
    L.new(tc.outputs['Object'], sep.inputs[0])
    N.remove(geo)
    return m


# ---------------------------------------------------------------- lightning
ARC_M = None


def arc_mat():
    global ARC_M
    if ARC_M is None:
        ARC_M = fx_mat('arc', (0.85, 0.62, 1.0), 45)
    return ARC_M


def jag_points(a, b, rng, segs=10, amp=0.08, helix=None):
    """Jagged path a->b; jitter tapers to 0 at both ends. helix=(radius, turns, phase) wraps it around the axis."""
    d = b - a
    ax = d.normalized()
    u = ax.cross(Vector((0, 0, 1)))
    if u.length < 1e-3:
        u = ax.cross(Vector((0, 1, 0)))
    u.normalize()
    v = ax.cross(u)
    pts = []
    for i in range(segs + 1):
        t = i / segs
        env = math.sin(math.pi * t)
        p = a + d * t
        if helix:
            r, turns, ph = helix
            th = 2 * math.pi * turns * t + ph
            p = p + (u * math.cos(th) + v * math.sin(th)) * r * (0.35 + 0.65 * env)
        if 0 < i < segs:
            p = p + (u * rng.uniform(-1, 1) + v * rng.uniform(-1, 1)) * amp * env
        pts.append(p)
    return pts


def arc_obj(name, pts, radius=0.016, f=1, life=2, m=None, parent=None):
    crv = bpy.data.curves.new(name, 'CURVE')
    crv.dimensions = '3D'
    crv.bevel_depth = radius
    crv.bevel_resolution = 0
    sp = crv.splines.new('POLY')
    sp.points.add(len(pts) - 1)
    for i, p in enumerate(pts):
        sp.points[i].co = (p.x, p.y, p.z, 1)
    ob = bpy.data.objects.new(name, crv)
    bpy.context.collection.objects.link(ob)
    crv.materials.append(m or arc_mat())
    if parent is not None:
        ob.parent = parent
        ob.matrix_parent_inverse = parent.matrix_world.inverted()
    vis(ob, [(f, f + life)])
    return ob


def aim_rot(d):
    """Euler that points a cyl() (built along local Z) along direction d."""
    return d.to_track_quat('Z', 'Y').to_euler()


# ---------------------------------------------------------------- MANTA: filament, throat beam, splash on the hull
def anim_manta(M, rig, rng):
    """Ripples spread from the core over the wings; when they reach the emitters a hair-thin targeting
    filament locks on, then the beam opens and sweeps across the target hull, fed by each ripple."""
    vm = pulse_vein('veinR', 'r', centre=(0.1, 0.0), width=0.26, base=0.3)
    for ob in bpy.data.objects:
        if ob.type == 'MESH' and is_vein(ob):
            ob.data.materials.clear(); ob.data.materials.append(vm)
    charge = [(6, 12), (20, 10), (30, 8), (37, 6)]
    sustain = [(43, 5), (48, 5), (53, 5), (58, 5), (63, 5)]
    pulses(vm, charge + sustain, 0.0, 1.7, amp=10.0)
    core_pulse(M, [s for s, _ in charge + sustain], peak=12)
    f0, f1 = 43, 70
    prong_flash(M['prong'], [s + n for s, n in charge + sustain], peak=6)
    hover(rig, amp=0.08, period=60, recoil=[(f0, 0.12)])
    tp = tips()
    dummy = [o for o in bpy.data.objects if o.name == 'dummy'][0]
    bvh = bvh_of([dummy])
    feeds = sustain + [charge[-1]]

    def aim_pt(f):
        u = max(0.0, min(1.0, (f - f0) / (f1 - f0)))
        u = u * u * (3 - 2 * u)
        return Vector((TARGET.x + 0.6, -0.5 + 1.0 * u, 0.5))

    def contact(a, f):
        p = aim_pt(f)
        d = (p - a).normalized()
        hit, nrm, _, _ = bvh.ray_cast(a, d, 30.0)
        return (hit, nrm) if hit is not None else (p, -d)

    bpy.context.scene.frame_set(f0)
    for i, t in enumerate(tp):
        a = world_pos(t)
        # 1) targeting filament: flickers on 3 frames before the beam, from the emitter to the first contact point
        fm_ = fx_mat(f'fil{i}', (0.95, 0.8, 1.0), 0)
        h0, _ = contact(a, f0)
        fl = cyl(f'fil{i}', 0.012, 1.0, (a + h0) / 2, fm_, verts=4, axis='Z')
        fl.rotation_euler = aim_rot(h0 - a)
        fl.scale = (1, 1, (h0 - a).length)
        for f, e in ((f0 - 4, 0), (f0 - 3, 14), (f0 - 2, 4), (f0 - 1, 22), (f0, 0)):
            key_emit(fm_, f, e)
        vis(fl, [(f0 - 3, f0)])
        # 2) the beam: narrow throat at the emitter opening to full width (no ball), white core inside
        for nm, w, r1, col, st in ((f'beam{i}', 0.09, 0.3, (0.7, 0.25, 1.0), 22), (f'beamc{i}', 0.028, 0.6, (1.0, 0.85, 1.0), 42)):
            fm = fx_mat(nm, col, st)
            ob = cyl(nm, r1, 1.0, a, fm, verts=10, axis='Z', r2=1.0)
            for f in range(f0, f1 + 1):
                b, _ = contact(a, f)
                d = b - a
                feed = max(math.exp(-((f - (s + n)) ** 2) / 3.0) for s, n in feeds)
                width = w * (0.85 + 0.55 * feed) * (0.2 if f >= f1 - 1 else 1.0) * (0.55 if f == f0 else 1.0)
                ob.location = (a + b) / 2
                ob.rotation_euler = aim_rot(d)
                ob.scale = (width, width, d.length)
                for path in ('location', 'rotation_euler', 'scale'):
                    ob.keyframe_insert(path, frame=f)
            vis(ob, [(f0, f1)])
        # emitter glow on the hull (light, not geometry)
        lo = point_light(f'emit{i}', a + Vector((-0.1, 0, 0.15)), (0.7, 0.3, 1.0))
        for f, e in ((f0 - 4, 0), (f0, 120), (f1 - 2, 120), (f1 + 3, 0)):
            lo.data.energy = e; lo.data.keyframe_insert('energy', frame=f)
    # 3) contact: a flat splash ON the hull, sparks thrown off it, scorch glowing then cooling where it passed
    a_mid = (world_pos(tp[0]) + world_pos(tp[1])) / 2
    sm = fx_mat('splash', (0.95, 0.7, 1.0), 12)
    spk = fx_mat('mspark', (1.0, 0.75, 0.95), 30)
    for f in range(f0, f1 - 1):
        hit, nrm = contact(a_mid, f)
        sp = cyl('splash', 1.0, 0.02, hit + nrm * 0.03, sm, verts=12, axis='Z')
        sp.rotation_euler = aim_rot(nrm)
        r = 0.09 + 0.05 * ((f * 7919) % 5) / 5
        key_scale(sp, f, (r, r, 1)); key_scale(sp, f + 1, (r * 1.25, r * 1.25, 1))
        vis(sp, [(f, f + 1)])
        # scorch: a small glowing patch left behind that cools over ~18 frames
        cm = mat('scorch', (0.03, 0.02, 0.03), 0.0, 0.9, (1.0, 0.45, 0.2), 0)
        sc = cyl('scorch', 0.09, 0.01, hit + nrm * 0.012, cm, verts=6, axis='Z')
        sc.rotation_euler = aim_rot(nrm)
        sc.scale = (1.6, 1.0, 1.0)
        sc.parent = dummy
        sc.matrix_parent_inverse = dummy.matrix_world.inverted()
        key_emit(cm, f, 0); key_emit(cm, f + 1, 9); key_emit(cm, f + 10, 2.5); key_emit(cm, f + 22, 0)
        vis(sc, [(f + 1, END)])
        if f % 2 == 0:
            refl = (Vector((-1, 0, 0)) - 2 * Vector((-1, 0, 0)).dot(nrm) * nrm).normalized()
            for k in range(3):
                dv = (refl + Vector((rng.uniform(-0.6, 0.6), rng.uniform(-0.8, 0.8), rng.uniform(0.2, 0.9)))).normalized()
                st = cyl('mspark', 0.012, 1.0, hit, spk, verts=4, axis='Z')
                st.rotation_euler = aim_rot(dv)
                sp_ = rng.uniform(0.18, 0.32)
                for t in range(0, 7, 2):
                    key_loc(st, f + t, hit + dv * sp_ * t + Vector((0, 0, -0.02 * t * t)))
                    key_scale(st, f + t, (1, 1, 0.22 * (1 - t / 8)))
                vis(st, [(f, f + 6)])
    for f in range(f0 + 2, f1, 7):
        hit_target(f, 0.45)
    lo = point_light('contact', aim_pt(f0) + Vector((-0.5, 0, 0.4)), (0.8, 0.4, 1.0))
    lo.data.energy = 0; lo.data.keyframe_insert('energy', frame=f0 - 1)
    for f in range(f0, f1 + 4):
        lo.location = contact(a_mid, f)[0] + Vector((-0.45, 0, 0.35))
        lo.keyframe_insert('location', frame=f)
        lo.data.energy = 0 if f >= f1 else 260 + 80 * ((f * 31) % 4)
        lo.data.keyframe_insert('energy', frame=f)


# ---------------------------------------------------------------- SPIRE: energy rises through the whole crystal
def crystal_fill(name, z0, z1, color=(0.42, 0.02, 1.0)):
    """Emission = gain * (fill * band(floor < z < level) * (0.35 + 0.65*height) + amp * gauss(z - flow)).
    Coordinates are in the unit's space (RIG). Keyable values: flow, amp, gain, level, floor, fill."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    N, L = m.node_tree.nodes, m.node_tree.links
    bsdf = N['Principled BSDF']
    bsdf.inputs['Base Color'].default_value = (0.08, 0.02, 0.2, 1)
    bsdf.inputs['Roughness'].default_value = 0.25
    bsdf.inputs['Metallic'].default_value = 0.2
    bsdf.inputs['Emission Color'].default_value = (*color, 1)
    tc = N.new('ShaderNodeTexCoord'); tc.object = RIG
    sep = N.new('ShaderNodeSeparateXYZ'); L.new(tc.outputs['Object'], sep.inputs[0])
    z = sep.outputs['Z']
    vals = {}
    for k, v in (('flow', -9.0), ('amp', 0.0), ('gain', 1.0), ('level', z0 - 0.3), ('floor', z0 - 0.3), ('fill', 3.5)):
        n = N.new('ShaderNodeValue'); n.name = k; n.outputs[0].default_value = v; vals[k] = n

    def op(o, a, b=None, clamp=False):
        n = N.new('ShaderNodeMath'); n.operation = o; n.use_clamp = clamp
        for i, x in enumerate((a, b)):
            if x is None:
                continue
            if isinstance(x, (int, float)):
                n.inputs[i].default_value = x
            else:
                L.new(x, n.inputs[i])
        return n.outputs[0]
    soft = 0.1
    below = op('MULTIPLY_ADD', op('SUBTRACT', vals['level'].outputs[0], z), None)
    below.node.inputs[1].default_value = 1 / soft; below.node.inputs[2].default_value = 0.5; below.node.use_clamp = True
    above = op('MULTIPLY_ADD', op('SUBTRACT', z, vals['floor'].outputs[0]), None)
    above.node.inputs[1].default_value = 1 / soft; above.node.inputs[2].default_value = 0.5; above.node.use_clamp = True
    band = op('MULTIPLY', below, above)
    height = op('MULTIPLY_ADD', z, None)
    height.node.inputs[1].default_value = 0.65 / (z1 - z0); height.node.inputs[2].default_value = 0.35 - 0.65 * z0 / (z1 - z0)
    filled = op('MULTIPLY', op('MULTIPLY', band, height), vals['fill'].outputs[0])
    d = op('SUBTRACT', z, vals['flow'].outputs[0])
    g = op('EXPONENT', op('MULTIPLY', op('MULTIPLY', d, d), -1 / (0.22 ** 2)))
    pulse = op('MULTIPLY', g, vals['amp'].outputs[0])
    total = op('MULTIPLY', op('ADD', filled, pulse), vals['gain'].outputs[0])
    L.new(total, bsdf.inputs['Emission Strength'])
    mix = N.new('ShaderNodeMix'); mix.data_type = 'RGBA'
    L.new(op('MULTIPLY', g, 1.4, clamp=True), mix.inputs['Factor'])
    mix.inputs['A'].default_value = (*color, 1)
    mix.inputs['B'].default_value = (1.0, 0.62, 1.0, 1)
    L.new(mix.outputs['Result'], bsdf.inputs['Emission Color'])
    return m


def anim_spire(M, rig, rng):
    """Climb: each pulse is a bright band rising up THROUGH the crystal; behind it the crystal stays lit up to
    a fill line that rises a step per pulse, and the gyro spins faster. Full: the charge surges up into the
    tip and the orb lofts straight out of the top; the marker lights; the orb drops on the target."""
    vm = pulse_vein('veinZ', 'z', width=0.3, base=0.3)
    for ob in bpy.data.objects:
        if ob.type == 'MESH' and is_vein(ob):
            ob.data.materials.clear(); ob.data.materials.append(vm)
    crystal = [o for o in bpy.data.objects if o.name.startswith('crystal')][0]
    z0, z1 = 0.7, 3.0
    cm = crystal_fill('crystalfill', z0, z1)
    crystal.data.materials.clear(); crystal.data.materials.append(cm)
    climbs = [(6, 10), (18, 9), (28, 8), (36, 6), (42, 5)]
    pulses(vm, climbs, 0.7, 2.9, amp=11.0)
    pulses(cm, climbs, z0 - 0.1, z1 + 0.1, amp=9.0)
    arrivals = [s + n for s, n in climbs]
    launch = 48
    # the fill line rises one step per pulse (charge accumulating in the body)
    key_val(cm, 'level', 1, z0 - 0.3)
    key_val(cm, 'floor', 1, z0 - 0.3)
    for k, f in enumerate(arrivals):
        key_val(cm, 'level', f - 1, z0 - 0.3 + (z1 - z0 + 0.3) * k / len(arrivals))
        key_val(cm, 'level', f + 2, z0 - 0.3 + (z1 - z0 + 0.3) * (k + 1) / len(arrivals))
    for k, f in enumerate(arrivals):
        key_val(cm, 'fill', f, 3.5 + 1.2 * k)
    # launch: the whole column surges up into the tip (floor sweeps up to the top), then the crystal goes dim
    key_val(cm, 'floor', launch - 3, z0 - 0.3)
    key_val(cm, 'floor', launch, z1 + 0.2)
    key_val(cm, 'fill', launch - 3, 3.5 + 1.2 * (len(arrivals) - 1))
    key_val(cm, 'fill', launch - 1, 9.0)
    key_val(cm, 'level', launch + 1, z1 + 0.2)
    key_val(cm, 'floor', launch + 2, z0 - 0.3); key_val(cm, 'level', launch + 2, z0 - 0.3)
    key_val(cm, 'fill', launch + 2, 3.5)
    # slow refill to idle so it reads as "spent"
    key_val(cm, 'level', launch + 20, z0 + 0.4)
    hover(rig, amp=0.1, period=56, recoil=[(launch, 0.02)], dip=0.25)
    ringo = [ob for ob in bpy.data.objects if ob.name.startswith('ring') and not ob.name.startswith('ring2')][0]
    spin, rate = 0.0, 0.04
    for f in range(1, END + 1):
        if f in arrivals:
            rate += 0.09
        if f > launch:
            rate = max(0.04, rate * 0.93)
        spin += rate
        ringo.rotation_euler.z = spin
        ringo.keyframe_insert('rotation_euler', index=2, frame=f)
    key_scale(ringo, launch - 1, 1.0); key_scale(ringo, launch + 1, 1.2); key_scale(ringo, launch + 8, 1.0)
    co = core_obj()
    # the tip only flares at the moment the surge reaches it (no growing blob)
    cmat = M['core']
    key_emit(cmat, 1, 4); key_emit(cmat, launch - 2, 5); key_emit(cmat, launch, 40); key_emit(cmat, launch + 4, 3)
    key_scale(co, launch - 2, 1.0); key_scale(co, launch, 1.25); key_scale(co, launch + 2, 0.6); key_scale(co, launch + 14, 1.0)
    bpy.context.scene.frame_set(launch)
    crown = world_pos(co) + Vector((0, 0, 0.25))
    land = TARGET + Vector((0.4, 0, 0.0))
    om = fx_mat('orb', (0.8, 0.35, 1.0), 26)
    orb = sphere('orb', 0.3, crown, om, sub=3)
    oc = sphere('orbc', 0.16, crown, fx_mat('orbc', (1.0, 0.9, 1.0), 50), sub=3)
    up_end, down_start, hit_f = launch + 7, launch + 12, launch + 24
    path = []
    for f in range(launch, hit_f + 1):
        if f <= up_end:
            u = (f - launch) / (up_end - launch)
            p = crown + Vector((0.15 * u, 0, 5.5 * (1 - (1 - u) ** 2)))
        elif f < down_start:
            u = (f - up_end) / (down_start - up_end)
            p = Vector((crown.x + 0.15 + (land.x - crown.x) * u, 0, crown.z + 5.5 + 1.0 * math.sin(math.pi * u)))
        else:
            u = (f - down_start) / (hit_f - down_start)
            p = Vector((land.x, land.y, land.z + 6.0 * (1 - u) ** 1.6))
        key_loc(orb, f, p); key_loc(oc, f, p)
        path.append((f, p))
    vis(orb, [(launch, hit_f)]); vis(oc, [(launch, hit_f)])
    for o in (orb, oc):
        key_scale(o, launch, (0.5, 0.5, 0.5)); key_scale(o, launch + 2, (0.8, 0.8, 1.9)); key_scale(o, up_end, (0.9, 0.9, 1.4))
        key_scale(o, down_start, (0.8, 0.8, 2.0)); key_scale(o, hit_f, (0.8, 0.8, 2.2))
    tm = fx_mat('trail', (0.65, 0.2, 1.0), 14)
    tr = cyl('trail', 0.2, 1.0, crown, tm, verts=8, axis='Z', r2=0.02)
    pos = dict(path)
    for f, p in path:
        back = pos.get(f - 2, crown)
        dd = p - back
        if dd.length < 1e-3:
            dd = Vector((0, 0, 0.01))
        tr.location = (p + back) / 2
        tr.rotation_euler = dd.to_track_quat('-Z', 'Y').to_euler()
        tr.scale = (1.0, 1.0, max(0.05, dd.length))
        for pth in ('location', 'rotation_euler', 'scale'):
            tr.keyframe_insert(pth, frame=f)
    key_emit(tm, launch, 16); key_emit(tm, hit_f, 22)
    vis(tr, [(launch + 1, hit_f)])
    mm = fx_mat('marker', (0.75, 0.25, 1.0), 0)
    bpy.ops.mesh.primitive_torus_add(major_radius=1.0, minor_radius=0.035, major_segments=28, minor_segments=4,
                                     location=(land.x, land.y, 0.04))
    mk = bpy.context.active_object
    mk.data.materials.append(mm)
    key_scale(mk, launch + 1, (1.15, 1.15, 1)); key_scale(mk, hit_f, (0.55, 0.55, 1))
    for f in range(launch + 1, hit_f + 1, 2):
        key_emit(mm, f, 5 if (f // 2) % 2 else 2.5)
    vis(mk, [(launch + 1, hit_f)])
    lo = point_light('launch', crown + Vector((0, 0, 0.3)), (0.8, 0.4, 1.0))
    flash_light(lo, launch, 500, decay=8)
    impact(land, hit_f, 1.15, ring=True, debris=14, rng=rng)
    pm = fx_mat('plume', (0.7, 0.25, 1.0), 0)
    pl = cyl('plume', 0.35, 1.0, land, pm, verts=10, axis='Z', r2=0.05)
    key_emit(pm, hit_f, 18); key_emit(pm, hit_f + 10, 0)
    key_scale(pl, hit_f, (1, 1, 0.2)); key_scale(pl, hit_f + 3, (1, 1, 2.4)); key_scale(pl, hit_f + 10, (0.4, 0.4, 3.0))
    key_loc(pl, hit_f, land + Vector((0, 0, 0.1))); key_loc(pl, hit_f + 3, land + Vector((0, 0, 1.2))); key_loc(pl, hit_f + 10, land + Vector((0, 0, 1.6)))
    vis(pl, [(hit_f, hit_f + 10)])


# ---------------------------------------------------------------- TALON: compression, crackle, electric lance
def anim_talon(M, rig, rng):
    """Compression: energy is pulled IN from the pods to the core, faster and faster, while the hull braces and
    arcs start jumping between the prongs. Release: a wave races out, arcs feed a merge node, and an electric
    lance (white core, breathing sheath, lightning wound round it) travels to the target and holds."""
    centre = (-0.2, 0.0)
    vin = pulse_vein('veinT', 'r', centre=centre, width=0.3, base=0.3)
    for ob in bpy.data.objects:
        if ob.type == 'MESH' and is_vein(ob):
            ob.data.materials.clear(); ob.data.materials.append(vin)
    inward = [(6, 10), (17, 9), (27, 8), (35, 6), (41, 5), (46, 4), (50, 3)]
    fire = 57
    hold = 20  # lance lifetime: slow enough to read
    release = (fire - 4, 4)
    pulses(vin, inward, 2.0, 0.0, amp=9.0)

    def rel():
        key_val(vin, 'flow', release[0] - 1, -0.9)
        key_val(vin, 'flow', release[0], 0.0)
        key_val(vin, 'flow', release[0] + release[1], 2.4)
        key_val(vin, 'flow', release[0] + release[1] + 4, 3.2)
        key_val(vin, 'amp', release[0] - 1, 9.0)
        key_val(vin, 'amp', release[0], 16.0)
        key_val(vin, 'amp', fire + hold, 9.0)
    linear_keys(rel)
    key_val(vin, 'gain', 1, 1.0); key_val(vin, 'gain', fire + hold, 1.3); key_val(vin, 'gain', END - 4, 0.65)
    hover(rig, amp=0.05, period=64, recoil=[(fire, 0.3)], brace=(20, fire - 3, 0.16))
    co = core_obj()
    size = 1.0
    key_scale(co, 1, 1.0)
    for s, n in inward:
        key_scale(co, s + n - 1, size)
        size += 0.1
        key_scale(co, s + n + 1, size)
    key_scale(co, release[0], size); key_scale(co, release[0] + 2, 0.6); key_scale(co, fire + hold + 6, 1.0)
    core_pulse(M, [s + n for s, n in inward], peak=10)
    key_emit(M['core'], release[0], 30); key_emit(M['core'], fire + hold, 12); key_emit(M['core'], fire + hold + 6, 5)
    prong_flash(M['prong'], [fire], peak=12)
    key_emit(M['prong'], fire + hold, 8); key_emit(M['prong'], fire + hold + 5, 0.9)
    # streaks drawn into the core (unit-local: parented to the rig so they ride along while it drives)
    bpy.context.scene.frame_set(36)
    cpos = world_pos(co)
    sm_ = fx_mat('mote', (0.8, 0.4, 1.0), 16)
    for i, (s, n) in enumerate(inward):
        for j in range(2):
            ang = rng.uniform(0, 2 * math.pi)
            r = rng.uniform(1.3, 2.0)
            p0 = cpos + Vector((math.cos(ang) * r, math.sin(ang) * r, rng.uniform(-0.1, 0.6)))
            d = cpos - p0
            st = cyl('streak', 0.018, 0.4, p0, sm_, verts=4, axis='X', r2=0.004)
            st.rotation_euler = (0, math.pi / 2 + math.atan2(-d.z, Vector((d.x, d.y)).length), math.atan2(d.y, d.x))
            key_loc(st, s, p0); key_loc(st, s + n, cpos)
            st.parent = rig
            vis(st, [(s, s + n)])
    tp = tips()
    # crackle between the prong tips while compressing, more and more often
    cf = 40
    while cf < fire - 1:
        bpy.context.scene.frame_set(cf)
        a, b = world_pos(tp[0]), world_pos(tp[1])
        mid_bow = Vector((0.15 + 0.1 * rng.random(), 0, 0.05))
        pts = jag_points(a, (a + b) / 2 + mid_bow, rng, segs=5, amp=0.06) + jag_points((a + b) / 2 + mid_bow, b, rng, segs=5, amp=0.06)[1:]
        arc_obj('crackle', pts, 0.011, cf, 2)
        cf += 4 if cf < 48 else 2
    bpy.context.scene.frame_set(fire + 2)
    ends = [world_pos(t) for t in tp]
    merge = (ends[0] + ends[1]) / 2 + Vector((1.1, 0, 0))
    dummy = [o for o in bpy.data.objects if o.name == 'dummy'][0]
    bvh = bvh_of([dummy])
    aimp = TARGET + Vector((0.6, 0, 0.5))
    hit, nrm, _, _ = bvh.ray_cast(merge, (aimp - merge).normalized(), 30.0)
    hit = hit if hit is not None else aimp
    L_ = (hit - merge).length
    ax = (hit - merge).normalized()
    # merge node: small and hot
    fmm = fx_mat('merge', (0.95, 0.75, 1.0), 0)
    mo = sphere('merge', 0.09, merge, fmm, sub=3)
    key_emit(fmm, fire - 1, 0); key_emit(fmm, fire, 30); key_emit(fmm, fire + hold, 24); key_emit(fmm, fire + hold + 3, 0)
    key_scale(mo, fire, 0.6); key_scale(mo, fire + 2, 1.1); key_scale(mo, fire + hold, 1.0); key_scale(mo, fire + hold + 3, 0.2)
    vis(mo, [(fire, fire + hold + 3)])
    # feeds: jagged arcs from each prong to the node, re-struck every 2 frames
    for f in range(fire - 1, fire + hold, 2):
        for a in ends:
            arc_obj('feed', jag_points(a, merge, rng, segs=7, amp=0.07), 0.016, f, 2)
    # lance: front travels out over 4 frames, then holds; core + breathing sheath + wound lightning
    front = 4
    for nm, w, col, st, verts in (('lsheath', 0.13, (0.6, 0.2, 1.0), 9, 10), ('lcore', 0.035, (1.0, 0.9, 1.0), 60, 6)):
        fm = fx_mat(nm, col, st)
        ob = cyl(nm, 1.0, 1.0, merge, fm, verts=verts, axis='Z')
        ob.rotation_euler = aim_rot(ax)
        for f in range(fire, fire + hold + 4):
            g = min(1.0, (f - fire + 1) / front)
            tip = merge + ax * L_ * g
            breathe = 1.0 + (0.18 * math.sin(f * 1.7) if nm == 'lsheath' else 0.08 * math.sin(f * 2.3))
            fade = 1.0 if f < fire + hold else max(0.05, 1 - (f - fire - hold + 1) / 4)
            ob.location = (merge + tip) / 2
            ob.scale = (w * breathe * fade, w * breathe * fade, max(0.01, L_ * g))
            ob.keyframe_insert('location', frame=f)
            ob.keyframe_insert('scale', frame=f)
        vis(ob, [(fire, fire + hold + 4)])
    fr = cyl('lfront', 0.2, 1.0, merge, fx_mat('lfront', (1.0, 0.85, 1.0), 40), verts=10, axis='Z', r2=0.0)
    fr.rotation_euler = aim_rot(ax)
    for f in range(fire, fire + front + 1):
        g = min(1.0, (f - fire + 1) / front)
        key_loc(fr, f, merge + ax * (L_ * g + 0.4))
        key_scale(fr, f, (1, 1, 0.9))
    vis(fr, [(fire, fire + front)])
    for f in range(fire, fire + hold + 2, 2):
        g = min(1.0, (f - fire + 1) / front)
        tip = merge + ax * L_ * g
        for k in range(3):
            pts = jag_points(merge, tip, rng, segs=max(4, int(14 * g)), amp=0.05,
                             helix=(0.17, 2.2 + 0.4 * k, k * 2.094 + f * 0.9))
            arc_obj('lancearc', pts, 0.015, f, 2)
    # contact: arcs crawl over the target hull while the lance holds
    for f in range(fire + front, fire + hold, 2):
        for k in range(2):
            d = Vector((rng.uniform(-0.2, 0.6), rng.uniform(-0.7, 0.7), rng.uniform(-0.3, 0.3)))
            hit2, _, _, _ = bvh.ray_cast(hit + d - ax * 1.0, ax, 3.0)
            if hit2 is not None:
                arc_obj('crawl', jag_points(hit, hit2, rng, segs=5, amp=0.05), 0.01, f, 2)
    for i, a in enumerate(ends):
        lo = point_light(f'tipglow{i}', a + Vector((0.1, 0, 0.2)), (0.7, 0.3, 1.0))
        for f, e in ((fire - 2, 0), (fire, 160), (fire + hold, 120), (fire + hold + 4, 0)):
            lo.data.energy = e; lo.data.keyframe_insert('energy', frame=f)
    lo = point_light('lancehit', hit - ax * 0.5 + Vector((0, 0, 0.3)), (0.8, 0.45, 1.0))
    for f in range(fire + front - 1, fire + hold + 5):
        lo.data.energy = 0 if (f < fire + front or f > fire + hold + 1) else 380 + 140 * ((f * 13) % 3)
        lo.data.keyframe_insert('energy', frame=f)
    impact(hit - ax * 0.1, fire + front, 0.55, ring=True, debris=12, rng=rng)
    for f in range(fire + front + 5, fire + hold, 6):
        hit_target(f, 0.6)
    shk = fx_mat('shock', (0.6, 0.2, 1.0), 0)
    bpy.ops.mesh.primitive_torus_add(major_radius=1.0, minor_radius=0.035, major_segments=24, minor_segments=4, location=(0, 0, 0.05))
    r = bpy.context.active_object
    r.data.materials.append(shk)
    key_emit(shk, fire, 10); key_emit(shk, fire + 10, 0)
    key_scale(r, fire, (0.9, 0.9, 1)); key_scale(r, fire + 10, (1.5, 1.5, 1))
    vis(r, [(fire, fire + 10)])


BUILD = {'wraith': (build_wraith2, anim_wraith), 'manta': (build_manta, anim_manta),
         'spire': (build_spire, anim_spire), 'talon': (build_talon, anim_talon)}


# ---------------------------------------------------------------- movement
DRIVE = {  # v: m/frame cruise; lead: frames the weapon leads the hull; bank/pitch: max radians
    'wraith': dict(v=0.17, lead=7, bank=0.34, pitch=0.08, turn=1.0, pivot=(0.85, 0, 0.95)),
    'manta': dict(v=0.15, lead=6, bank=0.42, pitch=0.06, turn=0.9, pivot=(0.3, 0, 0.92)),
    'spire': dict(v=0.085, lead=0, bank=0.12, pitch=0.05, turn=0.7, pivot=None, gyro=(0, 0, 1.4)),
    'talon': dict(v=0.10, lead=9, bank=0.09, pitch=0.09, turn=0.75, pivot=(0.9, 0, 1.0)),
}


def smooth(a, b, x):
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def drive_path(p):
    """Heading h(f) and position pos(f) for f in 1..D, ending parked at the origin facing +X."""
    def h(f):
        u = max(0.0, min(1.0, (f - 1) / (D - 1)))
        return p['turn'] * (1.1 * math.sin(2 * math.pi * u) * (1 - u) ** 1.5 + 0.6 * (1 - u) ** 2)

    def v(f):
        u = (f - 1) / (D - 1)
        return p['v'] * (1 - smooth(0.7, 1.0, u))
    pos = {D: Vector((0, 0, 0))}
    for f in range(D - 1, 0, -1):
        hm = h(f + 0.5)
        pos[f] = pos[f + 1] - Vector((math.cos(hm), math.sin(hm), 0)) * v(f + 0.5)
    return h, v, pos


# ---------------------------------------------------------------- weapon mounts (round 6b: turrets felt disconnected)
def add_mounts(M, unit):
    """Give the turning weapon a real mount: a collar it turns in, a yoke the prongs sit on, a static base ring
    cut into the hull, and a glowing conduit carrying charge from the core into the mount."""
    p = DRIVE[unit]
    if not p['pivot']:
        return
    P = Vector(p['pivot'])
    bpy.context.view_layer.update()
    prongs = [o for o in bpy.data.objects if o.type == 'MESH' and o.name.startswith('prong') and not o.name.startswith('prongtip')]
    ys = [(o.matrix_world @ Vector(c)).y for o in prongs for c in o.bound_box]
    span = max(ys) - min(ys)
    core = [o for o in bpy.data.objects if o.name.startswith('core')][0]
    cc = sum(((core.matrix_world @ Vector(c)) for c in core.bound_box), Vector()) / 8
    r = {'wraith': 0.17, 'manta': 0.19, 'talon': 0.24}[unit]
    # hull side: recessed base plate + glowing seam ring the collar turns in
    cyl('mountbase', r * 1.35, 0.06, P + Vector((0, 0, -0.1)), M['hull'], verts=12, axis='Z')
    bpy.ops.mesh.primitive_torus_add(major_radius=r * 1.12, minor_radius=0.022, major_segments=16, minor_segments=4,
                                     location=P + Vector((0, 0, -0.06)))
    ring = bpy.context.active_object; ring.name = 'mountring'; ring.data.materials.append(M['vein'])
    # conduit: core -> mount (the charge visibly travels into the weapon)
    d = P + Vector((0, 0, -0.04)) - cc
    cd = cyl('vconduit', 0.035, d.length, cc + d / 2, M['vein'], verts=6, axis='Z')
    cd.rotation_euler = d.to_track_quat('Z', 'Y').to_euler()
    sh = cyl('conduitsheath', 0.06, d.length * 0.8, cc + d / 2, M['plate'], verts=6, axis='Z')
    sh.rotation_euler = cd.rotation_euler.copy()
    sh.scale = (1, 0.6, 1)
    # turret side (names start with 'prong' so they turn with the weapon)
    cyl('prongcollar', r, 0.14, P, M['hull'], verts=12, axis='Z')
    block('prongyoke', (0.5, span * 0.75, 0.09), P + Vector((0.2, 0, 0.02)), M['plate'], bevel=0.03)
    block('prongyokevein', (0.42, 0.03, 0.02), P + Vector((0.2, 0, 0.075)), M['vein'], bevel=0)
    for sgn in (-1, 1):
        y = sgn * span * 0.32
        block('prongcheek', (0.3, 0.07, 0.2), P + Vector((0.12, y, 0.02)), M['hull'], taper_top=(0.7, 1), bevel=0.02)


def setup_hierarchy(rig, p):
    mover = bpy.data.objects.new('mover', None)
    bpy.context.collection.objects.link(mover)
    rig.parent = mover
    for o in bpy.data.objects:
        if o.type == 'LIGHT' and o.name.startswith('underglow'):
            o.parent = rig
    turret = None
    if p['pivot']:
        turret = bpy.data.objects.new('turret', None)
        bpy.context.collection.objects.link(turret)
        turret.location = p['pivot']
        turret.parent = rig
        bpy.context.view_layer.update()
        inv = turret.matrix_world.inverted()
        for o in list(bpy.data.objects):
            if o.type == 'MESH' and o.name.startswith('prong'):
                o.parent = turret
                o.matrix_parent_inverse = inv
    gyro = None
    if p.get('gyro'):
        gyro = bpy.data.objects.new('gyro', None)
        bpy.context.collection.objects.link(gyro)
        gyro.location = p['gyro']
        gyro.parent = rig
        bpy.context.view_layer.update()
        inv = gyro.matrix_world.inverted()
        for o in list(bpy.data.objects):
            if o.type == 'MESH' and o.name.startswith('ring'):
                o.parent = gyro
                o.matrix_parent_inverse = inv
    bpy.context.view_layer.update()
    return mover, turret, gyro


def shift_all(off):
    for act in bpy.data.actions:
        for layer in act.layers:
            for strip in layer.strips:
                for cb in strip.channelbags:
                    for fc in cb.fcurves:
                        for kp in fc.keyframe_points:
                            kp.co.x += off
                            kp.handle_left.x += off
                            kp.handle_right.x += off


def animate_drive(mover, turret, gyro, p):
    h, v, pos = drive_path(p)
    dh = {f: h(f + 0.5) - h(f - 0.5) for f in range(1, D + 1)}
    dv = {f: v(f + 0.5) - v(f - 0.5) for f in range(1, D + 1)}
    mdh = max(abs(x) for x in dh.values()) or 1
    mdv = max(abs(x) for x in dv.values()) or 1
    for f in range(1, D + 1):
        bank = -p['bank'] * dh[f] / mdh * min(1.0, v(f) / p['v'] + 0.3)
        pitch = p['pitch'] * (-dv[f]) / mdv
        bob = 0.04 * math.sin(f * 0.35)
        mover.location = pos[f] + Vector((0, 0, bob))
        mover.rotation_euler = (bank, pitch, h(f))
        mover.keyframe_insert('location', frame=f)
        mover.keyframe_insert('rotation_euler', frame=f)
        if turret is not None:
            lead_rel = h(f + p['lead']) - h(f)
            pv = Vector(p['pivot'][:2] + (0,))
            c, s = math.cos(h(f)), math.sin(h(f))
            tw = pos[f] + Vector((c * pv.x - s * pv.y, s * pv.x + c * pv.y, 0))
            aim_rel = math.atan2(TARGET.y - tw.y, TARGET.x - tw.x) - h(f)
            w = smooth(D - 24, D - 10, f)
            rel = max(-0.65, min(0.65, (1 - w) * lead_rel * 1.6 + w * aim_rel))
            turret.rotation_euler = (0, 0, rel)
            turret.keyframe_insert('rotation_euler', frame=f)
        if gyro is not None:
            gyro.rotation_euler = (bank * 2.6, pitch * 2.5, 0)
            gyro.keyframe_insert('rotation_euler', frame=f)
    # parked: settle wobble after the stop (mass), then still
    for f, k in ((D + 3, 1), (D + 7, -0.5), (D + 11, 0)):
        mover.location = (0, 0, 0)
        mover.rotation_euler = (0, -p['pitch'] * 0.5 * k, 0)
        mover.keyframe_insert('location', frame=f)
        mover.keyframe_insert('rotation_euler', frame=f)
    if turret is not None:
        turret.rotation_euler = (0, 0, 0)
        turret.keyframe_insert('rotation_euler', frame=D + 2)
    if gyro is not None:
        gyro.rotation_euler = (0, 0, 0)
        gyro.keyframe_insert('rotation_euler', frame=D + 6)
    return pos


def cameras(pos):
    sc = bpy.context.scene
    for o in [o for o in bpy.data.objects if o.type == 'CAMERA']:
        bpy.data.objects.remove(o)
    spire = UNIT == 'spire'
    fire_loc0 = Vector((1.7, -7.6, 3.6)) if spire else Vector((1.7, -6.9, 3.3))
    fire_loc1 = Vector((1.8, -7.1, 3.4)) if spire else Vector((1.8, -6.4, 3.1))
    fire_look = Vector((2.1, 0, 1.05 if spire else 0.75))
    follow_off = Vector((0.6, -8.4, 4.4))
    # 3/4 chase camera: follows the unit in, then settles on the fight framing
    c = bpy.data.cameras.new('cam34'); c.lens = 30
    co = bpy.data.objects.new('cam34', c); bpy.context.collection.objects.link(co)
    for f in range(1, END2 + 1, 2):
        if f <= D:
            w = smooth(D - 30, D + 2, f)
            look = (pos[f] + Vector((1.2, 0, 0.7))).lerp(fire_look, w)
            loc = look + follow_off.lerp(fire_loc0 - fire_look, w)
        else:
            u = (f - D) / (END2 - D)
            w = smooth(D - 30, D + 2, f)
            look = (Vector((1.2, 0, 0.7))).lerp(fire_look, w)
            loc = look + follow_off.lerp(fire_loc0 - fire_look, w) + (fire_loc1 - fire_loc0) * u
        co.location = loc
        co.rotation_euler = (look - loc).to_track_quat('-Z', 'Y').to_euler()
        co.keyframe_insert('location', frame=f)
        co.keyframe_insert('rotation_euler', frame=f)
    # gameplay camera: fixed, ~58 degree pitch, 48 degree vertical FOV, framing the whole drive and the target
    xs = [p_.x for p_ in pos.values()] + [TARGET.x + 1.4]
    ys = [p_.y for p_ in pos.values()] + [TARGET.y]
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    span = max(max(xs) - min(xs), (max(ys) - min(ys)) * 1.8) + 5.0
    dist = span / 2 / 0.79 + 1.0
    pitch = math.radians(58)
    ct = bpy.data.cameras.new('camtop'); ct.sensor_fit = 'VERTICAL'; ct.angle = math.radians(48)
    to = bpy.data.objects.new('camtop', ct); bpy.context.collection.objects.link(to)
    look = Vector((cx, cy, 0))
    to.location = look + Vector((0, -math.cos(pitch) * dist, math.sin(pitch) * dist))
    to.rotation_euler = (look - to.location).to_track_quat('-Z', 'Y').to_euler()
    ch = bpy.data.cameras.new('camhero'); ch.lens = 40
    ho = bpy.data.objects.new('camhero', ch); bpy.context.collection.objects.link(ho)
    hl = Vector((0.2, 0, 1.25 if spire else 1.0))
    ho.location = hl + Vector((2.6, -3.3, 1.5 if not spire else 1.2)) * (1.7 if spire else 1.4)
    ho.rotation_euler = (hl - ho.location).to_track_quat('-Z', 'Y').to_euler()
    return {'34': co, 'top': to, 'hero': ho}


def run():
    global RIG
    reset()
    build, anim = BUILD[UNIT]
    rng = random.Random({'wraith': 3, 'manta': 5, 'spire': 9, 'talon': 13}[UNIT])
    M = mats_v3()
    build(M, rng)
    refine(UNIT, M)
    add_mounts(M, UNIT)
    if os.environ.get('VARIANT') == 't':
        exec(open(os.path.join(HERE5, 'terror.py')).read(), globals())
        terrify(M, UNIT, rng)
    to_mesh_all()
    tris = tri_count()
    os.makedirs(OUTROOT, exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=os.path.join(OUTROOT, f'xylos_{UNIT}.glb'), export_format='GLB')
    print('TRIS', UNIT, tris, flush=True)
    rig = make_rig()
    RIG = rig
    p = DRIVE[UNIT]
    jets(M)
    mover, turret, gyro = setup_hierarchy(rig, p)
    target_dummy(random.Random(1))
    scene_setup()
    anim(M, rig, rng)
    react_target()
    for o in [o for o in bpy.data.objects if o.type == 'CAMERA']:
        bpy.data.objects.remove(o)
    shift_all(OFF)
    pos = animate_drive(mover, turret, gyro, p)
    cams = cameras(pos)
    sc = bpy.context.scene
    sc.frame_start, sc.frame_end = 1, END2
    want = os.environ.get('CAMS', '34,top').split(',')
    for cname in want:
        sc.camera = cams[cname]
        out = os.path.join(OUTROOT, UNIT if cname == '34' else f'{UNIT}_{cname}')
        os.makedirs(out, exist_ok=True)
        sc.cycles.samples = 6 if PREVIEW else (16 if cname == '34' else 12)
        frames = ([int(x) for x in os.environ['FRAMES'].split(',')] if os.environ.get('FRAMES') else range(1, END2 + 1, 8)) if PREVIEW else range(1, END2 + 1)
        for f in frames:
            sc.frame_set(f)
            sc.render.filepath = os.path.join(out, f'{f:04d}.png')
            bpy.ops.render.render(write_still=True)
    print('RENDERED', UNIT, flush=True)


run()
