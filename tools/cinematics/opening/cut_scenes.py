"""The six campaign cutscenes (2026-12-08, David: "every video that is cut scenes in between certain
chapters or end game scenes"). Each plays after a campaign mission is won and tells, with no words, what
that mission's win changed. Classic and Fun editions use the same scripts (TC_EDITION=fun restyles).

  t1  after Terran mission 7  (Landfall Broken): the landing nest burns; but the rift still hangs in the
      sky and more seed pods are already falling out of it.
  a1  after Arcadian mission 7 (Root and Ruin): the colony pad burns, its last drop ship is shot down;
      the swarm glides on across the plain while more pods rain in behind it.
  t2  after Terran mission 14 (Counterpunch): a survey Falcon flies at the thing under the rift; the
      Shard wakes and burns it out of the sky. Its crystal has already taken both sides.
  a2  after Arcadian mission 14 (Breach): the same, with a Dragonfly.
  t3  after Terran mission 22 (Close the Rift): the guns break the Shard, the rift folds shut, the last
      Arcadian machines fall still under a clear sky.
  a3  after Arcadian mission 22 (Vesper Falls): the citadel's last tower falls, the swarm glides through
      the ruins, and above it the rift opens wide and the rest of the swarm comes down.
"""
import math
import random

import bpy
from mathutils import Vector

import common as C
import ground as GR
import new_pieces as NP
import space as SP
from cut_stage import Stage, yawq, GOLD, CYAN, VIOLET
from squid import bake, ramp

fr = SP.fr
V = Vector
import fun as _fun  # noqa: E402
HK = 1.7 if _fun.FUN else 1.0      # Fun models are bigger: hero cameras stand further back


def lerp(a, b, k):
    return V(a).lerp(V(b), k)


# ================================================================== t1: the nest burns, the rift remains
def t1(draft=True):
    S = Stage(13.0, draft, seed=4301, clear=[(-220, 260, -110, 110)])
    END = S.END
    N = (150.0, 0.0)
    rift_at = V((2600, 260, 900))
    S.rift(rift_at, 330.0, (0, 0, 200))
    nests = []
    for k, (dx, dy) in enumerate([(0, 0), (34, 46), (30, -50), (70, 8), (-22, -30), (-18, 34)]):
        n = S.static('structures/kesh_landing_nest', f'Nest{k}', N[0] + dx, N[1] + dy, yaw=k * 1.3, k=3.0, dz=-1.0)
        nests.append(n)
    tower = S.static('structures/kesh_spore_tower', 'NestTower', N[0] + 44, N[1] - 14, k=2.0)
    # the Terran column
    tanks = []
    rows = [(-8, 0, 'human/lancer'), (0, 26, 'human/lancer'), (-4, -27, 'human/lancer'), (-30, 50, 'human/bulwark'),
            (-34, -52, 'human/lancer'), (-52, 14, 'human/javelin'), (-56, -16, 'human/lancer'), (-70, 74, 'human/lancer'),
            (-76, -78, 'human/bulwark')]
    dead_tank = 4
    for k, (bx, y, rel) in enumerate(rows):
        hero = k == 0
        stop = 96 + bx
        f_dead = fr(3.3) if k == dead_tank else None
        o = S.mover(rel, 'HeroTank' if hero else f'Tank{k}',
                    [(1, (-175 + bx, y)), (fr(5.0), (stop - 22, y)), (fr(6.6), (stop, y)), (END, (stop + 0.5, y))],
                    hero=hero, f_dead=f_dead)
        tanks.append(o)
    hero = tanks[0]
    # nest defenders: Stingers hovering in front, shooting back
    stings = []
    for k, y in enumerate((-40, -12, 18, 44)):
        fd = fr(1.9 + 0.7 * k)
        o = S.mover('alien/stinger', f'Guard{k}', [(1, (N[0] - 40, y)), (fd, (N[0] - 62, y * 1.1)), (END, (N[0] - 63, y * 1.1))],
                    hover=1.7, f_dead=fd)
        stings.append((o, fd))
    rnd = random.Random(4302)
    # the fight: tanks fire on the move; guards die one by one, then the nests
    kills = [(nests[4], 2.9), (nests[5], 3.5), (nests[0], 4.2), (nests[2], 4.8), (nests[1], 5.3), (tower, 5.8), (nests[3], 6.2)]
    for k, o in enumerate(tanks):
        f = fr(0.5) + rnd.randint(0, 20)
        while f < fr(6.3):
            if k == dead_tank and f > fr(3.2):
                break
            live = [(g, fd) for g, fd in stings if fd > f + 6]
            if live and rnd.random() < 0.7:
                g, fd = live[0]
                tgt = S.at(g, fd) + V((0, 0, 1))
            else:
                n, t = next(((n, t) for n, t in kills if fr(t) > f + 4), kills[-1])
                tgt = V(n.location) + V((rnd.uniform(-4, 4), rnd.uniform(-4, 4), rnd.uniform(3, 8)))
            S.gun(o, f, tgt, CYAN, hero=(k == 0))
            f += rnd.randint(22, 34)
    for k, (g, fd) in enumerate(stings):
        for j in range(3):
            f = fd - 30 + 9 * j - 6 * k
            if f > 6:
                t_ = tanks[(k + j) % len(tanks)]
                S.gun(g, f, S.at(t_, f + 6) + V((rnd.uniform(-3, 3), rnd.uniform(-3, 3), 2)), GOLD, width=0.38)
        S.kill(g, fd, GOLD, size=6.0, burn_to=END)
    S.gun(stings[1][0], fr(3.3) - 5, S.at(tanks[dead_tank], fr(3.3)) + V((0, 0, 2)), GOLD)
    S.kill(tanks[dead_tank], fr(3.3), CYAN, size=6.5, burn_to=END)
    for n, t in kills:
        p = V(n.location) + V((0, 0, 6))
        SP.gold_boom(p, fr(t), 17.0, life=1.3, light=9e5)
        SP.boom(p + V((2, 1, 3)), fr(t) + 3, 12.0, life=1.6)
        SP.shards(p, fr(t), 26, GOLD, 1.1, 40, seed=int(t * 100), life=1.4, strength=6.0)
        S.lights_out([n], fr(t), 6)
        n.keyframe_insert('scale', frame=fr(t))
        n.scale = (3.0, 3.0, 1.3)
        n.rotation_euler.x = 0.12
        n.keyframe_insert('scale', frame=fr(t) + 4)
        S.burn(p - V((0, 0, 3)), fr(t) + 5, END, size=6.5)
    # more are coming
    S.pod_rain(fr(8.6), fr(12.6), 26, land=(500, 1300, -260, 380), seed=4303)
    # cameras
    kA = []
    for f in range(1, fr(6.5) + 1, 3):
        h = S.at(hero, f)
        c = ramp(f, 1, fr(6.5))
        kA.append((f, h + V((-17 + 3 * c, -9.5 + 1.5 * c, 4.4 - 0.8 * c)) * HK, lerp(h + V((40, 4, 3)), S.P(N[0], N[1], 9), 0.55), 22))
    S.cam('A', 0, 6.5, kA, shake=[(fr(4.2), 0.5, 10), (fr(5.3), 0.5, 10)])
    h = S.at(hero, fr(8))
    pos = h + V((-13, -8.0, 3.0)) * HK
    kB = []
    for f in range(fr(6.5), S.nf + 1, 3):
        c = ramp(f, fr(7.4), fr(10.2))
        tgt = lerp(S.P(N[0], N[1], 8), rift_at + V((0, 0, -120)), c)
        kB.append((f, pos + V((-3 * c, -1.5 * c, 0)), tgt, 24 + 6 * c))
    S.cam('B', 6.5, 13.0, kB)
    return S


# ================================================================== a1: the pad burns, the swarm spreads
def a1(draft=True):
    S = Stage(13.0, draft, seed=4311, clear=[(-330, 230, -130, 130)])
    END = S.END
    B = (-150.0, 0.0)
    rift_at = V((2600, -220, 900))
    S.rift(rift_at, 330.0, (0, 0, 200))
    pads = [S.static('structures/terran_landing_pad', f'Pad{k}', B[0] + dx, B[1] + dy, k=GR.PAD_K)
            for k, (dx, dy) in enumerate([(0, 0), (-70, 62), (-70, -62)])]
    radar = S.static('structures/terran_radar', 'Radar', B[0] - 120, B[1], k=1.8)
    turrets = [S.static('structures/terran_turret', f'Turret{k}', B[0] + 62, y, yaw=math.pi, k=1.8) for k, y in enumerate((46, -46))]
    # the swarm
    rows = [(0, 0, 'alien/stinger'), (10, 30, 'alien/stinger'), (8, -32, 'alien/carapace'), (30, 62, 'alien/stinger'),
            (34, -66, 'alien/stinger'), (46, 14, 'alien/spitter'), (52, -18, 'alien/stinger'), (70, 90, 'alien/carapace'),
            (76, -96, 'alien/stinger')]
    dead = 3
    swarm = []
    for k, (bx, y, rel) in enumerate(rows):
        f_dead = fr(2.4) if k == dead else None
        o = S.mover(rel, 'HeroSting' if k == 0 else f'Swarm{k}',
                    [(1, (170 + bx, y)), (fr(5.0), (-40 + bx, y)), (fr(7.0), (-70 + bx, y * 1.15)),
                     (END, (-330 + bx, y * 1.5 + (18 if y >= 0 else -18)))], hover=1.7, f_dead=f_dead)
        swarm.append(o)
    hero = swarm[0]
    rnd = random.Random(4312)
    t_kill = [3.1, 3.9]
    for k, t in enumerate(turrets):
        f = fr(0.4) + 7 * k
        while f < fr(t_kill[k]) - 3:
            tg = swarm[dead if f < fr(2.4) else rnd.randrange(len(swarm))]
            p = V(t.location) + V((7, 0, 6))
            q = S.at(tg, f + 5) + V((rnd.uniform(-2, 2), rnd.uniform(-2, 2), 1))
            S.shot(p, q, f, f + 5, CYAN, width=0.5)
            SP.blue_boom(p, f, 1.4, life=0.14, light=6e4)
            f += rnd.randint(11, 16)
    S.kill(swarm[dead], fr(2.4), GOLD, size=6.0, burn_to=END)
    for k, o in enumerate(swarm):
        f = fr(0.6) + rnd.randint(0, 18)
        while f < fr(4.4):
            if k == dead and f > fr(2.3):
                break
            live = [(t, tk) for t, tk in zip(turrets, t_kill) if fr(tk) > f + 5]
            t = live[0][0] if live else radar
            S.gun(o, f, V(t.location) + V((rnd.uniform(-3, 3), rnd.uniform(-3, 3), rnd.uniform(3, 7))), GOLD, width=0.4)
            f += rnd.randint(20, 30)
    for t, tk in zip(turrets, t_kill):
        p = V(t.location) + V((0, 0, 5))
        SP.blue_boom(p, fr(tk), 12.0, life=1.0, light=8e5)
        SP.boom(p, fr(tk) + 2, 11.0, life=1.5)
        SP.shards(p, fr(tk), 22, CYAN, 0.9, 36, seed=int(tk * 100), life=1.3, strength=6.0)
        S.lights_out([t], fr(tk), 5)
        S.burn(p - V((0, 0, 2)), fr(tk) + 5, END, size=5.0)
    # the last drop ship tries to lift off pad 0 and is shot down
    ds = NP.drop_ship('LastShip', cargo=False, hot=False)
    padp = V(pads[0].location) + V((0, 0, 4.47 * GR.PAD_K * 0.35 + 2.05 * GR.DS_K))
    f_up, f_hit, f_crash = fr(1.8), fr(4.7), fr(6.0)
    crash = S.P(B[0] - 34, B[1] + 20, 3)
    keys = [(1, padp), (f_up, padp), (fr(3.2), padp + V((-10, 4, 16))), (f_hit, padp + V((-38, 14, 44))),
            (fr(5.4), lerp(padp + V((-38, 14, 44)), crash, 0.45) + V((0, 0, 8))), (f_crash, crash), (END, crash)]
    frames = list(range(1, END + 1))
    locs = [GR.catmull(keys, f) for f in frames]
    quats = []
    for f in frames:
        up = ramp(f, f_up, f_hit)
        fall = ramp(f, f_hit, f_crash)
        quats.append(yawq(math.pi + 0.5 * up + 2.2 * fall, -0.18 * up * (1 - fall) + 0.5 * fall, 1.6 * fall))
    bake(ds, frames, locs, quats)
    ds.scale = (GR.DS_K,) * 3
    jm = SP.emit('LastJetM', (0.45, 0.78, 1.0), 6.0)
    for (lx, ly) in ((-3.1, 3.2), (-3.1, -3.2), (1.5, 3.2), (1.5, -3.2)):
        j = C.uv_sphere(f'LastJet{lx}{ly}', 1.0, seg=(12, 6), mat=jm)
        j.parent = ds
        for f_ in range(f_up - 6, f_hit + 2, 2):
            L_ = 3.0 * ramp(f_, f_up - 6, f_up + 6) * rnd.uniform(0.85, 1.1)
            j.scale = (0.3, 0.3, max(0.02, L_))
            j.location = (lx, ly, -1.5 - j.scale.z)
            j.keyframe_insert('scale', frame=f_)
            j.keyframe_insert('location', frame=f_)
        SP.show(j, f_up - 6, f_hit)
        j.visible_shadow = False
    S.touchdown(V(pads[0].location), f_up + 4)
    for j, k in enumerate((0, 1, 2, 5)):
        f = f_hit - 14 + 3 * j
        S.gun(swarm[k], f, GR.catmull(keys, f + 6), GOLD, width=0.55, speed=500)
    hp = GR.catmull(keys, f_hit)
    SP.gold_boom(hp, f_hit, 13.0, life=1.0, light=1.2e6)
    SP.blue_boom(hp, f_hit + 2, 9.0, life=1.2)
    for f in range(f_hit + 2, f_crash, 4):
        SP.boom(GR.catmull(keys, f), f, 5.0, life=0.7)
    SP.boom(crash, f_crash, 24.0, life=1.6, light=2.5e6)
    SP.blue_boom(crash + V((3, 2, 4)), f_crash + 2, 15.0, life=1.3)
    SP.shards(crash, f_crash, 40, CYAN, 1.2, 55, seed=4313, life=1.6, strength=6.0)
    for o in [ds] + list(ds.children_recursive):
        if o.type == 'MESH' and not o.name.startswith('LastJet'):
            pass
    S.burn(crash, f_crash + 6, END, size=8.0)
    S.burn(V(pads[1].location) + V((0, 0, 4)), fr(4.0), END, size=6.0)
    S.lights_out(pads + [radar], fr(6.0), 20)
    # behind the swarm: more pods rain in along the whole valley
    S.pod_rain(fr(7.6), fr(12.6), 30, land=(120, 1300, -330, 300), seed=4314)
    # cameras
    kA = []
    for f in range(1, fr(6.6) + 1, 3):
        h = S.at(hero, f)
        c = ramp(f, 1, fr(6.6))
        kA.append((f, h + V((24 - 3 * c, 8.5 - 1.5 * c, 5.0 - 0.6 * c)), lerp(h + V((-40, -4, 3)), padp + V((-14, 6, 10 + 14 * ramp(f, f_up, f_hit) * (1 - ramp(f, f_hit, f_crash)))), 0.6), 34))
    S.cam('A', 0, 6.6, kA, shake=[(f_hit, 0.4, 8), (f_crash, 1.0, 14)])
    kB = []
    c0 = S.P(B[0] + 52, B[1] - 9, 2.3)
    for f in range(fr(6.6), S.nf + 1, 3):
        c = ramp(f, fr(8.0), fr(11.5))
        pos = c0 + V((-10 * c, -3 * c, 13 * c))
        tgt = lerp(S.P(0, -2, 3.5), lerp(S.P(600, -40, 0), rift_at, 0.5), c)
        kB.append((f, pos, tgt, 20 + 6 * c))
    S.cam('B', 6.6, 13.0, kB)
    return S


# ================================================================== t2 / a2: the Shard wakes
def stir(draft=True, side=-1):
    S = Stage(12.0, draft, seed=4321, clear=[(-260, -100, -130, 60)])
    END = S.END
    f_hit = fr(7.4)
    S.standing_shard(0, 0, glow=[(1, 5.0), (fr(4.8), 6.0), (fr(6.6), 26.0), (f_hit, 55.0), (f_hit + 16, 14.0),
                                 (fr(10.4), 12.0), (fr(10.8), 40.0), (END, 22.0)])
    S.rift(V((1500, 0, 980)), 300.0, (-600, 0, 100))
    for t in (1.4, 3.3, 5.6, 10.6):
        S.pulse(fr(t), reach=1100.0, frames=26)
    # the survey flier
    rel = 'human/falcon' if side < 0 else 'alien/dragonfly'
    col = CYAN if side < 0 else GOLD
    fl = GR.instance(GR.load_unit(rel), 'Flier')

    def path(f):
        t = (f - 1) / 24.0
        x = -930 + 106.0 * t
        return V((x, -38 + 9 * math.sin(t * 0.8), 150 + 5 * math.sin(t * 1.3)))
    p_hit = path(f_hit)
    v_hit = path(f_hit) - path(f_hit - 1)
    f_crash = fr(9.7)
    crash = S.P(-150, -38, 1.2)
    frames = list(range(1, END + 1))
    locs, quats = [], []
    for f in frames:
        if f <= f_hit:
            p = path(f)
            roll = 0.22 * math.sin(f * 0.05) + 0.6 * ramp(f, fr(6.6), f_hit) * math.sin(f * 0.9) * 0.3
            q = yawq(0.0, 0.0, roll)
        else:
            u = ramp(f, f_hit, f_crash)
            uu = (f - f_hit) / float(f_crash - f_hit)
            p = lerp(p_hit + v_hit * (f - f_hit) * 0.5, crash, min(1.0, uu) ** 1.6)
            if f >= f_crash:
                p = crash.copy()
            q = yawq(1.9 * min(1, uu), 0.9 * min(1, uu), 7.0 * min(1, uu))
        locs.append(p)
        quats.append(q)
    bake(fl, frames, locs, quats)
    fl.scale = (1.6,) * 3
    mid = S.shard_mid + V((-30, -10, 10))
    for j in range(3):
        S.bolt(mid + V((0, 0, 30 * j - 30)), p_hit + V((0, 0, 0)), f_hit + 2 * j, seed=4330 + j, width=1.4, hold=3)
    S.bolt(mid + V((0, -20, 50)), p_hit + V((-60, -40, -30)), f_hit - 9, seed=4340, width=0.7, hold=2)   # a first miss
    SP.violet_boom(p_hit, f_hit, 16.0, life=1.1, light=2e6)
    SP.boom(p_hit, f_hit + 2, 9.0, hot=tuple(min(1.0, c + 0.3) for c in col), cool=tuple(c * 0.3 for c in col), life=1.0)
    SP.shards(p_hit, f_hit, 30, col, 0.9, 40, seed=4322, life=1.3, strength=6.0)
    S.crust(fl, f_hit + 2, size=5.0, seed=3)
    S.lights_out([fl], f_hit, 6)
    for f in range(f_hit + 4, f_crash, 5):
        S.smoke(GR.catmull([(a, b) for a, b in zip(frames, locs)], f), f, f + 1, size=4.0, every=2, rise=10)
    SP.violet_boom(crash, f_crash, 11.0, life=1.0, light=8e5)
    SP.boom(crash + V((0, 0, 1)), f_crash + 1, 8.0, hot=(0.55, 0.45, 0.4), cool=(0.3, 0.25, 0.22), life=1.2)
    # what the Shard has already done: both sides, crusted and dark, at its foot
    dead = []
    for k, (rel_, x, y, yaw, hov) in enumerate([('human/lancer', -172, -46, 0.5, 0), ('alien/stinger', -166, -24, 2.6, 0),
                                                ('human/bulwark', -150, -12, -0.4, 0), ('alien/carapace', -140, -62, 3.6, 0),
                                                ('human/lancer', -128, -30, 0.1, 0), ('alien/stinger', -180, -4, 2.2, 0)]):
        o = S.static(rel_, f'Dead{k}', x, y, yaw=yaw, dz=0.2 if rel_.startswith('human') else 0.5)
        o.rotation_euler.x = 0.08 * (-1) ** k
        S.crust(o, 1, size=4.0 if 'bulwark' not in rel_ else 5.0, seed=k)
        dead.append(o)
    S.lights_out(dead, 1, 1)
    # cameras
    kA = []
    for f in range(1, fr(6.6) + 1, 2):
        p = path(f)
        c = ramp(f, 1, fr(6.6))
        kA.append((f, p + V((-30 + 4 * c, 10 - 3 * c, 8.0)), p + V((70, -6, -8 + 6 * c)), 24))
    S.cam('A', 0, 6.6, kA)
    kB = []
    for f in range(fr(6.6), fr(9.0) + 1, 2):
        p = locs[f - 1]
        c = ramp(f, fr(6.6), f_hit)
        kB.append((f, p_hit + V((-52 + 8 * c, -64, -16)), lerp(lerp(p, S.shard_mid, 0.22), p, ramp(f, f_hit + 6, fr(9.0)) * 0.8), 24))
    S.cam('B', 6.6, 9.0, kB, shake=[(f_hit, 1.0, 12)])
    kC = []
    for f in range(fr(9.0), S.nf + 1, 3):
        c = ramp(f, fr(10.0), fr(11.8))
        kC.append((f, S.P(-196, -52, 2.4) + V((-6 * c, -3 * c, 1.0 * c)), lerp(S.P(-150, -34, 2.5), S.shard_mid + V((0, 0, 30)), c), 20))
    S.cam('C', 9.0, 12.0, kC, shake=[(f_crash, 0.8, 10)])
    return S


# ================================================================== t3: the Shard breaks, the rift shuts
def t3(draft=True):
    S = Stage(16.0, draft, seed=4331, clear=[(-420, -60, -330, 330)])
    END = S.END
    f_break = fr(6.9)
    S.standing_shard(0, 0, glow=[(1, 14.0), (fr(2.0), 18.0), (fr(4.0), 30.0), (fr(6.0), 70.0), (f_break, 160.0)])
    rift_at = V((1500, 60, 940))
    f_fold0, f_fold1 = fr(11.4), fr(12.7)
    S.rift(rift_at, 300.0, (-600, 0, 100), keys=[(1, 1.0), (f_break + 10, 1.0), (f_break + 16, 0.9), (f_break + 24, 1.05),
                                                 (fr(10.2), 0.96), (fr(10.8), 1.06), (f_fold0, 0.9), (f_fold1 - 5, 0.12),
                                                 (f_fold1, 0.001)])
    rnd = random.Random(4332)
    tanks = []
    rels = ['human/bulwark', 'human/lancer', 'human/lancer', 'human/javelin', 'human/lancer', 'human/bulwark',
            'human/lancer', 'human/lancer', 'human/javelin']
    for k, rel in enumerate(rels):
        a = math.radians(180 + (0, 14, -14, 28, -28, 42, -42, 56, -56)[k])
        r = 290 + (0, 14, 10, -6, 18, 4, -8, 12, 2)[k]
        x, y = r * math.cos(a), r * math.sin(a)
        o = S.mover(rel, 'HeroTank' if k == 0 else f'Ring{k}', [(1, (x, y, a + math.pi))], hero=(k == 0),
                    k=1.0)
        tanks.append(o)
    lost = {5: fr(2.7), 8: fr(4.3)}
    # the last Arcadian hive's guards beside the Shard: still fighting until the rift goes
    guards = []
    f_still = fr(13.9)
    for k, (x, y) in enumerate([(-150, 150), (-140, 163), (-158, 168), (-134, 181), (-152, 186)]):
        o = S.mover('alien/stinger' if k % 2 == 0 else 'alien/carapace', f'Guard{k}',
                    [(1, (x + 30, y + 22)), (fr(6.0), (x, y)), (END, (x - 1, y))], hover=1.8, f_dead=f_still + 3 * k)
        guards.append(o)
        S.lights_out([o], f_still + 3 * k, 10)
    for k, o in enumerate(tanks):
        f = fr(0.4) + rnd.randint(0, 22)
        while f < f_break - 6:
            if k in lost and f > lost[k] - 3:
                break
            tgt = S.shard_root.location + V((rnd.uniform(-22, -8), rnd.uniform(-22, 22), 5.5 * GR.SHARD_K + rnd.uniform(25, 150)))
            fl = S.gun(o, f, tgt, CYAN, width=0.6, hero=(k == 0), speed=300)
            SP.blue_boom(tgt, fl, rnd.uniform(5, 9), life=0.5, light=3e5)
            if rnd.random() < 0.5:
                SP.shards(tgt, fl, 6, (0.7, 0.45, 1.0), 1.4, 30, seed=f * 7 + k, life=1.0, strength=6.0)
            f += rnd.randint(18, 28) - int(8 * ramp(f, fr(3), fr(6)))
    for k, f in lost.items():           # it still bites: two tanks taken by its lightning
        p = S.at(tanks[k], f)
        S.bolt(S.shard_mid + V((-20, p.y * 0.1, 20)), p + V((0, 0, 2)), f, seed=4340 + k, width=1.1)
        SP.violet_boom(p + V((0, 0, 2)), f, 7.0, life=0.6, light=6e5)
        S.crust(tanks[k], f + 2, size=4.5, seed=k)
        S.lights_out([tanks[k]], f, 6)
    # it breaks
    mid = S.shard_mid
    for f, s in ((f_break - 30, 0.6), (f_break - 18, 0.8), (f_break - 8, 1.0)):      # white cracks racing up it
        S.bolt(mid + V((-24, rnd.uniform(-16, 16), -90)), mid + V((-16, rnd.uniform(-16, 16), 120 * s)), f, seed=f, width=1.2, hold=5)
    for o in [S.shard_root] + list(S.shard_root.children_recursive):
        o.hide_render = False
        o.keyframe_insert('hide_render', frame=f_break)
        o.hide_render = True
        o.keyframe_insert('hide_render', frame=f_break + 1)
    for j, zz in enumerate((-90, -30, 30, 90, 130)):
        c = mid + V((0, 0, zz))
        SP.shards(c, f_break, 70, (0.62, 0.3, 1.0), 9.0 - j, 150 + 20 * j, seed=4350 + j, life=3.2, strength=7.0,
                  drift=(0, 0, 0.25))
        SP.violet_boom(c, f_break + j, 70.0 - 6 * j, life=2.0 + 0.2 * j, light=2e7 if j == 2 else 0.0)
    SP.boom(mid, f_break, 60.0, hot=(1.0, 0.95, 1.0), cool=(0.6, 0.4, 1.0), life=0.7, light=6e7)
    S.touchdown(S.P(0, 0), f_break + 2, big=True)
    S.pulse(f_break, reach=1500.0, frames=30, k=2.0)
    SP.key_node(S.gmat, 'crackK', [(1, 1.6), (f_break, 2.2), (f_break + 60, 0.0)])
    stump = S.P(0, 0, 4)
    for a in range(6):
        S.smoke(stump + V((14 * math.cos(a), 14 * math.sin(a), 0)), f_break + 6, fr(11), size=16.0, col=(0.3, 0.24, 0.3),
                every=14, rise=70)
    # the rift folds shut
    SP.boom(rift_at, f_fold1 - 2, 150.0, hot=(1.0, 0.9, 0.7), cool=(1.0, 0.6, 0.2), life=0.3, light=0.0)
    SP.shards(rift_at, f_fold1, 40, (1.0, 0.8, 0.5), 9.0, 320, seed=4360, life=1.6, strength=8.0)
    # the sky clears and warms
    for f, e in ((1, 4.6), (f_fold1, 4.6), (f_fold1 + 40, 6.4)):
        S.sun.data.energy = e
        S.sun.data.keyframe_insert('energy', frame=f)
    # cameras
    h = S.at(tanks[0], 1)
    kA = [(1, h + V((-24, -13, 5.4)), h + V((60, 5, 13)), 18),
          (fr(6.0), h + V((-19, -10.5, 4.6)), h + V((60, 4, 17)), 18)]
    S.cam('A', 0, 6.0, kA)
    kB = [(fr(6.0), V((-380, -330, 40)), mid + V((0, 0, -20)), 20), (fr(10.0), V((-410, -360, 52)), mid + V((0, 0, -50)), 20)]
    S.cam('B', 6.0, 10.0, kB, shake=[(f_break, 1.6, 26)])
    kC = []
    g = S.at(guards[1], fr(12))
    c0 = V((g.x - 30, g.y - 20, S.zat(g.x - 30, g.y - 20) + 2.4))
    for f in range(fr(10.0), S.nf + 1, 3):
        c = ramp(f, fr(12.6), fr(13.6))
        tgt = lerp(rift_at + V((0, 0, -60)), g + V((6, 8, 1.5)), c)
        kC.append((f, c0 + V((0, 6 * c, 1.5 * c)), tgt, 30 - 6 * c))
    S.cam('C', 10.0, 16.0, kC)
    return S


# ================================================================== a3: the citadel falls, the rift opens wide
def a3(draft=True):
    S = Stage(16.0, draft, seed=4341, clear=[(-420, 230, -150, 150)])
    END = S.END
    Cx = -190.0
    rift_at = V((2600, -80, 760))
    S.rift(rift_at, 300.0, (0, 0, 200), keys=[(1, 1.0), (fr(11.6), 1.0), (fr(14.2), 2.0), (END, 2.05)])
    S.standing_shard(820, 330, glow=[(1, 10.0), (fr(12), 10.0), (fr(13.5), 26.0), (END, 16.0)])
    tower = S.static('structures/terran_radar', 'LastTower', Cx, 0, k=3.4 / HK)
    tower2 = S.static('structures/terran_radar', 'Tower2', Cx - 46, 86, k=2.6)
    pads = [S.static('structures/terran_landing_pad', f'Pad{k}', Cx - 40, y, k=GR.PAD_K) for k, y in enumerate((-96, 96))]
    turrets = [S.static('structures/terran_turret', f'Turret{k}', Cx + 86, y, yaw=math.pi, k=1.8) for k, y in enumerate((34, -36))]
    wrecks = [S.static(rel, f'Wreck{k}', x, y, yaw=yw) for k, (rel, x, y, yw) in
              enumerate([('human/lancer', Cx + 120, -4, 0.4), ('human/bulwark', Cx + 104, 60, -0.3), ('human/lancer', Cx + 140, -58, 0.9)])]
    S.lights_out(wrecks, 1, 1)
    for w in wrecks:
        S.burn(V(w.location) + V((0, 0, 1.5)), 1, END, size=3.2)
    rows = [(0, 0, 'alien/carapace'), (8, 34, 'alien/stinger'), (10, -36, 'alien/stinger'), (30, 70, 'alien/spitter'),
            (32, -72, 'alien/stinger'), (48, 16, 'alien/stinger'), (52, -18, 'alien/carapace'), (70, 100, 'alien/stinger'),
            (74, -104, 'alien/stinger'), (92, 44, 'alien/stinger'), (96, -50, 'alien/spitter')]
    swarm = []
    for k, (bx, y, rel) in enumerate(rows):
        side_y = y * 1.2 + (16 if y >= 0 else -16)
        o = S.mover(rel, 'HeroSwarm' if k == 0 else f'Swarm{k}',
                    [(1, (150 + bx, y)), (fr(5.0), (-30 + bx, y)), (fr(6.6), (-48 + bx, y)), (fr(11.5), (Cx - 60 + bx, side_y)),
                     (END, (Cx - 190 + bx, side_y))], hover=1.7)
        swarm.append(o)
    rnd = random.Random(4342)
    t_tur = [1.6, 2.3]
    f_t2, f_top, f_down = fr(2.9), fr(4.3), fr(5.5)
    for k, t in enumerate(turrets):
        f = fr(0.3) + 6 * k
        while f < fr(t_tur[k]) - 3:
            tg = swarm[rnd.randrange(5)]
            p = V(t.location) + V((7, 0, 6))
            S.shot(p, S.at(tg, f + 5) + V((rnd.uniform(-3, 3), rnd.uniform(-3, 3), 3)), f, f + 5, CYAN, width=0.5)
            SP.blue_boom(p, f, 1.4, life=0.14, light=6e4)
            f += rnd.randint(10, 15)
    top = V(tower.location) + V((0, 0, 30))
    for k, o in enumerate(swarm):
        f = fr(0.5) + rnd.randint(0, 18)
        while f < f_top + 6:
            live = [(t, tk) for t, tk in zip(turrets, t_tur) if fr(tk) > f + 5]
            if live:
                tg = V(live[0][0].location) + V((0, 0, 5))
            elif f < f_t2 - 4 and k % 2:
                tg = V(tower2.location) + V((0, 0, 16))
            else:
                tg = V(tower.location) + V((rnd.uniform(-3, 3), rnd.uniform(-3, 3), rnd.uniform(6, 26)))
            fl = S.gun(o, f, tg, GOLD, width=0.42)
            if not live:
                SP.gold_boom(tg, fl, 2.5, life=0.3)
            f += rnd.randint(20, 30)
    for t, tk in zip(turrets, t_tur):
        p = V(t.location) + V((0, 0, 5))
        SP.blue_boom(p, fr(tk), 12.0, life=1.0, light=8e5)
        SP.boom(p, fr(tk) + 2, 11.0, life=1.5)
        S.lights_out([t], fr(tk), 5)
        S.burn(p - V((0, 0, 2)), fr(tk) + 5, END, size=5.0)
    p2 = V(tower2.location) + V((0, 0, 14))
    SP.blue_boom(p2, f_t2, 16.0, life=1.1, light=1e6)
    SP.boom(p2, f_t2 + 2, 14.0, life=1.6)
    SP.shards(p2, f_t2, 26, CYAN, 1.0, 40, seed=4343, life=1.4, strength=6.0)
    SP.key_scale(tower2, [(f_t2, (2.6, 2.6, 2.6)), (f_t2 + 5, (2.6, 2.6, 0.9))], 'LINEAR')
    S.lights_out([tower2], f_t2, 4)
    S.burn(p2 - V((0, 0, 8)), f_t2 + 5, END, size=7.0)
    # the last tower: its lights die, it leans, it falls away from the swarm
    S.lights_out([tower], f_top - 8, 10)
    SP.gold_boom(V(tower.location) + V((2, 0, 6)), f_top - 4, 10.0, life=0.9, light=8e5)
    SP.boom(V(tower.location) + V((2, 0, 5)), f_top, 8.0, life=1.2)
    tower.rotation_mode = 'XYZ'
    for f in range(f_top, f_down + 1):
        u = (f - f_top) / float(f_down - f_top)
        tower.rotation_euler = (0.05 * u, -math.radians(88) * u * u, 0)
        tower.keyframe_insert('rotation_euler', frame=f)
    for f, a in ((f_down + 3, -84), (f_down + 7, -88)):
        tower.rotation_euler = (0.05, math.radians(a), 0)
        tower.keyframe_insert('rotation_euler', frame=f)
    fall = V(tower.location) + V((-30, 0, 2))
    SP.boom(fall, f_down, 16.0, hot=(0.6, 0.5, 0.42), cool=(0.3, 0.25, 0.22), life=1.6)
    S.burn(V(tower.location) + V((0, 0, 3)), f_top + 4, END, size=6.0)
    S.lights_out(pads, f_down, 24)
    S.burn(V(pads[0].location) + V((0, 0, 4)), fr(3.4), END, size=6.0)
    # the rest of the swarm comes down
    S.pod_rain(fr(11.4), fr(15.6), 70, land=(300, 1500, -420, 420), seed=4344, spread=0.8)
    # cameras
    kA = [(1, S.P(Cx + 34, -27, 2.6), top + V((6, 0, -15)), 20),
          (f_top, S.P(Cx + 27, -33, 2.8), top + V((0, 0, -12)), 20),
          (fr(6.2), S.P(Cx + 25, -36, 3.0), lerp(fall, top, 0.3), 20)]
    S.cam('A', 0, 6.2, kA, shake=[(f_t2, 0.5, 10), (f_down, 1.2, 16)])
    kB = []
    c0 = S.P(Cx - 120, -9, 2.3)
    for f in range(fr(6.2), S.nf + 1, 3):
        c = ramp(f, fr(10.6), fr(13.2))
        pos = c0 + V((-8 * c, 0, 12 * c))
        tgt = lerp(S.P(-60, 6, 5), rift_at + V((0, 60, -160)), c)
        kB.append((f, pos, tgt, 22 + 2 * c))
    S.cam('B', 6.2, 16.0, kB)
    return S


SCENES = {'t1': (t1, 13.0), 'a1': (a1, 13.0), 't2': (lambda draft=True: stir(draft, -1), 12.0),
          'a2': (lambda draft=True: stir(draft, 1), 12.0), 't3': (t3, 16.0), 'a3': (a3, 16.0)}
