# Blender: purge every leftover of my added windows/balconies; keep only rooftop rails, tanks and antennas.
import bpy, mathutils
placed = bpy.data.collections["dressing"]
def close(d, t, e=0.008): return all(abs(a - b) < e for a, b in zip(sorted(d), sorted(t)))
gone = 0; kept_roof = 0
for o in list(placed.all_objects):
    if o.type != 'MESH': continue
    m = " ".join(s.material.name.split(".")[0] for s in o.material_slots if s.material)
    d = list(o.dimensions); c = o.matrix_world.translation
    if any(k in m for k in ("balcony_slab", "cloth", "win_frame", "win_sill", "win_atlas", "glass_")):
        bpy.data.objects.remove(o); gone += 1; continue
    if "rail" in m:
        roof_edge = abs(c.y + 0.18) < 0.05 or abs(c.y - 4.78) < 0.05
        roofish = (close(d, (0.015, 0.015, 0.58)) and roof_edge) or (roof_edge and sorted(d)[0] < 0.05 and sorted(d)[1] < 0.05 and max(d) > 1.5) \
                  or close(d, (1.2, 1.2, 0.6)) or close(d, (0.04, 0.04, 3.2)) or (abs(d[1] - 0.03) < 0.005 and abs(d[2] - 0.03) < 0.005 and d[0] < 0.95 and c.z > 8)
        if roofish: kept_roof += 1
        else: bpy.data.objects.remove(o); gone += 1
print("PURGE removed", gone, "roof parts kept", kept_roof)
bpy.ops.wm.save_mainfile()
