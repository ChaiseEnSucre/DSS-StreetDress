# Blender: remove my remaining added windows (glass, frame, sill, balcony and its content) and the fire escapes.
import bpy, mathutils
placed = bpy.data.collections["dressing"]
def wb(o):
    pts = [o.matrix_world @ mathutils.Vector(c) for c in o.bound_box]
    return mathutils.Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts))), mathutils.Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
mats = lambda o: " ".join(s.material.name.lower() for s in o.material_slots if s.material)
objs = [(o, o.as_pointer(), wb(o), mats(o)) for o in placed.all_objects if o.type == 'MESH']
regions = []
for o, ptr, b, m in objs:
    if "win_atlas" in m:
        lo, hi = b[0].copy(), b[1].copy(); lo -= mathutils.Vector((0.75, 1.05, 0.5)); hi += mathutils.Vector((0.75, 1.05, 0.25)); regions.append((lo, hi))
gone = set(); n_fire = n_win = 0
for o, ptr, b, m in objs:
    if ptr in gone: continue
    c = (b[0] + b[1]) / 2; size = b[1] - b[0]
    kill = False
    if "fire_escape" in m or "fire escape" in m or "escape" in m: kill = True; n_fire += 1
    elif max(size) < 3.0 and any(all(r[0][k] <= c[k] <= r[1][k] for k in range(3)) for r in regions) and \
         any(k in m for k in ("win_", "rail", "balcony", "cloth", "aircon", "pipe_pvc", "sill")): kill = True; n_win += 1
    if kill: gone.add(ptr); bpy.data.objects.remove(o)
print("REMOVED fire", n_fire, "window parts", n_win, "windows", len(regions))
bpy.ops.wm.save_mainfile()
