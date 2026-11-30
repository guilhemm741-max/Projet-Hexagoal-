"""
Extrait les places d'un modèle de stade EXISTANT (ouvert dans Blender) vers un
layout.json compatible avec le visualiseur web.

À utiliser pour reprendre les modèles déjà présents sur le site : on conserve
leur numérotation (tribune, bloc, rang, place) et on récupère la position
exacte de chaque siège dans le modèle.

Les sièges sont reconnus :
  1. par propriétés personnalisées  : seat = "T/B/R/N"  ou  tribune, block, row, n ;
  2. sinon par nom d'objet, via --pattern (expression régulière avec les groupes
     nommés tribune, block, row, n). Par défaut :
        Siege_<bloc>_<rang>_<n>  dans une collection/parent Tribune_<id>
        ou  Seat.<tribune>.<bloc>.<rang>.<n>

La position utilisée est le dessus du coussin. Si l'origine de vos sièges est
ailleurs (au sol par ex.), corrigez avec --seat-offset (en mètres, axe Z).

  blender ancien_stade.blend -b -P blender/extract_seats.py -- \
      --out public/stadiums/mon-stade/layout.json --id mon-stade --name "Mon stade" \
      [--pattern "Seat\\.(?P<tribune>[^.]+)\\.(?P<block>[^.]+)\\.(?P<row>[^.]+)\\.(?P<n>\\d+)"] \
      [--seat-offset 0.45] [--pitch 105x68]
"""

import argparse
import json
import math
import re
import sys
from collections import defaultdict

import bpy

DEFAULT_PATTERNS = [
    r"^Seat[._](?P<tribune>[^._]+)[._](?P<block>[^._]+)[._](?P<row>[^._]+)[._](?P<n>\d+)",
    r"^Si[eè]ge[._](?P<block>[^._]+)[._](?P<row>[^._]+)[._](?P<n>\d+)",
]


def tribune_of(obj):
    o = obj
    while o is not None:
        if o.get("tribune"):
            return str(o["tribune"])
        m = re.match(r"^Tribune[._](.+)$", o.name)
        if m:
            return m.group(1)
        o = o.parent
    for c in obj.users_collection:
        m = re.match(r"^Tribune[._](.+)$", c.name)
        if m:
            return m.group(1)
    return None


def natural(s):
    return [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", str(s))]


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--id", required=True)
    ap.add_argument("--name", default=None)
    ap.add_argument("--pattern", action="append")
    ap.add_argument("--seat-offset", type=float, default=0.0)
    ap.add_argument("--pitch", default="105x68")
    args = ap.parse_args(argv)
    patterns = [re.compile(p) for p in (args.pattern or DEFAULT_PATTERNS)]

    seats = []
    for obj in bpy.data.objects:
        d = None
        if obj.get("seat"):
            parts = str(obj["seat"]).split("/")
            if len(parts) == 4:
                d = dict(zip(("tribune", "block", "row", "n"), parts))
        elif all(k in obj for k in ("tribune", "block", "row", "n")):
            d = {k: str(obj[k]) for k in ("tribune", "block", "row", "n")}
        else:
            for p in patterns:
                m = p.match(obj.name)
                if m:
                    d = m.groupdict()
                    break
        if not d:
            continue
        if not d.get("tribune"):
            d["tribune"] = tribune_of(obj) or "T"
        w = obj.matrix_world.translation
        # Blender (Z haut) -> web/glTF (Y haut)
        p = [round(w.x, 3), round(w.z + args.seat_offset, 3), round(-w.y, 3)]
        seats.append({**d, "n": int(d["n"]), "p": p})

    if not seats:
        raise SystemExit("Aucun siège reconnu : vérifiez les noms d'objets ou --pattern.")

    tree = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
    for s in seats:
        tree[s["tribune"]][s["block"]][s["row"]].append({"n": s["n"], "p": s["p"]})

    L, W = (float(x) for x in args.pitch.lower().split("x"))
    tribunes = []
    for tid in sorted(tree, key=natural):
        pts = [s["p"] for s in seats if s["tribune"] == tid]
        cx = sum(p[0] for p in pts) / len(pts)
        cz = sum(p[2] for p in pts) / len(pts)
        ln = math.hypot(cx, cz) or 1
        facing = [round(-cx / ln, 4), 0, round(-cz / ln, 4)]
        blocks = []
        for bid in sorted(tree[tid], key=natural):
            rows = [{"label": r, "seats": sorted(tree[tid][bid][r], key=lambda s: s["n"])}
                    for r in sorted(tree[tid][bid], key=natural)]
            blocks.append({"id": bid, "name": f"Bloc {bid}", "tier": 0, "rows": rows})
        tribunes.append({
            "id": tid, "name": f"Tribune {tid}", "color": "#1f4fa3",
            "frame": {"origin": [round(cx, 3), 0, round(cz, 3)], "n": [-facing[0], 0, -facing[2]],
                      "t": [-facing[2], 0, facing[0]], "facing": facing},
            "tiers": [], "roof": None, "blocks": blocks,
        })

    layout = {
        "format": "hexagoal-stadium-layout", "version": 1, "id": args.id, "name": args.name or args.id,
        "pitch": {"length": L, "width": W, "runoff": {"ends": 8, "sides": 7}},
        "eye": {"seatHeight": 0.45, "eyeAboveSeat": 0.75},
        "seatCount": len(seats), "tribunes": tribunes, "fromModel": True,
    }
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(layout, fh, ensure_ascii=False)
    print(f"{len(seats)} places extraites ({len(tribunes)} tribunes) -> {args.out}")


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
