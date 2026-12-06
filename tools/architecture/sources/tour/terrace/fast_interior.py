import bpy
from pathlib import Path
s=bpy.context.scene
s.render.engine='BLENDER_EEVEE_NEXT'
s.eevee.taa_render_samples=16
s.render.resolution_x=760
s.render.resolution_y=570
s.render.image_settings.file_format='WEBP'
s.render.image_settings.quality=91
for n in ['02-living','03-kitchen','04-bedroom','05-bath','07-study']:
    s.camera=bpy.data.objects[n]
    s.render.filepath=str(Path(__file__).resolve().parent/(n+'-eevee.webp'))
    bpy.ops.render.render(write_still=True)
