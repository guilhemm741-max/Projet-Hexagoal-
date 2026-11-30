"""
Remodélisation d'un stade dans Blender à partir de son layout.json.

Produit :
  * un fichier .blend organisé : Stade > Tribune > Bloc > Rang > Siège
    (chaque siège est un objet individuel partageant le même maillage) ;
  * un GLB optimisé pour le web (structure fusionnée par tribune et par
    matériau, sièges exclus car rendus en instanciation côté web) ;
  * optionnellement, des nœuds « places » (empties) dans le GLB, porteurs des
    coordonnées exactes de chaque siège (extras glTF : seat = "T/B/R/N").

Le profil des gradins, les escaliers, vomitoires, toits et poteaux suivent
exactement src/stadium/profile.js et src/viewer/proceduralModel.js, si bien que
la caméra web est placée au millimètre près sur les sièges du modèle.

Utilisation (Blender 4.2+ / 5.x) :
  blender -b -P blender/build_stadium.py -- \
      --layout public/stadiums/gabarit-a/layout.json \
      --glb public/stadiums/gabarit-a/model.glb \
      --blend build/gabarit-a.blend \
      [--reference ancien_modele.glb] [--seat-nodes] [--no-seats]

Ou avec le module Python bpy :  python blender/build_stadium.py -- ...
"""

import argparse
import json
import math
import os
import sys
import tempfile

import bpy
import bmesh
import numpy as np
from mathutils import Matrix, Vector

SEAT_DEPTH_RATIO = 0.55
REAR_WALL = 0.3


# --------------------------------------------------------------------------
# Repères
# --------------------------------------------------------------------------

def web_to_blender(p):
    """Repère web/glTF (Y haut) -> Blender (Z haut). L'export glTF fait l'inverse."""
    return Vector((p[0], -p[2], p[1]))


def to_world(frame, u, v, h):
    o, n, t = frame["origin"], frame["n"], frame["t"]
    return web_to_blender((o[0] + t[0] * u + n[0] * v, o[1] + h, o[2] + t[2] * u + n[2] * v))


# --------------------------------------------------------------------------
# Profils (identiques à src/stadium/profile.js)
# --------------------------------------------------------------------------

def tier_profile(tier):
    rows = tier["rows"]
    first, last = rows[0], rows[-1]
    v_back = last["vFront"] + last["tread"]
    pts = []
    pts.append((first["vFront"], first["floor"] - tier["fasciaDepth"]) if tier["upper"] else (first["vFront"], 0.0))
    for i, r in enumerate(rows):
        pts.append((r["vFront"], r["floor"]))
        pts.append((r["vFront"] + r["tread"], r["floor"]))
        if i + 1 < len(rows):
            pts.append((r["vFront"] + r["tread"], rows[i + 1]["floor"]))
    pts.append((v_back, last["floor"] + tier["parapet"]))
    pts.append((v_back + REAR_WALL, last["floor"] + tier["parapet"]))
    if tier["upper"]:
        pts.append((v_back + REAR_WALL, last["floor"] - tier["slabThickness"]))
        for r in reversed(rows[:-1]):
            pts.append((r["vFront"] + r["tread"], r["floor"] - tier["slabThickness"]))
    else:
        pts.append((v_back + REAR_WALL, 0.0))
    out = []
    for p in pts:
        if not out or abs(out[-1][0] - p[0]) > 1e-6 or abs(out[-1][1] - p[1]) > 1e-6:
            out.append(p)
    return out


def underside_at(tier, v):
    rows = tier["rows"]
    if v <= rows[0]["vFront"]:
        return rows[0]["floor"] - tier["fasciaDepth"]
    for i, r in enumerate(rows):
        if v <= r["vFront"] + r["tread"]:
            prev_h = r["floor"] - tier["fasciaDepth"] if i == 0 else rows[i - 1]["floor"] - tier["slabThickness"]
            h = r["floor"] - tier["slabThickness"]
            return prev_h + (h - prev_h) * (v - r["vFront"]) / r["tread"]
    return rows[-1]["floor"] - tier["slabThickness"]


def roof_profile(roof):
    fv, fh, bv, bh, th = roof["frontV"], roof["frontH"], roof["backV"], roof["backH"], roof["thickness"]
    return [(fv, fh - 1.4), (fv, fh + 0.25), (bv, bh + 0.25), (bv, bh - th), (fv + 0.8, fh - th), (fv + 0.8, fh - 1.4)]


# --------------------------------------------------------------------------
# Construction de maillages (bmesh)
# --------------------------------------------------------------------------

class MeshBuilder:
    """Accumule de la géométrie par matériau puis crée un objet unique."""

    def __init__(self):
        self.bm = bmesh.new()
        self.mat_slots = []

    def _slot(self, mat):
        if mat not in self.mat_slots:
            self.mat_slots.append(mat)
        return self.mat_slots.index(mat)

    def extrude(self, frame, profile, length, mat):
        slot = self._slot(mat)
        a = [self.bm.verts.new(to_world(frame, -length / 2, v, h)) for v, h in profile]
        b = [self.bm.verts.new(to_world(frame, length / 2, v, h)) for v, h in profile]
        faces = [self.bm.faces.new(a), self.bm.faces.new(list(reversed(b)))]
        n = len(profile)
        for i in range(n):
            j = (i + 1) % n
            faces.append(self.bm.faces.new((a[i], a[j], b[j], b[i])))
        for f in faces:
            f.material_index = slot

    def box(self, frame, u0, u1, v0, v1, h0, h1, mat):
        slot = self._slot(mat)
        c = [to_world(frame, u, v, h) for h in (h0, h1) for v in (v0, v1) for u in (u0, u1)]
        vs = [self.bm.verts.new(p) for p in c]
        idx = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
        for q in idx:
            f = self.bm.faces.new([vs[i] for i in q])
            f.material_index = slot

    def cylinder(self, base, height, radius, mat, segments=12):
        slot = self._slot(mat)
        before = set(self.bm.faces)
        bmesh.ops.create_cone(self.bm, cap_ends=True, segments=segments, radius1=radius, radius2=radius,
                              depth=height, matrix=Matrix.Translation(base + Vector((0, 0, height / 2))))
        for f in set(self.bm.faces) - before:
            f.material_index = slot

    def build(self, name, collection, parent=None, props=None):
        if not self.bm.faces:
            self.bm.free()
            return None
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
        me = bpy.data.meshes.new(name)
        self.bm.to_mesh(me)
        self.bm.free()
        for m in self.mat_slots:
            me.materials.append(m)
        obj = bpy.data.objects.new(name, me)
        collection.objects.link(obj)
        if parent:
            obj.parent = parent
        for k, v in (props or {}).items():
            obj[k] = v
        return obj


# --------------------------------------------------------------------------
# Matériaux
# --------------------------------------------------------------------------

def principled(name, color, rough=0.8, metal=0.0, alpha=1.0, emission=None, strength=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    if alpha < 1.0:
        bsdf.inputs["Alpha"].default_value = alpha
        if hasattr(m, "surface_render_method"):
            m.surface_render_method = "BLENDED"
        else:
            m.blend_method = "BLEND"
    if emission:
        bsdf.inputs["Emission Color"].default_value = (*emission, 1.0)
        bsdf.inputs["Emission Strength"].default_value = strength
    return m


def hex_rgb(hexstr):
    hexstr = hexstr.lstrip("#")
    return tuple(int(hexstr[i:i + 2], 16) / 255 for i in (0, 2, 4))


def srgb(hexstr):
    hexstr = hexstr.lstrip("#")
    c = [int(hexstr[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


def make_materials():
    return {
        "concrete": principled("Beton", srgb("#b8b5ad"), 0.92),
        "stairs": principled("Escaliers", srgb("#d6d2c4"), 0.9),
        "vomitory": principled("Vomitoire", srgb("#1b1c1f"), 1.0),
        "roof": principled("Toiture", srgb("#e4e7ea"), 0.55, 0.35),
        "steel": principled("Acier", srgb("#d0d4d8"), 0.4, 0.6),
        "glass": principled("Verre", srgb("#9fc3d8"), 0.05, 0.1, alpha=0.28),
        "facade": principled("Facade", srgb("#5c6670"), 0.8),
        "ground": principled("Sol", srgb("#3d4a3a"), 1.0),
        "white": principled("Blanc", (1, 1, 1), 0.4),
        "boards": principled("Panneaux_LED", srgb("#0b3d91"), 0.5, emission=srgb("#0b3d91"), strength=1.5),
        "light": principled("Projecteurs", (1, 1, 1), 0.3, emission=(1, 0.96, 0.85), strength=4.0),
    }


def pitch_image(layout, ppm=12):
    """Texture de pelouse (bandes de tonte + tracés) générée en numpy."""
    P = layout["pitch"]
    L, W = P["length"], P["width"]
    re, rs = P["runoff"]["ends"], P["runoff"]["sides"]
    TL, TW = L + 2 * re, W + 2 * rs
    w, h = int(TL * ppm), int(TW * ppm)
    xs = (np.arange(w) + 0.5) / ppm - re           # mètres depuis la ligne de but gauche
    ys = (np.arange(h) + 0.5) / ppm - rs           # mètres depuis la ligne de touche
    X, Y = np.meshgrid(xs, ys)
    img = np.zeros((h, w, 4), dtype=np.float32)
    img[..., 3] = 1
    # Image 8 bits sRGB : valeurs non linéarisées
    base = np.array(hex_rgb("#2f7a35"))
    a, b = np.array(hex_rgb("#3a8c3f")), np.array(hex_rgb("#2f7d36"))
    img[..., :3] = base
    stripe = np.floor(X / (L / 18)).astype(int) % 2
    inside = (X >= 0) & (X <= L)
    img[inside & (stripe == 0), :3] = a
    img[inside & (stripe == 1), :3] = b
    lw = 0.06
    line = np.zeros_like(X, dtype=bool)

    def seg_h(y, x0, x1):
        return (np.abs(Y - y) < lw) & (X >= x0 - lw) & (X <= x1 + lw)

    def seg_v(x, y0, y1):
        return (np.abs(X - x) < lw) & (Y >= y0 - lw) & (Y <= y1 + lw)

    def rect(x0, y0, x1, y1):
        return seg_h(y0, x0, x1) | seg_h(y1, x0, x1) | seg_v(x0, y0, y1) | seg_v(x1, y0, y1)

    def circle(cx, cy, r, mask=None):
        d = np.abs(np.hypot(X - cx, Y - cy) - r) < lw
        return d & mask if mask is not None else d

    line |= rect(0, 0, L, W)
    line |= seg_v(L / 2, 0, W)
    line |= circle(L / 2, W / 2, 9.15)
    line |= np.hypot(X - L / 2, Y - W / 2) < 0.2
    for side in (0, 1):
        x_pen = L - 16.5 if side else 0
        line |= rect(x_pen, W / 2 - 20.16, x_pen + 16.5, W / 2 + 20.16)
        x_goal = L - 5.5 if side else 0
        line |= rect(x_goal, W / 2 - 9.16, x_goal + 5.5, W / 2 + 9.16)
        spot = L - 11 if side else 11
        line |= np.hypot(X - spot, Y - W / 2) < 0.2
        arc_mask = (X < L - 16.5) if side else (X > 16.5)
        line |= circle(spot, W / 2, 9.15, arc_mask)
    for cx in (0, L):
        for cy in (0, W):
            line |= circle(cx, cy, 1.0, (X >= 0) & (X <= L) & (Y >= 0) & (Y <= W))
    img[line, :3] = 1.0
    # Blender stocke les pixels de bas en haut
    img = img[::-1]
    im = bpy.data.images.new("Pelouse", w, h, alpha=False)
    im.pixels.foreach_set(img.ravel())
    path = os.path.join(tempfile.gettempdir(), f"pelouse_{layout['id']}.png")
    im.filepath_raw = path
    im.file_format = "PNG"
    im.save()
    im.reload()
    return im, TL, TW


def pitch_material(img):
    m = bpy.data.materials.new("Pelouse")
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Roughness"].default_value = 0.95
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    return m


# --------------------------------------------------------------------------
# Stade
# --------------------------------------------------------------------------

def new_collection(name, parent):
    c = bpy.data.collections.new(name)
    parent.children.link(c)
    return c


def new_empty(name, collection, parent=None, props=None, location=None):
    e = bpy.data.objects.new(name, None)
    e.empty_display_size = 0.3
    collection.objects.link(e)
    if parent:
        e.parent = parent
    if location is not None:
        e.location = location
    for k, v in (props or {}).items():
        e[k] = v
    return e


def chair_mesh():
    """Siège modélisé (assise, dossier incliné, pied), origine = dessus du coussin, regard vers +Y local."""
    bm = bmesh.new()

    def cube(sx, sy, sz, cx, cy, cz, tilt=0.0):
        m = Matrix.Translation((cx, cy, cz)) @ Matrix.Rotation(tilt, 4, "X") @ Matrix.Diagonal((sx, sy, sz, 1))
        bmesh.ops.create_cube(bm, size=1.0, matrix=m)

    cube(0.44, 0.42, 0.06, 0, 0.03, -0.03)          # assise
    cube(0.44, 0.05, 0.42, 0, -0.19, 0.21, -0.12)   # dossier
    cube(0.08, 0.28, 0.39, 0, -0.02, -0.255)        # pied
    me = bpy.data.meshes.new("Siege")
    bm.to_mesh(me)
    bm.free()
    return me


def build_tribune(t, mats, root_col, stade_empty, seat_mode, chair, seat_mats):
    col = new_collection(f"Tribune_{t['id']}", root_col)
    trib = new_empty(f"Tribune_{t['id']}", col, stade_empty, {"tribune": t["id"], "kind": "tribune", "name_fr": t["name"]})
    frame = t["frame"]
    stand = MeshBuilder()
    stairs = MeshBuilder()
    vom = MeshBuilder()
    glass = MeshBuilder()
    max_back, top_h = 0.0, 0.0
    length = t.get("length") or t["tiers"][0]["length"]

    for ti, tier in enumerate(t["tiers"]):
        stand.extrude(frame, tier_profile(tier), tier["length"], mats["concrete"])
        last = tier["rows"][-1]
        max_back = max(max_back, tier["vBack"] + REAR_WALL)
        top_h = max(top_h, last["floor"] + tier["parapet"])
        rows = tier["rows"]
        for a0, a1 in tier["aisles"]:
            for i, r in enumerate(rows[:-1]):
                mid = r["floor"] + (rows[i + 1]["floor"] - r["floor"]) / 2
                stairs.box(frame, a0 + 0.05, a1 - 0.05, r["vFront"] + r["tread"] / 2, r["vFront"] + r["tread"], r["floor"], mid, mats["stairs"])
        for vo in tier["vomitories"]:
            rf, rt = rows[vo["fromRow"]], rows[vo["toRow"]]
            v0, v1 = rf["vFront"], rt["vFront"] + rt["tread"]
            vom.box(frame, vo["u0"], vo["u1"], v0, v1, rf["floor"] - 0.3, rt["floor"] + 0.04, mats["vomitory"])
            for ri in range(vo["fromRow"], vo["toRow"] + 1):
                r = rows[ri]
                top = r["floor"] + 0.9
                stand.box(frame, vo["u0"] - 0.15, vo["u0"], r["vFront"], r["vFront"] + r["tread"], rf["floor"] - 0.3, top, mats["concrete"])
                stand.box(frame, vo["u1"], vo["u1"] + 0.15, r["vFront"], r["vFront"] + r["tread"], rf["floor"] - 0.3, top, mats["concrete"])
            stand.box(frame, vo["u0"] - 0.15, vo["u1"] + 0.15, v1 - 0.2, v1, rt["floor"] + 0.04, rt["floor"] + 0.9, mats["concrete"])
        if tier["upper"]:
            f = rows[0]
            glass.box(frame, -tier["length"] / 2, tier["length"] / 2, f["vFront"] - 0.03, f["vFront"] + 0.03, f["floor"], f["floor"] + 1.05, mats["glass"])
        above = t["tiers"][ti + 1] if ti + 1 < len(t["tiers"]) else None
        if tier.get("boxes") and above:
            v = tier["vBack"] + REAR_WALL
            h0 = last["floor"] + tier["parapet"]
            h1 = underside_at(above, v)
            if h1 - h0 > 1:
                glass.box(frame, -tier["length"] / 2, tier["length"] / 2, v, v + 0.1, h0, h1, mats["glass"])
                stand.box(frame, -tier["length"] / 2, tier["length"] / 2, v + 4, v + 4.2, h0 - 0.2, h1, mats["facade"])

    props = {"tribune": t["id"]}
    stand.build(f"Gradins_{t['id']}", col, trib, {**props, "kind": "stand"})
    stairs.build(f"Escaliers_{t['id']}", col, trib, {**props, "kind": "stand"})
    vom.build(f"Vomitoires_{t['id']}", col, trib, {**props, "kind": "stand"})
    glass.build(f"Vitrages_{t['id']}", col, trib, {**props, "kind": "glass"})

    roof = t.get("roof")
    if roof:
        rb = MeshBuilder()
        rb.extrude(frame, roof_profile(roof), length + 1, mats["roof"])
        rb.build(f"Toit_{t['id']}", col, trib, {**props, "kind": "roof"})
        cb = MeshBuilder()
        for c in roof["columns"]:
            cb.cylinder(to_world(frame, c["u"], c["v"], c["h0"]), c["h1"] - c["h0"], roof["columnRadius"], mats["steel"])
        cb.build(f"Poteaux_{t['id']}", col, trib, {**props, "kind": "column"})
        top_h = max(top_h, roof["backH"])
        max_back = max(max_back, roof["backV"])
    fb = MeshBuilder()
    fb.box(frame, -length / 2, length / 2, max_back + 0.3, max_back + 0.7, 0, top_h + 0.3, mats["facade"])
    fb.build(f"Facade_{t['id']}", col, trib, {**props, "kind": "stand"})

    # Hiérarchie Bloc > Rang > Siège
    seat_count = 0
    if seat_mode != "none":
        seats_col = new_collection(f"Sieges_{t['id']}", col)
        seats_col["seats"] = True
        # En Blender (Z haut), le regard +Y local du siège doit pointer vers le terrain
        f_b = web_to_blender(frame["facing"])
        rot_z = math.atan2(-f_b.x, f_b.y)
        color = t.get("color", "#1f4fa3")
        if color not in seat_mats:
            seat_mats[color] = principled(f"Siege_{t['id']}", srgb(color), 0.6)
        mat = seat_mats[color]
        for b in t["blocks"]:
            be = new_empty(f"Bloc_{b['id']}", seats_col, trib, {"tribune": t["id"], "block": b["id"], "kind": "block"})
            for r in b["rows"]:
                re_ = new_empty(f"Rang_{b['id']}_{r['label']}", seats_col, be, {"tribune": t["id"], "block": b["id"], "row": r["label"], "kind": "row"})
                for s in r["seats"]:
                    key = f"{t['id']}/{b['id']}/{r['label']}/{s['n']}"
                    o = bpy.data.objects.new(f"Siege_{b['id']}_{r['label']}_{s['n']}", chair)
                    o.location = web_to_blender(s["p"])
                    o.rotation_euler = (0, 0, rot_z)
                    o.parent = re_
                    o["seat"] = key
                    seats_col.objects.link(o)
                    o.material_slots[0].link = "OBJECT"
                    o.material_slots[0].material = mat
                    seat_count += 1
    return trib, seat_count


def build_surroundings(layout, mats, col, root):
    P = layout["pitch"]
    L, W = P["length"], P["width"]
    re, rs = P["runoff"]["ends"], P["runoff"]["sides"]
    img, TL, TW = pitch_image(layout)
    bpy.ops.mesh.primitive_plane_add(size=1)
    pitch = bpy.context.active_object
    pitch.name = "Pelouse"
    pitch.scale = (TL, TW, 1)
    pitch.data.materials.append(pitch_material(img))
    for c in pitch.users_collection:
        c.objects.unlink(pitch)
    col.objects.link(pitch)
    pitch.parent = root
    pitch["kind"] = "pitch"

    gb = MeshBuilder()
    bm = gb.bm
    bmesh.ops.create_circle(bm, cap_ends=True, segments=64, radius=1500, matrix=Matrix.Translation((0, 0, -0.15)))
    for f in bm.faces:
        f.material_index = gb._slot(mats["ground"])
    gb.build("Sol", col, root, {"kind": "ground"})

    if layout.get("boards", True):
        bb = MeshBuilder()
        dz = W / 2 + min(4, rs - 1.5)
        dx = L / 2 + min(4.5, re - 1.5)
        def board(x0, x1, z0, z1):
            # boîtes en coordonnées web directes (x, z)
            bb.box({"origin": [0, 0, 0], "n": [1, 0, 0], "t": [0, 0, 1]}, z0, z1, x0, x1, 0, 0.9, mats["boards"])
        board(-L * 0.45, L * 0.45, dz - 0.075, dz + 0.075)
        board(-L * 0.45, L * 0.45, -dz - 0.075, -dz + 0.075)
        board(dx - 0.075, dx + 0.075, -W * 0.35, W * 0.35)
        board(-dx - 0.075, -dx + 0.075, -W * 0.35, W * 0.35)
        bb.build("Panneaux", col, root, {"kind": "boards"})

    gl = MeshBuilder()
    for s in (-1, 1):
        x = s * L / 2
        for z in (-3.66, 3.66):
            gl.cylinder(web_to_blender((x, 0, z)), 2.44, 0.06, mats["white"], 10)
        gl.box({"origin": [x, 0, 0], "n": [1, 0, 0], "t": [0, 0, 1]}, -3.72, 3.72, -0.06, 0.06, 2.38, 2.5, mats["white"])
    gl.build("Buts", col, root, {"kind": "goal"})

    if layout.get("floodlights", True):
        ml = MeshBuilder()
        for sx in (-1, 1):
            for sz in (-1, 1):
                x = sx * (L / 2 + re + 24)
                z = sz * (W / 2 + rs + 24)
                ml.cylinder(web_to_blender((x, 0, z)), 48, 0.7, mats["steel"], 10)
                ml.box({"origin": [x, 0, z], "n": [1, 0, 0], "t": [0, 0, 1]}, -4, 4, -0.5, 0.5, 47.5, 52.5, mats["light"])
        ml.build("Pylones", col, root, {"kind": "mast"})


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def import_reference(path, col):
    """Importe l'ancien modèle du site comme référence de remodélisation (non exporté)."""
    before = set(bpy.data.objects)
    ext = os.path.splitext(path)[1].lower()
    if ext in (".glb", ".gltf"):
        bpy.ops.import_scene.gltf(filepath=path)
    elif ext == ".fbx":
        bpy.ops.import_scene.fbx(filepath=path)
    elif ext == ".obj":
        bpy.ops.wm.obj_import(filepath=path)
    else:
        raise SystemExit(f"Format de référence non géré : {ext}")
    for o in set(bpy.data.objects) - before:
        for c in o.users_collection:
            c.objects.unlink(o)
        col.objects.link(o)
        o.display_type = "WIRE"
    col.hide_render = True


def export_glb(path, root_col, seat_nodes, layout):
    bpy.ops.object.select_all(action="DESELECT")
    exported = []
    for o in root_col.all_objects:
        in_seats = any(c.get("seats") for c in o.users_collection)
        if not in_seats or (seat_nodes and o.type == "EMPTY"):
            exported.append(o)
    node_col = None
    if seat_nodes:
        # Nœuds de places légers (empties) portant la clé, à la place des maillages de sièges
        node_col = bpy.data.collections.new("_NoeudsPlaces")
        bpy.context.scene.collection.children.link(node_col)
        for o in root_col.all_objects:
            if o.get("seat") and o.type == "MESH":
                e = bpy.data.objects.new(f"Place_{o['seat'].replace('/', '_')}", None)
                e["seat"] = o["seat"]
                node_col.objects.link(e)
                e.parent = o.parent
                e.matrix_parent_inverse = o.matrix_parent_inverse.copy()
                e.location = o.location
                exported.append(e)
    for o in exported:
        o.select_set(True)
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    kwargs = dict(filepath=path, export_format="GLB", use_selection=True, export_extras=True,
                  export_yup=True, export_apply=True, export_lights=False, export_cameras=False)
    try:
        bpy.ops.export_scene.gltf(**kwargs, export_image_format="WEBP")
    except TypeError:
        bpy.ops.export_scene.gltf(**kwargs)
    if node_col:
        for o in list(node_col.objects):
            bpy.data.objects.remove(o)
        bpy.data.collections.remove(node_col)


def setup_render_scene(layout):
    scn = bpy.context.scene
    sun = bpy.data.lights.new("Soleil", "SUN")
    sun.energy = 4
    so = bpy.data.objects.new("Soleil", sun)
    so.rotation_euler = (math.radians(50), 0, math.radians(-35))
    scn.collection.objects.link(so)
    if scn.world is None:
        scn.world = bpy.data.worlds.new("Monde")
    scn.world.color = (0.55, 0.7, 0.85)


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--layout", required=True)
    ap.add_argument("--glb")
    ap.add_argument("--blend")
    ap.add_argument("--reference", help="ancien modèle du site (glb/gltf/fbx/obj) importé en référence")
    ap.add_argument("--seat-nodes", action="store_true", help="exporte un nœud par place dans le GLB")
    ap.add_argument("--no-seats", action="store_true", help="ne crée pas les objets sièges dans le .blend")
    args = ap.parse_args(argv)

    with open(args.layout, encoding="utf-8") as fh:
        layout = json.load(fh)

    clear_scene()
    scene_col = bpy.context.scene.collection
    root_col = new_collection(f"Stade_{layout['id']}", scene_col)
    stade = new_empty(f"Stade_{layout['id']}", root_col, None, {"kind": "stadium", "stadium": layout["id"]})
    mats = make_materials()
    abords = new_collection("Abords", root_col)
    build_surroundings(layout, mats, abords, stade)

    chair = chair_mesh()
    chair.materials.append(principled("Siege", srgb("#1f4fa3"), 0.6))
    seat_mode = "none" if args.no_seats else "mesh"
    seat_mats = {}
    total = 0
    for t in layout["tribunes"]:
        if not t.get("tiers"):
            continue
        _, n = build_tribune(t, mats, root_col, stade, seat_mode, chair, seat_mats)
        total += n
        print(f"  tribune {t['id']}: {n} sièges")

    if args.reference:
        import_reference(args.reference, new_collection("Reference_ancien_modele", scene_col))
    setup_render_scene(layout)

    if args.glb:
        export_glb(args.glb, root_col, args.seat_nodes, layout)
        print(f"GLB exporté : {args.glb} ({os.path.getsize(args.glb) / 1e6:.2f} Mo)")
    if args.blend:
        os.makedirs(os.path.dirname(os.path.abspath(args.blend)), exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(args.blend), compress=True)
        print(f".blend enregistré : {args.blend}")
    print(f"Stade {layout['id']} : {total} sièges modélisés")


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    main(argv)
