"""
Vue depuis la place (billetterie) : une caméra par siège, à hauteur des yeux d'un spectateur assis.

Hiérarchie : Tribune → Bloc → Rang → Siège, clé « TRIB/BLOC/RANG/N » (ex. « GAN/G7/20/15 »).
Les coordonnées viennent de layout.json (repère web : x, y = hauteur de l'assise, z) ; Blender = (x, -z, y).

Utilisé :
  * par blender/real_stadium.py (rendus « --views ») ;
  * dans le fichier .blend, par le panneau « Billetterie » (barre latérale N de la vue 3D),
    via le bloc texte « billetterie_ui.py » enregistré comme module.
"""
import json
import math

try:
    import bpy
    from mathutils import Vector
except ImportError:  # utilisable hors Blender pour les calculs
    bpy = None
    Vector = None

FOCAL_MM = 24.0       # objectif « œil humain » plein format : ~74° horizontal, sans déformation grand-angle
SENSOR_MM = 36.0
EYE_BACK = 0.08       # la tête est un peu en arrière du centre de l'assise
LIFT_DEG = 5.0        # on relève légèrement le regard : terrain dans les 2/3 bas, tribune d'en face visible
COLLECTION = "Cameras_Places"


def seat_key(t, b, r, s):
    return f"{t['id']}/{b['id']}/{r['label']}/{s['n']}"


def iter_seats(layout):
    for t in layout["tribunes"]:
        for b in t["blocks"]:
            for r in b["rows"]:
                for s in r["seats"]:
                    yield t, b, r, s


def find_seat(layout, key):
    for t, b, r, s in iter_seats(layout):
        if seat_key(t, b, r, s) == key:
            return t, b, r, s
    return None


def eye_and_target(layout, seat):
    """Œil (repère web) d'un spectateur assis et point visé sur le terrain."""
    x, y, z = seat["p"]
    yaw = seat.get("y", 0.0)
    fx, fz = math.sin(yaw), math.cos(yaw)           # direction vers le terrain
    eye_h = (layout.get("eye") or {}).get("eyeAboveSeat", 0.75)
    eye = (x - fx * EYE_BACK, y + eye_h, z - fz * EYE_BACK)
    # visée : centre du terrain ramené vers la place (on regarde « son » côté du terrain, pas le rond central absolu)
    L = layout["pitch"]["length"] / 2
    W = layout["pitch"]["width"] / 2
    tx = max(-L * 0.6, min(L * 0.6, x * 0.3))
    tz = max(-W * 0.4, min(W * 0.4, z * 0.15))
    return eye, (tx, 0.0, tz)


def camera_rotation(eye_b, target_b):
    """Rotation Blender : regard vers la cible, relevé de LIFT_DEG, horizon droit (pas de roulis)."""
    d = target_b - eye_b
    yaw = math.atan2(d.y, d.x)
    pitch = math.atan2(d.z, math.hypot(d.x, d.y)) + math.radians(LIFT_DEG)
    # caméra Blender : X = 90° + inclinaison, Z = cap
    return (math.pi / 2 + pitch, 0.0, yaw - math.pi / 2)


def wb(x, y, z):
    return Vector((x, -z, y))


def seat_camera(layout, key, focal=FOCAL_MM, collection=None):
    """Crée (ou met à jour) la caméra propre à ce siège et la rend active. Renvoie l'objet caméra."""
    hit = find_seat(layout, key)
    if not hit:
        raise KeyError(f"Place inconnue : {key}")
    t, b, r, s = hit
    eye, tgt = eye_and_target(layout, s)
    eb, tb = wb(*eye), wb(*tgt)
    name = "Place " + key.replace("/", " · ")
    col = collection or bpy.data.collections.get(COLLECTION)
    if col is None:
        col = bpy.data.collections.new(COLLECTION)
        bpy.context.scene.collection.children.link(col)
    cam = bpy.data.objects.get(name)
    if cam is None:
        cd = bpy.data.cameras.new(name)
        cam = bpy.data.objects.new(name, cd)
        col.objects.link(cam)
    cd = cam.data
    cd.lens = focal
    cd.sensor_width = SENSOR_MM
    cd.sensor_fit = "HORIZONTAL"
    cd.clip_start = 0.1
    cd.clip_end = 2000
    cd.dof.use_dof = False            # vue nette partout : on doit lire la scène, pas un effet de photo
    cam.location = eb
    cam.rotation_euler = camera_rotation(eb, tb)
    cam["place"] = key
    cam["tribune"], cam["bloc"], cam["rang"], cam["siege"] = t["name"], b["id"], r["label"], s["n"]
    cam["distance_pelouse_m"] = round(distance_to_pitch(layout, s), 1)
    cam["hauteur_oeil_m"] = round(eye[1], 2)
    bpy.context.scene.camera = cam
    return cam


def distance_to_pitch(layout, seat):
    x, _, z = seat["p"]
    L = layout["pitch"]["length"] / 2
    W = layout["pitch"]["width"] / 2
    dx, dz = max(0.0, abs(x) - L), max(0.0, abs(z) - W)
    return math.hypot(dx, dz)


def compact_index(layout):
    """Index compact Tribune → Bloc → Rang → [n, x, y, z, yaw] (stocké dans le .blend pour le panneau)."""
    out = {"eye": layout.get("eye"), "pitch": layout["pitch"], "tribunes": []}
    for t in layout["tribunes"]:
        tt = {"id": t["id"], "name": t["name"], "blocks": []}
        for b in t["blocks"]:
            tt["blocks"].append({"id": b["id"], "rows": [
                {"label": r["label"], "seats": [[s["n"], *s["p"], s.get("y", 0.0)] for s in r["seats"]]}
                for r in b["rows"]]})
        out["tribunes"].append(tt)
    return out


def expand_index(ix):
    """Remet l'index compact au format layout (pour réutiliser seat_camera)."""
    return {"eye": ix["eye"], "pitch": ix["pitch"], "tribunes": [
        {"id": t["id"], "name": t["name"], "blocks": [
            {"id": b["id"], "rows": [
                {"label": r["label"], "seats": [{"n": s[0], "p": s[1:4], "y": s[4]} for s in r["seats"]]}
                for r in b["rows"]]} for b in t["blocks"]]} for t in ix["tribunes"]]}


UI_SOURCE = r'''
# Panneau « Billetterie » : choisir Tribune → Bloc → Rang → Siège, puis « Voir depuis la place ».
# Les sièges sont lus dans le bloc texte « billetterie_places.json ». Une caméra est créée par place choisie.
import bpy, json, math
from mathutils import Vector

_IX = {}

def ix():
    if not _IX:
        txt = bpy.data.texts.get("billetterie_places.json")
        if txt:
            _IX.update(json.loads(txt.as_string()))
    return _IX

def _tribs(self, ctx):
    return [(t["id"], f'{t["id"]} – {t["name"]}', "") for t in ix().get("tribunes", [])] or [("-", "-", "")]

def _trib(props):
    return next((t for t in ix().get("tribunes", []) if t["id"] == props.tribune), None)

def _blocks(self, ctx):
    t = _trib(ctx.scene.billetterie)
    return [(b["id"], b["id"], "") for b in t["blocks"]] if t else [("-", "-", "")]

def _block(props):
    t = _trib(props)
    return next((b for b in t["blocks"] if b["id"] == props.bloc), None) if t else None

def _rows(self, ctx):
    b = _block(ctx.scene.billetterie)
    return [(r["label"], f'Rang {r["label"]}', "") for r in b["rows"]] if b else [("-", "-", "")]

def _row(props):
    b = _block(props)
    return next((r for r in b["rows"] if r["label"] == props.rang), None) if b else None

def _seats(self, ctx):
    r = _row(ctx.scene.billetterie)
    return [(str(s[0]), f"Siège {s[0]}", "") for s in r["seats"]] if r else [("-", "-", "")]

class BilletterieProps(bpy.types.PropertyGroup):
    tribune: bpy.props.EnumProperty(name="Tribune", items=_tribs)
    bloc: bpy.props.EnumProperty(name="Bloc", items=_blocks)
    rang: bpy.props.EnumProperty(name="Rang", items=_rows)
    siege: bpy.props.EnumProperty(name="Siège", items=_seats)

def _layout_for(props):
    t, b, r = _trib(props), _block(props), _row(props)
    s = next(s for s in r["seats"] if str(s[0]) == props.siege)
    lay = {"eye": ix()["eye"], "pitch": ix()["pitch"], "tribunes": [{"id": t["id"], "name": t["name"], "blocks": [
        {"id": b["id"], "rows": [{"label": r["label"], "seats": [{"n": s[0], "p": s[1:4], "y": s[4]}]}]}]}]}
    return lay, f'{t["id"]}/{b["id"]}/{r["label"]}/{s[0]}'

class BILLETTERIE_OT_voir(bpy.types.Operator):
    bl_idname = "billetterie.voir_place"
    bl_label = "Voir depuis la place"
    bl_description = "Crée la caméra de cette place (œil assis, regard vers le terrain) et l'active"
    def execute(self, ctx):
        import seat_cameras_embedded as sc
        lay, key = _layout_for(ctx.scene.billetterie)
        cam = sc.seat_camera(lay, key)
        for area in ctx.screen.areas:
            if area.type == "VIEW_3D":
                area.spaces.active.region_3d.view_perspective = "CAMERA"
        self.report({"INFO"}, f"{key} : {cam['distance_pelouse_m']} m de la pelouse, œil à {cam['hauteur_oeil_m']} m")
        return {"FINISHED"}

class BILLETTERIE_OT_rendre(bpy.types.Operator):
    bl_idname = "billetterie.rendre_place"
    bl_label = "Rendre la vue"
    def execute(self, ctx):
        bpy.ops.billetterie.voir_place()
        bpy.ops.render.render("INVOKE_DEFAULT")
        return {"FINISHED"}

class BILLETTERIE_PT_panel(bpy.types.Panel):
    bl_label = "Billetterie – vue depuis la place"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Billetterie"
    def draw(self, ctx):
        p = ctx.scene.billetterie
        col = self.layout.column()
        for f in ("tribune", "bloc", "rang", "siege"):
            col.prop(p, f)
        col.operator("billetterie.voir_place", icon="CAMERA_DATA")
        col.operator("billetterie.rendre_place", icon="RENDER_STILL")

CLASSES = (BilletterieProps, BILLETTERIE_OT_voir, BILLETTERIE_OT_rendre, BILLETTERIE_PT_panel)

def register():
    import sys, types
    if "seat_cameras_embedded" not in sys.modules:
        m = types.ModuleType("seat_cameras_embedded")
        exec(bpy.data.texts["seat_cameras.py"].as_string(), m.__dict__)
        sys.modules["seat_cameras_embedded"] = m
    for c in CLASSES:
        try:
            bpy.utils.register_class(c)
        except ValueError:
            pass
    bpy.types.Scene.billetterie = bpy.props.PointerProperty(type=BilletterieProps)

register()
'''


def embed_ui(layout, module_path):
    """Range dans le .blend : l'index des places, ce module et le panneau (enregistré à l'ouverture)."""
    for name in ("billetterie_places.json", "seat_cameras.py", "billetterie_ui.py"):
        old = bpy.data.texts.get(name)
        if old:
            bpy.data.texts.remove(old)
    bpy.data.texts.new("billetterie_places.json").write(json.dumps(compact_index(layout), separators=(",", ":")))
    bpy.data.texts.new("seat_cameras.py").write(open(module_path, encoding="utf-8").read())
    ui = bpy.data.texts.new("billetterie_ui.py")
    ui.write(UI_SOURCE)
    ui.use_module = True   # s'exécute à l'ouverture si les scripts sont autorisés (sinon : Texte ▸ Exécuter)
