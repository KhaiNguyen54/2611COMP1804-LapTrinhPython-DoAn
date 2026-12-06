"""Original narrow Melbourne terrace; all coordinates are metres in Blender Z-up."""
import bpy, bmesh, math, random, json, os, sys
from mathutils import Vector
from pathlib import Path
from collections import defaultdict
from math import sin,cos,pi
D = Path(__file__).resolve().parent
rng = random.Random(833)
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
CL={}
for n in ['Site','Heritage façade','Shell and openings','Roof and ceilings','Interior joinery','Furniture','Garden','Cameras','Lights']:
    c=bpy.data.collections.new(n);bpy.context.scene.collection.children.link(c);CL[n]=c
cur='Shell and openings'
def link(name, data):
    o=bpy.data.objects.new(name,data);CL[cur].objects.link(o);return o
def col(h):
    sr=[int(h[i:i+2],16)/255 for i in (0,2,4)]
    return tuple(x/12.92 if x<=.04045 else ((x+.055)/1.055)**2.4 for x in sr)
def mat(n,h,r=.54,m=0,noise=0,alpha=1,emit=0):
    M=bpy.data.materials.new(n);M.use_nodes=True;M.diffuse_color=(*col(h),alpha)
    p=M.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value=M.diffuse_color;p.inputs['Roughness'].default_value=r;p.inputs['Metallic'].default_value=m;p.inputs['Alpha'].default_value=alpha
    if emit:
        p.inputs['Emission Color'].default_value=(*col(h),1);p.inputs['Emission Strength'].default_value=emit
    if noise:
        nt=M.node_tree;tex=nt.nodes.new('ShaderNodeTexNoise');tex.inputs['Scale'].default_value=noise
        coord=nt.nodes.new('ShaderNodeTexCoord');nt.links.new(coord.outputs['Object'],tex.inputs['Vector'])
        bump=nt.nodes.new('ShaderNodeBump');bump.inputs['Strength'].default_value=.24;bump.inputs['Distance'].default_value=.012;nt.links.new(tex.outputs['Fac'],bump.inputs['Height']);nt.links.new(bump.outputs['Normal'],p.inputs['Normal'])
    return M
plaster=mat('Lime plaster','DDD9CC',.76,noise=38)
paint=mat('Eggshell woodwork','EDE6D4',.45,noise=45)
sage=mat('Muted green cabinetry','667061',.45)
warmwhite=mat('Chalk off-white','ECE8DD',.52)
stucco=mat('Sandstone ornamental render','CAD1C2',.64,noise=68)
redbrick=[mat('Kiln brick %d'%i,v,.83,noise=70) for i,v in enumerate(['8F503E','985640','93523D','864734','A5624B','985343','A2634E'])]
creambrick=[mat('Cream brick %d'%i,v,.82,noise=65) for i,v in enumerate(['CEB188','C5A682','D2BD98'])]
mortar=mat('Warm grey recessed mortar','AC9B85',.82,noise=85)
iron=mat('Painted graphite cast iron','283336',.48,.25)
black=mat('Blackened steel','303534',.41,.48)
metal=mat('Patinated brass','B49258',.28,.57)
roofmat=mat('Zinc standing seam','626967',.58,.38)
glass=mat('Clear low-iron glazing','BDD5D3',.13,.1,alpha=.21)
oak=[mat('Oak plank %d'%i,v,.47,noise=102) for i,v in enumerate(['BA9268','B98D63','B2885F','C6A176','BA936A','AE865F'])]
walnut=mat('Smoked timber','6A4835',.53,noise=82)
lightoak=mat('Natural white oak','D0AC80',.54,noise=80)
terracotta=mat('Burnished terracotta','AD6550',.62,noise=74)
stone=mat('Honed travertine','C5B8A4',.48,noise=63)
sill=mat('Honed bluestone','6C7578',.55,noise=68)
linen=mat('Oatmeal linen','D9CEB7',.93,noise=124)
beige=mat('Bone cotton','EEE6DB',.93,noise=95)
olive=mat('Olive velvet','727C60',.88,noise=103)
teal=mat('Deep blue oxidized glaze','3B585B',.48)
stripes=mat('Rust fabric','9B543E',.87,noise=100)
paper=mat('Japanese paper lantern','F1DFC2',.52,emit=.32)
tile=mat('Handmade white tile','D8D7CA',.41,noise=120)
grout=mat('Fine warm grout','A7A498',.82)
road=mat('Asphalt','737875',.92,noise=86)
grass=mat('Garden soil and ground cover','556544',.9,noise=60)
ground=mat('Natural clay soil','69564A',.95,noise=73)
fol=[mat('Foliage %d'%i,v,.77) for i,v in enumerate(['45604A','596D4C','777F50','667D57','4F6B57','849865'])]
clay=mat('Fired ceramic','B97451',.63)
darks=mat('Shadow joints','494943',.9)
chalk=mat('Terrazzo marble basin','F0EBDE',.2)
water=mat('Silver mirror','BBC7C8',.11,.8)
batches=defaultdict(list)
def batch(n,x,y,z,a,b,c,m):
    if min(a,b,c)>1e-5:batches[(cur,n,m)].append((x,y,z,a,b,c))
VEC=[(-1,-1,-1),(-1,-1,1),(-1,1,-1),(-1,1,1),(1,-1,-1),(1,-1,1),(1,1,-1),(1,1,1)]
FACE=[(0,2,6,4),(1,5,7,3),(0,4,5,1),(2,3,7,6),(0,1,3,2),(4,6,7,5)]
def mesh(n,v,f,m):
    me=bpy.data.meshes.new(n);me.from_pydata(v,[],f);me.update();o=link(n,me);me.materials.append(m);return o
def box(n,x,y,z,a,b,c,m,bevel=0,rot=0):
    v=[(i*a/2,j*b/2,k*c/2) for i,j,k in VEC];o=mesh(n,v,FACE,m);o.location=(x,y,z);o.rotation_euler[2]=rot
    if bevel:
        mod=o.modifiers.new('Soft real edges','BEVEL');mod.width=bevel;mod.segments=3;mod.affect='EDGES'
        mod=o.modifiers.new('Weighted normals','WEIGHTED_NORMAL');mod.keep_sharp=True
    return o
def xx(n,x0,x1,y,z0,z1,t,m):return box(n,(x0+x1)/2,y,(z0+z1)/2,x1-x0,t,z1-z0,m)
def yy(n,x,y0,y1,z0,z1,t,m):return box(n,x,(y0+y1)/2,(z0+z1)/2,t,y1-y0,z1-z0,m)
def cyl(n,x,y,z,r,d,m,nv=24,top=None):
    R=top if top is not None else r
    v=[(r*cos(i*2*pi/nv),r*sin(i*2*pi/nv),-d/2) for i in range(nv)]+[(R*cos(i*2*pi/nv),R*sin(i*2*pi/nv),d/2) for i in range(nv)]
    f=[tuple(range(nv-1,-1,-1)),tuple(range(nv,nv*2))]+[(i,(i+1)%nv,(i+1)%nv+nv,i+nv) for i in range(nv)]
    o=mesh(n,v,f,m);o.location=(x,y,z)
    for p in o.data.polygons[2:]:p.use_smooth=True
    return o
def rod(n,a,b,r,m,nv=12):
    p,q=Vector(a),Vector(b);o=cyl(n,*((p+q)*.5),r,(q-p).length,m,nv)
    o.rotation_euler=(q-p).to_track_quat('Z','Y').to_euler();return o
icos={}
def ico(n,x,y,z,rx,ry,rz,m,sub=2):
    k=(m.name,sub)
    if k not in icos:
        me=bpy.data.meshes.new('Reusable faceted blank / '+m.name)
        bm=bmesh.new();bmesh.ops.create_icosphere(bm,subdivisions=sub,radius=1.0)
        bm.to_mesh(me);bm.free();me.materials.append(m)
        for p in me.polygons:p.use_smooth=True
        icos[k]=me
    o=link(n,icos[k]);o.location=(x,y,z);o.scale=(rx,ry,rz);return o
def polyline(n,pts,r,m):
    c=bpy.data.curves.new(n,'CURVE');c.dimensions='3D';c.resolution_u=1;c.bevel_depth=r;c.bevel_resolution=1
    s=c.splines.new('POLY');s.points.add(len(pts)-1)
    for p,v in zip(s.points,pts):p.co=(*v,1)
    o=link(n,c);c.materials.append(m)
    return o
def picture(x,y,z,w,h,ang=0,variant=0):
    o=box('Oak artwork frame',x,y,z,w,.033,h,walnut,.008,ang)
    def loc(u,v,d):
        return x+cos(ang)*u-sin(ang)*d,y+sin(ang)*u+cos(ang)*d,z+v
    mats=[teal,olive,terracotta,linen]
    box('Gesso artwork',*loc(0,0,-.023),w-.05,.009,h-.05,beige,rot=ang)
    for i in range(4):
        q=(i-1.5)*w*.155
        box('Abstract pigment',*loc(q,(i%2-.5)*h*.15,-.030),w*.112,.008,h*(.22+.10*(i%3)),mats[(i+variant)%4],rot=ang)
def drape(x,y,w,z0,z1,m,depth=.043):
    verts=[];faces=[];N=44
    for k in range(N+1):
        a=k/N
        p=y+depth*sin(a*pi*10)
        verts.extend([(x+(a-.5)*w,p,z0),(x+(a-.5)*w*.84,p,z1)])
        if k:faces.append((2*k-2,2*k,2*k+1,2*k-1))
    o=mesh('Natural-fall linen curtain',verts,faces,m);s=o.modifiers.new('Fabric thickness','SOLIDIFY');s.thickness=.006
    for p in o.data.polygons:p.use_smooth=True
def text_mesh(n,s,x,y,z,sz,m,rot=(pi/2,0,0)):
    c=bpy.data.curves.new(n,'FONT');c.body=s;c.size=sz;c.align_x='CENTER';c.extrude=.001
    o=link(n,c);c.materials.append(m);o.location=(x,y,z);o.rotation_euler=rot
def squiggle(n,x,y,z,s,m,flip=False):
    pts=[]
    for i in range(28):
        t=i/27;a=1.25*pi*t;r=s*(1-.94*t)
        pts.append((x+(1 if flip else -1)*r*cos(a),y,z+r*sin(a)))
    return polyline(n,pts,max(.006,s*.043),m)
def shade(n,x,y,z,r,depth):
    cyl(n,x,y,z,r,depth,paper,32,top=r*.72)
    for q in [-.46,.46]:
        cyl('Lantern binding',x,y,z+q*depth,r*(.86-q*.24),.009,metal,32)
    rod('Pendant drop',(x,y,z+depth*.48),(x,y,3.10),.008,black)
def plant(x,y,z,r,h,seed,ceramic=True):
    R=random.Random(seed)
    if ceramic:cyl('Unglazed ceramic planter',x,y,z+h*.15,r,h*.30,clay,20,top=r*1.2)
    top=z+h*.29 if ceramic else z
    for i in range(7):
        a=R.uniform(0,2*pi); dx=r*R.uniform(.45,1.8)*cos(a);dy=r*R.uniform(.45,1.8)*sin(a);cz=z+h*R.uniform(.65,1.11)
        rod('Potted olive twig',(x,y,top),(x+dx,y+dy,cz),.006,walnut,7)
        for j in range(5):
            f=.35+j*.147
            o=ico('Olive leaf cluster',x+dx*f+R.uniform(-.045,.045),y+dy*f+R.uniform(-.045,.045),top+(cz-top)*f,.075,.029,.012,R.choice(fol),1);o.rotation_euler=(pi/5,pi/4,R.random()*pi)

F=.18; ZCEIL=3.18
# Site edges, visible terraces, sandstone and bluestone pavers.
cur='Site'
box('Soil cutaway',0,0,-.49,10,29,.75,ground)
box('Bluestone street curb',0,-11.58,-.10,10,.24,.18,sill,.02)
box('Wet-look lane',0,-13.8,-.188,10,4.2,.09,road)
for i in range(18):
    batch('Panelled public footpath',-4.72+i*.555,-11.03,-.12,.547,1.02,.20,stone)
for i in range(25):
    batch('Basalt edging',-4.78+i*.4,-11.39,-.06,.393,.125,.13,sill)
box('Front planting substrate',0,-10.75,-.125,5.5,.55,.20,grass)
box('Garden soil level',0,10.98,-.125,5.50,4.16,.20,grass)
for i,(width,Y,Z) in enumerate([(1.12,-10.91,-.035),(1.06,-10.61,.035)]):
    box('Bluestone entry step %d'%i,2.04,Y,Z,width,.29,.16,sill,.019)
box('Verandah tile bed',0,-9.63,.085,5.45,1.78,.15,sill)
for i in range(35):
    for j in range(10):
        X=-2.635+i*.155;Y=-10.37+j*.166
        m=terracotta if (i+j)%2 else stone
        if i in [0,1,33,34] or j in [0,9]:m=teal if (i+j)%4 in [0,1] else sill
        batch('Tessellated verandah tiles',X,Y,.166,.151,.162,.014,m)
box('Plinth / suspended floor',0,.03,.017,5.52,17.59,.29,mortar)
box('Rear timber terrace frame',0,9.86,.042,5.46,2.04,.23,walnut)
for i in range(42):
    X=-2.672+i*.130
    batch('Decking',X,9.9,.16,.123,2.02,.041,oak[i%len(oak)])
box('Garden transition step',1.71,10.995,.025,1.62,.31,.14,sill,.018)
for i in range(7):
    box('Garden stepping stone',1.80+(i%2)*.11,11.14+i*.29,-.014,.83,.264,.095,stone,.015)
cur='Shell and openings'
LOW=-8.74; REAR=8.85; L=-2.70; R=2.70
# Party walls; rear dark brick and inside lime plaster skin.
for x in [L,R]:
    yy('Long masonry party wall',x,LOW,REAR,.15,3.3,.18,redbrick[0])
    yy('Warm lime plaster party-wall lining',x+(.103 if x<0 else -.103),LOW+.10,REAR-.10,.16,3.18,.033,plaster)
    yy('Victorian skirting / side',x+(.131 if x<0 else -.131),LOW+.18,2.55,.18,.333,.028,paint)
# Lime interior floor products
box('Underfloor acoustic slab',0,0,.147,5.19,17.46,.058,walnut)
for i in range(31):
    X=-2.51+i*.167
    starts=[-8.61];q=-8.61+rng.uniform(.4,1.7)
    while q<8.70:starts.append(q);q+=rng.uniform(1.5,3.1)
    starts.append(8.72)
    for ya,yb in zip(starts,starts[1:]):
        batch('Spotted gum floorboards',X,(ya+yb)/2,.186,.164,yb-ya-.004,.025,rng.choice(oak))
def wall_x(x,y0,y1,openings,top=ZCEIL,m=plaster):
    for ya,yb in zip([y0]+[b for _,b in openings],[a for a,_ in openings]+[y1]):
        if yb>ya:
            yy('Hall partition',x,ya,yb,.16,top,.14,m)
            for dx in [-.081,.081]:
                yy('Sculpted hall skirting',x+dx,ya,yb,.198,.323,.025,paint)
    for a,b in openings: yy('Lintel above timber doorway',x,a,b,2.32,top,.14,m)
def doorway_x(x,cy,w,leaf=True):
    for y in [cy-w/2,cy+w/2]:
        box('Timber door jamb',x,y,1.27,.22,.087,2.18,paint,.014)
    box('Double-stepped architrave head',x,cy,2.365,.225,w+.10,.101,paint,.016)
    box('Door threshold',x,cy,.204,.245,w-.060,.011,metal,.002)
    if leaf:
        Y=cy-w/2+.073
        box('Open Edwardian four-panel door',x-.42,Y,1.25,.825,.048,2.04,paint,.015)
        for dx in [-.21,.21]:
            for zz in [.8,1.66]:
                box('Raised door panel',x-.42+dx,Y+.03,zz,.326,.016,.64,plaster,.012)
        rod('Patinated knob spindle',(x-.785,Y-.033,1.18),(x-.785,Y+.066,1.18),.022,metal)
        ico('Antique brass knob',x-.785,Y+.069,1.18,.036,.025,.036,metal,2)
hallx=1.42
door_pts=[(-5.34,1.02),(-2.90,1.04),(.88,1.04)]
wall_x(hallx,LOW+.06,2.58,[(y-w/2,y+w/2) for y,w in door_pts])
for cy,w in door_pts: doorway_x(hallx,cy,w)
for Y in [-4.17,-.54,2.56]:
    xx('Private-room divider',L+.113,1.43,Y,.17,3.17,.16,plaster)
    for dy in [-.092,.092]:
        xx('Skirting across private room',L+.113,1.34,Y+dy,.195,.327,.026,paint)
# High interior transom at the rear hall end, preserving clear passage into the extension.
xx('Header between original hall and extension',1.49,R-.119,2.61,2.48,3.17,.16,plaster)
box('Lime-plaster hallway soffit',2.05,-3.18,3.158,1.105,11.66,.102,plaster)
for xx0 in [-.63]:
    box('Original ceiling linings',xx0,-3.05,3.17,4.10,11.43,.12,warmwhite)
for Y0,Y1 in [(2.61,5.33),(5.33,8.80)]:
    box('Contemporary shadow-lined ceiling',0,(Y0+Y1)/2,3.21,5.20,Y1-Y0,.12,warmwhite)
# Slim ceiling battens and coved cornices in heritage rooms.
for Y0,Y1 in [(-8.64,-4.27),(-4.08,-.62)]:
    for x in [-2.54,1.31]:
        box('Period cornice return',x,(Y0+Y1)/2,3.07,.073,Y1-Y0,.079,paint,.024)
    for y in [Y0,Y1]:
        box('Period cornice',-.62,y,3.07,3.88,.081,.081,paint,.026)
# Rear framed glazing; opening on eastern bay aligns with outside step.
for x in [-2.62,-1.68,-.51,.72,1.38,2.59]:
    box('Bronze-black rear mullion',x,8.84,1.48,.052,.15,2.60,black,.006)
for z in [.226,2.74]:
    box('Rear glazing head and sill',0,8.841,z,5.24,.16,.057,black,.009)
for a,b in [(-2.62,-1.68),(-1.68,-.51),(-.51,.72),(.72,1.38)]:
    box('Rear glass pane',(a+b)/2,8.84,1.491,b-a-.055,.012,2.47,glass)
xx('Rear architectural fascia',-2.70,2.70,8.86,2.77,3.35,.19,roofmat)
box('Rear opening flush threshold',1.976,8.84,.204,1.147,.22,.039,sill,.008)
# Heritage façade: masonry wall is split at true sash and front door apertures.
cur='Heritage façade'
sash_ranges=[(-2.265,-.990),(-.660,.615)]
entry=(1.48,2.55)
openings=[(a,b,.95,2.61) for a,b in sash_ranges]+[(entry[0],entry[1],.16,2.61)]
for a,b in zip([-2.73]+[v[1] for v in openings],[v[0] for v in openings]+[2.73]):
    xx('Full-depth front brick wall',a,b,LOW,.16,3.48,.25,mortar)
    xx('Front plaster liner',a,b,LOW+.14,.17,3.18,.028,plaster)
for i,(a,b,lo,hi) in enumerate(openings):
    if lo>.2: 
        xx('Wall below original sash',a,b,LOW,.16,lo,.25,mortar)
        xx('Sash breast plaster',a,b,LOW+.14,.17,lo,.028,plaster)
    xx('Masonry over opening',a,b,LOW,hi,3.48,.25,mortar)
    xx('Top plaster liner',a,b,LOW+.14,hi,3.18,.028,plaster)
for j in range(42):
    z=.196+j*.078;x=-2.88-.112*(j%2)
    while x<2.67:
        a=max(-2.735,x);b=min(2.735,x+.225)
        runs=[(a,b)]
        for aa,bb,lo,hi in openings:
            if lo-.034<z<hi+.033:
                runs=[seg for c,d in runs for seg in [(c,min(d,aa)),(max(c,bb),d)] if seg[1]>seg[0]+.005]
        for a,b in runs:
            m=rng.choice(creambrick if j in [9,10,28,29,37] or min(abs(a+2.72),abs(b-2.72))<.17 else redbrick)
            batch('Flemish-red bi-chrome facade bricks',(a+b)/2,LOW-.138+rng.uniform(-.002,.002),z,b-a-.005,.039,.070,m)
        x+=.232
for a,b in sash_ranges:
    x=(a+b)/2;w=b-a
    box('Carved stone sash lintel',x,LOW-.175,2.632,w+.13,.158,.101,stucco,.019)
    box('Sloped bluestone sill',x,LOW-.16,.922,w+.17,.235,.109,sill,.019)
    for q in [a+.051,b-.051]:
        box('Sash jamb',q,LOW,1.775,.102,.236,1.62,paint,.013)
        for k in range(5):
            box('Ivory quoins',q+(-.063 if q<x else .063),LOW-.173,1.047+k*.32,.18,.066,.09,creambrick[k%3],.008)
    for zz in [1.005,1.777,2.557]:
        box('Sash meeting rail / head / sill',x,LOW,zz,w-.129,.167,.065,paint,.007)
    for zz in [1.383,2.165]:
        box('Single timber glazing bar',x,LOW,zz,.034,.104,.713,paint,.005)
        box('Sash window glass',x+.007,LOW+.017,zz,w-.221,.009,.72,glass)
    rod('Sash lift', (x-.09,LOW+.09,1.80),(x+.09,LOW+.09,1.80),.013,metal)
    for m in [-1,1]:
        drape(x+m*w*.409,LOW+.25,w*.27,.28,2.77,linen)
for X in [entry[0]+.041,entry[1]-.041]:
    box('Front entry timber jamb',X,LOW,1.41,.082,.242,2.51,paint,.014)
box('Front door glazed transom bar',2.015,LOW,2.401,1.004,.167,.071,paint,.012)
box('Front door fanlight frame',2.01,LOW,2.583,1.08,.193,.061,paint,.010)
box('Glazed transom above entry',2.012,LOW,2.494,.958,.015,.135,glass)
box('Blonde oak open front door',2.52,LOW+.475,1.285,.066,.933,2.13,sage,.012)
for y in [-8.31,-7.988]:
    for zz in [.8,1.665]:
        box('Green inset front door panel',2.478,y,zz,.018,.243,.61,olive,.009)
ico('Front brass knob',2.448,LOW+.794,1.19,.029,.031,.031,metal,2)
# Cornice and a shaped Italianate parapet with decorative pilasters.
for zz,h,w,d in [(3.28,.12,5.58,.11),(3.402,.10,5.73,.27),(3.51,.08,5.65,.20),(4.07,.095,5.57,.23)]:
    box('Moulded facade string course',0,LOW-.164,zz,w,d,h,stucco,.023)
box('Stucco parapet field',0,LOW-.088,3.786,5.43,.25,.55,stucco,.013)
for x in [-2.55,2.55]:
    box('Italianate pier',x,LOW-.231,3.79,.306,.174,.697,stucco,.027)
    for z in [3.43,4.124]:
        box('Pier cap',x,LOW-.283,z,.44,.29,.108,stucco,.019)
    cyl('Parapet urn foot',x,LOW-.245,4.206,.103,.109,stucco,24)
    cyl('Turned classical urn',x,LOW-.245,4.33,.082,.145,stucco,24,top=.141)
    cyl('Urn lip',x,LOW-.245,4.411,.148,.051,stucco,24)
    ico('Urn finial',x,LOW-.245,4.486,.069,.069,.075,stucco,2)
for i in range(24):
    x=-2.28+i*.198
    box('Cornice dentil',x,LOW-.292,3.603,.101,.074,.09,stucco,.009)
box('Recessed name tablet',0,LOW-.226,3.815,1.65,.041,.361,stucco,.045)
text_mesh('Property name engraving','A R D E N',0,LOW-.256,3.766,.132,iron)
for xr in [-1.45,1.45]:
    squiggle('Stucco arabesque',xr,LOW-.225,3.82,.135,creambrick[2],xr<0)
    for dx in [-.072,.072]:ico('Raised stucco acanthus bead',xr+dx,LOW-.226,3.872,.082,.017,.05,stucco,2)
text_mesh('Enamel property number','07',2.375,LOW-.181,2.798,.145,iron)
box('Front brass letter slot',2.22,LOW-.181,2.711,.29,.015,.068,metal,.009)
box('Verandah gutter',0,-10.49,2.580,5.65,.127,.094,iron,.021)
for i in range(71):
    x=-2.77+i*.079
    pts=[(x,-10.50+(9-j)*.187,2.61+.41*((9-j)/9)**.54) for j in range(10)]
    polyline('Corrugated bullnose iron sheet',pts,.042,roofmat)
for x in [-2.635,-.858,.913,2.635]:
    cyl('Cast iron fluted post',x,-10.45,1.394,.048,2.389,iron,16)
    cyl('Column foot',x,-10.45,.284,.079,.236,iron,16,top=.065)
    for z in [.431,2.497,2.565]:cyl('Cast ornament collar',x,-10.45,z,.076,.044,iron,16)
    for j in range(8):
        t=2*pi*j/8
        rod('Column flute',(x+.044*cos(t),-10.45+.044*sin(t),.439),(x+.044*cos(t),-10.45+.044*sin(t),2.49),.006,iron,8)
    for dx in [-1,1]:
        if abs(x+dx*.15)<2.72: squiggle('Diagonal verandah bracket',x+dx*.17,-10.452,2.37,.17,iron,dx==1)
for i in range(15):
    x=-2.50+i*.355
    squiggle('Cast iron lace spiral',x,-10.448,2.489,.141,iron,i%2==0)
    rod('Lacework rail stem',(x,-10.448,2.48),(x,-10.448,2.559),.008,iron)
    ico('Lace finial',x,-10.448,2.334,.016,.017,.023,iron,1)
for a,b in [(-2.70,1.44),(2.64,2.72)]:
    if b-a<.12:continue
    for z in [.24,.793]:box('Street palisade railing',(a+b)/2,-10.89,z,b-a,.028,.038,iron,.006)
    for i in range(int((b-a)/.136)+1):
        x=a+.043+i*.13
        rod('Wrought iron fence picket',(x,-10.89,.08),(x,-10.89,.915),.013,iron)
        ico('Iron spearhead',x,-10.89,.93,.031,.013,.056,iron,1)
box('Open pedestrian gate rail',1.48,-10.335,.768,.029,1.03,.031,iron,.006)
box('Low bluestone front kerb',-.64,-10.89,.036,4.19,.152,.207,sill,.009)
plant(-2.28,-9.76,.17,.145,.93,17)
plant(.99,-9.405,.17,.147,.85,83)
for i in range(8):
    node=box('Verandah timber bench slat',-.775,-9.67+i*.042,.615,1.33,.033,.036,walnut,.006)
for x in [-1.31,-.25]:
    rod('Bench metal legs',(x,-9.45,.19),(x,-9.45,.594),.018,iron)
    rod('Bench metal legs',(x,-9.63,.19),(x,-9.63,.594),.018,iron)
# Narrow pitched zinc front roof with sheeting; simple shadow-gap modern rear roof.
cur='Roof and ceilings'
for sg in [-1,1]:
    vs=[(0,-8.60,4.47),(2.73*sg,-8.60,3.35),(2.73*sg,2.62,3.35),(0,2.62,4.47)]
    roof=mesh('Zinc hipped roof surface',vs,[(0,1,2,3) if sg>0 else (3,2,1,0)],roofmat);th=roof.modifiers.new('Metal sheet thickness','SOLIDIFY');th.thickness=.045
    for i in range(31):
        y=-8.47+i*.354
        rod('Zinc roof rib',(0,y,4.503),(2.73*sg,y,3.386),.012,roofmat,8)
box('Modern standing seam extension',0,5.86,3.37,5.44,6.50,.21,roofmat,.012)
for i in range(14):
    box('Rear roof standing seam',-2.6+i*.396,5.86,3.486,.023,6.42,.037,roofmat,.008)
for x,y in [(-2.14,-5.35),(-2.13,-1.45)]:
    box('Original brick chimney',x,y,4.461,.645,.81,1.58,redbrick[3],.016)
    for z in [4.92,5.026,5.245]:box('Corbelled chimney top',x,y,z,.766,.912,.077,redbrick[5],.009)
    for dx in [-.18,.18]:cyl('Terracotta chimney pot',x+dx,y,5.418,.115,.27,terracotta,18,top=.124)

cur='Interior joinery'
def rug(n,x,y,w,d,m):
    box(n,x,y,.215,w,d,.018,m,.007)
    for z in [-1,1]:
        for i in range(24):
            batch('Cotton rug fringe',x-w*.48+i*(w*.96/23),y+z*(d/2+.026),.214,.018,.052,.007,m)
def cupboard(n,x,y,w,d,h,m,axis='y',n_pan=3):
    box(n,x,y,.207+h/2,w,d,h,m,.028)
    for k in range(n_pan):
        if axis=='y':
            a=w/n_pan;xx=x-w/2+(k+.5)*a
            box('Flush cabinet face',xx,y-d/2-.011,.215+h/2,a-.023,.029,h-.042,m,.013)
            rod('Inlaid cabinet pull',(xx-.055,y-d/2-.035,.207+h*.78),(xx+.055,y-d/2-.035,.207+h*.78),.009,metal)
        else:
            a=d/n_pan;yy=y-d/2+(k+.5)*a
            box('Flush cabinet face',x+w/2+.011,yy,.215+h/2,.029,a-.022,h-.041,m,.012)
            rod('Inlaid cabinet pull',(x+w/2+.036,yy-.044,.207+h*.78),(x+w/2+.036,yy+.044,.207+h*.78),.009,metal)
def books(x,y,z,n=8,s=.22):
    for i in range(n):
        W=rng.uniform(.026,.053);H=rng.uniform(.12,s)
        o=box('Hardback book',x,y,z+H/2,W,.143,H,rng.choice([olive,terracotta,beige,teal,linen,walnut]),.004)
        o.rotation_euler[1]=rng.choice([0,0,0,.065,-.065])
        x+=W+.008
def lamp(x,y,z):
    cyl('Lamp base',x,y,z+.013,.111,.026,stone,24)
    rod('Brass lamp stem',(x,y,z+.027),(x,y,z+.24),.012,metal)
    cyl('Warm lamp shade',x,y,z+.31,.145,.19,paper,28,top=.113)
def bed(x,y,w,d):
    box('Solid oak bed frame',x,y,.445,w,d,.264,walnut,.051)
    box('Upholstered rounded headboard',x,y-d/2-.041,.907,w+.1,.125,1.03,linen,.060)
    box('Rolled mattress',x,y,.646,w-.03,d-.035,.262,beige,.087)
    box('Natural linen duvet',x,y+.18,.769,w+.008,d*.80,.096,linen,.047)
    for dx in [-w*.242,w*.242]:
        o=box('Rounded sleeping pillow',x+dx,y-d*.309,.824,w*.429,.459,.138,beige,.065)
        o.rotation_euler[2]=rng.uniform(-.06,.06)
        box('Accent cushion',x+dx,y-d*.17,.844,w*.227,.281,.125,olive,.048)
    box('Folded clay blanket',x,y+d*.27,.824,w+.029,d*.21,.045,stripes,.022)
    for j in range(17):
        batch('Blanket herringbone thread',x-w*.47+j*w*.058,y+d*.351,.851,.013,d*.042,.006,terracotta)
def chair(x,y,theta=0,m=olive):
    def P(u,v,z):return x+u*cos(theta)-v*sin(theta), y+u*sin(theta)+v*cos(theta),z
    box('Curved dining chair cushion',*P(0,0,.666),.430,.434,.083,m,.044,theta)
    box('Chair arched back',*P(0,.195,.893),.437,.061,.359,lightoak,.031,theta)
    for u in [-.171,.171]:
        for v in [-.162,.159]:
            rod('Turned chair leg',P(u*1.09,v*1.13,.206),P(u,v,.63),.017,walnut)
def furnace(x,y):
    # Fireplace breast built against the party wall, not in walk path.
    box('Limewashed chimney breast',x,y,1.302,.260,1.32,2.20,plaster,.014)
    for dy in [-.402,.402]:
        box('Carved mantle pilaster',x+.163,y+dy,.683,.155,.123,.967,stone,.023)
    box('Slate fireplace mouth',x+.134,y,.602,.027,.689,.745,darks,.022)
    box('Hearth slab',x+.278,y,.245,.498,1.13,.083,sill,.02)
    box('Overhanging stone mantle',x+.16,y,1.182,.398,1.291,.106,stone,.019)
    for dy in [-.184,.018,.181]:
        cyl('Candlestick',x+.265,y+dy,1.302,.027,.135,metal,12)
        cyl('Wax candle',x+.265,y+dy,1.421,.016,.101,beige,12)
# Entry, primary bedroom, study
cur='Furniture'
box('Runner in heritage hall',2.051,-3.14,.207,.602,9.92,.011,stripes,.006)
for j in range(28):
    for i in [-1,1]:batch('Runner side weave',2.051+i*.258,-7.7+j*.337,.215,.018,.167,.006,linen)
picture(2.566,-6.16,1.81,.56,.74,-pi/2,2)
picture(2.566,-1.05,1.81,.53,.69,-pi/2,0)
for y in [-7.13,-3.37,.67]:
    shade('Small paper hallway lantern',2.04,y,2.78,.135,.235)
rug('Primary wool area rug',-1.01,-7.23,2.52,2.65,linen)
bed(-.88,-7.27,1.64,2.13)
for x in [-2.081,.302]:
    box('Bedside drawer',x,-8.014,.423,.414,.399,.428,lightoak,.036)
    box('Bedside offset seam',x,-7.797,.447,.354,.012,.018,walnut,.003)
    rod('Bedside drawer pull',(x-.051,-7.788,.479),(x+.051,-7.788,.479),.009,metal)
    lamp(x,-8.014,.646)
furnace(-2.425,-6.26)
cupboard('Original bedroom wardrobe',-.66,-4.606,2.30,.64,2.34,paint)
box('Oak footboard bench',-.855,-5.81,.525,1.10,.301,.089,walnut,.025)
for x in [-1.29,-.411]:
    for y in [-5.914,-5.706]:
        rod('Bench leg',(x,y,.200),(x,y,.487),.017,walnut)
picture(-.48,-4.269,1.60,.46,.63,pi,3)
shade('Bedroom washi shade',-.58,-6.63,2.66,.254,.302)
# Flex/study also fits overnight guest.
rug('Study checker textile rug',-.39,-2.486,2.625,2.21,olive)
box('Writing desk ash top',-1.47,-3.72,.94,1.64,.607,.093,lightoak,.034)
for x in [-2.184,-.755]:
    for y in [-3.952,-3.493]:
        rod('Desk turned leg',(x,y,.202),(x,y,.896),.030,walnut)
chair(-1.40,-3.09,0,teal)
lamp(-2.034,-3.866,.990)
box('Stacked notebook',-1.23,-3.726,1.010,.235,.322,.029,terracotta,.006, .17)
box('Writing pad',-1.58,-3.63,1.011,.272,.217,.011,beige,.005,-.09)
furnace(-2.425,-2.69)
box('Guest daybed platform',-.69,-1.168,.420,2.37,.817,.294,lightoak,.065)
box('Guest olive daybed cushion',-.69,-1.167,.607,2.32,.81,.157,olive,.065)
for j in range(3):
    o=box('Linen bolsters',-1.53+j*.420,-.900,.749,.35,.275,.272,[linen,beige,stripes][j],.079)
    o.rotation_euler[1]=(j-1)*.16
for x in [-2.375,.99]:
    yy('Library end stile',x,-.702,-.606,.90,2.41,.060,walnut)
for z in [1.05,1.50,1.95]:
    box('Open library shelf',-.68,-.748,z,3.36,.304,.064,lightoak,.008)
    books(-2.223,-.790,z+.035,n=16,s=.268)
    for i in range(3):
        cyl('Glazed pottery on shelf',.72-.22*i,-.766,z+.105,.051+i*.018,.142,teal if i==0 else clay,18,top=.052)
picture(-1.11,-4.071,1.67,.65,.77,pi)
shade('Study globe lantern',-.34,-2.478,2.64,.252,.267)
# Wet room: flush stone and zellige, glass shower, freestanding tub, concealed laundry.
cur='Interior joinery'
box('Wet room underlay',-.621,1.025,.208,3.888,2.947,.036,grout)
for i in range(19):
    for j in range(15):
        batch('Porcelain terracotta floor tessellation',-2.459+i*.204,-.342+j*.195,.232,.199,.190,.022, [stone,stone,creambrick[1],sill][(i%2)*2+(j%2)])
for i in range(23):
    for j in range(12):
        batch('Full height handmade zellige',-2.577,-.45+i*.130,.28+j*.116,.039,.124,.110,tile)
box('Shower tray',-1.953,.183,.261,1.114,1.151,.073,stone,.017)
box('Shower back panel',-2.527,.204,1.49,.027,1.005,2.37,tile)
box('Linear shower grate',-2.339,.150,.306,.083,.81,.014,black,.006)
box('Fixed glass shower screen',-1.375,.049,1.293,.013,.837,1.95,glass,.003)
rod('Shower mixer drop',(-2.493,.121,1.176),(-2.493,.121,2.293),.017,metal)
rod('Rain shower arm',(-2.493,.121,2.289),(-2.21,.121,2.289),.017,metal)
cyl('Brushed brass rain head',-2.21,.121,2.269,.139,.034,metal,24)
# Hollow oval freestanding stone-resin tub, backed with a bead of water-tone enamel.
def bathtub(x,y,z):
    rings=[(.68,.276,z),(.82,.388,z+.455),(.75,.324,z+.459),(.63,.229,z+.072),(.592,.205,z+.055)]
    N=64;vs=[];fs=[]
    for a,b,l in rings:
        vs.extend([(x+a*cos(j*2*pi/N),y+b*sin(j*2*pi/N),l) for j in range(N)])
    for k in range(len(rings)-1):
        for j in range(N):fs.append((k*N+j,k*N+(j+1)%N,(k+1)*N+(j+1)%N,(k+1)*N+j))
    fs.append(tuple(range((len(rings)-1)*N,len(rings)*N)))
    o=mesh('Hollow oval resin bath',vs,fs,chalk)
    for p in o.data.polygons:p.use_smooth=True
bathtub(-1.44,1.914,.245)
rod('Floor-mounted bath tap',(-2.246,2.324,.240),(-2.246,2.324,.847),.022,metal)
rod('Bath tap spout',(-2.246,2.324,.848),(-2.070,2.197,.848),.023,metal)
cupboard('Floating oak vanity',-.28,-.129,1.55,.568,.662,lightoak,axis='y',n_pan=2)
box('Honed tall vanity counter',-.28,-.138,.895,1.59,.607,.059,stone,.017)
def vessel(n,x,y,z,r,d,m):
    N=48; vs=[];fs=[]
    for rr,zz in [(r*.62,z),(r,z+d),(r*.89,z+d),(r*.51,z+.026)]:
        vs.extend([(x+rr*cos(j*2*pi/N),y+rr*sin(j*2*pi/N),zz) for j in range(N)])
    for k in range(3):
        for j in range(N):fs.append((k*N+j,k*N+(j+1)%N,(k+1)*N+(j+1)%N,(k+1)*N+j))
    fs.append(tuple(range(3*N,4*N)))
    o=mesh(n,vs,fs,m)
    for p in o.data.polygons:p.use_smooth=True
vessel('Hand-cast vessel sink',-.31,-.045,.927,.223,.134,chalk)
rod('Vanity mixer',(-.31,-.324,.928),(-.31,-.324,1.16),.017,metal)
rod('Vanity spout',(-.31,-.324,1.157),(-.31,-.172,1.157),.016,metal)
box('Slim bronze mirror back',-.23,-.403,1.615,1.060,.049,.966,metal,.046)
box('Mirror face',-.23,-.373,1.615,1.008,.014,.918,water,.048)
box('Laundry linen cupboard',1.015,2.127,1.306,.627,.650,2.163,sage,.023)
for k in [-1,1]:
    box('Tall linen panel',1.018+k*.145,1.784,1.33,.273,.027,2.085,sage,.016)
    rod('Brass linen door pull',(1.017+k*.046,1.763,1.15),(1.017+k*.046,1.763,1.347),.011,metal)
for i in range(3):
    box('Folded linen towelling',.221+i*.027,2.064,.341+i*.055,.342,.270,.052,beige,.021)
# Compact cistern and ceramic WC, facing out from the bath's short rear wall.
box('WC ceramic base',.161,2.103,.397,.322,.506,.291,chalk,.104)
box('Low profile WC cistern',.161,2.324,.836,.412,.175,.575,chalk,.062)
cyl('Dual-flush cap',.161,2.321,1.128,.052,.019,metal,30)
vessel('Glazed WC oval bowl',.161,1.982,.478,.189,.154,chalk)
bpy.data.objects['Glazed WC oval bowl'].scale.y=1.274
polyline('WC seat rim',[(.161+cos(i*2*pi/48)*.198,1.982+sin(i*2*pi/48)*.249,.635) for i in range(49)],.020,chalk)
rod('Toilet paper holder',(.475,2.368,.62),(.727,2.368,.62),.013,metal)
o=cyl('Paper roll',.588,2.344,.619,.066,.129,beige,28);o.rotation_euler[1]=pi/2
shade('Bath pendant',.062,1.433,2.67,.173,.242)
# Modern kitchen, artisan fixtures, cooktop and kettle.
cupboard('Oak kitchen cabinet run',-2.254,4.146,.681,2.843,.709,sage,axis='x',n_pan=5)
box('Veined honed worktop',-2.239,4.145,.952,.737,2.907,.068,stone,.022)
for i in range(24):
    for j in range(6):
        batch('Sage kitchen splashback tile',-2.572,2.766+.120*i,1.050+.103*j,.037,.117,.100,[tile,creambrick[2],tile,sage][(i+j)%4])
box('Slim oak floating display shelf',-2.346,3.971,1.726,.431,2.649,.072,lightoak,.018)
for j in range(7):
    vessel('Earthware cup',-2.382,2.93+j*.133,1.765,.043+.002*j,.081,clay if j%3 else chalk)
for i in range(4):
    cyl('Nested stoneware plate',-2.353,4.465,1.768+i*.017,.131,.018,chalk,32,top=.144)
box('Induction hob',-2.193,3.382,.993,.458,.792,.011,black,.018)
for yy0 in [3.214,3.534]:
    for xx0 in [-2.296,-2.089]:
        polyline('Ceramic cooktop ring',[(xx0+cos(i*2*pi/32)*.079,yy0+sin(i*2*pi/32)*.079,1.003) for i in range(33)],.0035,sill)
vessel('Inset stainless sink',-2.224,4.930,.983,.230,.060,black)
for a,b in [((-2.463,4.930,1.001),(-2.463,4.93,1.252)),((-2.463,4.930,1.252),(-2.227,4.93,1.252)),((-2.227,4.93,1.252),(-2.227,4.93,1.202))]:rod('Kitchen brushed tap',a,b,.016,metal)
plant(-2.309,5.392,1.001,.083,.35,439)
cupboard('Oak kitchen island',-.839,4.143,.784,2.31,.735,lightoak,axis='x',n_pan=3)
box('Island honed stone slab',-.827,4.146,.991,.909,2.406,.089,stone,.024)
box('Walnut chopping board',-.846,3.574,1.051,.49,.34,.029,walnut,.045,.13)
for j in range(7):
    ico('Citrus in bowl',-.824+rng.uniform(-.107,.105),4.542+rng.uniform(-.11,.11),1.139,.041,.038,.037,clay if j%3 else olive,2)
vessel('Fruit bowl',-.827,4.546,1.038,.189,.098,chalk)
cur='Furniture'
for y in [3.549,4.581]:shade('Island opal pendant',-.848,y,2.495,.165,.229)
# Dining oval table + turned solid timber chairs, preserving an east circulation zone.
cyl('Dining table pill-shaped timber top',.848,4.775,.964,.68,.082,walnut,48).scale=(.692,1.19,1)
for x in [.564,1.13]:
    for y in [4.37,5.18]:
        rod('Dining smoked oak turned leg',(x,y,.202),(x,y,.923),.047,walnut)
for x,y,th in [(.852,3.862,pi),(.845,5.676,0),(.13,4.778,pi/2),(1.557,4.777,-pi/2)]:
    chair(x,y,th,linen)
cyl('Dining centre ceramic vase',.849,4.809,1.139,.09,.262,clay,22,top=.061)
for i in range(5):
    xx0=.833+rng.uniform(-.15,.18);yy0=4.791+rng.uniform(-.134,.147);H=1.38+rng.random()*.11
    rod('Dried eucalyptus',( .849,4.809,1.190),(xx0,yy0,H),.004,walnut,7)
    ico('Muted eucalyptus foliage',xx0,yy0,H,.041,.019,.015,fol[i],1)
shade('Dining paper pendant',.851,4.782,2.589,.302,.301)
# Lounge oriented around garden views and furniture, not a mesh backdrop.
rug('Living irregular-softened woven rug',-.31,7.180,3.49,2.417,linen)
box('Modular sofa body',-1.98,7.145,.468,.947,2.575,.513,linen,.12)
box('Sofa low back',-2.33,7.145,.828,.239,2.576,.598,linen,.108)
for y in [5.918,8.374]:
    box('Sofa round arm',-1.94,y,.725,.937,.226,.370,linen,.107)
for i in range(3):
    y=6.34+i*.793
    box('Oatmeal sofa seat cushion',-1.869,y,.745,.822,.744,.179,beige,.078)
    o=box('Loose back cushion',-2.213,y,1.034,.235,.732,.387,linen,.108);o.rotation_euler[1]=-.16
for i,m in enumerate([stripes,olive,teal]):
    o=box('Lounge throw cushion',-2.101,6.14+i*.981,.979,.255,.486,.430,m,.101)
    o.rotation_euler[0]=(-.23+i*.21);o.rotation_euler[1]=-.236
for x in [-.903,.087]:
    rod('Low table bolt', (x,7.181,.218),(x,7.181,.568),.043,walnut)
top=cyl('Travertine kidney coffee table',-.405,7.132,.615,.651,.113,stone,44);top.scale=(1.172,.69,1)
box('Open architecture monograph',-.45,6.922,.69,.366,.246,.026,teal,.005,.18)
vessel('Living ceramic catchall',-.123,7.256,.684,.104,.063,clay)
picture(-2.568,7.12,1.904,1.123,.99,-pi/2,1)
cyl('Floor lamp disc',-2.196,5.650,.257,.199,.079,black,28)
rod('Floor lamp stem',(-2.196,5.650,.285),(-2.196,5.650,1.849),.018,metal)
cyl('Living floor-lamp shade',-2.196,5.650,1.716,.242,.273,paper,34,top=.172)
chair(.487,8.16,pi/3,olive)
plant(2.342,8.259,.196,.172,1.094,427)
# Garden: believable brick beds, low maintenance planting, warm timber fence.
cur='Garden'
for j in range(15):
    for sg in [-1,1]:
        batch('Painted garden fence boards',sg*2.684,9.08+j*.274,.865,.071,.263,1.72,sage if (j%3) else olive)
for i in range(28):
    x=-2.643+i*.196
    batch('Timber rear garden fence boards',x,13.105,.893,.188,.074,1.738,sage if i%3 else olive)
for xx0 in [-2.695,2.695]:
    for z in [.208,1.49]:box('Fence timber stringer',xx0,11.032,z,.107,4.12,.101,walnut,.010)
for z in [.188,1.49]:box('Rear fence stringer',0,13.125,z,5.38,.108,.102,walnut,.010)
box('Raised bluestone herb bed',-1.587,11.611,.107,1.917,2.30,.298,sill,.023)
box('Herb bed rich soil',-1.587,11.613,.263,1.713,2.097,.049,ground)
for y0 in [10.68,11.13,11.55,11.97,12.43]:
    for x0 in [-2.14,-1.60,-1.09]:
        plant(x0+rng.uniform(-.12,.10),y0+rng.uniform(-.101,.09),.276,.113,rng.uniform(.245,.500),int(y0*231+x0*1203),False)
for k,(x,y) in enumerate([(-2.23,12.25),(.241,12.75),(2.355,12.527)]):
    H=[2.21,2.63,2.03][k]
    cyl('Fine ornamental tree trunk',x,y,H*.385,.057,H*.81,walnut,12,top=.022)
    for j in range(13):
        a=rng.random()*2*pi
        r=rng.uniform(.105,.63)
        H2=H*rng.uniform(.57,1.01)
        X=x+cos(a)*r;Y=y+sin(a)*r
        rod('Multi-stem branch',(x,y,H*.55),(X,Y,H2),.011,walnut,8)
        ico('Gardener-pruned canopy',X,Y,H2,.19+r*.46,.18+r*.39,.174+r*.235,rng.choice(fol),2)
for i in range(7):
    xx0=-2.35+i*.797
    plant(xx0,12.85,-.018,.130,rng.uniform(.410,.79),i+89,False)

print('Built geometry, packaging metadata',flush=True)
for (collection,n,m),boxes in batches.items():
    cur=collection
    verts=[];faces=[]
    for x,y,z,a,b,c in boxes:
        offset=len(verts)
        verts.extend([(x+i*a/2,y+j*b/2,z+k*c/2) for i,j,k in VEC])
        faces.extend([tuple(offset+i for i in f) for f in FACE])
    mesh(n+' / '+m.name,verts,faces,m)
# Metadata uses the same coordinate convention as the glTF exporter (x,z,-y).
def station(id,label,x,y,tx,ty,description,h=1.81,tz=1.55,show=True):
    return {'id':id,'label':label,'position':[x,h,-y],'lookAt':[tx,tz,-ty],'description':description,'show':show}
a=[
 station('street','Mặt tiền',-3.65,-13.42,-.11,-8.97,'Mặt tiền Victorian một tầng: gạch hai tông, lan can sắt đúc, mái hiên kẽm cong.',1.70,2.22),
 station('gate','Cổng Arden',2.02,-11.35,1.96,-8.73,'Cổng mở dẫn qua bậc đá xanh và hiên gạch tessellated.',1.70),
 station('veranda','Hiên trước',2.03,-9.53,2.04,-7.27,'Hiên giữ nhịp cột sắt, cửa sổ sash và lối vào bên hông.'),
 station('hall','Sảnh / hành lang',2.045,-7.33,2.048,.72,'Hành lang rộng khoảng 1,1 m chạy bên ba phòng riêng.'),
 station('primary-door','Cửa phòng ngủ',2.04,-5.34,.15,-5.34,'Lối rẽ từ hành lang vào phòng ngủ chính.',show=False),
 station('primary','Phòng ngủ chính',.614,-5.34,-.86,-7.40,'Giường đôi, hai tủ đầu giường, lò sưởi cũ và cửa sổ sash ra hiên.'),
 station('study-door','Cửa phòng làm việc',2.04,-2.90,0,-2.90,'Lối rẽ vào phòng làm việc kiêm phòng khách ngủ lại.',show=False),
 station('study','Phòng làm việc',.566,-2.90,-1.19,-2.50,'Bàn viết gỗ tần bì, tủ sách mở và giường ghế cho khách.'),
 station('bath-door','Cửa phòng tắm',2.04,.88,.38,.88,'Lối rẽ vào phòng tắm.',show=False),
 station('bath','Phòng tắm',.612,.88,-1.39,1.18,'Sàn gạch, bồn tắm oval, vòi mưa, lavabo đặt bàn và tủ khăn.'),
 station('extension','Ngưỡng nhà sau',2.04,3.19,-.70,4.73,'Qua khung cửa tới phần nhà mới: bếp, bàn ăn và phòng khách nối liền.'),
 station('kitchen','Bếp',.416,3.20,-1.62,4.15,'Bếp chạy một vế, có đảo đá, tay nắm đồng và kệ mở.'),
 station('dining','Bàn ăn',2.12,5.50,.83,4.77,'Bàn bốn ghế dưới chụp đèn giấy, chừa lối đi bên phải.'),
 station('living','Phòng khách',1.37,7.41,-1.64,7.23,'Sofa linen, bàn đá và cửa kính cao mở ra sân sau.'),
 station('rear-door','Cửa ra sân',1.986,8.47,1.984,11.8,'Qua cửa kính trượt thật, ngưỡng thấp nối sàn gỗ với hiên.',show=False),
 station('garden','Vườn sau',1.960,11.45,-1.46,11.93,'Sàn gỗ ngoài trời, bồn rau đá xanh và vườn nhỏ có hàng rào.',1.67)
]
def room(id,label,x0,y0,x1,y1):
    return {'id':id,'label':label,'bounds':[x0,-y1,x1,-y0]}
rooms=[
 room('street','Lối vào',-2.70,-11.51,2.69,-10.48),
 room('veranda','Hiên',-2.67,-10.45,2.65,-8.77),
 room('primary','Phòng ngủ',-2.57,-8.62,1.33,-4.24),
 room('study','Phòng làm việc',-2.57,-4.09,1.33,-.62),
 room('bath','Phòng tắm',-2.57,-.46,1.33,2.48),
 room('hall','Hành lang',1.50,-8.62,2.58,2.57),
 room('kitchen','Bếp',-2.57,2.67,.42,5.65),
 room('dining','Bàn ăn',.46,2.67,2.57,5.65),
 room('living','Phòng khách',-2.57,5.70,2.57,8.77),
 room('garden','Hiên và vườn sau',-2.69,8.92,2.68,13.11),
]
links=list(zip(['street','gate','veranda','hall','primary-door','study-door','bath-door','extension','dining','living','rear-door'],['gate','veranda','hall','primary-door','study-door','bath-door','extension','dining','living','rear-door','garden']))+[('primary-door','primary'),('study-door','study'),('bath-door','bath'),('extension','kitchen')]
catalog={'id':'arden-terrace','title':'Arden Terrace','stations':a,'rooms':rooms,'links':links,'bounds':[-4.85,-13.22,4.85,13.90]}
(D/'tours.json').write_text(json.dumps(catalog,ensure_ascii=False,indent=2),encoding='utf-8')
cur='Cameras'
def cam(n,p,target,lens,ortho=None):
    d=bpy.data.cameras.new(n);o=link(n,d);o.location=p;o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
    d.lens=lens;d.clip_end=200
    if ortho:d.type='ORTHO';d.ortho_scale=ortho
    return o
cam('01-exterior',(-5.51,-16.03,2.70),(-.114,-8.93,2.09),41)
cam('02-living',(2.449,5.796,1.72),(-.562,8.01,1.34),22.5)
cam('03-kitchen',(2.425,6.102,1.78),(-.54,3.89,1.10),22.5)
cam('04-bedroom',(1.04,-4.73,1.72),(-1.1,-7.53,1.15),22.0)
cam('05-bath',(1.151,.9,1.71),(-1.35,1.02,1.12),20.4)
cam('06-cutaway',(0,0,27),(0,0,.21),42,26.0)
cam('07-study',(1.088,-2.47,1.73),(-1.237,-2.618,1.28),22.7)
cur='Lights'
sc=bpy.context.scene
def light(n,p,target,w,s,color):
    d=bpy.data.lights.new(n,'AREA');d.energy=w;d.shape='DISK';d.size=s;d.color=color
    o=link(n,d);o.location=p;o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler();return o
def point(n,p,power,c,r=.16):
    d=bpy.data.lights.new(n,'POINT');d.color=c;d.energy=power;d.shadow_soft_size=r;o=link(n,d);o.location=p
light('Large soft southerly exterior daylight',(-4.1,-11.9,6.1),(0,-8.5,1.1),1250,6.7,(1,.905,.775))
light('Evening daylight behind garden',(2.0,11.85,4.6),(0,5.6,1.0),1950,4.6,(.89,.949,1))
light('North-window wash into bedroom',(-.65,-8.46,2.25),(-.80,-6.28,.95),104,2.58,(1,.931,.835))
light('Rear slider diffuse bounce',(0.12,8.55,2.32),(-.50,5.06,.76),374,3.06,(1,.931,.833))
light('Ceiling bounce in kitchen',(.15,4.45,2.92),(-.70,4.16,.95),88,2.5,(1,.921,.846))
light('Ceiling bounce in living',(.82,6.98,3.06),(-.78,7.23,0),117,2.7,(1,.947,.863))
light('Cove bath ceiling',(.29,1.45,2.941),(-1.18,1.02,.7),58,1.42,(1,.944,.862))
light('Soft left living fill',(-.75,6.28,2.95),(.35,8.00,.73),67,2.395,(1,.903,.817))
for loc,power in [((2.04,-7.13,2.579),28),((2.04,-3.37,2.570),28),((2.04,.67,2.569),29),((-.34,-2.478,2.467),57),((-.58,-6.63,2.455),54),((.85,4.782,2.412),40),((-.85,3.55,2.362),34),((-.85,4.58,2.362),34)]:
    point('Warm shade bounce',loc,power,(1,.879,.722))
sun=bpy.data.lights.new('Low December sun','SUN');sun.energy=1.49;sun.angle=math.radians(12);so=link('Low December sun',sun);so.rotation_euler=(Vector((0,0,0))-Vector((-.72,-.8,1.4))).to_track_quat('-Z','Y').to_euler()
if not sc.world:sc.world=bpy.data.worlds.new('Melbourne world')
sc.world.use_nodes=True;sc.world.node_tree.nodes.get('Background').inputs[0].default_value=(.54,.63,.72,1);sc.world.node_tree.nodes.get('Background').inputs[1].default_value=.31
sc.render.engine='CYCLES';sc.cycles.samples=20;sc.cycles.use_denoising=False;sc.cycles.max_bounces=5;sc.cycles.diffuse_bounces=3;sc.cycles.transmission_bounces=2;sc.view_settings.view_transform='AgX';sc.view_settings.look='AgX - Medium High Contrast';sc.view_settings.exposure=.42
sc.render.resolution_x=1000;sc.render.resolution_y=760;sc.render.resolution_percentage=100
sc.render.image_settings.file_format='PNG';sc.render.film_transparent=False
sc.camera=bpy.data.objects['01-exterior']
# Object roles make the floor-cutaway movable independently in the editable file.
for o in bpy.data.objects:
    if any(key in o.name for key in ('ceiling lining','ceiling linings','ceiling soffit','hallway soffit','shadow-lined ceiling','cornice return','Period cornice')):
        o['cutaway_hidden']=True
        if o not in list(CL['Roof and ceilings'].objects):
            for c in list(o.users_collection):c.objects.unlink(o)
            CL['Roof and ceilings'].objects.link(o)
sc.unit_settings.system='METRIC';sc.unit_settings.length_unit='METERS'
print('Writing editable Blender source',flush=True)
bpy.ops.wm.save_as_mainfile(filepath=str(D/'terrace-house.blend'),compress=True)
# Convert curve/font objects in the render-independent export session, preserving editability in .blend.
for o in list(bpy.context.selected_objects):o.select_set(False)
for o in list(bpy.data.objects):
    if o.type in ['CURVE','FONT']:o.select_set(True)
if bpy.context.selected_objects:
    bpy.context.view_layer.objects.active=bpy.context.selected_objects[0]
    bpy.ops.object.convert(target='MESH')
bpy.ops.export_scene.gltf(filepath=str(D/'terrace-house-raw.glb'),export_format='GLB',export_yup=True,export_lights=False,export_apply=True,export_cameras=False,export_image_format='AUTO')
