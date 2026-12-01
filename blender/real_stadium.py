"""
Reconstitution d'un stade réel dans Blender à partir de son layout.json v2
(calculé par src/stadium/bowl.js à partir de stadium.config.json).

Deux usages :
  * export web   : GLB optimisé (structure, sans sièges ni public) ;
  * rendu photo  : sièges et public instanciés (Geometry Nodes), ciel physique,
                   soleil à la position réelle (orientation du stade, date, heure),
                   Cycles + débruitage, caméra à hauteur d'yeux depuis une place.

  python blender/real_stadium.py -- --layout public/stadiums/psg/layout.json \
      [--glb public/stadiums/psg/model.glb] [--blend out.blend] \
      [--render out.png --seat "B/B12/F/14" --samples 96 --res 1600x900]
"""
import argparse
import colorsys
import json
import math
import os
import random
import sys
import tempfile

import bpy  # noqa: I001 (bpy doit être importé avant bmesh)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import seat_cameras as sc  # noqa: E402
import bmesh
import numpy as np
from mathutils import Matrix, Vector

UP = Vector((0, 0, 1))


# ---------------------------------------------------------------- repères ---

def wb(x, y, z):
    """Web/glTF (Y haut, Z sud) -> Blender (Z haut)."""
    return Vector((x, -z, y))


def piece_at(p, t, v):
    if p["type"] == "line":
        a, b, n = p["a"], p["b"], p["n"]
        return (a[0] + (b[0] - a[0]) * t + n[0] * v, a[1] + (b[1] - a[1]) * t + n[1] * v), n
    th = math.radians(p["from"] + (p["to"] - p["from"]) * t)
    d = (math.cos(th), math.sin(th))
    rr = max(0.0, p["r"] + v)
    return (p["c"][0] + d[0] * rr, p["c"][1] + d[1] * rr), d


def piece_len(p, v=0.0):
    if p["type"] == "line":
        return math.hypot(p["b"][0] - p["a"][0], p["b"][1] - p["a"][1])
    return abs(math.radians(p["to"] - p["from"])) * max(0.0, p["r"] + v)


def piece_steps(p, fine=False):
    if p["type"] == "line":
        if not fine:
            return [0.0, 1.0]
        n = max(2, int(piece_len(p) / 2.0))
        return [i / n for i in range(n + 1)]
    n = max(2, int(abs(p["to"] - p["from"]) / (1.0 if fine else 4)) + 1)
    return [i / n for i in range(n + 1)]


ROOF_WARP = None  # (roof, bv) : pendant la construction d'un toit à ouverture ovale, v est recalé sur l'ellipse


def opening_v(op, p, t):
    """Distance v (le long de la normale du contour) jusqu'à l'ouverture super-elliptique du toit."""
    (x0, z0), _ = piece_at(p, t, 0.0)
    (x1, z1), _ = piece_at(p, t, 1.0)
    nx, nz = x1 - x0, z1 - z0
    a, b = op["semi"]
    e = op.get("exp", 2.0)
    f = lambda s_: (abs(x0 + s_ * nx) / a) ** e + (abs(z0 + s_ * nz) / b) ** e - 1
    lo, hi = -60.0, 60.0
    if f(lo) > 0:
        return lo
    for _ in range(40):
        m = (lo + hi) / 2
        if f(m) < 0:
            lo = m
        else:
            hi = m
    return (lo + hi) / 2


def P(p, t, v, h):
    if ROOF_WARP is not None:
        roof, bv = ROOF_WARP
        fv0 = roof["frontV"]
        if v < bv:
            ve = opening_v(roof["opening"], p, t)
            v = ve + (v - fv0) * (bv - ve) / ((bv - fv0) or 1) if v >= fv0 else ve + (v - fv0)
    (x, z), _ = piece_at(p, t, v)
    return wb(x, h, z)


# ------------------------------------------------------- profils (v, h) -----

def tier_profile(tier):
    rows = tier["rows"]
    first, last = rows[0], rows[-1]
    vb = last["vFront"] + last["tread"]
    pts = [(first["vFront"], first["floor"] - tier["fasciaDepth"]) if tier["upper"] else (first["vFront"], 0.0)]
    for i, r in enumerate(rows):
        pts.append((r["vFront"], r["floor"]))
        pts.append((r["vFront"] + r["tread"], r["floor"]))
        if i + 1 < len(rows):
            pts.append((r["vFront"] + r["tread"], rows[i + 1]["floor"]))
    pts += [(vb, last["floor"] + tier["parapet"]), (vb + 0.3, last["floor"] + tier["parapet"])]
    if tier["upper"]:
        pts.append((vb + 0.3, last["floor"] - tier["slabThickness"]))
        for r in reversed(rows[:-1]):
            pts.append((r["vFront"] + r["tread"], r["floor"] - tier["slabThickness"]))
    else:
        pts.append((vb + 0.3, 0.0))
    out = []
    for q in pts:
        if not out or abs(out[-1][0] - q[0]) > 1e-6 or abs(out[-1][1] - q[1]) > 1e-6:
            out.append(q)
    return out


def floor_at(rows, v):
    h = None
    for r in rows:
        if v >= r["vFront"] - 1e-6:
            h = r["floor"]
    return h


# ------------------------------------------------------------ maillages -----

class MB:
    def __init__(self):
        self.bm = bmesh.new()
        self.uv = self.bm.loops.layers.uv.new("UVMap")
        self.mats = []

    def slot(self, m):
        if m not in self.mats:
            self.mats.append(m)
        return self.mats.index(m)

    def face(self, vs, m, uvs=None):
        try:
            f = self.bm.faces.new(vs)
        except ValueError:
            return None
        f.material_index = self.slot(m)
        if uvs:
            for loop, uv in zip(f.loops, uvs):
                loop[self.uv].uv = uv
        else:
            for loop in f.loops:
                co = loop.vert.co
                loop[self.uv].uv = (co.x * 0.25 + co.y * 0.25, co.z * 0.25)
        return f

    def sweep(self, pieces, profile, m, hfun=None, caps=True):
        """Balaye un profil (v,h) le long d'une suite de pièces du contour."""
        total = sum(piece_len(p) for p in pieces) or 1
        acc = 0.0
        for p in pieces:
            secs = []
            for t in piece_steps(p, fine=hfun is not None or ROOF_WARP is not None):
                s = (acc + piece_len(p) * t) / total
                secs.append([self.bm.verts.new(P(p, t, v, h + (hfun(s, v, p, t) if hfun else 0))) for v, h in profile])
            acc += piece_len(p)
            n = len(profile)
            for a, b in zip(secs, secs[1:]):
                for i in range(n):
                    j = (i + 1) % n
                    self.face((a[i], a[j], b[j], b[i]), m)
            if caps:
                self.face(list(reversed(secs[0])), m)
                self.face(secs[-1], m)

    def box_local(self, p, t0, t1, v0, v1, h0, h1, m):
        """Boîte suivant la pièce (courbe si arc) entre t0 et t1."""
        prof = [(v0, h0), (v1, h0), (v1, h1), (v0, h1)]
        sub = dict(p)
        if p["type"] == "line":
            a, b = p["a"], p["b"]
            sub["a"] = [a[0] + (b[0] - a[0]) * t0, a[1] + (b[1] - a[1]) * t0]
            sub["b"] = [a[0] + (b[0] - a[0]) * t1, a[1] + (b[1] - a[1]) * t1]
        else:
            f, to = p["from"], p["to"]
            sub["from"], sub["to"] = f + (to - f) * t0, f + (to - f) * t1
        self.sweep([sub], prof, m)

    def prism_local(self, p, t0, t1, profile, m):
        """Prisme de profil (v,h) quelconque, entre t0 et t1 le long de la pièce."""
        sub = dict(p)
        if p["type"] == "line":
            a, b = p["a"], p["b"]
            sub["a"] = [a[0] + (b[0] - a[0]) * t0, a[1] + (b[1] - a[1]) * t0]
            sub["b"] = [a[0] + (b[0] - a[0]) * t1, a[1] + (b[1] - a[1]) * t1]
        else:
            f, to = p["from"], p["to"]
            sub["from"], sub["to"] = f + (to - f) * t0, f + (to - f) * t1
            sub = dict(sub, type="line", a=list(piece_at(sub, 0, 0)[0]), b=list(piece_at(sub, 1, 0)[0]),
                       n=list(piece_at(sub, 0.5, 0)[1]))
            # pour une nervure fine, une extrusion droite suivant la normale médiane suffit
            mid_n = sub["n"]
            sub["a"] = [sub["a"][0], sub["a"][1]]
            sub["n"] = mid_n
        self.sweep([sub], profile, m)

    def box(self, center, size, m, rot_z=0.0):
        mat = Matrix.Translation(center) @ Matrix.Rotation(rot_z, 4, "Z") @ Matrix.Diagonal((*size, 1))
        before = set(self.bm.faces)
        bmesh.ops.create_cube(self.bm, size=1.0, matrix=mat)
        for f in set(self.bm.faces) - before:
            f.material_index = self.slot(m)
            for loop in f.loops:
                co = loop.vert.co
                loop[self.uv].uv = (co.x * 0.5 + co.y * 0.5, co.z * 0.5)

    def cyl(self, base, height, r, m, seg=12):
        res = bmesh.ops.create_cone(self.bm, cap_ends=True, segments=seg, radius1=r, radius2=r, depth=height,
                                    matrix=Matrix.Translation(base + Vector((0, 0, height / 2))))
        idx = self.slot(m)
        for f in {f for v in res["verts"] for f in v.link_faces}:
            f.material_index = idx

    def build(self, name, col, parent=None, props=None, smooth=False):
        if not self.bm.faces:
            self.bm.free()
            return None
        bmesh.ops.remove_doubles(self.bm, verts=self.bm.verts, dist=1e-4)
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
        me = bpy.data.meshes.new(name)
        self.bm.to_mesh(me)
        self.bm.free()
        for m in self.mats:
            me.materials.append(m)
        if smooth:
            for poly in me.polygons:
                poly.use_smooth = True
        o = bpy.data.objects.new(name, me)
        col.objects.link(o)
        if parent:
            o.parent = parent
        for k, v in (props or {}).items():
            o[k] = v
        return o


# ------------------------------------------------------------ matériaux -----

def hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def lin(h):
    return tuple(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in hex_rgb(h))


def mat_basic(name, color, rough=0.8, metal=0.0, alpha=1.0, emit=None, emit_s=0.0, transmission=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*(lin(color) if isinstance(color, str) else color), 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if transmission:
        b.inputs["Transmission Weight"].default_value = transmission
    if alpha < 1:
        b.inputs["Alpha"].default_value = alpha
        if hasattr(m, "surface_render_method"):
            m.surface_render_method = "BLENDED"
    if emit:
        b.inputs["Emission Color"].default_value = (*lin(emit), 1)
        b.inputs["Emission Strength"].default_value = emit_s
    return m


def add_noise_variation(m, scale=3.0, amount=0.25, bump=0.15, detail=8):
    """Variation de teinte + relief procéduraux (rendu uniquement, perdus à l'export glTF)."""
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    base = tuple(b.inputs["Base Color"].default_value)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = scale
    nz.inputs["Detail"].default_value = detail
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    mix.inputs["Factor"].default_value = amount
    mix.inputs[6].default_value = base
    nt.links.new(nz.outputs["Color"], mix.inputs[7])
    nt.links.new(mix.outputs[2], b.inputs["Base Color"])
    if bump:
        bp = nt.nodes.new("ShaderNodeBump")
        bp.inputs["Strength"].default_value = bump
        nt.links.new(nz.outputs["Fac"], bp.inputs["Height"])
        nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m


class Mats:
    def __init__(self, layout, render):
        self.render = render
        self.cache = {}
        self.concrete = mat_basic("Beton", "#b9b5ac", 0.9)
        self.concrete_dark = mat_basic("Beton_sombre", "#8a867e", 0.92)
        self.stairs = mat_basic("Escaliers", "#cfcbbf", 0.88)
        self.vom = mat_basic("Vomitoire", "#16171a", 1.0)
        self.steel = mat_basic("Acier", "#c9cdd2", 0.35, 0.8)
        self.steel_dark = mat_basic("Acier_sombre", "#3b3f45", 0.45, 0.7)
        self.glass = mat_basic("Verre", "#a9c6d6", 0.03, 0.0, alpha=0.3, transmission=0.0)
        self.ground = mat_basic("Parvis", "#7d7b76", 0.95)
        self.track = mat_basic("Bordure", "#4b5d3a", 0.95)
        self.white = mat_basic("Blanc", "#f2f2f2", 0.35)
        self.black = mat_basic("Noir", "#111214", 0.6)
        self.dugout = mat_basic("Bancs", "#20242a", 0.5)
        self.screen_off = mat_basic("Ecran", "#0d0f12", 0.25, 0.2)
        if render:
            for m in (self.concrete, self.concrete_dark, self.stairs, self.ground):
                add_noise_variation(m, 2.5, 0.22, 0.2)

    def color(self, key, hexcol, rough=0.7, metal=0.0, alpha=1.0, emit_s=0.0):
        k = (key, hexcol, rough, metal, alpha, emit_s)
        if k not in self.cache:
            self.cache[k] = mat_basic(f"{key}_{hexcol.lstrip('#')}", hexcol, rough, metal, alpha,
                                      emit=hexcol if emit_s else None, emit_s=emit_s)
        return self.cache[k]


# --------------------------------------------------------------- textures ---

def pitch_image(layout, ppm=20):
    pt = layout["pitch"]
    L, W = pt["length"], pt["width"]
    rect = layout["outline"]["rect"]
    x0, x1, z0, z1 = rect["xW"], rect["xE"], rect["zN"], rect["zS"]
    w, h = int((x1 - x0) * ppm), int((z1 - z0) * ppm)
    xs = x0 + (np.arange(w) + 0.5) / ppm + L / 2
    zs = z0 + (np.arange(h) + 0.5) / ppm + W / 2
    X, Y = np.meshgrid(xs, zs)
    img = np.zeros((h, w, 4), np.float32)
    img[..., 3] = 1
    g1, g2, g0 = np.array(hex_rgb("#25701a")), np.array(hex_rgb("#195311")), np.array(hex_rgb("#174c10"))
    img[..., :3] = g0
    # bandes de tonte : bords légèrement adoucis (le rouleau ne trace pas une arête nette)
    mowing = layout.get("field", {}).get("mowing", "stripes")
    band = L / 20

    def stripes(C, bw):
        ph = (C / bw) % 2.0
        soft = np.clip(np.minimum(np.abs(ph - 1.0), np.minimum(ph, 2.0 - ph)) * bw / 0.25, 0, 1)
        return np.where(ph < 1.0, 0.5 + 0.5 * soft, 0.5 - 0.5 * soft)

    kx = stripes(X, band)
    if mowing == "check":
        # damier : deux passes croisées ; la case est claire si une seule des deux passes l'est
        ky = stripes(Y - W / 2 + band / 2, band)
        k = (kx + ky - 2 * kx * ky + 0.0)
        k = (0.5 + (k - 0.5) * 0.7)[..., None]
    else:
        k = kx[..., None]
    inside = (X >= -3) & (X <= L + 3) & (Y >= -3) & (Y <= W + 3)
    blend = g2 + (g1 - g2) * k
    img[inside, :3] = blend[inside]
    # usure : surfaces de but, rond central et couloirs des arbitres assistants plus clairs/jaunis
    rng = np.random.default_rng(11)
    wear = np.zeros_like(X)
    for gx in (0.0, L):
        wear += np.exp(-(((X - gx) / 7.0) ** 2 + ((Y - W / 2) / 6.0) ** 2)) * 0.9
    wear += np.exp(-(((X - L / 2) / 14.0) ** 2 + ((Y - W / 2) / 10.0) ** 2)) * 0.35
    wear += (np.exp(-((Y - 1.2) / 0.9) ** 2) + np.exp(-((Y - W + 1.2) / 0.9) ** 2)) * ((X > 0) & (X < L)) * 0.35
    yellow = np.array(hex_rgb("#6f7a3a"))
    wn = np.clip(wear * (0.6 + 0.4 * rng.random(X.shape)), 0, 1)[..., None] * 0.35
    img[..., :3] = img[..., :3] * (1 - wn) + yellow * wn
    lw = 0.06
    line = np.zeros_like(X, dtype=bool)

    def hseg(y, a, b): return (np.abs(Y - y) < lw) & (X >= a - lw) & (X <= b + lw)
    def vseg(x, a, b): return (np.abs(X - x) < lw) & (Y >= a - lw) & (Y <= b + lw)
    def rect_(a, b, c, d): return hseg(b, a, c) | hseg(d, a, c) | vseg(a, b, d) | vseg(c, b, d)
    def circ(cx, cy, r, mask=None):
        m = np.abs(np.hypot(X - cx, Y - cy) - r) < lw
        return m & mask if mask is not None else m

    line |= rect_(0, 0, L, W) | vseg(L / 2, 0, W) | circ(L / 2, W / 2, 9.15) | (np.hypot(X - L / 2, Y - W / 2) < 0.2)
    for s in (0, 1):
        xp = L - 16.5 if s else 0
        line |= rect_(xp, W / 2 - 20.16, xp + 16.5, W / 2 + 20.16)
        xg = L - 5.5 if s else 0
        line |= rect_(xg, W / 2 - 9.16, xg + 5.5, W / 2 + 9.16)
        spot = L - 11 if s else 11
        line |= np.hypot(X - spot, Y - W / 2) < 0.2
        line |= circ(spot, W / 2, 9.15, (X < L - 16.5) if s else (X > 16.5))
    for cx in (0, L):
        for cy in (0, W):
            line |= circ(cx, cy, 1.0, (X >= 0) & (X <= L) & (Y >= 0) & (Y <= W))
    if layout.get("field", {}).get("track"):
        # Piste d'athlétisme (400 m, 8 couloirs) autour du terrain
        cx, cy = L / 2, W / 2
        dxs = np.maximum(np.abs(X - cx) - 84.39 / 2, 0)
        d = np.hypot(dxs, Y - cy)
        ring = (d >= 36.5) & (d <= 36.5 + 9.76)
        img[ring & ~inside, :3] = np.array(hex_rgb("#b9473a"))
        img[ring & inside & ((np.abs(Y - cy) > W / 2 + 3) | (np.abs(X - cx) > L / 2 + 3)), :3] = np.array(hex_rgb("#b9473a"))
        lanes = ring & (np.abs(((d - 36.5) % 1.22) - 0.0) < 0.05)
        img[lanes, :3] = 0.92
    img[line, :3] = 0.93
    img = img[::-1]
    im = bpy.data.images.new(f"Pelouse_{layout['id']}", w, h, alpha=False)
    im.pixels.foreach_set(img.ravel())
    path = os.path.join(tempfile.gettempdir(), f"pelouse_{layout['id']}.png")
    im.filepath_raw = path
    im.file_format = "PNG"
    im.save()
    im.reload()
    return im, (x0, x1, z0, z1)


def grass_material(img, render):
    m = bpy.data.materials.new("Pelouse")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = 0.92
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    tex.interpolation = "Cubic"
    if not render:
        nt.links.new(tex.outputs["Color"], b.inputs["Base Color"])
        return m
    # Variations naturelles : bruit large (usure, arrosage) + grain fin + relief
    tc = nt.nodes.new("ShaderNodeTexCoord")
    n1 = nt.nodes.new("ShaderNodeTexNoise")
    n1.inputs["Scale"].default_value = 0.08
    n1.inputs["Detail"].default_value = 6
    n2 = nt.nodes.new("ShaderNodeTexNoise")
    n2.inputs["Scale"].default_value = 140
    n2.inputs["Detail"].default_value = 8
    for n in (n1, n2):
        nt.links.new(tc.outputs["Object"], n.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.80, 0.86, 0.70, 1)
    ramp.color_ramp.elements[1].color = (1.0, 1.0, 0.95, 1)
    nt.links.new(n1.outputs["Fac"], ramp.inputs["Fac"])
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    mix.inputs["Factor"].default_value = 1.0
    nt.links.new(tex.outputs["Color"], mix.inputs[6])
    nt.links.new(ramp.outputs["Color"], mix.inputs[7])
    mix2 = nt.nodes.new("ShaderNodeMix")
    mix2.data_type = "RGBA"
    mix2.blend_type = "OVERLAY"
    mix2.inputs["Factor"].default_value = 0.22
    nt.links.new(mix.outputs[2], mix2.inputs[6])
    nt.links.new(n2.outputs["Color"], mix2.inputs[7])
    # Albédo réel de l'herbe (~0,1, peu saturé) pour la lumière renvoyée : sans cela la toiture et les
    # tribunes virent au vert. La caméra voit la couleur « perçue » de la pelouse éclairée.
    lp = nt.nodes.new("ShaderNodeLightPath")
    hsv = nt.nodes.new("ShaderNodeHueSaturation")
    hsv.inputs["Saturation"].default_value = 0.45
    hsv.inputs["Value"].default_value = 0.55
    nt.links.new(mix2.outputs[2], hsv.inputs["Color"])
    mix3 = nt.nodes.new("ShaderNodeMix")
    mix3.data_type = "RGBA"
    nt.links.new(lp.outputs["Is Camera Ray"], mix3.inputs["Factor"])
    nt.links.new(hsv.outputs["Color"], mix3.inputs[6])
    nt.links.new(mix2.outputs[2], mix3.inputs[7])
    nt.links.new(mix3.outputs[2], b.inputs["Base Color"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.35
    bump.inputs["Distance"].default_value = 0.01
    nt.links.new(n2.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    # Sheen léger : herbe vue en incidence rasante
    if "Specular IOR Level" in b.inputs:
        b.inputs["Specular IOR Level"].default_value = 0.2
    if "Sheen Weight" in b.inputs:
        b.inputs["Sheen Weight"].default_value = 0.15
        b.inputs["Sheen Tint"].default_value = (0.55, 0.85, 0.45, 1)
        b.inputs["Sheen Roughness"].default_value = 0.4
    return m


def text_texture(text, colors, w=4096, h=96, name="LED"):
    """Bandeau LED : texte en blocs alternés (couleurs du club), chaque mot entier dans son panneau.
    `text` peut être une liste : un message différent par panneau."""
    from PIL import Image, ImageDraw, ImageFont
    texts = text if isinstance(text, list) else [text]
    img = Image.new("RGB", (w, h), colors[0])
    d = ImageDraw.Draw(img)
    nseg = 4 if w >= h * 4 else 1
    seg = w // nseg
    fp = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    fonts = {}

    def fit(tx):
        try:
            size = int(h * 0.55)
            f = ImageFont.truetype(fp, size)
            while d.textlength(tx, font=f) > seg * 0.86 and size > 8:
                size -= 2
                f = ImageFont.truetype(fp, size)
            return f
        except OSError:
            return ImageFont.load_default()
    for i in range(nseg):
        text = texts[i % len(texts)]
        font = fonts.setdefault(text, fit(text))
        bg = colors[i % len(colors)]
        d.rectangle([i * seg, 0, (i + 1) * seg, h], fill=bg)
        fg = "#ffffff" if sum(hex_rgb(bg)) < 1.8 else "#111111"
        tw = d.textlength(text, font=font)
        bb = d.textbbox((0, 0), text, font=font)
        d.text((i * seg + (seg - tw) / 2, (h - (bb[3] + bb[1])) / 2), text, fill=fg, font=font)
    path = os.path.join(tempfile.gettempdir(), f"{name}.png")
    img.save(path)
    im = bpy.data.images.load(path)
    return im


def led_material(name, img, strength=2.5):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    nt.links.new(tex.outputs["Color"], b.inputs["Base Color"])
    nt.links.new(tex.outputs["Color"], b.inputs["Emission Color"])
    b.inputs["Emission Strength"].default_value = strength
    b.inputs["Roughness"].default_value = 0.3
    return m


# ---------------------------------------------------------------- stade -----

def new_col(name, parent):
    c = bpy.data.collections.new(name)
    parent.children.link(c)
    return c


def new_empty(name, col, parent=None, props=None):
    e = bpy.data.objects.new(name, None)
    col.objects.link(e)
    if parent:
        e.parent = parent
    for k, v in (props or {}).items():
        e[k] = v
    return e



# ------------------------------------------------- toiture : géométrie partagée ---

def ring_delta(roof, p, t, v):
    """Toiture en anneau continu (Vélodrome) : hauteurs de rive avant / arrière définies sur tout le pourtour
    (angle autour du centre), donc identiques de part et d'autre des angles — pas de marche entre tribunes.
    Renvoie l'écart à ajouter au profil linéaire (frontH → backH) de la tribune."""
    rg = roof.get("ring")
    if not rg:
        return 0.0
    a, b = rg.get("semi", [65.5, 43.0])
    if roof.get("opening"):
        # angle pris sur le point réel de la rive (ellipse d'ouverture) : variation de hauteur régulière, sans cassure
        (x, z), _ = piece_at(p, t, opening_v(roof["opening"], p, t))
        a, b = roof["opening"]["semi"]
    else:
        (x, z), _ = piece_at(p, t, 0.0)
    phi = math.atan2(z / b, x / a)
    if rg.get("flat") is not None:
        # vague longue : creux plat sur toute la largeur du virage, puis remontée progressive (smoothstep)
        # étalée jusqu'au milieu des côtés
        ang = math.degrees(abs(math.atan2(abs(math.sin(phi)), abs(math.cos(phi)))))
        f0 = rg["flat"]
        u = max(0.0, min(1.0, (ang - f0) / ((rg.get("crest", 90.0) - f0) or 1)))
        ws = u * u * (3 - 2 * u)
    else:
        ws = abs(math.sin(phi)) ** rg.get("pow", 1.5)

    def lvl(d):
        side = d["side"][0] if z < 0 else d["side"][1]
        return d["end"] + (side - d["end"]) * ws
    fv, bv = roof["frontV"], roof["backV"]
    w = max(0.0, min(1.0, (v - fv) / ((bv - fv) or 1)))
    return (lvl(rg["front"]) - roof["frontH"]) * (1 - w) + (lvl(rg["back"]) - roof["backH"]) * w


def roof_hfun(roof):
    """Ondulation de la rive (hauteur additionnelle selon s ∈ [0,1] le long de la tribune et v)."""
    und = roof.get("undulation")

    def hfun(s, v, p=None, tt=None):
        d = ring_delta(roof, p, tt, v) if p is not None else 0.0
        if not und:
            return d
        k = und.get("waves", 1)
        w = (v - roof["backV"]) / ((roof["frontV"] - roof["backV"]) or 1)
        return d + und["amp"] * math.sin(math.pi * ((s * k) % 1.0)) * max(0.0, min(1.0, w))
    return hfun


def roof_under(roof, pieces):
    """H(i, t, v) : hauteur de la sous-face du toit (ondulation comprise) sur la pièce i."""
    hfun = roof_hfun(roof)
    lens = [piece_len(p) for p in pieces]
    total = sum(lens) or 1
    offs = [sum(lens[:i]) / total for i in range(len(pieces))]
    fv, fh, bv, bh, th = roof["frontV"], roof["frontH"], roof["backV"], roof["backH"], roof["thickness"]
    sl = (bh - fh) / ((bv - fv - 0.8) or 1)

    def H(i, t, v):
        return fh - th + (v - fv - 0.8) * sl + hfun(offs[i] + lens[i] / total * t, v, pieces[i], t)
    return H


class Tubes:
    """Accumule des barres (a, b, rayon) et les construit en un seul maillage (rapide, numpy)."""

    def __init__(self, sides=6):
        self.segs = []
        self.sides = sides

    def add(self, a, b, r):
        self.segs.append((tuple(a), tuple(b), r))

    def build(self, name, mat, col, parent=None, props=None):
        if not self.segs:
            return None
        n = self.sides
        A = np.array([s[0] for s in self.segs], np.float32)
        B = np.array([s[1] for s in self.segs], np.float32)
        R = np.array([s[2] for s in self.segs], np.float32)[:, None]
        d = B - A
        ln = np.linalg.norm(d, axis=1, keepdims=True) + 1e-9
        d = d / ln
        ref = np.where(np.abs(d[:, 2:3]) < 0.9, np.array([[0, 0, 1]], np.float32), np.array([[1, 0, 0]], np.float32))
        u = np.cross(d, ref)
        u /= np.linalg.norm(u, axis=1, keepdims=True) + 1e-9
        w = np.cross(d, u)
        ang = np.arange(n) * 2 * np.pi / n
        ring = (np.cos(ang)[None, :, None] * u[:, None, :] + np.sin(ang)[None, :, None] * w[:, None, :]) * R[:, :, None]
        verts = np.concatenate([A[:, None, :] + ring, B[:, None, :] + ring], axis=1).reshape(-1, 3)
        base = (np.arange(len(self.segs)) * 2 * n)[:, None]
        i = np.arange(n)[None, :]
        j = (i + 1) % n
        faces = np.stack([base + i, base + j, base + n + j, base + n + i], axis=-1).reshape(-1, 4)
        me = bpy.data.meshes.new(name)
        me.vertices.add(len(verts))
        me.vertices.foreach_set("co", verts.ravel())
        me.loops.add(faces.size)
        me.loops.foreach_set("vertex_index", faces.ravel().astype(np.int32))
        me.polygons.add(len(faces))
        me.polygons.foreach_set("loop_start", (np.arange(len(faces)) * 4).astype(np.int32))
        me.polygons.foreach_set("loop_total", np.full(len(faces), 4, np.int32))
        me.update(calc_edges=True)
        me.validate()
        me.materials.append(mat)
        o = bpy.data.objects.new(name, me)
        col.objects.link(o)
        if parent:
            o.parent = parent
        for k, v in (props or {}).items():
            o[k] = v
        for f in me.polygons:
            f.use_smooth = True
        return o


def spaceframe(t, roof, pieces, M, col, parent, props, render=True):
    """Charpente tridimensionnelle (nappe supérieure triangulée + nappe inférieure décalée + diagonales),
    comme la sous-face du Vélodrome ; spots encastrés en sous-face."""
    sf = roof.get("structure") or {}
    a = sf.get("module", 5.0)
    D = sf.get("depth", 2.4)
    H = roof_under(roof, pieces)
    fv, bv = roof["frontV"] + 0.8, roof["backV"] - 0.4
    tb = Tubes(6)
    bk = sf.get("bar", 1.0)
    spots = []
    spot_rows = sf.get("spotRows", [0, 0.45, 0.8])
    for i, p in enumerate(pieces):
        nt = max(1, round(piece_len(p, (fv + bv) / 2) / a))
        nv = max(1, round((bv - fv) / a))
        dv = (bv - fv) / nv
        T = [[P(p, j / nt, fv + k * dv, H(i, j / nt, fv + k * dv) - 0.05) for k in range(nv + 1)] for j in range(nt + 1)]
        Bn = [[P(p, (j + 0.5) / nt, fv + (k + 0.5) * dv, H(i, (j + 0.5) / nt, fv + (k + 0.5) * dv) - D)
               for k in range(nv)] for j in range(nt)]
        for j in range(nt + 1):
            for k in range(nv + 1):
                if j < nt:
                    tb.add(T[j][k], T[j + 1][k], 0.1 * bk)
                if k < nv and sf.get("pattern") != "diagrid":
                    tb.add(T[j][k], T[j][k + 1], 0.1 * bk)
                if j < nt and k < nv:
                    if sf.get("pattern") == "diagrid":
                        # maille en losanges triangulés (diagonales croisées), comme la sous-face du Vélodrome
                        tb.add(T[j][k], T[j + 1][k + 1], 0.085 * bk)
                        tb.add(T[j + 1][k], T[j][k + 1], 0.085 * bk)
                    else:
                        tb.add(T[j][k], T[j + 1][k + 1] if (j + k) % 2 == 0 else T[j + 1][k], 0.07 * bk)
        for j in range(nt):
            for k in range(nv):
                b = Bn[j][k]
                if j + 1 < nt:
                    tb.add(b, Bn[j + 1][k], 0.11 * bk)
                if k + 1 < nv:
                    tb.add(b, Bn[j][k + 1], 0.11 * bk)
                for c in (T[j][k], T[j + 1][k], T[j][k + 1], T[j + 1][k + 1]):
                    tb.add(b, c, 0.075 * bk)
        # grandes diagonales primaires (losanges sur toute la profondeur, comme les fermes du Vélodrome)
        pm = sf.get("primary")
        if pm:
            step = max(1, int(pm.get("every", 3)))
            for j in range(0, nt + 1, step):
                for jj, kk0, kk1 in ((j, 0, nv), (j, nv, 0)):
                    j2 = min(nt, jj + step * 2) if kk0 == 0 else min(nt, jj + step * 2)
                    a_, b_ = T[jj][kk0], T[j2][kk1]
                    n_ = 8
                    pts = []
                    for q in range(n_ + 1):
                        u = q / n_
                        tt = (jj + (j2 - jj) * u) / nt
                        vv = fv + (kk0 + (kk1 - kk0) * u) * dv
                        pts.append(P(p, tt, vv, H(i, tt, vv) - D * pm.get("drop", 0.5)))
                    for q in range(n_):
                        tb.add(pts[q], pts[q + 1], pm.get("radius", 0.3))
        # voûtains de la membrane : arcs bombés entre les nœuds, qui donnent le festonnage de la sous-face
        if sf.get("arches"):
            for j in range(nt):
                for k in range(nv):
                    a0, a1 = T[j][k], T[j + 1][k]
                    pts = []
                    for q in range(7):
                        u = q / 6
                        tt = (j + u) / nt
                        vv = fv + (k + 0.42 * math.sin(math.pi * u)) * dv
                        pts.append(P(p, tt, vv, H(i, tt, vv) - 0.12))
                    for q in range(6):
                        tb.add(pts[q], pts[q + 1], 0.045 * bk)
        # garde-corps de la passerelle de rive (fin liseré visible le long de l'ouverture)
        if sf.get("edgeRail"):
            m_ = max(2, round(piece_len(p, fv) / 2.5))
            prev = None
            for jj in range(m_ + 1):
                tt = jj / m_
                base = P(p, tt, fv - 0.5, H(i, tt, fv) - 0.2)
                top = base + Vector((0, 0, -1.1))
                tb.add(base, top, 0.03)
                if prev is not None:
                    tb.add(prev, top, 0.04)
                prev = top
        # poutre de rive (anneau intérieur) et poutre arrière
        for j in range(nt):
            tb.add(T[j][0], T[j + 1][0], 0.45)
            fb = [P(p, jj / nt, fv, H(i, jj / nt, fv) - D) for jj in (j, j + 1)]
            tb.add(fb[0], fb[1], 0.3)
            tb.add(T[j][0], fb[0], 0.12)
            tb.add(T[j][nv], T[j + 1][nv], 0.3)
        # grandes membrures courbes (arcs concentriques à l'ouverture) : poutres primaires plus épaisses et plus basses
        for kk in sf.get("chords", []):
            k = min(nv - 1, max(0, int(round(kk * (nv - 1)))))
            for j in range(nt):
                a0 = Bn[j][k] - Vector((0, 0, D * 0.35))
                a1 = Bn[j + 1][k] - Vector((0, 0, D * 0.35)) if j + 1 < nt else None
                if a1 is not None:
                    tb.add(a0, a1, 0.32)
                tb.add(a0, Bn[j][k], 0.12)
        # spots : rangée continue et serrée le long de la rive intérieure, puis semis clairsemé vers l'arrière
        ne = sf.get("edgeSpots", 2)
        rs_e = random.Random(sum(map(ord, t["id"])) + i)
        for j in range(nt):
            for q in range(ne):
                f_ = (q + 0.5) / ne
                tt = (j + f_) / nt
                ev = fv + sf.get("edgeSpotOffset", 0.6)
                if rs_e.random() < sf.get("edgeSpotDensity", 1.0):
                    spots.append(P(p, tt, ev, H(i, tt, ev) - D * 0.55))
        rs_ = random.Random(sum(map(ord, t["id"])))
        for fr in spot_rows:
            if fr == 0:
                continue
            k = min(nv - 1, int(round(fr * (nv - 1))))
            for j in range(0, nt):
                if rs_.random() < sf.get("spotDensity", 0.5):
                    spots.append(Bn[j][k])
    # poteaux tubulaires géants (paires en V) : de l'arrière de la tribune jusqu'à la nappe inférieure
    st_ = sf.get("struts")
    if st_:
        top_tier = max(t["tiers"], key=lambda tr: tr["vBack"])
        floor_top = max(r["floor"] for b in t["blocks"] for r in b["rows"])
        vb = top_tier["vBack"] + 0.6
        for i, p in enumerate(pieces):
            Lp = piece_len(p, vb) or 1
            n = max(1, round(Lp / st_.get("every", 24)))
            for j in range(n):
                tt = (j + 0.5) / n
                base = P(p, tt, vb, floor_top + 1.0)
                foot = P(p, tt, vb + 3.0, 0.0)
                for dtt in (-st_.get("spread", 4.0) / Lp, st_.get("spread", 4.0) / Lp):
                    vr = vb - st_.get("reach", 10.0)
                    topp = P(p, min(1, max(0, tt + dtt)), vr, H(i, min(1, max(0, tt + dtt)), vr) - D)
                    tb.add(base, topp, st_.get("radius", 0.55))
                tb.add(foot, base, st_.get("radius", 0.55) * 1.2)
    tb.build(f"Charpente_{t['id']}", M.color("Charpente_tubes", sf.get("color", "#c4c8cc"), 0.4, 0.6), col, parent,
             {**props, "kind": "roof"})
    if spots and render:
        sm = mat_basic("Spot_sous_toiture", "#ffffff", 0.2, emit="#fff6ea", emit_s=sf.get("spotStrength", 45.0))
        hm = M.color("Spot_corps", "#3a3d42", 0.5, 0.6)
        sb = MB()
        for c in spots:
            sz = sf.get("spotSize", 1.0)
            sb.cyl(c - Vector((0, 0, 0.55)), 0.4, 0.28 * sz, hm, 10)
            sb.cyl(c - Vector((0, 0, 0.6)), 0.06, 0.22 * sz, sm, 10)
        sb.build(f"Spots_{t['id']}", col, parent, {**props, "kind": "light"})
    return spots


def build_stand(t, M, col, root):
    tc = new_col(f"Tribune_{t['id']}", col)
    trib = new_empty(f"Tribune_{t['id']}", tc, root, {"tribune": t["id"], "kind": "tribune", "name_fr": t["name"]})
    pieces = t["pieces"]
    stand, stairs, vom, glass, fascia = MB(), MB(), MB(), MB(), MB()
    top_h, max_back = 0.0, 0.0
    for ti, tier in enumerate(t["tiers"]):
        tp = [pieces[i] for i in tier["pieces"]]
        stand.sweep(tp, tier_profile(tier), M.concrete)
        rows = tier["rows"]
        last = rows[-1]
        top_h = max(top_h, last["floor"] + tier["parapet"])
        max_back = max(max_back, tier["vBack"] + 0.3)
        a = tier["aisleWidth"]
        # Escaliers : aux limites de blocs (réparties uniformément par pièce)
        per_piece = {}
        for b in t["blocks"]:
            if b["tier"] == ti:
                per_piece[b["piece"]] = per_piece.get(b["piece"], 0) + 1
        for p in tp:
            nb = per_piece.get(p["name"], 1)
            for k in range(nb + 1):
                tk = k / nb
                for i, r in enumerate(rows[:-1]):
                    vm = r["vFront"] + r["tread"] / 2
                    L = piece_len(p, vm) or 1
                    dt = (a / 2 - 0.05) / L
                    mid = r["floor"] + (rows[i + 1]["floor"] - r["floor"]) / 2
                    stairs.box_local(p, max(0, tk - dt), min(1, tk + dt), vm, r["vFront"] + r["tread"], r["floor"], mid, M.stairs)
        for vo in tier["vomitories"]:
            p = tp[vo["piece"]] if vo["piece"] < len(tp) else tp[0]
            rf, rt = rows[vo["fromRow"]], rows[vo["toRow"]]
            v0, v1 = rf["vFront"], rt["vFront"] + rt["tread"]
            L = piece_len(p, (v0 + v1) / 2) or 1
            dt = vo["width"] / 2 / L
            wt = 0.15 / L
            vom.box_local(p, vo["t"] - dt, vo["t"] + dt, v0, v1, rf["floor"] - 0.3, rt["floor"] + 0.04, M.vom)
            for ri in range(vo["fromRow"], vo["toRow"] + 1):
                r = rows[ri]
                for s in (-1, 1):
                    stand.box_local(p, vo["t"] + s * dt - (wt if s < 0 else 0), vo["t"] + s * dt + (wt if s > 0 else 0),
                                    r["vFront"], r["vFront"] + r["tread"], rf["floor"] - 0.3, r["floor"] + 0.9, M.concrete)
        if tier["upper"]:
            f = rows[0]
            fcol = M.color("Bandeau", tier["fasciaColor"], 0.4, emit_s=1.2) if tier.get("fasciaColor") else M.concrete_dark
            fascia.sweep(tp, [(f["vFront"] - 0.05, f["floor"] - tier["fasciaDepth"]), (f["vFront"] + 0.01, f["floor"] - tier["fasciaDepth"]),
                              (f["vFront"] + 0.01, f["floor"] - 0.05), (f["vFront"] - 0.05, f["floor"] - 0.05)], fcol)
            glass.sweep(tp, [(f["vFront"] - 0.02, f["floor"]), (f["vFront"] + 0.02, f["floor"]), (f["vFront"] + 0.02, f["floor"] + 1.05),
                             (f["vFront"] - 0.02, f["floor"] + 1.05)], M.glass)
        bx = tier.get("boxes")
        if bx:
            v = tier["vBack"] + 0.3
            h0 = last["floor"] + tier["parapet"]
            h1 = h0 + (bx.get("height", 3.2) if isinstance(bx, dict) else 3.2)
            glass.sweep(tp, [(v, h0), (v + 0.08, h0), (v + 0.08, h1), (v, h1)], M.glass)
            stand.sweep(tp, [(v + 6, h0 - 0.3), (v + 6.3, h0 - 0.3), (v + 6.3, h1 + 0.4), (v + 6, h1 + 0.4)], M.steel_dark)
            stand.sweep(tp, [(v - 0.2, h1), (v + 6.3, h1), (v + 6.3, h1 + 0.4), (v - 0.2, h1 + 0.4)], M.concrete_dark)
            top_h = max(top_h, h1 + 0.4)
            max_back = max(max_back, v + 6.3)
    props = {"tribune": t["id"]}
    # Angles ouverts entre tribunes séparées : pile en béton (cage d'escalier) au fond de la coupure
    used = {i for tier in t["tiers"] for i in tier["pieces"]}
    gp = t.get("cornerPier") or {}
    pv = gp.get("setback", 6.0)
    red = M.color("Panneau_angle", gp.get("panelColor", "#c8102e"), 0.45)
    for i, p in enumerate(pieces):
        if i not in used:
            # pile pleine : face tournée vers le terrain, en retrait des premiers rangs
            stand.box_local(p, 0.0, 1.0, pv, max_back, 0.0, gp.get("height", top_h + 1.0), M.concrete)
            stand.box_local(p, 0.0, 1.0, 0.0, pv, -0.05, 0.05, M.concrete)
            # moitié de la coupure côté centre de l'angle : t=0 pour la 1re pièce, t=1 pour la dernière
            first = i == 0
            ta, tb_ = (0.0, 0.7) if first else (0.3, 1.0)
            stand.box_local(p, ta, tb_, pv - 0.08, pv, 0.0, gp.get("doorHeight", 3.6), M.black)  # passage d'accès
            if gp.get("panel", True):
                h0 = gp.get("panelHeight", 11.0)
                stand.box_local(p, ta, tb_, pv - 0.15, pv - 0.05, h0, h0 + gp.get("panelSize", 5.0), red)
    stand.build(f"Gradins_{t['id']}", tc, trib, {**props, "kind": "stand"})
    stairs.build(f"Escaliers_{t['id']}", tc, trib, {**props, "kind": "stand"})
    vom.build(f"Vomitoires_{t['id']}", tc, trib, {**props, "kind": "stand"})
    fascia.build(f"Bandeaux_{t['id']}", tc, trib, {**props, "kind": "stand"})
    glass.build(f"Vitrages_{t['id']}", tc, trib, {**props, "kind": "glass"})

    roof = t.get("roof")
    fac = t.get("facade", {})
    if roof:
        global ROOF_WARP
        if roof.get("opening"):
            ROOF_WARP = (roof, roof["backV"])
        rb = MB()
        und = roof.get("undulation") or roof.get("ring")
        hfun = roof_hfun(roof)

        rcol = M.color("Toiture", roof.get("color", "#e4e7ea"), 0.5, 0.25, alpha=0.55 if roof.get("translucent") else 1.0)
        fv, fh, bv, bh, th, fa = roof["frontV"], roof["frontH"], roof["backV"], roof["backH"], roof["thickness"], roof["fascia"]
        prof = [(fv, fh - fa), (fv, fh + 0.25), (bv, bh + 0.25), (bv, bh - th), (fv + 0.8, fh - th), (fv + 0.8, fh - fa)]
        rb.sweep(pieces, prof, rcol, hfun)
        if roof.get("skirt"):
            # jupe : la couverture redescend jusqu'au sol à l'arrière (enveloppe continue, comme le Vélodrome)
            bot = {bv + 1e-4, bv + 0.4 + 1e-4}
            def hsk(s_, v, p_=None, t_=None):
                return 0.0 if v in bot else hfun(s_, bv, p_, t_)
            rb.sweep(pieces, [(bv + 1e-4, 0.0), (bv + 0.4 + 1e-4, 0.0), (bv + 0.4, bh + 0.25), (bv, bh + 0.25)], rcol, hsk)
        if roof.get("underside"):
            ucol = M.color("Sous_toiture", roof["underside"], 0.6, 0.3)
            rb.sweep(pieces, [(fv + 0.8, fh - th - 0.02), (bv, bh - th - 0.02), (bv, bh - th - 0.05), (fv + 0.8, fh - th - 0.05)], ucol, hfun)
        if roof.get("structure"):
            spaceframe(t, roof, pieces, M, tc, trib, props)
        elif bv - fv > 6 and not roof.get("translucent") and roof.get("ribs", True):
            # Charpente visible sous la couverture : fermes (poutres-consoles radiales) et pannes,
            # qui suivent la sous-face réelle (anneau / ondulation compris)
            rcfg = roof.get("ribs") if isinstance(roof.get("ribs"), dict) else {}
            rib_m = M.color("Charpente", rcfg.get("color", "#b9bec4"), rcfg.get("rough", 0.55), rcfg.get("metal", 0.4))
            Hr = roof_under(roof, pieces)
            spacing, depth = rcfg.get("spacing", 7.5), rcfg.get("depth", 1.6)
            for pi_, p in enumerate(pieces):
                Lp = piece_len(p, fv) or 1
                n = max(1, round(Lp / spacing))
                for i in range(n + 1):
                    tt = min(1.0, max(0.0, i / n))
                    t0, t1 = max(0.0, tt - rcfg.get("width", 0.4) / 2 / Lp), min(1.0, tt + rcfg.get("width", 0.4) / 2 / Lp)
                    tm = (t0 + t1) / 2
                    vv = [fv + 0.8 + (bv - fv - 0.8) * k / 6 for k in range(7)]
                    top = [(v, Hr(pi_, tm, v) + th - th) for v in vv]
                    bot = [(v, Hr(pi_, tm, v) - (0.45 + (depth - 0.45) * k / 6)) for k, v in enumerate(vv)]
                    rb.prism_local(p, t0, t1, top + list(reversed(bot)), rib_m)
                for k in range(1, rcfg.get("purlins", 5)):
                    v = fv + 0.8 + (bv - fv - 0.8) * k / rcfg.get("purlins", 5)
                    m_ = max(2, round(Lp / 3))
                    for j in range(m_):
                        ta, tb_ = j / m_, (j + 1) / m_
                        h = (Hr(pi_, ta, v) + Hr(pi_, tb_, v)) / 2
                        rb.box_local(p, ta, tb_, v - 0.12, v + 0.12, h - 0.35, h, rib_m)
        rb.build(f"Toit_{t['id']}", tc, trib, {**props, "kind": "roof"})
        ROOF_WARP = None
        cb = MB()
        for c in roof["columns"]:
            p = pieces[c["piece"]]
            (x, z), _ = piece_at(p, c["t"], c["v"])
            cb.cyl(wb(x, c["h0"], z), c["h1"] - c["h0"], roof["columnRadius"], M.steel)
        if roof.get("backColumns", True) and not fac.get("ribs"):
            for p in pieces:
                n = max(1, round(piece_len(p, bv) / 16))
                for i in range(n + 1):
                    (x, z), _ = piece_at(p, i / n, bv + 0.3)
                    cb.cyl(wb(x, 0, z), bh, 0.35, M.steel)
        hips = roof.get("hips")
        if hips:
            # Toitures en croupe (tuiles) : une pyramide par travée, posée sur la couverture
            hm = M.color("Tuiles", hips.get("color", "#c8714a"), 0.85)
            for p in pieces:
                L = piece_len(p, (fv + bv) / 2) or 1
                n = max(1, round(L / hips.get("spacing", 14)))
                for i in range(n):
                    t0, t1 = i / n, (i + 1) / n
                    hb = (fh + bh) / 2 + 0.25
                    c = [P(p, t0, fv, fh + 0.3), P(p, t1, fv, fh + 0.3), P(p, t1, bv, bh + 0.3), P(p, t0, bv, bh + 0.3)]
                    apex = P(p, (t0 + t1) / 2, (fv + bv) / 2, hb + hips.get("height", 4))
                    vs = [cb.bm.verts.new(x) for x in c]
                    va = cb.bm.verts.new(apex)
                    for k in range(4):
                        cb.face((vs[k], vs[(k + 1) % 4], va), hm)
        tr = roof.get("truss")
        if tr:
            # Poutre treillis (Warren) posée sur la rive avant du toit, + pylônes aux extrémités
            th_ = tr.get("height", 6)
            step = tr.get("panel", 4.0)
            vv = fv + 0.4 if tr.get("at", "front") == "front" else bv - 0.4
            hbase = fh + 0.25 if tr.get("at", "front") == "front" else bh + 0.25
            for p in pieces:
                L = piece_len(p, vv) or 1
                n = max(2, int(L / step))
                pts_b = [P(p, i / n, vv, hbase) for i in range(n + 1)]
                pts_t = [P(p, i / n, vv, hbase + th_) for i in range(n + 1)]
                def bar(a, b, r=0.12):
                    d = b - a
                    m = Matrix.Translation((a + b) / 2) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4()
                    before = set(cb.bm.faces)
                    bmesh.ops.create_cone(cb.bm, cap_ends=True, segments=6, radius1=r, radius2=r, depth=d.length, matrix=m)
                    for f_ in set(cb.bm.faces) - before:
                        f_.material_index = cb.slot(M.white)
                for i in range(n):
                    bar(pts_b[i], pts_b[i + 1], 0.25)
                    bar(pts_t[i], pts_t[i + 1], 0.25)
                    bar(pts_b[i], pts_t[i + 1] if i % 2 == 0 else pts_t[i])
                    bar(pts_t[i] if i % 2 == 0 else pts_b[i], pts_b[i + 1] if i % 2 == 0 else pts_t[i + 1])
                    bar(pts_b[i], pts_t[i], 0.1)
                if tr.get("pylons"):
                    for end in (0.0, 1.0):
                        (x, z), _ = piece_at(p, end, vv)
                        tip = hbase + th_ + tr.get("pylonExtra", 10)
                        for dx, dz in ((-0.8, -0.8), (0.8, -0.8), (-0.8, 0.8), (0.8, 0.8)):
                            bar(wb(x + dx, 0, z + dz), wb(x, tip, z), 0.22)
        cb.build(f"Poteaux_{t['id']}", tc, trib, {**props, "kind": "column"})
        top_h = max(top_h, roof["backH"])
        max_back = max(max_back, roof["backV"])

    # Façade (enveloppe extérieure) et nervures
    fb = MB()
    fmat = {"glass": M.glass, "metal": M.color("Bardage", fac.get("color", "#9aa1a8"), 0.45, 0.6),
            "concrete": M.color("Facade", fac.get("color", "#9c978d"), 0.9),
            "brick": M.color("Brique", fac.get("color", "#8c4a32"), 0.95),
            "mesh": M.color("Resille", fac.get("color", "#d9d9d9"), 0.5, 0.3, alpha=0.7)}.get(fac.get("material", "concrete"))
    fh_top = fac.get("height", top_h + 0.3)
    fv0 = max_back + fac.get("gap", 0.3)
    fb.sweep(pieces, [(fv0, 0), (fv0 + 0.4, 0), (fv0 + 0.4, fh_top), (fv0, fh_top)], fmat)
    ribs = fac.get("ribs")
    if ribs:
        rmat = M.color("Nervures", ribs.get("color", "#c8c3b8"), 0.85)
        for p in pieces:
            n = max(1, round(piece_len(p, fv0) / ribs.get("spacing", 8)))
            for i in range(n + 1):
                if p["type"] == "arc" and i in (0, n):
                    continue
                tt = i / n
                L = piece_len(p, fv0) or 1
                dt = ribs.get("width", 1.0) / 2 / L
                d = ribs.get("depth", 6)
                top = ribs.get("top", fh_top + 2)
                # Console : pied évasé vers l'extérieur, fût incliné, bras en porte-à-faux au-dessus du toit
                reach = roof["frontV"] + ribs.get("reach", 6) if roof else fv0 - 2
                prof = [(fv0 - 0.5, 0), (fv0 + d, 0), (fv0 + 1.6, top - 2.2), (fv0 + 0.6, top),
                        (reach, top - 0.6), (reach, top - 1.4), (fv0 - 0.6, top - 2.8)]
                fb.prism_local(p, max(0, tt - dt), min(1, tt + dt), prof, rmat)
    # Pignons : murs fermant les extrémités des tribunes qui se terminent sur un côté droit
    if fac.get("gables", True) and t["tiers"]:
        low = t["tiers"][0]
        r0 = low["rows"][0]
        top_g = roof["backH"] if roof else fh_top
        poly = [(r0["vFront"], 0.0), (fv0 + 0.4, 0.0), (fv0 + 0.4, top_g)]
        if roof:
            poly.append((roof["frontV"] + 0.8, roof["frontH"] - roof["thickness"]))
        else:
            up = t["tiers"][-1]["rows"][-1]
            poly.append((t["tiers"][-1]["vBack"], up["floor"] + 1.1))
        poly.append((r0["vFront"], r0["floor"] + 1.0))
        gm = fmat if fac.get("material") != "glass" else M.concrete
        for p, end in ((pieces[0], 0.0), (pieces[-1], 1.0)):
            if p["type"] != "line":
                continue
            L = piece_len(p) or 1
            t0, t1 = (end - 0.3 / L, end) if end == 1.0 else (end, end + 0.3 / L)
            fb.prism_local(p, t0, t1, poly, gm)
    fb.build(f"Facade_{t['id']}", tc, trib, {**props, "kind": "stand"})
    return trib


def build_field(layout, M, col, root, render):
    pt = layout["pitch"]
    L, W = pt["length"], pt["width"]
    img, (x0, x1, z0, z1) = pitch_image(layout)
    me = bpy.data.meshes.new("Pelouse")
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    vs = [bm.verts.new(wb(x, 0, z)) for x, z in ((x0, z1), (x1, z1), (x1, z0), (x0, z0))]
    f = bm.faces.new(vs)
    for loop, c in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
        loop[uv].uv = c
    bm.to_mesh(me)
    bm.free()
    me.materials.append(grass_material(img, render))
    o = bpy.data.objects.new("Pelouse", me)
    col.objects.link(o)
    o.parent = root
    o["kind"] = "pitch"

    g = MB()
    bmesh.ops.create_circle(g.bm, cap_ends=True, segments=96, radius=700, matrix=Matrix.Translation((0, 0, -0.12)))
    for fc in g.bm.faces:
        fc.material_index = g.slot(M.ground)
    g.build("Sol", col, root, {"kind": "ground"})

    # Buts avec filets
    gb = MB()
    for s in (-1, 1):
        x = s * L / 2
        for z in (-3.66, 3.66):
            gb.cyl(wb(x, 0, z), 2.44, 0.06, M.white, 12)
        gb.box(wb(x, 2.44, 0), (0.12, 7.44, 0.12), M.white)
        for z in (-3.66, 3.66):
            gb.box(wb(x + s * 1.0, 1.0, z), (2.0, 0.04, 0.04), M.white)
    gb.build("Buts", col, root, {"kind": "goal"}, smooth=True)
    nb = MB()
    nmat = mat_basic("Filet", "#f4f4f4", 0.6)
    if not render:
        nb.bm.free()
        nb = None
    for s in ((-1, 1) if nb else ()):
        x = s * L / 2
        step = 0.12
        for z in np.arange(-3.66, 3.67, step):
            nb.box(wb(x + s * 1.0, 1.22, z), (0.01, 0.01, 2.44), nmat)
            nb.box(wb(x + s * 0.5, 2.44 - 0.0, z), (1.0, 0.01, 0.01), nmat)
        for y in np.arange(0.0, 2.45, step):
            nb.box(wb(x + s * 1.0, y, 0), (0.01, 7.32, 0.01), nmat)
    if nb:
        nb.build("Filets", col, root, {"kind": "goal"})

    fld = layout.get("field", {})
    rect = layout["outline"]["rect"]
    side_z = {"south": rect["zS"], "north": rect["zN"]}
    # Bancs de touche
    dg = fld.get("dugouts")
    if dg:
        db = MB()
        plexi = mat_basic("Plexi", "#8fa4b0", 0.02, 0.0, alpha=0.12)
        frame = mat_basic("Cadre_alu", "#2b2f34", 0.35, 0.8)
        zs = side_z[dg.get("side", "south")]
        sgn = 1 if zs > 0 else -1
        z = W / 2 * sgn + sgn * dg.get("distance", 4.0)
        for sx in (-1, 1):
            cx = sx * dg.get("gap", 10) / 2 + sx * dg.get("length", 10) / 2
            db.box(wb(cx, 0.03, z + sgn * 0.7), (dg.get("length", 10), 1.6, 0.06), M.dugout)
            db.box(wb(cx, 0.55, z + sgn * 1.1), (dg.get("length", 10), 0.55, 0.5), M.color("Sieges_banc", dg.get("color", "#1c3f94"), 0.5))
            ln_ = dg.get("length", 10)
            db.box(wb(cx, 1.45, z + sgn * 0.7), (ln_, 1.8, 0.03), plexi)
            db.box(wb(cx, 0.75, z + sgn * 1.55), (ln_, 0.03, 1.4), plexi)
            # cadre aluminium sombre : rive avant, angles et montants
            db.box(wb(cx, 1.45, z - sgn * 0.2), (ln_, 0.06, 0.08), frame)
            for ex in (-1, 1):
                db.box(wb(cx + ex * ln_ / 2, 1.45, z + sgn * 0.7), (0.06, 1.8, 0.06), frame)
                db.box(wb(cx + ex * ln_ / 2, 0.75, z + sgn * 1.55), (0.06, 0.06, 1.45), frame)
                db.box(wb(cx + ex * ln_ / 2, 0.75, z + sgn * 0.3), (0.05, 0.05, 1.45), frame)
        db.box(wb(0, 0.42, W / 2 * sgn + sgn * 3.0), (1.4, 0.6, 0.84), M.color("Table_4e", "#15181c", 0.4))  # table du 4e arbitre
        db.build("Bancs_de_touche", col, root, {"kind": "dugout"})
    tn = fld.get("tunnel")
    if tn:
        tb = MB()
        zs = side_z[tn.get("side", "south")]
        sgn = 1 if zs > 0 else -1
        x = tn.get("x", 0)
        zf = zs
        # tunnel télescopique bas et sombre, accolé au pied de la tribune
        ln = tn.get("length", 3.0)
        tcol = M.color("Tunnel", (layout.get("clubColors") or ["#20242a"])[0], 0.5, 0.1)
        tb.box(wb(x, 1.0, zf - sgn * ln / 2), (tn.get("width", 3.0), 2.0, ln), tcol)
        tb.box(wb(x, 0.95, zf - sgn * (ln + 0.01)), (tn.get("width", 3.0) - 0.5, 1.8, 0.05), M.vom)
        tb.build("Tunnel", col, root, {"kind": "tunnel"})
    # Panneaux LED périphériques
    if layout.get("boards", True):
        cc = layout.get("clubColors") or ["#0b3d91", "#ffffff"]
        img = text_texture(fld.get("boardTexts") or fld.get("boardText", layout.get("club") or "LIGUE"),
                           fld.get("boardColors") or [cc[0], "#101214", cc[1 % len(cc)], "#101214"],
                           name=f"led_{layout['id']}")
        lm = led_material("LED", img, 2.0 if render else 1.0)
        lb = MB()
        dz = W / 2 + min(4.0, rect["zS"] - W / 2 - 1.2)
        dzn = W / 2 + min(4.0, -rect["zN"] - W / 2 - 1.2)
        dx = L / 2 + min(4.5, rect["xE"] - L / 2 - 1.2)
        dxw = L / 2 + min(4.5, -rect["xW"] - L / 2 - 1.2)

        def board(x0_, z0_, x1_, z1_):
            a = wb(x0_, 0, z0_)
            b = wb(x1_, 0, z1_)
            d = (b - a)
            ln = d.length
            n = Vector((-d.y, d.x, 0)).normalized()
            vs = [lb.bm.verts.new(a), lb.bm.verts.new(b), lb.bm.verts.new(b + UP * 0.9), lb.bm.verts.new(a + UP * 0.9)]
            lb.face(vs, lm, [(0, 0), (ln / 38.4, 0), (ln / 38.4, 1), (0, 1)])
            back = [lb.bm.verts.new(v.co + n * 0.15) for v in vs]
            lb.face(list(reversed(back)), lm, [(ln / 38.4, 1), (0, 1), (0, 0), (ln / 38.4, 0)])  # écran double face, texte lisible
            lb.face([vs[3], vs[2], back[2], back[3]], M.black)

        # chaque panneau est orienté face à la tribune opposée (texte lisible depuis les tribunes en face)
        board(L * 0.45, dz, -L * 0.45, dz)
        board(-L * 0.45, -dzn, L * 0.45, -dzn)
        board(dx, -W * 0.33, dx, W * 0.33)
        board(-dxw, W * 0.33, -dxw, -W * 0.33)
        o = lb.build("Panneaux", col, root, {"kind": "boards"})
    # Écrans géants
    for i, s in enumerate(layout.get("screens", [])):
        sb = MB()
        c = wb(s["x"], s["y"], s["z"])
        yaw = math.radians(s.get("yaw", 0))
        sb.box(c, (s["w"] + 0.6, 0.5, s["h"] + 0.6), M.steel_dark, rot_z=yaw)
        n = Vector((math.sin(yaw), -math.cos(yaw), 0))
        # face avant émissive (face au terrain)
        right = Vector((math.cos(yaw), math.sin(yaw), 0))
        fc = c + n * 0.26
        vs = [sb.bm.verts.new(fc + right * sx * s["w"] / 2 + UP * sz * s["h"] / 2) for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        scr = led_material(f"Ecran_{i}", text_texture(s.get("text", layout.get("name", "")), [s.get("color", "#0c1e3a")], 1024, 576, f"ecran_{layout['id']}_{i}"), 3.0)
        sb.face(vs, scr, [(0, 0), (1, 0), (1, 1), (0, 1)])
        if s.get("hang"):
            # drapeau suspendu : même visuel au revers (pas de dos noir vu depuis les tribunes derrière)
            bc = c - n * 0.26
            vb = [sb.bm.verts.new(bc + right * sx * s["w"] / 2 + UP * sz * s["h"] / 2) for sx, sz in ((1, -1), (-1, -1), (-1, 1), (1, 1))]
            sb.face(vb, scr, [(0, 0), (1, 0), (1, 1), (0, 1)])
            for sx in (-0.4, 0.4):
                b0 = c + right * sx * s["w"] + UP * (s["h"] / 2 + 0.3)
                sb.box(b0 + UP * s["hang"] / 2, (0.05, 0.05, s["hang"]), M.steel_dark, rot_z=yaw)
        sb.build(f"Ecran_{i}", col, root, {"kind": "screen"})



def build_rails(layout, col, root, M):
    """Mains courantes tubulaires au milieu des escaliers de dégagement, poteaux tous les 2 rangs."""
    tb = Tubes(8)
    for t in layout["tribunes"]:
        aw = {ti: tr.get("aisleWidth", 1.1) for ti, tr in enumerate(t["tiers"])}
        for b in t["blocks"]:
            pts = []
            for r in b["rows"]:
                ss = r["seats"]
                if len(ss) < 2:
                    continue
                a, c = Vector(ss[0]["p"]), Vector(ss[1]["p"])
                lat = (a - c)
                lat.y = 0
                if lat.length < 1e-6:
                    continue
                lat.normalize()
                q = a + lat * (aw.get(b["tier"], 1.1) / 2 + 0.25)
                pts.append(wb(q.x, r["floor"] + 1.0, q.z))
            for k in range(len(pts) - 1):
                if (pts[k + 1] - pts[k]).length < 2.5:
                    tb.add(pts[k], pts[k + 1], 0.025)
            for k in range(0, len(pts), 2):
                tb.add(pts[k] - Vector((0, 0, 1.0)), pts[k], 0.022)
    tb.build("Mains_courantes", M.color("Inox", "#c9ccd1", 0.25, 0.9), col, root, {"kind": "rail"})


def build_stadium(layout, render=False):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scn = bpy.context.scene
    root_col = new_col(f"Stade_{layout['id']}", scn.collection)
    root = new_empty(f"Stade_{layout['id']}", root_col, None, {"kind": "stadium", "stadium": layout["id"]})
    M = Mats(layout, render)
    abords = new_col("Abords", root_col)
    build_field(layout, M, abords, root, render)
    for t in layout["tribunes"]:
        build_stand(t, M, root_col, root)
    if render:
        build_rails(layout, abords, root, M)
    return root_col, M


# ------------------------------------------------- sièges et public (rendu) --

def seat_mesh():
    bm = bmesh.new()

    def cube(sx, sy, sz, cx, cy, cz, tilt=0.0):
        m = Matrix.Translation((cx, cy, cz)) @ Matrix.Rotation(tilt, 4, "X") @ Matrix.Diagonal((sx, sy, sz, 1))
        bmesh.ops.create_cube(bm, size=1.0, matrix=m)

    cube(0.44, 0.40, 0.05, 0, 0.03, -0.025)
    cube(0.44, 0.04, 0.40, 0, -0.17, 0.2, -0.15)
    cube(0.06, 0.25, 0.4, 0, -0.03, -0.25)
    me = bpy.data.meshes.new("Siege")
    bm.to_mesh(me)
    bm.free()
    return me


def human_mesh(kind):
    """Silhouettes humaines (assis / debout / bras levés), regard vers +Y, origine = coussin du siège."""
    bm = bmesh.new()
    slots = {"shirt": 0, "skin": 1, "pants": 2, "hair": 3}

    def part(fn, slot, **kw):
        before = set(bm.faces)
        fn(**kw)
        for f in set(bm.faces) - before:
            f.material_index = slots[slot]

    def ell(c, r, slot, seg=12):
        part(lambda: bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=seg // 2 + 2, radius=1.0,
                                               matrix=Matrix.Translation(c) @ Matrix.Diagonal((*r, 1))), slot)

    def limb(a, b, r0, r1, slot, seg=8):
        a, b = Vector(a), Vector(b)
        d = b - a
        rot = d.to_track_quat("Z", "Y").to_matrix().to_4x4()
        m = Matrix.Translation((a + b) / 2) @ rot
        part(lambda: bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r0, radius2=r1, depth=d.length, matrix=m), slot)

    def head_and_neck(sh, fwd=0.0):
        limb(sh + Vector((0, fwd, 0.02)), sh + Vector((0, fwd + 0.01, 0.13)), 0.052, 0.048, "skin")
        hc = sh + Vector((0, fwd + 0.02, 0.24))
        ell(hc, (0.077, 0.094, 0.108), "skin", 16)                       # crâne / visage
        ell(hc + Vector((0, 0.03, -0.06)), (0.06, 0.06, 0.05), "skin")   # mâchoire
        for sx in (-1, 1):
            ell(hc + Vector((sx * 0.075, -0.005, -0.005)), (0.012, 0.025, 0.033), "skin")  # oreilles
        ell(hc + Vector((0, -0.022, 0.028)), (0.083, 0.098, 0.096), "hair", 16)            # cheveux / bonnet

    def torso(hip, sh):
        ell(hip, (0.17, 0.12, 0.1), "pants")
        ell(hip + (sh - hip) * 0.45, (0.16, 0.115, 0.17), "shirt", 14)     # abdomen
        ell(sh - Vector((0, 0, 0.1)), (0.19, 0.12, 0.15), "shirt", 14)     # poitrine
        for sx in (-1, 1):
            ell(sh + Vector((sx * 0.17, 0, -0.03)), (0.065, 0.07, 0.065), "shirt")  # épaules

    def arm(sh, sx, elbow, hand, sleeve_long=True):
        a = sh + Vector((sx * 0.18, 0, -0.04))
        limb(a, elbow, 0.05, 0.043, "shirt")
        limb(elbow, hand, 0.04, 0.032, "shirt" if sleeve_long else "skin")
        d = (hand - elbow).normalized()
        ell(hand + d * 0.04, (0.035, 0.025, 0.05), "skin")

    if kind in ("seated", "seated_lean"):
        lean = 0.07 if kind == "seated_lean" else 0.0
        hip = Vector((0, -0.05, 0.1))
        sh = Vector((0, -0.07 + lean, 0.6))
        torso(hip, sh)
        head_and_neck(sh, lean * 0.5)
        for sx in (-1, 1):
            k = Vector((sx * 0.1, 0.37, 0.1))
            limb(Vector((sx * 0.09, -0.02, 0.08)), k, 0.075, 0.06, "pants")
            limb(k, Vector((sx * 0.1, 0.42, -0.36)), 0.055, 0.045, "pants")
            ell(Vector((sx * 0.1, 0.48, -0.41)), (0.05, 0.12, 0.04), "pants")
            e = Vector((sx * 0.21, -0.02 + lean, 0.33))
            arm(sh, sx, e, Vector((sx * 0.12, 0.2, 0.2)), kind == "seated")
    else:
        base = Vector((0, 0.15, -0.45))  # debout devant le siège, pieds sur la marche
        hip = base + Vector((0, 0, 0.95))
        sh = base + Vector((0, 0, 1.43))
        for sx in (-1, 1):
            knee = base + Vector((sx * 0.1, 0.02, 0.5))
            limb(base + Vector((sx * 0.1, 0, 0.06)), knee, 0.045, 0.055, "pants")
            limb(knee, hip + Vector((sx * 0.09, 0, -0.04)), 0.055, 0.075, "pants")
            ell(base + Vector((sx * 0.1, 0.05, 0.03)), (0.05, 0.12, 0.04), "pants")
        torso(hip, sh)
        head_and_neck(sh)
        for sx in (-1, 1):
            if kind == "standing_arms":
                e = sh + Vector((sx * 0.28, 0.06, 0.24))
                arm(sh, sx, e, sh + Vector((sx * 0.3, 0.1, 0.55)))
            else:
                e = sh + Vector((sx * 0.22, 0.02, -0.29))
                arm(sh, sx, e, sh + Vector((sx * 0.2, 0.14, -0.5)))
    me = bpy.data.meshes.new(f"Spectateur_{kind}")
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    return me


def attr_material(name, attr, rough=0.6, sheen=0.0, bump=0.0, bump_scale=120.0, indirect_sat=None):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    if bump:
        nz = nt.nodes.new("ShaderNodeTexNoise")
        nz.inputs["Scale"].default_value = bump_scale
        nz.inputs["Detail"].default_value = 6
        bp = nt.nodes.new("ShaderNodeBump")
        bp.inputs["Strength"].default_value = bump
        nt.links.new(nz.outputs["Fac"], bp.inputs["Height"])
        nt.links.new(bp.outputs["Normal"], nt.nodes["Principled BSDF"].inputs["Normal"])
    b = nt.nodes["Principled BSDF"]
    a = nt.nodes.new("ShaderNodeAttribute")
    a.attribute_type = "INSTANCER"
    a.attribute_name = attr
    if indirect_sat is None:
        nt.links.new(a.outputs["Color"], b.inputs["Base Color"])
    else:
        # lumière renvoyée par les sièges moins saturée : évite que les sous-faces blanches virent à la couleur des sièges
        lp = nt.nodes.new("ShaderNodeLightPath")
        hs = nt.nodes.new("ShaderNodeHueSaturation")
        hs.inputs["Saturation"].default_value = indirect_sat
        nt.links.new(a.outputs["Color"], hs.inputs["Color"])
        mx = nt.nodes.new("ShaderNodeMix")
        mx.data_type = "RGBA"
        nt.links.new(lp.outputs["Is Camera Ray"], mx.inputs["Factor"])
        nt.links.new(hs.outputs["Color"], mx.inputs[6])
        nt.links.new(a.outputs["Color"], mx.inputs[7])
        nt.links.new(mx.outputs[2], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = rough
    if sheen and "Sheen Weight" in b.inputs:
        b.inputs["Sheen Weight"].default_value = sheen
    return m


def point_cloud(name, pts, attrs, col):
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(pts))
    me.vertices.foreach_set("co", np.asarray(pts, np.float32).ravel())
    for aname, (dtype, data) in attrs.items():
        at = me.attributes.new(aname, dtype, "POINT")
        key = {"FLOAT": "value", "INT": "value", "FLOAT_COLOR": "color", "FLOAT_VECTOR": "vector"}[dtype]
        at.data.foreach_set(key, np.asarray(data, np.float32 if dtype != "INT" else np.int32).ravel())
    o = bpy.data.objects.new(name, me)
    col.objects.link(o)
    return o


def instance_on_points(obj, inst_col, attrs_to_pass):
    """Geometry Nodes : instancie la collection sur les points (variante, rotation)."""
    mod = obj.modifiers.new("Instances", "NODES")
    ng = bpy.data.node_groups.new(f"GN_{obj.name}", "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    N = ng.nodes
    gi, go = N.new("NodeGroupInput"), N.new("NodeGroupOutput")
    iop = N.new("GeometryNodeInstanceOnPoints")
    ci = N.new("GeometryNodeCollectionInfo")
    ci.inputs["Collection"].default_value = inst_col
    ci.inputs["Separate Children"].default_value = True
    ci.inputs["Reset Children"].default_value = True
    var = N.new("GeometryNodeInputNamedAttribute")
    var.data_type = "INT"
    var.inputs["Name"].default_value = "variant"
    rot = N.new("GeometryNodeInputNamedAttribute")
    rot.data_type = "FLOAT_VECTOR"
    rot.inputs["Name"].default_value = "rot"
    L = ng.links
    L.new(gi.outputs[0], iop.inputs["Points"])
    L.new(ci.outputs[0], iop.inputs["Instance"])
    iop.inputs["Pick Instance"].default_value = True
    L.new(var.outputs["Attribute"], iop.inputs["Instance Index"])
    L.new(rot.outputs["Attribute"], iop.inputs["Rotation"])
    L.new(iop.outputs[0], go.inputs[0])
    mod.node_group = ng
    return mod


def build_seats_and_crowd(layout, col, cam_seat=None, fill=0.93, standing=0.12, seed=3):
    rnd = random.Random(seed)
    palette = layout["palette"]
    club = layout.get("clubColors") or ["#1f4fa3", "#ffffff"]
    seats_pts, seats_rot, seats_col = [], [], []
    crowd = {"p": [], "rot": [], "var": [], "shirt": [], "skin": [], "pants": [], "hair": []}
    skins = ["#f1c9a5", "#e0ac84", "#c68863", "#8d5a3b", "#5c3a24", "#ffdcc0"]
    hairs = ["#1d1612", "#3b2a1e", "#6b4a2b", "#a07a4c", "#2a2a2a", "#8a8a8a"]
    others = ["#1f1f22", "#3a3f46", "#f0f0f0", "#28406b", "#5b6b3a", "#7a2730", "#c9c2b0", "#18304d"]
    cam = None
    cam_p = None
    if cam_seat:
        for t in layout["tribunes"]:
            for b in t["blocks"]:
                for r in b["rows"]:
                    for s in r["seats"]:
                        if f"{t['id']}/{b['id']}/{r['label']}/{s['n']}" == cam_seat:
                            cam_p = s["p"]
    for t in layout["tribunes"]:
        for b in t["blocks"]:
            for r in b["rows"]:
                for s in r["seats"]:
                    key = f"{t['id']}/{b['id']}/{r['label']}/{s['n']}"
                    x, y, z = s["p"]
                    yaw = s.get("y", 0.0)
                    pos = wb(x, y, z)
                    # siège : +Y local orienté vers le regard (yaw web -> rotation Z Blender)
                    fx, fz = math.sin(yaw), math.cos(yaw)
                    rz = math.atan2(-fx, -fz)
                    seats_pts.append(pos)
                    seats_rot.append((0, 0, rz))
                    seats_col.append((*lin(palette[s.get("c", 0)]), 1))
                    if key == cam_seat:
                        cam = (pos, yaw)
                    near_cam = cam_seat and key == cam_seat
                    if near_cam or rnd.random() > fill:
                        continue
                    v = rnd.random()
                    kind = 2 if v < standing else (1 if v < 0.4 else 0)  # assis, assis penché, debout
                    if cam_p and kind >= 2 and math.hypot(x - cam_p[0], z - cam_p[2]) < 10.0:
                        kind = 0  # pas de spectateur debout juste devant l'objectif
                    crowd["p"].append(pos)
                    crowd["rot"].append((0, 0, rz + rnd.uniform(-0.25, 0.25)))
                    crowd["var"].append(kind)
                    shirt = club[0] if rnd.random() < 0.5 else (club[1 % len(club)] if rnd.random() < 0.4 else rnd.choice(others))
                    crowd["shirt"].append((*lin(shirt), 1))
                    crowd["skin"].append((*lin(rnd.choice(skins)), 1))
                    crowd["pants"].append((*lin(rnd.choice(["#1b1f2a", "#2b2b2b", "#3c4a63", "#20232b", "#5a5144"])), 1))
                    # ~15 % de bonnets / casquettes aux couleurs du club
                    crowd["hair"].append((*lin(rnd.choice(club) if rnd.random() < 0.15 else rnd.choice(hairs)), 1))
    # Instances : sièges
    lib = bpy.data.collections.new("_Bibliotheque")
    bpy.context.scene.collection.children.link(lib)
    lib.hide_render = True
    lib.hide_viewport = True
    seat_lib = bpy.data.collections.new("_Siege")
    lib.children.link(seat_lib)
    so = bpy.data.objects.new("Siege_modele", seat_mesh())
    so.data.materials.append(attr_material("Siege_plastique", "seat_color", 0.45, indirect_sat=0.35))
    seat_lib.objects.link(so)
    sp = point_cloud("Sieges", seats_pts, {"rot": ("FLOAT_VECTOR", seats_rot), "seat_color": ("FLOAT_COLOR", seats_col),
                                          "variant": ("INT", [0] * len(seats_pts))}, col)
    instance_on_points(sp, seat_lib, [])
    # Instances : public
    hum_lib = bpy.data.collections.new("_Public")
    lib.children.link(hum_lib)
    mats = [attr_material("Maillot", "shirt", 0.85, 0.4, bump=0.25, bump_scale=40), attr_material("Peau", "skin", 0.5, bump=0.05),
            attr_material("Pantalon", "pants", 0.9, 0.3, bump=0.3, bump_scale=60), attr_material("Cheveux", "hair", 0.75, 0.6, bump=0.6, bump_scale=300)]
    for i, k in enumerate(["seated", "seated_lean", "standing", "standing_arms"]):
        ob = bpy.data.objects.new(f"{i}_{k}", human_mesh(k))
        for m in mats:
            ob.data.materials.append(m)
        sub = ob.modifiers.new("Lissage", "SUBSURF")
        sub.levels = 1
        sub.render_levels = 1
        hum_lib.objects.link(ob)
    if crowd["p"]:
        cp = point_cloud("Public", crowd["p"], {"rot": ("FLOAT_VECTOR", crowd["rot"]), "variant": ("INT", crowd["var"]),
                                               "shirt": ("FLOAT_COLOR", crowd["shirt"]), "skin": ("FLOAT_COLOR", crowd["skin"]),
                                               "pants": ("FLOAT_COLOR", crowd["pants"]), "hair": ("FLOAT_COLOR", crowd["hair"])}, col)
        instance_on_points(cp, hum_lib, [])
    return cam, len(seats_pts), len(crowd["p"])


# ------------------------------------------------------- soleil et rendu ---

def sun_position(lat, lon, utc_hour, day_of_year):
    """Élévation / azimut solaires (approximation NOAA, précision ~0,5°)."""
    g = 2 * math.pi / 365 * (day_of_year - 1 + (utc_hour - 12) / 24)
    decl = 0.006918 - 0.399912 * math.cos(g) + 0.070257 * math.sin(g) - 0.006758 * math.cos(2 * g) \
        + 0.000907 * math.sin(2 * g) - 0.002697 * math.cos(3 * g) + 0.00148 * math.sin(3 * g)
    eqt = 229.18 * (0.000075 + 0.001868 * math.cos(g) - 0.032077 * math.sin(g) - 0.014615 * math.cos(2 * g) - 0.040849 * math.sin(2 * g))
    tst = utc_hour * 60 + eqt + 4 * lon
    ha = math.radians(tst / 4 - 180)
    la = math.radians(lat)
    cz = math.sin(la) * math.sin(decl) + math.cos(la) * math.cos(decl) * math.cos(ha)
    zen = math.acos(max(-1, min(1, cz)))
    az = math.degrees(math.atan2(math.sin(ha), math.cos(ha) * math.sin(la) - math.tan(decl) * math.cos(la))) + 180
    return 90 - math.degrees(zen), az % 360


def setup_world_and_sun(layout, hour_local=16.0, day=262):
    scn = bpy.context.scene
    loc = layout.get("location") or {"lat": 46.5, "lon": 2.5}
    elev, az = sun_position(loc["lat"], loc["lon"], hour_local - 2, day)  # heure d'été (UTC+2)
    beta = layout.get("bearing", 90)  # cap du +X du terrain
    ang = math.radians(beta - az)  # direction du soleil dans le repère Blender
    d = Vector((math.cos(ang) * math.cos(math.radians(elev)), math.sin(ang) * math.cos(math.radians(elev)), math.sin(math.radians(elev))))
    sun = bpy.data.lights.new("Soleil", "SUN")
    sun.energy = 4.2
    sun.angle = math.radians(0.6)
    sun.color = (1.0, 0.96, 0.9)
    so = bpy.data.objects.new("Soleil", sun)
    so.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
    scn.collection.objects.link(so)
    world = bpy.data.worlds.new("Ciel")
    scn.world = world
    world.use_nodes = True
    nt = world.node_tree
    bg = nt.nodes["Background"]
    sky = nt.nodes.new("ShaderNodeTexSky")
    types = [i.identifier for i in sky.bl_rna.properties["sky_type"].enum_items]
    for cand in ("MULTIPLE_SCATTERING", "NISHITA", "SINGLE_SCATTERING", "HOSEK_WILKIE"):
        if cand in types:
            sky.sky_type = cand
            break
    if hasattr(sky, "sun_disc"):
        sky.sun_disc = False
    if hasattr(sky, "sun_elevation"):
        sky.sun_elevation = math.radians(max(elev, 2))
        # rotation du ciel : 0 = soleil vers +Y ; ang est mesuré depuis +X
        sky.sun_rotation = ang - math.pi / 2
    if hasattr(sky, "air_density"):
        sky.air_density = 1.2
    if hasattr(sky, "dust_density"):
        sky.dust_density = 0.8
    nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 0.25
    return elev, az


def setup_camera(cam_pos, yaw, focal=22, look=None, pitch_deg=-10, dof_dist=None):
    scn = bpy.context.scene
    cd = bpy.data.cameras.new("Spectateur")
    cd.lens = focal
    cd.sensor_width = 36
    co = bpy.data.objects.new("Spectateur", cd)
    scn.collection.objects.link(co)
    co.location = cam_pos
    if look is None:
        look = Vector((0, 0, 0))
    d = (look - cam_pos)
    co.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    scn.camera = co
    if dof_dist:
        cd.dof.use_dof = True
        cd.dof.focus_distance = dof_dist
        cd.dof.aperture_fstop = 2.0
    return co


def render(out, samples=96, res=(1600, 900)):
    scn = bpy.context.scene
    scn.render.engine = "CYCLES"
    cy = scn.cycles
    cy.device = "CPU"
    cy.samples = samples
    cy.use_adaptive_sampling = True
    cy.adaptive_threshold = 0.012
    cy.use_denoising = True
    try:
        cy.denoiser = "OPENIMAGEDENOISE"
    except TypeError:
        pass
    cy.max_bounces = 6
    cy.diffuse_bounces = 3
    cy.glossy_bounces = 3
    cy.transmission_bounces = 4
    cy.transparent_max_bounces = 8
    scn.render.resolution_x, scn.render.resolution_y = res
    scn.render.resolution_percentage = 100
    scn.render.image_settings.file_format = "PNG"
    try:
        scn.view_settings.view_transform = "AgX"
        looks = [i.identifier for i in scn.view_settings.bl_rna.properties["look"].enum_items]
        scn.view_settings.look = next((x for x in ("AgX - Medium High Contrast", "AgX - Punchy") if x in looks), "None")
    except TypeError:
        try:
            scn.view_settings.look = "Medium High Contrast"
        except TypeError:
            pass
    scn.render.filepath = os.path.abspath(out)
    bpy.ops.render.render(write_still=True)


def export_glb(path, root_col):
    bpy.ops.object.select_all(action="DESELECT")
    for o in root_col.all_objects:
        o.select_set(True)
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    kw = dict(filepath=path, export_format="GLB", use_selection=True, export_extras=True, export_yup=True,
              export_apply=True, export_lights=False, export_cameras=False)
    try:
        bpy.ops.export_scene.gltf(**kw, export_image_format="WEBP")
    except TypeError:
        bpy.ops.export_scene.gltf(**kw)


def auto_seat(layout):
    """Place représentative : tribune principale, niveau bas, bloc central du côté, rang aux 45 %."""
    t = layout["tribunes"][0]
    blocks = [b for b in t["blocks"] if b["tier"] == 0 and b["piece"] in ("south", "north", "east", "west")] or t["blocks"]
    b = blocks[len(blocks) // 2]
    r = b["rows"][int(len(b["rows"]) * 0.45)]
    s = r["seats"][len(r["seats"]) // 2]
    return f"{t['id']}/{b['id']}/{r['label']}/{s['n']}"


def auto_views(layout, n_max=None):
    n_max = n_max or int(os.environ.get("VIEWS_MAX", "12"))
    """Points de vue répartis : pour chaque tribune, niveau bas (côté et angle) et niveau haut s'il existe."""
    views = []
    for t in layout["tribunes"]:
        lows = [b for b in t["blocks"] if b["tier"] == 0]
        side = [b for b in lows if b["piece"] in ("south", "north", "east", "west")] or lows
        picks = [(side[len(side) // 2], 0.2), (side[-1] if len(side) > 2 else side[0], 0.15)]
        ups = [b for b in t["blocks"] if b["tier"] > 0]
        if ups:
            picks.append((ups[len(ups) // 2], 0.3))
        for b, frac in picks:
            r = b["rows"][min(len(b["rows"]) - 1, int(len(b["rows"]) * frac))]
            st = r["seats"][len(r["seats"]) // 2]
            key = f"{t['id']}/{b['id']}/{r['label']}/{st['n']}"
            if key not in views:
                views.append(key)
    return views[:n_max]


def seat_by_key(layout, key):
    for t in layout["tribunes"]:
        for b in t["blocks"]:
            for r in b["rows"]:
                for st in r["seats"]:
                    if f"{t['id']}/{b['id']}/{r['label']}/{st['n']}" == key:
                        return st
    return None


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--layout", required=True)
    ap.add_argument("--glb")
    ap.add_argument("--blend")
    ap.add_argument("--render")
    ap.add_argument("--seat")
    ap.add_argument("--samples", type=int, default=96)
    ap.add_argument("--res", default="1600x900")
    ap.add_argument("--focal", type=float, default=24)
    ap.add_argument("--test-seats", help="places dont la caméra est créée et sauvée dans le .blend (clés séparées par des virgules)")
    ap.add_argument("--hour", type=float, default=16.5)
    ap.add_argument("--look", default="auto", help="point visé (x,y,z web)")
    ap.add_argument("--cam", help="position libre de caméra x,y,z (web) au lieu d'une place, ex. vue aérienne")
    ap.add_argument("--no-crowd", action="store_true")
    ap.add_argument("--eye", choices=["standing", "seated"], default="seated")
    ap.add_argument("--crowd", choices=["procedural", "realistic"], default="realistic")
    ap.add_argument("--crowd-lib", default=os.environ.get("CROWD_LIB", "build/crowd_library.blend"))
    ap.add_argument("--light", choices=["day", "night"], default="night")
    ap.add_argument("--exposure", type=float, default=0.0)
    ap.add_argument("--players", action="store_true", default=True)
    ap.add_argument("--views", help="'auto' ou liste de places séparées par des virgules : rendus multiples dans la même scène")
    args = ap.parse_args(argv)
    layout = json.load(open(args.layout, encoding="utf-8"))
    if args.seat == "auto":
        args.seat = auto_seat(layout)
        print(f"place choisie : {args.seat}")
    if args.cam == "auto":
        rect = layout["outline"]["rect"]
        args.cam = f"{rect['xE'] + 75},{70},{rect['zS'] + 95}"

    if args.glb:
        root_col, _ = build_stadium(layout, render=False)
        export_glb(args.glb, root_col)
        print(f"GLB : {args.glb} ({os.path.getsize(args.glb) / 1e6:.2f} Mo)")
    if args.render or args.blend:
        root_col, _ = build_stadium(layout, render=True)
        crowd_col = new_col("Sieges_et_public", root_col)
        realistic = args.crowd == "realistic" and not args.no_crowd and os.path.exists(args.crowd_lib)
        cam, ns, nc = build_seats_and_crowd(layout, crowd_col, args.seat, fill=0.0 if (args.no_crowd or realistic) else 0.93)
        if realistic:
            import match_ambiance as ma
            for t in layout["tribunes"]:
                if t.get("standing") is None:
                    kop = any(k in t["name"].lower() for k in ("virage", "kop", "populaire", "auteuil", "boulogne", "marek"))
                    t["standing"] = 0.65 if kop else 0.12
            vkeys = (auto_views(layout) if args.views == "auto" else args.views.split(",")) if args.views else []
            nc, inst_col, variants = ma.build_realistic_crowd(layout, crowd_col, os.path.abspath(args.crowd_lib), args.seat,
                                                              extra_cams=vkeys)
            if args.players:
                print(f"joueurs : {ma.build_players(layout, inst_col, variants, crowd_col)}")
            ma.build_ribbons(layout, None, crowd_col)
            if layout.get("field", {}).get("banners", True):
                ma.build_banners(layout, crowd_col)
        print(f"sièges {ns}, spectateurs {nc}")
        if args.light == "night":
            import match_ambiance as ma
            print(f"projecteurs : {ma.setup_night(layout, None, crowd_col)}")
        else:
            elev, az = setup_world_and_sun(layout, args.hour)
            print(f"soleil : élévation {elev:.1f}°, azimut {az:.1f}°")
        bpy.context.scene.view_settings.exposure = args.exposure
        if args.render and args.views:
            keys = auto_views(layout) if args.views == "auto" else args.views.split(",")
            w, h = (int(v) for v in args.res.split("x"))
            base, ext = os.path.splitext(args.render)
            for i, key in enumerate(keys):
                st = seat_by_key(layout, key)
                if not st:
                    continue
                # une caméra propre à chaque place : œil d'un spectateur assis, regard vers le terrain
                cam_o = sc.seat_camera(layout, key, focal=args.focal)
                out = f"{base}_{i + 1:02d}{ext}"
                render(out, args.samples, (w, h))
                eye_w = [cam_o.location.x, cam_o.location.z, -cam_o.location.y]
                with open(f"{base}_{i + 1:02d}.json", "w") as fh:
                    json.dump({"seat": key, "eye_web": [round(v, 3) for v in eye_w], "focal_mm": args.focal,
                               "distance_pelouse_m": cam_o["distance_pelouse_m"]}, fh)
                print(f"Rendu : {out} ({key})", flush=True)
        elif args.render:
            if args.cam:
                eye = wb(*(float(v) for v in args.cam.split(",")))
                yaw = 0.0
            elif not cam:
                raise SystemExit(f"Place inconnue : {args.seat}")
            elif args.eye == "seated" and args.look == "auto":
                eye = None
                sc.seat_camera(layout, args.seat, focal=args.focal)
            else:
                pos, yaw = cam
                dz = 1.62 - 0.45 if args.eye == "standing" else layout["eye"]["eyeAboveSeat"]
                eye = pos + Vector((0, 0, dz))
            if eye is not None:
                lx, ly, lz = (float(v) for v in (args.look if args.look != "auto" else "0,0,0").split(","))
                look = wb(lx, ly, lz)
                setup_camera(eye, yaw, args.focal, look, dof_dist=None)
            w, h = (int(v) for v in args.res.split("x"))
            render(args.render, args.samples, (w, h))
            print(f"Rendu : {args.render}")
        if args.blend:
            for key in (args.test_seats.split(",") if args.test_seats else []):
                if seat_by_key(layout, key):
                    sc.seat_camera(layout, key, focal=args.focal)
            sc.embed_ui(layout, os.path.join(os.path.dirname(os.path.abspath(__file__)), "seat_cameras.py"))
            try:
                bpy.ops.file.pack_all()  # textures embarquées : le .blend s'ouvre sur n'importe quel poste
            except RuntimeError as e:
                print(f"pack_all : {e}")
            bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(args.blend), compress=True)


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:])
