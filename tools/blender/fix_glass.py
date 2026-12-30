# Blender: give the added windows real pictures (the redrawn window atlas) instead of flat colours.
import bpy, random, mathutils
random.seed(77)
placed = bpy.data.collections["dressing"]
img = bpy.data.images.load(r"E:\LABO_REA\AlleyKit\windows\windows_new.png", check_existing=True)
def atlas_mat(name, emit):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    tex = next((n for n in nt.nodes if n.type == 'TEX_IMAGE'), None) or nt.nodes.new("ShaderNodeTexImage"); tex.image = img
    nt.links.new(tex.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.15
    b.inputs["Emission Color"].default_value = (*emit, 1); b.inputs["Emission Strength"].default_value = 1.0 if any(emit) else 0.0
    return m
lit = atlas_mat("win_atlas_lit", (0.85, 0.8, 0.72)); off = atlas_mat("win_atlas_off", (0, 0, 0))
LIT = [(0, 0), (1, 0), (0, 1), (1, 1), (2, 1), (0, 2), (1, 2), (2, 2), (0, 3), (2, 3), (3, 3)]
OFF = [(3, 0), (3, 1), (2, 0)]
n = 0
for o in list(placed.all_objects):
    if o.type != 'MESH' or not o.material_slots or not o.material_slots[0].material: continue
    nm = o.material_slots[0].material.name.split(".")[0]
    if nm not in ("glass_warm", "glass_cool", "glass_curtain", "glass_off"): continue
    is_lit = nm != "glass_off"
    i, j = random.choice(LIT if is_lit else OFF)
    me = o.data.copy(); o.data = me
    if not me.uv_layers: me.uv_layers.new()
    uv = me.uv_layers.active.data
    for poly in me.polygons:
        for li in poly.loop_indices:
            v = me.vertices[me.loops[li].vertex_index].co          # cube of size 1: coords in -0.5..0.5
            u = (i + 0.04 + 0.92 * (v.x + 0.5)) / 4.0
            w = 1.0 - (j + 0.04 + 0.92 * (0.5 - v.z)) / 4.0
            uv[li].uv = (u, w)
    o.material_slots[0].material = lit if is_lit else off
    n += 1
print("GLASS", n)
bpy.ops.wm.save_mainfile()
