import bpy, math, sys
from mathutils import Vector
out = sys.argv[-1]
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene

def mat(name, color, metal=0.6, rough=0.45):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = rough
    return m

def camo(name):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    n = nt.nodes.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = 3.5; n.inputs["Detail"].default_value = 6
    r = nt.nodes.new("ShaderNodeValToRGB")
    r.color_ramp.elements[0].position = 0.45; r.color_ramp.elements[0].color = (0.035,0.045,0.025,1)
    r.color_ramp.elements[1].position = 0.55; r.color_ramp.elements[1].color = (0.09,0.10,0.05,1)
    nt.links.new(n.outputs["Fac"], r.inputs["Fac"]); nt.links.new(r.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Metallic"].default_value = 0.35; b.inputs["Roughness"].default_value = 0.55
    bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.08
    n2 = nt.nodes.new("ShaderNodeTexNoise"); n2.inputs["Scale"].default_value = 60
    nt.links.new(n2.outputs["Fac"], bump.inputs["Height"]); nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m

HULL = camo("Hull"); DARK = mat("Gunmetal",(0.05,0.05,0.055),0.8,0.4)
TRACK = mat("Track",(0.03,0.03,0.03),0.5,0.75); GLOW = mat("Glow",(0.1,0.7,1.0),0,0.3)
GLOW.node_tree.nodes["Principled BSDF"].inputs["Emission Color"].default_value=(0.1,0.7,1.0,1)
GLOW.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value=6

def bevel(o, w=0.05, seg=3):
    m = o.modifiers.new("Bevel","BEVEL"); m.width=w; m.segments=seg; m.limit_method='ANGLE'
    bpy.context.view_layer.objects.active=o; bpy.ops.object.shade_smooth_by_angle()

def box(name, loc, scale, m, bw=0.05):
    bpy.ops.mesh.primitive_cube_add(location=loc); o=bpy.context.object; o.name=name
    o.scale=scale; bpy.ops.object.transform_apply(scale=True); o.data.materials.append(m); bevel(o,bw); return o

def cyl(name, loc, r, d, m, rot=(0,0,0), v=32, bw=0.02):
    bpy.ops.mesh.primitive_cylinder_add(vertices=v, radius=r, depth=d, location=loc, rotation=rot)
    o=bpy.context.object; o.name=name; o.data.materials.append(m); bevel(o,bw); return o

# Hull: lower box + sloped glacis via vertex edit
h = box("Hull",(0,0,0.75),(2.3,1.25,0.35),HULL,0.06)
for v in h.data.vertices:
    if v.co.x>0 and v.co.z>0: v.co.x -= 0.9
    if v.co.x<0 and v.co.z>0: v.co.x += 0.2
box("Deck",(-0.2,0,1.12),(1.5,1.05,0.06),HULL,0.03)
# side skirts
for s in (-1,1):
    sk = box("Skirt",(0,s*1.32,0.72),(2.2,0.06,0.28),HULL,0.03)
    # tracks
    box("TrackBand",(0,s*1.0,0.42),(2.15,0.32,0.32),TRACK,0.25)
    for i in range(6):
        cyl("Wheel",(-1.6+i*0.64,s*1.0,0.40),0.27,0.5,DARK,rot=(math.pi/2,0,0))
    for x in (-2.0,2.0):
        cyl("Sprocket",(x,s*1.0,0.55),0.22,0.55,DARK,rot=(math.pi/2,0,0),v=12)
# turret
t = box("Turret",(-0.3,0,1.45),(1.05,0.85,0.3),HULL,0.08)
for v in t.data.vertices:
    if v.co.x>0: v.co.y *= 0.72
    if v.co.z>0: v.co.x *= 0.88
cyl("Mantlet",(0.75,0,1.45),0.28,0.5,DARK,rot=(math.pi/2,0,0))
cyl("Barrel",(2.25,0,1.48),0.09,3.0,DARK,rot=(0,math.pi/2,0))
cyl("Brake",(3.8,0,1.48),0.14,0.35,DARK,rot=(0,math.pi/2,0),v=8)
cyl("Hatch",(-0.6,0.35,1.78),0.24,0.08,HULL)
box("Sensor",(-0.9,-0.45,1.85),(0.15,0.15,0.12),DARK,0.02)
box("Lens",(-0.75,-0.45,1.86),(0.02,0.1,0.06),GLOW,0.005)
box("Rack",(-1.3,0,1.5),(0.06,0.8,0.22),DARK,0.02)
for s in (-1,1): box("Light",(1.85,s*0.9,0.95),(0.03,0.12,0.05),GLOW,0.005)
cyl("Antenna",(-1.1,0.55,2.4),0.012,1.4,DARK,v=6)

# ground
bpy.ops.mesh.primitive_plane_add(size=60); g=bpy.context.object
gm = mat("Ground",(0.12,0.09,0.065),0,0.95); g.data.materials.append(gm)
gn=gm.node_tree; nz=gn.nodes.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value=4
bp=gn.nodes.new("ShaderNodeBump"); bp.inputs["Strength"].default_value=0.4
gn.links.new(nz.outputs["Fac"],bp.inputs["Height"]); gn.links.new(bp.outputs["Normal"],gn.nodes["Principled BSDF"].inputs["Normal"])

# lighting
bpy.ops.object.light_add(type='SUN', rotation=(math.radians(50),0,math.radians(35))); s=bpy.context.object
s.data.energy=3.2; s.data.angle=math.radians(3)
w=bpy.data.worlds.new("W"); sc.world=w; w.use_nodes=True
sky=w.node_tree.nodes.new("ShaderNodeTexSky"); w.node_tree.links.new(sky.outputs[0],w.node_tree.nodes["Background"].inputs[0])
w.node_tree.nodes["Background"].inputs[1].default_value=0.12

sc.render.engine='CYCLES'; sc.cycles.device='CPU'; sc.cycles.samples=48; sc.cycles.use_denoising=True
sc.render.resolution_x=1000; sc.render.resolution_y=640
sc.view_settings.view_transform='AgX'; sc.view_settings.look='AgX - Medium High Contrast'

bpy.ops.object.camera_add(); cam=bpy.context.object; sc.camera=cam; cam.data.lens=50
tgt=Vector((0.3,0,0.9))
for name,(x,y,z) in {"front34":(9,-7,4.2),"rear34":(-8,7.5,5),"rts_top":(6,-6,13)}.items():
    cam.location=(x,y,z); d=tgt-cam.location; cam.rotation_euler=d.to_track_quat('-Z','Y').to_euler()
    sc.render.filepath=f"{out}/tank_{name}.png"; bpy.ops.render.render(write_still=True)
bpy.ops.export_scene.gltf(filepath=f"{out}/tank.glb", use_selection=False)
bpy.ops.wm.save_as_mainfile(filepath=f"{out}/tank.blend")
