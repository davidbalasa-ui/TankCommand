import json,struct,sys
for f in sys.argv[1:]:
    d=open(f,'rb').read(); n=struct.unpack('<I',d[12:16])[0]; j=json.loads(d[20:20+n])
    print(f.split('/')[-1], 'mats',len(j.get('materials',[])),'meshes',[(m['name'],len(m['primitives'])) for m in j['meshes']],'nodes',[x.get('name') for x in j['nodes']], 'samplers', j.get('samplers'), 'mat0', {k:v for k,v in j['materials'][0].items() if k!='name'})
