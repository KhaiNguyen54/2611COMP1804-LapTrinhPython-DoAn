"""Fast contact-sheet images from the final scene on CPU-only hosts."""
import bpy,sys
from pathlib import Path
D=Path(__file__).resolve().parent
s=bpy.context.scene
s.cycles.samples=10;s.cycles.adaptive_threshold=.11;s.cycles.max_bounces=3;s.cycles.diffuse_bounces=2;s.cycles.use_denoising=False
s.render.resolution_x=680;s.render.resolution_y=510;s.render.image_settings.file_format='WEBP';s.render.image_settings.quality=91
for n in (sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else ['02-living','03-kitchen','04-bedroom','05-bath']):
    s.camera=bpy.data.objects[n];s.render.filepath=str(D/(n+'-fast.webp'));bpy.ops.render.render(write_still=True)
