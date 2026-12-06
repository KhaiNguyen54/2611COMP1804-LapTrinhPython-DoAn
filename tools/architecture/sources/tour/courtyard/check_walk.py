import bpy,json,math
from pathlib import Path
from mathutils import Vector
D=Path(__file__).resolve().parent
meta=json.loads((D/'tours.json').read_text())
deps=bpy.context.evaluated_depsgraph_get();s=bpy.context.scene
coords={p['id']:p for p in meta['stations']}
def V(p):return Vector((p[0],-p[2],p[1]))
def hit(start,end):
    diff=end-start;found,location,normal,idx,obj,matrix=s.ray_cast(deps,start,diff.normalized(),distance=diff.length)
    return (tuple(round(a,3) for a in location),obj.name) if found else None
for sta in coords.values():
    eye=V(sta['position'])
    floor=eye.copy();floor.z=-.12
    if not hit(eye,floor):raise ValueError(f"No walking surface under {sta['id']}")
blocked=[]
for a,b in meta['links']:
    x,y=V(coords[a]['position']),V(coords[b]['position'])
    d=y-x;p=Vector((-d.y,d.x,0)).normalized()
    for offset in (-.11,0,.11):
        for h in (.23,.85,1.46,1.66):
            k=x+p*offset;k.z=h;l=y+p*offset;l.z=h
            block=hit(k,l)
            if block:blocked.append((a,b,offset,h,block))
    print("CHECKED",a,b)

if blocked:raise ValueError(blocked)
print(f"VERIFIED {len(coords)} station floors, {12*len(meta['links'])} unobstructed link rays")
