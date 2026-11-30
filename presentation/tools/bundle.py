"""Inline every asset of deck.html into one self-contained file: dist/Hexagoal-TV.html"""
import base64, re
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
MIME = {".jpg": "image/jpeg", ".png": "image/png", ".ttf": "font/ttf"}
html = (ROOT / "deck.html").read_text()
def uri(rel):
    p = ROOT / rel
    return f"data:{MIME[p.suffix]};base64," + base64.b64encode(p.read_bytes()).decode()
cache = {}
def sub(m):
    rel = m.group(2)
    cache.setdefault(rel, uri(rel))
    return m.group(1) + cache[rel] + m.group(3)
html = re.sub(r'(src=")(assets/[^"]+)(")', sub, html)
html = re.sub(r'(url\()(assets/[^)]+)(\))', sub, html)
out = ROOT / "dist/Hexagoal-TV.html"
out.write_text(html)
print(out, round(out.stat().st_size / 1e6, 2), "MB")
