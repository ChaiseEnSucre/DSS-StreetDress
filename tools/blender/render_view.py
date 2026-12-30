import bpy, sys, mathutils, math
a = sys.argv[sys.argv.index("--") + 1:]
pos = mathutils.Vector([float(v) for v in a[0].split(",")]); tgt = mathutils.Vector([float(v) for v in a[1].split(",")])
sc = bpy.context.scene; cam = sc.camera
cam.location = pos; cam.rotation_euler = (tgt - pos).to_track_quat('-Z', 'Y').to_euler(); cam.data.angle = math.radians(60)
sc.render.resolution_x, sc.render.resolution_y = 1000, 620
sc.render.filepath = a[2]; bpy.ops.render.render(write_still=True); print("VIEW OK", a[2])
