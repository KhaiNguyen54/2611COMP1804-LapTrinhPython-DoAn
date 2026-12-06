import sys,bpy
from pathlib import Path
D=Path(__file__).resolve().parent
(D/'renders').mkdir(exist_ok=True)
s=bpy.context.scene
A=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
k=A[0] if A else 'exterior'
edition=A[1] if len(A)>1 else 'cycles'
prefix={'exterior':'Street','courtyard':'Courtyard','living':'Living','kitchen':'Kitchen','bedroom':'Bedroom','bath':'Bath','plan':'Top-down'}[k]
s.camera=next(o for o in s.objects if o.type=='CAMERA' and o.name.startswith(prefix))
if k == 'exterior':
 from mathutils import Vector
 s.camera.location=(-10.15,-15.1,6.5)
 s.camera.rotation_euler=(Vector((0.0,-.85,1.28))-s.camera.location).to_track_quat('-Z','Y').to_euler()
 s.camera.data.lens=30
# A street surface and background court wall give a neutral site context in the editorial image.
# They are not architectural model elements and are not part of the portable GLB.
if k != 'plan':
 def outdoor(n, loc, size, color):
  bpy.ops.mesh.primitive_cube_add(size=1,location=loc)
  o=bpy.context.object;o.name=n;o.dimensions=size
  m=bpy.data.materials.get(n) or bpy.data.materials.new(n);m.diffuse_color=(*color,1);o.data.materials.append(m);return o
 outdoor("Editorial neutral ground", (0,0,-.35),(200,200,.12),(.34,.37,.35))
 outdoor("Rear contextual boundary wall",(.2,8.32,.83),(13.9,.18,2.33),(.30,.32,.27))
 for i in range(28):
  outdoor("Rear contextual oak screen",(i*.238-3.45,8.22,.95),(.087,.032,2.16),(.26,.21,.16))
 if k=='living':
  outdoor("Near boundary mineral footpath",(.1,-10,-.045),(21,2.35,.075),(.36,.33,.28))
  outdoor("Low garden boundary masonry",(.1,-11.65,.375),(21,.23,.88),(.26,.23,.17))
  outdoor("Opposite grassy verge",(.1,-17,-.09),(44,6,.18),(.24,.29,.18))
  outdoor("Muted far street building",(-.1,-30,1.18),(32,4,2.5),(.54,.49,.39))
  for i in range(55):
   import random, math
   rng=random.Random(62+i)
   x=(i-27)*.36; z=-11.83+rng.uniform(-.15,.16); h=.82+rng.uniform(.13,.49)
   bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2,radius=1,location=(x,z,h))
   o=bpy.context.object;o.scale=(.41*rng.uniform(.79,1.17),.30,.31*rng.uniform(.83,1.13))
   mi='Autumn boundary hedge '+str(i%5); m=bpy.data.materials.get(mi)
   if not m:
    m=bpy.data.materials.new(mi);m.diffuse_color=(.11+.025*(i%5),.17+.018*(i%5),.066+.012*(i%5),1)
   o.data.materials.append(m)
s.cycles.samples=34 if k in ('exterior','living') else 15
s.cycles.use_denoising=False
s.render.resolution_x=1100 if k=='plan' else (1220 if k=='exterior' else 1000)
s.render.resolution_y=950 if k=='plan' else 700
for c in bpy.data.collections:
 if c.name.startswith('03 ·'):c.hide_render=(k=='plan')
if edition=='eevee':
 s.render.engine='BLENDER_EEVEE_NEXT'
if edition=='workbench':
 s.render.engine='BLENDER_WORKBENCH'
 s.display.shading.color_type='MATERIAL'
 s.display.shading.show_cavity=True
 s.display.shading.cavity_type='BOTH'
 s.display.shading.show_shadows=True
 s.display.shading.background_type='WORLD'
s.render.filepath=str(D/'renders'/(k+'-context.png'))
print("Rendering",k,edition,s.render.engine,flush=True)
bpy.ops.render.render(write_still=True)
