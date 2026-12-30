# Blender: check every placed prop of the "dressing" collection against the game street and fix or remove it.
import bpy, bmesh, mathutils
from mathutils.bvhtree import BVHTree
sc = bpy.context.scene; dg = bpy.context.evaluated_depsgraph_get()
col = bpy.data.collections["dressing"]
dress = set(col.all_objects)
# one BVH for the whole game street
verts, polys = [], []
for o in sc.objects:
    if o.type != 'MESH' or o in dress or o.hide_render or o.name.startswith("lib_") or not o.visible_get(): continue
    if any(c.name.startswith("lib_") for c in o.users_collection): continue
    me = o.evaluated_get(dg).to_mesh(); mw = o.matrix_world; b = len(verts)
    verts += [mw @ v.co for v in me.vertices]; polys += [[b + i for i in p.vertices] for p in me.polygons]
    o.evaluated_get(dg).to_mesh_clear()
street = BVHTree.FromPolygons(verts, polys)
print("FIX street polys", len(polys))

def ray(o, d, dist=6):
    return sc.ray_cast(dg, mathutils.Vector(o), mathutils.Vector(d), distance=dist)

def obj_bvh(o, shrink=0.9, lift=0.03):
    me = o.data; mw = o.matrix_world
    pts = [mw @ v.co for v in me.vertices]
    c = sum(pts, mathutils.Vector()) / len(pts)
    pts = [c + (p - c) * shrink + mathutils.Vector((0, 0, lift)) for p in pts]
    return BVHTree.FromPolygons(pts, [list(p.vertices) for p in me.polygons]), pts

def mat_name(res):
    ok, loc, n, idx, ob, mw = res
    try:
        mi = ob.data.polygons[idx].material_index
        return (ob.data.materials[mi].name + " " + ob.name).lower()
    except Exception: return ob.name.lower() if ob else ""

BAD_WALL = ("glass", "door", "shopfront", "window", "shutter", "vending", "bike", "frame")
GROUND = ("utility_box", "trashbag", "planter_box", "metal_trash_can", "propane", "chinese_stool")
moved = removed = 0
for o in list(col.all_objects):
    if o.type != 'MESH': continue
    mn = " ".join(s.material.name for s in o.material_slots if s.material)
    kind = next((k for k in GROUND if k in mn), None)
    if not kind: continue
    pts = [o.matrix_world @ v.co for v in o.data.vertices]
    lo = min(p.z for p in pts); c = sum(pts, mathutils.Vector()) / len(pts)
    # stand on the ground
    res = ray((c.x, c.y, lo + 0.6), (0, 0, -1), 3)
    if res[0]:
        dz = res[1].z - lo
        if abs(dz) > 0.005: o.location.z += dz; moved += 1
    bpy.context.view_layer.update()
    # a utility box must lean on a plain wall, never on glass, doors, shutters or bikes
    if kind == "utility_box":
        side = -1 if c.y < 2.3 else 1
        hit = ray((c.x, c.y, 0.8), (0, side, 0), 1.2)
        if not hit[0] or any(k in mat_name(hit) for k in BAD_WALL):
            bpy.data.objects.remove(o); removed += 1; continue
    # nothing of the street may cross it
    b, _ = obj_bvh(o)
    if street.overlap(b):
        bpy.data.objects.remove(o); removed += 1; continue
print("FIX moved", moved, "removed", removed)
# hide the bright strips along the wall bases with a low gutter, unless already there
if not any(ob.name.startswith("gutter") for ob in col.all_objects):
    m = bpy.data.materials.new("gutter_mat")
    m.use_nodes = True
    pb = next((n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    if pb is None:
        pb = m.node_tree.nodes.new("ShaderNodeBsdfPrincipled")
        out = next((n for n in m.node_tree.nodes if n.type == 'OUTPUT_MATERIAL'), None) or m.node_tree.nodes.new("ShaderNodeOutputMaterial")
        m.node_tree.links.new(pb.outputs[0], out.inputs["Surface"])
    pb.inputs["Base Color"].default_value = (0.2, 0.2, 0.21, 1); pb.inputs["Roughness"].default_value = 0.85
    for y0, s in ((0.0, 1), (4.6, -1)):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(-2, y0 + s * 0.12, 0.02)); g = bpy.context.object
        g.name = "gutter"; g.scale = (56, 0.24, 0.04)
        for cc in g.users_collection: cc.objects.unlink(g)
        col.objects.link(g); g.data.materials.append(m)
bpy.ops.wm.save_mainfile()
print("FIX saved")
