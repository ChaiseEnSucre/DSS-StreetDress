# Blender: rebuild the game street from the F11 export, dress it, render a preview.
import bpy, os, sys, math, random, glob, mathutils
args = sys.argv[sys.argv.index("--")+1:]
EXPORT, MODELS, OUT = args[0], args[1], args[2]
DRESS = len(args) < 4 or args[3] != "nodress"
random.seed(7)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene

# ---------- street from the game ----------
obj_path = os.path.join(EXPORT, "street.obj")
cam_line = open(obj_path, encoding="utf-8").readline().split()
bpy.ops.wm.obj_import(filepath=obj_path, forward_axis='Y', up_axis='Z')
for m in bpy.data.materials:
    if not m.use_nodes: continue
    nt = m.node_tree; bsdf = next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    if not bsdf: continue
    bsdf.inputs["Roughness"].default_value = 0.75
    img = next((n for n in nt.nodes if n.type == 'TEX_IMAGE'), None)
    low = m.name.lower()
    if any(k in low for k in ("sign", "neon", "fascia", "lantern", "window", "vertical", "board", "menu", "noren", "gacha", "vending", "interior", "lamp", "price")):
        # lit signage: feed its picture into emission, like the game does at night
        if img:
            nt.links.new(img.outputs["Color"], bsdf.inputs["Emission Color"])
            bsdf.inputs["Emission Strength"].default_value = 1.2 if "window" in low or "interior" in low else 2.0
    if "asphalt" in low or "road" in low:
        bsdf.inputs["Roughness"].default_value = 0.35

def lib(asset):
    f = glob.glob(os.path.join(MODELS, asset, "*.fbx"))[0]
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=f)
    new = [o for o in bpy.data.objects if o not in before]
    col = bpy.data.collections.new("lib_" + asset)
    for o in new:
        for c in o.users_collection: c.objects.unlink(o)
        col.objects.link(o); o.hide_render = True; o.hide_viewport = True
    return sorted([o for o in new if o.type == 'MESH'], key=lambda o: o.name)

placed = bpy.data.collections.new("dressing"); sc.collection.children.link(placed)
def put(src, loc, rot_z=0.0, scale=1.0):
    o = src.copy(); o.data = src.data; o.hide_render = False; o.hide_viewport = False
    o.parent = None; o.location = loc; o.rotation_euler = (0, 0, math.radians(rot_z)); o.scale = (scale,)*3
    placed.objects.link(o); return o

def mat(name, color, rough=0.6, metal=0.0, emit=None):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1); b.inputs["Roughness"].default_value = rough; b.inputs["Metallic"].default_value = metal
    if emit: b.inputs["Emission Color"].default_value = (*emit[0], 1); b.inputs["Emission Strength"].default_value = emit[1]
    return m

def cable(p0, p1, sag, radius=0.012, m=None):
    cu = bpy.data.curves.new("cable", 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = radius; cu.bevel_resolution = 2
    sp = cu.splines.new('POLY'); n = 16; sp.points.add(n)
    for i in range(n + 1):
        t = i / n; p = p0.lerp(p1, t); p.z -= sag * 4 * t * (1 - t)
        sp.points[i].co = (*p, 1)
    o = bpy.data.objects.new("cable", cu); o.data.materials.append(m); placed.objects.link(o); return o

def pipe(x, y, z0, z1, r, m):
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=z1 - z0, location=(x, y, (z0 + z1) / 2), vertices=12)
    o = bpy.context.object
    for c in o.users_collection: c.objects.unlink(o)
    placed.objects.link(o); o.data.materials.append(m); return o

def box(loc, size, m, name="box"):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc); o = bpy.context.object; o.name = name
    o.scale = size
    for c in o.users_collection: c.objects.unlink(o)
    placed.objects.link(o); o.data.materials.append(m); return o

if DRESS:
    m_cable = mat("cable_black", (0.01, 0.01, 0.012), 0.5)
    m_pipe = mat("pipe_grey", (0.32, 0.33, 0.33), 0.4, 0.7)
    m_pvc = mat("pipe_pvc", (0.62, 0.6, 0.55), 0.5)
    m_kerb = mat("kerb", (0.2, 0.2, 0.21), 0.85)
    m_grate = mat("grate", (0.04, 0.04, 0.04), 0.4, 0.9)
    m_puddle = mat("puddle", (0.01, 0.01, 0.012), 0.02)
    nt = m_puddle.node_tree; pb = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord"); gr = nt.nodes.new("ShaderNodeTexGradient"); gr.gradient_type = 'SPHERICAL'
    nz = nt.nodes.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 3.0; nz.inputs["Detail"].default_value = 6
    mx = nt.nodes.new("ShaderNodeMath"); mx.operation = 'MULTIPLY'
    cr = nt.nodes.new("ShaderNodeValToRGB"); cr.color_ramp.elements[0].position = 0.18; cr.color_ramp.elements[1].position = 0.42
    mp = nt.nodes.new("ShaderNodeMapping"); mp.inputs["Location"].default_value = (0, 0, 0)
    nt.links.new(tc.outputs["Object"], gr.inputs["Vector"]); nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    nt.links.new(gr.outputs["Fac"], mx.inputs[0]); nt.links.new(nz.outputs["Fac"], mx.inputs[1])
    nt.links.new(mx.outputs[0], cr.inputs["Fac"]); nt.links.new(cr.outputs["Color"], pb.inputs["Alpha"])
    m_puddle.surface_render_method = 'DITHERED' 
    # wet asphalt everywhere
    for m in bpy.data.materials:
        if "asphalt" in m.name.lower() or "road" in m.name.lower():
            nt = m.node_tree; b = nt.nodes.get("Principled BSDF")
            if not b: continue
            tc = nt.nodes.new("ShaderNodeTexCoord"); nz = nt.nodes.new("ShaderNodeTexNoise")
            nz.inputs["Scale"].default_value = 0.35; nz.inputs["Detail"].default_value = 8; nz.inputs["Roughness"].default_value = 0.6
            nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
            cr = nt.nodes.new("ShaderNodeValToRGB"); cr.color_ramp.elements[0].position = 0.5; cr.color_ramp.elements[1].position = 0.56
            nt.links.new(nz.outputs["Fac"], cr.inputs["Fac"])
            rr = nt.nodes.new("ShaderNodeMapRange"); rr.inputs["To Min"].default_value = 0.55; rr.inputs["To Max"].default_value = 0.03
            nt.links.new(cr.outputs["Color"], rr.inputs["Value"]); nt.links.new(rr.outputs["Result"], b.inputs["Roughness"])
            img = next((n for n in nt.nodes if n.type == 'TEX_IMAGE'), None)
            if img:
                mul = nt.nodes.new("ShaderNodeMix"); mul.data_type = 'RGBA'; mul.blend_type = 'MULTIPLY'
                nt.links.new(cr.outputs["Color"], mul.inputs["Factor"]); nt.links.new(img.outputs["Color"], mul.inputs[6])
                mul.inputs[7].default_value = (0.35, 0.35, 0.37, 1); nt.links.new(mul.outputs[2], b.inputs["Base Color"])

    def prep(lst):
        for o in lst:
            mw = o.matrix_world.copy(); o.parent = None; o.matrix_world = mw
            o.data = o.data.copy(); o.data.transform(mw); o.matrix_world = mathutils.Matrix.Identity(4)
        return lst
    L = {a: prep(lib(a)) for a in ("exterior_aircon_unit","metal_trash_can","plastic_crate_01","plastic_crate_02","trashbag","chinese_stool",
        "propane_tank","utility_box_01","water_manhole_cover","security_light","security_camera_01","planter_box_01","modular_fire_escape","potted_plant_04")}
    dg = bpy.context.evaluated_depsgraph_get()
    def hit(o, d):
        ok, loc, n, *_ = sc.ray_cast(dg, mathutils.Vector(o), mathutils.Vector(d), distance=8)
        return (loc, n) if ok else (None, None)
    def bb(src):
        xs = [v.co for v in src.data.vertices]
        return (mathutils.Vector((min(v.x for v in xs), min(v.y for v in xs), min(v.z for v in xs))),
                mathutils.Vector((max(v.x for v in xs), max(v.y for v in xs), max(v.z for v in xs))))
    def on_wall(src, x, z, side, gap=0.0):
        d = (0, -1, 0) if side == "N" else (0, 1, 0)
        loc, n = hit((x, 2.3, z), d)
        if loc is None or abs(n.z) > 0.3: return None
        if (side == "N" and loc.y > 0.9) or (side == "S" and loc.y < 3.7): return None
        ang = math.atan2(n.y, n.x) + math.pi / 2
        lo, hi = bb(src)
        R = mathutils.Matrix.Rotation(ang, 3, 'Z')
        back = mathutils.Vector(((lo.x + hi.x) / 2, hi.y, (lo.z + hi.z) / 2))
        pos = loc - R @ back + n * gap
        o = put(src, pos, math.degrees(ang)); return o
    def on_ground(src, x, y, rot):
        loc, n = hit((x, y, 4.0), (0, 0, -1))
        if loc is None: return None
        lo, hi = bb(src)
        return put(src, (x, y, loc.z - lo.z), rot)

    jobs = []  # compute every hit before placing anything
    ac = L["exterior_aircon_unit"]
    for side in ("N", "S"):
        x = -3.0
        while x < 25.5:
            x += random.uniform(2.2, 4.2)
            for z in random.sample([2.6, 3.1, 5.6, 6.2, 8.6, 9.2], k=random.choice([1, 2, 2, 3])):
                jobs.append(("ac", random.choice(ac), x + random.uniform(-0.4, 0.4), z, side))
        for x in range(-2, 26, 5):
            jobs.append(("pipe", None, x + random.uniform(0, 2), 0, side))
        for x in random.sample(range(0, 25), 5):
            jobs.append(("box", L["utility_box_01"][0], x + 0.3, 1.0, side))
        for x in random.sample(range(0, 25), 3):
            jobs.append(("light", L["security_light"][0], x + 0.6, 2.9, side))
    pre = []
    for kind, src, x, z, side in jobs:
        d = (0, -1, 0) if side == "N" else (0, 1, 0)
        loc, n = hit((x, 2.3, max(z, 1.0)), d)
        pre.append((kind, src, x, z, side, loc, n))
    ground = []
    for (x, y, src, rot) in [
        (2.2, 0.75, L["plastic_crate_02"][0], 90), (2.2, 0.75, None, 0), (12.8, 0.6, L["plastic_crate_02"][0], 90), (13.4, 0.6, L["plastic_crate_02"][0], 90),
        (16.6, 0.5, L["propane_tank"][0], 20), (17.0, 0.55, L["propane_tank"][0], 80), (14.2, 1.0, L["chinese_stool"][0], 30), (14.9, 0.9, L["chinese_stool"][0], 70),
        (6.3, 3.95, L["metal_trash_can"][0], 180), (7.1, 3.95, L["metal_trash_can"][0], 180), (20.5, 0.65, L["metal_trash_can"][0], 0),
        (3.6, 4.0, L["planter_box_01"][0], 180), (9.2, 3.95, L["planter_box_01"][0], 180), (10.5, 2.3, L["water_manhole_cover"][0], 0), (18.5, 2.2, L["water_manhole_cover"][0], 0)]:
        if src is None: continue
        loc, n = hit((x, y, 1.6), (0, 0, -1)); ground.append((src, x, y, rot, loc))
    for i in range(8):
        x, y = random.uniform(5.5, 8), random.uniform(3.6, 4.1)
        loc, n = hit((x, y, 4.0), (0, 0, -1)); ground.append((random.choice(L["trashbag"]), x, y, random.uniform(0, 360), loc))

    # ---- place
    acs = []
    for kind, src, x, z, side, loc, n in pre:
        if loc is None or abs(n.z) > 0.3: continue
        if (side == "N" and loc.y > 0.9) or (side == "S" and loc.y < 3.7): continue
        if kind == "pipe":
            pipe(loc.x, loc.y + n.y * 0.07, 0.0, 10.5, 0.05, m_pipe)
        else:
            o = on_wall(src, x, z, side)
            if o and kind == "ac": acs.append((o, n))
            if o and kind == "ac" and random.random() < 0.7:
                pipe(loc.x + random.uniform(0.3, 0.7), loc.y + n.y * 0.04, 0.05, z, 0.018, m_pvc)
    for src, x, y, rot, loc in ground:
        if loc is None: continue
        lo, hi = bb(src); put(src, (x, y, loc.z - lo.z), rot)
    # crate towers
    for bx in (12.8, 13.4):
        loc, n = hit((bx, 0.6, 4.0), (0, 0, -1))
        if loc is None: continue
        c = L["plastic_crate_02"][0]; lo, hi = bb(c); h = hi.z - lo.z
        for k in range(1, random.randint(2, 4)): put(c, (bx, 0.6, loc.z - lo.z + k * h), 90 + random.uniform(-6, 6))

    # light vapour from some air conditioners
    m_vap = bpy.data.materials.new("vapour"); m_vap.use_nodes = True; vt = m_vap.node_tree
    for nd in list(vt.nodes):
        if nd.type == 'BSDF_PRINCIPLED': vt.nodes.remove(nd)
    vol = vt.nodes.new("ShaderNodeVolumePrincipled"); vol.inputs["Color"].default_value = (0.85, 0.87, 0.9, 1)
    tc = vt.nodes.new("ShaderNodeTexCoord"); nz = vt.nodes.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 4.5; nz.inputs["Detail"].default_value = 4
    gr = vt.nodes.new("ShaderNodeTexGradient"); gr.gradient_type = 'SPHERICAL'
    m1 = vt.nodes.new("ShaderNodeMath"); m1.operation = 'MULTIPLY'; m2 = vt.nodes.new("ShaderNodeMath"); m2.operation = 'MULTIPLY'; m2.inputs[1].default_value = 0.9
    vt.links.new(tc.outputs["Object"], nz.inputs["Vector"]); vt.links.new(tc.outputs["Object"], gr.inputs["Vector"])
    vt.links.new(nz.outputs["Fac"], m1.inputs[0]); vt.links.new(gr.outputs["Fac"], m1.inputs[1]); vt.links.new(m1.outputs[0], m2.inputs[0])
    vt.links.new(m2.outputs[0], vol.inputs["Density"])
    vt.links.new(vol.outputs[0], vt.nodes["Material Output"].inputs["Volume"])
    nv = 0
    for o, n in acs:
        if random.random() > 0.45: continue
        c = o.matrix_world @ (sum((mathutils.Vector(b) for b in o.bound_box), mathutils.Vector()) / 8)
        out = mathutils.Vector((n.x, n.y, 0)).normalized()
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=1, location=c + out * 0.55 + mathutils.Vector((0, 0, 0.35)))
        s = bpy.context.object
        for cc in s.users_collection: cc.objects.unlink(s)
        placed.objects.link(s); s.scale = (0.55, 0.45, 0.75); s.rotation_euler[2] = math.atan2(n.y, n.x)
        s.data.materials.append(m_vap); nv += 1
    print("VAPOUR", nv)
    # overhead cables: bundles pole to pole + pole to walls
    anchors = [mathutils.Vector(v) for v in ((15.5, 0.3, 9.2), (3.0, 4.4, 9.2), (-12.0, 0.3, 9.2), (-24.0, 4.4, 9.2))]
    for i in range(len(anchors) - 1):
        for k in range(7):
            o = mathutils.Vector((0, random.uniform(-0.15, 0.15), -0.22 * k))
            cable(anchors[i] + o, anchors[i + 1] + o, 0.45 + 0.12 * k, 0.011, m_cable)
    for i in range(46):
        a = random.choice(anchors) + mathutils.Vector((0, 0, random.uniform(-2.2, 0.4)))
        side = random.choice("NS"); x = random.uniform(-3, 26); z = random.uniform(3.5, 9.5)
        loc, n = hit((x, 2.3, z), (0, -1, 0) if side == "N" else (0, 1, 0))
        if loc is None or (side == "N" and loc.y > 0.9) or (side == "S" and loc.y < 3.7): continue
        cable(a, loc + n * 0.02, random.uniform(0.2, 1.1), random.uniform(0.007, 0.016), m_cable)
    for i in range(14):   # wall to wall, across the street
        x = random.uniform(-2, 26); z = random.uniform(3.2, 8.5)
        l1, n1 = hit((x, 2.3, z), (0, -1, 0)); l2, n2 = hit((x + random.uniform(-3, 3), 2.3, z + random.uniform(-1, 1)), (0, 1, 0))
        if l1 is not None and l2 is not None: cable(l1, l2, random.uniform(0.2, 0.7), 0.01, m_cable)
    # end wall: fire escape
    loc, n = hit((20, 2.3, 4.0), (1, 0, 0))
    if loc is not None:
        for o in L["modular_fire_escape"][:4]:
            lo, hi = bb(o); put(o, (loc.x - 0.6, 2.3, loc.z - 4.0 - lo.z + 0.3), 90)


FAC = len(args) < 5 or args[4] != "nofacades"
if DRESS and FAC:
    m_alu = mat("win_frame", (0.08, 0.085, 0.09), 0.35, 0.8)
    m_sill = mat("win_sill", (0.45, 0.45, 0.44), 0.7)
    m_rail = mat("rail", (0.18, 0.19, 0.2), 0.4, 0.8)
    m_slab = mat("balcony_slab", (0.36, 0.35, 0.34), 0.85)
    glass_on = [mat("glass_warm", (0.02, 0.02, 0.02), 0.1, 0, ((1.0, 0.72, 0.42), 2.2)),
                mat("glass_cool", (0.02, 0.02, 0.02), 0.1, 0, ((0.75, 0.85, 1.0), 1.6)),
                mat("glass_curtain", (0.02, 0.02, 0.02), 0.1, 0, ((0.95, 0.55, 0.6), 1.2))]
    glass_off = mat("glass_off", (0.015, 0.018, 0.025), 0.05, 0.0)
    cloths = [mat("cloth%d" % i, c, 0.9) for i, c in enumerate(((0.8, 0.8, 0.82), (0.25, 0.35, 0.6), (0.7, 0.3, 0.3), (0.9, 0.85, 0.6), (0.3, 0.5, 0.35)))]
    OKMAT = ("concrete", "tile", "plaster", "brick", "facade", "wall", "galv", "corrugated", "endw", "fill", "skyline")

    def ray_mat(o, d, dist=12):
        ok, loc, n, idx, ob, mw = sc.ray_cast(dg, mathutils.Vector(o), mathutils.Vector(d), distance=dist)
        if not ok: return None, None, ""
        name = ""
        try:
            me = ob.data; mi = me.polygons[idx].material_index
            if mi < len(me.materials) and me.materials[mi]: name = me.materials[mi].name.lower()
        except Exception: pass
        return loc, n, name + " " + ob.name.lower()

    def add_box(center, size, rot, m):
        bpy.ops.mesh.primitive_cube_add(size=1, location=center); o = bpy.context.object
        o.scale = size; o.rotation_euler = (0, 0, rot)
        for c in o.users_collection: c.objects.unlink(o)
        placed.objects.link(o); o.data.materials.append(m); return o

    def window(loc, n, w=1.1, h=1.35, balcony=False):
        ang = math.atan2(n.y, n.x) + math.pi / 2          # local -Y -> n
        R = mathutils.Matrix.Rotation(ang, 3, 'Z'); out = n.normalized()
        right = R @ mathutils.Vector((1, 0, 0))
        f = 0.07; dep = 0.12
        c = loc + out * 0.005
        add_box(c - out * 0.0 + mathutils.Vector((0, 0, 0)), (w - 0.02, 0.02, h - 0.02), ang, random.choice(glass_on) if random.random() < 0.55 else glass_off)
        for s in (-1, 1):
            add_box(c + right * s * (w / 2) + out * dep / 2, (f, dep, h + f), ang, m_alu)
            add_box(c + mathutils.Vector((0, 0, s * h / 2)) + out * dep / 2, (w + f, dep, f), ang, m_alu)
        add_box(c + right * 0 + mathutils.Vector((0, 0, 0)) + out * dep / 2, (0.03, dep * 0.6, h), ang, m_alu)   # sliding window split
        add_box(c + mathutils.Vector((0, 0, -h / 2 - 0.05)) + out * 0.11, (w + 0.2, 0.22, 0.05), ang, m_sill)
        if balcony:
            bw = w + 1.2; bd = 0.85; base = c + mathutils.Vector((0, 0, -h / 2 - 0.15)) + out * bd / 2
            add_box(base, (bw, bd, 0.12), ang, m_slab)
            for s in (-1, 1): add_box(base + right * s * bw / 2 + mathutils.Vector((0, 0, 0.5)), (0.03, bd, 0.9), ang, m_rail)
            add_box(base + out * bd / 2 + mathutils.Vector((0, 0, 0.95)), (bw, 0.04, 0.04), ang, m_rail)
            for k in range(14): add_box(base + out * bd / 2 + right * (-bw / 2 + 0.05 + k * (bw - 0.1) / 13) + mathutils.Vector((0, 0, 0.5)), (0.018, 0.018, 0.9), ang, m_rail)
            add_box(base + out * (bd / 2) + mathutils.Vector((0, 0, 0.5)), (bw, 0.01, 0.05), ang, m_rail)
            # laundry pole + clothes
            pole = base + out * (bd * 0.15) + mathutils.Vector((0, 0, 1.7))
            add_box(pole, (bw, 0.025, 0.025), ang, m_rail)
            for k in range(random.randint(2, 5)):
                add_box(pole + right * random.uniform(-bw / 2 + 0.25, bw / 2 - 0.25) + mathutils.Vector((0, 0, -0.3)), (random.uniform(0.3, 0.55), 0.01, random.uniform(0.35, 0.6)), ang, random.choice(cloths))
            if random.random() < 0.6:
                src = random.choice(ac); lo, hi = bb(src)
                put(src, base + right * (bw / 2 - 0.55) + mathutils.Vector((0, 0, 0.06 - lo.z)) + out * 0.05, math.degrees(ang))

    def flat(x, z, side, w=1.1, h=1.35):
        d = (0, -1, 0) if side == "N" else (0, 1, 0)
        pts = [(x, z), (x - w / 2, z - h / 2), (x + w / 2, z - h / 2), (x - w / 2, z + h / 2), (x + w / 2, z + h / 2)]
        hits = [ray_mat((px, 2.3, pz), d) for px, pz in pts]
        if any(hh[0] is None for hh in hits): return None
        ys = [hh[0].y for hh in hits]
        if max(ys) - min(ys) > 0.03: return None
        if not all(any(k in hh[2] for k in OKMAT) for hh in hits): return None
        if any(k in hits[0][2] for k in ("sign", "fascia", "vertical", "neon", "window", "shutter")): return None
        if (side == "N" and ys[0] > 0.9) or (side == "S" and ys[0] < 3.7): return None
        return hits[0]

    # side facades: real windows on every flat upper wall, a balcony now and then
    wins = []
    for side in ("N", "S"):
        for x in [v * 1.6 for v in range(-2, 17)]:
            for z in (4.4, 7.2, 10.0, 12.8, 15.6):
                h = flat(x, z, side)
                if h: wins.append((h[0], h[1], random.random() < 0.28 and z < 13))
    # end wall: full grid
    endw = []
    for y in (0.75, 2.3, 3.85):
        for z in (4.6, 7.4, 10.2, 13.0):
            loc, n, nm = ray_mat((15, y, z), (1, 0, 0), 30)
            if loc is not None and abs(n.x) > 0.8: endw.append((loc, n, z in (7.4, 10.2)))
    for loc, n, bal in wins + endw:
        window(loc, n, balcony=bal)
    # rooftops: parapet rails, water tanks, antennas
    for bx, bw, top, side in ((9, 6, 15.4, "N"), (14.9, 6.1, 9.5, "N"), (22, 8, 14.3, "N"), (3, 6, 22.5, "N"), (9, 6, 18.4, "S"), (15, 6, 12, "S"), (22, 8, 11.2, "S"), (3, 6, 15.5, "S")):
        y = 0.2 if side == "N" else 4.4
        yy = y - 3 if side == "N" else y + 3
        add_box((bx, y, top + 0.55), (bw, 0.04, 0.04), 0, m_rail)
        for k in range(int(bw / 0.12)): add_box((bx - bw / 2 + k * 0.12, y, top + 0.28), (0.015, 0.015, 0.55), 0, m_rail)
        if random.random() < 0.7:
            bpy.ops.mesh.primitive_cylinder_add(radius=0.7, depth=1.4, location=(bx + random.uniform(-1.5, 1.5), yy, top + 1.3), vertices=20)
            o = bpy.context.object
            for c in o.users_collection: c.objects.unlink(o)
            placed.objects.link(o); o.data.materials.append(m_pvc)
            add_box((o.location.x, o.location.y, top + 0.3), (1.2, 1.2, 0.6), 0, m_rail)
        if random.random() < 0.6:
            ax = bx + random.uniform(-2, 2)
            add_box((ax, yy, top + 1.6), (0.04, 0.04, 3.2), 0, m_rail)
            for k in range(4): add_box((ax, yy, top + 2.0 + k * 0.35), (0.9 - k * 0.15, 0.03, 0.03), 0, m_rail)
    print("FACADES windows", len(wins), "endwall", len(endw))

# ---------- light & camera ----------
w = bpy.data.worlds.new("night"); sc.world = w; w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.012, 0.014, 0.03, 1); w.node_tree.nodes["Background"].inputs[1].default_value = 1.0
for (x, y, z, c, e) in ((15.5, 1.2, 5.3, (1, .75, .5), 900), (3.0, 3.6, 5.3, (1, .75, .5), 900), (-12, 1.2, 5.3, (1, .75, .5), 900),
                         (13.5, 0.7, 2.6, (1, .25, .2), 250), (9, 0.8, 2.8, (.7, .85, 1), 350), (22, 2.3, 4, (1, .6, .8), 600)):
    ld = bpy.data.lights.new("l", 'POINT'); ld.color = c; ld.energy = e; ld.shadow_soft_size = 0.4
    lo = bpy.data.objects.new("l", ld); lo.location = (x, y, z); sc.collection.objects.link(lo)
cd = bpy.data.cameras.new("cam"); co = bpy.data.objects.new("cam", cd); sc.collection.objects.link(co); sc.camera = co
if cam_line[1] == "camera":
    p = mathutils.Vector(tuple(float(v) for v in cam_line[2:5])); f = mathutils.Vector(tuple(float(v) for v in cam_line[6:9]))
    fov = float(cam_line[10])
else:
    p = mathutils.Vector((4.3, 2.71, 1.57)); f = mathutils.Vector((1, 0, 0)); fov = 60
if os.environ.get("CAM"):
    v = [float(s) for s in os.environ["CAM"].split(",")]; p = mathutils.Vector(v[:3]); f = mathutils.Vector(v[3:6])
co.location = p; co.rotation_euler = f.to_track_quat('-Z', 'Y').to_euler()
cd.sensor_fit = 'VERTICAL'; cd.angle = math.radians(fov); cd.clip_start = 0.05; cd.clip_end = 300
sc.render.engine = 'BLENDER_EEVEE'
sc.render.resolution_x, sc.render.resolution_y = 1600, 900
try:
    sc.eevee.use_raytracing = True
except Exception: pass
sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'
sc.render.filepath = OUT
bpy.ops.render.render(write_still=True)
bpy.ops.wm.save_as_mainfile(filepath=OUT.replace(".png", ".blend"))
print("RENDER OK", OUT)
