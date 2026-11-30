"""
Bibliothèque de supporters réalistes pour les rendus de stade.

Source : Microsoft Rocketbox Avatar Library (licence MIT,
https://github.com/microsoft/Microsoft-Rocketbox) — avatars humains scannés et
texturés, squelette Biped.

Pour chaque avatar : import FBX, réassociation et réduction des textures,
mise en pose du squelette (assis, assis poings levés, debout, bras levés,
applaudissements), puis « cuisson » en maillage statique orienté vers +Y,
origine = dessus du coussin du siège. Le résultat (crowd_library.blend)
est instancié par blender/real_stadium.py.

  python blender/crowd_library.py -- --src <Microsoft-Rocketbox/Assets/Avatars> \
      --out build/crowd_library.blend [--max 24] [--tex 1024]
"""
import argparse
import math
import os
import sys

import bpy  # noqa: I001
from mathutils import Matrix, Vector

POSES = {
    # direction (repère monde, avatar regardant -Y, Z haut) de chaque segment : os -> enfant
    "assis": {
        "Thigh": (0.06, -1.0, -0.08), "Calf": (0.0, -0.12, -1.0), "Foot": (0.0, -1.0, -0.15),
        "UpperArm": (0.12, -0.35, -1.0), "Forearm": (-0.25, -1.0, -0.2), "Spine": (0, 0.08, 1),
    },
    "assis_poings": {
        "Thigh": (0.06, -1.0, -0.08), "Calf": (0.0, -0.12, -1.0), "Foot": (0.0, -1.0, -0.15),
        "UpperArm": (0.35, -0.3, -0.6), "Forearm": (0.05, -0.4, 1.0), "Spine": (0, 0.0, 1),
    },
    "debout": {
        "Thigh": (0.03, -0.04, -1.0), "Calf": (0.0, 0.03, -1.0), "Foot": (0.0, -1.0, -0.15),
        "UpperArm": (0.12, -0.05, -1.0), "Forearm": (0.02, -0.45, -1.0), "Spine": (0, 0.0, 1),
    },
    "bras_leves": {
        "Thigh": (0.04, -0.04, -1.0), "Calf": (0.0, 0.03, -1.0), "Foot": (0.0, -1.0, -0.15),
        "UpperArm": (0.45, -0.15, 0.9), "Forearm": (0.12, -0.12, 1.0), "Spine": (0, 0.0, 1),
    },
    "applaudit": {
        "Thigh": (0.03, -0.04, -1.0), "Calf": (0.0, 0.03, -1.0), "Foot": (0.0, -1.0, -0.15),
        "UpperArm": (0.2, -0.55, -0.75), "Forearm": (-0.75, -0.6, 0.35), "Spine": (0, 0.0, 1),
    },
}
CHAINS = [
    ("Spine", "Bip01 Spine", "Bip01 Neck", None),
    ("Thigh", "Bip01 {s} Thigh", "Bip01 {s} Calf", None),
    ("Calf", "Bip01 {s} Calf", "Bip01 {s} Foot", None),
    ("Foot", "Bip01 {s} Foot", "Bip01 {s} Toe0", None),
    ("UpperArm", "Bip01 {s} UpperArm", "Bip01 {s} Forearm", None),
    ("Forearm", "Bip01 {s} Forearm", "Bip01 {s} Hand", None),
]
SEATED = ("assis", "assis_poings")


def relink_textures(src_dir, tex_size, cache):
    """Réassocie les textures (chemins d'export 3ds Max cassés) et les réduit."""
    from PIL import Image
    tex_dir = os.path.join(src_dir, "Textures")
    for img in bpy.data.images:
        base = os.path.basename(img.filepath.replace("\\", "/"))
        path = os.path.join(tex_dir, base)
        if not os.path.exists(path):
            continue
        out = os.path.join(cache, os.path.splitext(base)[0] + ".png")
        if not os.path.exists(out):
            im = Image.open(path)
            if max(im.size) > tex_size:
                im = im.resize((tex_size, tex_size), Image.LANCZOS)
            im.save(out)
        img.filepath = out
        img.reload()
        if "normal" in base or "specular" in base or "opacity" in base:
            img.colorspace_settings.name = "Non-Color"


def fix_materials(mesh):
    """Peau / vêtements : rugosité réaliste, normal map ; cheveux / cils : transparence."""
    for m in mesh.data.materials:
        if not m or not m.node_tree:
            continue
        nt = m.node_tree
        b = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if not b:
            continue
        imgs = {n.image.name.lower(): n for n in nt.nodes if n.type == "TEX_IMAGE" and n.image}
        # Le specular des Rocketbox ne se traduit pas bien : rugosité fixe
        for l in list(b.inputs["Roughness"].links):
            nt.links.remove(l)
        b.inputs["Roughness"].default_value = 0.55 if "head" in m.name else 0.8
        if "Specular IOR Level" in b.inputs:
            for l in list(b.inputs["Specular IOR Level"].links):
                nt.links.remove(l)
            b.inputs["Specular IOR Level"].default_value = 0.35
        if "head" in m.name and "Subsurface Weight" in b.inputs:
            b.inputs["Subsurface Weight"].default_value = 0.08
            b.inputs["Subsurface Radius"].default_value = (0.01, 0.004, 0.002)
        if "opacity" in m.name:
            col = next((n for k, n in imgs.items() if "opacity" in k), None)
            if col:
                nt.links.new(col.outputs["Color"], b.inputs["Base Color"])
                nt.links.new(col.outputs["Alpha"], b.inputs["Alpha"])
            if hasattr(m, "surface_render_method"):
                m.surface_render_method = "DITHERED"


TORSO_GROUPS = ("Bip01 Spine", "Bip01 Spine1", "Bip01 Spine2", "Bip01 L Clavicle", "Bip01 R Clavicle",
                "Bip01 L UpperArm", "Bip01 R UpperArm", "Bip01 Neck")


def torso_mask(mesh, out_path, size):
    """Masque UV du haut du corps (maillot) : faces dont l'os dominant est le tronc ou le haut des bras."""
    from PIL import Image, ImageDraw
    me = mesh.data
    gidx = {g.index: g.name for g in mesh.vertex_groups}
    dom = []
    for v in me.vertices:
        best = max(v.groups, key=lambda g: g.weight, default=None)
        dom.append(gidx.get(best.group) if best else None)
    uv = me.uv_layers.active.data
    body_slots = {i for i, m in enumerate(me.materials) if m and "body" in m.name}
    img = Image.new("L", (size, size), 0)
    d = ImageDraw.Draw(img)
    for poly in me.polygons:
        if poly.material_index not in body_slots:
            continue
        names = [dom[v] for v in poly.vertices]
        if sum(n in TORSO_GROUPS for n in names) < len(names) * 0.6:
            continue
        pts = [(uv[li].uv[0] * size, (1 - uv[li].uv[1]) * size) for li in poly.loop_indices]
        d.polygon(pts, fill=255)
    img.save(out_path)


def pose(arm, pose_name):
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="POSE")
    inv = arm.matrix_world.to_3x3().inverted()
    spec = POSES[pose_name]
    for key, bone_fmt, child_fmt, _ in CHAINS:
        for side in (("L", 1), ("R", -1)) if "{s}" in bone_fmt else ((None, 1),):
            s, sign = side
            bn = bone_fmt.format(s=s) if s else bone_fmt
            cn = child_fmt.format(s=s) if s else child_fmt
            pb, pc = arm.pose.bones.get(bn), arm.pose.bones.get(cn)
            if not pb or not pc:
                continue
            bpy.context.view_layer.update()
            d0 = (pc.head - pb.head).normalized()           # repère armature
            tx, ty, tz = spec[key]
            # cible exprimée dans le repère de l'armature (le côté droit est symétrique en X)
            d1 = (inv @ Vector((tx * sign, ty, tz))).normalized()
            q = d0.rotation_difference(d1)
            h = pb.head.copy()
            pb.matrix = Matrix.Translation(h) @ q.to_matrix().to_4x4() @ Matrix.Translation(-h) @ pb.matrix
    bpy.context.view_layer.update()
    bpy.ops.object.mode_set(mode="OBJECT")


def bake(arm, mesh, pose_name, name, lib_col):
    """Applique le squelette, oriente vers +Y et place l'origine sur le coussin."""
    deps = bpy.context.evaluated_depsgraph_get()
    ev = mesh.evaluated_get(deps)
    me = bpy.data.meshes.new_from_object(ev, preserve_all_data_layers=True, depsgraph=deps)
    me.transform(mesh.matrix_world)
    me.transform(Matrix.Rotation(math.pi, 4, "Z"))  # regard vers +Y
    # repères après pose
    pelvis = arm.matrix_world @ arm.pose.bones["Bip01 Pelvis"].head
    pelvis = Matrix.Rotation(math.pi, 4, "Z") @ pelvis
    zs = [v.co.z for v in me.vertices]
    if pose_name in SEATED:
        # bassin ~11 cm au-dessus du coussin, légèrement en arrière du centre du siège
        off = Vector((-pelvis.x, -0.04 - pelvis.y, 0.11 - pelvis.z))
    else:
        # debout devant son siège, pieds sur la marche (coussin à 0,45 m au-dessus)
        off = Vector((-pelvis.x, 0.18 - pelvis.y, -0.45 - min(zs)))
    me.transform(Matrix.Translation(off))
    for p in me.polygons:
        p.use_smooth = True
    o = bpy.data.objects.new(name, me)
    lib_col.objects.link(o)
    return o


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--max", type=int, default=24)
    ap.add_argument("--tex", type=int, default=1024)
    ap.add_argument("--poses", default="assis,assis_poings,debout,bras_leves,applaudit")
    args = ap.parse_args(argv)
    poses = args.poses.split(",")

    bpy.ops.wm.read_factory_settings(use_empty=True)
    lib_col = bpy.data.collections.new("Supporters")
    bpy.context.scene.collection.children.link(lib_col)
    cache = os.path.join(os.path.dirname(os.path.abspath(args.out)), "textures_supporters")
    os.makedirs(cache, exist_ok=True)

    avatars = []
    for group in ("Adults",):
        gdir = os.path.join(args.src, group)
        names = sorted(os.listdir(gdir))
        males = [n for n in names if n.startswith("Male")]
        females = [n for n in names if n.startswith("Female")]
        # alternance hommes / femmes (public majoritairement masculin : 2 pour 1)
        while (males or females) and len(avatars) < args.max:
            for pool, k in ((males, 2), (females, 1)):
                for _ in range(k):
                    if pool and len(avatars) < args.max:
                        avatars.append(os.path.join(gdir, pool.pop(0)))

    count = 0
    for adir in avatars:
        name = os.path.basename(adir)
        fbx = os.path.join(adir, "Export", f"{name}.fbx")
        if not os.path.exists(fbx):
            continue
        for pose_name in poses:
            before = set(bpy.data.objects)
            bpy.ops.import_scene.fbx(filepath=fbx)
            new = set(bpy.data.objects) - before
            arm = next(o for o in new if o.type == "ARMATURE")
            mesh = next(o for o in new if o.type == "MESH")
            relink_textures(adir, args.tex, cache)
            fix_materials(mesh)
            mask_path = os.path.join(cache, f"{name}_maillot_mask.png")
            if not os.path.exists(mask_path):
                torso_mask(mesh, mask_path, args.tex)
            body_img = next((n.image.filepath for m in mesh.data.materials if m and "body" in m.name and m.node_tree
                             for n in m.node_tree.nodes if n.type == "TEX_IMAGE" and n.image and "color" in n.image.filepath), "")
            pose(arm, pose_name)
            o = bake(arm, mesh, pose_name, f"{name}__{pose_name}", lib_col)
            o["avatar"] = name
            o["pose"] = pose_name
            o["body_color"] = body_img
            o["maillot_mask"] = mask_path
            o["assis"] = pose_name in SEATED
            for o in new:
                bpy.data.objects.remove(o, do_unlink=True)
            count += 1
        print(f"  {name} : {len(poses)} poses", flush=True)
    for a in list(bpy.data.armatures):
        if a.users == 0:
            bpy.data.armatures.remove(a)
    bpy.data.orphans_purge(do_recursive=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(args.out))
    print(f"Bibliothèque : {count} supporters posés -> {args.out}")


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:])
