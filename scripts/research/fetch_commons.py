#!/usr/bin/env python3
"""
Photos réelles d'un stade (Wikimedia Commons) pour comparer les vues « depuis la place » :
télécharge les N photos les plus pertinentes (vignettes 1280 px) + une planche contact.

  python3 scripts/research/fetch_commons.py /tmp/refs/lens "Stade Bollaert-Delelis" [--n 24] [--extra "tribune"]

La planche est <out>/planche.jpg (photos numérotées) ; les crédits/licences sont dans <out>/sources.json.
"""
import argparse
import io
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request

from PIL import Image, ImageDraw

API = "https://commons.wikimedia.org/w/api.php"
UA = {"User-Agent": "stadium-viewer-research/1.0 (reference photos)"}


def get(url, timeout=60):
    """GET avec reprise (Commons limite le débit : 429 → attente croissante)."""
    for k in range(6):
        try:
            time.sleep(1.0)
            return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout).read()
        except urllib.error.HTTPError as e:
            if e.code not in (429, 503) or k == 5:
                raise
            time.sleep(5 * 2 ** k)


def api(**params):
    params.update(format="json")
    return json.loads(get(API + "?" + urllib.parse.urlencode(params), 40))


def search(q, n):
    r = api(action="query", generator="search", gsrsearch=f"{q} filetype:bitmap", gsrnamespace=6, gsrlimit=n,
            prop="imageinfo", iiprop="url|size|extmetadata", iiurlwidth=1280)
    pages = sorted((r.get("query") or {}).get("pages", {}).values(), key=lambda p: p.get("index", 0))
    return pages


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("name", help="nom du stade (plusieurs requêtes sont dérivées)")
    ap.add_argument("--n", type=int, default=24)
    ap.add_argument("--extra", default="")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    queries = [f'"{a.name}" intérieur', f'"{a.name}" tribune', f'"{a.name}" match', f'"{a.name}" interior', a.name]
    if a.extra:
        queries.insert(0, f'"{a.name}" {a.extra}')
    seen, items = set(), []
    for q in queries:
        for p in search(q, 30):
            ii = (p.get("imageinfo") or [{}])[0]
            if p["title"] in seen or not ii.get("thumburl") or ii.get("width", 0) < 800:
                continue
            seen.add(p["title"])
            meta = ii.get("extmetadata", {})
            items.append({"title": p["title"], "url": ii["thumburl"], "page": ii.get("descriptionurl"),
                          "author": (meta.get("Artist") or {}).get("value", ""),
                          "license": (meta.get("LicenseShortName") or {}).get("value", "")})
            if len(items) >= a.n:
                break
        if len(items) >= a.n:
            break
    thumbs = []
    for i, it in enumerate(items, 1):
        try:
            raw = get(it["url"])
            im = Image.open(io.BytesIO(raw)).convert("RGB")
        except Exception as e:  # noqa: BLE001
            print("échec", it["title"], e)
            continue
        it["file"] = f"{i:02d}.jpg"
        im.save(os.path.join(a.out, it["file"]), quality=88)
        t = im.copy()
        t.thumbnail((400, 300))
        d = ImageDraw.Draw(t)
        d.rectangle((0, 0, 28, 16), fill=(0, 0, 0))
        d.text((4, 3), f"{i:02d}", fill="yellow")
        thumbs.append(t)
    json.dump(items, open(os.path.join(a.out, "sources.json"), "w"), indent=1, ensure_ascii=False)
    if thumbs:
        cols = 4
        rows = (len(thumbs) + cols - 1) // cols
        sheet = Image.new("RGB", (cols * 400, rows * 300), (20, 20, 20))
        for k, t in enumerate(thumbs):
            sheet.paste(t, ((k % cols) * 400, (k // cols) * 300))
        sheet.save(os.path.join(a.out, "planche.jpg"), quality=85)
    print(f"{len(thumbs)} photos dans {a.out} (planche.jpg, sources.json)")


if __name__ == "__main__":
    main()
