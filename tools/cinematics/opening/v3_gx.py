"""Scene 'gx' (Fun edition, David 2026-12-04: "add more scenes to the ground"). Three new shots inside the
v2 ground battle (global 0:41-0:47), played slowed on its own 14 s clock:

 X1  low among the Xylos: the veined column rolls toward the camera, purple running lights in long lines,
     gold fire already streaking in from the east.
 X2  chase cam on an Arcadian Dragonfly diving along the Xylos line: quick blaster bursts from its nose
     ("pew pew pew"), one Xylos tank after another blows apart under it.
 X3  low behind the Arcadian line as it lets go a volley: gold bolts lance west and the Xylos front erupts.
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
X1, X2, X3, END = 41.0, 43.2, 45.3, 47.0


def dragonfly_run(G):
    """A hero Dragonfly dives west along the Xylos ranks, firing bursts from its nose; units it hits die."""
    t = GR.load_unit('alien/dragonfly')
    df = GR.instance(t, 'HeroDragonfly')
    df.scale = (0.85,) * 3
    f0, f1 = fr(X2) - 6, fr(X3) + 4
    y0 = -40.0
    frames = list(range(f0, f1 + 1))
    locs, quats = [], []
    for f in frames:
        u = (f - f0) / float(f1 - f0)
        x = 30.0 - 270.0 * u
        y = y0 + 10.0 * math.sin(u * 3.0)
        z = G.zat(x, y) + 30.0 - 16.0 * ramp(f, f0, f0 + 20) + 1.5 * math.sin(f * 0.4)
        locs.append(Vector((x, y, z)))
        bank = 0.28 * math.cos(u * 3.0)
        pitch = 0.12 * (1 - ramp(f, f0, f0 + 20))
        quats.append(Quaternion((0, 0, 1), math.pi) @ Quaternion((1, 0, 0), bank) @ Quaternion((0, 1, 0), pitch))
    bake(df, frames, locs, quats)
    SP.show(df, f0, f1)
    sc = bpy.context.scene
    # targets: Xylos units close under its path
    hits = []
    used = set()
    f = f0 + 10
    burst = 0
    while f < f1 - 6:
        p = locs[f - f0]
        nose = p + Vector((-4.5, 0, -0.6))
        best = None
        sc.frame_set(f + 3)
        for i, o in enumerate(G.units[-1]):
            if i in used or o.hide_render:
                continue
            q = o.matrix_world.translation
            dx = p.x - q.x
            if 18 < dx < 70 and abs(q.y - p.y) < 16:
                if best is None or dx < best[0]:
                    best = (dx, i, q.copy())
        tgt = best[2] + Vector((0, 0, 1.5)) if best else Vector((p.x - 45, p.y, G.zat(p.x - 45, p.y)))
        G.shot(nose, tgt, f, f + 3, GOLD, width=0.3)
        burst += 1
        if best and burst % 4 == 0:          # every fourth bolt finishes one off
            used.add(best[1])
            hits.append((best[1], f + 3, tgt))
        f += 2 if burst % 4 else 7           # four quick shots, a beat, four more
    for i, fh, p in hits:
        o = G.units[-1][i]
        SP.violet_boom(p, fh, 7.5, life=1.3, light=1.5e5)
        SP.gold_boom(p + Vector((0, 0, 1)), fh, 4.0, life=0.7)
        SP.shards(p, fh, 14, (0.78, 0.22, 1.0), 0.7, 25, seed=4100 + i, life=1.0, strength=5.0)
        for ob in [o] + list(o.children):
            ob.hide_render = True
            ob.keyframe_insert('hide_render', frame=fh + 1)
    return df, frames, locs


def build(draft=True):
    G = GR.Ground(draft=draft)
    df, frames, locs = dragonfly_run(G)
    w = W.Wrapped(X1, END, 14.0)
    zat = G.zat
    k1 = []
    for f in range(fr(X1), fr(X2), 2):
        fx = G.front_x(-1, f)
        c = ramp(f, fr(X1), fr(X2))
        pos = Vector((fx + 14 - 6 * c, -96 + 10 * c, 0))
        pos.z = zat(pos.x, pos.y) + 1.6
        tgt = Vector((fx - 30, -52, 0))
        tgt.z = zat(tgt.x, tgt.y) + 3.0
        k1.append((f, pos, tgt, 22))
    k1.append((fr(X2) - 1,) + k1[-1][1:])
    w.shot('X1', X1, X2, k1)
    k2 = []
    for f in range(fr(X2), fr(X3), 2):
        p = locs[f - frames[0]]
        c = ramp(f, fr(X2), fr(X3))
        k2.append((f, p + Vector((26 - 5 * c, 10, 7.0)), p + Vector((-40, -2, -12)), 26))
    k2.append((fr(X3) - 1,) + k2[-1][1:])
    w.shot('X2', X2, X3, k2)
    k3 = []
    for f in range(fr(X3), fr(END), 2):
        fx = G.front_x(1, f)
        pos = Vector((fx + 22, 82, 0))
        pos.z = zat(pos.x, pos.y) + 15.0
        tx = G.front_x(-1, f)
        tgt = Vector((tx, 44, zat(tx, 44) + 2.0))
        k3.append((f, pos, tgt, 30))
    k3.append((fr(END) - 1,) + k3[-1][1:])
    w.shot('X3', X3, END, k3, shake=[(fr(X3) + 12, 1.0, 10)])
    return w
