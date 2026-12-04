"""Original Melbourne architectural miniatures. Blender 4.3; distance in metres."""
from pathlib import Path
from mathutils import Vector
from math import pi, sin, cos, atan2
import bpy, random, sys
ROOT=Path(__file__).resolve().parent
KEYS=["victorian","weatherboard","midcentury","duplex","walkup","loft","tower","mixed-use"]
(ROOT/"source").mkdir(exist_ok=True)
(ROOT/"models").mkdir(exist_ok=True)
def rgb(h):
    raw=[int(h[i:i+2],16)/255 for i in (0,2,4)]
    return tuple(v/12.92 if v<.04045 else ((v+.055)/1.055)**2.4 for v in raw)
def mat(name,h,r=.58,m=0):
    a=bpy.data.materials.new(name); a.use_nodes=True; a.diffuse_color=(*rgb(h),1)
    p=a.node_tree.nodes.get("Principled BSDF");p.inputs["Base Color"].default_value=a.diffuse_color
    p.inputs["Roughness"].default_value=r;p.inputs["Metallic"].default_value=m
    return a
def coll(name):
    c=bpy.data.collections.new(name);bpy.context.scene.collection.children.link(c);return c
def mesh(name,v,f,m,c=None):
    d=bpy.data.meshes.new(name);d.from_pydata(v,[],f);d.update();d.materials.append(m)
    o=bpy.data.objects.new(name,d);(c or arch).objects.link(o);return o
def box(name,x,y,z,a,b,c,m,edge=.012,group=None):
    a,b,c=a/2,b/2,c/2
    o=mesh(name,[(-a,-b,-c),(a,-b,-c),(a,b,-c),(-a,b,-c),(-a,-b,c),(a,-b,c),(a,b,c),(-a,b,c)],[(3,2,1,0),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7),(4,5,6,7)],m,group)
    o.location=(x,y,z)
    if edge:
        e=o.modifiers.new("Arris","BEVEL");e.width=edge;e.segments=1
        n=o.modifiers.new("Normals","WEIGHTED_NORMAL");n.keep_sharp=True
    return o
def beam(name,a,b,wi,depth,m,group=None):
    a,b=Vector(a),Vector(b); mid=(a+b)/2
    o=box(name,*mid,wi,depth,(b-a).length,m,edge=.007,group=group)
    o.rotation_euler=(b-a).to_track_quat('Z','Y').to_euler();return o
def cone(name,x,y,z,r1,r2,h,m,n=9,group=None):
    v=[(x+r*cos(i*2*pi/n),y+r*sin(i*2*pi/n),z+side*h/2) for side,r in [(-1,r1),(1,r2)] for i in range(n)]
    f=[tuple(reversed(range(n))),tuple(range(n,2*n))]+[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]
    return mesh(name,v,f,m,group)
def stone_steps(x,y,w,n=3):
    for i in range(n):box("Entry tread",x,y-i*.25,.06*(n-i),w,.31,i*0+.12*(n-i),P["base"],.025)
def roof_poly(name,x,y0,y1,section,panel,shell=.10):
    # Section in X/Z, left to right; each segment is a roof slope.
    for (x0,z0),(x1,z1) in zip(section,section[1:]):
        v=[(x+x0,y0,z0),(x+x1,y0,z1),(x+x1,y1,z1),(x+x0,y1,z0),(x+x0,y0,z0-shell),(x+x1,y0,z1-shell),(x+x1,y1,z1-shell),(x+x0,y1,z0-shell)]
        mesh(name,v,[(0,1,2,3),(7,6,5,4),(4,5,1,0),(6,7,3,2),(7,4,0,3),(5,6,2,1)],panel)
        if abs(x1-x0)>.18:
            for j in range(1,int(abs(x1-x0)/.32)+1):
                u=j/(int(abs(x1-x0)/.32)+1); X=x+x0+(x1-x0)*u; Z=z0+(z1-z0)*u+.014
                box("Folded metal seam",X,(y0+y1)/2,Z,.023,y1-y0-.045,.035,panel,.003)
def gable(x,y,half,z,peak,matl):
    v=[(x-half,y,z),(x+half,y,z),(x,y,peak),(x-half,y+.105,z),(x+half,y+.105,z),(x,y+.105,peak)]
    mesh("Gable end",v,[(0,1,2),(5,4,3),(3,4,1,0),(4,5,2,1),(5,3,0,2)],matl)
def window(x,y,z,w,h,pane=None,side=False,cross=True,trim=None):
    # Panels are applied over the mass; recessed dark glazing reads without transparency.
    pane=pane or P["glass"]; trim=trim or P["black"]
    def bar(n,u,v,y_offset,dx,dy,dz,m):
        return box(n,x-y_offset,y+u,z+v,dy,dx,dz,m,.004) if side else box(n,x+u,y-y_offset,z+v,dx,dy,dz,m,.004)
    bar("Window frame",0,0,0,w,.09,h,trim);bar("Tinted pane",0,0,.052,w-.123,.036,h-.126,pane)
    bar("Center mullion",0,0,.074,.041,.024,h-.07,trim)
    if cross:bar("Horizontal transom",0,h*.23,.075,w-.07,.026,.035,trim)
    bar("Window sill",0,-h*.50,.052,w+.13,.19,.064,trim)
def door(x,y,z,h=2.0,paint=None):
    box("Entrance surround",x,y,z,1.04,.105,h+.11,P["frame"])
    box("Door leaf",x,y-.062,z,.88,.05,h,paint or P["door"])
    for z1 in [-h*.255,h*.14]:
        box("Recessed door panel",x,y-.094,z+z1,.65,.024,h*.25,P["frame"],.006)
    box("Brass pull",x+.29,y-.116,z,.038,.058,.31,P["brass"],.007)
def rail(x,y,z,w,m=None):
    m=m or P["black"]
    for dz in (.12,.92):box("Balcony rail cap",x,y,z+dz,w,.06,.065,m,.008)
    for i in range(int(w/.2)+1):box("Baluster",x-w/2+i*.2,y,z+.51,.033,.042,.88,m,.002)
def cladding(x0,x1,y,z0,z1,pitch,material):
    for i in range(int((z1-z0)/pitch)):
        z=z0+(i+.52)*pitch; box("Lapped siding course",(x0+x1)/2,y,z,x1-x0,.054,pitch*.94,material,.006)
def bricks(x0,x1,y,z0,z1,mats,pitch=.21,w=.44):
    for i in range(int((z1-z0)/pitch)):
        x=x0-(w/2)*(i%2)
        while x<x1:
            l=max(x,x0);r=min(x+w-.016,x1)
            if r-l>.03:box("Running-bond brick",(l+r)/2,y,z0+(i+.5)*pitch,r-l,.047,pitch-.017,R.choice(mats),.006)
            x+=w
def path(x,y,w,length):
    for i in range(max(1,int(length/.63))):
        box("Bluestone walkway",x,y+i*.63,.052,w,.60,.105,P["paver"],.020,land)
def shrub(x,y,z=.12,r=.36):
    for i in range(4):
        a=i*2*pi/4+R.random(); cone("Rounded shrub",x+cos(a)*r*.33,y+sin(a)*r*.33,z+r*.45,r*.68,r*.28,r*1.0,R.choice(greens),7,land)
def tree(x,y,z=0,r=.78,h=3):
    a=(x,y,z);b=(x+.06,y,z+h*.74)
    beam("Trunk",a,b,h*.045,h*.047,P["bark"],land)
    for k in range(10):
        t=k*2*pi/10; dx=cos(t)*r*R.uniform(.35,.82);dy=sin(t)*r*R.uniform(.35,.82)
        tip=(x+dx,y+dy,z+h*.76+R.uniform(-.15,.55)*r)
        beam("Branch",Vector(a).lerp(Vector(b),.62+R.random()*.27),tip,.037,.035,P["bark"],land)
        for j in range(5):
            X,Y,Z=(tip[0]+R.uniform(-.34,.34)*r,tip[1]+R.uniform(-.35,.35)*r,tip[2]+R.uniform(.08,.53)*r)
            v=[(X+r*.34*cos(i*pi/3),Y+r*.34*sin(i*pi/3),Z+(.06 if i%2 else -.03)*r) for i in range(6)]
            v.extend([(X,Y,Z+r*.26),(X,Y,Z-r*.19)])
            f=[(i,(i+1)%6,6) for i in range(6)]+[((i+1)%6,i,7) for i in range(6)]
            mesh("Canopy leaflet cluster",v,f,R.choice(greens),land)
def plot(w=12,b=9):
    box("Maquette plinth",0,0,-.27,w,b,.48,P["base"],.067)
    box("Planting bed",0,0,-.041,w-.15,b-.15,.09,P["ground"],.055,land)
def garden(front=-3.6,x=-4.55,h=2.5):
    box("Gravel front border",0,front-.57,.03,10.4,.35,.10,P["paver"],.016,land)
    tree(x,front+.35,h=h)
    for j in range(11):
        X=-4.95+j*.97
        if abs(X)<.75:continue
        shrub(X,front-.28,r=.18+R.random()*.09)
def victorian():
    plot(12.2,9.4);garden(-3.40,-4.53,2.65)
    for k,x in enumerate((-2.20,2.15)):
        sand=P["stone"] if k==0 else P["sand"]
        box("Narrow terrace mass",x,.72,2.96,4.17,5.95,5.83,sand)
        box("Render porch bay",x,-2.33,.20,4.15,1.39,.40,P["paver"])
        box("Decorated parapet",x,-2.33,6.02,4.18,.23,.67,sand)
        for z in (2.64,5.72,6.33):
            box("Projecting cornice",x,-2.42,z,4.41,.32,.15,P["ivory"],.020)
        for x0 in (-1.85,-.01,1.85):
            for z in (1.36,4.10):
                box("Pilaster",x+x0,-2.35,z,.16,.20,2.55,P["ivory"])
            box("Parapet pier",x+x0,-2.44,6.46,.24,.29,.44,P["ivory"])
            cone("Finial",x+x0,-2.44,6.75,.15,.036,.19,P["ivory"],8)
        for dx in (-1.19,.05,1.24):
            window(x+dx,-2.33,4.26,.87,1.69,trim=P["black"])
            box("Lintel cap",x+dx,-2.44,5.18,1.01,.22,.079,P["ivory"])
        window(x+.95,-2.35,1.66,1.46,1.70,trim=P["black"])
        door(x-.91,-2.37,1.48,2.07,P["door"] if not k else P["rust"])
        stone_steps(x-.92,-3.04,1.12,3)
        box("Balcony slab",x,-2.74,3.02,4.22,1.20,.19,P["stone"])
        rail(x,-3.34,3.09,4.17)
        for px in (-1.93,1.93):
            box("Cast iron column",x+px,-3.28,1.72,.094,.096,2.63,P["black"])
            for off in range(5):
                xx=x+px+(.10*off if px<0 else -.10*off)
                beam("Scrollwork braces",(x+px,-3.28,2.33+off*.09),(xx,-3.28,2.71),.032,.031,P["black"])
        roof_poly("Hidden terrace roof",x,-2.20,3.83,[(-2.14,5.90),(0,6.17),(2.14,5.90)],P["roof"])
        box("Chimney",x-.96,1.85,6.32,.54,.51,1.23,P["brick"])
        box("Chimney cap",x-.96,1.85,7.02,.61,.58,.17,P["ivory"])
    path(-3.12,-4.40,1.1,1.25);path(1.23,-4.40,1.1,1.25)
def weatherboard():
    plot(12,9.5);garden(-3.53,-4.73,2.64)
    box("Weatherboard bungalow",0,.72,1.81,7.12,5.57,3.06,P["sage"])
    cladding(-3.56,3.56,-2.09,.32,3.36,.17,P["sage"])
    roof_poly("Main pitched roof",0,-2.50,3.73,[(-3.93,3.42),(0,5.42),(3.93,3.42)],P["tin"])
    for y in (-2.05,3.43):gable(0,y,3.56,3.36,5.16,P["ivory"])
    box("Front projecting room",-1.94,-1.99,1.82,2.86,2.02,3.05,P["sage"])
    cladding(-3.37,-.51,-3.02,.35,3.38,.17,P["sage"])
    gable(-1.94,-3.03,1.43,3.32,4.46,P["ivory"])
    roof_poly("Front gable with pressed tin", -1.94,-3.22,-.58,[(-1.63,3.44),(0,4.62),(1.63,3.44)],P["tin"])
    for dx in (-1,1):beam("Bargeboard",(-1.94+dx*1.63,-3.24,3.43),(-1.94,-3.24,4.64),.084,.091,P["ivory"])
    box("Gable vent",-1.94,-3.102,3.86,.46,.107,.38,P["black"])
    for j in range(5):box("Vent horizontal blade",-1.94,-3.16,3.73+j*.065,.408,.05,.029,P["ivory"])
    window(-1.94,-3.08,1.91,1.62,1.42,trim=P["ivory"]);window(2.18,-2.15,1.94,1.47,1.35,trim=P["ivory"])
    door(.07,-2.16,1.42,2.12,P["rust"])
    box("Verandah deck",1.55,-2.85,.18,4.25,1.57,.31,P["oak"])
    canopy=box("Lean-to veranda roof",1.55,-2.74,2.96,4.40,1.68,.15,P["tin"]);canopy.rotation_euler.x=.14
    for x in (-.52,1.34,3.6):
        box("Turned verandah post",x,-3.53,1.55,.13,.13,2.5,P["ivory"])
        beam("Verandah fretwork",(x,-3.53,2.51),(x+.32,-3.53,2.80),.069,.08,P["ivory"])
    stone_steps(.07,-3.55,1.27,3);path(.07,-4.42,1.18,.9)
    box("Corbelled chimney",2.38,1.64,4.66,.61,.65,2.30,P["rust"])
    box("Chimney corbel",2.38,1.64,5.76,.76,.80,.12,P["brick"])
    for x in (2.24,2.52):cone("Chimney pot",x,1.64,6,.122,.08,.39,P["rust"])
def midcentury():
    plot(13.5,9.3)
    box("Low clean-lined body",-.49,.82,1.45,8.6,5.3,2.77,P["sand"])
    roof_poly("Butterfly roof",-.49,-2.03,3.65,[(-4.64,3.63),(-.2,2.88),(4.63,3.50)],P["roof"])
    for x,y,a in [(-3.09,-1.89,3.82),(1.57,-1.89,3.14)]:
        for k in range(int(a/.30)):
            box("Vertical western red cedar",x-a/2+k*.30,y,1.46,.28,.056,2.5,P["oak"])
    for x in (-3.30,-2.16,.61,1.89):
        window(x,-1.98,1.73,1.04,1.00,trim=P["black"])
    door(-.76,-2.0,1.17,1.98,P["sage"])
    box("Brick planter wall",-2.7,-2.35,.30,3.6,.62,.60,P["sand"])
    bricks(-4.50,-.90,-2.68,.10,.61,brickset,.15,.33)
    for x in (-4.21,-3.3,-2.4,-1.5):shrub(x,-2.35,.60,.28)
    carport=box("Thin carport canopy",4.74,.37,2.50,2.27,4.66,.15,P["roof"])
    for y in (-1.7,2.38):box("Carport steel support",5.72,y,1.25,.14,.14,2.50,P["black"])
    box("Permeable driveway",4.60,-1.58,.045,2.66,4.7,.09,P["paver"],.025,land)
    for i in range(5):box("Driveway joint",4.6,-3.45+i*.92,.098,2.56,.035,.015,P["ground"],.001,land)
    tree(-5.4,-2.48,h=2.81);shrub(-5.55,1.33,r=.42)
    path(-.78,-4.10,1.33,2.12);stone_steps(-.76,-2.22,1.4,2)
    for x in (1.1,2.3,3.23):shrub(x,-3.82,r=.21)
def duplex():
    plot(13,9);garden(-3.54,-5.18,2.5)
    for i,x in enumerate((-2.50,2.50)):
        siding=P["rust"] if i==0 else P["ivory"];h=5.05 if i==0 else 5.55
        box("Twin residence",x,.44,(h+.20)/2,4.79,5.67,h-.16,siding)
        if not i:bricks(x-2.39,x+2.39,-2.416,.24,4.86,brickset,.19,.39)
        else:cladding(x-2.38,x+2.38,-2.43,.2,5.3,.23,P["ivory"])
        roof_poly("Asymmetric standing-seam roof",x,-2.72,3.48,[(-2.58,h+.02),(-.65 if not i else .72,h+1.26),(2.58,h+.18)],P["roof"] if not i else P["tin"])
        gable(x,-2.39,2.36,h-.02,h+.96,siding)
        for j in range(9):
            box("Vertical timber screen",x+.69+j*.16,-2.52,4.05,.057,.144,1.76,P["oak"])
        window(x-.90,-2.49,3.92,1.77,1.86)
        window(x-.80,-2.48,1.52,1.25,1.29)
        door(x+1.43,-2.49,1.37,2.05,P["sage"] if not i else P["rust"])
        stone_steps(x+1.43,-2.82,1.28,3);path(x+1.43,-4.06,1.16,1.44)
        box("Front rain planter",x-1.03,-3.12,.23,2.65,.74,.44,P["sand"])
        for j in range(4):shrub(x-1.95+j*.59,-3.11,.44,.22)
    box("Shared party wall",0,.46,2.66,.26,5.70,5.28,P["sand"])
def walkup():
    plot(15.2,10.8)
    box("Masonry apartment core",0,.78,4.45,10.7,6.95,8.66,P["sand"])
    box("Recessed ground level",0,-2.50,1.32,10.55,.21,2.36,P["stone"])
    for level in range(3):
        z=1.53+level*2.78
        for x in (-3.55,0,3.55):
            window(x,-2.77,z,2.18,1.87,side=False,trim=P["black"])
            if level:
                box("Cantilevered balcony",x,-3.13,z-1.02,2.81,1.36,.21,P["stone"],.028)
                rail(x,-3.78,z-.92,2.76)
                for x1 in (-1.02,.98):shrub(x+x1,-3.49,z-.86,.22)
        for y in (-.90,1.71,3.38):window(-5.39,y,z,1.25,1.59,side=True)
    for x in (-5.24,-1.82,1.82,5.24):box("Biscuit facade pilaster",x,-2.82,4.45,.20,.28,8.85,P["ivory"])
    for z in (2.83,5.63,8.84): box("String course",0,-2.74,z,11.08,.46,.23,P["ivory"])
    box("Dark roof",0,.78,8.89,10.83,6.98,.15,P["roof"])
    for x in (-5.17,5.17):box("Roof parapet",x,.78,9.15,.14,6.8,.44,P["ivory"])
    box("Roof parapet",0,-2.56,9.15,10.4,.16,.44,P["ivory"])
    tree(-6.19,-2.87,h=3.55);tree(5.96,-3.14,h=3.16)
    for x in (-4.57,4.56):path(x,-4.94,1.5,1.90)
    for x in (-3.2,-2.2,2.22,3.24):shrub(x,-4.64,r=.37)
def loft():
    plot(14.1,10.8)
    box("Reclaimed brick workshop",-.11,.54,2.20,11.73,7.22,4.40,P["rust"])
    for i in range(3):
        x=-4.01+3.91*i
        roof_poly("Industrial sawtooth",x,-3.14,4.27,[(-1.99,4.44),(1.10,5.91),(1.97,4.42)],P["roof"])
        if i!=2:box("Clerestory lining",x+1.12,.57,5.50,.08,6.92,.53,P["glass"])
        for j in range(4):box("Dark roof mullion",x+1.12,-2.81+j*1.75,5.51,.10,.065,.57,P["black"])
    for i in range(5):
        x=-4.68+2.28*i; window(x,-3.11,2.24,1.69,2.86,trim=P["black"])
        for v in (-.50,.10,.67):box("Steel transom",x,-3.21,2.26+v,1.58,.046,.039,P["black"])
        if i<4:bricks(x+.92,x+1.38,-3.125,.31,4.28,brickset,.21,.40)
    for y in (-1.80,1.2,3.42):window(-6.01,y,2.32,1.51,1.84,side=True)
    for z in (.26,.52,3.94):box("Brick belt",-.10,-3.15,z,11.86,.156,.11,P["brick"])
    box("Office entrance canopy",3.82,-3.50,3.43,2.05,1.42,.14,P["black"])
    for x in (3.82,4.65):box("Canopy post",x,-4.13,1.73,.085,.085,3.36,P["black"])
    door(4.19,-3.23,1.38,2.06,P["sage"])
    path(4.10,-4.83,1.77,2.0);tree(-5.68,-4.11,h=2.7)
    for x in (-4.5,-3.4,-2.2,-1.1,.1,1.3):shrub(x,-4.31,r=.25)
def tower():
    plot(16.2,12.6)
    box("Masonry podium",-.05,.55,1.41,12.86,7.86,2.83,P["paver"])
    for x in (-4.88,-2.5,0,2.5,4.88):window(x,-3.42,1.48,1.96,2.01,pane=P["glass"],cross=False)
    for k in range(6):
        z=3.96+2.26*k
        xshift=.18+min(k,4)*.195
        box("Set-back apartment storey",xshift,.67,z,8.75,6.7,2.27,P["glass"])
        box("Rounded slab edge",xshift,.17,z-1.06,9.75,7.97,.19,P["ivory"],.085)
        for i in range(7):
            x=xshift-4.31+1.429*i
            box("Vertical facade fin",x,-2.74,z,.092,.14,2.05,P["black"])
            if i in (2,4):box("Brushed copper separator",x+.24,-2.87,z,.22,.20,2.02,P["brass"])
        for y in (-2.12,-.73,.66,2.05,3.43):box("Side glazing fin",xshift-4.43,y,z,.12,.08,2.06,P["black"])
        for x in (xshift-2.36,xshift+2.36):
            box("Smoked glass guardrail",x,-3.75,z-.58,4.12,.065,.76,P["blue"])
            box("Powder-coated guardrail cap",x,-3.75,z-.17,4.13,.082,.045,P["black"])
        if k in (1,3,5):shrub(xshift+3.98,-3.34,z-.96,.29)
    box("Roof penthouse",1.12,1.31,16.63,5.25,4.08,2.09,P["black"])
    box("Roof crown",1.12,.70,17.75,7.84,5.75,.25,P["ivory"],.058)
    for i in range(6):box("Mechanical screen",-.99+i*.78,-1.8,17.12,.074,.19,1.14,P["brass"])
    tree(-6.3,-3.78,h=4.1);tree(6.6,-3.5,h=3.8)
    path(.02,-5.92,2.15,2.70)
    for x in (-4.7,-3.35,3.35,4.70):shrub(x,-5.25,r=.40)
def mixed_use():
    plot(17.1,12.25)
    box("Corner retail podium",0,.40,1.47,14.72,8.46,2.96,P["rust"])
    for j in range(6):
        x=-6.02+2.39*j
        window(x,-3.86,1.48,1.96,2.17,trim=P["black"],cross=False)
        box("Street awning",x,-4.24,2.66,2.12,.91,.12,P["brass"],.035)
    for y in (-1.9,.57,2.91):window(-7.42,y,1.42,1.9,2.05,side=True)
    for k in range(3):
        w=13.04-k*2.28;d=6.67-k*.55;x=.22+k*.53;y=.64+k*.52;z=4.24+k*2.53
        box("Stepped office storey",x,y,z,w,d,2.52,P["blue"] if k%2 else P["glass"],.035)
        for a in (-1,1):
            box("Floor overhang",x,y,z+a*1.24,w+.34,d+.36,.20,P["sand"],.045)
        y0=y-d/2-.07
        for i in range(int(w/.63)+1):
            X=x-w/2+i*.63
            box("Deep terracotta shade blade",X,y0,z,.105,.23+(i%3)*.085,2.28,P["rust"],.018)
        for i in range(int(d/.88)+1):box("Vertical side mullion",x-w/2-.03,y-d/2+i*.88,z,.095,.063,2.27,P["black"])
        if k:
            ledge=y0-.515
            for i in range(8):shrub(x-w/2+.45+i*(w-.9)/7,ledge,z-1.12,.23)
            box("Setback roof garden rail",x,ledge-.27,z-.71,w-.15,.06,.72,P["blue"])
    box("Rooftop frame",1.28,1.38,10.94,8.93,5.53,.20,P["black"],.046)
    tree(-6.48,-4.60,h=3.88);tree(6.61,-4.61,h=3.96)
    for x in (-4.57,-2.2,.2,2.61,4.91):path(x,-5.75,1.39,1.65)
def build(key):
    global arch,land,studio,P,greens,brickset,R
    bpy.ops.wm.read_factory_settings(use_empty=True);s=bpy.context.scene;R=random.Random(key)
    arch=coll("Architecture");land=coll("Landscape");studio=coll("Camera and lights")
    p={"ivory":"EEE3CE","stone":"D7C7AB","sand":"D3AF8C","paver":"9E988A","base":"B9AA91","ground":"82836A","grass":"676C46","brick":"87483A","rust":"A3614A","sage":"8E9C85","tin":"686E68","roof":"4C554E","oak":"B58451","bark":"6B583C","black":"323B35","glass":"52787B","blue":"6E9390","frame":"C5AA83","door":"426259","brass":"92745D"}
    P={k:mat(k,v,.69 if k not in ("glass","blue","brass") else .31,.24 if k in ("glass","blue","brass","roof","tin") else 0) for k,v in p.items()}
    greens=[mat("Foliage "+str(i),h,.82) for i,h in enumerate(("64754B","4F6543","81915A","9AA66D","708057"))]
    brickset=[mat("Clay "+str(i),h,.78) for i,h in enumerate(("A4624C","A56951","95533F","B17153","9D604A"))]
    globals()[key.replace("-","_")]()
    augment(key)
    backdrop, keycolor, power, sun_size, ray, sky, _=ART[key]
    objects=list(arch.objects)+list(land.objects)
    bpy.context.view_layer.update()
    bb=[o.matrix_world@Vector(c) for o in objects for c in o.bound_box]
    hi=max(v.z for v in bb)
    floor=mat("Studio backdrop",backdrop,.85)
    box("Studio floor",0,0,-.66,200,200,.22,floor,0,studio)
    s.world=bpy.data.worlds.new("Soft sky");s.world.use_nodes=True
    b=s.world.node_tree.nodes["Background"];b.inputs[0].default_value=(.72,.79,.88,1);b.inputs[1].default_value=sky
    sun=bpy.data.lights.new("Late sun","SUN");sun.energy=power;sun.angle=sun_size;sun.color=tuple(c/255 for c in bytes.fromhex(keycolor))
    so=bpy.data.objects.new("Late sun",sun);studio.objects.link(so);so.rotation_euler=Vector(ray).to_track_quat('-Z','Y').to_euler()
    area=bpy.data.lights.new("Bounce","AREA");area.energy=650;area.size=11
    ao=bpy.data.objects.new("Bounce",area);studio.objects.link(ao);ao.location=(-6,-8,13);ao.rotation_euler=(-ao.location).to_track_quat('-Z','Y').to_euler()
    cam=bpy.data.cameras.new("Architecture plate");o=bpy.data.objects.new("Architecture plate",cam);studio.objects.link(o)
    target=Vector((0,0,hi*.36));o.location=Vector((-15,-24,16+hi*.62));o.rotation_euler=(target-o.location).to_track_quat('-Z','Y').to_euler()
    cam.type='ORTHO';s.camera=o
    m=o.rotation_euler.to_matrix()
    points=[m.transposed()@(v-target) for v in bb]
    xmin,xmax=min(v.x for v in points),max(v.x for v in points)
    ymin,ymax=min(v.y for v in points),max(v.y for v in points)
    o.location+=m@Vector(((xmin+xmax)/2,(ymin+ymax)/2,0))
    cam.ortho_scale=max(xmax-xmin,(ymax-ymin)*1024/854)*1.20

    s.unit_settings.system='METRIC'
    s.render.engine='CYCLES';s.cycles.samples=29;s.cycles.use_denoising=False;s.cycles.adaptive_threshold=.044;s.cycles.max_bounces=5
    s.render.resolution_x=1024;s.render.resolution_y=854;s.render.resolution_percentage=100
    s.render.image_settings.file_format='WEBP';s.render.image_settings.quality=94
    for screen in bpy.data.screens:
        for a in screen.areas:
            if a.type=="VIEW_3D":a.spaces.active.region_3d.view_perspective='CAMERA'
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/"source"/(key+".blend")),compress=True)
    bpy.ops.object.select_all(action='DESELECT')
    for o in objects:o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=str(ROOT/"models"/(key+".glb")),export_format='GLB',use_selection=True,export_animations=False)
    s.render.filepath=str(ROOT/"models"/(key+".webp"));bpy.ops.render.render(write_still=True)
    print("COMPLETED",key,hi,len(objects),flush=True)
# Individual surroundings, exterior hardware and lighting subjects.
# Backdrop / key color / power / sun size / ray direction / skylight / white balance title
ART = {
 "victorian": ("8D9D93","FFE4BD",2.7,.11,(.67,.94,-.82),.30,"Bóng nắng trên phố"),
 "weatherboard": ("DBC189","FFF1CB",2.3,.17,(.79,.73,-1.04),.41,"Sáng ấm ngoài hiên"),
 "midcentury": ("CBA48F","FFD2A4",3.25,.087,(.98,.70,-.68),.27,"Nắng muộn màu đất nung"),
 "duplex": ("9BA4BA","FFE7D0",2.3,.13,(.92,-.38,-.85),.44,"Nền xanh tím nhạt"),
 "walkup": ("BDCFBB","FFECD4",2.55,.15,(.77,1.03,-1.13),.36,"Nắng xiên trên ban công"),
 "loft": ("706F73","FFDAB0",2.8,.095,(.82,.84,-.98),.22,"Xưởng gạch nền than"),
 "tower": ("647C93","FFE2C5",2.6,.15,(.88,.69,-1.00),.34,"Hổ phách trên nền lam"),
 "mixed-use": ("A5BBC5","FFF0D9",2.4,.17,(.86,.60,-1.12),.40,"Nền xanh sương"),
}
def bump_material(m,scale,strength,dist,axes):
    n=m.node_tree.nodes;l=m.node_tree.links;bs=n.get("Principled BSDF")
    tc=n.new("ShaderNodeTexCoord");v=n.new("ShaderNodeVectorMath");v.operation="MULTIPLY";v.inputs[1].default_value=axes
    l.new(tc.outputs["Geometry"] if "Geometry" in tc.outputs else tc.outputs["Object"],v.inputs[0])
    tex=n.new("ShaderNodeTexNoise");tex.inputs["Scale"].default_value=scale;tex.inputs["Detail"].default_value=2.8;l.new(v.outputs[0],tex.inputs["Vector"])
    bn=n.new("ShaderNodeBump");bn.inputs["Strength"].default_value=strength;bn.inputs["Distance"].default_value=dist
    l.new(tex.outputs["Fac"],bn.inputs["Height"]);l.new(bn.outputs[0],bs.inputs["Normal"])
def verge(y,w,trim):
    box("Street paving",0,y,.022,w,.66,.089,P["paver"],.026,land)
    for j in range(int(w/.51)):
        box("Paving scored joint",-w/2+.28+j*.51,y,.068,.011,.61,.010,trim,.001,land)
    box("Chamfered pavement edge",0,y-.34,.017,w,.078,.071,P["sand"],.017,land)
def front_fence(x0,x1,y,fence,height=.72,hgap=0):
    n=max(2,round((x1-x0)/.19))
    for z in (.21,height-.10):box("Fence stringer",(x0+x1)/2,y,z,x1-x0,.049,.039,fence,.005,land)
    for i in range(n+1):
        x=x0+i*(x1-x0)/n
        if hgap and abs(x)<hgap:continue
        box("Fence picket",x,y,height*.51,.043,.046,height,fence,.007,land)
        if i%5==0:cone("Picket finial",x,y,height+.022,.035,0,.055,fence,4,land)
def bench(x,y,z,w,wood):
    for dy in (-.145,-.047,.047,.145):box("Bench timber slat",x,y+dy,z+.45,w,.078,.058,wood,.014,land)
    for dx in (-w*.36,w*.36):
        for dy in (-.123,.123):box("Powder-coated bench leg",x+dx,y+dy,z+.23,.081,.063,.43,P["black"],.008,land)
def planter(x,y,z,w,d=.41):
    box("Folded steel planter",x,y,z+.16,w,d,.32,P["brass"],.025,land)
    box("Soil inset",x,y,z+.323,w-.055,d-.045,.021,P["ground"],.004,land)
    for i in range(max(2,int(w/.42))):
        shrub(x-w/2+.24+i*.41,y,z+.33,.15+R.random()*.13)
def vent(x,y,z):
    box("Climate plant casing",x,y,z+.21,.72,.59,.42,P["paver"],.024)
    for i in range(8): box("Vent stamped slot",x-.28+i*.080,y-.302,z+.22,.021,.021,.236,P["black"],.004)
    for i in range(4): box("Vent top grille",x,y-.168+i*.112,z+.429,.49,.041,.018,P["roof"],.005)
def trough(x,y,z,w,finish):
    box("Folded gutter",x,y,z,w,.104,.115,finish,.017)
    for xx in (x-w*.42,x+w*.42):box("Gutter bracket",xx,y-.027,z-.025,.05,.055,.094,finish,.005)
def sloped_glass(x,y,a,b,w=.73,d=1.07):
    xa,za=a;xb,zb=b
    z=za+(x-xa)*(zb-za)/(xb-xa)
    theta=-atan2(zb-za,xb-xa)
    for offset,dx,dy,m in ((.08,w+.105,d+.11,P["black"]),(.13,w,d,P["blue"])):
        o=box("Rooflight assembly",x,y,z+offset,dx,dy,.053,m,.011)
        o.rotation_euler.y=theta
def rail_edge(x,y0,y1,z):
    for z1 in (z+.14,z+1.02):box("Return balustrade",x,(y0+y1)/2,z1,.047,y1-y0,.058,P["black"],.006)
    for j in range(max(2,int((y1-y0)/.225))):
        y=y0+.11+j*.225;box("Side rail spindle",x,y,z+.57,.04,.039,.93,P["black"],.003)
def augment(key):
    exterior=mat("Architectural charcoal","353A32",.54,.18)
    for m in (P["stone"],P["sand"],P["paver"],P["rust"],P["brick"]):
        bump_material(m,41,.19,.022,(1,1,1.2))
    bump_material(P["oak"],16,.22,.011,(3.8,3.8,.28))
    if key == "victorian":
        verge(-4.27,11.48,exterior)
        for a,b in ((-5.66,-3.76),(-2.51,.64),(1.86,5.67)):
            front_fence(a,b,-3.79,exterior,.66)
        for x in (-3.67,-2.59,.58,1.91):
            box("Capped masonry gate pier",x,-3.79,.44,.21,.30,.86,P["stone"],.017,land)
            box("Gate pier cap",x,-3.79,.89,.315,.36,.11,P["ivory"],.022,land)
        for x in (-3.79,.56):
            box("Pressed brass address plate",x,-2.48,1.29,.124,.035,.201,P["brass"],.011)
            box("Sandstone door transom",x+.58,-2.45,2.55,1.18,.19,.12,P["ivory"],.009)
        for x in (-3.85,3.97):
            box("Round-section cast-iron downpipe",x,-2.47,1.66,.071,.076,3.07,P["black"],.026)
        for x in (-3.33,-.08,1.55,3.18):planter(x,-2.98,3.11,.51,.29)
    elif key == "weatherboard":
        verge(-4.34,11.31,exterior)
        for a,b in ((-5.5,-.66),(.79,5.54)):front_fence(a,b,-3.94,P["ivory"],.68)
        for x in (-3.49,3.49):
            trough(x,.65,3.31,.25,P["tin"])
            box("Rainwater downpipe",x,-2.07,1.78,.077,.076,3.09,P["tin"],.024)
        box("Letterbox post",.93,-3.92,.44,.072,.083,.85,exterior,.008,land)
        box("Cast mailbox",.93,-3.92,.88,.31,.35,.23,P["rust"],.043,land)
        bench(3.65,-3.27,.28,.97,P["oak"])
        planter(-2.03,-3.26,.08,1.07)
        for x in (-2.67,-1.24):
            box("Turned porch bracket",x,-3.09,2.83,.20,.16,.23,P["ivory"],.015)
    elif key == "midcentury":
        verge(-4.19,11.8,exterior)
        planter(-4.11,-2.78,.06,1.3);bench(-2.10,-3.04,0,.88,P["oak"])
        for y in (-.35,1.21,2.63):window(-4.84,y,1.71,1.09,.79,pane=P["glass"],side=True,cross=False)
        sloped_glass(-2.77,1.37,(-5.13,3.61),(-.69,2.88),.80,1.14)
        sloped_glass(-1.46,1.37,(-5.13,3.61),(-.69,2.88),.66,.91)
        trough(4.75,-1.98,2.46,2.25,P["black"])
        for x in (-1.98,.12,2.55):box("Frosted entry marker",x,-3.98,.22,.05,.06,.41,P["brass"],.008,land)
    elif key == "duplex":
        verge(-4.16,12.1,exterior)
        for x in (-4.92,4.92):
            for j in range(15):
                box("Slatted side privacy fence",x,-1.56+j*.22,.44,.073,.124,.88,P["oak"],.007,land)
        for x in (-2.50,2.50):
            planter(x-.70,-2.96,.45,.71,.33)
            box("Entrance canopy",x+1.29,-2.64,2.58,1.25,.69,.08,exterior,.026)
            for dx in (-.63,.63):box("Canopy standing rib",x+1.29+dx,-2.66,2.63,.032,.64,.075,exterior,.008)
        sloped_glass(-3.76,1.50,(-5.08,5.07),(-3.15,6.31))
        sloped_glass(3.89,.92,(3.22,6.81),(5.08,5.73))
        planter(.02,-3.75,.08,1.04,.48)
    elif key == "walkup":
        verge(-4.90,14.37,exterior)
        for z in (3.40,6.18):
            for x in (-3.55,0,3.55):
                rail_edge(x-1.39,-3.75,-2.70,z-.52);rail_edge(x+1.39,-3.75,-2.70,z-.52)
        for x in (-4.6,-1.1,1.1,4.6):
            box("Wall lantern base",x,-2.91,1.88,.14,.18,.28,P["black"],.028)
            box("Frosted wall lantern",x,-3.02,1.87,.10,.09,.19,P["ivory"],.018)
        for x in (-2.75,2.74):vent(x,2.94,8.98);bench(x,-4.14,.05,1.44,P["oak"])
        planter(0,-4.24,.10,1.8)
        box("Rooftop planter screen",0,2.70,9.38,4.36,.108,.86,P["oak"],.017)
        for x in (-1.84,1.87):planter(x,.43,9.00,.94,.63)
    elif key == "loft":
        verge(-4.89,13.08,exterior)
        for y in (-.72,2.16):
            box("Reclaimed masonry buttress",-6.02,y,1.93,.19,.22,3.52,P["brick"],.014)
        for x in (-5.91,5.62):
            box("Copper drainpipe",x,-3.24,2.17,.096,.096,4.01,P["brass"],.026)
        for x in (-3.0,.91,4.82):
            for j in range(4):
                sloped_glass(x-.55,-2.27+j*1.57,(x-1.43,4.44),(x+1.66,5.91),.88,1.30)
        for x in (-3.80,-1.85,.16):
            box("Dark entry bollard",x,-4.56,.44,.118,.117,.87,exterior,.033,land)
            box("Reflector band",x,-4.56,.72,.124,.125,.075,P["ivory"],.01,land)
        bench(1.40,-3.85,.08,1.35,P["oak"])
    elif key == "tower":
        verge(-5.77,15.32,exterior)
        for x in (-4.80,-3.17,3.19,4.83):planter(x,-4.62,.05,1.29,.65)
        for x in (-2.91,3.95):bench(x,-4.72,0,1.13,P["oak"])
        for x in (-3.09,4.55):
            for z in (5.01,9.53,14.05):box("Champagne metal balcony edge",x,-3.80,z,.085,.064,.96,P["brass"],.008)
        for X in (2.19,3.06):vent(X,1.19,17.88)
        solar=mat("Photovoltaic glass","2C4A62",.24,.4)
        for x in (-1.67,-.72,.24,1.19):
            o=box("Roof solar panel",x,-.17,18.04,.84,1.22,.082,solar,.010)
            o.rotation_euler.x=.13
            for y in (-.41,-.17,.07):box("Solar cell joint",x,y,18.083+(y+.17)*.13,.80,.012,.009,P["black"],.002)
    elif key == "mixed-use":
        verge(-5.62,16.05,exterior)
        for x in (-5.60,-3.09,3.12,5.60):planter(x,-4.90,.03,1.13,.41)
        for x in (-1.65,1.60):bench(x,-4.86,0,1.46,P["oak"])
        for x in (-4.44,5.49):
            box("Street lighting post",x,-5.28,1.22,.087,.087,2.44,P["black"],.027,land)
            box("Street lighting head",x,-5.11,2.46,.145,.38,.092,P["black"],.022,land)
        for x in (-1.60,1.5,3.15):vent(x,2.29,11.06)
        for i in range(13):
            x=-2.40+i*.60;box("Rooftop screen picket",x,-.98,11.47,.08,.11,.79,P["oak"],.01)

if __name__=='__main__':
    selected=sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else KEYS
    for model in (selected or KEYS):build(model)
