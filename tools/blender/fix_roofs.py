# Blender: remove the rooftop rails/tanks/antennas placed at fixed heights, rebuild them on the real roof edges.
import bpy, mathutils, random
random.seed(41)
sc = bpy.context.scene; dg = bpy.context.evaluated_depsgraph_get()
placed = bpy.data.collections["dressing"]
def m(name): return bpy.data.materials.get(name)
m_rail, m_pvc = m("rail"), m("pipe_pvc")
def mats(o): return [s.material.name.split(".")[0] for s in o.material_slots if s.material]
def close(d, t): return all(abs(a - b) < 0.006 for a, b in zip(sorted(d), sorted(t)))
gone = 0
for o in list(placed.all_objects):
    if o.type != 'MESH': continue
    d = list(o.dimensions); z0 = min((o.matrix_world @ mathutils.Vector(c)).z for c in o.bound_box); mm = mats(o)
    roof = False
    if "rail" in mm and z0 > 8.0:
        if close(d, (0.015, 0.015, 0.55)) or close(d, (0.04, 0.04, 3.2)) or close(d, (1.2, 1.2, 0.6)): roof = True
        elif d[2] < 0.05 and d[1] < 0.05 and (d[0] >= 3.9 or d[0] in ()): roof = True   # long top bar
        elif abs(d[1] - 0.03) < 0.004 and abs(d[2] - 0.03) < 0.004 and d[0] < 0.95: roof = True  # antenna crossbar
    if "pipe_pvc" in mm and z0 > 8.0 and close(d, (1.4, 1.4, 1.4)): roof = True
    if roof: bpy.data.objects.remove(o); gone += 1
bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get()
dressed = set(o.name for o in placed.all_objects)
def down(x, y):
    ok, loc, n, idx, ob, mw = sc.ray_cast(dg, mathutils.Vector((x, y, 45)), mathutils.Vector((0, 0, -1)), distance=50)
    if not ok or ob.name in dressed or n.z < 0.9 or loc.z < 6: return None
    return loc.z
def add_box(c, s, mat):
    bpy.ops.mesh.primitive_cube_add(size=1, location=c); o = bpy.context.object; o.scale = s
    for cc in o.users_collection: cc.objects.unlink(o)
    placed.objects.link(o); o.data.materials.append(mat); return o
made = 0
for side, ye, yin in (("N", -0.18, -2.6), ("S", 4.78, 7.2)):
    xs = [x * 0.25 for x in range(-128, 113)]
    hs = [down(x, ye) for x in xs]
    segs = []; cur = None
    for x, h in zip(xs, hs):
        if h is not None and cur and abs(h - cur[2]) < 0.04 and abs(x - cur[1] - 0.25) < 0.01: cur[1] = x
        else:
            if cur: segs.append(cur)
            cur = [x, x, h] if h is not None else None
    if cur: segs.append(cur)
    for x0, x1, z in segs:
        if x1 - x0 < 2.0: continue
        a, b = x0 + 0.15, x1 - 0.15
        if random.random() < 0.75:
            add_box(((a + b) / 2, ye, z + 0.57), (b - a, 0.04, 0.04), m_rail)
            n = int((b - a) / 0.12)
            for k in range(n + 1): add_box((a + k * (b - a) / n, ye, z + 0.29), (0.015, 0.015, 0.58), m_rail)
            made += 1
        if b - a > 4 and random.random() < 0.6:
            tx = random.uniform(a + 1.2, b - 1.2); tz = down(tx, yin)
            if tz is not None and abs(tz - z) < 0.3:
                add_box((tx, yin, tz + 0.3), (1.2, 1.2, 0.6), m_rail)
                bpy.ops.mesh.primitive_cylinder_add(radius=0.7, depth=1.4, location=(tx, yin, tz + 1.3), vertices=20); o = bpy.context.object
                for cc in o.users_collection: cc.objects.unlink(o)
                placed.objects.link(o); o.data.materials.append(m_pvc)
        if b - a > 3 and random.random() < 0.5:
            ax = random.uniform(a + 0.5, b - 0.5); az = down(ax, yin)
            if az is not None and abs(az - z) < 0.3:
                add_box((ax, yin, az + 1.6), (0.04, 0.04, 3.2), m_rail)
                for k in range(4): add_box((ax, yin, az + 2.0 + k * 0.35), (0.9 - k * 0.15, 0.03, 0.03), m_rail)
print("ROOFS removed", gone, "rails", made)
bpy.ops.wm.save_mainfile()
