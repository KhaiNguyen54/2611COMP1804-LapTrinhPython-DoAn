"""Refresh the prior editable courtyard scene and export its existing motion."""
from pathlib import Path
from mathutils import Vector
import bpy
root=Path(__file__).resolve().parent
(root/"source").mkdir(exist_ok=True)
(root/"models").mkdir(exist_ok=True)
s=bpy.context.scene
c=bpy.data.collections["04 • Cảnh quan"]
arch=bpy.data.collections["01 • Kiến trúc"]
controls=bpy.data.collections["03 • Lam chuyển động"]
glass=bpy.data.materials["Neutral glazing"]
def color(hex):
    v=[int(hex[j:j+2],16)/255 for j in (0,2,4)]
    return tuple(x/12.92 if x<.04045 else ((x+.055)/1.055)**2.4 for x in v)
def mat(name,h,rough=.6,metal=0):
    m=bpy.data.materials.new(name);m.use_nodes=True;m.diffuse_color=(*color(h),1)
    p=m.node_tree.nodes["Principled BSDF"];p.inputs["Base Color"].default_value=m.diffuse_color
    p.inputs["Roughness"].default_value=rough;p.inputs["Metallic"].default_value=metal
    return m
slate=mat("Honed basalt","59665E",.64,.07)
timber=mat("Outdoor timber","BA895C",.57)
metal=mat("Weathered bronze","796549",.41,.45)
cream=mat("Opal glass","F2CFA0",.28)
bs=cream.node_tree.nodes["Principled BSDF"];bs.inputs["Emission Color"].default_value=(*color("FFD59E"),1);bs.inputs["Emission Strength"].default_value=.45
def block(n,x,y,z,a,b,d,m,edge=.012,group=c):
    bpy.ops.mesh.primitive_cube_add(size=1,location=(x,y,z));o=bpy.context.object;o.name=n
    for cc in list(o.users_collection):cc.objects.unlink(o)
    group.objects.link(o);o.dimensions=(a,b,d)
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    o.data.materials.append(m);b=o.modifiers.new("Soft chamfer","BEVEL");b.width=edge;b.segments=2
    o.modifiers.new("Clean normals","WEIGHTED_NORMAL")
    return o
for i in range(12):
    block("Basalt edging between limestone and garden",-5.76,-2.76+i*.251,.128,.071,.228,.12,slate,.010)
for x,y in [(-4.41,-2.97),(-4.43,.19),(.82,1.66),(1.92,-3.54)]:
    block("Garden light post",x,y,.215,.076,.076,.32,metal,.014)
    block("Opal diffuser",x,y,.403,.056,.061,.08,cream,.009)
    block("Garden light top",x,y,.453,.091,.091,.028,metal,.009)
for i in range(4):
    block("Recessed bronze deck drain",-1.03,-2.48+i*.215,.154,.044,.187,.021,metal,.005)
for v in (-.24,.24):
    block("Outdoor lounge foot",-.09+v,-.63,.133,.073,.51,.26,metal,.012)
for i in range(7):
    block("Outdoor lounge slat",-.09,-.93+i*.102,.305,.69,.082,.057,timber,.012)
for i in range(5):
    o=block("Adjustable lounge back",-.09,-.214+i*.073,.38+i*.092,.69,.093,.055,timber,.012);o.rotation_euler.x=-.34
for x in (-.33,.15):
    o=block("Lounge back frame",x,-.074,.52,.039,.045,.49,metal,.008);o.rotation_euler.x=-.55
s.camera=bpy.data.objects["A • Maquette"];s.frame_set(45)
bg=bpy.data.materials["Studio backdrop"];bg.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value=(*color("C5C2AC"),1)
s.world.node_tree.nodes["Background"].inputs[1].default_value=.30
sun=bpy.data.objects["Afternoon sun"];sun.data.energy=3.15;sun.data.angle=.097;sun.data.color=(1,.84,.66)
sun.rotation_euler=Vector((.93,.22,-.77)).to_track_quat('-Z','Y').to_euler()
bpy.data.lights["Softbox"].energy=970
s.render.image_settings.file_format="WEBP";s.render.image_settings.quality=94
s.render.resolution_x=1024;s.render.resolution_y=854;s.render.resolution_percentage=100
s.cycles.samples=54;s.cycles.adaptive_threshold=.040;s.cycles.use_denoising=False
bpy.ops.wm.save_as_mainfile(filepath=str(root/"source"/"courtyard.blend"),compress=True)
gn=glass.node_tree.nodes;out=gn["Material Output"].inputs[0];old=out.links[0].from_socket
glass.node_tree.links.new(gn["Principled BSDF"].outputs[0],out)
bpy.ops.object.select_all(action="DESELECT")
for c1 in (arch,bpy.data.collections["02 • Kính và khung"],controls,c,bpy.data.collections["05 • Nội thất"]):
    for o in c1.objects:o.select_set(True)
bpy.ops.export_scene.gltf(filepath=str(root/"models"/"courtyard.glb"),export_format="GLB",
                         use_selection=True,export_animations=True,export_animation_mode="SCENE",export_materials="EXPORT")
glass.node_tree.links.new(old,out)
s.render.filepath=str(root/"models"/"courtyard.webp")
bpy.ops.render.render(write_still=True)
print("COMPLETED courtyard",flush=True)
