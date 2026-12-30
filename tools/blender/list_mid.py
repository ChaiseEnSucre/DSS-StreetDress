import bpy, collections
c = collections.Counter()
for o in bpy.data.collections["dressing"].all_objects:
    if o.type != 'MESH': continue
    z = o.matrix_world.translation.z
    if 2.5 < z < 8.5:
        m = ",".join(sorted(set(s.material.name.split(".")[0] for s in o.material_slots if s.material)))[:60]
        c[m] += 1
for k, v in c.most_common(30): print("MID", v, k)
