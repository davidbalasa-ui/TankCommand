import sys
sys.argv=['x','glider','sketch','/tmp/dbgout']
src=open('arc.py').read().replace('\nrun()\n','\n')
exec(src)
r=build_glider()
import bpy
bpy.context.view_layer.update()
for ob in UNIT_OBJS:
    if ob.name.startswith('wing'):
        me=ob.data; print(ob.name, len(me.vertices), len(me.polygons), [tuple(round(c,2) for c in ob.matrix_world@v.co) for v in me.vertices][:3])
