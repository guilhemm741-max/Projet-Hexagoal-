"""Vue satellite (Esri World Imagery, zoom 18) de chaque stade : <out>/<id>.jpg, 340 m de côté, nord en haut.
  python3 scripts/research/fetch_aerial.py /tmp/aerial [id ...]
"""
import json, glob, math, io, sys, urllib.request
from PIL import Image
OUT = sys.argv[1]
ONLY = sys.argv[2:]  # identifiants de stades (facultatif)
Z = 18
def tile(lat, lon):
    n = 2 ** Z
    x = (lon + 180) / 360 * n
    y = (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n
    return x, y
for f in sorted(glob.glob('public/stadiums/*/stadium.config.json')):
    c = json.load(open(f))
    if 'stands' not in c or (ONLY and c['id'] not in ONLY): continue
    lat, lon = c['location']['lat'], c['location']['lon']
    fx, fy = tile(lat, lon)
    cx, cy = int(fx), int(fy)
    N = 3
    im = Image.new('RGB', (256 * (2 * N + 1),) * 2)
    for dx in range(-N, N + 1):
        for dy in range(-N, N + 1):
            u = f"https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{Z}/{cy+dy}/{cx+dx}"
            req = urllib.request.Request(u, headers={"User-Agent": "stadium-viewer"})
            t = Image.open(io.BytesIO(urllib.request.urlopen(req, timeout=30).read())).convert('RGB')
            im.paste(t, ((dx + N) * 256, (dy + N) * 256))
    px = (fx - cx + N) * 256; py = (fy - cy + N) * 256
    mpp = 156543.03 * math.cos(math.radians(lat)) / 2 ** Z
    half = int(170 / mpp)
    crop = im.crop((int(px - half), int(py - half), int(px + half), int(py + half))).resize((800, 800))
    crop.save(f"{OUT}/{c['id']}.jpg", quality=88)
    print(c['id'], round(mpp, 3))
