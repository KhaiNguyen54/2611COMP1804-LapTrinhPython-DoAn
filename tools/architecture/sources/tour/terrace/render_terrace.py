"""Render Blender editorial previews from a built original file; no saves/mutations."""
from pathlib import Path
import bpy, sys
D=Path(__file__).resolve().parent
args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else ['01-exterior','02-living','03-kitchen','06-cutaway']
s=bpy.context.scene
s.cycles.samples=30
s.cycles.adaptive_threshold=.055
s.render.image_settings.file_format='WEBP'
s.render.image_settings.quality=89
for n in args:
    hidden=[]
    s.cycles.samples=30
    s.camera=bpy.data.objects[n]
    if n.startswith('06'):
        bpy.data.collections['Roof and ceilings'].hide_render=True
        for o in bpy.data.collections['Heritage façade'].objects:
            if o.name.startswith(('Corrugated','Verandah gutter','Moulded facade','Cornice dentil','Stucco parapet','Parapet urn','Turned classical','Pier cap','Stucco arabesque','Raised stucco','Urn ','Italianate')):
                if not o.hide_render:hidden.append(o)
                o.hide_render=True
        s.render.resolution_x=760;s.render.resolution_y=1310
        s.camera.data.ortho_scale=28.2
        s.cycles.samples=24
    else:
        s.render.resolution_x=900;s.render.resolution_y=675
    s.render.filepath=str(D / (n+'.webp'))
    bpy.ops.render.render(write_still=True)

    for o in hidden:o.hide_render=False
    bpy.data.collections['Roof and ceilings'].hide_render=False
