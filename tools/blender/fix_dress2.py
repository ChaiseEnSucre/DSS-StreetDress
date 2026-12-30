# Blender: strict check of every ground prop. It must stand on the real street ground over its whole
# footprint, touch nothing of the game street and nothing else that was added. Otherwise it is removed.
import bpy, mathutils
from mathutils.bvhtree import BVHTree
sc = bpy.context.scene; dg = bpy.context.evaluated_depsgraph_get()
col = bpy.data.collections["dressing"]; dress = set(col.all_objects)
verts, polys = [], []
for o in sc.objects:
    if o.type != 'MESH' or o in dress or o.hide_render or not o.visible_get(): continue
    if any(c.name.startswith("lib_") for c in o.users_collection): continue
    me = o.evaluated_get(dg).to_mesh(); mw = o.matrix_world; b = len(verts)
    verts += [mw @ v.co for v in me.vertices]; polys += [[b + i for i in p.vertices] for p in me.polygons]
    o.evaluated_get(dg).to_mesh_clear()
street = BVHTree.FromPolygons(verts, polys)
GROUND = ("utility_box", "trashbag", "planter_box", "metal_trash_can", "propane", "chinese_stool", "plastic_crate")
def kind_of(o):
    mn = " ".join(s.material.name for s in o.material_slots if s.material)
    return next((k for k in GROUND if k in mn), None)
def world_pts(o): return [o.matrix_world @ v.co for v in o.data.vertices]
def bvh_of(o, shrink=0.97):
    pts = world_pts(o); c = sum(pts, mathutils.Vector()) / len(pts)
    pts = [c + (p - c) * shrink + mathutils.Vector((0, 0, 0.01)) for p in pts]
    return BVHTree.FromPolygons(pts, [list(p.vertices) for p in o.data.polygons])
def ground_z(x, y):
    hit = street.ray_cast(mathutils.Vector((x, y, 3.0)), mathutils.Vector((0, 0, -1)), 4.0)
    return hit[0].z if hit[0] is not None else None

props = [o for o in col.all_objects if o.type == 'MESH' and kind_of(o)]
import math
def footprint(o):
    pts = world_pts(o)
    return min(p.x for p in pts), max(p.x for p in pts), min(p.y for p in pts), max(p.y for p in pts), min(p.z for p in pts), max(p.z for p in pts)
# crates stacked on another crate ride along with the one below
below = {}
for o in props:
    if kind_of(o) != "plastic_crate": continue
    x0, x1, y0, y1, lo, hi = footprint(o)
    g = ground_z((x0 + x1) / 2, (y0 + y1) / 2)
    if g is not None and lo - g > 0.12:
        cands = [q for q in props if q is not o and kind_of(q) == "plastic_crate" and footprint(q)[5] <= lo + 0.03
                 and (q.location.xy - o.location.xy).length < 0.35]
        base = max(cands, key=lambda q: footprint(q)[5], default=None)
        if base is not None and (base.location.xy - o.location.xy).length < 0.35: below[o] = base
ground_props = [o for o in props if o not in below]
ground_props.sort(key=lambda o: -(o.dimensions.x * o.dimensions.y * o.dimensions.z))
accepted = []; removed = []; moved = 0; gone = set()
def near_wall(o):
    x0, x1, y0, y1, lo, hi = footprint(o); cy = (y0 + y1) / 2
    band = 1.3 if kind_of(o) == "chinese_stool" else 0.95
    return (0.0 <= y0 and cy <= band) or (4.6 >= y1 and cy >= 4.6 - band)
def try_here(o):
    if not near_wall(o): return False
    x0, x1, y0, y1, lo, hi = footprint(o)
    zs = [ground_z(x0 + (x1 - x0) * i / 3, y0 + (y1 - y0) * j / 3) for i in range(4) for j in range(4)]
    if any(z is None for z in zs) or max(zs) - min(zs) > 0.025 or max(zs) > 0.3: return False
    o.location.z += max(zs) - lo; bpy.context.view_layer.update()
    b = bvh_of(o)
    if street.overlap(b) or any(b.overlap(a[1]) for a in accepted): return False
    if kind_of(o) == "utility_box":   # must lean on a plain wall
        cy = (y0 + y1) / 2; side = -1 if cy < 2.3 else 1
        edge = y0 if side < 0 else y1
        hit = sc.ray_cast(dg, mathutils.Vector(((x0 + x1) / 2, edge - side * 0.05, 0.8)), mathutils.Vector((0, side, 0)), distance=0.2)
        if not hit[0]: return False
        try: nm = (hit[4].data.materials[hit[4].data.polygons[hit[3]].material_index].name + " " + hit[4].name).lower()
        except Exception: nm = hit[4].name.lower()
        if any(k in nm for k in ("glass", "door", "shopfront", "window", "shutter", "vending", "bike", "frame")) or hit[4] in dress: return False
    accepted.append((o, b)); return True
offsets = [(0, 0)] + [(r * math.cos(a), r * math.sin(a)) for r in (0.15, 0.3, 0.45, 0.6, 0.8, 1.0, 1.25, 1.5, 1.8) for a in [k * math.pi / 8 for k in range(16)]]
start = {o: o.location.copy() for o in props}
for o in ground_props:
    ok = False
    for dx, dy in offsets:
        o.location = start[o] + mathutils.Vector((dx, dy, 0)); bpy.context.view_layer.update()
        if try_here(o): ok = True; moved += (dx, dy) != (0, 0); break
    if not ok:
        removed.append((o.name, kind_of(o), "no free spot")); gone.add(id(o)); bpy.data.objects.remove(o)
# stacked crates: same move as their base, sitting right on it
for o in sorted(below, key=lambda q: footprint(q)[4]):
    base = below[o]
    if id(base) in gone:
        removed.append(("crate", "plastic_crate", "base removed")); gone.add(id(o)); bpy.data.objects.remove(o); continue
    o.location.x += base.location.x - start[base].x; o.location.y += base.location.y - start[base].y
    bpy.context.view_layer.update()
    bx = footprint(base); ox = footprint(o)
    o.location.z += bx[5] - ox[4] + 0.002; bpy.context.view_layer.update()
    if street.overlap(bvh_of(o)):
        removed.append(("crate", "plastic_crate", "stack hits the street")); gone.add(id(o)); bpy.data.objects.remove(o)
print("FIX2 moved", moved, "stacked", len(below))
print("FIX2 checked", len(props), "removed", len(removed))
for r in removed: print("FIX2 -", r[1], ":", r[2])
bpy.ops.wm.save_mainfile(); print("FIX2 saved")
