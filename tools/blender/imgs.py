import bpy
for i in bpy.data.images[:400]:
    if "exterior" in i.name or "trash" in i.name or "rail" in i.name.lower() or i.name.startswith(("metal","utility")):
        print("IMG", i.name, "|", i.filepath, "|", i.packed_file is not None)
