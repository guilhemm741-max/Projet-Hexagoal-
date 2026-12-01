"""Contrôle qualité automatique d'un export.  usage : python3 qc.py fichier [fichier…]"""
import subprocess, sys, json, re
def run(a): return subprocess.run(a, capture_output=True, text=True)
for f in sys.argv[1:]:
    p = json.loads(run(['ffprobe', '-v', 'error', '-count_frames', '-show_streams', '-show_format', '-of', 'json', f]).stdout)
    v = next(s for s in p['streams'] if s['codec_type'] == 'video'); a = next(s for s in p['streams'] if s['codec_type'] == 'audio')
    e = run(['ffmpeg', '-nostats', '-i', f, '-filter_complex', '[0:a]ebur128=peak=true[o]', '-map', '[o]', '-f', 'null', '-']).stderr
    s = e[e.rfind('Summary:'):]
    I = re.search(r'I:\s+(-?[\d.]+) LUFS', s).group(1); LRA = re.search(r'LRA:\s+([\d.]+) LU', s).group(1); TP = re.search(r'Peak:\s+(-?[\d.]+) dBFS', s).group(1)
    bd = run(['ffmpeg', '-nostats', '-i', f, '-vf', 'blackdetect=d=0.2:pix_th=0.04,freezedetect=n=0.0005:d=1.0', '-an', '-f', 'null', '-']).stderr
    blacks = re.findall(r'black_start:([\d.]+) black_end:([\d.]+)', bd); freezes = re.findall(r'freeze_start: ([\d.]+)', bd)
    sm = run(['ffmpeg', '-nostats', '-i', f, '-vf', 'signalstats,metadata=print:key=lavfi.signalstats.YMAX', '-an', '-f', 'null', '-']).stderr
    ymax = max(map(float, re.findall(r'YMAX=([\d.]+)', sm)) or [0])
    print(f'\n== {f.split("/")[-1]}')
    print(f'  conteneur {p["format"]["format_name"].split(",")[0]} · {int(p["format"]["size"])/1e6:.1f} Mo · {float(p["format"]["duration"]):.3f} s · {int(p["format"]["bit_rate"])/1e6:.1f} Mb/s')
    print(f'  vidéo {v["codec_name"]} {v.get("profile","")} · {v["width"]}x{v["height"]} · {v["r_frame_rate"]} i/s · {v["pix_fmt"]} · {v.get("nb_read_frames")} images · {v.get("field_order","?")} · primaires {v.get("color_primaries","?")}')
    print(f'  audio {a["codec_name"]} · {a["sample_rate"]} Hz · {a["channels"]} canaux')
    print(f'  loudness intégré {I} LUFS · LRA {LRA} LU · pic vrai {TP} dBTP')
    print(f'  noirs ≥ 0,2 s : {blacks or "aucun"} · gels ≥ 1 s : {freezes or "aucun"} · luma max {ymax:.0f}')
