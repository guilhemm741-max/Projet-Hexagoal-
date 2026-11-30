"""Build dist/Hexagoal-TV.pptx from build/bg/*.jpg + build/text.json (run tools/export.cjs first).

Each slide = the designed background (photos, shapes, posters) as one picture
+ every text block as a native, editable PowerPoint text box placed where the
browser drew it, with the same fonts, colours, sizes and line breaks.
"""
import json, re
from pathlib import Path
from pptx import Presentation
from pptx.util import Emu, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR, MSO_AUTO_SIZE

ROOT = Path(__file__).resolve().parent.parent
PX = 6350  # EMU per CSS px on a 13.333 in / 1920 px slide
ASCENT = {"Inter": 1.31}  # measured against a LibreOffice render

def font_name(family, weight):
    if family == "Inter":
        return {400: ("Inter", False), 500: ("Inter Medium", False), 600: ("Inter SemiBold", False),
                700: ("Inter", True), 800: ("Inter ExtraBold", False), 900: ("Inter Black", False)}.get(weight, ("Inter", weight >= 700))
    if family == "Barlow Condensed":
        return {500: ("Barlow Condensed Medium", False), 600: ("Barlow Condensed SemiBold", False),
                700: ("Barlow Condensed", True), 800: ("Barlow Condensed ExtraBold", False),
                900: ("Barlow Condensed Black", False)}.get(weight, ("Barlow Condensed", weight >= 700))
    if family == "Barlow":
        return {400: ("Barlow", False), 500: ("Barlow Medium", False), 600: ("Barlow SemiBold", False),
                700: ("Barlow", True)}.get(weight, ("Barlow", weight >= 700))
    if family == "JetBrains Mono":
        return {500: ("JetBrains Mono Medium", False), 700: ("JetBrains Mono", True)}.get(weight, ("JetBrains Mono", weight >= 700))
    return (family, weight >= 700)

def rgb(css):
    m = re.findall(r"[\d.]+", css)
    return RGBColor(int(float(m[0])), int(float(m[1])), int(float(m[2])))

def main():
    data = json.loads((ROOT / "build/text.json").read_text())
    prs = Presentation()
    prs.slide_width, prs.slide_height = Emu(1920 * PX), Emu(1080 * PX)
    blank = prs.slide_layouts[6]
    for i, sd in enumerate(data, 1):
        s = prs.slides.add_slide(blank)
        s.shapes.add_picture(str(ROOT / f"build/bg/s{i:02d}.jpg"), 0, 0, prs.slide_width, prs.slide_height)
        for b in sd["blocks"]:
            slack = b["w"] * 0.06 + 14
            w = b["w"] + slack
            x = b["x"]
            if b["align"] == "center": x -= slack / 2
            elif b["align"] in ("right", "end"): x -= slack
            first = next(r["s"] for r in b["runs"] if not r.get("br"))
            # PowerPoint/LibreOffice put the first glyph top at box_top + line_spacing - k*font_size
            # (k measured per family); shift the box so glyphs land where the browser drew them.
            k = ASCENT.get(first["family"], 1.25)
            y = b["y"] - (b["lineHeight"] - k * first["size"])
            tb = s.shapes.add_textbox(Emu(int(x * PX)), Emu(int(y * PX)), Emu(int(w * PX)), Emu(int(max(b["h"], 10) * PX)))
            tf = tb.text_frame
            tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
            tf.word_wrap = True
            tf.auto_size = MSO_AUTO_SIZE.NONE
            tf.vertical_anchor = MSO_ANCHOR.TOP
            p = tf.paragraphs[0]
            p.alignment = {"center": PP_ALIGN.CENTER, "right": PP_ALIGN.RIGHT, "end": PP_ALIGN.RIGHT}.get(b["align"], PP_ALIGN.LEFT)
            p.line_spacing = Pt(b["lineHeight"] * 0.5)
            after_br = False
            for r in b["runs"]:
                if r.get("br"):
                    p.add_line_break(); after_br = True; continue
                t = r["t"].lstrip() if after_br else r["t"]
                after_br = False
                if not t: continue
                st = r["s"]
                run = p.add_run(); run.text = t
                f = run.font
                name, bold = font_name(st["family"], st["weight"])
                f.name, f.bold, f.italic = name, bold, st["italic"]
                f.size = Pt(st["size"] * 0.5)
                f.color.rgb = rgb(st["color"])
                rPr = run._r.get_or_add_rPr()
                if st["upper"]: rPr.set("cap", "all")
                if st["spacing"]: rPr.set("spc", str(int(round(st["spacing"] * 50))))
        s.name = sd["name"]
    out = ROOT / "dist/Hexagoal-TV.pptx"
    prs.save(out)
    print("saved", out, len(data), "slides")

if __name__ == "__main__":
    main()
