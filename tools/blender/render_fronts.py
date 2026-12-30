# Blender (Cycles): curtain / blind layer seen from the street, backlit by the room, transparent background. 4x4 atlas tiles.
import bpy, math, os, mathutils
SRC = r"E:\LABO_REA\AlleyKit\windows\src"; OUT = r"E:\LABO_REA\StreetDress\interior\fronts"
os.makedirs(OUT, exist_ok=True)
sc = bpy.context.scene
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
sc.render.engine = 'CYCLES'; sc.cycles.samples = 64; sc.cycles.use_denoising = True
sc.render.resolution_x = sc.render.resolution_y = 256; sc.render.film_transparent = True
sc.render.image_settings.color_mode = 'RGBA'
sc.view_settings.view_transform = 'AgX'
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; next(n for n in w.node_tree.nodes if n.type == 'BACKGROUND').inputs["Strength"].default_value = 0.05
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
cam.data.type = 'ORTHO'; cam.data.ortho_scale = 1.0; cam.location = (0, -2, 0); cam.rotation_euler = (math.radians(90), 0, 0)
def light(loc, energy, color, size=1.5):
    l = bpy.data.objects.new("l", bpy.data.lights.new("l", 'AREA')); l.data.energy = energy; l.data.color = color; l.data.size = size
    l.location = loc; sc.collection.objects.link(l); l.rotation_euler = (mathutils.Vector((0, 0, 0)) - mathutils.Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
light((0, 1.2, 0.4), 60, (1, 0.78, 0.55)); light((0, -1.5, 0.3), 6, (0.6, 0.7, 1))

def cloth_mat(img, tint, alpha=1.0, trans=0.6):
    m = bpy.data.materials.new("cloth"); m.use_nodes = True; n = m.node_tree.nodes; L = m.node_tree.links
    for x in list(n): n.remove(x)
    o = n.new("ShaderNodeOutputMaterial"); mix = n.new("ShaderNodeMixShader"); d = n.new("ShaderNodeBsdfDiffuse"); t = n.new("ShaderNodeBsdfTranslucent")
    tx = n.new("ShaderNodeTexImage"); tx.image = bpy.data.images.load(os.path.join(SRC, img), check_existing=True)
    uv = n.new("ShaderNodeTexCoord"); mp = n.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (4, 4, 4)
    L.new(uv.outputs["UV"], mp.inputs["Vector"]); L.new(mp.outputs["Vector"], tx.inputs["Vector"])
    mul = n.new("ShaderNodeMix"); mul.data_type = 'RGBA'; mul.blend_type = 'MULTIPLY'; mul.inputs["Factor"].default_value = 1
    L.new(tx.outputs["Color"], mul.inputs[6]); mul.inputs[7].default_value = (*tint, 1)
    L.new(mul.outputs[2], d.inputs["Color"]); L.new(mul.outputs[2], t.inputs["Color"])
    mix.inputs["Fac"].default_value = trans; L.new(d.outputs[0], mix.inputs[1]); L.new(t.outputs[0], mix.inputs[2])
    if alpha < 1:
        tr = n.new("ShaderNodeBsdfTransparent"); m2 = n.new("ShaderNodeMixShader"); m2.inputs["Fac"].default_value = alpha
        L.new(tr.outputs[0], m2.inputs[1]); L.new(mix.outputs[0], m2.inputs[2]); L.new(m2.outputs[0], o.inputs["Surface"])
    else: L.new(mix.outputs[0], o.inputs["Surface"])
    return m

def curtain(xa, xb, img, tint, folds, alpha=1.0, trans=0.6, top=0.5, bottom=-0.5, depth=0.03):
    me = bpy.data.meshes.new("c"); nx, nz = 90, 8; V = []; F = []; UV = []
    for j in range(nz + 1):
        for i in range(nx + 1):
            u = i / nx; x = xa + (xb - xa) * u; z = top + (bottom - top) * j / nz
            V.append((x, depth * math.sin(u * folds * 2 * math.pi + 0.3 * math.sin(u * 7)) * (0.7 + 0.3 * j / nz), z)); UV.append((u * abs(xb - xa) * 2, (z + 0.5)))
    for j in range(nz):
        for i in range(nx):
            a = j * (nx + 1) + i; F.append((a, a + nx + 1, a + nx + 2, a + 1))
    me.from_pydata(V, [], F); me.update(); ul = me.uv_layers.new()
    for p in me.polygons:
        p.use_smooth = True
        for li in p.loop_indices: ul.data[li].uv = UV[me.loops[li].vertex_index]
    o = bpy.data.objects.new("c", me); sc.collection.objects.link(o); o.data.materials.append(cloth_mat(img, tint, alpha, trans))
    # rail on top
    bpy.ops.mesh.primitive_cylinder_add(radius=0.008, depth=1.0, location=(0, -0.01, top + 0.005), rotation=(0, math.radians(90), 0))

def blinds(top, bottom, angle, color=(0.88, 0.88, 0.86), step=0.028):
    m = bpy.data.materials.new("slat"); m.use_nodes = True; n = m.node_tree.nodes; L = m.node_tree.links
    for x in list(n): n.remove(x)
    o = n.new("ShaderNodeOutputMaterial"); mix = n.new("ShaderNodeMixShader"); d = n.new("ShaderNodeBsdfDiffuse"); t = n.new("ShaderNodeBsdfTranslucent")
    d.inputs["Color"].default_value = (*color, 1); t.inputs["Color"].default_value = (1, 0.9, 0.75, 1); mix.inputs["Fac"].default_value = 0.35
    L.new(d.outputs[0], mix.inputs[1]); L.new(t.outputs[0], mix.inputs[2]); L.new(mix.outputs[0], o.inputs["Surface"])
    z = top
    while z > bottom:
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, z)); s = bpy.context.object
        s.scale = (1.0, step * 1.1, 0.002); s.rotation_euler = (math.radians(angle), 0, 0); s.data.materials.append(m); z -= step
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, bottom - 0.01)); b = bpy.context.object; b.scale = (1.0, 0.03, 0.012); b.data.materials.append(m)

F05, F07, BOOK, CREPE = "fabric_pattern_05.jpg", "fabric_pattern_07.jpg", "book_pattern.jpg", "crepe_georgette.jpg"
cream, red, olive, white = (1, .95, .85), (1, .85, .85), (.9, .75, .6), (1, 1, 1)
TILES = [
 lambda: (curtain(-0.5, -0.28, F05, cream, 4), curtain(0.28, 0.5, F05, cream, 4)),
 lambda: (curtain(-0.5, -0.3, F07, red, 4), curtain(0.3, 0.5, F07, red, 4)),
 lambda: curtain(-0.5, -0.05, CREPE, white, 8, alpha=0.55, trans=0.9),
 lambda: curtain(-0.5, 0.5, CREPE, white, 14, alpha=0.6, trans=0.9),
 lambda: curtain(-0.5, 0.5, BOOK, olive, 12, trans=0.5),
 lambda: blinds(0.5, 0.0, 70),
 lambda: blinds(0.5, -0.5, 30),
 lambda: blinds(0.5, -0.5, 82),
 lambda: (curtain(-0.5, 0.5, CREPE, white, 14, alpha=0.5, trans=0.9), curtain(-0.5, -0.32, BOOK, olive, 4)),
 lambda: (curtain(-0.5, -0.3, BOOK, olive, 4), curtain(0.3, 0.5, BOOK, olive, 4)),
 lambda: curtain(-0.5, 0.5, F07, red, 12, trans=0.6),
 lambda: curtain(0.1, 0.5, F05, cream, 6),
 lambda: blinds(0.5, -0.25, 55),
 lambda: curtain(-0.5, 0.5, F05, cream, 1, top=0.5, bottom=0.05, depth=0.003),
 lambda: curtain(-0.5, 0.5, F05, cream, 13),
 lambda: (curtain(-0.5, -0.25, CREPE, white, 5, alpha=0.6, trans=0.9), curtain(0.25, 0.5, CREPE, white, 5, alpha=0.6, trans=0.9)),
]
for k, fn in enumerate(TILES):
    for o in list(bpy.data.objects):
        if o.type == 'MESH': bpy.data.objects.remove(o)
    fn(); sc.render.filepath = os.path.join(OUT, f"{k}.png"); bpy.ops.render.render(write_still=True); print("FRONT", k)
print("FRONTS DONE")
