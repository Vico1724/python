"""Aires de gravier et entrées de chemins : écrit data/reference/aires_et_pistes.json (27/12/2026).

    python scripts/aires_releve.py [planche.jpg]
    python scripts/aires_releve.py plat                  coupe les emprises déjà écrites : le gravier ne monte pas sur les talus (29/12/2026)

Où : relevé des photos 360° et première lecture du parcours (liste LIEUX, PK final). Forme : gravier clair de l'orthophoto IGN à 20 cm
(clair, peu coloré, sans végétation dans l'infrarouge, sans arbre au laser), à partir du bord de la route ; là où des arbres le cachent,
la bande de la profondeur lue sur les photos. Le PC ne relit que le JSON ; ce script n'est à relancer que si la liste change.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
RACINE = Path(__file__).resolve().parents[1]
FICHIER = RACINE / "data" / "reference" / "aires_et_pistes.json"
# PK début, PK fin, côté, profondeur lue ou estimée (m), matière, genre, forme lue sur l'orthophoto (o) ou bande simple (b), note
LIEUX = [
    (-4.2, 3.0, "g", 7.5, "pierre", "aire", "b", "aire plate de gravier clair au départ, 8 à 7 m de profondeur"), (3.0, 8.9, "g", 4.0, "pierre", "aire", "b", "suite de l'aire du départ, de 5 à 2 m"),
    (291, 305, "d", 6.0, "pierre", "aire", "b", "aire gravillonnée et départ de piste forestière"), (343, 350, "g", 3.5, "terre", "piste", "b", "départ d'un sentier, tronc coupé"),
    (622, 658, "g", 7.0, "terre", "aire", "b", "aire de terre et de gravier sous les arbres, piste"), (812, 832, "g", 5.0, "pierre", "aire", "o", "intérieur de l'épingle : gravier"),
    (816, 829, "d", 12.0, "pierre", "piste", "b", "large piste de gravier vers la barrière"), (984, 1010, "g", 24.0, "pierre", "aire", "o", "chemin de gravier blanc et parvis de Notre-Dame d'Orgnon"),
    (990, 1008, "d", 24.0, "pierre", "aire", "o", "large chemin de gravier, poste 1"), (1349, 1359, "g", 4.0, "pierre", "aire", "b", "petite aire sous les arbres"), (1483, 1494, "d", 6.0, "terre", "piste", "b", "piste de terre à large entrée dégagée"),
    (1892, 1905, "d", 24.0, "pierre", "piste", "o", "piste DFCI en gravier clair"), (1916, 1927, "g", 24.0, "pierre", "piste", "o", "voie claire qui monte à gauche, poste 2"), (1980, 1996, "d", 14.0, "pierre", "piste", "o", "entrée de piste, barrière"),
    (2520, 2542, "d", 7.0, "pierre", "aire", "o", "accotement élargi de gravier et de cailloux"), (2714, 2736, "g", 5.0, "pierre", "aire", "o", "accotement élargi"), (2955, 2992, "g", 6.0, "pierre", "aire", "o", "accotement élargi, aire de gravier et de cailloux"),
    (3078, 3106, "g", 13.0, "pierre", "aire", "o", "parking de gravier clair"), (3132, 3146, "g", 26.0, "pierre", "piste", "o", "large entrée de piste en gravier beige"), (3156, 3178, "d", 14.0, "pierre", "aire", "o", "aire de stationnement et piste"),
    (3186, 3220, "g", 7.0, "pierre", "aire", "o", "accotement de gravier où l'on se gare, blocs en limite"), (3312, 3368, "d", 34.0, "pierre", "aire", "o", "grande aire de gravier bordée de gros blocs"), (3849, 3856, "d", 10.0, "terre", "piste", "b", "piste dans les pins"),
    (3862, 3886, "d", 26.0, "pierre", "aire", "o", "aire de gravier puis champ"), (3868, 3886, "g", 18.0, "pierre", "piste", "o", "piste de gravier clair"), (3942, 3952, "g", 9.0, "terre", "piste", "b", "piste au pied du talus"),
    (4246, 4292, "g", 15.0, "pierre", "aire", "o", "grande aire de gravier blanc"), (4398, 4428, "d", 26.0, "pierre", "aire", "o", "aire de terre blanche et piste"), (4760, 4838, "d", 26.0, "pierre", "aire", "o", "poste 4 : aire de terre claire et piste en boucle"),
    (5010, 5032, "d", 5.0, "pierre", "aire", "o", "bord de gravier de la courbe"), (5014, 5046, "g", 7.0, "pierre", "aire", "o", "aire à l'extérieur de la courbe"), (5080, 5088, "g", 6.0, "terre", "piste", "b", "trouée de terre claire"),
    (5447, 5464, "d", 16.0, "terre", "piste", "o", "départ d'une piste de terre claire"), (5826, 5856, "d", 12.0, "terre", "aire", "o", "aire de terre et de gravier de l'arrivée"), (5888, 5920, "d", 30.0, "pierre", "piste", "o", "deux entrées de chemins de gravier blanc bordés de blocs"),
    # (6153, 6159, "d") : ôtée le 30/12/2026, les photos des PK de relevé 6162 et 6168 montrent une pelouse sèche, pas un chemin
]


def lire(nom, x0, y0, x1, y1):
    import rasterio
    from rasterio.windows import from_bounds
    with rasterio.open(RACINE / "data" / "raw" / nom) as s:
        w = from_bounds(x0, y0, x1, y1, s.transform); return s.read(window=w, boundless=True).astype(np.float32), s.window_transform(w)


def gravier(pol):
    """Polygone(s) de gravier clair lus sur l'orthophoto dans la bande « pol », touchant la route."""
    import shapely
    from rasterio.features import rasterize, shapes
    from scipy import ndimage as ndi
    b = pol.buffer(1).bounds; A, t = lire("ortho_20cm.tif", *b); I, _ = lire("ortho_irc_20cm.tif", *b); f = A.shape[1:]; v = A[:3].max(0) / 255; s = (A[:3].max(0) - A[:3].min(0)) / np.maximum(A[:3].max(0), 1); nd = (I[0] - I[1]) / np.maximum(I[0] + I[1], 1)
    H, th = lire("mns_lidarhd_50cm.tif", *b); G, _ = lire("mnt_lidarhd_50cm.tif", *b); yy, xx = np.indices(f); x, y = t.c + (xx + .5) * t.a, t.f + (yy + .5) * t.e
    h = ndi.map_coordinates(H[0] - G[0], [(y - th.f) / th.e - .5, (x - th.c) / th.a - .5], order=1, mode="nearest"); m = (v > 0.56) & (s < 0.27) & (nd < 0.13) & (h < 2.2); dans = rasterize([(pol, 1)], out_shape=f, transform=t, dtype="uint8") > 0; d = np.hypot(*np.indices((9, 9)) - 4) <= 4
    m = ndi.binary_opening(ndi.binary_closing(m & dans, d, iterations=1) & dans, np.hypot(*np.indices((7, 7)) - 3) <= 3); m = ndi.binary_closing(np.pad(m, 9), np.hypot(*np.indices((17, 17)) - 8) <= 8)[9:-9, 9:-9] & dans
    return [q for q in (shapely.geometry.shape(g).simplify(0.35).buffer(0) for g, k in shapes(m.astype(np.uint8), mask=m, transform=t) if k) if q.area > 12]


PENTE_MAX = {"pierre": 23.0, "terre": 32.0}       # degrés : au-delà, ce n'est plus une aire mais un talus ; un sentier de terre peut être plus raide


def couper(pol, route, pente):
    """Partie de l'emprise posée sur du sol à peu près plat (relief laser lissé au mètre) et reliée à la route : le gravier ne monte pas sur le talus et ne descend pas dans le ravin."""
    import shapely
    from rasterio.features import shapes
    from scipy import ndimage as ndi
    G, t = lire("mnt_lidarhd_50cm.tif", *pol.buffer(4).bounds); gy, gx = np.gradient(ndi.gaussian_filter(G[0], 1.2), 0.5); d = np.hypot(*np.indices((5, 5)) - 2) <= 2; m = ndi.binary_opening(ndi.binary_closing(np.degrees(np.arctan(np.hypot(gx, gy))) < pente, d), d)
    F = shapely.union_all([shapely.geometry.shape(g) for g, k in shapes(m.astype(np.uint8), mask=m, transform=t) if k]).buffer(0.25); P = pol.intersection(F).buffer(-0.35).buffer(0.35).simplify(0.25); garde = []
    for g in sorted((g for g in getattr(P, "geoms", [P]) if g.area > 4), key=route.distance):
        if g.distance(route) < 1.6 or any(g.distance(q) < 1.0 for q in garde):
            garde.append(g)
    return garde


def a_plat():
    """Coupe les emprises du fichier sans toucher à leurs autres mesures (rapports de couleur)."""
    import shapely
    import mobilier
    rt = mobilier.Route(); D = json.loads(FICHIER.read_text(encoding="utf-8")); E = []
    for e in D["emprises"]:
        pol = shapely.Polygon(e["polygone_l93"]).buffer(0); a, b = e["pk_debut_m"], e["pk_fin_m"]
        if e["genre"] == "piste" and e["note"].startswith("large piste de gravier vers la barri"):       # lue comme une bande droite devant la route : la vraie piste suit le replat du laser, barrière comprise
            a, b = 812.0, 833.0; q = np.arange(a, b + 0.1, 1.0); pol = shapely.Polygon([rt.point(p, e["cote"], 0)[:2] for p in q] + [rt.point(p, e["cote"], 26.0)[:2] for p in q][::-1]).buffer(0)
        route = shapely.LineString([rt.point(p, e["cote"], 0)[:2] for p in np.arange(a - 6, b + 6.1, 1.0)]); L = couper(pol, route, PENTE_MAX[e["matiere"]]) if e["genre"] in ("aire", "piste") else [pol]; s = sum(g.area for g in L)
        if s > 0.9 * pol.area:
            E.append(e); continue
        print(f"  PK {e['pk_debut_m']:.0f}-{e['pk_fin_m']:.0f} {e['cote']} ({e['note'][:44]}) : {e['surface_m2']} -> {s:.0f} m2" + ("" if s >= 8 else ", ôtée"))
        for g in L if s >= 8 else []:
            q = np.asarray(g.exterior.coords)[:, :2]; pk, t = rt_pk(rt, q); d = np.abs(t)
            E.append(e | {"pk_debut_m": round(float(pk.min()), 1), "pk_fin_m": round(float(pk.max()), 1), "decalage_m": round(max(float(d.min()) - 2.3, 0.0), 1), "profondeur_m": round(float(np.percentile(d, 80)) - 2.3, 1), "surface_m2": round(g.area), "polygone_l93": [[round(float(x), 1), round(float(y), 1)] for x, y in q[:-1]]})
    D["emprises"] = E; FICHIER.write_text(json.dumps(D, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n"); print(len(E), "emprises,", sum(e["surface_m2"] for e in E), "m2")


def main():
    import shapely
    import mobilier
    rt = mobilier.Route(); E, dessins = [], []
    for a, b, c, prof, mat, genre, forme, note in LIEUX:
        cote = {"g": "gauche", "d": "droite"}[c]; pks = np.arange(a, b + 0.01, 1.0); bord = [rt.point(p, cote, 0)[:2] for p in pks]; loin = [rt.point(p, cote, prof)[:2] for p in pks]; pol = shapely.Polygon(bord + loin[::-1]).buffer(0)
        if pol.geom_type != "Polygon":
            pol = max(pol.geoms, key=lambda g: g.area)
        L = [pol]
        if forme == "o":
            ligne = shapely.LineString(bord); G = sorted(gravier(pol), key=lambda g: g.distance(ligne)); L = []
            for g in G:                                              # de proche en proche depuis la route
                if g.distance(ligne) < 2.5 or any(g.distance(q) < 2.5 for q in L):
                    L.append(g)
            if sum(g.area for g in L) < 15:
                print(f"  PK {a}-{b} {c} : rien de net sur l'orthophoto, bande de 3 m"); L = [shapely.Polygon(bord + [rt.point(p, cote, 3.0)[:2] for p in pks][::-1]).buffer(0)]
            else:                                                     # rejoint le bord de l'enrobé (jamais de liseré d'herbe entre les deux)
                L = [g for g in getattr(shapely.union_all([g.buffer(1.0) for g in L]).buffer(-0.7), "geoms", [shapely.union_all([g.buffer(1.0) for g in L]).buffer(-0.7)])]
        for g in L:
            q = np.asarray(g.exterior.coords)[:, :2]; pk, t = rt_pk(rt, q); d = np.abs(t); E.append({"pk_debut_m": round(float(pk.min()), 1), "pk_fin_m": round(float(pk.max()), 1), "cote": cote, "decalage_m": round(max(float(d.min()) - 2.3, 0.0), 1), "profondeur_m": round(float(np.percentile(d, 80)) - 2.3, 1), "matiere": mat, "genre": genre, "surface_m2": round(g.area), "source": "orthophoto IGN 20 cm et photos 360°" if forme == "o" else "photos 360°", "note": note, "polygone_l93": [[round(float(u), 1), round(float(v), 1)] for u, v in np.asarray(g.simplify(0.25).exterior.coords)[:-1]]})
        dessins.append((a, b, c, prof, L))
    note = "Aires de gravier ou de terre et entrées de chemins du bord de route (scripts/aires_releve.py, 27/12/2026) : lieux lus sur les photos 360°, formes lues sur l'orthophoto IGN. Lu par 15b (matière du sol : fond de gravier clair pour « pierre », terre claire pour « terre »), par regles_arbres.emprises_degagees (ni arbre ni buisson semé dessus) et par 16 (gravillons sur l'enrobé). PK final ; « decalage_m » et « profondeur_m » résument le polygone Lambert-93, qui fait foi."
    FICHIER.write_text("{\n \"note\": " + json.dumps(note, ensure_ascii=False) + ",\n \"emprises\": [\n  " + ",\n  ".join(json.dumps(e, ensure_ascii=False) for e in E) + "\n ]\n}\n", encoding="utf-8", newline="\n"); print(len(E), "emprises,", sum(e["surface_m2"] for e in E), "m2")
    if len(sys.argv) > 1:
        import cv2
        T, w = [], 230
        for a, b, c, prof, L in dessins:
            x, y, _, _ = rt.point((a + b) / 2, {"g": "gauche", "d": "droite"}[c], min(prof, 12) / 2); demi = max((b - a) / 2 + 8, 0.7 * prof + 6, 16); A, t = lire("ortho_20cm.tif", x - demi, y - demi, x + demi, y + demi); I = cv2.resize(np.moveaxis(A[:3], 0, 2)[..., ::-1].astype(np.uint8), (w, w)); k = w / (2 * demi)
            for g in L:
                q = np.asarray(g.exterior.coords)[:, :2]; cv2.polylines(I, [np.column_stack([(q[:, 0] - x + demi) * k, (y + demi - q[:, 1]) * k]).astype(np.int32)], True, (0, 0, 255), 1)
            cv2.putText(I, f"{a:.0f}-{b:.0f}{c} {2 * demi:.0f}m", (2, 11), 0, .38, (0, 255, 255), 1); T.append(I)
        while len(T) % 9:
            T.append(np.zeros((w, w, 3), np.uint8))
        cv2.imwrite(sys.argv[1], np.vstack([np.hstack(T[i:i + 9]) for i in range(0, len(T), 9)]), [1, 86])


def rt_pk(rt, q):
    import pk_releve
    pk, t = pk_releve.reperer(q, "final"); return np.asarray(pk), np.asarray(t)


if __name__ == "__main__":
    a_plat() if sys.argv[1:] == ["plat"] else main()
