#!/usr/bin/env python3
"""
Collecte documentaire des stades de Ligue 1 :
  - fiche Wikipédia (coordonnées + wikitext de l'infobox / description) ;
  - emprise du stade dans OpenStreetMap (polygone via Nominatim) ;
  - mosaïque d'imagerie satellite (Esri World Imagery) centrée sur le stade ;
  - mesures dérivées : orientation et dimensions du plus petit rectangle englobant.

Les données brutes vont dans un dossier de travail (non versionné) ; seules
les mesures synthétiques (research.json) sont conservées dans le dépôt.

  python3 scripts/research/fetch_stadiums.py <dossier_sortie>
"""
import io
import json
import math
import os
import subprocess
import sys
import time
import urllib.parse

from PIL import Image

UA = "hexagoal-stadium-research/1.0 (educational 3D reconstruction)"

STADIUMS = [
    ("psg", "Parc des Princes", "Parc des Princes", "Paris"),
    ("lens", "Stade Bollaert-Delelis", "Stade Bollaert-Delelis", "Lens"),
    ("lille", "Stade Pierre-Mauroy", "Stade Pierre-Mauroy", "Villeneuve-d'Ascq"),
    ("lyon", "Parc Olympique lyonnais", "Groupama Stadium", "Décines-Charpieu"),
    ("marseille", "Stade Vélodrome", "Stade Vélodrome", "Marseille"),
    ("rennes", "Roazhon Park", "Roazhon Park", "Rennes"),
    ("monaco", "Stade Louis-II", "Stade Louis II", "Monaco"),
    ("strasbourg", "Stade de la Meinau", "Stade de la Meinau", "Strasbourg"),
    ("toulouse", "Stadium de Toulouse", "Stadium de Toulouse", "Toulouse"),
    ("lorient", "Stade du Moustoir", "Stade du Moustoir", "Lorient"),
    ("parisfc", "Stade Jean-Bouin (Paris)", "Stade Jean-Bouin", "Paris"),
    ("brest", "Stade Francis-Le Blé", "Stade Francis Le Blé", "Brest"),
    ("angers", "Stade Raymond-Kopa", "Stade Raymond Kopa", "Angers"),
    ("lehavre", "Stade Océane", "Stade Océane", "Le Havre"),
    ("auxerre", "Stade de l'Abbé-Deschamps", "Stade de l'Abbé Deschamps", "Auxerre"),
    ("nice", "Allianz Riviera", "Allianz Riviera", "Nice"),
    ("troyes", "Stade de l'Aube", "Stade de l'Aube", "Troyes"),
    ("lemans", "Stade Marie-Marvingt", "Stade Marie-Marvingt", "Le Mans"),
]


# Coordonnées de secours (si l'emprise OSM n'est pas trouvée par nom)
FORCE = {"lille": (50.6119, 3.1305), "troyes": (48.3076, 4.0988), "auxerre": (47.7871, 3.5885)}
FALLBACK = {"auxerre": (47.7868, 3.5884), "troyes": (48.3076, 4.0987), "lemans": (47.9573, 0.2246), "nice": (43.7051, 7.1925)}


def get(url, binary=False, tries=6):
    """GET via curl (proxy + CA de l'environnement), avec attente progressive si limitation de débit."""
    for k in range(tries):
        out = subprocess.run(["curl", "-s", "-L", "--max-time", "60", "-A", UA, "-w", "\n%{http_code}", url],
                             capture_output=True)
        body, _, code = out.stdout.rpartition(b"\n")
        if code == b"200":
            return body if binary else body.decode("utf-8")
        wait = 20 * (k + 1)
        print(f"  HTTP {code.decode() or 'erreur'} sur {url[:70]}… nouvel essai dans {wait}s")
        time.sleep(wait)
    raise RuntimeError(f"HTTP échec {url}")


def wiki(title):
    q = urllib.parse.urlencode({"action": "query", "prop": "coordinates|revisions", "rvprop": "content",
                                "rvslots": "main", "titles": title, "format": "json", "formatversion": 2, "redirects": 1})
    d = json.loads(get(f"https://fr.wikipedia.org/w/api.php?{q}"))
    p = d["query"]["pages"][0]
    c = p.get("coordinates", [{}])[0]
    return {"title": p["title"], "lat": c.get("lat"), "lon": c.get("lon"),
            "wikitext": p["revisions"][0]["slots"]["main"]["content"]}


def nominatim(name, city, lat, lon):
    for q in (f"{name}, {city}", name):
        params = urllib.parse.urlencode({"q": q, "format": "json", "polygon_geojson": 1, "limit": 5})
        res = json.loads(get(f"https://nominatim.openstreetmap.org/search?{params}"))
        time.sleep(1.2)
        best = None
        for r in res:
            if r.get("geojson", {}).get("type") not in ("Polygon", "MultiPolygon"):
                continue
            d = math.hypot(float(r["lat"]) - lat, float(r["lon"]) - lon) if lat else 0
            if d < 0.01 and (best is None or (r.get("class") == "leisure" and best.get("class") != "leisure")):
                best = r
        if best:
            return best
    return None


def to_local(lon, lat, lon0, lat0):
    k = 111320.0
    return ((lon - lon0) * k * math.cos(math.radians(lat0)), (lat - lat0) * 110540.0)


def min_rect(pts):
    """Rectangle englobant d'aire minimale (rotating calipers simplifié par balayage d'angle)."""
    best = None
    for deg10 in range(0, 1800):
        a = math.radians(deg10 / 10)
        c, s = math.cos(a), math.sin(a)
        xs = [x * c + y * s for x, y in pts]
        ys = [-x * s + y * c for x, y in pts]
        w, h = max(xs) - min(xs), max(ys) - min(ys)
        if best is None or w * h < best[0]:
            best = (w * h, deg10 / 10, w, h)
    _, ang, w, h = best
    if h > w:
        ang, w, h = (ang + 90) % 180, h, w
    return {"long_axis_bearing_from_east_deg": round(ang, 1), "length_m": round(w, 1), "width_m": round(h, 1)}


def deg2tile(lat, lon, z):
    n = 2 ** z
    x = (lon + 180) / 360 * n
    y = (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n
    return x, y


def mosaic(lat, lon, z=18, half=2):
    cx, cy = deg2tile(lat, lon, z)
    tx, ty = int(cx), int(cy)
    img = Image.new("RGB", (256 * (2 * half + 1), 256 * (2 * half + 1)))
    for i in range(-half, half + 1):
        for j in range(-half, half + 1):
            url = f"https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{ty + j}/{tx + i}"
            try:
                t = Image.open(io.BytesIO(get(url, binary=True)))
                img.paste(t, ((i + half) * 256, (j + half) * 256))
            except Exception as e:  # noqa
                print("  tuile manquante", e)
    mpp = 156543.03392 * math.cos(math.radians(lat)) / 2 ** z
    # position (pixels) du centre demandé dans la mosaïque
    px = (cx - tx + half) * 256
    py = (cy - ty + half) * 256
    return img, mpp, (px, py)


def main(out):
    os.makedirs(out, exist_ok=True)
    summary = {}
    only = set(a for a in sys.argv[2:] if not a.startswith("--"))
    for sid, title, osm_name, city in STADIUMS:
        if only and sid not in only:
            continue
        print(f"== {sid}", flush=True)
        time.sleep(1)
        wpath = os.path.join(out, f"{sid}.wiki.txt")
        if "--wiki" in sys.argv:
            w = wiki(title)
            with open(wpath, "w", encoding="utf-8") as fh:
                fh.write(w["wikitext"])
            continue
        w = {"title": title, "lat": None, "lon": None}
        n = None if sid in FORCE else nominatim(osm_name, city, None, None)
        rec = {"id": sid, "wikipedia": w["title"], "lat": w["lat"], "lon": w["lon"]}
        if n:
            geo = n["geojson"]
            ring = geo["coordinates"][0] if geo["type"] == "Polygon" else geo["coordinates"][0][0]
            lat0, lon0 = float(n["lat"]), float(n["lon"])
            pts = [to_local(x, y, lon0, lat0) for x, y in ring]
            rec.update({"osm": f"{n['osm_type']}/{n['osm_id']}", "osm_class": f"{n['class']}={n['type']}",
                        "center": [lat0, lon0], "footprint_local_m": [[round(x, 1), round(y, 1)] for x, y in pts]})
            rec.update(min_rect(pts))
            with open(os.path.join(out, f"{sid}.osm.json"), "w") as fh:
                json.dump(n, fh)
        lat, lon = FORCE.get(sid) or rec.get("center") or FALLBACK.get(sid, (w["lat"], w["lon"]))
        rec.setdefault("center", [lat, lon])
        img, mpp, c = mosaic(lat, lon, 18, 2)
        img.save(os.path.join(out, f"{sid}.sat.jpg"), quality=88)
        rec["sat"] = {"zoom": 18, "m_per_px": round(mpp, 4), "center_px": [round(c[0], 1), round(c[1], 1)], "size_px": img.size[0]}
        summary[sid] = rec
        print("  ", {k: rec.get(k) for k in ("osm", "length_m", "width_m", "long_axis_bearing_from_east_deg")})
    if summary:
        path = os.path.join(out, "research.json")
        old = json.load(open(path)) if os.path.exists(path) else {}
        old.update(summary)
        with open(path, "w") as fh:
            json.dump(old, fh, indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "research")
