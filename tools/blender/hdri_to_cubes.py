# Blender: render each room HDRI as 6 cube faces (90 deg), packed in one atlas: 6 columns (faces) x N rows (rooms).
import bpy, math, os, mathutils
SRC = r"E:\LABO_REA\AlleyKit\windows\src"; OUT = r"E:\LABO_REA\StreetDress\interior"
ROOMS = [("anniversary_lounge", 0.9), ("lebombo", 1.0), ("lythwood_lounge", 0.9), ("lythwood_room", 0.9),
         ("pine_attic", 0.8), ("small_empty_house", 0.8), ("poly_haven_studio", 0.75), ("reading_room", 0.85)]
# faces: (forward, up) in Blender space. Room space (x right, y up, z into room) = Blender (x, z, y).
FACES = [((0, 1, 0), (0, 0, 1)), ((0, -1, 0), (0, 0, 1)), ((1, 0, 0), (0, 0, 1)), ((-1, 0, 0), (0, 0, 1)), ((0, 0, 1), (0, -1, 0)), ((0, 0, -1), (0, 1, 0))]
S = 256
sc = bpy.context.scene
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
sc.render.engine = 'CYCLES'; sc.cycles.samples = 4; sc.cycles.use_denoising = False
sc.render.resolution_x = sc.render.resolution_y = S
sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; nt = w.node_tree
bg = next(n for n in nt.nodes if n.type == 'BACKGROUND'); env = nt.nodes.new("ShaderNodeTexEnvironment"); nt.links.new(env.outputs["Color"], bg.inputs["Color"])
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
cam.data.lens_unit = 'FOV'; cam.data.angle = math.radians(90)
os.makedirs(os.path.join(OUT, "faces"), exist_ok=True)
for ri, (room, strength) in enumerate(ROOMS):
    env.image = bpy.data.images.load(os.path.join(SRC, room + ".hdr"), check_existing=True); bg.inputs["Strength"].default_value = strength
    for fi, (f, u) in enumerate(FACES):
        f = mathutils.Vector(f); u = mathutils.Vector(u); r = f.cross(u)
        M = mathutils.Matrix((r, u, -f)).transposed(); cam.matrix_world = M.to_4x4()
        sc.render.filepath = os.path.join(OUT, "faces", f"{ri}_{fi}.png"); bpy.ops.render.render(write_still=True)
    print("ROOM", ri, room)
print("CUBES DONE")
