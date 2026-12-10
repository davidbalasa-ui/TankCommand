"""Light stage for the campaign cutscenes (act breaks and endings, 2026-12-08).

The opening film's valley (sky, sun, terrain, crystals) without its two 200-unit armies, so a scene
builds in seconds, plus the set pieces the cutscenes share: units that drive or hover along a path,
gunfire, burning wrecks, the rift hanging in the sky, falling seed pods and the standing Shard.
Every scene runs on its own clock from frame 1. No words anywhere (David's rule for all films).
"""
import math
import random

import bpy
from mathutils import Vector, Quaternion

import common as C
import ground as GR
import space as SP
from squid import bake, ramp

fr = SP.fr
FPS = SP.FPS
GOLD = GR.GOLD
CYAN = GR.CYAN
VIOLET = GR.VIOLET
SHARD_K = GR.SHARD_K


def yawq(a, pitch=0.0, roll=0.0):
    return Quaternion((0, 0, 1), a) @ Quaternion((0, 1, 0), pitch) @ Quaternion((1, 0, 0), roll)


class Stage(GR.Ground):
    def __init__(self, seconds, draft=True, crystals=True, seed=4200, clear=()):
        self.draft = draft
        self.sh = C.Shot(seconds, FPS, draft)
        self.nf = self.sh.nf
        SP.OS.NF = self.nf
        self.rnd = random.Random(seed)
        self.shots = []
        self.world()
        self.terrain()
        if crystals:
            self.crystals()
            for o in [o for o in bpy.data.objects if o.name.startswith('Crys') and not o.name.startswith('CrystalT')]:
                if any(x0 <= o.location.x <= x1 and y0 <= o.location.y <= y1 for x0, x1, y0, y1 in clear):
                    bpy.data.objects.remove(o)
        else:
            self.ctmpl = []
        self.END = self.nf + 2

    # ------------------------------------------------------------ shots
    def shot(self, *a, **k):            # Ground.shot is a tracer; keep it under a clearer name too
        return GR.Ground.shot(self, *a, **k)

    def cam(self, sid, t0, t1, keys, shake=()):
        self.shots.append((sid, fr(t0), fr(t1) - 1 if fr(t1) <= self.nf else self.nf, keys, list(shake)))

    def P(self, x, y, dz=0.0):
        return Vector((x, y, self.zat(x, y) + dz))

    # ------------------------------------------------------------ units
    def static(self, rel, name, x, y, yaw=0.0, k=1.0, dz=0.0):
        o = GR.instance(GR.load_unit(rel), name)
        o.location = self.P(x, y, dz)
        o.rotation_euler = (0, 0, yaw)
        o.scale = (k,) * 3
        return o

    def mover(self, rel, name, pts, hover=0.0, hero=False, k=1.0, f_dead=None, f_show=1):
        """A unit following [(frame, (x, y))] over the ground, nose along its heading. hover > 0: an
        Arcadian floating that high and bobbing. f_dead: it stops there, tilts, and (hover) drops."""
        o = GR.hero_unit(rel, name) if hero else GR.instance(GR.load_unit(rel), name)
        ks = [(f, Vector((q[0], q[1], 0))) for f, q in pts]
        if len(ks) == 1:                         # standing still: pts = [(1, (x, y, yaw))]
            yaw0 = pts[0][1][2]
            ks = [(1, Vector((pts[0][1][0], pts[0][1][1], 0)))]
            ks.append((2, ks[0][1] + Vector((math.cos(yaw0), math.sin(yaw0), 0)) * 1e-4))
        ph = self.rnd.uniform(0, 6.3)
        frames = list(range(max(1, ks[0][0]), self.END + 1, 2))
        locs, quats = [], []
        yaw = None
        for f in frames:
            fd = min(f, f_dead) if f_dead else f
            p = GR.catmull(ks, fd)
            q = GR.catmull(ks, fd + 2)
            if (q - p).length > 0.02 or yaw is None:
                d = q - p if (q - p).length > 0.02 else (ks[1][1] - ks[0][1])
                d = d if d.length > 0 else Vector((1, 0, 0))
                yaw = math.atan2(d.y, d.x)
            z = self.zat(p.x, p.y)
            tilt = roll = 0.0
            if hover:
                dz = hover + 0.35 * math.sin(f * 0.13 + ph)
                if f_dead and f >= f_dead:
                    dr = ramp(f, f_dead, f_dead + 9)
                    dz = dz * (1 - dr) - 0.2 * dr
                    tilt = 0.16 * math.sin(ph * 3) * dr
                    roll = 0.2 * math.cos(ph * 5) * dr
                z += dz
            elif f_dead and f >= f_dead:
                dr = ramp(f, f_dead, f_dead + 6)
                tilt = 0.08 * math.sin(ph * 3) * dr
                roll = 0.1 * math.cos(ph * 5) * dr
            else:
                e = 1.5        # sit on the slope
                tilt = -math.atan2(self.zat(p.x + e * math.cos(yaw), p.y + e * math.sin(yaw)) - z, e) * 0.8
            locs.append(Vector((p.x, p.y, z)))
            quats.append(yawq(yaw, tilt, roll))
        bake(o, frames, locs, quats)
        if k != 1.0:
            o.scale = tuple(v * k for v in o.scale)
        if f_show > 1:
            SP.show(o, f_show, self.END)
        o['hover'] = hover
        return o

    def at(self, o, f):
        bpy.context.scene.frame_set(int(f))
        return o.matrix_world.translation.copy()

    def gun(self, o, f, tgt, col, width=0.45, speed=260.0, flash=1.0, hero=False, mz=None):
        """One shot from unit o at frame f to world point tgt: flash at the muzzle, tracer, returns the
        frame it lands."""
        p = self.at(o, f)
        d = (Vector(tgt) - p)
        d.z = 0
        d.normalize()
        m = p + d * (mz or 5.0) + Vector((0, 0, 2.4))
        if hero:
            GR.fire(o, f, light=6e4, col=col)
        fl = max(2, int((Vector(tgt) - m).length / speed * FPS))
        self.shot(m, Vector(tgt), f, f + fl, col, width=width)
        hot = tuple(min(1.0, c + 0.45) for c in col)
        SP.boom(m, f, flash, hot=hot, cool=tuple(c * 0.3 for c in col), life=0.14, light=5e4)
        return f + fl

    def lights_out(self, objs, f, over=14):
        mats = set()
        for o in objs:
            for ob in [o] + list(o.children_recursive):
                if ob.type == 'MESH':
                    mats.update(s.material for s in ob.material_slots if s.material)
        GR.key_emission(mats, [(1, 1.0), (f, 1.0), (f + over, 0.0)])

    # ------------------------------------------------------------ fire, smoke, wrecks
    def smoke(self, p, f0, f1, size=6.0, col=(0.012, 0.011, 0.011), every=13, rise=34.0, drift=(8.0, 3.0)):
        rnd = random.Random(int(p.x * 3 + p.y * 7 + f0))
        for f in range(int(f0), int(f1), every):
            dm = GR.dust_mat(SP._uid('SmokeM'), col)
            for nd in dm.node_tree.nodes:           # smoke is opaque soot: backlit dust glowed tan
                if nd.type == 'BSDF_TRANSLUCENT':
                    nd.inputs['Color'].default_value = (0.0, 0.0, 0.0, 1)
            d = C.uv_sphere(SP._uid('Smoke'), 1.0, seg=(16, 9), mat=dm)
            life = rnd.randint(70, 110)
            q = Vector(p) + Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), 0)) * size * 0.25
            top = q + Vector((drift[0] * rnd.uniform(0.6, 1.4), drift[1] * rnd.uniform(0.6, 1.4), rise * rnd.uniform(0.7, 1.2)))
            SP.key_loc(d, [(f, q), (f + life, top)], 'LINEAR')
            s0, s1 = size * rnd.uniform(0.35, 0.5), size * rnd.uniform(1.3, 2.0)
            SP.key_scale(d, [(f, s0), (f + life, s1)], 'LINEAR')
            SP.key_node(dm, 'V', [(f, 0.0), (f + 6, 0.9), (f + life * 0.6, 0.6), (f + life, 0.0)])
            SP.show(d, f, f + life)
            d.visible_shadow = False

    def burn(self, p, f0, f1, size=4.0, hot=(1.0, 0.5, 0.08), cool=(0.4, 0.05, 0.01), light=1.5e5):
        """A fire that keeps burning from f0 to f1: licking flames, a flickering light, black smoke."""
        rnd = random.Random(int(p.x * 5 + p.y * 3 + f0))
        p = Vector(p)
        for f in range(int(f0), int(f1), 6):
            q = p + Vector((rnd.uniform(-1, 1) * size * 0.4, rnd.uniform(-1, 1) * size * 0.4, size * 0.25))
            SP.boom(q, f, size * rnd.uniform(0.5, 0.85), hot=hot, cool=cool, life=rnd.uniform(0.5, 0.8),
                    follow=(rnd.uniform(-1, 1), rnd.uniform(-1, 1), size * 1.4))
        L = bpy.data.objects.new(SP._uid('FireL'), bpy.data.lights.new(SP._uid('FireL'), 'POINT'))
        SP.link(L)
        L.location = p + Vector((0, 0, size))
        L.data.color = hot
        L.data.shadow_soft_size = size * 0.6
        L.data.energy = 0
        L.data.keyframe_insert('energy', frame=max(1, int(f0) - 1))
        for f in range(int(f0), int(f1) + 1, 3):
            L.data.energy = light * rnd.uniform(0.55, 1.0)
            L.data.keyframe_insert('energy', frame=f)
        SP.lin(L.data)
        self.smoke(p + Vector((0, 0, size * 0.8)), f0, f1, size=size * 0.9)

    def kill(self, o, f, col, size=7.0, hide=False, burn_to=None):
        """Unit o is destroyed at frame f: blast in its faction's colour, debris, then it burns."""
        p = self.at(o, f) + Vector((0, 0, 1.5))
        hot = tuple(min(1.0, c + 0.35) for c in col)
        SP.boom(p, f, size, hot=hot, cool=tuple(c * 0.3 for c in col), life=1.0, light=4e5)
        SP.boom(p + Vector((0, 0, 1)), f + 2, size * 0.7, life=1.3)
        SP.shards(p, f, 18, col, 0.7, 26, seed=int(p.x * 11 + p.y) % 9973, life=1.2, strength=5.0)
        if hide:
            for ob in [o] + list(o.children_recursive):
                ob.hide_render = False
                ob.keyframe_insert('hide_render', frame=f)
                ob.hide_render = True
                ob.keyframe_insert('hide_render', frame=f + 1)
        else:
            self.lights_out([o], f, 8)
        if burn_to:
            self.burn(p - Vector((0, 0, 0.8)), f + 4, burn_to, size=size * 0.45)
        return p

    # ------------------------------------------------------------ the rift in the sky
    def rift(self, at, r, face, keys=None):
        """The Arcadian gate seen from the ground: a thin bright ring, fainter instrument rings round it,
        a dark mouth. Returns its root; keys [(frame, scale)] open, hold or fold it."""
        root = bpy.data.objects.new('SkyRift', None)
        SP.link(root)
        root.location = at
        d = (Vector(face) - Vector(at)).normalized()
        root.rotation_mode = 'QUATERNION'
        root.rotation_quaternion = d.to_track_quat('Z', 'Y')
        hot = SP.emit('SkyRiftLipM', (1.0, 0.86, 0.6), 14.0)
        dim = SP.emit('SkyRiftRingM', (1.0, 0.7, 0.3), 3.0)
        for i, (rr, w, m) in enumerate(((1.0, 0.018, hot), (1.16, 0.006, dim), (1.3, 0.004, dim), (1.52, 0.003, dim))):
            bpy.ops.mesh.primitive_torus_add(major_radius=rr, minor_radius=w, major_segments=96, minor_segments=6)
            t = bpy.context.active_object
            t.name = f'SkyRiftRing{i}'
            t.data.materials.append(m)
            t.parent = root
            t.visible_shadow = False
            if i:
                SP.key_rot(t, [(1, (0, 0, 0)), (self.END, (0, 0, (40 if i % 2 else -30)))], 'LINEAR')
        for i in range(24):                      # tick marks on the second ring
            a = i / 24 * 2 * math.pi
            tk = C.uv_sphere(f'SkyRiftTick{i}', 1.0, seg=(6, 3), mat=dim)
            tk.parent = root
            tk.location = (1.22 * math.cos(a), 1.22 * math.sin(a), 0)
            tk.rotation_euler = (0, 0, a)
            tk.scale = (0.05 if i % 6 else 0.1, 0.004, 0.004)
            tk.visible_shadow = False
        bpy.ops.mesh.primitive_circle_add(radius=0.995, vertices=96, fill_type='NGON')
        mouth = bpy.context.active_object
        mouth.name = 'SkyRiftMouth'
        mm = SP.emit('SkyRiftMouthM', (0.004, 0.002, 0.012), 1.0)
        mouth.data.materials.append(mm)
        mouth.parent = root
        mouth.location = (0, 0, 0.3)
        mouth.visible_shadow = False
        halo = C.uv_sphere('SkyRiftHalo', 1.0, seg=(24, 12), mat=SP.BP._halo_mat('SkyRiftHaloM', (1.0, 0.75, 0.4), 0.22))
        halo.parent = root
        halo.scale = (1.45, 1.45, 0.25)
        halo.visible_shadow = False
        root.scale = (r,) * 3
        if keys:
            SP.key_scale(root, [(f, r * s) for f, s in keys], 'BEZIER')
        self.rift_root = root
        self.rift_at = Vector(at)
        self.rift_r = r
        return root

    def pod_rain(self, f0, f1, n, spread=0.6, land=None, seed=7, speed=700.0, size=2.6):
        """Seed pods falling out of the rift as bright gold streaks with burning tails. land: (x0, x1, y0,
        y1) box they come down in. Each one flashes where it lands."""
        rnd = random.Random(seed)
        hm = SP.emit(SP._uid('PodHotM'), (1.0, 0.82, 0.5), 22.0)
        tm = SP.emit(SP._uid('PodTailM'), (1.0, 0.5, 0.12), 6.0)
        x0, x1, y0, y1 = land
        for i in range(n):
            f = rnd.randint(int(f0), int(f1))
            a = rnd.uniform(0, 6.3)
            src = self.rift_at + Vector((0, math.cos(a), math.sin(a))) * self.rift_r * spread * math.sqrt(rnd.random())
            x, y = rnd.uniform(x0, x1), rnd.uniform(y0, y1)
            dst = self.P(x, y)
            L = (dst - src).length
            fl = int(L / speed * FPS)
            head = C.uv_sphere(SP._uid('PodStreak'), 1.0, seg=(8, 5), mat=hm)
            tail = C.uv_sphere(SP._uid('PodTail'), 1.0, seg=(8, 5), mat=tm)
            q = GR.look_quat(dst - src)
            for o, sx, sw, back in ((head, 9.0, 2.2, 0.0), (tail, 46.0, 1.3, 44.0)):
                o.rotation_mode = 'QUATERNION'
                o.rotation_quaternion = q
                o.scale = (sx * size, sw * size, sw * size)
                off = (dst - src).normalized() * back * size
                SP.key_loc(o, [(f, src - off), (f + fl, dst - off)], 'LINEAR')
                SP.show(o, f, f + fl)
                o.visible_shadow = False
            if f + fl < self.END:
                SP.gold_boom(dst + Vector((0, 0, 3)), f + fl, 16.0 * size, life=0.9, light=3e5)

    # ------------------------------------------------------------ the Shard, already standing
    def standing_shard(self, x=0.0, y=0.0, glow=((1, 6.0),), k=SHARD_K):
        import shard_hd
        shard_hd.shard_hd('Shard', height=42.0)
        for nm in ('Shard_Ruins', 'Shard_Lightning'):
            o = bpy.data.objects.get(nm)
            if o:
                bpy.data.objects.remove(o)
        root = bpy.data.objects.new('ShardRoot', None)
        SP.link(root)
        for nm in ('Shard', 'Shard_Core', 'Shard_Splinters', 'Shard_Ribbons', 'Shard_Light'):
            o = bpy.data.objects.get(nm)
            if o:
                o.parent = root
        root.scale = (k,) * 3
        z0 = self.zat(x, y) - 5.5 * k
        root.location = (x, y, z0)
        SP.key_rot(root, [(1, (0, 0, 0)), (self.END, (0, 0, 12))], 'LINEAR')
        self.shard_root = root
        self.shard_tip = Vector((x, y, z0 + 52 * k))
        self.shard_mid = Vector((x, y, z0 + 26 * k))
        core = bpy.data.objects.get('Shard_Core')
        em = next(n for n in core.data.materials[0].node_tree.nodes if n.type == 'EMISSION')
        for f, s in glow:
            em.inputs[1].default_value = s
            em.inputs[1].keyframe_insert('default_value', frame=f)
        sl = bpy.data.objects.get('Shard_Light')
        if sl:
            for f, s in glow:
                sl.data.energy = 2.5e5 * s
                sl.data.keyframe_insert('energy', frame=f)
        SP.key_node(self.gmat, 'crackK', [(1, 1.6)])
        SP.key_node(self.gmat, 'sprX', [(1, x)], 'CONSTANT')
        SP.key_node(self.gmat, 'sprY', [(1, y)], 'CONSTANT')
        return root

    def pulse(self, f, x=0.0, y=0.0, reach=900.0, frames=22, k=1.3):
        """A violet ring racing out across the valley floor and through the crystals from (x, y)."""
        for m in [self.gmat] + ([self.cmat] if hasattr(self, 'cmat') else []):
            for name, ks, it in (('ringX', [(f - 1, x)], 'CONSTANT'), ('ringY', [(f - 1, y)], 'CONSTANT'),
                                 ('ringR', [(f - 1, -999.0), (f, 0.0), (f + frames, reach), (f + frames + 1, -999.0)], 'LINEAR'),
                                 ('ringK', [(f - 1, k), (f + frames, 0.3)], 'LINEAR')):
                SP.key_node(m, name, ks, it)

    def bolt(self, src, tgt, f, seed, width=0.9, hold=3):
        import shard_fx
        for o in shard_fx.lightning(Vector(src), Vector(tgt), seed=seed, width=width, name=SP._uid('CutBolt')):
            SP.show(o, f, f + hold)
        L = bpy.data.objects.new(SP._uid('BoltL'), bpy.data.lights.new(SP._uid('BoltL'), 'POINT'))
        SP.link(L)
        L.location = Vector(tgt) + Vector((0, 0, 4))
        L.data.color = (0.7, 0.45, 1.0)
        L.data.shadow_soft_size = 3
        for ff, e in ((1, 0), (f - 1, 0), (f, 2e6), (f + hold, 6e5), (f + hold + 6, 0)):
            L.data.energy = e
            L.data.keyframe_insert('energy', frame=ff)
        SP.lin(L.data)

    def crust(self, o, f, size=4.0, seed=1):
        """Violet crystal growing over unit o from frame f (it is the Shard's kill)."""
        import new_pieces as NP
        if not hasattr(self, '_crust_m'):
            self._crust_m = NP.crystal_mat()
        t = self.ctmpl[seed % len(self.ctmpl)]
        c = bpy.data.objects.new(SP._uid('Crust'), t.data)
        SP.link(c)
        if c.material_slots:
            c.material_slots[0].link = 'OBJECT'
            c.material_slots[0].material = self._crust_m
        c.parent = o
        c.location = (0, 0, 0.4)
        c.rotation_euler = (0, 0, seed * 1.7)
        s = size / max(o.scale.x, 1e-3)
        SP.key_scale(c, [(f, 0.05), (f + 8, s)], 'BEZIER')
        SP.show(c, f, self.END)
        return c
