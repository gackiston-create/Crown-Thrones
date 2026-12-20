#!/usr/bin/env python3
"""Build a ten-species, game-ready procedural tree library in Blender.

Outputs a native .blend scene, a GLB library, and a rendered contact sheet.
All geometry is real mesh geometry; no billboard or image planes are used.
"""
import bpy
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
        p.inputs["Subsurface Weight"].default_value = subsurface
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
    "oak": [material("Oak foliage | deep forest",(.075,.22,.075)), material("Oak foliage | sunlit",(.19,.34,.09)), material("Oak foliage | shadow",(.035,.12,.045))],
    "birch": [material("Birch foliage | spring green",(.27,.43,.13)), material("Birch foliage | light",(.48,.59,.22)), material("Birch foliage | shadow",(.12,.25,.07))],
    "spruce": [material("Spruce needles | blue green",(.035,.16,.13)), material("Spruce needles | light",(.08,.25,.19)), material("Spruce needles | deep",(.018,.085,.075))],
    "pine": [material("Pine needles | olive",(.10,.22,.09)), material("Pine needles | sun",(.22,.34,.12)), material("Pine needles | shade",(.045,.12,.06))],
    "cherry": [material("Cherry blossom | blush",(.88,.49,.53),.72,.08), material("Cherry blossom | pale petals",(1.0,.73,.72),.7,.1), material("Cherry leaves | muted green",(.18,.31,.12))],
    "acacia": [material("Acacia canopy | sage",(.34,.42,.18)), material("Acacia canopy | sunlit",(.53,.57,.26)), material("Acacia canopy | shadow",(.20,.29,.12))],
    "maple": [material("Maple foliage | emerald",(.10,.29,.075)), material("Maple foliage | light",(.27,.43,.10)), material("Maple foliage | shadow",(.045,.16,.045))],
    "poplar": [material("Poplar foliage | green",(.13,.30,.10)), material("Poplar foliage | light",(.29,.43,.14)), material("Poplar foliage | shadow",(.06,.18,.07))],
    "willow": [material("Willow foliage | soft sage",(.29,.42,.17)), material("Willow foliage | pale",(.46,.57,.27)), material("Willow foliage | shadow",(.14,.26,.10))],
    "palm": [material("Palm fronds | deep green",(.055,.24,.13)), material("Palm fronds | sunlit",(.18,.40,.19)), material("Palm fronds | shadow",(.025,.12,.08))],
}
GROUND = material("Display plinth | warm natural soil",(.20,.18,.13))

def mesh_object(name, verts, faces, mats, indices=None):
    me=bpy.data.meshes.new(name+"_Mesh")
    me.from_pydata(verts,[],faces)
    me.materials.clear()
    for m in mats: me.materials.append(m)
    me.update()
    ob=bpy.data.objects.new(name,me)
    bpy.context.collection.objects.link(ob)
    if indices:
        for poly,idx in zip(me.polygons,indices): poly.material_index=idx
    for p in me.polygons: p.use_smooth=("Trunk" in name or "Branches" in name or "Canopy" in name)
    return ob

def add_tube(verts,faces,indices,points,radii,sides=7,mat_index=0):
    pts=[Vector(p) for p in points]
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
    faces.append(tuple(range(sides-1,-1,-1))); indices.append(mat_index)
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

def make_tree(species, origin, seed):
    rng=random.Random(seed)
    trunk_v=[]; trunk_f=[]; trunk_i=[]
    foliage_v=[]; foliage_f=[]; foliage_i=[]
    # Distinct species silhouettes, height/radius/crown profile.
    cfg={
      "oak":(8.3,.34,"round"),"birch":(9.2,.19,"airy"),"spruce":(10.2,.25,"conical"),
      "pine":(9.8,.28,"open_conical"),"cherry":(6.7,.23,"dome"),"acacia":(6.2,.24,"umbrella"),
      "maple":(8.0,.30,"broad_dome"),"poplar":(10.4,.22,"column"),"willow":(7.0,.25,"weeping"),
      "palm":(9.0,.24,"palm")
    }
    height,base_r,shape=cfg[species]
    # Slightly curved trunk with taper and buttress flare on mature broadleaf trees.
    lean=Vector((rng.uniform(-.16,.16),rng.uniform(-.16,.16),0))
    trunk_pts=[Vector((0,0,0)),Vector((0,0,height*.22))+lean*.15,
               Vector((0,0,height*.53))+lean*.55,Vector((0,0,height*.82))+lean]
    add_tube(trunk_v,trunk_f,trunk_i,[tuple(p) for p in trunk_pts],
             [base_r*1.35,base_r,base_r*.66,base_r*.42],10)
    # Bark fissures and subtle roots.
    if species not in ("palm",):
        for k in range(5 if species in ("oak","maple","willow") else 3):
            a=2*math.pi*k/5+rng.uniform(-.18,.18)
            direction=Vector((math.cos(a),math.sin(a),0))
            add_tube(trunk_v,trunk_f,trunk_i,
                     [tuple(direction*base_r*.55),tuple(direction*base_r*1.8+Vector((0,0,.03))),tuple(direction*base_r*2.7+Vector((0,0,.09)))],
                     [base_r*.20,base_r*.12,.008],5)
    # Species branch architecture and foliage placements.
    if shape=="palm":
        crown_z=height*.88
        for k in range(13):
            a=2*math.pi*k/13+rng.uniform(-.08,.08)
            direction=Vector((math.cos(a),math.sin(a),0))
            length=rng.uniform(2.6,3.4)
            points=[Vector((0,0,crown_z)),direction*.55+Vector((0,0,crown_z+.35)),
                    direction*length*.72+Vector((0,0,crown_z-.30)),
                    direction*length+Vector((0,0,crown_z-1.75))]
            add_tube(trunk_v,trunk_f,trunk_i,[tuple(p) for p in points],
                     [.075,.055,.025,.008],5)
            # Long pinnate frond leaflets along each arching rachis.
            for j in range(3,18):
                t=j/19
                center=points[1].lerp(points[-1],t)
                for side in (-1,1):
                    lateral=Vector((-direction.y,direction.x,0))*side
                    end=center+lateral*(.18+1.05*math.sin(math.pi*t))+Vector((0,0,-.18))
                    # Palm leaflets follow the frond rachis.
                    add_blade(foliage_v,foliage_f,foliage_i,center,end,
                              rng.uniform(.10,.18),rng.choices([0,1,2],[.55,.30,.15])[0])
    else:
        levels=7 if shape in ("conical","open_conical") else 5
        for level in range(levels):
            t=(level+.5)/levels
            z=height*(.35+.53*t)
            if shape in ("conical","open_conical"):
                spread=(1-t)*2.65+.18
                branches=5 if level<4 else 4
            elif shape=="column":
                spread=.78+.10*math.sin(t*math.pi); branches=4
            elif shape=="umbrella":
                spread=.45+1.65*t; branches=5
            elif shape=="weeping":
                spread=.62+1.10*t; branches=6
            elif shape=="airy":
                spread=.50+.88*t; branches=4
            else:
                spread=.55+1.00*math.sin(math.pi*(.18+t*.72)); branches=5
            for b in range(branches):
                a=2*math.pi*b/branches+level*2.399+rng.uniform(-.16,.16)
                d=Vector((math.cos(a),math.sin(a),0))
                start=Vector((0,0,z*.92))+lean*(z/height)
                end=start+d*spread+Vector((0,0,spread*(.30 if shape=="umbrella" else .18)))
                mid=start.lerp(end,.55)+Vector((0,0,.22))
                add_tube(trunk_v,trunk_f,trunk_i,[tuple(start),tuple(mid),tuple(end)],
                         [base_r*.32,base_r*.17,.018],5)
                # Secondary twigs break the bare radial-stick silhouette and carry foliage
                # at the outer canopy, while remaining connected to the primary limbs.
                if species not in ("spruce","pine"):
                    for twig in range(3):
                        tt=.48+twig*.17
                        base=start.lerp(end,tt)
                        sign=-1 if twig%2 else 1
                        lateral=Vector((-d.y,d.x,0))*sign
                        tip=base+d*(spread*.27)+lateral*(spread*.13)+Vector((0,0,.18+twig*.07))
                        add_tube(trunk_v,trunk_f,trunk_i,[tuple(base),tuple(base.lerp(tip,.55)),tuple(tip)],
                                 [base_r*.11,base_r*.065,.006],4)
                        leaf_cluster(foliage_v,foliage_f,foliage_i,tuple(tip),
                                     (.34,.34,.34),rng.randrange(3),kind="broad",count=12,rng=rng)
                if shape=="weeping":
                    drop=spread*.78
                    add_tube(trunk_v,trunk_f,trunk_i,[tuple(end),tuple(end+d*.12),tuple(end+d*.18+Vector((0,0,-drop)))],
                             [.035,.022,.006],5)
        # Crown forms: different distributions and cluster scales per species.
        if shape=="conical":
            # Dense irregular needle sprays attached to each tier of real branches.
            for j in range(9):
                t=j/9
                z=height*(.30+.61*t)
                radius=(1-t)*1.95+.10
                for k in range(5):
                    ang=2*math.pi*k/5+j*2.399+rng.uniform(-.12,.12)
                    c=(math.cos(ang)*radius*.34,math.sin(ang)*radius*.34,z+rng.uniform(-.12,.12))
                    leaf_cluster(foliage_v,foliage_f,foliage_i,c,(radius*.70,radius*.70,.60),rng.choices([0,1,2],[.55,.28,.17])[0],"needle",220,rng)
        elif shape=="open_conical":
            for j in range(8):
                t=j/8
                z=height*(.36+.50*t)
                radius=(1-t)*1.55+.18
                for k in range(4):
                    ang=2*math.pi*k/4+j*2.399+rng.uniform(-.12,.12)
                    c=(math.cos(ang)*radius*.38,math.sin(ang)*radius*.38,z+rng.uniform(-.10,.10))
                    leaf_cluster(foliage_v,foliage_f,foliage_i,c,(radius*.62,radius*.62,.38),rng.choices([0,1,2],[.55,.28,.17])[0],"needle",190,rng)
        else:
            if shape=="column": centers=[(0,0,height*.57),(.10,.05,height*.78),(-.08,-.04,height*.90)]; dims=[(.68,.66,1.35),(.72,.68,1.25),(.58,.55,1.0)]
            elif shape=="umbrella": centers=[(0,0,height*.82),(1.05,.20,height*.80),(-1.0,-.15,height*.80),(.05,1.0,height*.80),(-.05,-1.0,height*.80)]; dims=[(1.35,1.25,.48),(.95,.90,.42),(.95,.90,.42),(.92,.88,.40),(.92,.88,.40)]
            elif shape=="weeping": centers=[(0,0,height*.68),(.42,.10,height*.75),(-.40,-.12,height*.73)]; dims=[(1.10,1.05,1.2),(.85,.82,1.05),(.85,.82,1.05)]
            elif shape=="airy":
                centers=[(0,0,height*.64),(0.45,.1,height*.77),(-.5,-.1,height*.76)]; dims=[(.9,.9,1.5)]*3
            elif shape=="dome": centers=[(0,0,height*.70),(.55,.12,height*.77),(-.55,-.10,height*.76),(.05,.55,height*.73)]; dims=[(1.05,.98,.85),(.86,.82,.78),(.86,.82,.78),(.78,.76,.72)]
            else: centers=[(0,0,height*.69),(.62,.10,height*.75),(-.58,-.12,height*.75),(.05,.62,height*.72),(-.08,-.60,height*.72)]; dims=[(1.0,.94,.88),(.78,.74,.72),(.78,.74,.72),(.72,.68,.68),(.72,.68,.68)]
            for c,dim in zip(centers,dims):
                crown_mass(foliage_v,foliage_f,foliage_i,c,dim,rng.randrange(3),rng,12,7)
                count=620 if species in ("oak","maple","birch","cherry","willow") else 460
                for _ in range(count):
                    # Sample leaf locations in a volume, biasing toward the canopy surface.
                    u=rng.uniform(-.82,.82); a=rng.uniform(0,2*math.pi); radial=math.sqrt(max(0,1-u*u))*rng.uniform(.78,1.04)
                    p=(c[0]+dim[0]*radial*math.cos(a),c[1]+dim[1]*radial*math.sin(a),c[2]+dim[2]*u)
                    if species=="cherry" and rng.random()<.78: mi=rng.randrange(2)
                    elif species=="cherry": mi=2
                    else: mi=rng.choices([0,1,2],[.52,.31,.17])[0]
                    leaf_cluster(foliage_v,foliage_f,foliage_i,p,(.16,.16,.16),mi,"broad",2,rng)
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
    scene.world.color=(.055,.065,.075)
    scene.view_settings.view_transform="AgX"
    # soft studio lighting, broad key and cool fill
    ld=bpy.data.lights.new("Softbox_Key","AREA"); lo=bpy.data.objects.new("Softbox_Key",ld); scene.collection.objects.link(lo)
    lo.location=(8,-12,18); ld.energy=4200; ld.shape="DISK"; ld.size=10
    fd=bpy.data.lights.new("Softbox_Fill","AREA"); fo=bpy.data.objects.new("Softbox_Fill",fd); scene.collection.objects.link(fo)
    fo.location=(-10,-3,10); fd.energy=1900; fd.size=12
    from mathutils import Vector
    camd=bpy.data.cameras.new("TreeLibrary_Camera"); cam=bpy.data.objects.new("TreeLibrary_Camera",camd); scene.collection.objects.link(cam)
    cam.location=(15,-24,18); target=Vector((0,0,4.0)); cam.rotation_euler=(target-Vector(cam.location)).to_track_quat("-Z","Y").to_euler()
    camd.type="ORTHO"; camd.ortho_scale=25.5; scene.camera=cam
    return scene

def main():
    scene=setup_scene()
    species=["oak","birch","spruce","pine","cherry","acacia","maple","poplar","willow","palm"]
    positions=[]
    for i,s in enumerate(species):
        x=(i%5-2)*4.7; y=(i//5-.5)*6.8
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
