# Blender: export the "dressing" collection for the StreetDress mod.
# Output: <out>/meshes/<mat>.obj in Unity world coordinates, <out>/textures/*, <out>/dress.json
import bpy, bmesh, os, sys, json, shutil, math
OUT = sys.argv[sys.argv.index("--") + 1]
os.makedirs(os.path.join(OUT, "meshes"), exist_ok=True); os.makedirs(os.path.join(OUT, "textures"), exist_ok=True)
MAXTRI = 1600
# collections exportees : l'habillage + les fenetres en relief (WIN_test, sauf les modeles WIN_proto*)
class _Cols:
    def __init__(self, names): self.cols = [bpy.data.collections[n] for n in names if n in bpy.data.collections]
    @property
    def all_objects(self):
        out = []
        for c in self.cols:
            for o in c.all_objects:
                if not o.name.startswith("WIN_proto"): out.append(o)
        return out
col = _Cols(["dressing", "WIN_test"])

def safe(s): return "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in s)

# ---- materials
def tex_of(node_in):
    if not node_in.is_linked: return None
    n = node_in.links[0].from_node
    for _ in range(4):
        if n.type == 'TEX_IMAGE' and n.image: return n.image
        ins = [i for i in n.inputs if i.is_linked]
        if not ins: return None
        n = ins[0].links[0].from_node
    return None

def copy_img(img):
    if img is None: return None
    src = bpy.path.abspath(img.filepath)
    if not os.path.isfile(src):
        rel = img.filepath.replace("\\", "/")
        i = rel.find("models/")
        if i >= 0: src = os.path.join(os.path.dirname(OUT), rel[i:])
    if not os.path.isfile(src): print("MISSING", img.filepath); return None
    ext = os.path.splitext(src)[1].lower()
    name = safe(os.path.splitext(os.path.basename(src))[0]) + (".png" if ext == ".exr" else ext)
    dst = os.path.join(OUT, "textures", name)
    if not os.path.exists(dst):
        if ext == ".exr":
            im = bpy.data.images.load(src, check_existing=False); im.colorspace_settings.name = 'Non-Color'; _ = im.pixels[0]; im.update()
            im.file_format = 'PNG'; im.filepath_raw = dst; im.save()
        else:
            shutil.copyfile(src, dst)
    return name

mats = {}
def mat_info(m):
    key = m.name.split(".")[0]
    if key in mats: return mats[key]
    info = {"name": safe(key), "color": [1, 1, 1], "rough": 0.6, "metal": 0.0, "emit": [0, 0, 0], "base": None, "normal": None, "roughmap": None}
    b = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None) if m.node_tree else None
    if b:
        c = b.inputs["Base Color"].default_value; info["color"] = [c[0], c[1], c[2]]
        info["rough"] = b.inputs["Roughness"].default_value; info["metal"] = b.inputs["Metallic"].default_value
        e = b.inputs["Emission Color"].default_value; s = b.inputs["Emission Strength"].default_value
        if s > 0 and (e[0] + e[1] + e[2]) > 0 and not b.inputs["Emission Color"].is_linked: info["emit"] = [e[0] * s, e[1] * s, e[2] * s]
        info["base"] = copy_img(tex_of(b.inputs["Base Color"]))
        if info["base"]: info["color"] = [1, 1, 1]
        info["roughmap"] = None
        info["normal"] = copy_img(tex_of(b.inputs["Normal"]))
        if b.inputs["Alpha"].is_linked or b.inputs["Alpha"].default_value < 0.99: info["skip"] = True
    if m.node_tree and any(n.type == 'VOLUME_PRINCIPLED' or n.bl_idname == 'ShaderNodeVolumePrincipled' for n in m.node_tree.nodes): info["skip"] = True
    mats[key] = info; return info

# ---- geometry, grouped by material, in Unity coordinates
# simplify heavy props with a decimate modifier, evaluated once
for o in col.all_objects:
    if o.type == 'MESH':
        n = sum(len(p.vertices) - 2 for p in o.data.polygons)
        if n > MAXTRI and not o.name.startswith("WIN_"):
            md = o.modifiers.new("dec", 'DECIMATE'); md.ratio = MAXTRI / n
dg = bpy.context.evaluated_depsgraph_get()
groups = {}   # mat -> [verts, normals, uvs, tris]
vapour = []
for o in col.all_objects:
    if o.type not in ('MESH', 'CURVE') or o.hide_render: continue
    if o.type == 'CURVE':
        o.data.bevel_resolution = 1; o.data.resolution_u = 6
    eo = o.evaluated_get(dg)
    me = eo.to_mesh()
    bm = bmesh.new(); bm.from_mesh(me); eo.to_mesh_clear()
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    mw = o.matrix_world; nm = mw.to_3x3().inverted_safe().transposed()
    uvl = bm.loops.layers.uv.active
    omats = [s.material for s in o.material_slots] or [None]
    if o.type == 'MESH' and o.data.name.startswith("exterior_aircon_unit"):
        import mathutils
        acc = mathutils.Vector()
        for v in bm.verts: acc += v.co
        c = mw @ (acc / max(1, len(bm.verts)))
        fwd = (mw.to_3x3() @ __import__("mathutils").Vector((0, -1, 0))).normalized()
        vapour.append({"p": [c.x, c.z, c.y], "f": [fwd.x, fwd.z, fwd.y]})
    for f in bm.faces:
        m = omats[f.material_index] if f.material_index < len(omats) else omats[0]
        if m is None: continue
        info = mat_info(m)
        if info.get("skip"): continue
        g = groups.setdefault(info["name"], [[], [], [], []])
        base = len(g[0])
        smooth = f.smooth
        for lp in f.loops:
            p = mw @ lp.vert.co; n = (nm @ (lp.vert.normal if smooth else f.normal)).normalized()
            g[0].append((p.x, p.z, p.y)); g[1].append((n.x, n.z, n.y))
            uv = lp[uvl].uv if uvl else (0, 0); g[2].append((uv[0], uv[1]))
        g[3].append((base, base + 2, base + 1))   # handedness flip
    bm.free()

import struct, array
total = 0
for name, (vs, ns, uvs, tris) in groups.items():
    with open(os.path.join(OUT, "meshes", name + ".bin"), "wb") as fh:
        fh.write(struct.pack("<4sii", b"SDM1", len(vs), len(tris) * 3))
        fh.write(array.array("f", [c for v in vs for c in v]).tobytes())
        fh.write(array.array("f", [c for v in ns for c in v]).tobytes())
        fh.write(array.array("f", [c for v in uvs for c in v]).tobytes())
        fh.write(array.array("i", [i for tr in tris for i in tr]).tobytes())
    total += len(tris)
json.dump({"materials": [v for v in mats.values() if not v.get("skip") and v["name"] in groups], "vapour": vapour}, open(os.path.join(OUT, "dress.json"), "w"), indent=1)
print("EXPORT groups", len(groups), "tris", total, "vapour", len(vapour))
