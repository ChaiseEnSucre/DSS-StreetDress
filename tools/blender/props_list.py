import bpy
col = bpy.data.collections["dressing"]
for o in col.all_objects:
    if o.type != 'MESH': continue
    mn = " ".join(s.material.name for s in o.material_slots if s.material)
    for k in ("utility_box", "trashbag", "planter_box", "metal_trash_can", "propane", "chinese_stool", "plastic_crate"):
        if k in mn:
            c = o.matrix_world.translation; print("PROP %s %.2f %.2f %.2f" % (k, c.x, c.y, c.z)); break
