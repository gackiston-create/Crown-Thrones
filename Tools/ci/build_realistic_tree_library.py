#!/usr/bin/env python3
"""Build a ten-species, game-ready procedural tree library in Blender.

Outputs a native .blend scene, a GLB library, and a rendered contact sheet.
All geometry is real mesh geometry; no billboard or image planes are used.
"""
import bpy
import bmesh
import math
import os
import random
from mathutils import Vector

OUT = os.environ.get("REGNARIS_TREE_OUTPUT", "BuildData/TreeLibrary")
os.makedirs(OUT, exist_ok=True)
SEED = 1836
random.seed(SEED)

def material(name, color, roughness=0.82, subsurface=0.0):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*color, 1.0)
    m.use_nodes = True
    p = m.node_tree.nodes.get("Principled BSDF")
    p.inputs["Base Color"].default_value = (*color, 1.0)
    p.inputs["Roughness"].default_value = roughness
    if "Subsurface Weight" in p.inputs:
        p.inputs["Subsurface Weight"].default_value = max(subsurface,.12 if any(k in name.lower() for k in ("foliage","needles","fronds")) else subsurface)
    if "Sheen Weight" in p.inputs and any(k in name.lower() for k in ("foliage","needles","fronds")):
        p.inputs["Sheen Weight"].default_value = .22
    if "Coat Weight" in p.inputs and "Bark" in name:
        p.inputs["Coat Weight"].default_value = .12
    # Subtle procedural surface variation prevents bark and foliage from reading as flat paint.
    nodes=m.node_tree.nodes; links=m.node_tree.links
    noise=nodes.new("ShaderNodeTexNoise"); noise.inputs["Scale"].default_value=31 if "Bark" in name else 10
    noise.inputs["Detail"].default_value=5.0; noise.inputs["Roughness"].default_value=.68
    bump=nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value=.24 if "Bark" in name else .045
    bump.inputs["Distance"].default_value=.065 if "Bark" in name else .012
    links.new(noise.outputs["Fac"],bump.inputs["Height"]); links.new(bump.outputs["Normal"],p.inputs["Normal"])
    ramp=nodes.new("ShaderNodeValToRGB")
    if "Bark" in name:
        ramp.color_ramp.elements[0].position=.22; ramp.color_ramp.elements[0].color=(*tuple(c*.48 for c in color),1)
        ramp.color_ramp.elements[1].position=.78; ramp.color_ramp.elements[1].color=(*tuple(min(1,v*1.48) for v in color),1)
        links.new(noise.outputs["Fac"],ramp.inputs["Fac"]); links.new(ramp.outputs["Color"],p.inputs["Base Color"])
    elif any(k in name.lower() for k in ("foliage","needles","fronds")):
        ramp.color_ramp.elements[0].position=.24
        ramp.color_ramp.elements[0].color=(*tuple(v*.72 for v in color),1)
        ramp.color_ramp.elements[1].position=.76
        ramp.color_ramp.elements[1].color=(*tuple(min(1,v*1.18+.012) for v in color),1)
        links.new(noise.outputs["Fac"],ramp.inputs["Fac"])
        links.new(ramp.outputs["Color"],p.inputs["Base Color"])
    return m

BARK = {
    "oak": material("Bark | mature oak | fissured umber", (0.19,0.105,0.055)),
    "birch": material("Bark | silver birch | pale silver", (0.72,0.70,0.60)),
    "spruce": material("Bark | spruce | cool dark brown", (0.22,0.16,0.12)),
    "pine": material("Bark | pine | warm russet", (0.35,0.20,0.12)),
    "cherry": material("Bark | cherry | warm chestnut", (0.32,0.15,0.10)),
    "acacia": material("Bark | acacia | ochre grey", (0.39,0.30,0.18)),
    "maple": material("Bark | maple | charcoal brown", (0.24,0.14,0.10)),
    "poplar": material("Bark | poplar | pale grey", (0.55,0.50,0.42)),
    "willow": material("Bark | willow | weathered grey", (0.36,0.31,0.25)),
    "palm": material("Bark | palm | fibrous tan", (0.42,0.27,0.13)),
}
LEAF = {
    "oak": [material("Oak foliage | deep forest",(.045,.15,.045)), material("Oak foliage | sunlit",(.14,.28,.065)), material("Oak foliage | shadow",(.022,.075,.025))],
    "birch": [material("Birch foliage | spring green",(.16,.32,.075)), material("Birch foliage | light",(.31,.46,.13)), material("Birch foliage | shadow",(.075,.17,.04))],
    "spruce": [material("Spruce needles | blue green",(.025,.12,.105)), material("Spruce needles | light",(.07,.20,.16)), material("Spruce needles | deep",(.012,.065,.055))],
    "pine": [material("Pine needles | olive",(.07,.17,.065)), material("Pine needles | sun",(.17,.28,.085)), material("Pine needles | shade",(.03,.085,.04))],
    "cherry": [material("Cherry blossom | blush",(.72,.30,.39),.78,.08), material("Cherry blossom | pale petals",(.94,.59,.63),.76,.1), material("Cherry leaves | muted green",(.12,.25,.085))],
    "acacia": [material("Acacia canopy | sage",(.22,.32,.12)), material("Acacia canopy | sunlit",(.38,.47,.18)), material("Acacia canopy | shadow",(.12,.21,.065))],
    "maple": [material("Maple foliage | emerald",(.055,.20,.055)), material("Maple foliage | light",(.19,.34,.075)), material("Maple foliage | shadow",(.025,.095,.03))],
    "poplar": [material("Poplar foliage | green",(.08,.22,.07)), material("Poplar foliage | light",(.21,.35,.10)), material("Poplar foliage | shadow",(.035,.12,.04))],
    "willow": [material("Willow foliage | soft sage",(.19,.31,.10)), material("Willow foliage | pale",(.34,.46,.17)), material("Willow foliage | shadow",(.085,.19,.055))],
    "palm": [material("Palm fronds | deep green",(.035,.17,.09)), material("Palm fronds | sunlit",(.12,.31,.13)), material("Palm fronds | shadow",(.015,.085,.05))],
}
GROUND = material("Display plinth | warm natural soil",(.20,.18,.13))

def mesh_object(name, verts, faces, mats, indices=None):
    me=bpy.data.meshes.new(name+"_Mesh")
    me.from_pydata(verts,[],faces)
    me.validate(verbose=True, clean_customdata=True)
    bm=bmesh.new(); bm.from_mesh(me)
    if bm.faces:
        bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=0.0001)
        bmesh.ops.dissolve_degenerate(bm, edges=list(bm.edges), dist=0.00001)
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(me); bm.free(); me.update()
    me.materials.clear()
    for m in mats: me.materials.append(m)
    ob=bpy.data.objects.new(name,me)
    bpy.context.collection.objects.link(ob)
    if indices:
        for poly,idx in zip(me.polygons,indices): poly.material_index=idx
    for p in me.polygons: p.use_smooth=("Trunk" in name or "Branches" in name or "Canopy" in name)
    return ob

def add_tube(verts,faces,indices,points,radii,sides=7,mat_index=0):
    pts=[Vector(p) for p in points]
    tube_start=len(verts)
    for j,p in enumerate(pts):
        tangent=(pts[min(j+1,len(pts)-1)]-pts[max(j-1,0)]).normalized()
        ref=Vector((0,0,1))
        if abs(tangent.dot(ref))>.92: ref=Vector((0,1,0))
        u=tangent.cross(ref).normalized()
        v=tangent.cross(u).normalized()
        start=len(verts)
        for k in range(sides):
            a=2*math.pi*k/sides
            q=p+radii[j]*(math.cos(a)*u+math.sin(a)*v)
            verts.append(tuple(q))
        if j:
            prev=start-sides
            for k in range(sides):
                faces.append((prev+k,prev+(k+1)%sides,start+(k+1)%sides,start+k))
                indices.append(mat_index)
    faces.append(tuple(range(tube_start+sides-1,tube_start-1,-1))); indices.append(mat_index)
    end=len(verts)-sides
    faces.append(tuple(end+k for k in range(sides))); indices.append(mat_index)

def leaf_cluster(verts,faces,indices,center,scale,mat_idx,kind="broad",count=20,rng=None):
    rng=rng or random
    c=Vector(center)
    sx,sy,sz=scale
    for _ in range(count):
        # Leaf bases sit inside the canopy; blades grow outward so they read as foliage,
        # not as detached confetti.
        d=Vector((rng.uniform(-1,1),rng.uniform(-1,1),rng.uniform(-.25,.9))).normalized()
        base=c+Vector((rng.uniform(-sx,sx),rng.uniform(-sy,sy),rng.uniform(-sz,sz)))
        if kind=="needle":
            length=rng.uniform(.15,.31)*max(sx,sy,sz)
            width=length*rng.uniform(.055,.10)
        else:
            length=rng.uniform(.11,.20)
            width=length*rng.uniform(.22,.34)
        tip=base+d*length
        side=d.cross(Vector((0,0,1)))
        if side.length<.08: side=d.cross(Vector((0,1,0)))
        side.normalize(); side*=width
        mid=base+d*length*.52
        ridge=mid+Vector((0,0,width*.22))
        n=len(verts)
        verts.extend([tuple(base),tuple(mid+side),tuple(tip),tuple(mid-side),tuple(ridge)])
        faces.extend([(n,n+1,n+4),(n+1,n+2,n+4),(n+2,n+3,n+4),(n+3,n,n+4)])
        indices.extend([mat_idx]*4)

def add_blade(verts,faces,indices,base,tip,width,mat_idx):
    b=Vector(base); t=Vector(tip); d=(t-b).normalized()
    side=d.cross(Vector((0,0,1)))
    if side.length<.05: side=d.cross(Vector((0,1,0)))
    side.normalize(); side*=width
    mid=b.lerp(t,.52)
    ridge=mid+Vector((0,0,width*.24))
    n=len(verts)
    verts.extend([tuple(b),tuple(mid+side),tuple(t),tuple(mid-side),tuple(ridge)])
    faces.extend([(n,n+1,n+4),(n+1,n+2,n+4),(n+2,n+3,n+4),(n+3,n,n+4)])
    indices.extend([mat_idx]*4)

def crown_mass(verts,faces,indices,center,scale,mat_idx,rng,segments=16,rings=9):
    # Low-poly but rounded foliage masses give the canopy depth behind the leaf detail.
    c=Vector(center); sx,sy,sz=scale
    start=len(verts)
    verts.append(tuple(c+Vector((0,0,sz))))
    for r in range(1,rings):
        phi=math.pi*r/rings
        for s in range(segments):
            theta=2*math.pi*s/segments
            jitter=rng.uniform(.86,1.14)
            verts.append((c.x+sx*math.sin(phi)*math.cos(theta)*jitter,
                          c.y+sy*math.sin(phi)*math.sin(theta)*jitter,
                          c.z+sz*math.cos(phi)*jitter))
    bottom=len(verts); verts.append(tuple(c-Vector((0,0,sz))))
    for s in range(segments):
        faces.append((start, start+1+s, start+1+(s+1)%segments)); indices.append(mat_idx)
    for r in range(rings-2):
        a=start+1+r*segments; b=a+segments
        for s in range(segments):
            faces.append((a+s,b+s,b+(s+1)%segments,a+(s+1)%segments)); indices.append(mat_idx)
    last=start+1+(rings-2)*segments
    for s in range(segments):
        faces.append((last+s,bottom,last+(s+1)%segments)); indices.append(mat_idx)

def add_leaf(verts,faces,indices,base,direction,length,width,mat_idx,kind="oval",rng=None):
    rng=rng or random
    d=Vector(direction).normalized()
    ref=Vector((0,0,1))
    if abs(d.dot(ref))>.90: ref=Vector((0,1,0))
    side=d.cross(ref).normalized()
    side.rotate(__import__("mathutils").Quaternion(d, rng.uniform(-.45,.45)))
    normal=d.cross(side).normalized()
    b=Vector(base); tip=b+d*length
    # Leaf outline profiles distinguish broad, palmate, lobed and narrow species.
    if kind=="oak_lobed": profile=[.18,.72,.48,.88,.52,.78,.28]
    elif kind=="maple_palmate": profile=[.12,.66,.30,.82,.26,.70,.10]
    elif kind=="lanceolate": profile=[.12,.58,.82,.72,.38,.16]
    elif kind=="compound": profile=[.12,.48,.62,.48,.08]
    else: profile=[.12,.62,.96,.88,.58,.22]
    verts_top=[]; verts_bottom=[]
    sections=len(profile)
    for i,wf in enumerate(profile):
        t=(i+1)/(sections+1)
        center=b.lerp(tip,t)+normal*(math.sin(math.pi*t)*width*.20)
        wf*=rng.uniform(.88,1.12)
        half=width*wf
        left=center-side*half
        right=center+side*half
        ridge=center+normal*(width*.20*math.sin(math.pi*t))
        verts_top.extend([tuple(left),tuple(ridge),tuple(right)])
        verts_bottom.extend([tuple(left-normal*.009),tuple(ridge-normal*.009),tuple(right-normal*.009)])
    start=len(verts)
    verts.extend(verts_top+verts_bottom)
    for i in range(sections-1):
        q=start+i*3; nq=q+3; back=start+sections*3
        faces.extend([(q,nq,nq+1,q+1),(q+1,nq+1,nq+2,q+2),
                      (back+q-start,back+q-start+1,back+nq-start+1,back+nq-start),
                      (back+q-start+1,back+q-start+2,back+nq-start+2,back+nq-start+1)])
        indices.extend([mat_idx]*4)
    faces.extend([(start,start+1,start+sections*3+1,start+sections*3),
                  (start+(sections-1)*3+2,start+(sections-1)*3+1,
                   start+(sections-1)*3+1+sections*3,start+(sections-1)*3+2+sections*3)])
    indices.extend([mat_idx,mat_idx])


def make_tree(species, origin, seed):
    rng=random.Random(seed)
    trunk_v=[]; trunk_f=[]; trunk_i=[]
    foliage_v=[]; foliage_f=[]; foliage_i=[]
    cfg={
      "oak":(8.8,.38),"birch":(10.0,.22),"spruce":(11.0,.29),
      "pine":(10.4,.31),"cherry":(7.2,.26),"acacia":(6.7,.28),
      "maple":(8.5,.34),"poplar":(11.2,.25),"willow":(7.6,.30),"palm":(9.8,.27)
    }
    height,base_r=cfg[species]
    lean=Vector((rng.uniform(-.24,.24),rng.uniform(-.24,.24),0))
    def trunk_center(z):
        t=z/height
        return Vector((lean.x*t*t,lean.y*t*t,z))
    # Mature trunk taper with a gentle, non-linear sweep.
    trunk_pts=[trunk_center(height*t) for t in (0,.12,.30,.52,.73,.88,.94)]
    radii=[base_r*1.65,base_r*1.32,base_r,base_r*.76,base_r*.57,base_r*.34,base_r*.10]
    add_tube(trunk_v,trunk_f,trunk_i,[tuple(p) for p in trunk_pts],radii,12)
    # Buttress roots are tapered and merge into the trunk rather than floating.
    if species not in ("palm","birch","poplar"):
        for k in range(5 if species in ("oak","maple","willow") else 4):
            ang=2*math.pi*k/5+rng.uniform(-.22,.22)
            d=Vector((math.cos(ang),math.sin(ang),0))
            add_tube(trunk_v,trunk_f,trunk_i,
              [tuple(d*base_r*.30),tuple(d*base_r*1.25+Vector((0,0,.04))),
               tuple(d*base_r*2.15+Vector((0,0,.20)))],
              [base_r*.42,base_r*.22,.012],7)
    def branch(points,rad):
        # A gentle wandering centreline replaces the rigid straight-stick look.
        p0,p1=Vector(points[0]),Vector(points[-1])
        axis=(p1-p0).normalized()
        side=axis.cross(Vector((0,0,1)))
        if side.length<.05: side=axis.cross(Vector((0,1,0)))
        side.normalize()
        bend=rng.uniform(-.10,.10)*(p1-p0).length
        pts=[p0,p0.lerp(p1,.24)+side*bend*.35+Vector((0,0,rng.uniform(-.035,.035))),
             p0.lerp(p1,.53)+side*bend+Vector((0,0,rng.uniform(-.04,.04))),
             p0.lerp(p1,.81)+side*bend*.42,p1]
        radii=[rad,rad*.82,rad*.58,rad*.30,.004]
        add_tube(trunk_v,trunk_f,trunk_i,[tuple(p) for p in pts],radii,7)
    def leaf_at(p,axis,count=5):
        # Compact natural sprays of individually modelled leaves around twig tips.
        p=Vector(p); axis=Vector(axis).normalized()
        for q in range(count):
            d=(axis+Vector((rng.uniform(-.85,.85),rng.uniform(-.85,.85),rng.uniform(-.25,.9)))).normalized()
            base=p+Vector((rng.uniform(-.055,.055),rng.uniform(-.055,.055),rng.uniform(-.045,.045)))
            length={"oak":.31,"birch":.23,"cherry":.22,"acacia":.23,"maple":.30,
                    "poplar":.26,"willow":.25}.get(species,.22)*rng.uniform(.72,1.28)
            width=length*({"birch":.31,"willow":.20,"poplar":.24,"acacia":.18}.get(species,.38))
            if species=="cherry" and rng.random()<.78:
                # Small five-petal blossom clusters, not pink spherical blobs.
                for petal in range(5):
                    ang=petal*2*math.pi/5+rng.uniform(-.12,.12)
                    pd=(Vector((math.cos(ang),math.sin(ang),.25))+axis*.25).normalized()
                    add_leaf(foliage_v,foliage_f,foliage_i,base,pd,.075,.032,
                             rng.choices([0,1],[.7,.3])[0],"oval",rng)
            else:
                kind={"oak":"oak_lobed","maple":"maple_palmate","willow":"lanceolate",
                      "poplar":"lanceolate","birch":"oval","acacia":"compound"}.get(species,"oval")
                mi=rng.choices([0,1,2],[.58,.27,.15])[0]
                add_leaf(foliage_v,foliage_f,foliage_i,base,d,length,width,mi,kind,rng)
    if species=="palm":
        crown_z=height*.88
        for k in range(12):
            ang=2*math.pi*k/17+rng.uniform(-.13,.13)
            d=Vector((math.cos(ang),math.sin(ang),0))
            length=rng.uniform(3.5,4.5)
            p0=trunk_center(crown_z)
            p1=p0+d*.82+Vector((0,0,.52))
            p2=p0+d*length*.70+Vector((0,0,-.42))
            p3=p0+d*length+Vector((0,0,-1.75*rng.uniform(.82,1.12)))
            branch([p0,p1,p2,p3],.075)
            # Pinnate fronds: paired tapered leaflets angle backward along the rachis.
            for j in range(3,22):
                t=j/23
                c=p1.lerp(p3,t)
                envelope=math.sin(math.pi*t)**.72
                for side_sign in (-1,1):
                    lateral=Vector((-d.y,d.x,0))*side_sign
                    tip=c+lateral*(.18+.92*envelope)+d*(.22+.24*envelope)+Vector((0,0,-.32*envelope))
                    leaflet_length=(tip-c).length
                    add_leaf(foliage_v,foliage_f,foliage_i,c,tip-c,
                             leaflet_length,.030*envelope+.010,
                             rng.choices([0,1,2],[.58,.28,.14])[0])
    elif species in ("spruce","pine"):
        tiers=10 if species=="spruce" else 8
        for level in range(tiers):
            t=(level+rng.uniform(.12,.42))/tiers
            z=height*(.28+.66*t)
            radius=(1-t)**(1.05 if species=="spruce" else .72)*(2.65 if species=="spruce" else 2.35)+.14
            n=7 if level<6 else 5
            for k in range(n):
                ang=2*math.pi*k/n+level*2.399+rng.uniform(-.20,.20)
                d=Vector((math.cos(ang),math.sin(ang),0))
                start=trunk_center(z)
                droop=-.18 if species=="spruce" else -.04
                end=start+d*radius+Vector((0,0,radius*droop+.22))
                mid=start.lerp(end,.55)+Vector((0,0,.12))
                branch([start,mid,end],base_r*.31)
                # Several irregular secondary sprays along each bough.
                for q in range(7 if species=="spruce" else 5):
                    u=.28+q*.095
                    base=start.lerp(end,u)
                    side=Vector((-d.y,d.x,0))*rng.choice([-1,1])
                    tip=base+d*rng.uniform(.35,.68)*radius+side*rng.uniform(.12,.34)+Vector((0,0,rng.uniform(-.08,.22)))
                    branch([base,base.lerp(tip,.58),tip],base_r*.09)
                    # Needle bundles radiate in small fans from the twig, not a solid cone.
                    for nleaf in range(42 if species=="spruce" else 34):
                        u2=rng.uniform(.25,1.0)
                        c=base.lerp(tip,u2)
                        nd=(d*rng.uniform(-.5,.5)+side*rng.uniform(-1,1)+Vector((0,0,rng.uniform(-.8,.8)))).normalized()
                        ln=rng.uniform(.22,.40) if species=="spruce" else rng.uniform(.32,.54)
                        add_leaf(foliage_v,foliage_f,foliage_i,c,nd,ln,ln*.055,
                                 rng.choices([0,1,2],[.62,.25,.13])[0])
    else:
        # Distinct scaffold architecture, with uneven spacing and multiple branching orders.
        if species=="oak": levels=[.40,.53,.65,.76]; spread=2.85; upward=.38; primary_n=6
        elif species=="birch": levels=[.48,.61,.73,.84]; spread=1.65; upward=.85; primary_n=5
        elif species=="cherry": levels=[.48,.60,.71,.81]; spread=2.05; upward=.48; primary_n=6
        elif species=="acacia": levels=[.55,.65,.74,.81]; spread=2.75; upward=.12; primary_n=6
        elif species=="maple": levels=[.40,.53,.65,.77]; spread=2.65; upward=.48; primary_n=6
        elif species=="poplar": levels=[.34,.49,.63,.77,.88]; spread=1.18; upward=1.25; primary_n=5
        else: levels=[.43,.57,.70,.80]; spread=2.0; upward=.32; primary_n=7
        for level,zfrac in enumerate(levels):
            z=height*zfrac*rng.uniform(.97,1.025)
            n=primary_n+rng.choice([-1,0,0,1])
            for k in range(n):
                ang=2*math.pi*k/n+level*2.399+rng.uniform(-.34,.34)
                d=Vector((math.cos(ang),math.sin(ang),0))
                start=trunk_center(z)
                reach=spread*rng.uniform(.72,1.18)
                end=start+d*reach+Vector((0,0,reach*upward*rng.uniform(.72,1.22)))
                mid=start.lerp(end,.56)+Vector((0,0,.18))
                branch([start,mid,end],base_r*rng.uniform(.24,.38))
                # Secondary limbs split from several points along the scaffold.
                for q in range(3,8):
                    u=q/10
                    joint=start.lerp(end,u)
                    sign=rng.choice([-1,1])
                    lateral=Vector((-d.y,d.x,0))*sign
                    subreach=reach*rng.uniform(.30,.53)
                    if species=="poplar": subreach*=.72
                    if species=="acacia": subreach*=1.08
                    tip=joint+d*subreach*.56+lateral*subreach*.58+Vector((0,0,subreach*rng.uniform(.22,.62)))
                    branch([joint,joint.lerp(tip,.48)+Vector((0,0,.08)),tip],base_r*.105)
                    # Tertiary twigs form a broken, non-uniform outline.
                    for w in range(2,5):
                        u2=w/6
                        twig_base=joint.lerp(tip,u2)
                        side=Vector((-d.y,d.x,0))*rng.choice([-1,1])
                        twig_len=rng.uniform(.32,.68)
                        if species=="willow": twig_len*=.78
                        twig_tip=twig_base+d*twig_len*.50+side*twig_len*.28+Vector((0,0,twig_len*rng.uniform(.12,.62)))
                        if species=="willow":
                            drop=rng.uniform(.65,1.55)
                            twig_tip.z-=drop
                        elif species=="birch":
                            twig_tip.z-=rng.uniform(.08,.38)
                        branch([twig_base,twig_base.lerp(twig_tip,.55),twig_tip],base_r*.035)
                        leaf_at(twig_tip,d+Vector((0,0,.2)),rng.randint(7,11))
                # Species-specific terminal growth.
                if species=="willow":
                    for w in range(3):
                        p=end.lerp(start,.12*w)+d*.10
                        tip=p+d*rng.uniform(.10,.30)+Vector((0,0,-rng.uniform(1.0,2.25)))
                        branch([p,p.lerp(tip,.45),tip],base_r*.045)
                        leaf_at(tip,Vector((0,0,-1)),16)
        # Fill the crown with leaf-bearing twig ends, never with opaque ellipsoid blobs.
        # Extra fine shoots are scattered through the crown volume to prevent a skeletal look.
        # Crown envelopes are species-specific: broad oak/maple domes, airy birch,
        # upright poplar, umbrella acacia, and cascading willow.
        for _ in range(4550 if species in ("oak","maple","cherry","birch","acacia","willow") else 3500):
            t=rng.random()
            if species=="acacia":
                z=height*(.76+.15*rng.random()); rx,ry=2.95,2.55
                radial=math.sqrt(rng.random())
            elif species=="poplar":
                z=height*(.38+.58*t); rx,ry=.92,.82
                radial=math.sqrt(rng.random())*(.78+.22*math.sin(math.pi*t))
            elif species=="birch":
                z=height*(.48+.48*t); rx,ry=1.42,1.28
                radial=math.sqrt(rng.random())*(.55+.45*math.sin(math.pi*t))
            elif species=="willow":
                z=height*(.48+.42*t); rx,ry=2.35,2.05
                radial=math.sqrt(rng.random())*(.82+.18*math.sin(math.pi*t))
                z-=.45*radial
            elif species=="oak":
                z=height*(.48+.38*t); rx,ry=3.0,2.7
                radial=math.sqrt(rng.random())*(.72+.28*math.sin(math.pi*t))
            elif species=="maple":
                z=height*(.46+.43*t); rx,ry=2.75,2.5
                radial=math.sqrt(rng.random())*(.72+.28*math.sin(math.pi*t))
            elif species=="cherry":
                z=height*(.48+.43*t); rx,ry=2.35,2.15
                radial=math.sqrt(rng.random())*(.78+.22*math.sin(math.pi*t))
            else:
                z=height*(.45+.43*t); rx,ry=2.15,1.95
                radial=math.sqrt(rng.random())
            ang=rng.uniform(0,2*math.pi)
            p=trunk_center(z)+Vector((math.cos(ang)*rx*radial,math.sin(ang)*ry*radial,0))
            axis=Vector((math.cos(ang)*rng.uniform(.35,1),math.sin(ang)*rng.uniform(.35,1),rng.uniform(-.45,1.0)))
            if species=="willow": axis.z-=rng.uniform(.35,1.0)
            leaf_at(p,axis,rng.randint(7,12) if species not in ("cherry","acacia") else rng.randint(8,12))
    bark=mesh_object("TREE_"+species.upper()+"_TrunkBranches",trunk_v,trunk_f,[BARK[species]],trunk_i)
    foliage=mesh_object("TREE_"+species.upper()+"_Canopy",foliage_v,foliage_f,LEAF[species],foliage_i)
    root=bpy.data.objects.new("TREE_"+species.upper()+"_ROOT",None)
    bpy.context.collection.objects.link(root)
    bark.parent=root; foliage.parent=root
    root.location=origin
    root["species"]=species
    root["height_m"]=height
    root["asset_role"]="game_ready_tree"
    root["seed"]=seed
    return root


def setup_scene():
    bpy.ops.object.select_all(action="SELECT"); bpy.ops.object.delete(use_global=False)
    scene=bpy.context.scene
    scene.render.engine="BLENDER_EEVEE_NEXT" if bpy.app.version >= (4,2,0) else "BLENDER_EEVEE"
    scene.render.resolution_x=1800; scene.render.resolution_y=1120; scene.render.resolution_percentage=100
    scene.render.image_settings.file_format="PNG"; scene.render.image_settings.color_mode="RGB"
    scene.render.film_transparent=False
    scene.world.use_nodes=True
    world_bg=scene.world.node_tree.nodes.get("Background")
    world_bg.inputs["Color"].default_value=(.13,.16,.18,1)
    world_bg.inputs["Strength"].default_value=.24
    scene.view_settings.view_transform="AgX"
    scene.view_settings.look="AgX - Medium High Contrast"
    ld=bpy.data.lights.new("Warm_Botanical_Key","AREA"); lo=bpy.data.objects.new("Warm_Botanical_Key",ld); scene.collection.objects.link(lo)
    lo.location=(7,-11,17); ld.energy=3600; ld.color=(1.0,.88,.74); ld.shape="DISK"; ld.size=9
    fd=bpy.data.lights.new("Cool_Canopy_Fill","AREA"); fo=bpy.data.objects.new("Cool_Canopy_Fill",fd); scene.collection.objects.link(fo)
    fo.location=(-9,-2,11); fd.energy=1750; fd.color=(.76,.86,1.0); fd.size=11
    rd=bpy.data.lights.new("Leaf_Rim_Light","AREA"); ro=bpy.data.objects.new("Leaf_Rim_Light",rd); scene.collection.objects.link(ro)
    ro.location=(1,8,14); rd.energy=2400; rd.color=(1.0,.94,.82); rd.size=8
    from mathutils import Vector
    camd=bpy.data.cameras.new("TreeLibrary_Camera"); cam=bpy.data.objects.new("TreeLibrary_Camera",camd); scene.collection.objects.link(cam)
    cam.location=(1,-30,30); target=Vector((0,0,4.5)); cam.rotation_euler=(target-Vector(cam.location)).to_track_quat("-Z","Y").to_euler()
    camd.type="ORTHO"; camd.ortho_scale=38.5; scene.camera=cam
    return scene

def main():
    scene=setup_scene()
    species=["oak","birch","spruce","pine","cherry","acacia","maple","poplar","willow","palm"]
    positions=[]
    for i,s in enumerate(species):
        x=(i%5-2)*4.7; y=(i//5-.5)*13.2
        root=make_tree(s,(x,y,0),SEED+i*101)
        positions.append(root)
        bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=1.45, depth=.16, location=(x,y,-.14))
        plinth=bpy.context.object; plinth.name="DISPLAY_BASE_"+s.upper()
        plinth.data.materials.append(GROUND)
        bevel=plinth.modifiers.new("Soft plinth edge","BEVEL"); bevel.width=.08; bevel.segments=3
        plinth.modifiers.new("Weighted corner normals","WEIGHTED_NORMAL")
    # Render a real inspection image for the quality loop.
    scene.render.filepath=os.path.join(OUT,"regnaris_ten_realistic_tree_species.png")
    bpy.ops.render.render(write_still=True)
    # Native editable scene.
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT,"REGNARIS_Realistic_Tree_Library.blend"))
    # Export all actual mesh objects, preserving material assignments.
    for obj in bpy.context.selected_objects: obj.select_set(False)
    for obj in bpy.context.scene.objects:
        if obj.type in {"MESH","EMPTY"}: obj.select_set(True)
    bpy.ops.export_scene.gltf(filepath=os.path.join(OUT,"REGNARIS_Realistic_Tree_Library.glb"),
                              export_format="GLB",use_selection=True,export_apply=True)
    # Re-import GLB in a clean scene and assert all ten roots and non-trivial geometry.
    glb=os.path.join(OUT,"REGNARIS_Realistic_Tree_Library.glb")
    bpy.ops.object.select_all(action="SELECT"); bpy.ops.object.delete(use_global=False)
    bpy.ops.import_scene.gltf(filepath=glb)
    roots=[o for o in bpy.context.scene.objects if o.type=="EMPTY" and o.name.startswith("TREE_") and o.name.endswith("_ROOT")]
    assert len(roots)==10, "GLB round-trip lost one or more tree roots"
    for s in species:
        assert any(s.upper() in o.name for o in roots), "Missing species root: "+s
    meshes=[o for o in bpy.context.scene.objects if o.type=="MESH"]
    assert len(meshes)>=20, "Tree library has too few mesh parts"
    assert sum(len(o.data.vertices) for o in meshes)>12000, "Tree geometry is unexpectedly simple"
    for obj in meshes:
        assert len(obj.data.polygons)>0, "Empty mesh after GLB round-trip: "+obj.name
    assert os.path.getsize(glb)>100000, "GLB unexpectedly small"
    print("REGNARIS_TREE_LIBRARY=PASS")
    print("REGNARIS_TREE_SPECIES="+",".join(species))
    print("REGNARIS_TREE_MESH_OBJECTS="+str(len(meshes)))
    print("REGNARIS_TREE_VERTICES="+str(sum(len(o.data.vertices) for o in meshes)))
    print("REGNARIS_TREE_GLB="+glb)

if __name__=="__main__":
    main()

# Rebuild trigger: corrected shell continuation in Blender workflow.

# Trigger rebuild after fixing Blender command invocation.
