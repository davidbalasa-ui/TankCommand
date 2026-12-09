"""Xylos example tanks (Fun edition look test): low-poly dark hulls, massive purple glowing veins.
Run: bpyenv/bin/python xylos.py <out_dir>
Writes <name>.glb, <name>_34.png, <name>_game.png and stats.json.
"""
import json
import math
import os
import random
import sys

import bpy
import bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree

OUT = sys.argv[-1]
os.makedirs(OUT, exist_ok=True)


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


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


def mats():
    return {
        'hull': mat('hull', (0.06, 0.045, 0.09), 0.55, 0.42),
        'plate': mat('plate', (0.09, 0.07, 0.13), 0.6, 0.45),
        'tread': mat('tread', (0.02, 0.02, 0.025), 0.2, 0.8),
        'vein': mat('vein', (0.35, 0.02, 0.8), 0.0, 0.3, (0.42, 0.02, 1.0), 2.0),
        'core': mat('core', (0.9, 0.6, 1.0), 0.0, 0.2, (0.6, 0.15, 1.0), 6.0),
    }


def block(name, size, loc, m, taper_top=(1, 1), wedge=0.0, bevel=0.06, rot=0.0):
    """A chamfered box; taper_top scales the top face (x, y); wedge pulls the front-top edge back."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= size[0]
        v.co.y *= size[1]
        v.co.z *= size[2]
        if v.co.z > 0:
            v.co.x *= taper_top[0]
            v.co.y *= taper_top[1]
            if v.co.x > 0:
                v.co.x -= wedge
    if bevel:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=1, affect='EDGES')
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    ob.location = loc
    ob.rotation_euler.z = rot
    ob.data.materials.append(m)
    return ob


def cyl(name, r, depth, loc, m, verts=8, axis='X', r2=None):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=verts, radius1=r, radius2=r2 if r2 else r, depth=depth)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    ob.location = loc
    if axis == 'X':
        ob.rotation_euler.y = math.pi / 2
    elif axis == 'Y':
        ob.rotation_euler.x = math.pi / 2
    ob.data.materials.append(m)
    return ob


def sphere(name, r, loc, m, sub=1):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=r)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    ob.location = loc
    ob.data.materials.append(m)
    return ob


def bvh_of(objs):
    bpy.context.view_layer.update()
    bm = bmesh.new()
    for ob in objs:
        tmp = bmesh.new()
        tmp.from_mesh(ob.data)
        tmp.transform(ob.matrix_world)
        me = bpy.data.meshes.new('tmp')
        tmp.to_mesh(me)
        bm.from_mesh(me)
        tmp.free()
    return BVHTree.FromBMesh(bm)


def vein_paths(rng, start, direction, length, steps, branch_p, depth=0):
    """A wandering polyline in the plane; returns a list of polylines (lists of 2D points)."""
    pts = [start]
    ang = math.atan2(direction[1], direction[0])
    p = Vector(start)
    out = []
    seg = length / steps
    for i in range(steps):
        ang += rng.uniform(-0.55, 0.55)
        p = p + Vector((math.cos(ang), math.sin(ang))) * seg
        pts.append(p.copy())
        if depth < 2 and rng.random() < branch_p:
            side = rng.choice((-1, 1))
            nd = (math.cos(ang + side * 0.9), math.sin(ang + side * 0.9))
            out += vein_paths(rng, p.copy(), nd, length * 0.5, max(3, steps // 2), branch_p * 0.6, depth + 1)
    return [(pts, depth)] + out


def project_veins(bvh, paths2d, plane, thickness, m, name):
    """plane: function (u, v) -> (origin Vector, ray direction Vector). Builds a beveled curve per path."""
    obs = []
    for k, (pts, depth) in enumerate(paths2d):
        hits = []
        for (u, v) in pts:
            o, d = plane(u, v)
            loc, nrm, _, _ = bvh.ray_cast(o, d)
            if loc is None:
                break
            hits.append(loc + nrm * thickness * 0.35)
        if len(hits) < 2:
            continue
        cu = bpy.data.curves.new(f'{name}{k}', 'CURVE')
        cu.dimensions = '3D'
        cu.resolution_u = 1
        cu.bevel_depth = 1.35 * thickness * (1.0 if depth == 0 else 0.62 if depth == 1 else 0.42)
        cu.bevel_resolution = 0
        sp = cu.splines.new('POLY')
        sp.points.add(len(hits) - 1)
        for i, h in enumerate(hits):
            sp.points[i].co = (*h, 1)
            # taper the vein toward its tip
            sp.points[i].radius = 1.0 - 0.55 * (i / max(1, len(hits) - 1))
        ob = bpy.data.objects.new(f'{name}{k}', cu)
        bpy.context.collection.objects.link(ob)
        ob.data.materials.append(m)
        obs.append(ob)
    return obs


def to_mesh_all():
    bpy.ops.object.select_all(action='DESELECT')
    for ob in list(bpy.data.objects):
        if ob.type == 'CURVE':
            bpy.context.view_layer.objects.active = ob
            ob.select_set(True)
    if bpy.context.selected_objects:
        bpy.ops.object.convert(target='MESH')


def tri_count():
    n = 0
    dg = bpy.context.evaluated_depsgraph_get()
    for ob in bpy.data.objects:
        if ob.type == 'MESH':
            me = ob.evaluated_get(dg).to_mesh()
            me.calc_loop_triangles()
            n += len(me.loop_triangles)
    return n


def treads(M, length, x0, y, z, h, w):
    """Low-poly tread pod with glowing slits."""
    obs = [block('tread', (length, w, h), (x0, y, z), M['tread'], taper_top=(0.92, 1), bevel=0.12)]
    for i in range(4):
        x = x0 - length * 0.35 + i * length * 0.233
        obs.append(block('slit', (0.08, w * 1.02, h * 0.25), (x, y, z), M['vein'], bevel=0))
    return obs


def side_plane(y_sign, y_far, x_span, z_span):
    def f(u, v):
        x = x_span[0] + (x_span[1] - x_span[0]) * u
        z = z_span[0] + (z_span[1] - z_span[0]) * v
        return Vector((x, y_sign * y_far, z)), Vector((0, -y_sign, 0))
    return f


def top_plane(x_span, y_span, z_top):
    def f(u, v):
        return Vector((x_span[0] + (x_span[1] - x_span[0]) * u, y_span[0] + (y_span[1] - y_span[0]) * v, z_top)), Vector((0, 0, -1))
    return f


def norm_paths(paths):
    return [([(min(max(p.x, 0.0), 1.0), min(max(p.y, 0.0), 1.0)) for p in pts], d) for pts, d in paths]


def grow(rng, n, start_fn, dir_fn, length, steps, branch):
    out = []
    for i in range(n):
        out += vein_paths(rng, Vector(start_fn(i)), dir_fn(i), length, steps, branch)
    return norm_paths(out)


# ---------------------------------------------------------------- tanks
def build_shard(M, rng):
    """Light tank: wedge hull, single long lance barrel, core in the turret."""
    hull = block('hull', (2.2, 1.0, 0.36), (0, 0, 0.55), M['hull'], taper_top=(0.8, 0.72), wedge=0.25, bevel=0.07)
    deck = block('deck', (1.2, 0.62, 0.12), (-0.25, 0, 0.8), M['plate'], taper_top=(0.85, 0.8), bevel=0.04)
    tr = treads(M, 2.3, 0, 0.62, 0.32, 0.38, 0.32) + treads(M, 2.3, 0, -0.62, 0.32, 0.38, 0.32)
    tur = block('turret', (0.95, 0.66, 0.3), (-0.15, 0, 1.0), M['hull'], taper_top=(0.7, 0.7), wedge=0.12, bevel=0.06)
    bar = cyl('barrel', 0.07, 1.6, (1.05, 0, 1.02), M['plate'], verts=6)
    muz = cyl('muzzle', 0.11, 0.18, (1.85, 0, 1.02), M['hull'], verts=6)
    ring = cyl('ring', 0.1, 0.06, (1.55, 0, 1.02), M['vein'], verts=6)
    core = sphere('core', 0.15, (-0.15, 0, 1.17), M['core'])
    bvh = bvh_of([hull, deck, tur])
    v = []
    v += project_veins(bvh, grow(rng, 3, lambda i: (0.15, 0.25 + i * 0.25), lambda i: (1, rng.uniform(-0.3, 0.3)), 0.75, 7, 0.35),
                       top_plane((-1.0, 1.0), (-0.45, 0.45), 3), 0.07, M['vein'], 'vt')
    for s in (1, -1):
        v += project_veins(bvh, grow(rng, 2, lambda i: (0.05, 0.3 + i * 0.4), lambda i: (1, rng.uniform(-0.2, 0.2)), 0.9, 7, 0.4),
                           side_plane(s, 3, (-1.1, 1.0), (0.4, 0.75)), 0.07, M['vein'], f'vs{s}')
    return 'xylos_shard', 'Light tank'


def build_maw(M, rng):
    """Heavy tank: broad hull, twin barrels, big exposed core with veins radiating out."""
    hull = block('hull', (2.8, 1.6, 0.5), (0, 0, 0.7), M['hull'], taper_top=(0.82, 0.78), wedge=0.3, bevel=0.1)
    skirt_l = block('skirt', (2.6, 0.18, 0.42), (0, 0.98, 0.5), M['plate'], taper_top=(0.95, 0.7), bevel=0.04)
    skirt_r = block('skirt', (2.6, 0.18, 0.42), (0, -0.98, 0.5), M['plate'], taper_top=(0.95, 0.7), bevel=0.04)
    tr = treads(M, 2.9, 0, 0.82, 0.36, 0.44, 0.38) + treads(M, 2.9, 0, -0.82, 0.36, 0.44, 0.38)
    tur = block('turret', (1.5, 1.1, 0.42), (-0.25, 0, 1.2), M['hull'], taper_top=(0.72, 0.72), wedge=0.15, bevel=0.08)
    mant = block('mantlet', (0.3, 0.7, 0.3), (0.55, 0, 1.2), M['plate'], bevel=0.05)
    for s in (0.2, -0.2):
        cyl('barrel', 0.085, 1.9, (1.6, s, 1.22), M['plate'], verts=6)
        cyl('muzzle', 0.13, 0.22, (2.5, s, 1.22), M['hull'], verts=6)
        cyl('ring', 0.115, 0.07, (2.15, s, 1.22), M['vein'], verts=6)
    core = sphere('core', 0.26, (-0.35, 0, 1.44), M['core'], sub=1)
    cage = block('cage', (0.5, 0.5, 0.12), (-0.35, 0, 1.43), M['hull'], bevel=0.03)
    bvh = bvh_of([hull, tur, skirt_l, skirt_r])
    v = []
    # veins radiate from the core over turret and hull deck
    v += project_veins(bvh, grow(rng, 6, lambda i: (0.36, 0.5), lambda i: (math.cos(i * 1.05), math.sin(i * 1.05)), 0.7, 8, 0.45),
                       top_plane((-1.5, 1.5), (-0.85, 0.85), 4), 0.1, M['vein'], 'vt')
    for s in (1, -1):
        v += project_veins(bvh, grow(rng, 3, lambda i: (0.0, 0.2 + i * 0.3), lambda i: (1, rng.uniform(-0.25, 0.25)), 1.0, 9, 0.45),
                           side_plane(s, 3, (-1.35, 1.3), (0.35, 0.9)), 0.1, M['vein'], f'vs{s}')
    return 'xylos_maw', 'Heavy tank'


def build_wraith(M, rng):
    """Hover tank: no treads, blade hull floating on glowing thruster pads, spine of veins."""
    hull = block('hull', (2.5, 1.2, 0.34), (0, 0, 0.95), M['hull'], taper_top=(0.7, 0.6), wedge=0.45, bevel=0.07)
    keel = block('keel', (1.8, 0.5, 0.28), (-0.1, 0, 0.7), M['plate'], taper_top=(1.1, 1.3), bevel=0.04)
    for x in (0.75, -0.75):
        for y in (0.55, -0.55):
            cyl('pad', 0.28, 0.12, (x, y, 0.72), M['hull'], verts=8, axis='Z')
            cyl('jet', 0.2, 0.04, (x, y, 0.65), M['core'], verts=8, axis='Z')
    fin = block('fin', (1.2, 0.08, 0.45), (-0.55, 0, 1.3), M['plate'], taper_top=(0.4, 1), wedge=0.35, bevel=0.02)
    tur = block('turret', (0.8, 0.5, 0.22), (0.25, 0, 1.2), M['hull'], taper_top=(0.6, 0.7), wedge=0.15, bevel=0.04)
    cyl('barrel', 0.06, 1.2, (1.15, 0.12, 1.2), M['plate'], verts=6)
    cyl('barrel', 0.06, 1.2, (1.15, -0.12, 1.2), M['plate'], verts=6)
    core = sphere('core', 0.13, (0.1, 0, 1.33), M['core'])
    bvh = bvh_of([hull, fin, tur])
    v = []
    v += project_veins(bvh, grow(rng, 2, lambda i: (0.02, 0.45 + i * 0.1), lambda i: (1, 0), 1.0, 10, 0.55),
                       top_plane((-1.3, 1.3), (-0.6, 0.6), 3), 0.08, M['vein'], 'vt')
    for s in (1, -1):
        v += project_veins(bvh, grow(rng, 2, lambda i: (0.05, 0.3 + i * 0.4), lambda i: (1, 0.1 * s), 0.9, 8, 0.4),
                           side_plane(s, 3, (-1.25, 1.2), (0.8, 1.1)), 0.07, M['vein'], f'vs{s}')
    return 'xylos_wraith', 'Hover tank'


def stage(game=False):
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'
    sc.cycles.samples = 48 if not game else 24
    sc.cycles.use_denoising = True
    sc.render.resolution_x, sc.render.resolution_y = (1000, 720) if not game else (320, 240)
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'AgX - Punchy'
    w = bpy.data.worlds.new('w')
    sc.world = w
    w.use_nodes = True
    w.node_tree.nodes['Background'].inputs['Color'].default_value = (0.012, 0.01, 0.02, 1)
    w.node_tree.nodes['Background'].inputs['Strength'].default_value = 1.0
    gm = mat('ground', (0.045, 0.04, 0.055), 0.0, 0.85)
    bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 0, 0))
    bpy.context.active_object.data.materials.append(gm)
    key = bpy.data.lights.new('key', 'SUN')
    key.energy = 3.5
    key.color = (0.85, 0.85, 1.0)
    ko = bpy.data.objects.new('key', key)
    ko.rotation_euler = (math.radians(50), 0, math.radians(-35))
    bpy.context.collection.objects.link(ko)
    rim = bpy.data.lights.new('rim', 'SUN')
    rim.energy = 1.2
    rim.color = (0.7, 0.55, 1.0)
    ro = bpy.data.objects.new('rim', rim)
    ro.rotation_euler = (math.radians(60), 0, math.radians(150))
    bpy.context.collection.objects.link(ro)
    cam = bpy.data.cameras.new('cam')
    co = bpy.data.objects.new('cam', cam)
    bpy.context.collection.objects.link(co)
    sc.camera = co
    if game:
        cam.lens = 50
        co.location = (9, -9, 13)
    else:
        cam.lens = 55
        co.location = (6.2, -6.4, 3.6)
    target = Vector((0.2, 0, 0.8))
    d = target - co.location
    co.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()


def main():
    stats = []
    for i, fn in enumerate((build_shard, build_maw, build_wraith)):
        reset()
        rng = random.Random(7 + i * 13)
        M = mats()
        name, role = fn(M, rng)
        to_mesh_all()
        tris = tri_count()
        # export the tank alone
        bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, name + '.glb'), export_format='GLB', use_selection=False)
        stage(False)
        bpy.context.scene.render.filepath = os.path.join(OUT, name + '_34.png')
        bpy.ops.render.render(write_still=True)
        # game-distance view: same scene, far camera, small frame
        for ob in list(bpy.data.objects):
            if ob.type in ('CAMERA', 'LIGHT') or ob.name.startswith('Plane'):
                bpy.data.objects.remove(ob)
        stage(True)
        bpy.context.scene.render.filepath = os.path.join(OUT, name + '_game.png')
        bpy.ops.render.render(write_still=True)
        stats.append({'name': name, 'role': role, 'tris': tris})
        print('DONE', name, tris, flush=True)
    json.dump(stats, open(os.path.join(OUT, 'stats.json'), 'w'), indent=1)


main()
