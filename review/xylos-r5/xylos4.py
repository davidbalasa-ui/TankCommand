"""Xylos round 5: firing with PURPOSE. Each unit visibly builds energy inside itself before it fires.

  Wraith  (raider)    heartbeat: one pulse runs down the flank to the prong that fires; alternating sides.
  Manta   (gunship)   ripples: rings of light spread from the core over the wings; when they reach the
                      emitters the beam lights, and the ripples keep feeding it until they stop.
  Spire   (artillery) climb: pulses rise up the crystal and stack into the crown orb, ring spins up; the
                      orb lofts straight up out of the top, a marker appears on the target, the orb drops on it.
  Talon   (heavy)     compression: energy is drawn inward from the pods into the core, faster and faster;
                      the hull braces; one release wave races out to the prongs and the lance fires.

Run: bpyenv/bin/python xylos4.py <unit> <out_dir> [preview]
"""
import math
import os
import random
import sys

import bpy
from mathutils import Vector

HERE4 = os.path.dirname(os.path.abspath(__file__))
_src3 = open(os.path.join(HERE4, 'xylos3.py')).read().rsplit('\nrun()', 1)[0]
__file__ = os.path.join(HERE4, 'xylos3.py')
exec(_src3)

TARGET = Vector((5.2, 0.0, 0.0))
_scene_setup3 = scene_setup


def scene_setup():
    """Closer camera: the energy build-up inside the unit is the point, so the unit fills more of the frame."""
    _scene_setup3()
    co = bpy.context.scene.camera
    co.animation_data_clear()
    co.data.lens = 30
    co.location = (1.7, -6.9, 3.3)
    d = Vector((2.1, 0, 0.75)) - co.location
    co.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    co.keyframe_insert('location', frame=1)
    co.location = (1.8, -6.4, 3.1)
    co.keyframe_insert('location', frame=END)


# ---------------------------------------------------------------- pulse veins
def pulse_vein(name, mode, centre=(0.0, 0.0), width=0.18, base=0.4, color=(0.42, 0.02, 1.0)):
    """Vein glow = gain * (base + amp * gaussian(coord - flow)).
    mode 'x': coord = world X; 'z': world Z; 'r': distance from centre in XY.
    Keyable values: flow (pulse position), amp (pulse strength), gain (overall)."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    N, L = nt.nodes, nt.links
    bsdf = N['Principled BSDF']
    bsdf.inputs['Base Color'].default_value = (0.3, 0.02, 0.7, 1)
    bsdf.inputs['Roughness'].default_value = 0.3
    bsdf.inputs['Emission Color'].default_value = (*color, 1)
    geo = N.new('ShaderNodeNewGeometry')
    sep = N.new('ShaderNodeSeparateXYZ')
    L.new(geo.outputs['Position'], sep.inputs[0])
    if mode == 'x':
        coord = sep.outputs['X']
    elif mode == 'z':
        coord = sep.outputs['Z']
    else:
        cx = N.new('ShaderNodeMath'); cx.operation = 'SUBTRACT'; cx.inputs[1].default_value = centre[0]
        cy = N.new('ShaderNodeMath'); cy.operation = 'SUBTRACT'; cy.inputs[1].default_value = centre[1]
        L.new(sep.outputs['X'], cx.inputs[0]); L.new(sep.outputs['Y'], cy.inputs[0])
        comb = N.new('ShaderNodeCombineXYZ')
        L.new(cx.outputs[0], comb.inputs[0]); L.new(cy.outputs[0], comb.inputs[1])
        ln = N.new('ShaderNodeVectorMath'); ln.operation = 'LENGTH'
        L.new(comb.outputs[0], ln.inputs[0])
        coord = ln.outputs['Value']
    vals = {}
    for k, v in (('flow', -9.0), ('amp', 0.0), ('gain', 1.0)):
        n = N.new('ShaderNodeValue'); n.name = k; n.outputs[0].default_value = v; vals[k] = n
    d = N.new('ShaderNodeMath'); d.operation = 'SUBTRACT'
    L.new(coord, d.inputs[0]); L.new(vals['flow'].outputs[0], d.inputs[1])
    sq = N.new('ShaderNodeMath'); sq.operation = 'MULTIPLY'
    L.new(d.outputs[0], sq.inputs[0]); L.new(d.outputs[0], sq.inputs[1])
    sc = N.new('ShaderNodeMath'); sc.operation = 'MULTIPLY'; sc.inputs[1].default_value = -1.0 / (width * width)
    L.new(sq.outputs[0], sc.inputs[0])
    ex = N.new('ShaderNodeMath'); ex.operation = 'EXPONENT'
    L.new(sc.outputs[0], ex.inputs[0])
    am = N.new('ShaderNodeMath'); am.operation = 'MULTIPLY_ADD'; am.inputs[2].default_value = base
    L.new(ex.outputs[0], am.inputs[0]); L.new(vals['amp'].outputs[0], am.inputs[1])
    g = N.new('ShaderNodeMath'); g.operation = 'MULTIPLY'
    L.new(am.outputs[0], g.inputs[0]); L.new(vals['gain'].outputs[0], g.inputs[1])
    L.new(g.outputs[0], bsdf.inputs['Emission Strength'])
    # the pulse itself burns hot (pink-white), so the travelling energy reads against the steady purple
    mix = N.new('ShaderNodeMix'); mix.data_type = 'RGBA'
    gate = N.new('ShaderNodeMath'); gate.operation = 'MULTIPLY'; gate.use_clamp = True
    L.new(ex.outputs[0], gate.inputs[0]); gate.inputs[1].default_value = 1.4
    L.new(gate.outputs[0], mix.inputs['Factor'])
    mix.inputs['A'].default_value = (*color, 1)
    mix.inputs['B'].default_value = (1.0, 0.62, 1.0, 1)
    L.new(mix.outputs['Result'], bsdf.inputs['Emission Color'])
    return m


def linear_keys(fn):
    pref = bpy.context.preferences.edit
    old = pref.keyframe_new_interpolation_type
    pref.keyframe_new_interpolation_type = 'LINEAR'
    try:
        fn()
    finally:
        pref.keyframe_new_interpolation_type = old


def pulses(m, trips, c0, c1, amp=5.0, hold=None):
    """trips: list of (start_frame, travel_frames). Each trip moves one pulse from c0 to c1.
    Between trips the pulse is parked past c1 (invisible), then jumps back to c0 in one frame."""
    park_end = c1 + (0.9 if c1 > c0 else -0.9)
    park_start = c0 - (0.9 if c1 > c0 else -0.9)
    def go():
        key_val(m, 'flow', 1, park_end)
        key_val(m, 'amp', 1, amp)
        prev_end = 1
        trips_ = sorted(trips)
        for i, (s, n) in enumerate(trips_):
            if s - 1 > prev_end:
                key_val(m, 'flow', s - 1, park_end)
            nxt = trips_[i + 1][0] if i + 1 < len(trips_) else 10 ** 6
            e = min(s + n, nxt - 1)
            # if the next pulse starts before this one finishes, end it early at the matching position
            ce = park_start + (park_end - park_start) * (e - s) / n
            key_val(m, 'flow', s, park_start)
            key_val(m, 'flow', e, ce)
            prev_end = e
    linear_keys(go)


def split_by_side(objs_filter, mats_lr):
    """Give vein objects on +Y the first material and on -Y the second (for alternating flanks)."""
    bpy.context.view_layer.update()
    for ob in bpy.data.objects:
        if ob.type != 'MESH' or not objs_filter(ob):
            continue
        ys = [(ob.matrix_world @ v.co).y for v in ob.data.vertices]
        if not ys:
            continue
        side = 0 if sum(ys) / len(ys) >= 0 else 1
        ob.data.materials.clear()
        ob.data.materials.append(mats_lr[side])


def is_vein(ob):
    return any(mat_.name.startswith('vein') for mat_ in ob.data.materials if mat_)


def core_pulse(M, beats, peak=14, rest=4):
    """The core throbs on each beat: a quick swell then settle (energy being pushed out of it)."""
    cm = M['core']
    key_emit(cm, 1, rest)
    for f in beats:
        key_emit(cm, f - 1, rest); key_emit(cm, f, peak); key_emit(cm, f + 4, rest)


def prong_flash(mat_, frames, peak=8.0, rest=0.9):
    key_emit(mat_, 1, rest)
    for f in frames:
        key_emit(mat_, f - 2, rest); key_emit(mat_, f, peak); key_emit(mat_, f + 3, rest)


# ---------------------------------------------------------------- per-unit animation, with purpose
def anim_wraith(M, rig, rng):
    """Heartbeat: core beats, a pulse runs down ONE flank (rear to front), that prong flares, that prong fires."""
    vl = pulse_vein('veinL', 'x', width=0.32, base=0.35)
    vr = pulse_vein('veinR', 'x', width=0.32, base=0.35)
    split_by_side(is_vein, (vl, vr))
    pl = mat('prongL', (0.25, 0.1, 0.45), 0.4, 0.35, (0.5, 0.08, 1.0), 0.9)
    pr = mat('prongR', (0.25, 0.1, 0.45), 0.4, 0.35, (0.5, 0.08, 1.0), 0.9)
    split_by_side(lambda o: any(m_.name.startswith('prong') for m_ in o.data.materials if m_) and not o.name.startswith('prongtip'),
                  (pl, pr))
    tp = tips()  # sorted by y: [right(-y), left(+y)]
    travel = 6
    shots = [28, 37, 45, 52, 58, 64]  # cadence quickens: a raider winding up into a burst
    hover(rig, recoil=[(f, 0.18) for f in shots], yaw={f: (0.07 if i % 2 else -0.07) for i, f in enumerate(shots)})
    left_trips, right_trips, lf, rf = [], [], [], []
    for i, f in enumerate(shots):
        (left_trips if i % 2 else right_trips).append((f - travel, travel))
        (lf if i % 2 else rf).append(f)
    # an idle heartbeat before the burst, both flanks together, so the rhythm is set up
    idle = [(4, 8), (16, 8)]
    pulses(vl, idle + left_trips, -1.3, 1.6, amp=10.0)
    pulses(vr, idle + right_trips, -1.3, 1.6, amp=10.0)
    for m_ in (vl, vr):
        key_val(m_, 'gain', 1, 1.0); key_val(m_, 'gain', 70, 1.0); key_val(m_, 'gain', 84, 0.7)
    core_pulse(M, [4, 16] + [f - travel for f in shots], peak=12)
    prong_flash(pl, lf); prong_flash(pr, rf)
    for i, f in enumerate(shots):
        t = tp[1] if i % 2 else tp[0]
        bpy.context.scene.frame_set(f)
        a = world_pos(t)
        muzzle(a, f, 0.2)
        hit = TARGET + Vector((rng.uniform(-0.2, 0.5), rng.uniform(-0.35, 0.35), 0.4))
        fa = bolt(a, hit, f, travel=4)
        impact(hit, fa, 0.5, ring=False, debris=6, rng=rng)


def anim_manta(M, rig, rng):
    """Ripples: rings spread from the core over the wings, faster and faster; the beam lights when they
    reach the emitters and stays lit only while ripples keep arriving."""
    vm = pulse_vein('veinR', 'r', centre=(0.1, 0.0), width=0.26, base=0.3)
    for ob in bpy.data.objects:
        if ob.type == 'MESH' and is_vein(ob):
            ob.data.materials.clear(); ob.data.materials.append(vm)
    # ripple starts: slow, then quicker (charge), then steady fast (sustain while firing)
    charge = [(6, 12), (20, 10), (30, 8), (37, 6)]
    sustain = [(43, 5), (48, 5), (53, 5), (58, 5), (63, 5)]
    pulses(vm, charge + sustain, 0.0, 1.7, amp=10.0)
    core_pulse(M, [s for s, _ in charge + sustain], peak=12)
    f0, f1 = 43, 70  # beam lights as the 4th ripple reaches the emitters; dies 2 frames after the last one arrives
    pm = M['prong']
    prong_flash(pm, [s + n for s, n in charge + sustain], peak=6)
    hover(rig, amp=0.08, period=60, recoil=[(f0, 0.14)])
    tp = tips()
    bpy.context.scene.frame_set(f0)
    def aim(f):
        u = (f - f0) / (f1 - f0)
        u = u * u * (3 - 2 * u)
        return TARGET + Vector((0.2, -0.9 + 1.8 * u, 0.15))
    for i, t in enumerate(tp):
        a = world_pos(t)
        muzzle(a, f0, 0.26)
        for nm, w, col, st in ((f'beam{i}', 0.085, (0.7, 0.25, 1.0), 22), (f'beamc{i}', 0.028, (1.0, 0.85, 1.0), 42)):
            fm = fx_mat(nm, col, st)
            ob = cyl(nm, 1.0, 1.0, a, fm, verts=8, axis='X')
            for f in range(f0, f1 + 1):
                b = aim(f)
                d = b - a
                ob.rotation_euler = (0, math.pi / 2 + math.atan2(-d.z, Vector((d.x, d.y)).length), math.atan2(d.y, d.x))
                grow = min(1.0, (f - f0 + 1) / 3)
                # each arriving ripple visibly thickens the beam: it is being fed
                feed = max(math.exp(-((f - (s + n)) ** 2) / 3.0) for s, n in sustain + [charge[-1]])
                width = w * (0.8 + 0.6 * feed) * (0.25 if f >= f1 - 1 else 1.0)
                tip = a + d * grow
                ob.location = (a + tip) / 2
                ob.scale = (width, width, d.length * grow)
                for path in ('location', 'rotation_euler', 'scale'):
                    ob.keyframe_insert(path, frame=f)
            vis(ob, [(f0, f1)])
    for f in range(45, f1, 6):
        impact(aim(f) - Vector((0, 0, 0.1)), f, 0.5, ring=False, debris=4, rng=rng)


def anim_spire(M, rig, rng):
    """Climb: pulses rise up the crystal and stack into the crown orb (it grows a step per pulse); the
    gyro ring spins up with each one. The orb lofts straight up out of the top, a marker lights on the
    target, and the orb drops onto it."""
    vm = pulse_vein('veinZ', 'z', width=0.3, base=0.3)
    for ob in bpy.data.objects:
        if ob.type == 'MESH' and is_vein(ob):
            ob.data.materials.clear(); ob.data.materials.append(vm)
    climbs = [(6, 10), (18, 9), (28, 8), (36, 6), (42, 5)]
    pulses(vm, climbs, 0.7, 2.9, amp=11.0)
    arrivals = [s + n for s, n in climbs]
    launch = 48
    hover(rig, amp=0.1, period=56, recoil=[(launch, 0.02)], dip=0.25)
    ringo = [ob for ob in bpy.data.objects if ob.name.startswith('ring') and not ob.name.startswith('ring2')][0]
    spin, rate = 0.0, 0.04
    for f in range(1, END + 1):
        if f in arrivals:
            rate += 0.09  # each delivered pulse spins the gyro faster
        if f > launch:
            rate = max(0.04, rate * 0.93)
        spin += rate
        ringo.rotation_euler.z = spin
        ringo.keyframe_insert('rotation_euler', index=2, frame=f)
    key_scale(ringo, launch - 1, 1.0); key_scale(ringo, launch + 1, 1.2); key_scale(ringo, launch + 8, 1.0)
    # the crown orb grows one step per arriving pulse (stacking a charge)
    co = core_obj()
    size = 1.0
    key_scale(co, 1, 1.0)
    for f in arrivals:
        key_scale(co, f - 1, size)
        size += 0.28
        key_scale(co, f + 1, size)
    key_scale(co, launch, size); key_scale(co, launch + 1, 0.4); key_scale(co, launch + 14, 1.0)
    core_pulse(M, arrivals, peak=16)
    bpy.context.scene.frame_set(launch)
    crown = world_pos(co)
    land = TARGET + Vector((0.4, 0, 0.0))
    # the projectile: straight up out of the crown, off the top of the frame, then down onto the target
    om = fx_mat('orb', (0.8, 0.35, 1.0), 26)
    orb = sphere('orb', 0.3, crown, om, sub=2)
    oc = sphere('orbc', 0.16, crown, fx_mat('orbc', (1.0, 0.9, 1.0), 50), sub=2)
    up_end, down_start, hit_f = launch + 7, launch + 15, launch + 22
    path = []
    for f in range(launch, hit_f + 1):
        if f <= up_end:
            u = (f - launch) / (up_end - launch)
            p = crown + Vector((0.15 * u, 0, 5.5 * (1 - (1 - u) ** 2)))  # fast, decelerating climb
        elif f < down_start:
            u = (f - up_end) / (down_start - up_end)
            p = Vector((crown.x + 0.15 + (land.x - crown.x) * u, 0, crown.z + 5.5 + 1.0 * math.sin(math.pi * u)))  # off screen
        else:
            u = (f - down_start) / (hit_f - down_start)
            p = Vector((land.x, land.y, land.z + 7.0 * (1 - u * u) + 0.3 * (1 - u)))  # accelerating drop
        key_loc(orb, f, p); key_loc(oc, f, p)
        path.append((f, p))
    vis(orb, [(launch, hit_f)]); vis(oc, [(launch, hit_f)])
    # stretch along travel so the motion reads (tall when climbing/falling)
    for o in (orb, oc):
        key_scale(o, launch, (1, 1, 1.0)); key_scale(o, launch + 2, (0.8, 0.8, 1.9)); key_scale(o, up_end, (0.9, 0.9, 1.4))
        key_scale(o, down_start, (0.8, 0.8, 2.0)); key_scale(o, hit_f, (0.8, 0.8, 2.2))
    # comet tail behind it
    for k in range(len(path) - 1):
        (fa, pa), (fb, pb) = path[k], path[k + 1]
        for h in (0.0, 0.5):
            p = pa.lerp(pb, h)
            tm = fx_mat('trail', (0.6, 0.15, 1.0), 0)
            s_ = sphere('trail', 0.2, p, tm, sub=1)
            key_emit(tm, fa, 10); key_emit(tm, fa + 6, 0)
            key_scale(s_, fa, 1.0); key_scale(s_, fa + 6, 0.15)
            vis(s_, [(fa, fa + 6)])
    # target marker: lights the moment the orb is fired, tightens as it falls (purpose: incoming artillery)
    mm = fx_mat('marker', (0.75, 0.25, 1.0), 0)
    bpy.ops.mesh.primitive_torus_add(major_radius=1.0, minor_radius=0.035, major_segments=28, minor_segments=4,
                                     location=(land.x, land.y, 0.04))
    mk = bpy.context.active_object
    mk.data.materials.append(mm)
    key_scale(mk, launch + 1, (1.15, 1.15, 1)); key_scale(mk, hit_f, (0.55, 0.55, 1))
    for f in range(launch + 1, hit_f + 1, 2):
        key_emit(mm, f, 5 if (f // 2) % 2 else 2.5)
    vis(mk, [(launch + 1, hit_f)])
    muzzle(crown, launch, 0.35)
    impact(land, hit_f, 1.15, ring=True, debris=14, rng=rng)
    pm = fx_mat('plume', (0.7, 0.25, 1.0), 0)
    pl = cyl('plume', 0.35, 1.0, land, pm, verts=10, axis='Z', r2=0.05)
    key_emit(pm, hit_f, 18); key_emit(pm, hit_f + 10, 0)
    key_scale(pl, hit_f, (1, 1, 0.2)); key_scale(pl, hit_f + 3, (1, 1, 2.4)); key_scale(pl, hit_f + 10, (0.4, 0.4, 3.0))
    key_loc(pl, hit_f, land + Vector((0, 0, 0.1))); key_loc(pl, hit_f + 3, land + Vector((0, 0, 1.2))); key_loc(pl, hit_f + 10, land + Vector((0, 0, 1.6)))
    vis(pl, [(hit_f, hit_f + 10)])


def anim_talon(M, rig, rng):
    """Compression: energy is pulled IN from the pods to the core, faster and faster while the hull braces;
    then one release wave races OUT to the prongs and the merged lance fires."""
    centre = (-0.2, 0.0)
    vin = pulse_vein('veinT', 'r', centre=centre, width=0.3, base=0.3)
    for ob in bpy.data.objects:
        if ob.type == 'MESH' and is_vein(ob):
            ob.data.materials.clear(); ob.data.materials.append(vin)
    inward = [(6, 10), (17, 9), (27, 8), (35, 6), (41, 5), (46, 4), (50, 3)]
    fire = 57
    release = (fire - 4, 4)
    pulses(vin, inward, 2.0, 0.0, amp=9.0)
    # the release: a separate outward wave on the same veins, much stronger
    def rel():
        key_val(vin, 'flow', release[0] - 1, -0.9)
        key_val(vin, 'flow', release[0], 0.0)
        key_val(vin, 'flow', release[0] + release[1], 2.4)
        key_val(vin, 'flow', release[0] + release[1] + 4, 3.2)
        key_val(vin, 'amp', release[0] - 1, 9.0)
        key_val(vin, 'amp', release[0], 16.0)
        key_val(vin, 'amp', fire + 6, 9.0)
    linear_keys(rel)
    key_val(vin, 'gain', 1, 1.0); key_val(vin, 'gain', fire + 8, 1.0); key_val(vin, 'gain', 90, 0.65)
    hover(rig, amp=0.05, period=64, recoil=[(fire, 0.45)], brace=(20, fire - 3, 0.16))
    co = core_obj()
    # core swells a step with every pulse it absorbs, then empties on release
    size = 1.0
    key_scale(co, 1, 1.0)
    for s, n in inward:
        key_scale(co, s + n - 1, size)
        size += 0.1
        key_scale(co, s + n + 1, size)
    key_scale(co, release[0], size); key_scale(co, release[0] + 2, 0.6); key_scale(co, fire + 14, 1.0)
    core_pulse(M, [s + n for s, n in inward], peak=10 + 0)
    key_emit(M['core'], release[0], 30); key_emit(M['core'], fire + 4, 5)
    prong_flash(M['prong'], [fire], peak=12)
    # streaks drawn into the core along with the inward pulses (energy gathered from around it)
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
            vis(st, [(s, s + n)])
    tp = tips()
    bpy.context.scene.frame_set(fire)
    ends = [world_pos(t) for t in tp]
    merge = (ends[0] + ends[1]) / 2 + Vector((1.1, 0, 0))
    hit = TARGET + Vector((0, 0, 0.45))
    for i, a in enumerate(ends):
        muzzle(a, fire, 0.28)
        beam(a, merge, fire, fire + 7, width=0.07, name=f'feed{i}')
    beam(merge, hit, fire + 1, fire + 9, width=0.24, name='lance')
    fmm = fx_mat('merge', (0.9, 0.6, 1.0), 0)
    mo = sphere('merge', 0.22, merge, fmm, sub=2)
    key_emit(fmm, fire, 0); key_emit(fmm, fire + 1, 30); key_emit(fmm, fire + 9, 0)
    vis(mo, [(fire + 1, fire + 9)])
    impact(TARGET + Vector((0, 0, 0.1)), fire + 2, 1.3, ring=True, debris=16, rng=rng)
    shk = fx_mat('shock', (0.6, 0.2, 1.0), 0)
    bpy.ops.mesh.primitive_torus_add(major_radius=1.0, minor_radius=0.035, major_segments=24, minor_segments=4, location=(0, 0, 0.05))
    r = bpy.context.active_object
    r.data.materials.append(shk)
    key_emit(shk, fire, 10); key_emit(shk, fire + 10, 0)
    key_scale(r, fire, (0.9, 0.9, 1)); key_scale(r, fire + 10, (1.5, 1.5, 1))
    vis(r, [(fire, fire + 10)])


BUILD = {'wraith': (build_wraith2, anim_wraith), 'manta': (build_manta, anim_manta),
         'spire': (build_spire, anim_spire), 'talon': (build_talon, anim_talon)}

run()
