"""Prépare les données du film : contour simplifié de la France + 54 clubs géolocalisés.
Sources : contour = france-geojson (IGN, Licence Ouverte) ; clubs = data/site.json du site Hexagoal TV ;
coordonnées = position approximative du stade de chaque club (saisie manuelle)."""
import json, math, os
here = os.path.dirname(os.path.abspath(__file__))
geo = json.load(open(os.path.join(here, '../../06_ressources/geo/metropole.geojson')))
g = geo.get('geometry') or geo['features'][0]['geometry']
polys = sorted((p[0] for p in g['coordinates']), key=len, reverse=True)
K = math.cos(math.radians(46.5))
def proj(lon, lat): return [round((lon - 2.5) * K, 4), round(-(lat - 46.5), 4)]
def simplify(pts, eps):  # Douglas-Peucker itératif (anneau fermé : on ancre aussi le milieu)
    h = len(pts) // 2
    keep = [False] * len(pts); keep[0] = keep[-1] = keep[h] = True; st = [(0, h), (h, len(pts) - 1)]
    while st:
        a, b = st.pop(); ax, ay = pts[a]; bx, by = pts[b]; dx, dy = bx - ax, by - ay; L = math.hypot(dx, dy) or 1e-9
        m, mi = 0, -1
        for i in range(a + 1, b):
            d = abs((pts[i][0] - ax) * dy - (pts[i][1] - ay) * dx) / L
            if d > m: m, mi = d, i
        if m > eps: keep[mi] = True; st += [(a, mi), (mi, b)]
    return [p for p, k in zip(pts, keep) if k]
main = simplify([proj(*p[:2]) for p in polys[0]], 0.012)
corse = next(p for p in polys[1:] if 8.5 < p[0][0] < 9.7 and len(p) > 500)
corse = simplify([proj(*p[:2]) for p in corse], 0.012)
C = {  # nom -> (lat, lon)
 'L1': [('Paris Saint-Germain',48.8414,2.2330),('Paris FC',48.8431,2.2760),('Marseille',43.2698,5.3959),('Brest',48.4029,-4.4617),('Lille',50.6119,3.1305),('Nice',43.7052,7.1926),('Lyon',45.7653,4.9820),('Monaco',43.7276,7.4156),('Lens',50.4328,2.8150),('Toulouse',43.5833,1.4341),('Rennes',48.1075,-1.7129),('Lorient',47.7488,-3.3693),('Le Mans',47.9587,0.2247),('Strasbourg',48.5600,7.7550),('Troyes',48.3076,4.0985),('Auxerre',47.7867,3.5887),('Angers',47.4605,-0.5308),('Le Havre',49.4989,0.1699)],
 'L2': [('Saint-Étienne',45.4608,4.3903),('Nancy',48.6955,6.2107),('Montpellier',43.6222,3.8120),('Reims',49.2467,4.0250),('Metz',49.1098,6.1594),('Pau',43.3100,-0.3170),('Red Star',48.9066,2.3416),('Annecy',45.9165,6.1180),('Dijon',47.3244,5.0683),('Dunkerque',51.0340,2.3770),('Rodez',44.3515,2.5645),('Nantes',47.2560,-1.5247),('Guingamp',48.5660,-3.1645),('Boulogne',50.7230,1.6150),('Laval',48.0780,-0.7540),('Clermont',45.8158,3.1213),('Sochaux',47.5123,6.8113),('Grenoble',45.1875,5.7400)],
 'L3': [('La Roche-sur-Yon',46.6705,-1.4260),('Rouen',49.4250,1.0900),('Versailles',48.8049,2.1204),('Amiens',49.8940,2.2636),('Caen',49.1795,-0.3966),('Concarneau',47.8750,-3.9180),('Cannes',43.5520,6.9620),('Fleury',48.6300,2.3650),('Le Puy-en-Velay',45.0430,3.8850),('Quevilly-Rouen',49.3950,1.0400),('Bastia',42.6514,9.4426),('Paris 13 Atletico',48.8190,2.3660),('Thionville',49.3580,6.1680),('Orléans',47.8410,1.9420),('Valenciennes',50.3487,3.5322),('Aubagne',43.2930,5.5700),('Villefranche',45.9900,4.7180),('Bourg-Péronnas',46.2050,5.2260)],
}
clubs = [{'n': n, 'l': i, 'p': proj(lon, lat)} for i, k in enumerate(['L1', 'L2', 'L3']) for n, lat, lon in C[k]]
json.dump({'main': main, 'corse': corse, 'clubs': clubs}, open(os.path.join(here, 'data/france.json'), 'w'), ensure_ascii=False)
print(len(main), len(corse), len(clubs))
