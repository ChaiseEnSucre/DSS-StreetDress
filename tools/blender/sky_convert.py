import bpy, sys
a = sys.argv[sys.argv.index("--") + 1:]
im = bpy.data.images.load(a[0]); _ = im.pixels[0]
sc = bpy.context.scene
sc.view_settings.view_transform = 'Standard'; sc.view_settings.look = 'None'
for ev in (float(x) for x in a[2].split(",")):
    sc.view_settings.exposure = ev
    sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_depth = '8'
    im.save_render(a[1].replace(".png", "_ev%+.1f.png" % ev), scene=sc)
print("SKY OK")
