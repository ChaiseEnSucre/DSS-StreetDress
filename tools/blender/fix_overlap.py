# Blender: remove my added windows (frame, glass, sill, balcony and what sits on it) when they cover a game window
# or another of my windows/balconies.
import bpy, mathutils
placed = bpy.data.collections["dressing"]; dressed = set(placed.all_objects)
def wb(o):
    pts = [o.matrix_world @ mathutils.Vector(c) for c in o.bound_box]
    return mathutils.Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts))), mathutils.Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
def inter(a, b, pad=0.0):
    return all(a[0][k] - pad < b[1][k] and b[0][k] - pad < a[1][k] for k in range(3))
# game window quads
game = []
for o in bpy.data.objects:
    if o.type != 'MESH' or o in dressed: continue
    names = [s.material.name if s.material else "" for s in o.material_slots]
    if not any("Windows" in n for n in names): continue
    me = o.data; mw = o.matrix_world
    for p in me.polygons:
        if "Windows" not in names[p.material_index]: continue
        vs = [mw @ me.vertices[i].co for i in p.vertices]
        game.append((mathutils.Vector((min(v.x for v in vs), min(v.y for v in vs), min(v.z for v in vs))), mathutils.Vector((max(v.x for v in vs), max(v.y for v in vs), max(v.z for v in vs)))))
print("GAME window quads", len(game))
glass = [o for o in placed.all_objects if o.type == 'MESH' and o.material_slots and o.material_slots[0].material and o.material_slots[0].material.name.startswith("win_atlas")]
# region of each added window: glass box grown to include frame + sill, and the balcony below if any
regions = []
for g in glass:
    lo, hi = wb(g); n = g.matrix_world.to_3x3() @ mathutils.Vector((0, -1, 0)); n.normalize()
    lo = lo - mathutils.Vector((0.12, 0.12, 0.12)); hi = hi + mathutils.Vector((0.12, 0.12, 0.12))
    # balcony: slab below the window, up to 1 m out
    out_lo, out_hi = lo.copy(), hi.copy()
    for k in (0, 1):
        if n[k] > 0.5: out_hi[k] += 1.0
        if n[k] < -0.5: out_lo[k] -= 1.0
    out_lo.x -= 0.65; out_hi.x += 0.65; out_lo.z -= 0.35
    regions.append((g, (lo, hi), (out_lo, out_hi)))
kill = set()
for i, (g, win, full) in enumerate(regions):
    wall = (win[0] - mathutils.Vector((0.05, 0.05, 0.05)), win[1] + mathutils.Vector((0.05, 0.05, 0.05)))
    if any(inter(full, q, 0.02) for q in game): kill.add(i); continue
    for j in range(i):
        if j not in kill and inter(full, regions[j][2]): kill.add(i); break
removed = 0; gone = set()
objs = [(o, o.as_pointer(), wb(o)) for o in placed.all_objects if o.type == 'MESH']
for i in kill:
    g, win, full = regions[i]
    for o, ptr, b in objs:
        if ptr in gone: continue
        c = (b[0] + b[1]) / 2; size = (b[1] - b[0])
        if all(full[0][k] <= c[k] <= full[1][k] for k in range(3)) and max(size) < 3.0:
            gone.add(ptr); bpy.data.objects.remove(o); removed += 1
print("OVERLAP windows removed", len(kill), "of", len(regions), "objects", removed)
bpy.ops.wm.save_mainfile()
