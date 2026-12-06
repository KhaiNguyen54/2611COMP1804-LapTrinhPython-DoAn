"""Test central rays of each walk segment in both head and knee plane."""
import bpy, json, math
from pathlib import Path
from mathutils import Vector
D=Path(__file__).resolve().parent
import sys
if '--glb' in sys.argv:
    bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete(use_global=False)
    bpy.ops.import_scene.gltf(filepath=str(D/'terrace-house.glb'))
j=json.loads((D/'tours.json').read_text())
def p(a,z=None):
    x,y,w=a
    return Vector((x,-w,(y if z is None else z)))
ss={s['id']:s for s in j['stations']}
assert len(ss)==len(j['stations'])
assert all(math.isfinite(v) for s in j['stations'] for v in s['position']+s['lookAt'])
deps=bpy.context.evaluated_depsgraph_get()
blocked=[]
for a,b in j['links']:
    for z in [None,.76,1.25]:
        A=p(ss[a]['position'],z); B=p(ss[b]['position'],z); de=B-A
        hit,pt,_,idx,obj,_=bpy.context.scene.ray_cast(deps,A,de.normalized(),distance=max(0,de.length-.004))
        if hit:
            blocked.append((a,b,z,obj.name,[round(v,4) for v in pt]))
print(json.dumps({'links':len(j['links']),'stations':len(j['stations']),'rooms':len(j['rooms']),'blocked':blocked},ensure_ascii=False))
if blocked: raise RuntimeError('Walk rays intersect geometry')
