"""
Ambiance de match photoréaliste pour blender/real_stadium.py :
  * public réaliste (avatars Rocketbox posés, maillots aux couleurs du club) ;
  * éclairage nocturne (rampes de projecteurs en rive de toiture, ciel de nuit) ;
  * rubans LED en bord de niveaux, bannières suspendues, drapeaux ;
  * joueurs et arbitre sur la pelouse.
"""
import math
import os
import random
import tempfile

import bpy  # noqa: I001
import numpy as np
from mathutils import Matrix, Vector

import real_stadium as rs

SKIN_TOL = 0.0
# Tenues longues traditionnelles : présentes mais rares dans un public de stade français
RARE = {a: 0.04 for a in ("Male_Adult_15", "Male_Adult_19", "Male_Adult_21", "Female_Adult_06", "Female_Adult_10", "Female_Adult_16")}


# ------------------------------------------------------------ maillots ---

def _is_skin(rgb):
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    return (r > 0.35) & (r > g * 1.08) & (g > b * 0.95) & (r - b > 0.12) & (r < 0.98)


def jersey_image(body_path, mask_path, base_hex, trim_hex, name, band=None):
    """Recolore le haut du corps d'un avatar aux couleurs du club en conservant plis et ombrages."""
    from PIL import Image, ImageFilter
    # bibliothèque déplacée (autre machine) : textures cherchées à côté du .blend, dans textures_supporters/
    lib_dir = os.environ.get("CROWD_TEX_DIR") or os.path.join(os.path.dirname(os.environ.get("CROWD_LIB", "")), "textures_supporters")
    if not os.path.exists(body_path):
        body_path = os.path.join(lib_dir, os.path.basename(body_path))
    if not os.path.exists(mask_path):
        mask_path = os.path.join(lib_dir, os.path.basename(mask_path))
    body = Image.open(body_path).convert("RGB")
    mask = Image.open(mask_path).convert("L").resize(body.size).filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(2))
    a = np.asarray(body).astype(np.float32) / 255
    m = np.asarray(mask).astype(np.float32) / 255
    m = m * (~_is_skin(a))
    lum = a @ np.array([0.3, 0.59, 0.11], np.float32)
    # ombrage = plis du tissu (luminance lissée et normalisée), motifs imprimés atténués
    from PIL import Image as _I
    lum_s = np.asarray(_I.fromarray((lum * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.5))).astype(np.float32) / 255
    sel = m > 0.5
    mean = float(lum_s[sel].mean()) if sel.any() else 0.5
    shade = np.clip(0.55 + 0.45 * lum_s / max(mean, 1e-3), 0.25, 1.35)
    base = np.array(rs.hex_rgb(base_hex), np.float32)
    col = base[None, None, :] * shade[..., None]
    if band:
        # bande verticale centrale (maillot) : dans l'espace UV, approximée par la colonne centrale du masque
        ys, xs = np.nonzero(sel)
        if len(xs):
            cx = np.median(xs)
            w = (xs.max() - xs.min()) * 0.03
            bmask = (np.abs(np.arange(a.shape[1]) - cx) < w)[None, :] & sel
            col[bmask] = np.array(rs.hex_rgb(band), np.float32) * shade[bmask][:, None]
    out = a * (1 - m[..., None]) + np.clip(col, 0, 1) * m[..., None]
    path = os.path.join(tempfile.gettempdir(), f"maillot_{name}.png")
    Image.fromarray((out * 255).astype(np.uint8)).save(path)
    return bpy.data.images.load(path, check_existing=True)


def load_library(lib_path):
    with bpy.data.libraries.load(lib_path, link=False) as (src, dst):
        dst.objects = list(src.objects)
    return [o for o in dst.objects if o is not None and o.type == "MESH"]


def build_variants(objs, layout, rnd):
    """Crée la collection d'instances : chaque avatar/pose en tenue civile et en maillot du club."""
    colors = layout.get("clubColors") or ["#1f4fa3", "#ffffff"]
    kit = layout.get("kit") or {}
    home = kit.get("home", colors[0])
    band = kit.get("band")
    alt = kit.get("alt", colors[1] if len(colors) > 1 else "#ffffff")
    lib = bpy.data.collections.new("_Public_realiste")
    bpy.context.scene.collection.children.link(lib)
    lib.hide_render = True
    lib.hide_viewport = True
    jerseys = {}
    variants = []  # (index, assis, maillot)
    for o in sorted(objs, key=lambda x: x.name):
        av = o.get("avatar", o.name.split("__")[0])
        for style in ("civil", "maillot", "maillot2"):
            if style == "civil":
                ob = o
            else:
                slot = next((i for i, m in enumerate(o.data.materials) if m and "body" in m.name), None)
                if slot is None or not o.get("maillot_mask") or not o.get("body_color"):
                    continue
                key = (av, style)
                if key not in jerseys:
                    jerseys[key] = jersey_image(bpy.path.abspath(o["body_color"]), o["maillot_mask"],
                                                home if style == "maillot" else alt, None, f"{layout['id']}_{av}_{style}",
                                                band if style == "maillot" else None)
                body_mat = o.data.materials[slot]
                jm = body_mat.copy()
                jm.name = f"{body_mat.name}_{style}"
                tex = next((n for n in jm.node_tree.nodes if n.type == "TEX_IMAGE" and n.image
                            and "color" in n.image.filepath), None)
                if tex:
                    tex.image = jerseys[key]
                ob = o.copy()
                ob.material_slots[slot].link = "OBJECT"
                ob.material_slots[slot].material = jm
            idx = len(variants)
            ob.name = f"{idx:04d}_{o.name}_{style}"
            if ob.name not in lib.objects:
                lib.objects.link(ob)
            variants.append((idx, bool(o.get("assis")), style, o.get("pose", ""), av))
    return lib, variants


def instance_points(name, pts, rots, var, scales, inst_col, col):
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(pts))
    me.vertices.foreach_set("co", np.asarray(pts, np.float32).ravel())
    for aname, dtype, data in (("rot", "FLOAT_VECTOR", rots), ("variant", "INT", var), ("scale", "FLOAT", scales)):
        at = me.attributes.new(aname, dtype, "POINT")
        at.data.foreach_set("vector" if dtype == "FLOAT_VECTOR" else "value",
                            np.asarray(data, np.int32 if dtype == "INT" else np.float32).ravel())
    o = bpy.data.objects.new(name, me)
    col.objects.link(o)
    mod = o.modifiers.new("Instances", "NODES")
    ng = bpy.data.node_groups.new(f"GN_{name}", "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    N, L = ng.nodes, ng.links
    gi, go = N.new("NodeGroupInput"), N.new("NodeGroupOutput")
    iop = N.new("GeometryNodeInstanceOnPoints")
    ci = N.new("GeometryNodeCollectionInfo")
    ci.inputs["Collection"].default_value = inst_col
    ci.inputs["Separate Children"].default_value = True
    ci.inputs["Reset Children"].default_value = True
    iop.inputs["Pick Instance"].default_value = True
    na = {}
    for an, dt in (("variant", "INT"), ("rot", "FLOAT_VECTOR"), ("scale", "FLOAT")):
        n = N.new("GeometryNodeInputNamedAttribute")
        n.data_type = dt
        n.inputs["Name"].default_value = an
        na[an] = n
    L.new(gi.outputs[0], iop.inputs["Points"])
    L.new(ci.outputs[0], iop.inputs["Instance"])
    L.new(na["variant"].outputs["Attribute"], iop.inputs["Instance Index"])
    L.new(na["rot"].outputs["Attribute"], iop.inputs["Rotation"])
    L.new(na["scale"].outputs["Attribute"], iop.inputs["Scale"])
    L.new(iop.outputs[0], go.inputs[0])
    mod.node_group = ng
    return o


def build_flags(layout, flags, col, rnd):
    """Drapeaux brandis par les supporters debout : hampe + toile ondulée aux couleurs du club (sans écusson)."""
    cc = layout.get("clubColors") or ["#1f4fa0", "#ffffff"]
    mats = []
    for i, (a, b) in enumerate([(cc[0], cc[1 % len(cc)]), (cc[1 % len(cc)], cc[0]), (cc[0], cc[0])]):
        m = bpy.data.materials.new(f"Drapeau_{i}")
        m.use_nodes = True
        nt = m.node_tree
        bs = nt.nodes["Principled BSDF"]
        bs.inputs["Roughness"].default_value = 0.75
        if "Sheen Weight" in bs.inputs:
            bs.inputs["Sheen Weight"].default_value = 0.4
        if "Transmission Weight" in bs.inputs:
            pass
        # bandes horizontales (tissu bicolore)
        tc = nt.nodes.new("ShaderNodeTexCoord")
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(tc.outputs["UV"], sep.inputs[0])
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.interpolation = "CONSTANT"
        ramp.color_ramp.elements[0].color = (*rs.lin(a), 1)
        ramp.color_ramp.elements[1].position = 0.34
        ramp.color_ramp.elements[1].color = (*rs.lin(b), 1)
        e = ramp.color_ramp.elements.new(0.67)
        e.color = (*rs.lin(a), 1)
        nt.links.new(sep.outputs["Y"], ramp.inputs["Fac"])
        nt.links.new(ramp.outputs["Color"], bs.inputs["Base Color"])
        # plis du tissu
        nz = nt.nodes.new("ShaderNodeTexWave")
        nz.inputs["Scale"].default_value = 6.0
        nz.inputs["Distortion"].default_value = 4.0
        nt.links.new(tc.outputs["UV"], nz.inputs["Vector"])
        bp = nt.nodes.new("ShaderNodeBump")
        bp.inputs["Strength"].default_value = 0.25
        nt.links.new(nz.outputs["Fac"], bp.inputs["Height"])
        nt.links.new(bp.outputs["Normal"], bs.inputs["Normal"])
        if "Subsurface Weight" in bs.inputs:
            bs.inputs["Subsurface Weight"].default_value = 0.0
        m.use_backface_culling = False
        mats.append(m)
    pole = rs.mat_basic("Hampe", "#2a2a2a", 0.5)
    mb = rs.MB()
    for (x, y, z, yaw) in flags:
        fx, fz = math.sin(yaw), math.cos(yaw)
        lx, lz = fz, -fx
        side = rnd.choice((-1, 1))
        bx, bz = x + lx * 0.28 * side - fx * 0.1, z + lz * 0.28 * side - fz * 0.1
        h0, h1 = y + 0.95, y + 2.6 + rnd.uniform(-0.2, 0.3)
        lean = rnd.uniform(-0.25, 0.25)
        top = (bx + lx * lean, h1, bz + lz * lean)
        mb.cyl(rs.wb(bx, h0, bz), h1 - h0, 0.015, pole, 5)
        # toile : 1,0 × 0,7 m, ondulée, flottant dans une direction aléatoire
        ang = rnd.uniform(0, 2 * math.pi)
        dx, dz = math.cos(ang), math.sin(ang)
        m = mats[rnd.randrange(len(mats))]
        nseg, nrow = 8, 3
        ph = rnd.uniform(0, 6.28)
        ph2 = rnd.uniform(0, 6.28)
        grid = []
        for k in range(nseg + 1):
            u = k / nseg
            col_ = []
            for r_ in range(nrow + 1):
                w_ = r_ / nrow
                off = (0.13 * math.sin(ph + u * 6.0 + w_ * 1.2) + 0.04 * math.sin(ph2 + u * 13 + w_ * 4)) * (0.15 + u)
                px, pz = top[0] + dx * u * 1.0 - dz * off, top[2] + dz * u * 1.0 + dx * off
                sag = 0.08 * u + 0.05 * u * w_
                col_.append(mb.bm.verts.new(rs.wb(px, h1 - sag - 0.7 * w_, pz)))
            grid.append(col_)
        for k in range(nseg):
            for r_ in range(nrow):
                a0, a1 = grid[k][r_], grid[k + 1][r_]
                b0, b1 = grid[k][r_ + 1], grid[k + 1][r_ + 1]
                mb.face((b0, b1, a1, a0), m, [(k / nseg, 1 - (r_ + 1) / nrow), ((k + 1) / nseg, 1 - (r_ + 1) / nrow),
                                              ((k + 1) / nseg, 1 - r_ / nrow), (k / nseg, 1 - r_ / nrow)])
    mb.build("Drapeaux", col)


def build_realistic_crowd(layout, col, lib_path, cam_seat=None, fill=0.95, seed=7, extra_cams=()):
    rnd = random.Random(seed)
    objs = load_library(lib_path)
    inst_col, variants = build_variants(objs, layout, rnd)
    by = {}
    for idx, seated, style, pose, av in variants:
        by.setdefault((seated, style), []).append((idx, pose, RARE.get(av, 1.0)))
    cam_p = None
    if cam_seat:
        for t in layout["tribunes"]:
            for b in t["blocks"]:
                for r in b["rows"]:
                    for s in r["seats"]:
                        if f"{t['id']}/{b['id']}/{r['label']}/{s['n']}" == cam_seat:
                            cam_p, cam_y = s["p"], s.get("y", 0)
    cams = []
    keys = set([cam_seat] if cam_seat else []) | set(extra_cams)
    for t in layout["tribunes"]:
        for b in t["blocks"]:
            for r in b["rows"]:
                for s in r["seats"]:
                    if f"{t['id']}/{b['id']}/{r['label']}/{s['n']}" in keys:
                        cams.append((s["p"], s.get("y", 0)))
    pts, rots, var, scales = [], [], [], []
    jersey_share = (layout.get("crowd") or {}).get("jerseys", 0.6)
    flags = []
    for t in layout["tribunes"]:
        st_share = t.get("standing", 0.12)
        flag_share = (layout.get("crowd") or {}).get("flags", 0.02 + 0.10 * st_share)
        for b in t["blocks"]:
            for r in b["rows"]:
                for s in r["seats"]:
                    key = f"{t['id']}/{b['id']}/{r['label']}/{s['n']}"
                    if key in keys or rnd.random() > fill:
                        continue
                    x, y, z = s["p"]
                    yaw = s.get("y", 0.0)
                    blocked = near = False
                    for cp, cy in cams:
                        # personne juste devant l'objectif : place laissée vide (vue dégagée, comme sur une photo)
                        fx, fz = math.sin(cy), math.cos(cy)
                        dx, dz = x - cp[0], z - cp[2]
                        ahead = dx * fx + dz * fz
                        side = abs(dx * fz - dz * fx)
                        # vue billetterie : on garde les spectateurs devant soi (c'est la réalité d'une place),
                        # seul son propre siège est libre ; les voisins proches restent assis (pas de bras levés devant l'objectif)
                        # son siège, et un cône étroit devant l'objectif (2–3 rangs) : têtes au premier plan
                        # qui masqueraient le terrain, comme le font les visuels de billetterie
                        if (-0.4 < ahead < 0.4 and side < 0.3) or (0.3 < ahead < 3.2 and side < 0.45 + 0.3 * ahead):
                            blocked = True
                        if -0.6 < ahead < 4.5 and side < 3.0:
                            near = True
                    if blocked:
                        continue
                    standing = not near and rnd.random() < st_share
                    u = rnd.random()
                    style = "maillot" if u < jersey_share * 0.8 else "maillot2" if u < jersey_share else "civil"
                    pool = by.get((not standing, style)) or by.get((not standing, "civil"))
                    if standing:
                        # les debout encouragent : bras levés / applaudissements fréquents
                        w = [(i, (3 if p in ("bras_leves", "applaudit") else 2) * r) for i, p, r in pool]
                        idx = rnd.choices([i for i, _ in w], [k for _, k in w])[0]
                    else:
                        w = [(i, (1 if p == "assis_poings" else 4) * r) for i, p, r in pool]
                        idx = rnd.choices([i for i, _ in w], [k for _, k in w])[0]
                    fx, fz = math.sin(yaw), math.cos(yaw)
                    rz = math.atan2(-fx, -fz) + rnd.uniform(-0.22, 0.22)
                    if standing and rnd.random() < flag_share and not near and \
                            all((x - cp[0]) ** 2 + (z - cp[2]) ** 2 > 81 for cp, _ in cams):
                        flags.append((x, y, z, yaw))
                    pts.append(rs.wb(x, y, z))
                    rots.append((0, 0, rz))
                    var.append(idx)
                    scales.append(rnd.uniform(0.93, 1.06))
    instance_points("Public_realiste", pts, rots, var, scales, inst_col, col)
    if flags:
        build_flags(layout, flags, col, rnd)
    return len(pts), inst_col, variants


# ------------------------------------------------------------- joueurs ---

def build_players(layout, inst_col, variants, col, seed=11):
    """22 joueurs (maillots domicile / extérieur) et un arbitre, en position de jeu."""
    rnd = random.Random(seed)
    standing = [(i, st) for i, seated, st, p, av in variants if not seated and p in ("debout",) and av not in RARE]
    home = [i for i, st in standing if st == "maillot"]
    away = [i for i, st in standing if st == "maillot2"]
    ref = [i for i, st in standing if st == "civil"]
    if not home:
        return 0
    L = layout["pitch"]["length"]
    form = [(-0.46, 0), (-0.32, -0.3), (-0.33, -0.1), (-0.33, 0.12), (-0.31, 0.32), (-0.15, -0.22), (-0.17, 0.05),
            (-0.14, 0.27), (0.02, -0.33), (0.05, 0.0), (0.03, 0.3)]
    pts, rots, var, scales = [], [], [], []
    for team, pool, sgn in ((0, home, 1), (1, away or home, -1)):
        for fx, fz in form:
            x = sgn * fx * L + rnd.uniform(-3, 3) + (6 if team == 0 else -6)
            z = fz * layout["pitch"]["width"] + rnd.uniform(-3, 3)
            pts.append(rs.wb(x, 0.45, z))
            rots.append((0, 0, rnd.uniform(0, 2 * math.pi)))
            var.append(rnd.choice(pool))
            scales.append(rnd.uniform(0.98, 1.04))
    if ref:
        pts.append(rs.wb(4, 0.45, -6))
        rots.append((0, 0, 1.0))
        var.append(ref[0])
        scales.append(1.0)
    instance_points("Joueurs", pts, rots, var, scales, inst_col, col)
    return len(pts)


# ------------------------------------------------------------- lumière ---

def setup_night(layout, M, col, strength=1.0):
    """Match en nocturne : ciel sombre, rampes de projecteurs en rive de toit, sol éclairé."""
    scn = bpy.context.scene
    world = bpy.data.worlds.new("Nuit")
    scn.world = world
    world.use_nodes = True
    nt = world.node_tree
    bg = nt.nodes["Background"]
    grad = nt.nodes.new("ShaderNodeTexGradient")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    ramp.color_ramp.elements[0].position = 0.5
    ramp.color_ramp.elements[0].color = (0.008, 0.010, 0.030, 1)
    ramp.color_ramp.elements[1].position = 0.75
    ramp.color_ramp.elements[1].color = (0.0025, 0.003, 0.016, 1)
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 1.0
    del grad
    haze = float(os.environ.get("HAZE", "0"))
    if haze > 0:
        # brume légère dans le bol : les faisceaux des projecteurs et le halo au-dessus du toit deviennent visibles
        rect = layout["outline"]["rect"]
        span = max(rect["xE"] - rect["xW"], rect["zS"] - rect["zN"]) + 160
        me = bpy.data.meshes.new("Brume")
        import bmesh as _bm
        b = _bm.new()
        _bm.ops.create_cube(b, size=1.0)
        b.to_mesh(me)
        b.free()
        ob = bpy.data.objects.new("Brume", me)
        ob.scale = (span, span, 90)
        ob.location = (0, 0, 44.9)
        vm = bpy.data.materials.new("Brume")
        vm.use_nodes = True
        vnt = vm.node_tree
        vnt.nodes.remove(vnt.nodes["Principled BSDF"])
        pv = vnt.nodes.new("ShaderNodeVolumePrincipled")
        pv.inputs["Density"].default_value = haze
        pv.inputs["Anisotropy"].default_value = 0.55
        pv.inputs["Color"].default_value = (0.85, 0.87, 0.9, 1)
        vnt.links.new(pv.outputs[0], vnt.nodes["Material Output"].inputs["Volume"])
        me.materials.append(vm)
        col.objects.link(ob)
        scn.cycles.volume_step_rate = 4.0
        scn.cycles.volume_bounces = 0
    lights = 0
    strip = rs.mat_basic("Rampe_LED", "#ffffff", 0.2, emit="#fff4e2", emit_s=60.0)
    housing = rs.mat_basic("Projecteur_corps", "#2a2d31", 0.5, metal=0.6)
    for t in layout["tribunes"]:
        roof = t.get("roof")
        if not roof:
            continue
        mb = rs.MB()
        Hu = rs.roof_under(roof, t["pieces"])
        sf = roof.get("structure")
        D = (sf or {}).get("depth", 2.4) if sf else 0.0
        und = bool(roof.get("undulation"))
        for pi, p in enumerate(t["pieces"]):
            Lp = rs.piece_len(p, roof["frontV"]) or 1
            n = max(1, int(Lp / 6))
            fv = roof["frontV"]
            if not sf:
                # rampe de projecteurs sous la rive : poutre support sombre + têtes LED individuelles éblouissantes
                if not und:
                    hb = roof["frontH"] - roof["fascia"]
                    mb.box_local(p, 0, 1, fv + 0.3, fv + 1.1, hb - 0.25, hb, housing)
                nl = max(2, int(Lp / 1.3))
                for i in range(nl):
                    tt = (i + 0.5) / nl
                    dt = 0.32 / Lp
                    hb = Hu(pi, tt, fv + 0.8) + roof["thickness"] - roof["fascia"]
                    mb.box_local(p, tt - dt, tt + dt, fv + 0.35, fv + 1.0, hb - 0.75, hb - (0.25 if not und else 0.0), housing)
                    mb.box_local(p, tt - dt * 0.8, tt + dt * 0.8, fv + 0.42, fv + 0.93, hb - 0.8, hb - 0.74, strip)
            for i in range(n):
                tt = (i + 0.5) / n
                (x, z), nrm = rs.piece_at(p, tt, fv + 0.6 + (1.5 if sf else 0))
                h = (Hu(pi, tt, fv + 2.3) - D - 0.9) if sf else (Hu(pi, tt, fv + 0.8) + roof["thickness"] - roof["fascia"] - 0.4)
                pos = rs.wb(x, h, z)
                aim = rs.wb(0.25 * x, 0, 0.25 * z)
                ld = bpy.data.lights.new(f"Projecteur_{t['id']}_{lights}", "AREA")
                ld.shape = "RECTANGLE"
                ld.size, ld.size_y = 3.0, 0.8
                ld.energy = 1700 * strength
                ld.color = (1.0, 0.97, 0.92)
                ld.spread = math.radians(70)
                lo = bpy.data.objects.new(ld.name, ld)
                lo.location = pos
                lo.rotation_euler = (aim - pos).to_track_quat("-Z", "Y").to_euler()
                col.objects.link(lo)
                lights += 1
        mb.build(f"Rampe_{t['id']}", col)
        # éclairage des gradins depuis la sous-face du toit
        for pi, p in enumerate(t["pieces"]):
            vmid = (roof["frontV"] + roof["backV"]) / 2
            Lp = rs.piece_len(p, vmid) or 1
            n = max(1, int(Lp / 12))
            for i in range(n):
                (x, z), _ = rs.piece_at(p, (i + 0.5) / n, vmid)
                h = Hu(pi, (i + 0.5) / n, vmid) - D - 0.5
                if sf:
                    # éclairage architectural de la charpente (vers le haut) : sous-face lumineuse et neutre
                    lu = bpy.data.lights.new("Eclairage_charpente", "AREA")
                    lu.size, lu.size_y = 8.0, 4.0
                    lu.shape = "RECTANGLE"
                    lu.energy = 260 * strength
                    lu.color = (0.95, 0.97, 1.0)
                    lo = bpy.data.objects.new("Eclairage_charpente", lu)
                    lo.location = rs.wb(x, h - 2.5, z)
                    lo.rotation_euler = (math.pi, 0, 0)
                    col.objects.link(lo)
                ld = bpy.data.lights.new("Eclairage_gradins", "AREA")
                ld.size, ld.size_y = 6.0, 2.0
                ld.shape = "RECTANGLE"
                ld.energy = 900 * strength
                ld.color = (1.0, 0.95, 0.88)
                lo = bpy.data.objects.new("Eclairage_gradins", ld)
                lo.location = rs.wb(x, h, z)
                lo.rotation_euler = (0, 0, 0)  # orientée vers le bas
                col.objects.link(lo)
    # stades sans toit sur une tribune : mâts d'éclairage d'appoint
    if lights < 8:
        for sx in (-1, 1):
            for sz in (-1, 1):
                ld = bpy.data.lights.new("Mat", "AREA")
                ld.size = 6
                ld.energy = 900000 * strength
                lo = bpy.data.objects.new("Mat", ld)
                lo.location = rs.wb(sx * 75, 40, sz * 55)
                lo.rotation_euler = (Vector((0, 0, 0)) - lo.location).to_track_quat("-Z", "Y").to_euler()
                col.objects.link(lo)
    return lights


def build_ribbons(layout, M, col):
    """Rubans LED (texte aux couleurs du club) sur le bandeau des niveaux supérieurs et en rive de toit."""
    cc = layout.get("clubColors") or ["#0b3d91", "#ffffff"]
    text = layout.get("field", {}).get("ribbonText") or layout.get("field", {}).get("boardText") or layout.get("club", "")
    img = rs.text_texture(text, [cc[0], "#0d1220", cc[1 % len(cc)], "#0d1220"], 2048, 96, f"ruban_{layout['id']}")
    mat = rs.led_material("Ruban_LED", img, 3.0)
    n = 0
    for t in layout["tribunes"]:
        for tier in t["tiers"]:
            if not tier.get("upper"):
                continue
            f = tier["rows"][0]
            pcs = [t["pieces"][i] for i in tier["pieces"]]
            mb = rs.MB()
            acc = 0.0
            for p in pcs:
                L = rs.piece_len(p, f["vFront"]) or 1
                steps = rs.piece_steps(p)
                for a, b in zip(steps, steps[1:]):
                    v = f["vFront"] - 0.08
                    h0, h1 = f["floor"] - tier["fasciaDepth"] + 0.15, f["floor"] - 0.12
                    c = [rs.P(p, a, v, h0), rs.P(p, b, v, h0), rs.P(p, b, v, h1), rs.P(p, a, v, h1)]
                    vs = [mb.bm.verts.new(x) for x in c]
                    u0, u1 = -(acc + a * L) / 30, -(acc + b * L) / 30  # lisible depuis le terrain et la tribune opposée
                    mb.face(vs, mat, [(u0, 0), (u1, 0), (u1, 1), (u0, 1)])
                acc += L
            mb.build(f"Ruban_{t['id']}_{tier['index']}", col)
            n += 1
    return n


def build_banners(layout, col, count=4):
    """Bannières verticales suspendues sous la toiture des tribunes principales (couleurs du club)."""
    cc = layout.get("clubColors") or ["#0b3d91", "#d6001c"]
    from PIL import Image, ImageDraw
    w, h = 128, 384
    im = Image.new("RGB", (w, h), cc[1 % len(cc)])
    d = ImageDraw.Draw(im)
    d.rectangle([w * 0.3, 0, w * 0.7, h], fill=cc[0])
    d.polygon([(0, h * 0.85), (w / 2, h), (w, h * 0.85), (w, h), (0, h)], fill=(0, 0, 0))
    path = os.path.join(tempfile.gettempdir(), f"banniere_{layout['id']}.png")
    im.save(path)
    img = bpy.data.images.load(path, check_existing=True)
    m = bpy.data.materials.new("Banniere")
    m.use_nodes = True
    tex = m.node_tree.nodes.new("ShaderNodeTexImage")
    tex.image = img
    bsdf = m.node_tree.nodes["Principled BSDF"]
    m.node_tree.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.9
    if "Sheen Weight" in bsdf.inputs:
        bsdf.inputs["Sheen Weight"].default_value = 0.4
    placed = 0
    for t in layout["tribunes"][:2]:
        roof = t.get("roof")
        if not roof:
            continue
        line = next((p for p in t["pieces"] if p["type"] == "line"), None)
        if not line:
            continue
        for i in range(count):
            tt = (i + 1) / (count + 1)
            (x, z), nrm = rs.piece_at(line, tt, roof["frontV"] + 1.5)
            top = roof["frontH"] - roof["fascia"] - 0.3
            bw, bh = 2.6, 7.5
            mb = rs.MB()
            right = Vector((nrm[1], nrm[0], 0))
            c0 = rs.wb(x, top - bh, z)
            vs = [mb.bm.verts.new(c0 + right * sx * bw / 2 + Vector((0, 0, sz * bh))) for sx, sz in ((-1, 0), (1, 0), (1, 1), (-1, 1))]
            mb.face(vs, m, [(0, 0), (1, 0), (1, 1), (0, 1)])
            mb.build(f"Banniere_{t['id']}_{i}", col)
            placed += 1
    return placed
