"""Xylos round 2: all hovering, Wraith-derived, no treads/turrets/gun barrels. Emitter prongs instead.
Run: bpyenv/bin/python xylos2.py <out_dir>
"""
import math
import os
import random
import sys

import bpy
import bmesh
from mathutils import Vector

src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'xylos.py')).read()
src = src.rsplit('\nmain()', 1)[0]
exec(src)  # helpers: mat, mats, block, cyl, sphere, bvh_of, project_veins, grow, planes, stage, tri_count...


def calm_paths(rng, start, direction, length, steps, branch_p, depth=0):
    """Smoother veins than round 1: small turns, few branches."""
    pts = [start]
    ang = math.atan2(direction[1], direction[0])
    p = Vector(start)
    out = []
    seg = length / steps
    for i in range(steps):
        ang += rng.uniform(-0.22, 0.22)
        p = p + Vector((math.cos(ang), math.sin(ang))) * seg
        pts.append(p.copy())
        if depth < 1 and i > 1 and rng.random() < branch_p:
            side = rng.choice((-1, 1))
            nd = (math.cos(ang + side * 0.7), math.sin(ang + side * 0.7))
            out += calm_paths(rng, p.copy(), nd, length * 0.4, max(3, steps // 3), 0, depth + 1)
    return [(pts, depth)] + out


globals()['vein_paths'] = calm_paths


def prong(name, x, y, z, length, r, M, tip=True):
    """A forward emitter spike with a glowing tip instead of a gun barrel."""
    if 'prong' not in M:
        M['prong'] = mat('prong', (0.25, 0.1, 0.45), 0.4, 0.35, (0.4, 0.05, 0.9), 0.9)
    p = cyl(name, r * 1.6, length, (x, y, z), M['prong'], verts=5, r2=r * 0.3)
    if tip:
        sphere(name + 'tip', r * 0.75, (x + length / 2, y, z), M['core'], sub=1)
    return p


def thrusters(M, spots, z=0.62, r=0.22):
    for (x, y) in spots:
        cyl('pad', r, 0.1, (x, y, z + 0.06), M['hull'], verts=6, axis='Z')
        cyl('jet', r * 0.75, 0.03, (x, y, z), M['core'], verts=6, axis='Z')


def tilt(ob, pitch=0.0, roll=0.0):
    ob.rotation_euler.x += roll
    ob.rotation_euler.y += pitch
    return ob


def bipyramid(name, r, up, down, loc, m, seg=5):
    bm = bmesh.new()
    top = bm.verts.new((0, 0, up))
    bot = bm.verts.new((0, 0, -down))
    ring = [bm.verts.new((r * math.cos(a), r * math.sin(a), 0)) for a in (2 * math.pi * i / seg for i in range(seg))]
    for i in range(seg):
        a, b = ring[i], ring[(i + 1) % seg]
        bm.faces.new((a, b, top))
        bm.faces.new((b, a, bot))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    ob.location = loc
    ob.data.materials.append(m)
    return ob


def ring(name, R, r, loc, m, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_torus_add(major_radius=R, minor_radius=r, major_segments=14, minor_segments=4, location=loc, rotation=rot)
    ob = bpy.context.active_object
    ob.name = name
    ob.data.materials.append(m)
    return ob


# ---------------------------------------------------------------- units
def build_wraith2(M, rng):
    """Refined Wraith: the blade hull David liked, guns replaced by twin emitter prongs, cleaner veins."""
    hull = block('hull', (2.6, 1.15, 0.32), (0, 0, 0.98), M['hull'], taper_top=(0.65, 0.55), wedge=0.5, bevel=0.07)
    keel = block('keel', (1.7, 0.45, 0.26), (-0.15, 0, 0.72), M['plate'], taper_top=(1.15, 1.4), bevel=0.04)
    fin = block('fin', (1.3, 0.08, 0.5), (-0.6, 0, 1.33), M['plate'], taper_top=(0.35, 1), wedge=0.4, bevel=0.02)
    for s in (1, -1):
        w = block('wing', (1.2, 0.5, 0.08), (-0.35, s * 0.8, 0.95), M['hull'], taper_top=(0.6, 0.6), wedge=0.3, bevel=0.02)
        w.rotation_euler.x = s * 0.25
        prong('prong', 1.35, s * 0.3, 0.95, 1.1, 0.09, M)
    thrusters(M, [(0.7, 0.5), (0.7, -0.5), (-0.8, 0.5), (-0.8, -0.5)])
    sphere('core', 0.16, (0.15, 0, 1.2), M['core'])
    bvh = bvh_of([hull, fin, keel])
    project_veins(bvh, grow(rng, 3, lambda i: (0.05, 0.3 + i * 0.2), lambda i: (1, 0), 0.95, 10, 0.35),
                  top_plane((-1.3, 1.3), (-0.6, 0.6), 3), 0.08, M['vein'], 'vt')
    for s in (1, -1):
        project_veins(bvh, grow(rng, 1, lambda i: (0.05, 0.5), lambda i: (1, 0), 0.9, 9, 0.3),
                      side_plane(s, 3, (-1.3, 1.25), (0.8, 1.1)), 0.07, M['vein'], f'vs{s}')
    return 'xylos2_wraith', 'Raider (light)'


def build_manta(M, rng):
    """Wide flat ray shape that glides low; prongs at the wing tips, core in the middle."""
    body = bipyramid('body', 1.0, 0.32, 0.14, (0, 0, 0.95), M['hull'], seg=4)
    body.scale = (1.25, 1.7, 1.0)
    body.rotation_euler.z = math.pi / 4
    body.scale = (1.3, 1.3, 1.0)
    for v in body.data.vertices:
        v.co.x *= 1.0
    bm = bmesh.new(); bm.from_mesh(body.data)
    for v in bm.verts:
        # stretch into a ray: wide span (Y), short chord (X)
        x, y = v.co.x, v.co.y
        c, s_ = math.cos(math.pi / 4), math.sin(math.pi / 4)
        X, Y = x * c - y * s_, x * s_ + y * c
        X *= 1.05; Y *= 1.6
        v.co.x, v.co.y = X * c + Y * s_, -X * s_ + Y * c
    bm.to_mesh(body.data); bm.free()
    spine = block('spine', (1.8, 0.4, 0.22), (-0.1, 0, 1.1), M['plate'], taper_top=(0.5, 0.5), wedge=0.3, bevel=0.03)
    tail = block('tail', (1.6, 0.18, 0.12), (-1.6, 0, 0.92), M['hull'], taper_top=(0.5, 0.6), bevel=0.02)
    for s in (1, -1):
        prong('prong', 0.75, s * 0.55, 0.92, 1.0, 0.08, M)
    thrusters(M, [(0.4, 0.9), (0.4, -0.9), (-0.6, 0.0)], z=0.62, r=0.25)
    sphere('core', 0.18, (0.1, 0, 1.3), M['core'])
    bvh = bvh_of([body, spine])
    # veins fan out from the core toward the wing edges
    project_veins(bvh, grow(rng, 6, lambda i: (0.55, 0.5), lambda i: (math.cos(1.2 + i * 0.75), math.sin(1.2 + i * 0.75)), 0.55, 9, 0.3),
                  top_plane((-1.3, 1.3), (-2.0, 2.0), 3), 0.08, M['vein'], 'vt')
    return 'xylos2_manta', 'Gunship (medium)'


def build_spire(M, rng):
    """Hovering crystal spire for artillery: a tilted bipyramid inside a spinning ring."""
    body = bipyramid('crystal', 0.55, 1.4, 0.7, (0, 0, 1.55), M['plate'], seg=5)
    tilt(body, pitch=0.35)
    shard_l = bipyramid('shard', 0.18, 0.6, 0.3, (-0.2, 0.62, 1.2), M['plate'], seg=4)
    tilt(shard_l, roll=-0.5)
    shard_r = bipyramid('shard', 0.18, 0.6, 0.3, (-0.2, -0.62, 1.2), M['plate'], seg=4)
    tilt(shard_r, roll=0.5)
    ring('ring', 0.95, 0.06, (0, 0, 1.4), M['vein'], rot=(0.25, 0.35, 0))
    base = block('base', (0.9, 0.9, 0.2), (0, 0, 0.75), M['hull'], taper_top=(0.6, 0.6), bevel=0.05)
    thrusters(M, [(0.0, 0.0)], z=0.6, r=0.35)
    sphere('core', 0.2, (0.45, 0, 2.55), M['core'])
    bpy.context.view_layer.update()
    mw = body.matrix_world
    me = body.data
    top = me.vertices[0].co; bot = me.vertices[1].co
    for k, v in enumerate(me.vertices[2:]):
        for end in (top, bot):
            cu = bpy.data.curves.new(f'edge{k}', 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = 0.05; cu.bevel_resolution = 0
            sp = cu.splines.new('POLY'); sp.points.add(1)
            a = mw @ v.co; b = mw @ (v.co * 0.15 + end * 0.85)
            sp.points[0].co = (*a, 1); sp.points[1].co = (*b, 1)
            ob = bpy.data.objects.new(f'edge{k}', cu); bpy.context.collection.objects.link(ob); ob.data.materials.append(M['vein'])
    return 'xylos2_spire', 'Artillery'


def build_talon(M, rng):
    """Heavy: two Wraith blades side by side, bridged by a big core; long prongs forward."""
    hulls = []
    for s in (1, -1):
        h = block('blade', (2.8, 0.6, 0.34), (0, s * 0.75, 1.0), M['hull'], taper_top=(0.6, 0.5), wedge=0.55, bevel=0.06)
        hulls.append(h)
        hulls.append(block('fin', (1.1, 0.07, 0.42), (-0.7, s * 0.75, 1.32), M['plate'], taper_top=(0.35, 1), wedge=0.3, bevel=0.02))
        prong('prong', 1.55, s * 0.75, 1.0, 1.4, 0.11, M)
        thrusters(M, [(0.8, s * 0.75), (-0.9, s * 0.75)], z=0.66, r=0.24)
    bridge = block('bridge', (1.0, 1.0, 0.22), (-0.2, 0, 1.08), M['plate'], taper_top=(0.7, 0.9), bevel=0.04)
    hulls.append(bridge)
    sphere('core', 0.22, (-0.2, 0, 1.32), M['core'], sub=1)
    cage = ring('cage', 0.42, 0.05, (-0.2, 0, 1.32), M['hull'], rot=(math.pi / 2, 0, 0))
    bvh = bvh_of(hulls)
    for s in (1, -1):
        project_veins(bvh, grow(rng, 2, lambda i: (0.02, 0.5 + s * (0.33 + 0.04 * i)), lambda i: (1, 0), 0.95, 11, 0.3),
                      top_plane((-1.4, 1.4), (-1.1, 1.1), 3), 0.09, M['vein'], f'vt{s}')
        project_veins(bvh, grow(rng, 1, lambda i: (0.05, 0.5), lambda i: (1, 0), 0.9, 9, 0.3),
                      side_plane(s, 3, (-1.4, 1.3), (0.85, 1.12)), 0.08, M['vein'], f'vs{s}')
    return 'xylos2_talon', 'Heavy'


def main2():
    import json
    stats = []
    for i, fn in enumerate((build_wraith2, build_manta, build_spire, build_talon)):
        reset()
        rng = random.Random(11 + i * 17)
        M = mats()
        name, role = fn(M, rng)
        to_mesh_all()
        tris = tri_count()
        bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, name + '.glb'), export_format='GLB')
        stage(False)
        bpy.context.scene.render.filepath = os.path.join(OUT, name + '_34.png')
        bpy.ops.render.render(write_still=True)
        for ob in list(bpy.data.objects):
            if ob.type in ('CAMERA', 'LIGHT') or ob.name.startswith('Plane'):
                bpy.data.objects.remove(ob)
        stage(True)
        bpy.context.scene.render.filepath = os.path.join(OUT, name + '_game.png')
        bpy.ops.render.render(write_still=True)
        stats.append({'name': name, 'role': role, 'tris': tris})
        print('DONE', name, tris, flush=True)
    json.dump(stats, open(os.path.join(OUT, 'stats2.json'), 'w'), indent=1)


main2()
