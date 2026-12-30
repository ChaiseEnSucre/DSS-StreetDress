import bpy, os, glob, sys
root = sys.argv[sys.argv.index("--")+1]
for f in sorted(glob.glob(os.path.join(root, "*", "*.fbx"))):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=f)
    objs=[o for o in bpy.context.scene.objects if o.type=='MESH']
    import mathutils
    mn=[1e9]*3; mx=[-1e9]*3; tris=0; mats=set()
    for o in objs:
        for v in o.bound_box:
            w=o.matrix_world@mathutils.Vector(v)
            for k in range(3): mn[k]=min(mn[k],w[k]); mx[k]=max(mx[k],w[k])
        tris+=sum(len(p.vertices)-2 for p in o.data.polygons)
        for m in o.data.materials:
            if m: mats.add(m.name)
    print(f"ASSET {os.path.basename(f)[:-8]:28} objs={len(objs):2} size=({mx[0]-mn[0]:.2f},{mx[1]-mn[1]:.2f},{mx[2]-mn[2]:.2f}) minZ={mn[2]:.2f} tris={tris} mats={sorted(mats)[:4]}")
