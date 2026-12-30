import bpy, collections
col = bpy.data.collections.get("dressing")
print("DRESS objects", len(col.all_objects) if col else None)
c = collections.Counter(); tris = collections.Counter()
for o in col.all_objects:
    key = o.data.name.split(".")[0] if o.data else o.type
    if o.type == 'CURVE': key = "cable"
    c[key] += 1
    if o.type == 'MESH': tris[key] += sum(len(p.vertices) - 2 for p in o.data.polygons)
for k, v in c.most_common(): print(f"DRESS {k:34} n={v:3} tris={tris[k]}")
print("DRESS total tris", sum(tris.values()))
others = [o.name for o in bpy.context.scene.objects if o.users_collection and o.users_collection[0].name not in ("dressing",) and o.name.startswith(("lib_",))]
