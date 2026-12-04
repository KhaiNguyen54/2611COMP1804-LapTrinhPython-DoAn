"""Build the Melbourne Studio hero from the editable Atlas v2 courtyard.

blender -b /path/to/courtyard.blend -t 8 --python upgrade_studio_courtyard.py
Add -- --draft for a quick composition check, or -- --render-only when reopening
the generated studio-courtyard.blend without rebuilding its geometry.
"""
from math import cos, pi, sin
from pathlib import Path
import random
import sys

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parent
S = bpy.context.scene
DRAFT = "--draft" in sys.argv
RENDER_ONLY = "--render-only" in sys.argv
R = random.Random(183)


def srgb(h):
    raw = tuple(int(h[i:i+2], 16)/255 for i in (0, 2, 4))
    return tuple(v/12.92 if v < .04045 else ((v+.055)/1.055)**2.4 for v in raw)


def material(name, h, rough=.62, metal=0, emission=0, noise=None):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*srgb(h), 1)
    m.use_nodes = True
    n, l = m.node_tree.nodes, m.node_tree.links
    p = n["Principled BSDF"]
    p.inputs["Base Color"].default_value = m.diffuse_color
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metal
    p.inputs["Emission Color"].default_value = m.diffuse_color
    p.inputs["Emission Strength"].default_value = emission
    if noise:
        scale, strength = noise
        t = n.new("ShaderNodeTexNoise")
        l.new(n.new("ShaderNodeTexCoord").outputs["Object"], t.inputs["Vector"])
        t.inputs["Scale"].default_value = scale
        t.inputs["Detail"].default_value = 2.8
        b = n.new("ShaderNodeBump")
        l.new(t.outputs["Fac"], b.inputs["Height"])
        l.new(b.outputs["Normal"], p.inputs["Normal"])
        b.inputs["Strength"].default_value = .36
        b.inputs["Distance"].default_value = strength
    return m


def obj(name, v, f, m, collection):
    d = bpy.data.meshes.new(name)
    d.from_pydata(v, [], f)
    d.update()
    o = bpy.data.objects.new(name, d)
    collection.objects.link(o)
    if m:
        d.materials.append(m)
    return o


def box(name, x, y, z, dx, dy, dz, m, collection, bevel=.009):
    a, b, c = dx/2, dy/2, dz/2
    o = obj(name, [(-a,-b,-c),(a,-b,-c),(a,b,-c),(-a,b,-c),(-a,-b,c),(a,-b,c),(a,b,c),(-a,b,c)],
            [(3,2,1,0),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7),(4,5,6,7)], m, collection)
    o.location = (x,y,z)
    if bevel:
        e = o.modifiers.new("Rounded arris", "BEVEL")
        e.width = bevel
        e.segments = 2
        o.modifiers.new("Face normals", "WEIGHTED_NORMAL").keep_sharp = True
    return o


def rod(name, start, end, r0, r1, m, c, n=10):
    a, b = Vector(start), Vector(end)
    d = b-a
    w = d.normalized()
    u = w.cross(Vector((0,1,0)) if abs(w.y) < .85 else Vector((1,0,0))).normalized()
    v = w.cross(u)
    pts = [list(p+r*(u*cos(i*2*pi/n)+v*sin(i*2*pi/n))) for p,r in ((a,r0),(b,r1)) for i in range(n)]
    faces = [tuple(reversed(range(n))),tuple(range(n,2*n))]+[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]
    o = obj(name, pts, faces, m, c)
    for poly in list(o.data.polygons)[2:]:
        poly.use_smooth = True
    return o


def look(o, target):
    o.rotation_euler = (Vector(target)-o.location).to_track_quat("-Z","Y").to_euler()


def scene_upgrade():
    a = bpy.data.collections["01 • Kiến trúc"]
    g = bpy.data.collections["02 • Kính và khung"]
    land = bpy.data.collections["04 • Cảnh quan"]
    inside = bpy.data.collections["05 • Nội thất"]
    metal = material("Graphite zinc shadow gaps","444D48",.43,.43)
    bronze = material("Hardware, aged bronze","7B5D3C",.36,.57)
    ebony = material("Stained blackbutt boards","514638",.65,noise=(29,.005))
    oak = material("Oiled blackbutt boards","AD794D",.59,noise=(17,.006))
    concrete = material("Bush-hammered basalt","727670",.82,noise=(27,.012))
    mortar = material("Recessed limestone mortar","918878",.87,noise=(24,.006))
    limestone = [material("Split-face Castlemaine limestone "+str(i), h, .83, noise=(28,.009))
                 for i,h in enumerate(("BCAF96","C6B99D","C2B299","D3C5AD","B7AE95","C9B897","D1C0A1"))]
    roof = material("Zinc standing seam","37413E",.53,.38,noise=(64,.003))
    roof_glass = material("Blue-grey reflection on skylight","5A767A",.20,.48)
    curtain = material("Translucent-looking linen drapes","DAC9A9",.92,noise=(26,.003))
    warm = material("Warm concealed lighting","FCD6A3",.49,emission=1.4)
    seat = material("Moss linen outdoor cushion","89916D",.90,noise=(40,.004))
    ground = material("Moist garden mulch","575745",.90,noise=(42,.009))
    stone_pebbles = [material("Creek pebble "+str(i),h,.84,noise=(25,.012))
                     for i,h in enumerate(("A49C86","8D8E79","676F62","807765"))]
    leaves = [material("Understorey leaf "+str(i), h,.85)
              for i,h in enumerate(("354D34","637048","81915B","575D3B","A1A46C","B1A577"))]
    flower = material("Dry grevillea tips","B49B65",.87)

    # Raised clerestory and true sill, drip cap, corner mullions and separate glazing.
    box("Clerestory integral plinth", -2.62,3.80,3.55,5.08,2.10,.15,metal,a)
    box("Clerestory north wall",-2.62,4.68,4.035,4.84,.17,.97,ebony,a)
    box("Clerestory east return",-.28,3.76,4.035,.16,1.94,.97,ebony,a)
    box("Clerestory west return",-4.96,3.76,4.035,.16,1.94,.97,ebony,a)
    box("Clerestory inner ceiling",-2.62,3.75,4.41,4.85,1.98,.12,oak,a)
    for x in [-4.95+i*.584 for i in range(9)]:
        box("Bronze glazing mullion",x,2.802,4.01,.043,.114,.75,bronze,g,.004)
    for i in range(8):
        x=-4.95+(i+.5)*.584
        box("Soft tinted clerestory window",x,2.831,4.005,.541,.030,.70,roof_glass,g,.004)
    for z in (3.647,4.377):
        box("Clerestory drained sill or head", -2.615,2.787,z,4.87,.21,.048,metal,g,.007)
    box("Clerestory roof and shadow soffit",-2.62,3.77,4.507,5.38,2.38,.13,metal,a)
    box("Raised zinc cap",-2.62,3.77,4.584,5.45,2.45,.037,roof,a,.012)
    for i in range(16):
        box("Folded raised roof seam",-5.10+i*.329,3.77,4.611,.025,2.41,.028,roof,a,.003)
    for i in range(11):
        box("Shadow-gap timber soffit strip", -5.00+i*.475,2.65,4.436,.43,.17,.042,oak,a,.004)
    for x,y in ((-5.05,4.78),(-.11,4.78)):
        rod("Rainwater head downpipe",(x,y,3.59),(x,y,4.51),.020,.020,metal,a)

    # Split-face sandstone laid in small offset courses instead of monolithic walls.
    # It wraps the rear-facing studio and the courtyard wing visible in the portrait.
    def masonry(axis, fixed, start, end, z0, z1):
        pitch=.222
        rows=round((z1-z0)/pitch)
        pitch=(z1-z0)/rows
        for j in range(rows):
            left=start - .28*(j%2)
            while left < end:
                base_length=R.uniform(.38,.76)
                x0=max(left,start);x1=min(left+base_length-.011,end)
                depth=R.uniform(.023,.043)
                if x1-x0 > .035:
                    z=z0+(j+.5)*pitch
                    if axis=="x":
                        box("Individual front limestone ashlar",(x0+x1)/2,fixed-depth*.40,z,x1-x0,depth,pitch-.012,R.choice(limestone),a,.004)
                    else:
                        box("Individual side limestone ashlar",fixed-depth*.40,(x0+x1)/2,z,depth,x1-x0,pitch-.012,R.choice(limestone),a,.004)
                left+=base_length
    # Original fine horizontal joints would protrude through the new ashlar.
    for o in list(a.objects):
        if o.name.startswith(("Limestone wall fine joint","Fine stone course")):
            bpy.data.objects.remove(o,do_unlink=True)
    box("West-wing mortar bed",-5.606,3.595,1.746,.019,3.27,3.04,mortar,a,.004)
    box("Entrance mortar bed",4.78,-4.24,1.746,1.54,.015,3.04,mortar,a,.004)
    masonry("y",-5.619,1.98,5.18,.226,3.25)
    masonry("x",-4.25,4.014,5.554,.226,3.25)
    for x in (3.35,4.16):
        box("Solid bronze backplate",x,-4.287,2.00,.074,.038,.27,metal,g,.009)
        rod("Outdoor bronze lantern",(x,-4.34,1.93),(x,-4.34,2.14),.034,.034,bronze,g,n=12)
        rod("Lantern glass",(x,-4.34,1.975),(x,-4.34,2.09),.036,.036,warm,g,n=12)

    # Roof hatches have visible steel upstand, actual raised 4-way glazing and gaskets.
    for x,y,dx,dy in ((3.91,.48,1.34,1.68),(3.98,-2.67,1.33,.86)):
        box("Flashing apron",x,y,3.607,dx+.28,dy+.25,.145,metal,a,.023)
        box("Thermally broken skylight frame",x,y,3.721,dx,dy,.117,bronze,a,.012)
        box("Sky-reflecting glass surface",x,y,3.788,dx-.10,dy-.10,.020,roof_glass,g,.006)
        box("Muntin across roof glass",x,y,3.803,dx-.02,.061,.032,metal,g,.004)
        box("Muntin along roof glass",x,y,3.804,.058,dy-.02,.032,metal,g,.004)
    # Second drainage plane and exposed collector at the south-facing studio.
    for x in (2.16,5.90):
        rod("Metal gutter on roof eave",(x,-4.18,3.451),(x,1.62,3.451),.037,.037,metal,a)
    rod("Copper rain chain",(5.73,-4.18,.16),(5.73,-4.18,3.37),.011,.011,bronze,land,8)
    for i in range(16):
        z=.18+i*.19
        rod("Rain chain link",(5.73,-4.18,z),(5.73,-4.18,z+.042),.025,.025,bronze,land,n=10)
    box("Sump grate",5.73,-4.18,.146,.29,.29,.041,concrete,land,.015)

    # Folded real textile geometry visible through full-height glazing.
    for x0,x1,fixed,axis in ((-5.19,-4.33,2.19,"x"),(1.69,2.29,2.19,"x"),(-3.90,-3.28,2.60,"y")):
        verts=[]
        for i in range(41):
            t=i/40
            u=x0+(x1-x0)*t
            off=.062*cos(t*2*pi*7)*(1-.12*t)
            for z in (.34+sin(t*pi)*.025,1.04,1.93,3.10):
                verts.append((u,fixed+off,z) if axis=="x" else (fixed+off,u,z))
        faces=[(4*i+j,4*i+4+j,4*i+5+j,4*i+j+1) for i in range(40) for j in range(3)]
        o=obj("Curtain in double wave fold",verts,faces,curtain,inside)
        for f in o.data.polygons:
            f.use_smooth=True
    for x in (-4.77,-2.10,.18,1.76):
        box("Recessed ceiling slot",x,2.48,3.138,1.19,.035,.018,metal,inside,.004)
        box("Reflector inside ceiling slot",x,2.48,3.125,1.10,.013,.009,warm,inside,.002)

    # Outdoor lounge. Low dark furniture + steps produce realistic reference scale.
    for x,y,angle in ((.78,-1.42,.19),(1.63,-.34,.56)):
        def local(u,v):
            return (x+u*cos(angle)-v*sin(angle),y+u*sin(angle)+v*cos(angle))
        for u in (-.275,.275):
            for v in (-.225,.225):
                xx,yy=local(u,v)
                rod("Welded chair leg",(xx,yy,.163),(xx,yy,.385),.016,.016,metal,land,8)
        for v,z,dx,dy,dz,m,label in ((0,.388,.63,.50,.087,oak,"Sling-seat outer frame"),
                                      (0,.469,.57,.47,.106,seat,"Outdoor seat cushion"),
                                      (.21,.655,.60,.100,.365,seat,"Outdoor backrest")):
            xx,yy=local(0,v)
            o=box(label,xx,yy,z,dx,dy,dz,m,land,.046)
            o.rotation_euler.z=angle
            if v:
                o.rotation_euler.x=-.13
        for u in (-.307,.307):
            xx,yy=local(u,0)
            o=box("Teak side arm",xx,yy,.615,.057,.54,.066,oak,land,.012)
            o.rotation_euler.z=angle
    x,y=.43,-.34
    rod("Lounge table top",(x,y,.498),(x,y,.531),.254,.267,concrete,land,n=28)
    for i in range(3):
        angle=i*2*pi/3
        rod("Table splayed leg",(x+.18*cos(angle),y+.18*sin(angle),.159),(x+.11*cos(angle),y+.11*sin(angle),.499),.015,.014,metal,land,n=9)
    rod("Planter table cup",(x+.075,y,.534),(x+.075,y,.606),.038,.046,bronze,land,n=16)

    # Garden drainage and additional beds. Pointed leaves are real low-poly triangles.
    for x,y,dx,dy in ((-5.78,-3.73,.64,1.9),(3.81,-4.95,2.85,.42),(5.84,-2.56,.61,2.72)):
        box("Rain garden soil",x,y,.101,dx,dy,.24,ground,land,.059)
        verts=[];faces=[];ids=[]
        count=int(dx*dy*23)+4
        for _ in range(count):
            xx=x+R.uniform(-.43,.43)*dx;yy=y+R.uniform(-.41,.41)*dy
            z=.23
            for _ in range(R.randrange(5,10)):
                angle=R.uniform(0,2*pi);u=cos(angle);v=sin(angle)
                h=R.uniform(.14,.48);reach=R.uniform(.05,.24);d=R.uniform(.011,.022);k=len(verts)
                verts.extend([(xx-v*d,yy+u*d,z),(xx+v*d,yy-u*d,z),(xx+u*.43*reach,yy+v*.43*reach,z+h*.68),
                              (xx+u*reach-v*d*.66,yy+v*reach+u*d*.66,z+h*.87),
                              (xx+u*reach+v*d*.66,yy+v*reach-u*d*.66,z+h*.87),
                              (xx+1.20*u*reach,yy+1.20*v*reach,z+h)])
                faces.extend([(k,k+1,k+2),(k,k+2,k+3),(k+1,k+4,k+2),(k+2,k+4,k+5,k+3)])
                ids.extend([R.randrange(len(leaves))]*4)
        o=obj("Layered native grasses and dianella",verts,faces,None,land)
        for m in leaves: o.data.materials.append(m)
        for poly,j in zip(o.data.polygons,ids): poly.material_index=j
        for _ in range(8):
            xx=x+R.uniform(-.44,.44)*dx;yy=y+R.uniform(-.45,.45)*dy
            rod("Grevillea stem and seed head",(xx,yy,.22),(xx+.066,yy+.07,.52),.009,.004,leaves[1],land,n=6)
            rod("Dry grevillea flower",(xx+.06,yy+.065,.49),(xx+.13,yy+.09,.57),.026,.013,flower,land,n=7)
        for _ in range(12):
            xx=x+R.uniform(-.48,.48)*dx;yy=y+R.uniform(-.48,.48)*dy
            o=box("Rounded exposed river pebble",xx,yy,.232,R.uniform(.04,.13),R.uniform(.06,.135),R.uniform(.01,.047),R.choice(stone_pebbles),land,.014)
            o.rotation_euler.z=R.uniform(0,pi)
    # Model water's actual edge and small stainless pool jet.
    for j in range(3):
        rod("Bronze pool drain grill",(-4.22,-2.61+j*.08,.12),(-3.36,-2.61+j*.08,.12),.012,.012,bronze,land,n=8)
    for j in range(4):
        x=-3.74+j*.133
        box("Recessed pool stepping blocks",x,-1.35,.142,.112,.62,.066,concrete,land,.012)
    # Front stone step breaks the old straight plinth silhouette and makes a real entry.
    for y,z,depth in ((-5.44,-.18,.51),(-5.78,-.31,.48),(-6.02,-.43,.47)):
        box("Projecting basalt arrival step",-.87,y,z,2.04,depth,.321,concrete,land,.021)
    return (a,g,bpy.data.collections["03 • Lam chuyển động"],land,inside)


def studio_setup():
    S.camera=bpy.data.objects["A • Maquette"]
    S.camera.data.type="PERSP"
    S.camera.data.lens=50
    S.camera.location=(-15.40,-21.40,11.45)
    look(S.camera,(-.20,-.12,1.46))
    S.frame_set(71)
    sweep=bpy.data.materials["Studio backdrop"]
    sweep.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value=(*srgb("B6B39C"),1)
    plane = bpy.data.objects["Studio sweep"]
    plane.scale.x = plane.scale.y = 20
    l = bpy.data.lights.new("Courtyard reflected key","AREA")
    l.energy=240; l.shape="RECTANGLE"; l.size=3.5; l.size_y=1.6; l.color=(1,.86,.68)
    li=bpy.data.objects.new("Courtyard reflected key",l)
    bpy.data.collections["06 • Máy ảnh và ánh sáng"].objects.link(li)
    li.location=(3.29,-1.16,2.87)
    look(li,(4.36,-1.45,.91))
    S.world.node_tree.nodes["Background"].inputs[0].default_value=(.58,.70,.83,1)
    S.world.node_tree.nodes["Background"].inputs[1].default_value=.42
    sun=bpy.data.objects["Afternoon sun"]
    sun.data.energy=3.25;sun.data.color=(1,.89,.76);sun.data.angle=.10
    sun.rotation_euler=Vector((.73,.58,-.63)).to_track_quat("-Z","Y").to_euler()
    bpy.data.lights["Softbox"].energy=1290
    S.view_settings.view_transform="AgX"
    S.view_settings.look="AgX - Medium High Contrast"
    S.cycles.max_bounces=6
    S.cycles.samples=88
    S.cycles.adaptive_threshold=.034
    S.cycles.use_denoising=False
    S.render.image_settings.file_format="WEBP"
    S.render.image_settings.quality=89
    S.render.resolution_x=1440
    S.render.resolution_y=1125
    S.render.resolution_percentage=100


if not RENDER_ONLY:
    layers=scene_upgrade()
    studio_setup()
    if not DRAFT:
        bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/"studio-courtyard.blend"),compress=True)
        glass=bpy.data.materials["Neutral glazing"]
        n=glass.node_tree.nodes; out=n["Material Output"].inputs[0];prev=out.links[0].from_socket
        glass.node_tree.links.new(n["Principled BSDF"].outputs[0],out)
        bpy.ops.object.select_all(action="DESELECT")
        for layer in layers:
            for o in layer.objects: o.select_set(True)
        bpy.ops.export_scene.gltf(filepath=str(ROOT/"studio-courtyard-raw.glb"),export_format="GLB",
                                 use_selection=True,export_animations=True,export_animation_mode="SCENE",export_materials="EXPORT")
        glass.node_tree.links.new(prev,out)
        bpy.ops.object.select_all(action="DESELECT")

if DRAFT:
    S.render.resolution_percentage=55
    S.cycles.samples=12
S.render.filepath=str(ROOT/(("draft-" if DRAFT else "")+"studio-courtyard.webp"))
bpy.ops.render.render(write_still=True)
