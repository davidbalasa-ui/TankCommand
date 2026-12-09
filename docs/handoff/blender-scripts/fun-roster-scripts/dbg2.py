import sys
sys.argv=['x','x_razor','sketch','/tmp/dbgout']
src=open('arc.py').read().replace('\nrun()\n','\n')
exec(src)
r=build_x_razor()
import bpy
bpy.context.view_layer.update()
for ob in UNIT_OBJS:
    if ob.name.startswith('wing'):
        me=ob.data; me.calc_loop_triangles(); print(ob.name, len(me.vertices), len(me.polygons), len(me.loop_triangles), [tuple(round(c,2) for c in ob.matrix_world@v.co) for v in me.vertices][:4])
