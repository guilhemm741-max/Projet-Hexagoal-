#!/usr/bin/env python3
"""
Spécifications des stades de Ligue 1 2026-2027, issues de la recherche
documentaire (imagerie satellite redressée et mesurée, OpenStreetMap, presse,
fiches techniques). Génère public/stadiums/<id>/stadium.config.json.

Conventions du repère local (image satellite redressée, terrain horizontal) :
  north = côté haut de l'image redressée, south = bas, west = gauche, east = droite.
  Ce ne sont PAS des points cardinaux : le cap réel de +X est donné par `bearing`.

  python3 scripts/research/stadiums_spec.py [id ...]
"""
import json
import os
import sys

ROOT = os.path.join(os.path.dirname(__file__), "..", "..")

SIDE_PIECES = {
    "south": ["corner:sw", "south", "corner:se"],
    "north": ["corner:ne", "north", "corner:nw"],
    "west": ["corner:nw", "west", "corner:sw"],
    "east": ["corner:se", "east", "corner:ne"],
}


def pieces(side, corners="half", frm=None, to=None):
    """Pièces d'une tribune : côté seul ('none'), avec demi-virages ('half'), avec virages entiers ('full')."""
    a, s, b = SIDE_PIECES[side]
    line = {"piece": s}
    if frm is not None:
        line["from"] = frm
    if to is not None:
        line["to"] = to
    if corners == "none":
        return [line]
    if corners == "half":
        return [{"piece": a, "from": 0.5}, line, {"piece": b, "to": 0.5}]
    if corners == "left":
        return [{"piece": a}, line]
    if corners == "right":
        return [line, {"piece": b}]
    return [{"piece": a}, line, {"piece": b}]


def tier(name, rows, prefix, **kw):
    t = {"name": name, "rows": rows, "blockPrefix": prefix}
    t.update(kw)
    return t


def stand(sid, name, pcs, tiers, seats, roof=None, facade=None):
    s = {"id": sid, "name": name, "pieces": pcs, "tiers": tiers, "seats": seats}
    if roof:
        s["roof"] = roof
    if facade:
        s["facade"] = facade
    return s


def vom(frm=10, every=2):
    return {"fromRow": frm, "rows": 3, "width": 2.4, "everyBlocks": every}


KITS = {
    # maillots des supporters (domicile / alternatif) quand ils diffèrent de la 1re couleur du club
    "marseille": {"home": "#f4f6f8", "alt": "#5bb4e5"},
    "lyon": {"home": "#f4f4f4", "band": "#1e3d8f", "alt": "#1e3d8f"},
    "auxerre": {"home": "#f4f4f4", "alt": "#003f8f"},
    "nice": {"home": "#d1001f", "band": "#141414", "alt": "#141414"},
    "angers": {"home": "#151515", "band": "#f2f2f2", "alt": "#f2f2f2"},
    "lens": {"home": "#d6001c", "band": "#ffd200", "alt": "#ffd200"},
}


def base(sid, name, city, club, capacity, lat, lon, bearing, colors, front, corners, stands, notes, sources,
         field=None, screens=None, tier_defaults=None, pitch=(105, 68)):
    d = {"tread": 0.8, "cValue": 0.09, "aisleWidth": 1.1, "seatWidth": 0.5, "rowLabels": "numbers", "blockLength": 15}
    d.update(tier_defaults or {})
    return {
        "version": 2, "id": sid, "name": name, "city": city, "club": club, "capacity": capacity,
        "location": {"lat": lat, "lon": lon}, "bearing": bearing, "clubColors": colors,
        "notes": notes, "sources": ["Imagerie Esri World Imagery (zoom 18, image redressée et mesurée)"] + sources,
        "pitch": {"length": pitch[0], "width": pitch[1]},
        "front": front, "corners": corners if isinstance(corners, dict) else {k: corners for k in ("ne", "nw", "se", "sw")},
        "defaults": {"tier": d}, "stands": stands, "field": field or {}, "screens": screens or [],
        "kit": KITS.get(sid),
    }


SPECS = {}


def spec(fn):
    SPECS[fn.__name__] = fn
    return fn


# --------------------------------------------------------------------------
@spec
def lille():
    red, grey = "#c8102e", "#3b3f45"
    roof = {"type": "cantilever", "frontV": -3, "frontH": 31, "backV": 34, "backH": 30, "thickness": 1.2,
            "color": "#e9ebec", "underside": "#c4c8cc"}
    fac = {"material": "metal", "color": "#b9c0c6", "height": 33}
    seats = {"colors": [red, grey], "pattern": "mix", "weights": [0.85, 0.15]}

    def st(sid, name, side, low, up, pre):
        return stand(sid, name, pieces(side), [
            tier("Anneau bas", low, pre, firstRowHeight=1.2, vomitory=vom(12), boxes={"height": 3.4} if side in ("south", "north") else None),
            tier("Anneau haut", up, pre + "H", overhang=5, clearance=6.5, fasciaColor=red)], seats, roof, fac)
    return base("lille", "Decathlon Arena – Stade Pierre-Mauroy", "Villeneuve-d'Ascq", "LOSC LILLE", 50186, 50.6119, 3.1305, 165.8,
                [red, "#0b1f3f"], {"north": 9, "south": 9, "east": 11, "west": 11}, 18,
                [st("OUE", "Tribune Ouest (honneur)", "south", 27, 28, "O"), st("EST", "Tribune Est", "north", 27, 28, "E"),
                 st("NOR", "Virage Nord", "west", 26, 26, "N"), st("SUD", "Virage Sud", "east", 26, 26, "S")],
                "Bol continu à deux anneaux et angles arrondis, toit fixe annulaire avec panneaux rétractables (garés au-dessus des virages sur l'image), enveloppe extérieure métallique translucide, ~76 loges. Noms de tribunes simplifiés (orientation réelle : +X vers le SSE).",
                ["StadiumDB — Decathlon Arena", "Wikipédia — Stade Pierre-Mauroy (via moteurs de recherche)"],
                field={"dugouts": {"side": "south", "gap": 12, "length": 10, "distance": 4.5, "color": "#0b1f3f"}, "boardText": "LOSC LILLE"})


@spec
def lyon():
    red, grey = "#c8102e", "#55595f"
    roof = {"type": "cantilever", "frontV": -6, "frontH": 41, "backV": 48, "backH": 38, "thickness": 2.0,
            "color": "#f3f1ec", "underside": "#d9dde0", "translucent": False}
    fac = {"material": "mesh", "color": "#d8dcdf", "height": 36}
    seats = {"colors": [red, grey], "pattern": "mix", "weights": [0.9, 0.1]}

    def st(sid, name, side, low, up, pre):
        return stand(sid, name, pieces(side), [
            tier("Niveau bas", low, pre, firstRowHeight=1.3, vomitory=vom(12), boxes={"height": 3.6} if side in ("south", "north") else None),
            tier("Niveau haut", up, pre + "H", overhang=6, clearance=7.5, fasciaColor=red, maxRakeDeg=35)], seats, roof, fac)
    return base("lyon", "Groupama Stadium (Parc Olympique lyonnais)", "Décines-Charpieu", "OLYMPIQUE LYONNAIS", 59186, 45.7653, 4.9822, 358.2,
                ["#1e3d8f", "#d6001c"], {"north": 8, "south": 8, "east": 10, "west": 10}, 16,
                [st("EST", "Tribune Est", "south", 30, 33, "E"), st("OUE", "Tribune Ouest", "north", 30, 33, "O"),
                 st("SUD", "Virage Sud", "west", 29, 30, "S"), st("NOR", "Virage Nord", "east", 29, 30, "N")],
                "Bol continu à deux niveaux, angles en pans coupés ; grande toiture en membrane blanche (polygone d'environ 310 × 280 m) dont l'anneau intérieur translucide couvre le bas des tribunes. Sièges majoritairement rouges. +X orienté vers le nord.",
                ["StadiumDB — Groupama Stadium", "auvergnerhonealpes-tourisme.com", "OpenStreetMap way/353267337"],
                field={"dugouts": {"side": "south", "gap": 12, "length": 11, "distance": 4.5, "color": "#1e3d8f"}, "boardText": "OLYMPIQUE LYONNAIS"})


@spec
def marseille():
    sky, white = "#5bb4e5", "#f2f4f6"
    roof = {"type": "cantilever", "frontV": -1, "frontH": 36, "backV": 58, "backH": 34, "thickness": 1.5, "fascia": 2.5,
            "color": "#f7f7f5", "underside": "#e6e8ea", "translucent": False, "undulation": {"amp": 7, "waves": 1}}
    fac = {"material": "mesh", "color": "#e9eaea", "height": 30}
    seats = {"colors": [sky, white], "pattern": "mix", "weights": [0.8, 0.2]}
    return base("marseille", "Stade Vélodrome", "Marseille", "OLYMPIQUE DE MARSEILLE", 66312, 43.2698, 5.3959, 152.0,
                [sky, white], {"north": 9, "south": 9, "east": 13, "west": 13}, 26,
                [stand("GAN", "Tribune Ganay", pieces("north"), [
                    tier("Ganay bas", 32, "G", firstRowHeight=1.3, vomitory=vom(13), boxes={"height": 3.6}),
                    tier("Ganay haut", 37, "GH", overhang=6, clearance=6.5, fasciaColor=sky)], seats, roof, fac),
                 stand("JBO", "Tribune Jean-Bouin", pieces("south"), [
                    tier("Jean-Bouin bas", 31, "J", firstRowHeight=1.3, vomitory=vom(13), boxes={"height": 3.4}),
                    tier("Jean-Bouin haut", 33, "JH", overhang=5, clearance=6.0, fasciaColor=sky)], seats, roof, fac),
                 stand("VNO", "Virage Nord – Patrice de Peretti", pieces("west"), [
                    tier("Virage bas", 32, "VN", firstRowHeight=1.1, vomitory=vom(14)), tier("Virage haut", 30, "VNH", overhang=5, clearance=5.5, fasciaColor=sky)], seats, roof, fac),
                 stand("VSU", "Virage Sud – Chevalier Roze", pieces("east"), [
                    tier("Virage bas", 32, "VS", firstRowHeight=1.1, vomitory=vom(14)), tier("Virage haut", 30, "VSH", overhang=5, clearance=5.5, fasciaColor=sky)], seats, roof, fac)],
                "Couverture intégrale (2014) en membrane blanche ondulée, ouverture ovale d'environ 130 × 84 m mesurée sur l'imagerie ; angles comblés, Ganay (la plus haute, ~43 m) et Jean-Bouin à deux niveaux, virages Nord et Sud à deux niveaux. Sièges bleu ciel et blancs. Capacités StadiumDB : Ganay 22 321, Jean-Bouin 18 851, virages ~12 940 chacun. +X vers le virage Sud (SSE).",
                ["StadiumDB — Orange Vélodrome (capacités par tribune)", "Provence7 — Stade Vélodrome", "OpenStreetMap way/172853962"],
                field={"dugouts": {"side": "south", "gap": 12, "length": 11, "distance": 4.5, "color": "#0e2a47"}, "boardText": "OLYMPIQUE DE MARSEILLE"})


@spec
def rennes():
    red, black = "#e2001a", "#111111"
    seats = {"colors": [red, black], "pattern": "mix", "weights": [0.88, 0.12]}
    fac = {"material": "metal", "color": "#c9cdd1"}

    def roof(h, front=-1.0, **kw):
        r = {"type": "cantilever", "frontV": front, "rise": 0.6, "clearance": h, "color": "#e8eaeb", "underside": "#9aa0a6"}
        r.update(kw)
        return r
    return base("rennes", "Roazhon Park", "Rennes", "STADE RENNAIS FC", 29778, 48.1075, -1.7128, 249.6,
                [red, black], {"north": 6, "south": 6, "east": 6.5, "west": 6.5}, 0,
                [stand("LOR", "Tribune Lorient", pieces("south", "none", -68, 62), [
                    tier("Bas", 22, "L", firstRowHeight=1.0, vomitory=vom(10), boxes={"height": 3.2}),
                    tier("Haut", 24, "LH", overhang=4, clearance=4.0, fasciaColor=red)], seats,
                    roof(3.5, truss={"height": 5, "at": "back"}), fac),
                 stand("VIL", "Tribune Vilaine (honneur)", pieces("north", "none", -53, 63), [
                    tier("Vilaine", 30, "V", firstRowHeight=1.1, vomitory=vom(14))], seats, roof(3.5), fac),
                 stand("REN", "Tribune Rennes", pieces("west", "none", -42, 30), [
                    tier("Bas", 26, "R", firstRowHeight=1.0, vomitory=vom(12)),
                    tier("Haut", 22, "RH", overhang=4, clearance=4.0, fasciaColor=red)], seats, roof(3.5), fac),
                 stand("MOR", "Tribune Mordelles", pieces("east", "none", -30, 42), [
                    tier("Bas", 26, "M", firstRowHeight=1.0, vomitory=vom(12)),
                    tier("Haut", 20, "MH", overhang=4, clearance=4.0, fasciaColor=red)], seats, roof(3.5), fac)],
                "Stade « à l'anglaise » : quatre tribunes indépendantes très proches du terrain (~6 m), angles ouverts (coursives courbes visibles derrière la tribune Vilaine). Tribune Lorient la plus grande, à deux niveaux, avec poutre treillis extérieure à l'arrière de la toiture. Noms : Vilaine (honneur, côté rivière), Lorient (route de Lorient), Mordelles et Rennes aux extrémités. Sièges rouges et noirs (identité du club).",
                ["StadiumDB — Roazhon Park", "areq.net — Roazhon Park (noms de tribunes)", "OpenStreetMap way/1313073237"],
                field={"dugouts": {"side": "south", "gap": 12, "length": 10, "distance": 3.0, "color": black}, "boardText": "STADE RENNAIS"})


@spec
def monaco():
    red, white = "#e2001a", "#f4f4f4"
    seats = {"colors": [red, white], "pattern": "mix", "weights": [0.6, 0.4]}
    tiles = {"spacing": 15, "height": 5, "color": "#c9714b"}
    roof = {"type": "cantilever", "frontV": -1, "rise": 0.3, "clearance": 3.5, "color": "#c9714b", "underside": "#8f8a84", "hips": tiles}
    fac = {"material": "concrete", "color": "#dcae8c"}
    return base("monaco", "Stade Louis-II", "Monaco (Fontvieille)", "AS MONACO", 16500, 43.7276, 7.4156, 225.0,
                [red, white], {"north": 4.5, "south": 4.5, "east": 29, "west": 20.5}, {"ne": 38.5, "se": 38.5, "nw": 0, "sw": 0},
                [stand("HON", "Tribune d'honneur", pieces("north", "none", -48, 85), [
                    tier("Tribune", 26, "H", firstRowHeight=1.6, vomitory=vom(12), boxes={"height": 3.0})], seats, roof, fac),
                 stand("POP", "Tribune populaire / pesage", pieces("south", "none", -85, 48), [
                    tier("Tribune", 26, "P", firstRowHeight=1.6, vomitory=vom(12))], seats, roof, fac),
                 stand("SEC", "Tribune ouest (couverte)", pieces("west", "none", -33, 28), [
                    tier("Tribune", 24, "W", firstRowHeight=1.4, vomitory=vom(11))], seats, roof, fac),
                 stand("VIR", "Virage est (découvert)", [{"piece": "corner:se", "from": 0.55}, {"piece": "corner:ne", "to": 0.45}], [
                    tier("Virage", 16, "E", firstRowHeight=1.0, blockLength=12)], seats, None, {"material": "concrete", "color": "#dcae8c", "height": 9})],
                "Stade-bâtiment construit sur dalle à Fontvieille (1985), piste d'athlétisme, toitures en croupes couvertes de tuiles terre cuite (pyramides) sur les deux tribunes latérales et la tribune ouest, virage est en arc découvert épousant la piste. Sièges rouges et blancs en mosaïque aléatoire (remplacement par phases 2025-2027). +X vers le virage est (SO réel).",
                ["Gouvernement de Monaco — sièges rouges et blancs", "Monaco Tribune — remplacement des sièges", "StadiumDB — Stade Louis II", "OpenStreetMap way/49209155"],
                field={"dugouts": {"side": "north", "gap": 12, "length": 10, "distance": 3.0, "color": red}, "boardText": "AS MONACO", "track": True})


@spec
def strasbourg():
    blue, white = "#0055a5", "#f4f6f8"
    seats = {"colors": [blue, white], "pattern": "mix", "weights": [0.9, 0.1]}
    roof = {"type": "cantilever", "frontV": -2, "rise": 1.2, "clearance": 4, "color": "#f2f3f4", "underside": "#b8c0c8"}
    fac = {"material": "mesh", "color": "#eef2f6"}
    return base("strasbourg", "Stade de la Meinau", "Strasbourg", "RC STRASBOURG ALSACE", 32000, 48.5602, 7.7553, 90.0,
                [blue, white], {"north": 5, "south": 8, "east": 6.5, "west": 6.5}, {"ne": 18, "nw": 18, "se": 0, "sw": 0},
                [stand("SUD", "Tribune Sud (honneur)", pieces("south", "none", -57, 62), [
                    tier("Bas", 24, "S", firstRowHeight=1.2, vomitory=vom(10), boxes={"height": 3.2}),
                    tier("Haut", 22, "SH", overhang=4, clearance=4.2, fasciaColor=blue)], seats, roof, fac),
                 stand("NOR", "Tribune Nord", [{"piece": "corner:ne", "from": 0.5}, "north", {"piece": "corner:nw", "to": 0.5}], [
                    tier("Bas", 22, "N", firstRowHeight=1.1, vomitory=vom(10)),
                    tier("Haut", 18, "NH", overhang=4, clearance=4.2, fasciaColor=blue)], seats, roof, fac),
                 stand("OUE", "Tribune Ouest (kop)", [{"piece": "corner:nw", "from": 0.5}, {"piece": "west", "to": 32}], [
                    tier("Kop", 44, "O", firstRowHeight=1.0, maxRakeDeg=34, vomitory=vom(16))], seats, roof, fac),
                 stand("EST", "Tribune Est", [{"piece": "east", "from": -32}, {"piece": "corner:ne", "to": 0.5}], [
                    tier("Est", 42, "E", firstRowHeight=1.0, maxRakeDeg=34, vomitory=vom(16))], seats, roof, fac)],
                "Imagerie antérieure à la restructuration 2023-2026 (Populous) : l'emprise et la position du terrain sont mesurées, la configuration modélisée suit le projet livré (tribunes nord, est, ouest reconstruites, tribune sud étendue, angles nord comblés, ~32 000 places, nouvelle enveloppe claire). Sièges bleus. Détails de façade et de toiture à affiner avec des photos récentes.",
                ["strasbourg.eu — Destination Meinau", "Populous — Strasbourg Stade de la Meinau Renovation", "OpenStreetMap relation/3856635"],
                field={"dugouts": {"side": "south", "gap": 12, "length": 10, "distance": 4.0, "color": blue}, "boardText": "RC STRASBOURG"})


@spec
def toulouse():
    violet, white = "#5b2b86", "#f2f0f4"
    seats = {"colors": [violet, white], "pattern": "mix", "weights": [0.85, 0.15]}
    roof = {"type": "cantilever", "frontV": -1, "frontH": 24, "backV": 33, "backH": 22, "thickness": 0.8, "fascia": 1.6,
            "color": "#f6f6f4", "underside": "#e2e2df", "translucent": False}
    fac = {"material": "concrete", "color": "#c9c3ba", "height": 17}
    return base("toulouse", "Stadium de Toulouse", "Toulouse", "TOULOUSE FC", 33150, 43.5833, 1.4342, 111.8,
                [violet, white], {"north": 10, "south": 10, "east": 25, "west": 25}, 42,
                [stand("HNO", "Tribune Honneur Nord", [{"piece": "corner:ne", "from": 0.5}, "north", {"piece": "corner:nw", "to": 0.5}], [
                    tier("Inférieure", 28, "HN", firstRowHeight=1.4, vomitory=vom(12)),
                    tier("Supérieure (balcon)", 20, "HNS", pieces=[1], overhang=4, clearance=4.2, fasciaColor=violet, boxes={"height": 3.0})],
                    seats, roof, fac),
                 stand("HSU", "Tribune Honneur Sud", [{"piece": "corner:sw", "from": 0.5}, "south", {"piece": "corner:se", "to": 0.5}], [
                    tier("Inférieure", 28, "HS", firstRowHeight=1.4, vomitory=vom(12)),
                    tier("Supérieure (balcon)", 20, "HSS", pieces=[1], overhang=4, clearance=4.2, fasciaColor=violet)], seats, roof, fac),
                 stand("VOU", "Virage Ouest", [{"piece": "corner:nw", "from": 0.5}, "west", {"piece": "corner:sw", "to": 0.5}], [
                    tier("Virage", 36, "VO", firstRowHeight=1.2, vomitory=vom(14))], seats, roof, fac),
                 stand("VES", "Virage Est", [{"piece": "corner:se", "from": 0.5}, "east", {"piece": "corner:ne", "to": 0.5}], [
                    tier("Virage", 36, "VE", firstRowHeight=1.2, vomitory=vom(14))], seats, roof, fac)],
                "Bol ovale hérité de l'ancienne piste : virages semi-circulaires à ~25 m des lignes de but, côtés à ~10 m. Couronne de toiture en membrane blanche portée par des mâts et haubans. Tribunes d'honneur à balcon supérieur sur la partie centrale des côtés. Sièges violets (identité du TFC). Noms des tribunes simplifiés (+X vers l'ESE).",
                ["StadiumDB — Stadium de Toulouse", "UEFA — Stadium de Toulouse", "OpenStreetMap way/534217397"],
                field={"dugouts": {"side": "north", "gap": 12, "length": 10, "distance": 5.0, "color": violet}, "boardText": "TOULOUSE FC"})


@spec
def lorient():
    orange, black = "#f37021", "#151515"
    seats = {"colors": [orange, black], "pattern": "mix", "weights": [0.85, 0.15]}

    def roof(color="#3b4046", **kw):
        r = {"type": "cantilever", "frontV": -1, "rise": 0.4, "clearance": 3.2, "color": color, "underside": "#7d838a"}
        r.update(kw)
        return r
    fac = {"material": "metal", "color": "#8f969d"}
    return base("lorient", "Stade du Moustoir – Yves-Allainmat", "Lorient", "FC LORIENT", 18100, 47.7487, -3.3695, 301.0,
                [orange, black], {"north": 8, "south": 4.5, "east": 7.5, "west": 5}, {"ne": 0, "nw": 9, "se": 0, "sw": 9},
                [stand("SUD", "Tribune Sud (2010)", pieces("north", "none", -43, 40), [
                    tier("Tribune", 26, "S", firstRowHeight=1.2, vomitory=vom(12))], seats, roof("#2d3236"), fac),
                 stand("NOR", "Tribune Nord", pieces("south", "none", -50, 64), [
                    tier("Tribune", 23, "N", firstRowHeight=1.1, vomitory=vom(11))], seats, roof("#4a4f55"), fac),
                 stand("EST", "Tribune Est (avec ailes d'angle)", [{"piece": "corner:nw"}, {"piece": "west"}, {"piece": "corner:sw"}], [
                    tier("Tribune", 26, "E", firstRowHeight=1.1, vomitory=vom(12), boxes={"height": 3.0})], seats, roof("#3b4046"), fac),
                 stand("OUE", "Tribune Ouest", pieces("east", "none", -38, 50), [
                    tier("Tribune", 28, "O", firstRowHeight=1.2, vomitory=vom(13))], seats, roof("#eceeef"), fac)],
                "Quatre tribunes proches du terrain ; la tribune côté est (réel) se prolonge par deux ailes d'angle obliques ; tribune côté ouest (réel) à toiture claire et sièges orange visibles sur l'imagerie. Sièges orange et noirs. La pelouse apparaît beige sur l'imagerie (revêtement) ; rendue en gazon. Dénomination des tribunes incertaine selon les sources (+X vers l'ONO).",
                ["StadiumDB — Stade Yves Allainmat", "info.fr — tribune du Moustoir (juin 2026)", "OpenStreetMap way/28305037"],
                field={"dugouts": {"side": "south", "gap": 12, "length": 9, "distance": 3.0, "color": black}, "boardText": "FC LORIENT"})


@spec
def parisfc():
    seat_a, seat_b = "#2e3236", "#1f4a8a"
    seats = {"colors": [seat_a, seat_b], "pattern": "mix", "weights": [0.8, 0.2]}
    roof = {"type": "cantilever", "frontV": -2, "frontH": 15.5, "backV": 30, "backH": 16.5, "thickness": 0.9, "fascia": 1.2,
            "color": "#e8e4dc", "underside": "#d6d1c7"}
    fac = {"material": "mesh", "color": "#e8e4dc", "height": 16}

    def st(sid, name, side, rows, pre, boxes=False):
        return stand(sid, name, pieces(side), [tier("Tribune", rows, pre, firstRowHeight=1.5, vomitory=vom(14),
                                                     boxes={"height": 3.2} if boxes else None)], seats, roof, fac)
    return base("parisfc", "Stade Jean-Bouin", "Paris", "PARIS FC", 19607, 48.8434, 2.2526, 95.8,
                ["#1f4a8a", "#ffffff"], {"north": 11, "south": 11, "east": 18, "west": 18}, 15,
                [st("NOR", "Tribune Nord", "north", 22, "N"), st("SUD", "Tribune Sud", "south", 22, "S", True),
                 st("OUE", "Tribune Ouest", "west", 20, "O"), st("EST", "Tribune Est", "east", 20, "E")],
                "Bol continu à un niveau et angles arrondis, enveloppe et toiture continues en résille ondulée de béton fibré ultra-performant (R. Ricciotti, 2013), avec une bande de panneaux solaires en rive intérieure. Enceinte au gabarit rugby : fronts à ~18 m des lignes de but. Couleur des sièges non confirmée par les sources (anthracite / bleu supposés).",
                ["paris.fr — Le stade Jean-Bouin", "ArchDaily — panneaux BFUP Ductal", "Inventaire Île-de-France — stade Jean-Bouin", "OpenStreetMap way/403524549"],
                field={"dugouts": {"side": "south", "gap": 12, "length": 10, "distance": 5.0, "color": "#1f4a8a"}, "boardText": "PARIS FC"})


@spec
def brest():
    red, white = "#e30613", "#f4f4f4"
    seats = {"colors": [red, white], "pattern": "mix", "weights": [0.75, 0.25]}

    def roof(color, **kw):
        r = {"type": "cantilever", "frontV": -1, "rise": 0.3, "clearance": 3.0, "color": color, "underside": "#7c8187"}
        r.update(kw)
        return r
    fac = {"material": "metal", "color": "#a3a8ad"}
    return base("brest", "Stade Francis-Le Blé", "Brest", "STADE BRESTOIS 29", 15220, 48.4031, -4.4617, 175.4,
                [red, white], {"north": 6, "south": 3, "east": 2.5, "west": 4.5}, 0,
                [stand("EST", "Tribune côté est (toit brun-rouge)", pieces("north", "none", -50, 57), [
                    tier("Tribune", 27, "E", firstRowHeight=1.1, vomitory=vom(12), boxes={"height": 3.0})], seats, roof("#a95a3f"), fac),
                 stand("OUE", "Tribune côté ouest (toit gris)", pieces("south", "none", -58, 53), [
                    tier("Tribune", 25, "O", firstRowHeight=1.0, vomitory=vom(11))], seats, roof("#c9cbcd"), fac),
                 stand("NOR", "Tribune côté nord (toit rouge)", pieces("west", "none", -35, 38), [
                    tier("Tribune", 20, "N", firstRowHeight=1.0)], seats, roof("#e2534a"), fac),
                 stand("SUD", "Tribune côté sud (tubulaire)", pieces("east", "none", -30, 38), [
                    tier("Tribune", 16, "S", firstRowHeight=0.9, riser=0.38, tread=0.75)], seats, roof("#eeeeee", rise=0.2, clearance=2.6),
                    {"material": "metal", "color": "#bfc3c7", "gables": True})],
                "Quatre tribunes rectangulaires indépendantes, très proches du terrain, aux toitures de teintes différentes (brun-rouge, grise, rouge, blanche) mesurées sur l'imagerie ; tribune sud en structure tubulaire. Sièges rouges et blancs. Tribune Foucauld dite « RDK » (route de Kemper) ; attribution exacte des noms aux côtés à confirmer (+X vers le sud réel).",
                ["StadiumDB — Stade Francis-Le Blé", "structurae — Stade Francis-Le Blé", "OpenStreetMap way/5184294"],
                field={"dugouts": {"side": "north", "gap": 12, "length": 8, "distance": 2.5, "color": red}, "boardText": "STADE BRESTOIS"})


@spec
def angers():
    black, white = "#151515", "#f2f2f2"
    seats = {"colors": [black, white], "pattern": "mix", "weights": [0.85, 0.15]}

    def roof(color, **kw):
        r = {"type": "cantilever", "frontV": -1, "rise": 0.4, "clearance": 3.2, "color": color, "underside": "#6d7278"}
        r.update(kw)
        return r
    fac = {"material": "metal", "color": "#9aa0a6"}
    return base("angers", "Stade Raymond-Kopa", "Angers", "ANGERS SCO", 19800, 47.4605, -0.5309, 112.6,
                [black, white], {"north": 6, "south": 2.5, "east": 2, "west": 2.5}, 0,
                [stand("JBO", "Tribune Jean-Bouin", pieces("south", "none", -50, 66), [
                    tier("Tribune", 27, "J", firstRowHeight=1.1, vomitory=vom(12), boxes={"height": 3.0})], seats,
                    roof("#c9a3d6", translucent=True), fac),
                 stand("COL", "Tribune Colombier (reconstruite)", pieces("north", "none", -52, 52), [
                    tier("Tribune", 26, "C", firstRowHeight=1.1, vomitory=vom(12))], seats, roof("#d5d8db"), fac),
                 stand("COU", "Tribune Coubertin", pieces("west", "none", -44, 38), [
                    tier("Tribune", 30, "W", firstRowHeight=1.0, vomitory=vom(13))], seats, roof("#c3c7cb"), fac),
                 stand("STL", "Tribune Saint-Léonard", pieces("east", "none", -44, 38), [
                    tier("Tribune", 31, "L", firstRowHeight=1.0, vomitory=vom(14))], seats, roof("#c3c7cb"), fac)],
                "Quatre tribunes rectangulaires au ras du terrain. Saint-Léonard (2021-2022) : sièges noirs avec inscription blanche visibles sur l'imagerie ; Jean-Bouin : toiture en voûtes translucides violacées ; Coubertin (2010). La tribune Colombier apparaît en chantier sur l'imagerie : géométrie de la tribune reconstruite supposée. Capacités : Jean-Bouin ~5 000, Saint-Léonard ~5 200, Colombier 4 582, Coubertin ~5 000.",
                ["franco.wiki — Stade Raymond-Kopa (capacités par tribune)", "StadiumDB — Stade Raymond Kopa", "OpenStreetMap way/302691255"],
                field={"dugouts": {"side": "south", "gap": 12, "length": 9, "distance": 2.2, "color": black}, "boardText": "ANGERS SCO"})


@spec
def lehavre():
    sky, navy = "#6ec1e4", "#0f2a5c"
    seats = {"colors": [sky, navy], "pattern": "mix", "weights": [0.7, 0.3]}
    roof = {"type": "cantilever", "frontV": -2, "frontH": 22, "backV": 32, "backH": 21, "thickness": 0.9, "fascia": 1.5,
            "color": "#1f45b8", "underside": "#dfe6ee"}
    fac = {"material": "mesh", "color": "#2147c2", "height": 21}

    def st(sid, name, side, rows, pre, upper=0):
        tiers = [tier("Bas", rows, pre, firstRowHeight=1.2, vomitory=vom(12), boxes={"height": 3.2} if upper else None)]
        if upper:
            tiers.append(tier("Haut", upper, pre + "H", pieces=[1], overhang=3, clearance=4.0, fasciaColor=navy))
        return stand(sid, name, pieces(side), tiers, seats, roof, fac)
    return base("lehavre", "Stade Océane (CMA CGM)", "Le Havre", "HAVRE AC", 25178, 49.4987, 0.1697, 178.4,
                [sky, navy], {"north": 7, "south": 7, "east": 10, "west": 10}, 20,
                [st("OUE", "Tribune Ouest (honneur)", "south", 27, "O", upper=12), st("EST", "Tribune Est", "north", 28, "E"),
                 st("NOR", "Tribune Nord", "west", 31, "N"), st("SUD", "Tribune Sud", "east", 31, "S")],
                "Bol continu à angles arrondis enveloppé d'une peau de coussins ETFE bleus (façade et toiture, ~32 000 m²), toiture photovoltaïque, tribune d'honneur plus profonde avec loges. Sièges bleu ciel et marine (couleurs du HAC). +X vers le sud réel.",
                ["structurae — Stade Océane", "architizer — Stade Océane (SCAU / KSS)", "StadiumDB — Stade Océane", "OpenStreetMap way/238067304"],
                field={"dugouts": {"side": "south", "gap": 12, "length": 10, "distance": 4.5, "color": navy}, "boardText": "HAVRE AC"})


@spec
def auxerre():
    blue, white = "#003f8f", "#f4f4f4"
    seats = {"colors": [blue, white], "pattern": "mix", "weights": [0.8, 0.2]}

    def roof(color, **kw):
        r = {"type": "cantilever", "frontV": -1, "rise": 0.4, "clearance": 3.2, "color": color, "underside": "#7a7f85"}
        r.update(kw)
        return r
    fac = {"material": "metal", "color": "#b8bcc0"}
    return base("auxerre", "Stade de l'Abbé-Deschamps", "Auxerre", "AJ AUXERRE", 18541, 47.7871, 3.5885, 229.4,
                [blue, white], {"north": 3, "south": 1.5, "east": 2.5, "west": 2.5}, 0,
                [stand("HON", "Tribune d'Honneur", pieces("south", "none", -60, 55), [
                    tier("Bas", 16, "H", firstRowHeight=1.2, vomitory=vom(8)),
                    tier("Haut", 14, "HH", overhang=3, clearance=3.8, fasciaColor=blue, boxes={"height": 3.0})], seats, roof("#d9c98f"), fac),
                 stand("ARQ", "Tribune Arquebuse", pieces("north", "none", -55, 60), [
                    tier("Tribune", 24, "A", firstRowHeight=1.1, vomitory=vom(11))], seats, roof("#f2f2f0"), fac),
                 stand("LEC", "Tribune Leclerc", pieces("west", "none", -42, 42), [
                    tier("Tribune", 26, "L", firstRowHeight=1.0, vomitory=vom(12))], seats, roof("#d9c98f"), fac),
                 stand("VAU", "Tribune Vaux", pieces("east", "none", -42, 38), [
                    tier("Tribune", 26, "V", firstRowHeight=1.0, vomitory=vom(12))], seats, roof("#d9c98f"), fac)],
                "Quatre tribunes indépendantes au ras du terrain (piste recouverte en 2007), toitures beige-jaune sur trois tribunes et blanche sur la quatrième (imagerie). Tribunes Leclerc et Vaux derrière les buts (reconstruites en 1994). Sièges bleus et blancs. Attribution Honneur/Arquebuse aux côtés à confirmer (+X vers le SO réel).",
                ["Wikipédia — Stade de l'Abbé-Deschamps (via moteurs de recherche)", "Livret visiteurs AJA 2025-2026"],
                field={"dugouts": {"side": "south", "gap": 12, "length": 9, "distance": 1.5, "color": blue}, "boardText": "AJ AUXERRE"})


@spec
def nice():
    red, black = "#d1001f", "#141414"
    seats = {"colors": [red, black], "pattern": "mix", "weights": [0.6, 0.4]}
    roof = {"type": "cantilever", "frontV": -5, "frontH": 31, "backV": 44, "backH": 29, "thickness": 1.2, "fascia": 1.4,
            "color": "#f4f4f2", "underside": "#cfd3d6"}
    fac = {"material": "mesh", "color": "#c7ccd0", "height": 31}

    def st(sid, name, side, low, up, pre, boxes=False):
        return stand(sid, name, pieces(side), [
            tier("Bas", low, pre, firstRowHeight=1.3, vomitory=vom(12), boxes={"height": 3.4} if boxes else None),
            tier("Haut", up, pre + "H", overhang=5, clearance=5.5, fasciaColor=red)], seats, roof, fac)
    return base("nice", "Allianz Riviera", "Nice", "OGC NICE", 35596, 43.7051, 7.1925, 169.6,
                [red, black], {"north": 8, "south": 8, "east": 10.5, "west": 10.5}, 18,
                [st("OUE", "Tribune Ouest (honneur)", "south", 23, 20, "O", True), st("EST", "Tribune Est", "north", 23, 20, "E"),
                 st("NOR", "Tribune Nord", "west", 22, 18, "N"), st("SUD", "Populaire Sud", "east", 22, 18, "S")],
                "Bol continu à deux niveaux et angles arrondis ; toiture à anneau intérieur translucide, bande photovoltaïque, et enveloppe extérieure en résille bois/acier recouverte d'ETFE (Wilmotte & Associés, 2013), hauteur ~40 m. Sièges rouges et noirs. +X vers le sud réel (Populaire Sud).",
                ["Wilmotte & Associés — Allianz Riviera", "PSS-Archi — fiche Allianz Riviera", "Serge Ferrari — membrane et photovoltaïque", "OpenStreetMap way/202892016"],
                field={"dugouts": {"side": "south", "gap": 12, "length": 10, "distance": 4.5, "color": black}, "boardText": "OGC NICE"})


@spec
def troyes():
    blue, white = "#0a4fa3", "#f4f4f4"
    seats = {"colors": [blue, white], "pattern": "mix", "weights": [0.9, 0.1]}

    def roof(color, **kw):
        r = {"type": "cantilever", "frontV": -1, "rise": 0.4, "clearance": 3.4, "color": color, "underside": "#7c8186"}
        r.update(kw)
        return r
    fac = {"material": "metal", "color": "#b4b9be"}
    return base("troyes", "Stade de l'Aube", "Troyes", "ESTAC TROYES", 21877, 48.3076, 4.0988, 196.2,
                [blue, white], {"north": 6, "south": 3, "east": 4.5, "west": 5.5}, {"ne": 0, "nw": 0, "se": 9, "sw": 9},
                [stand("HON", "Tribune d'Honneur", pieces("south", "full"), [
                    tier("Bas", 22, "H", firstRowHeight=1.2, vomitory=vom(10)),
                    tier("Haut", 18, "HH", pieces=[1], overhang=3, clearance=3.8, fasciaColor=blue, boxes={"height": 3.0})],
                    seats, roof("#eeeeec", clearance=3.0), fac),
                 stand("CHA", "Tribune Champagne", pieces("north", "none", -60, 63), [
                    tier("Tribune", 27, "C", firstRowHeight=1.1, vomitory=vom(12))], seats, roof("#5f6469"), fac),
                 stand("SEI", "Tribune Seine (ex-Nord)", pieces("west", "none", -38, 37), [
                    tier("Tribune", 28, "S", firstRowHeight=1.0, vomitory=vom(11))], seats, roof("#6a6f74"), fac),
                 stand("SUD", "Tribune Sud", pieces("east", "none", -30, 27), [
                    tier("Tribune", 26, "U", firstRowHeight=1.0, vomitory=vom(11))], seats, roof("#6a6f74"), fac)],
                "Tribune d'honneur à toiture blanche se prolongeant par deux ailes courbes dans les angles ; trois autres tribunes rectangulaires à toitures grises, très proches du terrain. Tribune Seine (ex-tribune Nord, 3 860 places) rouverte pour la saison 2026-2027. Sièges bleus visibles sur l'imagerie. Noms Champagne / Sud attribués par hypothèse (+X vers le SSO réel).",
                ["info.fr — réouverture de la tribune Seine (2026)", "info.fr — campagne d'abonnements ESTAC 2026-27", "OpenStreetMap"],
                field={"dugouts": {"side": "south", "gap": 12, "length": 9, "distance": 2.5, "color": blue}, "boardText": "ESTAC TROYES"})


@spec
def lemans():
    red, white, yellow = "#d71920", "#f4f4f4", "#f2c200"
    seats = {"colors": [red, white, yellow], "pattern": "mix", "weights": [0.7, 0.2, 0.1]}
    roof = {"type": "cantilever", "frontV": -3, "frontH": 21, "backV": 30, "backH": 19.5, "thickness": 0.9, "fascia": 1.2,
            "color": "#eef0f1", "underside": "#c9d1d8"}
    fac = {"material": "metal", "color": "#c4c9ce", "height": 19}

    def st(sid, name, side, rows, pre, upper=0, boxes=False):
        t = [tier("Bas", rows, pre, firstRowHeight=1.2, vomitory=vom(12), boxes={"height": 3.0} if boxes else None)]
        if upper:
            t.append(tier("Haut", upper, pre + "H", pieces=[1], overhang=3, clearance=4.0, fasciaColor=red))
        return stand(sid, name, pieces(side), t, seats, roof, fac)
    return base("lemans", "Stade Marie-Marvingt", "Le Mans", "LE MANS FC", 25064, 47.9573, 0.2246, 342.8,
                [red, yellow], {"north": 6.5, "south": 6.5, "east": 8, "west": 8}, 15,
                [st("EST", "Tribune Est", "north", 29, "E", boxes=True), st("OUE", "Tribune Ouest", "south", 29, "O"),
                 st("SUD", "Tribune Sud (principale)", "west", 27, "S", upper=16), st("NOR", "Tribune Nord", "east", 29, "N")],
                "Bol continu à angles arrondis (2011, ex-MMArena), toiture claire avec anneau intérieur translucide ; l'extrémité côté sud réel présente une toiture plus profonde, modélisée avec un niveau supérieur. Couleurs des sièges non confirmées par les sources (rouge dominant supposé, couleurs du club). +X vers le NNO réel.",
                ["StadiumDB — Stade Marie-Marvingt", "PSS-Archi — fiche FR-72181-15710", "Culture.gouv.fr — DRAC Pays de la Loire", "OpenStreetMap way/482284852"],
                field={"dugouts": {"side": "north", "gap": 12, "length": 10, "distance": 4.0, "color": red}, "boardText": "LE MANS FC"})


def main(ids):
    for sid in ids or SPECS:
        cfg = SPECS[sid]()
        # Nettoyage des clés None
        for s in cfg["stands"]:
            for t in s["tiers"]:
                for k in [k for k, v in t.items() if v is None]:
                    del t[k]
        out = os.path.join(ROOT, "public", "stadiums", sid)
        os.makedirs(out, exist_ok=True)
        with open(os.path.join(out, "stadium.config.json"), "w", encoding="utf-8") as fh:
            json.dump(cfg, fh, indent=1, ensure_ascii=False)
        print("config", sid)


if __name__ == "__main__":
    main(sys.argv[1:])
