# Blender 4.3+ executable script; design coordinates are x/east, y/up, z/south.
import bpy, math, random, json, sys, os
from pathlib import Path
from mathutils import Vector
D=Path(__file__).resolve().parent
random.seed(2704)
bpy.ops.wm.read_factory_settings(use_empty=True)
s=bpy.context.scene
def col(n):
    c=bpy.data.collections.new(n); s.collection.children.link(c); return c
ROOF=col("03 · Roof and soffits"); GROUND=col("01 · Site and floors"); ARCH=col("02 · Walls, doors and windows"); FIT=col("04 · Millwork and furnishings"); GARDEN=col("05 · Planting"); LIGHT=col("06 · Lighting and cameras")
C=GROUND
def here(o):
    for c in list(o.users_collection): c.objects.unlink(o)
    C.objects.link(o);return o
def sr(a):return ((a+.055)/1.055)**2.4 if a>.04045 else a/12.92
def mat(n,h,rough=.7,met=0,texture=None,alpha=1,em=0):
    rgb=tuple(sr(int(h[i:i+2],16)/255) for i in (0,2,4))
    m=bpy.data.materials.new(n);m.diffuse_color=(*rgb,alpha);m.use_nodes=True
    p=m.node_tree.nodes.get("Principled BSDF")
    p.inputs["Base Color"].default_value=(*rgb,1)
    p.inputs["Roughness"].default_value=rough
    p.inputs["Metallic"].default_value=met
    p.inputs["Alpha"].default_value=alpha
    if alpha < 1: m.surface_render_method='BLENDED'
    if em: p.inputs["Emission Color"].default_value=(*rgb,1); p.inputs["Emission Strength"].default_value=em
    if texture:
        t=m.node_tree.nodes.new("ShaderNodeTexImage")
        t.image=bpy.data.images.load(str(D/"textures"/(texture+".jpg")),check_existing=True);t.image.pack()
        m.node_tree.links.new(t.outputs["Color"],p.inputs["Base Color"])
    return m
stone=mat("Honed warm limestone","bba78e",.71,texture="stone")
earth=mat("Dry earth / gravel","71624b",.95,texture="soil")
plaster=mat("Bone lime plaster","e1d9c7",.82,texture="plaster")
oak=mat("Quarter-sawn oak","9c6f48",.52,texture="oak")
fabric=mat("Sand linen weave","c1b29b",.95,texture="fabric")
rug=mat("Handloom wool","b0a28b",.99,texture="rug")
tile=mat("Matte travertine","baad9b",.78,texture="tile")
brick=mat("Fired terracotta","a1725d",.82,texture="brick")
varbr=[brick]+[mat("Brick kiln variation "+str(i),c,.83) for i,c in enumerate(("a57963","a1735d","b4886d","986e5c","916851","aa7c64","b78972"))]
grout=mat("Lime mortar","a28a74",.89)
concrete=mat("Mineral paver","b5ac9b",.88)
roof=mat("Graphite standing seam","303d3a",.53,.36)
trim=mat("Bronze anodized aluminum","403d33",.47,.51)
black=mat("Satin iron","252825",.49,.45)
glass=mat("Clear low-iron glazing","bfdade",.15,.04,alpha=.095)
white=mat("Warm porcelain","e6e2d8",.23)
cream=mat("Cotton ecru","e3dbc5",.93)
green=mat("Olive mohair","687052",.81)
rust=mat("Cinnamon wool","a95c3f",.86)
charcoal=mat("Smoked timber","4c3b32",.69)
marble=mat("Honed quartzite","d8c8ad",.45,texture="tile")
bark=mat("Paperbark","665544",.87)
leaves=[mat("Garden foliage "+str(i),c,.83) for i,c in enumerate(("4b6047","687952","768761","8c9265","445a49"))]
leafDark=mat("Groundcover","62724d",.95)
lip=mat("Brushed bronze","a78754",.41,.55)
paper=mat("Rice paper diffuser","efcf94",.79,em=.55)
tv=mat("Smoked glass","191e1d",.24,.18)
blue=mat("Ink and sage","647e79",.79)
def v(x,z,y):return (x,-z,y)
BOX_F=[(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
def mesh(n,vs,fs,m):
    data=bpy.data.meshes.new(n);data.from_pydata(vs,[],fs);data.update()
    o=bpy.data.objects.new(n,data);C.objects.link(o)
    if m: data.materials.append(m)
    return o
def box(n,x,z,h,w,d,t,m,b=0,ang=0):
    vs=[(u*w/2,q*d/2,r*t/2) for r in (-1,1) for u,q in [(-1,-1),(1,-1),(1,1),(-1,1)]]
    o=mesh(n,vs,BOX_F,m);o.location=v(x,z,h); o.rotation_euler.z=math.radians(ang)
    uvl=o.data.uv_layers.new()
    for p in o.data.polygons:
        for li in p.loop_indices:
            a,c,f=vs[o.data.loops[li].vertex_index]
            if p.index<2:uv=(a*1.3,c*.42)
            elif p.index in (2,4):uv=(a*1.3,f*.60)
            else:uv=(c*1.3,f*.60)
            uvl.data[li].uv=uv
    if b:
        mod=o.modifiers.new("Edge radius","BEVEL");mod.width=b;mod.segments=2
        norm=o.modifiers.new("Weighted normals","WEIGHTED_NORMAL");norm.keep_sharp=True
    return o
def slab(n,x0,x1,z0,z1,lo,hi,m,b=0):
    return box(n,(x0+x1)/2,(z0+z1)/2,(lo+hi)/2,x1-x0,z1-z0,hi-lo,m,b)
def ell(n,x,z,h,rx,rz,ry,m,segments=12,rings=6):
    vs=[(0,0,-ry)]
    for j in range(1,rings):
        l=-math.pi/2+math.pi*j/rings
        vs.extend((rx*math.cos(l)*math.cos(i*math.tau/segments),rz*math.cos(l)*math.sin(i*math.tau/segments),ry*math.sin(l)) for i in range(segments))
    vs.append((0,0,ry)); top=len(vs)-1
    fs=[]
    for i in range(segments):
        p=(i+1)%segments
        fs.append((0,1+p,1+i))
        for j in range(rings-2):
            a=1+j*segments;b=a+segments
            fs.append((a+i,a+p,b+p,b+i))
        a=top-segments
        fs.append((a+i,a+p,top))
    o=mesh(n,vs,fs,m);o.location=v(x,z,h)
    for f in o.data.polygons:f.use_smooth=True
    return o
def rod(n,a,b,r,m,r2=None,N=12):
    a,b=Vector(v(*a)),Vector(v(*b));d=b-a
    if d.length<1e-6:return
    r2=r if r2 is None else r2
    vs=[(rr*math.cos(i*math.tau/N),rr*math.sin(i*math.tau/N),h) for rr,h in [(r,-d.length/2),(r2,d.length/2)] for i in range(N)]
    fs=[(i,(i+1)%N,(i+1)%N+N,i+N) for i in range(N)]
    fs += [tuple(reversed(range(N))),tuple(range(N,N*2))]
    o=mesh(n,vs,fs,m);o.location=(a+b)/2;o.rotation_euler=d.to_track_quat("Z","Y").to_euler()
    for f in o.data.polygons:
        if len(f.vertices)==4:f.use_smooth=True
    return o
def turned(n,x,z,h,r,ht,m,r2=None,N=20):
    return rod(n,(x,z,h-ht/2),(x,z,h+ht/2),r,m,r2,N)
def lathe(n,x,z,profile,m,N=32,flatten=1):
    vs=[v(x+r*math.cos(i*math.tau/N),z+r*math.sin(i*math.tau/N)*flatten,h) for h,r in profile for i in range(N)]
    faces=[(j*N+i,j*N+(i+1)%N,(j+1)*N+(i+1)%N,(j+1)*N+i) for j in range(len(profile)-1) for i in range(N)]
    # virtual z is negated, so reverse winding
    o=mesh(n,vs,[tuple(reversed(f)) for f in faces],m)
    for f in o.data.polygons:f.use_smooth=True
    return o
def wall(n,ori,k,a,b,lo=0,hi=2.83,m=plaster,t=.17):
    if b-a<.001 or hi-lo<.001:return
    if ori=='x':return slab(n,a,b,k-t/2,k+t/2,lo,hi,m)
    return slab(n,k-t/2,k+t/2,a,b,lo,hi,m)
def ribbon(n,ori,k,a,b,lo,hi,t,m,bv=.001):
    if b-a<.001 or hi-lo<.001:return
    if ori=='x':return slab(n,a,b,k-t/2,k+t/2,lo,hi,m,bv)
    return slab(n,k-t/2,k+t/2,a,b,lo,hi,m,bv)
def frame(n,ori,k,a,b,lo,hi,N=1,t=.075,f=.039,m=trim,pane=True):
    ribbon(n+" sill",ori,k,a,b,lo,lo+f,t,m)
    ribbon(n+" head",ori,k,a,b,hi-f,hi,t,m)
    for j in range(N+1):
        u=a+f/2+(b-a-f)*j/N
        ribbon(n+" jamb",ori,k,u-f/2,u+f/2,lo,hi,t,m)
    if pane:ribbon(n+" glass",ori,k,a+f/2,b-f/2,lo+f/2,hi-f/2,.007,glass,0)
def door(n,ori,k,a,b,h=2.39,openleaf=True,m=oak):
    frame(n,ori,k,a,b,.045,h,1,.18,.034,m=trim,pane=False)
    if not openleaf:return
    w=b-a-.079
    if ori=='x':
        box(n+" oak door • opened",a+.06,k-w/2-.07,h/2,.051,w,h-.09,m,.003)
        box(n+" bronze pull",a+.105,k-w+.17,h*.45,.042,.035,.33,lip,.009)
    else:
        box(n+" oak door • opened",k+w/2+.06,b-.06,h/2,w,.052,h-.09,m,.003)
        box(n+" bronze pull",k+w-.17,b-.105,h*.45,.032,.042,.27,lip,.008)
def facade(n,ori,k,start,end,openings,t=.19,hi=2.78,m=plaster):
    a=start
    for b,c,lo,u,kind in openings:
        wall(n,ori,k,a,b,0,hi,m,t)
        wall(n+" header",ori,k,b,c,u,hi,m,t)
        wall(n+" apron",ori,k,b,c,0,lo,m,t)
        if kind=='d':door(n,ori,k,b,c,u)
        elif kind=='s':
            bedge=min(.64,(c-b)*.25)
            frame(n+" slider pane",ori,k,b,b+bedge,lo,u,1,.075)
            frame(n+" portal",ori,k,b,c,lo,u,1,.10,pane=False)
            ribbon(n+" track",ori,k,b,c,lo,lo+.013,.16,black)
        else:frame(n,ori,k,b,c,lo,u,int(kind),.08)
        a=c
    wall(n,ori,k,a,end,0,hi,m,t)
def floors(n,x0,x1,z0,z1):
    row=0
    for i in range(math.ceil((x1-x0)/.177)):
        x=x0+i*.177; x1b=min(x1,x+.1745); left=z0
        for j in range(12):
            right=min(z1,(z0+((i%4)+1)*.52) if j==0 else left+2.06+random.random()*.10)
            if right-left>.02:
                o=slab(n,x,x1b,left,right,.018,.047,oak)
                for uv in o.data.uv_layers[0].data:uv.uv.x+=random.random()*0+row*.127
            row+=1;left=right+.002
            if left>=z1:break
def plates(n,a,b,c,d,y,w,l,m):
    for i in range(math.ceil((b-a)/w)):
        for j in range(math.ceil((d-c)/l)):
            x=a+i*w;z=c+j*l;xx=min(x+w-.007,b);zz=min(z+l-.007,d)
            if xx>x+.025 and zz>z+.025:slab(n,x,xx,z,zz,y-.026,y,m)
def strip(n,x0,x1,z0,z1,y,m=oak):
    slab(n,x0,x1,z0,z1,y-.026,y,m)
# Site
slab("Site plinth",-7.1,7.1,-8.0,8.65,-.25,-.012,earth,.045)
slab("Concrete subfloor", -5.78,5.78,-6.47,6.43,-.09,.016,concrete)
for args in [(-5.69,-2.63,-6.36,6.34),(-2.63,5.67,2.91,6.34),(3.25,5.67,-3.19,2.91),(-2.63,2.25,-6.35,-3.19)]:
    floors("Engineered oak floor boards",*args)
plates("Bathroom floor tile",2.36,5.67,-6.35,-3.28,.048,.61,.62,tile)
plates("Limestone courtyard tessellation",-2.64,3.28,-3.17,2.91,.015,.66,.70,stone)
plates("Front hardscape",-7.03,7.04,7.98,8.57,.00,.65,.72,concrete)
plates("Entry path",-5.11,-3.52,6.37,8.0,.035,.53,.62,stone)
plates("Front patio",-3.3,3.45,6.39,7.39,.013,.68,.63,stone)
plates("Side and rear daylight strip",-5.64,5.7,-7.97,-6.4,.025,.82,.72,tile)
C=ARCH
facade("South street elevation",'x',6.38,-5.78,5.78,[(-4.96,-3.72,.045,2.40,'d'),(-2.98,2.85,.12,2.62,'4')],m=grout)
facade("West wall",'z',-5.78,-6.44,6.38,[(3.55,4.86,.83,2.41,'2')],m=plaster)
facade("East service wall",'z',5.78,-6.44,6.38,[(-5.72,-4.47,1.84,2.51,'2'),(-.87,1.20,1.06,2.40,'2'),(4.67,5.87,.85,2.42,'1')],m=plaster)
facade("North garden façade",'x',-6.43,-5.78,5.78,[(-2.35,1.54,.34,2.51,'3')],m=grout)
# Courtyard faces. Open sections remain literal mesh gaps.
facade("Courtyard / western gallery",'z',-2.70,-6.43,2.98,[(-5.31,-4.13,.045,2.39,'d'),(-3.08,-.08,.054,2.67,'3'),(-.02,1.76,.046,2.67,'s'),(1.80,2.87,.05,2.67,'1')],t=.14)
facade("Courtyard / living glazing",'x',2.98,-2.70,3.30,[(-2.54,-.73,.047,2.68,'s'),(-.70,3.16,.05,2.68,'3')],t=.14)
facade("Courtyard / kitchen windows",'z',3.30,-3.23,2.98,[(-2.91,2.79,.13,2.65,'4')],t=.14)
facade("Courtyard / bedroom rear",'x',-3.23,-2.70,5.78,[(-2.37,-.09,.77,2.50,'2'),(4.07,5.19,.045,2.38,'d')],t=.14)
wall("Bedroom / bathroom separation",'z',2.29,-6.42,-3.23,0,2.78,plaster,.15)
wall("Foyer privacy wall / forward",'z',-3.20,4.68,6.37,0,2.78,plaster,.14)
wall("Foyer privacy wall / back",'z',-3.20,2.98,3.32,0,2.78,plaster,.14)
wall("Foyer aperture header",'z',-3.20,3.32,4.68,2.49,2.78,plaster,.14)
def brickface(n,k,a,b,lo,hi,dir=1):
    row=0;yy=lo
    while yy+.025<hi:
        x=a-(.137 if row%2 else 0)
        while x<b:
            xx=min(x+.275,b);xa=max(a,x)
            if xx-xa>.04:ribbon(n,'x',k+dir*random.uniform(0,.005),xa,xx-.007,yy,min(yy+.064,hi),.06,random.choice(varbr),.0023)
            x+=.282
        row+=1;yy+=.073
brickface("Individually modelled face brick",6.493,-5.86,-5.01,.02,2.75)
brickface("Individually modelled face brick",6.493,2.93,5.87,.02,2.75)
brickface("Front brick spandrel",6.49,-5.02,2.94,2.66,2.76)
brickface("Rear brick", -6.541,1.62,5.86,.04,2.75,-1)
# Timber brise-soleil screens separated from glazing. Leave a clear view slot.
for x in [-2.85,-2.69,-2.53,-2.37,-2.21,1.92,2.08,2.24,2.40,2.56,2.72]:
    box("Tasmanian oak vertical screen",x,6.59,1.41,.044,.137,2.66,oak,.004,13)
for z in [-2.77,-2.59,-2.41,-2.23,-2.05]:
    box("Privacy fins beside kitchen",3.18,z,1.39,.14,.048,2.58,oak,.003,-14)
for xx in [(-5.58,-5.51,3.00,-6.28),(-5.58,-5.51,6.29,4.97),(5.62,5.69,6.28,-3.13)]:
    a,b,d,c=xx;slab("Recessed timber skirting",a,b,c,d,.047,.14,oak)
# Roof ring, concealed fall, oak lip on exposed eaves
C=ROOF
for n,a,b,c,d in [("south",-6.04,6.05,3.00,6.79),("north",-5.99,6.04,-6.77,-3.23),("west",-6.00,-2.68,-3.23,3.00),("east",3.29,6.07,-3.23,3.00)]:
    slab(n+" roof sheathing",a,b,c,d,2.79,3.07,roof)
    slab(n+" interior ceiling",a+.07,b-.07,c+.04,d-.04,2.742,2.796,plaster)
    for i in range(1,math.ceil((b-a)/.46)):
        x=a+i*.46
        slab("Folded standing seam",x,x+.013,c+.03,d-.03,3.068,3.092,roof,.001)
for n,a,b,c,d in [
    ("south",-6.05,6.06,6.65,6.81),("north",-6.04,6.06,-6.77,-6.61),("west",-6.05,-5.91,-6.66,6.67),("east",5.99,6.13,-6.72,6.67),
    ("atrium north",-2.69,3.36,-3.30,-3.20),("atrium south",-2.69,3.36,2.92,3.03),("atrium west",-2.75,-2.61,-3.19,2.98),("atrium east",3.26,3.39,-3.19,2.98)
]:
    slab(n+" charcoal fascia",a,b,c,d,2.68,3.22,roof,.012)
for n,a,b,c,d in [("main hood",-3.14,3.26,6.38,7.06),("court hood",-2.61,3.27,2.69,3.15)]:
    slab(n+" wood soffit",a,b,c,d,2.59,2.66,oak,.006)
    slab(n+" folded cap",a-.05,b+.05,c-.02,d+.05,2.66,2.74,roof,.005)
    for i in range(math.ceil((b-a)/.197)):
        x=a+i*.197
        if x<b-.01:slab("Exposed soffit batten",x,x+.018,c,d,2.572,2.60,charcoal,.001)
# Rooms: individually modelled pieces; useful silhouettes plus joinery shadow gaps.
C=FIT
B=box
B("Entry millwork shadow plane",-5.523,5.48,1.36,.26,1.37,2.57,charcoal)
for z in [5.06,5.38,5.70,6.02]:
    B("Entry fluted veneer doors",-5.373,z,1.34,.041,.306,2.49,oak,.006)
    B("Entry furniture bronze pull",-5.341,z+.09,1.14,.028,.018,.16,lip,.004)
B("Entry bench slab",-5.29,3.977,.48,.55,1.32,.075,oak,.016)
B("Bench thick pillowed seat",-5.30,3.977,.55,.48,1.25,.072,green,.033)
for z in [3.47,4.46]:B("Bench trestle",-5.29,z,.24,.45,.06,.43,black,.004)
B("Entry runners",-4.32,4.49,.067,.95,1.73,.034,rug,.012)
B("Side architectural panel",-5.59,1.12,1.42,.034,.67,.88,oak,.005)
B("Linen lithograph",-5.57,1.12,1.42,.016,.61,.82,cream)
for j in range(20):
    x=-5.557;z=1.12+random.uniform(-.23,.23);h=1.42+random.uniform(-.26,.26)
    B("Abstract hand-printed stroke",x,z,h,.003,random.uniform(.020,.11),random.uniform(.010,.04),random.choice((green,rust,charcoal)),0)
# Living room
B("Inset flatweave living rug",-1.03,4.95,.065,3.12,2.44,.03,rug,.018)
for i in range(6):
    B("Flatweave outline",-1.03,3.79+i*.046,.083,2.96,.012,.006,cream,.002)
    B("Flatweave outline",-1.03,6.11-i*.046,.083,2.96,.012,.006,cream,.002)
B("Sofa oak plinth",-1.23,5.72,.17,2.60,.865,.12,charcoal,.025)
B("Sofa wrapped shell",-1.23,5.72,.37,2.72,.965,.34,fabric,.11)
B("Sofa rear support",-1.23,6.10,.66,2.72,.192,.60,fabric,.08)
for i,x in enumerate([-2.11,-1.23,-.35]):
    B("Deep upholstery seat cushion",x,5.60,.514,.843,.713,.194,fabric,.095)
    p=B("Double welt back pillow",x,5.99,.773,.80,.255,.51,fabric,.108);p.rotation_euler.x=.13
for x in [-2.52,.06]:B("Sofa padded arm",x,5.68,.62,.224,.91,.41,fabric,.105)
for i,(x,z,h,ma) in enumerate([(-2.17,5.78,.79,green),(-1.82,5.91,.80,cream),(-.36,5.78,.79,rust),(-.65,5.91,.77,green)]):
    o=B("Linen throw pillow",x,z,h,.38,.205,.38,ma,.1,i*8);o.rotation_euler.y=.18-i*.12;o.rotation_euler.x=-.22
B("Folded woven blanket",-.06,5.69,.834,.156,.49,.049,cream,.026)
for i in range(9):B("Woven blanket band",-.06,5.50+i*.047,.863,.156,.010,.008,green,.002)
B("Coffee table monolithic limestone",-.82,4.63,.424,1.32,.66,.092,stone,.075)
for x in [-1.18,-.47]:B("Coffee table carved stone pedestal",x,4.63,.233,.28,.47,.322,stone,.032)
B("Photography monograph",-1.08,4.69,.482,.30,.23,.026,blue,.006,-12)
B("Monograph paper edge",-1.08,4.69,.477,.294,.229,.009,cream,.001,-12)
lathe("Stoneware catchall",-.63,4.61,[(.47,.07),(.475,.115),(.494,.142),(.513,.155),(.52,.151),(.507,.143),(.487,.11),(.484,0)],white)
lathe("Hand-thrown vase",-.34,4.67,[(.47,.064),(.506,.083),(.56,.077),(.606,.048),(.648,.038),(.675,.035),(.68,.027),(.654,.025),(.51,.045),(.50,0)],rust)
for j in range(4):rod("Dry vase sprig",(-.34,4.67,.63),(-.42+j*.049,4.65+j*.013,.87+random.random()*.12),.0035,bark,.001,6)
B("Oak media plinth",-.14,3.11,.236,1.02,.30,.33,oak,.014)
B("Slim television frame",-.14,3.11,.779,.947,.055,.54,black,.013)
B("Glass television panel",-.14,3.144,.779,.907,.006,.50,tv,.006)
lathe("Task lamp base",.19,5.91,[(.053,0),(.053,.16),(.074,.16),(.086,.13),(.086,0)],black)
rod("Task lamp stem",(.19,5.91,.08),(.19,5.91,1.66),.016,lip)
lathe("Parchment task lamp",.19,5.91,[(1.49,.205),(1.694,.127),(1.694,.124),(1.49,.20)],paper)
# Dining room
tableX,tableZ=1.98,5.17
B("Solid oak dining table",tableX,tableZ,.783,2.30,.99,.077,oak,.041)
for x in [1.185,2.775]:
    B("Dining timber frame",x,tableZ,.700,.11,.72,.12,charcoal,.012)
    for z in [4.86,5.48]:B("Dining table tapered leg",x,z,.366,.088,.082,.64,oak,.012)
def chair(x,z,side):
    # side indicates direction of the seat back
    B("Dining chair saddle",x,z,.488,.442,.482,.084,green,.037)
    B("Dining chair sculpted back",x,z+side*.202,.824,.411,.070,.214,oak,.04)
    for j in [-1,1]:
        for k in [-1,1]:
            rod("Dining chair tapered frame",(x+j*.172,z+k*.167,.48),(x+j*.195,z+k*.194,.054),.023,oak,.018,8)
        rod("Dining chair seat back rail",(x+j*.179,z+side*.20,.47),(x+j*.175,z+side*.22,.932),.019,oak,.014,10)
for x in [1.17,1.97,2.77]:
    chair(x,4.49,-1);chair(x,5.85,1)
for x in [1.21,1.98,2.75]:
    for z in [4.93,5.42]:
        turned("Ceramic dinner plate",x,z,.837,.133,.019,white,.125,24)
        turned("Stoneware cup",x+.19,z,.898,.044,.082,blue,.050,20)
        B("Linen table napkin",x-.19,z,.84,.09,.14,.014,cream,.008,-12)
lathe("Centerpiece vessel",tableX,tableZ,[(.82,.06),(.856,.097),(.935,.066),(.974,.04),(.985,.031),(.970,.030),(.87,.042),(.858,0)],rust)
for x in [1.38,1.99,2.60]:
    rod("Pendant suspension", (x,5.17,2.79),(x,5.17,2.04),.007,black)
    lathe("Sculptural rice-paper shade",x,5.17,[(1.95,.09),(1.97,.20),(2.045,.23),(2.16,.152),(2.193,.047),(2.193,.043),(2.14,.147),(2.04,.224),(1.97,.192),(1.956,.088)],paper)
# Kitchen
B("Tall pantry millwork",5.036,-1.92,1.40,1.19,.58,2.66,oak,.009)
for x in [4.728,5.323]:
    B("Pantry slab fronts",x,-1.602,1.42,.56,.054,2.56,oak,.012)
    B("Pantry bronze handle",x+.18,-1.566,1.205,.016,.039,.365,lip,.006)
B("Kitchen base carcass",5.377,.05,.474,.689,3.23,.81,charcoal,.009)
B("Quartzite counter slab",5.348,.05,.923,.721,3.28,.100,marble,.029)
for j in range(6):
    z=-1.26+j*.521
    for h,t in [(.39,.605),(.775,.145)]:
        B("Veneer drawer front",5.002,z,h,.051,.481,t,oak,.009)
        B("Drawer recessed pull",4.967,z,h+t/2-.048,.029,.144,.013,lip,.006)
B("Quartzite splashback",5.725,-1.18,1.27,.042,.63,.60,marble,.005)
B("Kitchen upper cupboards",5.544,-.99,2.316,.351,.942,.668,oak,.013)
B("Black induction surface",5.36,-.88,.982,.486,.565,.019,tv,.013)
for x in [5.24,5.48]:
    for z in [-1.03,-.72]:
        lathe("Induction coil mark",x,z,[(.994,.093),(.994,.099)],trim,N=26)
B("Undermount shutoff surround",5.37,.147,.984,.437,.53,.019,trim,.016)
B("Recessed sink bowl",5.362,.147,.996,.354,.45,.012,tv,.031)
rod("Bronze sink mixer upright",(5.61,.117,.986),(5.61,.117,1.285),.015,lip)
rod("Mixer horizontal swivel",(5.61,.117,1.285),(5.438,.117,1.285),.015,lip)
rod("Mixer nozzle",(5.438,.117,1.285),(5.438,.117,1.23),.012,lip)
B("Oiled cutting board",5.36,1.14,.986,.31,.43,.028,oak,.013,12)
for x,z in [(5.30,1.08),(5.39,1.20),(5.30,1.24)]:ell("Lemon",x,z,1.052,.038,.054,.045,mat("Citrus "+str(z),"bc9c45",.83),10,6)
B("Island / veneer plinth",3.887,.49,.502,.615,1.73,.82,oak,.013)
B("Island / quartzite top",3.887,.49,.948,.823,1.93,.09,marble,.036)
for z in [-.43,1.41]:B("Island waterfall reveal",3.887,z,.499,.823,.072,.88,marble,.021)
lathe("Island glass fruit bowl",3.87,.20,[(.994,.052),(1.015,.095),(1.08,.139),(1.133,.163),(1.141,.164),(1.138,.154),(1.08,.127),(1.012,.06),(1.01,0)],blue)
for x,z in [(3.80,.21),(3.89,.12),(3.93,.244)]: ell("Pear",x,z,1.14,.052,.052,.070,green,12,8)
# Sleeping room
roomPanel=mat("Bedroom chalk wall","ded6c7",.84)
B("Bedroom pale wool rug",.02,-4.62,.062,2.91,2.31,.034,rug,.02)
B("Bed oak floats",.25,-5.06,.226,1.90,2.12,.257,oak,.06)
B("Bed linen mattress",.25,-5.05,.46,1.78,2.04,.268,cream,.125)
B("Bed wrap headboard",.25,-6.114,.755,1.99,.162,1.04,fabric,.060)
for x in [-.198,.691]:
    p=B("Soft pillows",x,-5.71,.649,.78,.48,.152,cream,.073);p.rotation_euler.x=.15
B("Feather-filled sage coverlet",.25,-4.82,.616,1.92,1.45,.148,green,.070)
B("Soft coverlet drape left",-.677,-4.82,.49,.096,1.43,.34,green,.043)
B("Soft coverlet drape right",1.174,-4.82,.49,.096,1.43,.34,green,.043)
B("Rust and linen bed throw",.25,-4.17,.706,1.98,.438,.067,rust,.026)
for z in [-4.33,-4.20,-4.06]:B("Shadow in woven throw",.25,z,.744,1.88,.019,.013,fabric,.005)
for x in [-1.15,1.62]:
    B("Bedside drawer case",x,-5.84,.373,.53,.491,.45,oak,.035)
    B("Bedside bronze pull",x,-5.581,.39,.118,.032,.028,lip,.007)
    turned("Bedside lamp base",x,-5.93,.634,.093,.064,lip)
    rod("Bedroom lamp stem",(x,-5.93,.65),(x,-5.93,.96),.014,black)
    lathe("Bedside shade",x,-5.93,[(.92,.136),(1.112,.086),(1.112,.081),(.92,.129)],paper)
B("Bedroom integrated cabinet",1.982,-4.16,1.33,.45,1.51,2.55,charcoal,.010)
for z in [-4.70,-4.31,-3.92,-3.53]:
    B("Bedroom closet front",1.729,z,1.33,.043,.376,2.48,oak,.006)
    B("Bedroom closet bronze pull",1.69,z+.128,1.14,.032,.013,.32,lip,.005)
# Bathroom: wet-room tile, vanity, toilet, fixed glass panel with open shower entrance.
for j in range(4):
    for i in range(7):
        z=-6.29+i*.451;h=.277+j*.447
        B("Handmade bathroom wall tile",2.39,z,h,.022,.444,.441,tile,.003)
B("Floating vanity box",2.773,-4.94,.632,.694,1.39,.44,oak,.035)
B("Vanity counter",2.766,-4.94,.883,.73,1.42,.075,marble,.019)
for z in [-5.282,-4.964,-4.626]:B("Vanity cove handle",3.135,z,.668,.013,.195,.019,lip,.004)
lathe("Quartz composite basin",2.795,-4.94,[(.92,.065),(.95,.139),(1.015,.196),(1.052,.20),(1.054,.189),(1.031,.177),(.97,.122),(.959,.048),(.956,0)],white,36,1.31)
rod("Vanity tap stem",(2.537,-4.94,.924),(2.537,-4.94,1.187),.015,lip)
rod("Vanity tap arm",(2.537,-4.94,1.187),(2.700,-4.94,1.187),.014,lip)
B("Arched mirror back",2.42,-4.94,1.626,.035,1.02,1.054,trim,.015)
B("Mirror silver glass",2.445,-4.94,1.628,.017,.962,.997,mat("Silver-backed mirror","a8a69d",.14,.63),.015)
B("Walk-in shower threshold",4.914,-5.20,.068,1.53,.082,.052,stone,.011)
frame("Fixed clear shower screen",'x',-5.20,4.40,5.66,.09,2.29,1,.055,.029,pane=True)
for t in [0,1,2,3]:
    B("Dark charcoal floor drain",5.269+t*.052,-5.98,.063,.040,.22,.012,black,.001)
rod("Shower riser",(5.57,-5.90,1.02),(5.57,-5.90,2.15),.015,lip)
rod("Shower suspended arm",(5.57,-5.90,2.15),(5.24,-5.90,2.15),.019,lip)
turned("Rain shower rose",5.24,-5.90,2.113,.121,.028,lip)
B("Close-coupled toilet cistern",3.48,-6.10,.653,.37,.178,.435,white,.060)
ell("Sculptural toilet bowl",3.48,-5.856,.41,.201,.34,.166,white,24,12)
ell("Toilet seat void detail",3.48,-5.797,.530,.124,.197,.022,tv,24,12)
lathe("Washroom terracotta planter",3.345,-3.58,[(.052,.12),(.08,.13),(.38,.17),(.39,.172),(.39,.159),(.31,.145),(.30,0)],rust,25)
B("Rolled towels shelf",3.15,-3.405,1.12,.76,.208,.075,oak,.009)
for x in [2.918,3.111,3.301]:
    rod("Rolled cotton towels",(x,-3.308,1.224),(x,-3.457,1.224),.071,cream,.073,18)
# Landscape and architectural lighting
C=GARDEN
def raised(n,x,z,w,d):
    B(n+" cast stone container",x,z,.15,w,d,.31,stone,.023)
    B(n+" planting soil",x,z,.308,w-.095,d-.095,.018,earth,.013)
def tuft(x,z,y,s,colors,count=18):
    vs=[];fs=[]
    for i in range(count):
        a=random.random()*math.tau
        w=random.uniform(.009,.028)*s;h=random.uniform(.11,.46)*s
        dis=random.uniform(.09,.25)*s;b=.06*s
        r=random.uniform(0,b)
        x0=x+math.cos(a)*r;z0=z+math.sin(a)*r
        dx=math.cos(a)*dis;dz=math.sin(a)*dis
        ux=math.cos(a+math.pi/2)*w;uz=math.sin(a+math.pi/2)*w
        j=len(vs)
        vs.extend([v(x0-ux,z0-uz,y),v(x0+ux,z0+uz,y),v(x0+dx*.33+ux*.66,z0+dz*.33+uz*.66,y+h*.63),v(x0+dx*.33-ux*.66,z0+dz*.33-uz*.66,y+h*.63),v(x0+dx,z0+dz,y+h)])
        fs.extend([(j,j+1,j+2,j+3),(j+3,j+2,j+4)])
    o=mesh("Lomandra / individual arching grass blades",vs,fs,colors[0])
    for m in colors[1:]:o.data.materials.append(m)
    for i,f in enumerate(o.data.polygons):
        if i%2==0:c=random.randrange(len(colors))
        f.material_index=c
def leafspray(x,z,h,r):
    vs=[];fs=[]
    for i in range(72):
        a=random.random()*math.tau;rr=random.uniform(.02,1)**.5
        xx=x+math.cos(a)*rr*r; zz=z+math.sin(a)*rr*r
        yy=h+random.gauss(0,.24)*r
        u=random.uniform(-1,1);a=random.random()*math.tau;l=random.uniform(.038,.09);w=l*random.uniform(.13,.34)
        dx=math.cos(a)*l;dz=math.sin(a)*l; wx=math.sin(a)*w;wz=math.cos(a)*w;k=len(vs)
        vs.extend([v(xx-dx,zz-dz,yy-u*l),v(xx+wx,zz-wz,yy),v(xx+dx,zz+dz,yy+u*l),v(xx-wx,zz+wz,yy),v(xx,zz,yy-.016)])
        fs.extend([(k,k+1,k+4),(k+1,k+2,k+4),(k+2,k+3,k+4),(k+3,k,k+4)])
    o=mesh("Gum-leaf clusters",vs,fs,leaves[0])
    for m in leaves[1:]:o.data.materials.append(m)
    for i,f in enumerate(o.data.polygons):
        if i%4==0:c=random.randrange(len(leaves))
        f.material_index=c
def tree(x,z,y,sc):
    def P(p):a,b,h=p;return x+a*sc,z+b*sc,y+h*sc
    trunk=[(0,0,0),(.058,.025,.54),(.15,.10,1.10),(.12,.13,1.63),(.23,.12,2.42)]
    for i,(a,b) in enumerate(zip(trunk,trunk[1:])):
        rod("Paperbark trunk taper",P(a),P(b),sc*(.085-i*.014),bark,sc*(.072-i*.014),11)
    for i in range(9):
        aa=i*2.39996;rr=random.uniform(.54,1.20);x2=math.cos(aa)*rr;z2=math.sin(aa)*rr
        start=trunk[2 if i<5 else 3]; mid=(.58*x2,.50*z2,1.72+.077*i); end=(x2,z2,2.21+.103*i)
        rod("Paperbark articulated limb",P(start),P(mid),.029*sc,bark,.015*sc,8)
        rod("Paperbark articulated limb",P(mid),P(end),.015*sc,bark,.005*sc,8)
        for j in range(3):
            u=(x2+random.uniform(-.27,.26),z2+random.uniform(-.23,.26),end[2]+random.uniform(-.09,.32))
            rod("Paperbark twig",P(mid),P(u),.007*sc,bark,.0012,6)
            xx,zz,yy=P(u);leafspray(xx,zz,yy,random.uniform(.25,.38)*sc)
    for j in range(5):
        x1,z1,y1=P((.22+random.uniform(-.27,.27),.12+random.uniform(-.24,.24),2.60+random.uniform(-.24,.40)))
        leafspray(x1,z1,y1,sc*.32)
raised("Central planter",.84,-1.37,2.78,1.79)
tree(.87,-1.46,.33,.95)
for j in range(27):tuft(.84+random.uniform(-1.25,1.25),-1.37+random.uniform(-.77,.77),.326,random.uniform(.36,1.03),leaves,random.randint(12,18))
raised("Street linear bed",4.28,7.27,3.66,.95)
raised("Street side bed",-6.18,7.22,.81,1.39)
for j in range(43):
    if j>31:x,z=-6.18+random.uniform(-.32,.32),7.22+random.uniform(-.54,.54)
    else:x,z=4.28+random.uniform(-1.65,1.65),7.27+random.uniform(-.40,.40)
    tuft(x,z,.325,random.uniform(.65,1.52),leaves)
tree(4.84,7.29,.33,1.16)
for j in range(52):
    x=random.choice([-6.47,6.52])+random.uniform(-.48,.48)
    z=random.uniform(-7.5,6.15)
    tuft(x,z,-.01,random.uniform(.54,1.14),leaves,14)
for j in range(25):tuft(random.uniform(-6.6,6.6),-7.75,-.002,random.uniform(.6,1.15),leaves,14)
B("Courtyard cantilever oak bench",2.67,.83,.452,.69,1.61,.082,oak,.018)
for z in [.23,1.43]:B("Courtyard dark pedestal",2.70,z,.229,.55,.112,.37,trim,.007)
for i in range(6):B("Open rainwater slat",2.408+i*.105,.83,.496,.012,1.55,.007,charcoal)
for j in range(31):
   x=random.uniform(-.34,2.04);z=random.uniform(-2.05,-.65)
   ell("Rounded river stone",x,z,.329,.024+random.random()*.041,.024+random.random()*.050,random.uniform(.013,.037),random.choice((stone,concrete,bark)),7,4)
tuft(3.34,-3.58,.384,1.05,leaves,24)
# Camera/lighting rig for editorial stills.
C=LIGHT
def area(n,p,q,powr,sz,color):
    d=bpy.data.lights.new(n,'AREA');d.energy=powr;d.shape='DISK';d.size=sz;d.color=color
    o=bpy.data.objects.new(n,d);C.objects.link(o);o.location=v(*p);o.rotation_euler=(Vector(v(*q))-Vector(o.location)).to_track_quat('-Z','Y').to_euler()
    return o
def camera(n,p,q,f=31,ortho=None):
    d=bpy.data.cameras.new(n);d.lens=f;d.clip_start=.035;d.clip_end=160
    if ortho:d.type='ORTHO';d.ortho_scale=ortho
    o=bpy.data.objects.new(n,d); C.objects.link(o);o.location=v(*p);o.rotation_euler=(Vector(v(*q))-Vector(o.location)).to_track_quat('-Z','Y').to_euler()
    return o
world=bpy.data.worlds.new("Warm Melbourne midday");world.use_nodes=True;s.world=world
# Bright overcast sky and directional sun supply shaped shadows without deep black corners.
world.node_tree.nodes.get('Background').inputs[0].default_value=(.63,.73,.91,1)
world.node_tree.nodes.get('Background').inputs[1].default_value=.52
sun=bpy.data.lights.new("Sun from street","SUN");sun.energy=2.0;sun.angle=.12;sun.color=(1,.85,.68)
sunO=bpy.data.objects.new("Sun from street",sun);C.objects.link(sunO);sunO.rotation_euler=Vector(v(.44,-.78,-1)).to_track_quat('-Z','Y').to_euler()
area("Diffuse sky from courtyard",(0,.1,5),(0,0,0),620,5.4,(.84,.93,1))
area("Street-light bounce",(-.3,7.66,2.88),(0,3.74,1.04),340,4.3,(1,.89,.72))
for n,x,z,p in [("Living",-.7,4.94,45),("Foyer",-4.45,4.52,35),("Bedroom",.1,-5.1,60),("Dining",2.05,5.15,50),("Kitchen",4.53,.3,60),("Bath",4.17,-4.87,50),("Gallery",-4.35,-2.2,34)]:
    area(n+" diffuse fixture",(x,z,2.69),(x,z,.18),p,2.0,(1,.86,.70))
    C=FIT
    for xx in ([x-.42,x+.42] if n in ("Living","Dining","Kitchen") else [x]):
        turned(n+" recessed light trim",xx,z,2.744,.064,.023,trim,N=24)
        turned(n+" recessed light diffuser",xx,z,2.733,.050,.009,paper,N=24)
    C=LIGHT
cams={
"exterior":camera("Street architectural view",(-10.15,15.1,6.5),(0,.85,1.28),30),
"courtyard":camera("Courtyard eye-level",(-2.16,2.38,1.665),(.94,-1.27,1.20),25),
"living":camera("Living from courtyard",(-2.44,3.53,1.66),(.58,5.48,1.14),25),
"kitchen":camera("Kitchen editorial lens",(4.42,2.69,1.67),(4.80,-1.32,1.31),23),
"bedroom":camera("Bedroom editorial lens",(-1.72,-4.51,1.65),(.40,-5.83,1.14),25),
"bath":camera("Bath editorial lens",(5.33,-3.64,1.64),(3.36,-5.47,1.18),22),
"plan":camera("Top-down plan",(.0001,.0001,21),(0,0,0),38,19.5)}
cams["plan"].rotation_euler=(0,0,0)
s.camera=cams['exterior']
s.render.engine='CYCLES';s.cycles.samples=22;s.cycles.use_denoising=False
s.cycles.max_bounces=7;s.cycles.transparent_max_bounces=8
s.render.resolution_x=1050;s.render.resolution_y=720;s.render.resolution_percentage=100
s.render.image_settings.file_format='PNG'
s.render.threads_mode='FIXED';s.render.threads=6
s.view_settings.view_transform='AgX';s.view_settings.exposure=.25
bpy.ops.wm.save_as_mainfile(filepath=str(D/"courtyard-house.blend"),compress=True)
# Export with editable room furniture still separated in the saved Blender source.
# Consolidate visible render meshes with identical materials in the GLB to reduce draw calls.
deps=bpy.context.evaluated_depsgraph_get()
sources=[o for o in s.objects if o.type=='MESH']
groups={}
for o in sources:
    evaluated=o.evaluated_get(deps)
    med=evaluated.to_mesh(preserve_all_data_layers=True,depsgraph=deps)
    med.calc_loop_triangles()
    uvl=med.uv_layers.active
    tr=evaluated.matrix_world
    normTr=tr.to_3x3().inverted_safe().transposed()
    for triangle in med.loop_triangles:
        ma=med.materials[triangle.material_index]
        vs,uvs,norms=groups.setdefault(ma,([],[],[]))
        for vi,li in zip(triangle.vertices,triangle.loops):
            vs.append(tr @ med.vertices[vi].co)
            uvs.append(uvl.data[li].uv[:] if uvl else (0,0))
            norms.append((normTr @ med.corner_normals[li].vector).normalized())
    evaluated.to_mesh_clear()
C=col("GLB optimized static batches")
bpy.ops.object.select_all(action='DESELECT')
for ma,(vs,uvs,norms) in groups.items():
    verts=[];faces=[];luv=[];norm=[];seen={}
    for i in range(0,len(vs),3):
        ids=[]
        for j in range(i,i+3):
            p=vs[j]; u=uvs[j]; n=norms[j]
            key=tuple(round(x,6) for x in (*p,*u,*n))
            idx=seen.get(key)
            if idx is None:idx=len(verts);seen[key]=idx;verts.append(p);norm.append(n)
            ids.append(idx)
        if len(set(ids))<3:continue
        faces.append(ids);luv.extend(uvs[i:i+3])
    o=mesh(ma.name,verts,faces,ma);o.data.normals_split_custom_set_from_vertices(norm)
    uv=o.data.uv_layers.new()
    uv.data.foreach_set('uv',[a for u in luv for a in u])
    for p in o.data.polygons:p.use_smooth=True
    o.select_set(True)
bpy.ops.export_scene.gltf(filepath=str(D/"courtyard-house-raw.glb"),export_format='GLB',use_selection=True,export_cameras=False,export_lights=False,export_animations=False,export_yup=True,export_apply=True)
