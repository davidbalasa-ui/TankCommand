"""Scene 'gx' (Fun cut v2, David 2026-12-04: "all of it lacks intent"). Our tank's fight, in three beats,
each with a cause and its result (global 0:41-0:45.6 of the ground battle, slowed onto 12.5 s):

 X1  beside our tank as the Xylos column rolls out from the pads toward the gold line: gold bolts come in,
     a neighbour is hit. We know whose side we are on and where they are going.
 X2  an Arcadian Dragonfly dives on the column beside ours: chase cam behind it, quick blaster bursts from
     its nose, and each burst kills the Xylos tank it lands on, one after another, coming our way.
 X3  over our tank's shoulder: its turret swings round to the Dragonfly as it pulls up past, fires, and
     the Dragonfly bursts and falls burning into the valley. Payoff.
"""
import math

import bpy
from mathutils import Vector, Quaternion

import ground as GR
import space as SP
import v3_wrap as W
from squid import bake, ramp

fr = SP.fr
GOLD = GR.GOLD
XYL = (0.78, 0.22, 1.0)
X1, X2, X3, END = 41.0, 42.9, 44.0, 45.3
LANE = GR.HERO_Y - 14.3            # the column beside ours: the Dragonfly strafes down it
F_HIT = fr(44.5)                  # our tank's shot reaches the Dragonfly


def df_path(G, f):
    """Dragonfly world position (before the hit): dives in from the east down the lane, pulls up past us."""
    t = (f - fr(42.6)) / 24.0
    x = 60.0 - 105.0 * t
    climb = max(0.0, t - 1.25)
    y = LANE + 3.0 * math.sin(t * 2.0) - 22.0 * climb * climb
    z = G.zat(x, y) + 34.0 - 22.0 * min(1.0, t / 0.6) + 26.0 * climb * climb + 1.2 * math.sin(f * 0.4)
    return Vector((x, y, z))


def dragonfly_run(G):
    t = GR.load_unit('alien/dragonfly')
    df = GR.instance(t, 'HeroDragonfly')
    df.scale = (0.85,) * 3
    f0, f_end = fr(42.6), fr(END) + 2
    frames = list(range(f0, f_end + 1))
    locs, quats = [], []
    p_hit = df_path(G, F_HIT)
    v_hit = df_path(G, F_HIT) - df_path(G, F_HIT - 1)
    for f in frames:
        if f <= F_HIT:
            p = df_path(G, f)
            v = df_path(G, f + 1) - p
            yaw = math.atan2(v.y, v.x)
            pitch = math.atan2(v.z, Vector((v.x, v.y, 0)).length)
            roll = 0.25 * math.sin((f - f0) * 0.08) - 0.5 * ramp(f, fr(44.0), fr(44.4))
        else:                       # dead: tumbles down along its last heading
            u = (f - F_HIT) / 24.0
            p = p_hit + v_hit * (f - F_HIT) * 0.7 + Vector((0, 0, -9.8 * 6 * u * u))
            p.z = max(p.z, G.zat(p.x, p.y) + 0.5)
            yaw = math.atan2(v_hit.y, v_hit.x) + 2.5 * u
            pitch = -0.9 * min(1.0, u * 2)
            roll = 6.0 * u
        locs.append(p)
        quats.append(Quaternion((0, 0, 1), yaw) @ Quaternion((0, 1, 0), -pitch) @ Quaternion((1, 0, 0), roll))
    bake(df, frames, locs, quats)
    SP.show(df, f0, f_end)
    # strafing: bursts of four, each burst kills the Xylos tank it lands on
    sc = bpy.context.scene
    used = set()
    f = f0 + 12
    burst = 0
    kills = []
    while f < fr(43.9):
        p = df_path(G, f)
        nose = p + Vector((-4.0, 0, -0.8))
        sc.frame_set(f + 3)
        best = None
        for i, o in enumerate(G.units[-1]):
            if i in used or o.hide_render:
                continue
            q = o.matrix_world.translation
            dx = p.x - q.x
            if 16 < dx < 60 and abs(q.y - LANE) < 6:
                if best is None or dx < best[0]:
                    best = (dx, i, q.copy())
        tgt = best[2] + Vector((0, 0, 1.5)) if best else Vector((p.x - 35, LANE, G.zat(p.x - 35, LANE) + 0.5))
        for j in range(4):
            G.shot(nose, tgt + Vector((0, (j - 1.5) * 0.6, 0)), f + 2 * j, f + 2 * j + 3, GOLD, width=0.32)
        if best:
            used.add(best[1])
            kills.append((best[1], f + 9, tgt))
        burst += 1
        f += 13
    for i, fh, p in kills:
        o = G.units[-1][i]
        SP.violet_boom(p, fh, 5.5, life=1.2, light=1.5e5)
        SP.shards(p, fh, 16, XYL, 0.8, 28, seed=4100 + i, life=1.1, strength=5.0)
        for ob in [o] + list(o.children):
            ob.hide_render = True
            ob.keyframe_insert('hide_render', frame=fh + 1)
    # our tank answers: its turret swings round onto the Dragonfly, two shots, the second kills it
    h = G.hero_obj
    piv = next((o for o in h.children_recursive if o.name.startswith('TurretPivot')), None)
    if piv is not None:
        piv.rotation_mode = 'XYZ'
        r0 = piv.rotation_euler.copy()
        for fk in range(fr(43.7), F_HIT + 30, 2):
            sc.frame_set(fk)
            dpos = df_path(G, min(fk, F_HIT)) - piv.matrix_world.translation
            want = math.atan2(dpos.y, dpos.x)          # hero hull faces +x
            k = ramp(fk, fr(43.7), fr(44.2)) * (1 - ramp(fk, F_HIT + 14, F_HIT + 30))
            piv.rotation_euler = (r0.x, r0.y, r0.z + want * k)
            piv.keyframe_insert('rotation_euler', frame=fk)
    for fs, last in ((F_HIT - 9, False), (F_HIT - 2, True)):
        sc.frame_set(fs)
        base = (piv or h).matrix_world.translation + Vector((0, 0, 1.2))
        tgt = df_path(G, F_HIT if last else fs + 2) + (Vector() if last else Vector((3, 4, 2)))
        d = (tgt - base).normalized()
        G.shot(base + d * 6, tgt, fs, fs + 2, XYL, width=0.6)
        SP.boom(base + d * 6, fs, 0.9, hot=(1.0, 0.5, 1.0), cool=(0.3, 0.05, 0.4), life=0.15, light=8e4)
    SP.violet_boom(p_hit, F_HIT, 11.0, life=1.0, light=4e5)
    SP.gold_boom(p_hit, F_HIT + 1, 8.0, life=1.4)
    SP.shards(p_hit, F_HIT, 30, GOLD, 0.7, 30, seed=4199, life=1.4, strength=5.0)
    return df


def build(draft=True):
    G = GR.Ground(draft=draft)
    dragonfly_run(G)
    w = W.Wrapped(X1, END, 11.0)
    H = G.hero_path
    k1 = []
    for f in range(fr(X1), fr(X2), 2):
        h = H(f)
        c = ramp(f, fr(X1), fr(X2))
        pos = h + Vector((26 - 6 * c, 13 - 3 * c, 4.0))      # ahead of it: our tank rolls at us, the army behind
        tgt = h + Vector((-6, 2, 2.5))
        k1.append((f, pos, tgt, 24))
    k1.append((fr(X2) - 1,) + k1[-1][1:])
    w.shot('X1', X1, X2, k1)
    k2 = []
    for f in range(fr(X2), fr(X3), 2):
        p = df_path(G, f)
        k2.append((f, p + Vector((24, 9, 7.0)), p + Vector((-40, -1, -13)), 26))
    k2.append((fr(X3) - 1,) + k2[-1][1:])
    w.shot('X2', X2, X3, k2)
    k3 = []
    for f in range(fr(X3), fr(END), 2):
        h = H(f)
        p = df_path(G, min(f, F_HIT))
        pos = h + Vector((15, 11, 6.0))                         # over its shoulder, looking where it shoots
        look = (p - h).normalized()
        tgt = h + look * 45 if f <= F_HIT else (h + look * 45).lerp(p.lerp(h, 0.3), ramp(f, F_HIT, F_HIT + 10))
        k3.append((f, pos, tgt, 24))
    k3.append((fr(END) - 1,) + k3[-1][1:])
    w.shot('X3', X3, END, k3, shake=[(F_HIT, 1.0, 10)])
    return w
