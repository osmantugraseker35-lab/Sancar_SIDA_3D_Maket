# SANCAR SIDA - renkli OBJ/GLB, renderlar ve .blend sahnesi
# Once:  python sancar.py <klasor>        (renksiz_STL ve _katman olusur)
# Sonra: blender --background --factory-startup --python sancar_blender.py -- <klasor>
# 1 Blender birimi = 1 mm. Burun +X'e, iskele +Y'ye bakar.
import bpy, math, sys, os, json, shutil
from mathutils import Matrix, Vector

AD = "sancar"
OUT = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else os.path.dirname(__file__)
OUT = os.path.abspath(OUT)
LAY = os.path.join(OUT, "_katman")
OBJ_DIR = os.path.join(OUT, "renkli_OBJ"); GLB_DIR = os.path.join(OUT, "renkli_GLB")
for _d in (OBJ_DIR, GLB_DIR):
    os.makedirs(_d, exist_ok=True)
    for _f in os.listdir(_d):
        if _f.lower().endswith((".obj", ".mtl", ".glb")): os.remove(os.path.join(_d, _f))
PLACE = json.load(open(os.path.join(LAY, "yerlesim.json")))
NAMES, STAND = PLACE["names"], PLACE["stand"]

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version = 0
sc = bpy.context.scene
sc.unit_settings.system = 'METRIC'; sc.unit_settings.scale_length = 0.001
sc.unit_settings.length_unit = 'MILLIMETERS'

def mat(name, rgb, metal=0.0, rough=0.55):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*rgb, 1); m.metallic = metal; m.roughness = rough
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = rough
    return m

COLS = {
    "gri": mat("Gri", (0.22, 0.24, 0.27)), "guverte": mat("Guverte_koyu_gri", (0.075, 0.082, 0.092), rough=0.85),
    "koyu": mat("Koyu_gri", (0.025, 0.028, 0.033)), "fender": mat("Usturmaca", (0.012, 0.012, 0.014), rough=0.8),
    "karina": mat("Karina", (0.06, 0.066, 0.075)), "beyaz": mat("Beyaz", (0.80, 0.80, 0.78)), "serit": mat("Acik_gri_serit", (0.38, 0.40, 0.43)),
    "bayrak": mat("Fener_kirmizi", (0.55, 0.01, 0.01)), "sari": mat("Vinc_sari", (0.85, 0.52, 0.005)),
    "cam": mat("Cam_koyu", (0.012, 0.018, 0.03), 0.3, 0.15), "stand": mat("Stand_antrasit", (0.028, 0.030, 0.034)),
    "yazi": mat("Stand_yazi", (0.85, 0.85, 0.83)),
    "mavi": mat("Fener_mavi", (0.01, 0.06, 0.6)),
    "yesil": mat("Fener_yesil", (0.01, 0.35, 0.08)),
}

def load(path, name, m):
    bpy.ops.wm.stl_import(filepath=path)
    o = bpy.context.selected_objects[0]
    o.name = name; o.data.name = name
    o.data.materials.clear(); o.data.materials.append(m)
    for p in o.data.polygons: p.use_smooth = False
    return o

PARTS = {}
for pn in NAMES + [STAND]:
    PARTS[pn] = [load(os.path.join(LAY, f"{pn}__{c}.stl"), f"{pn}_{c}", cm)
                 for c, cm in COLS.items() if os.path.exists(os.path.join(LAY, f"{pn}__{c}.stl"))]
SHIP = [o for n in NAMES for o in PARTS[n]]

def export(fname, objs):
    for o in bpy.context.view_layer.objects: o.select_set(False)
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.wm.obj_export(filepath=os.path.join(OBJ_DIR, fname + ".obj"), export_selected_objects=True, export_materials=True)
    bpy.ops.export_scene.gltf(filepath=os.path.join(GLB_DIR, fname + ".glb"), export_format='GLB', use_selection=True)

export(f"0_{AD}_tamami", SHIP)
for pn, objs in PARTS.items(): export(pn, objs)
print("OBJ_GLB_OK")

# ---------------- render ----------------
world = bpy.data.worlds.new("W"); sc.world = world
world.use_nodes = True
bg = world.node_tree.nodes.get("Background")
bg.inputs["Color"].default_value = (0.62, 0.66, 0.70, 1); bg.inputs["Strength"].default_value = 0.85
sc.render.engine = 'BLENDER_EEVEE'
sc.view_settings.view_transform = 'Standard'
for nm, rot, en in (("Gunes", (math.radians(42), math.radians(15), math.radians(-30)), 2.6),
                    ("Dolgu", (math.radians(65), 0, math.radians(150)), 0.9)):
    L = bpy.data.objects.new(nm, bpy.data.lights.new(nm, 'SUN')); L.data.energy = en
    L.rotation_euler = rot; sc.collection.objects.link(L)
cam = bpy.data.objects.new("Kamera", bpy.data.cameras.new("Kamera")); sc.collection.objects.link(cam); sc.camera = cam
cam.data.clip_start, cam.data.clip_end = 1, 20000

def shot(fname, loc, target, lens=85, ortho=None, res=(1600, 1000)):
    sc.render.resolution_x, sc.render.resolution_y = res
    cam.location = loc
    cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    if ortho: cam.data.type = 'ORTHO'; cam.data.ortho_scale = ortho
    else: cam.data.type = 'PERSP'; cam.data.lens = lens
    sc.render.filepath = os.path.join(OUT, fname); bpy.ops.render.render(write_still=True)

def show(names, stand=False):
    for n, objs in PARTS.items():
        for o in objs: o.hide_render = not (n in names or (stand and n == STAND))

# ana acilar
show(NAMES)
shot("render_yan.png", (0, 600, 22), (0, 0, 22), ortho=180, res=(2000, 1000))
shot("render_sancak.png", (0, -600, 22), (0, 0, 22), ortho=180, res=(2000, 1000))
shot("render_on_capraz.png", (270, -190, 110), (2, 0, 14), lens=75)
shot("render_ust_capraz.png", (95, -300, 190), (0, 0, 10), lens=78)
shot("render_arka.png", (-280, -170, 115), (-4, 0, 14), lens=75)
shot("render_yakin_1.png", (165, -150, 100), (26, 0, 18), lens=130)
shot("render_yakin_2.png", (-190, 110, 120), (-42, 0, 18), lens=120)
shot("render_ust.png", (0, 0, 600), (0, 0, 0), ortho=180, res=(2000, 700))
show(NAMES, True)
shot("render_stand.png", (250, -285, 125), (0, 0, 8), lens=75)
shot("render_stand_on.png", (0, -600, 17), (0, 0, 17), ortho=185, res=(2000, 1000))
# parcalar ayrik
SOKETLI = {"3_kopru_blogu", "4_silah_istasyonu", "5_direk", "6_vinc"}   # alt yuzu kameraya cevrilir
for n, objs in PARTS.items():
    pts = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
    c = (Vector(map(min, zip(*pts))) + Vector(map(max, zip(*pts)))) / 2
    R = Matrix.Rotation(math.radians(-115 if n in SOKETLI else 0), 4, 'X')
    T = Matrix.Translation(c + Vector(PLACE["explode"].get(n, (0, 0, 0)))) @ R @ Matrix.Translation(-c)
    for o in objs: o.matrix_world = T
shot("render_parcalar.png", (300, -330, 210), (0, 0, 8), lens=62, res=(1800, 1400))
for objs in PARTS.values():
    for o in objs: o.matrix_world = Matrix()

# montaj: orta duzlemden yarim kesit, her parca ayri renk
show([])
RENKLER = [(0.55, 0.08, 0.05), (0.30, 0.33, 0.36), (0.05, 0.25, 0.55), (0.55, 0.38, 0.02), (0.06, 0.35, 0.10),
           (0.35, 0.08, 0.40), (0.80, 0.80, 0.78), (0.03, 0.03, 0.035)]
cut = [load(os.path.join(LAY, f"kesit__{n}.stl"), "kesit_" + n, mat("k_" + n, c, rough=0.9))
       for n, c in zip(NAMES + [STAND], RENKLER)]
shot("render_montaj.png", (0, -600, 16), (0, 0, 16), ortho=185, res=(2400, 1300))
for o in cut: bpy.data.objects.remove(o)
show(NAMES, True)
print("RENDER_OK")

for scr in bpy.data.screens:
    for area in scr.areas:
        for sp in area.spaces:
            if sp.type == 'VIEW_3D':
                sp.clip_start, sp.clip_end = 1, 20000
                sp.shading.type = 'SOLID'; sp.shading.color_type = 'MATERIAL'
                sp.region_3d.view_distance = 350
for objs in PARTS.values():
    for o in objs: o.hide_render = False
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, AD + ".blend"), compress=True)
if os.path.exists(os.path.join(OUT, AD + ".blend1")): os.remove(os.path.join(OUT, AD + ".blend1"))
shutil.rmtree(LAY, ignore_errors=True)
print("BITTI")
