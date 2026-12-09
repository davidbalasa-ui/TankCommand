import bpy, glob, math, sys, mathutils
bpy.ops.wm.read_factory_settings(use_empty=True)
files = sorted(glob.glob('game/*.glb'))
for i, f in enumerate(files):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=f)
    new = [o for o in bpy.data.objects if o not in before]
    roots = [o for o in new if o.parent is None]
    # normalise size like the game
    pts = [o.matrix_world @ mathutils.Vector(c) for o in new if o.type == 'MESH' for c in o.bound_box]
    xs=[p.x for p in pts]; ys=[p.y for p in pts]
    s = 2.0 / max(max(xs)-min(xs), max(ys)-min(ys))
    for r in roots:
        r.scale = (s, s, s)
        r.location = ((i % 7) * 3.0, -(i // 7) * 3.0, 0)
sc = bpy.context.scene
sc.render.engine = 'CYCLES'; sc.cycles.samples = 16; sc.cycles.device='CPU'
sc.render.resolution_x, sc.render.resolution_y = 1600, 1000
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes=True; w.node_tree.nodes['Background'].inputs[0].default_value=(0.05,0.05,0.06,1)
sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun','SUN')); sun.data.energy=3; sun.rotation_euler=(0.7,0.2,0.8); sc.collection.objects.link(sun)
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera=cam
cam.data.type='ORTHO'; cam.data.ortho_scale=22
cam.location=(9, -14, 14); cam.rotation_euler=(math.radians(50),0,0)
sc.render.filepath='glbsheet.png'; bpy.ops.render.render(write_still=True)
print(files)
