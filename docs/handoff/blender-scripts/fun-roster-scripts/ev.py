import bpy,time
bpy.ops.wm.read_factory_settings(use_empty=False)
sc=bpy.context.scene
print([e.identifier for e in bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items])
sc.render.engine='BLENDER_EEVEE'
sc.render.resolution_x=480;sc.render.resolution_y=270
sc.render.filepath='/tmp/claude-0/-home-user/2823f53b-8a49-5ebf-b2d1-5661f73c669e/scratchpad/ev.png'
t=time.time();bpy.ops.render.render(write_still=True);print('EEVEE',time.time()-t)
