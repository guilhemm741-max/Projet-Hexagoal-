#!/usr/bin/env python3
"""
Publie les rendus photoréalistes d'un stade pour le site :
renders/<id>/vue_XX.png (+ .json) -> public/stadiums/<id>/vues/vue_XX.jpg + manifest.json

  python3 scripts/publish_views.py psg lens ...
"""
import glob
import json
import os
import sys

from PIL import Image, ImageStat

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from postfx import postfx  # noqa: E402

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")


def publish(sid):
    src = os.path.join(ROOT, "renders", sid)
    dst = os.path.join(ROOT, "public", "stadiums", sid, "vues")
    os.makedirs(dst, exist_ok=True)
    views = []
    for old in glob.glob(os.path.join(dst, "vue_*.jpg")):
        os.remove(old)
    for old in glob.glob(os.path.join(dst, "bloc_*.jpg")):
        os.remove(old)
    pngs = sorted(glob.glob(os.path.join(src, "vue_*.png"))) + sorted(glob.glob(os.path.join(src, "blocs", "l*_*.png")))
    for png in pngs:
        meta_path = png[:-4] + ".json"
        if not os.path.exists(meta_path):
            continue
        meta = json.load(open(meta_path))
        name = os.path.basename(png)[:-4] + ".jpg"
        if os.path.basename(os.path.dirname(png)) == "blocs":
            name = "bloc_" + meta["seat"].split("/")[0] + "_" + meta["seat"].split("/")[1] + ".jpg"
        im = Image.open(png).convert("RGB")
        if ImageStat.Stat(im.convert("L")).mean[0] < 8:
            print(f"  {os.path.basename(png)} ignorée (caméra masquée, image noire)")
            continue
        im = postfx(im, seed=len(views))
        if im.width > 1600:
            im = im.resize((1600, round(im.height * 1600 / im.width)), Image.LANCZOS)
        im.save(os.path.join(dst, name), quality=86, optimize=True, progressive=True)
        im.resize((400, round(im.height * 400 / im.width)), Image.LANCZOS).save(
            os.path.join(dst, name.replace(".jpg", "_mini.jpg")), quality=80)
        views.append({"file": f"vues/{name}", "thumb": f"vues/{name.replace('.jpg', '_mini.jpg')}",
                      "seat": meta["seat"], "eye": meta["eye_web"], "focal": meta.get("focal_mm"),
                      "block": "/".join(meta["seat"].split("/")[:2])})
    with open(os.path.join(dst, "manifest.json"), "w", encoding="utf-8") as fh:
        json.dump({"stadium": sid, "views": views}, fh, indent=1)
    print(f"{sid} : {len(views)} vues publiées")


if __name__ == "__main__":
    for sid in sys.argv[1:]:
        publish(sid)
