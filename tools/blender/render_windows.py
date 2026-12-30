# Blender (Cycles): render each window tile as a real view into a photographed room, with real cloth curtains or blinds.
import bpy, math, os, sys, random
SRC = r"E:\LABO_REA\AlleyKit\windows\src"; OUT = r"E:\LABO_REA\AlleyKit\windows\tiles"
os.makedirs(OUT, exist_ok=True)
only = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
random.seed(3)
sc = bpy.context.scene
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
sc.render.engine = 'CYCLES'; sc.cycles.samples = 48; sc.cycles.use_denoising = True
try: sc.cycles.device = 'GPU'
except Exception: pass
sc.render.resolution_x = sc.render.resolution_y = 512
sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
nt = w.node_tree; bg = next(n for n in nt.nodes if n.type == 'BACKGROUND')
env = nt.nodes.new("ShaderNodeTexEnvironment"); mp = nt.nodes.new("ShaderNodeMapping"); tc = nt.nodes.new("ShaderNodeTexCoord")
nt.links.new(tc.outputs["Generated"], mp.inputs["Vector"]); nt.links.new(mp.outputs["Vector"], env.inputs["Vector"]); nt.links.new(env.outputs["Color"], bg.inputs["Color"])
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
cam.location = (0, 0, 0); cam.data.lens_unit = 'FOV'; cam.data.angle = math.radians(62)

def fabric_mat(img, tint=(1, 1, 1), trans=0.55):
    m = bpy.data.materials.new("cloth"); m.use_nodes = True; n = m.node_tree.nodes; L = m.node_tree.links
    for x in list(n): n.remove(x)
    o = n.new("ShaderNodeOutputMaterial"); mix = n.new("ShaderNodeMixShader"); d = n.new("ShaderNodeBsdfDiffuse"); t = n.new("ShaderNodeBsdfTranslucent")
    tx = n.new("ShaderNodeTexImage"); tx.image = bpy.data.images.load(os.path.join(SRC, img), check_existing=True)
    uv = n.new("ShaderNodeTexCoord"); mpp = n.new("ShaderNodeMapping"); mpp.inputs["Scale"].default_value = (7, 7, 7)
    L.new(uv.outputs["UV"], mpp.inputs["Vector"]); L.new(mpp.outputs["Vector"], tx.inputs["Vector"])
    mul = n.new("ShaderNodeMix"); mul.data_type = 'RGBA'; mul.blend_type = 'MULTIPLY'; mul.inputs["Factor"].default_value = 1
    L.new(tx.outputs["Color"], mul.inputs[6]); mul.inputs[7].default_value = (*tint, 1)
    L.new(mul.outputs[2], d.inputs["Color"]); L.new(mul.outputs[2], t.inputs["Color"])
    mix.inputs["Fac"].default_value = trans; L.new(d.outputs[0], mix.inputs[1]); L.new(t.outputs[0], mix.inputs[2]); L.new(mix.outputs[0], o.inputs["Surface"])
    return m

def curtain(xa, xb, img, tint, folds, dist=0.33, trans=0.55, sag=0.016):
    W = 0.42 / 0.33 * dist; H = 0.5 / 0.33 * dist
    me = bpy.data.meshes.new("c"); nx, nz = 80, 6; verts = []; faces = []; uvs = []
    for j in range(nz + 1):
        for i in range(nx + 1):
            u = i / nx; x = (xa + (xb - xa) * u) * W
            y = dist + sag * math.sin(u * folds * 2 * math.pi + j * 0.15) * (0.6 + 0.4 * j / nz)
            verts.append((x, y, (j / nz - 0.5) * H)); uvs.append((u * (xb - xa) * 2, j / nz * 2))
    for j in range(nz):
        for i in range(nx):
            a = j * (nx + 1) + i; faces.append((a, a + 1, a + nx + 2, a + nx + 1))
    me.from_pydata(verts, [], faces); me.update(); ul = me.uv_layers.new()
    for p in me.polygons:
        for li in p.loop_indices: ul.data[li].uv = uvs[me.loops[li].vertex_index]
    o = bpy.data.objects.new("c", me); sc.collection.objects.link(o); o.data.materials.append(fabric_mat(img, tint, trans))
    for p in me.polygons: p.use_smooth = True
    return o

def blinds(top, bottom, color=(0.85, 0.86, 0.88), open_angle=62, dist=0.3, lit_through=0.25):
    m = bpy.data.materials.new("slat"); m.use_nodes = True; nn = m.node_tree.nodes; L = m.node_tree.links
    for x in list(nn): nn.remove(x)
    o = nn.new("ShaderNodeOutputMaterial"); mix = nn.new("ShaderNodeMixShader"); d = nn.new("ShaderNodeBsdfDiffuse"); t = nn.new("ShaderNodeBsdfTranslucent")
    d.inputs["Color"].default_value = (*color, 1); t.inputs["Color"].default_value = (1, 0.92, 0.8, 1); mix.inputs["Fac"].default_value = lit_through
    L.new(d.outputs[0], mix.inputs[1]); L.new(t.outputs[0], mix.inputs[2]); L.new(mix.outputs[0], o.inputs["Surface"])
    H = 0.5 / 0.33 * dist; W = 0.5 / 0.33 * dist; step = 0.012 * dist / 0.3
    z = top * H / 2
    while z > bottom * H / 2:
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0, dist, z)); s = bpy.context.object
        s.scale = (W, step * 1.05, 0.0012); s.rotation_euler = (math.radians(open_angle), 0, 0); s.data.materials.append(m); z -= step

def frosted(dist=0.12):
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, dist, 0), rotation=(math.radians(90), 0, 0)); g = bpy.context.object; g.scale = (0.4, 0.4, 1)
    m = bpy.data.materials.new("frost"); m.use_nodes = True; b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    b.inputs["Transmission Weight"].default_value = 1; b.inputs["Roughness"].default_value = 0.45; b.inputs["IOR"].default_value = 1.45; g.data.materials.append(m)

def look(yaw, pitch=-4): cam.rotation_euler = (math.radians(90 + pitch), 0, math.radians(yaw))

# tile -> (hdri, yaw, strength, extra)
T = {
 "0_0": ("anniversary_lounge", 150, 0.9, lambda: (curtain(-0.6, -0.1, "fabric_pattern_05.jpg", (1, .95, .85), 6), curtain(0.15, 0.6, "fabric_pattern_05.jpg", (1, .95, .85), 6))),
 "1_0": ("lythwood_room", 120, 0.9, lambda: blinds(0.6, -0.6)),
 "2_0": ("lythwood_lounge", 200, 0.5, lambda: curtain(-0.6, 0.6, "book_pattern.jpg", (.8, .6, .45), 12, trans=0.7)),
 "3_0": ("reading_room", 90, 0.04, None),
 "0_1": ("lebombo", 250, 0.9, lambda: curtain(-0.6, 0.6, "crepe_georgette.jpg", (1, 1, 1), 9, trans=0.85)),
 "1_1": ("poly_haven_studio", 300, 0.75, None),
 "2_1": ("small_empty_house", 60, 0.8, lambda: blinds(0.6, 0.0)),
 "3_1": ("reading_room", 250, 0.05, lambda: blinds(0.6, -0.6, (0.4, 0.42, 0.46), 20, lit_through=0.05)),
 "0_2": ("pine_attic", 0, 0.8, lambda: (curtain(-0.6, -0.25, "crepe_georgette.jpg", (.8, .6, 1), 5, trans=0.8),)),
 "1_2": ("lythwood_lounge", 60, 0.9, None),
 "2_2": ("anniversary_lounge", 280, 1.0, lambda: frosted()),
 "0_3": ("lythwood_room", 200, 0.7, lambda: curtain(-0.6, 0.6, "fabric_pattern_07.jpg", (1, .85, .85), 10, trans=0.7)),
 "2_3": ("small_empty_house", 220, 0.6, lambda: (curtain(-0.6, -0.2, "fabric_pattern_07.jpg", (1, .9, .9), 6), curtain(0.2, 0.6, "fabric_pattern_07.jpg", (1, .9, .9), 6))),
 "3_3": ("poly_haven_studio", 120, 0.85, lambda: blinds(0.6, -0.6, (0.92, 0.92, 0.94), 8, lit_through=0.45)),
}
for key, (hdr, yaw, strength, extra) in T.items():
    if only and key not in only: continue
    for o in list(bpy.data.objects):
        if o != cam: bpy.data.objects.remove(o)
    env.image = bpy.data.images.load(os.path.join(SRC, hdr + ".hdr"), check_existing=True)
    bg.inputs["Strength"].default_value = strength
    look(yaw)
    # objects are built along +Y; rotate them to face the camera's yaw
    before = set(bpy.data.objects)
    if extra: extra()
    for o in set(bpy.data.objects) - before:
        o.location.rotate(cam.rotation_euler.to_matrix().copy().to_euler()) if False else None
        mat = __import__("mathutils").Matrix.Rotation(math.radians(yaw), 4, 'Z')
        o.matrix_world = mat @ o.matrix_world
    sc.render.filepath = os.path.join(OUT, key + ".png"); bpy.ops.render.render(write_still=True); print("TILE", key)
print("TILES DONE")
