"""Prés, herbes hautes et bas-côtés herbeux relus à l'œil sur les photos 360° (29/12/2026).

    python scripts/prairies.py            (contrôle : surfaces et nombre de touffes)

Au tour 1 de comparaison, les endroits ouverts sortaient en terre nue : pré d'herbes dorées au PK 3302, champ fauché au PK 4999, replat du PK 5501, prés d'après
l'arrivée. La lecture automatique (sol_des_photos.py) y prend la paille au soleil pour de la terre ou du gravier. Chaque zone a donc été relue sur les photos, tous
les 12 à 20 m, et notée dans data/reference/prairies.json : côté, PK de début et de fin, distances au bord de l'enrobé, genre et part d'herbe verte.
  - rase : herbe fauchée ou broutée. Une touffe du jeu fait 18 à 33 cm de haut : elle est enfoncée dans le sol, à son échelle, pour n'en montrer que la pointe ;
  - seche : herbe jaune clairsemée de 15 à 35 cm ;  - haute : herbes dorées de 25 à 80 cm, serrées.
La vraie saison est novembre : l'herbe rase a reverdi depuis les photos de septembre, les tiges hautes sont restées dorées (vidéo de l'ES 2).
Lu par 10b (les buissons vus là au laser en juin étaient de l'herbe), 15b (matière du sol), 16 (touffes) et tapis.py (pas de feuilles mortes dans les prés)."""
from __future__ import annotations

import functools
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
RACINE = Path(__file__).resolve().parents[1]
FICHIER = RACINE / "data" / "reference" / "prairies.json"
HAUT = {"DryGrass05/SM_Drygrass05": 0.325, "DryGrass06/SM_Drygrass06": 0.82, "WildGrass/SM_WildGrass03": 0.137, "GreenGrass03/SM_Greengrass03": 0.18, "GreenGrassLong02/SM_GreengrassLong02": 0.286}          # m, à l'échelle 1
# genre -> (part verte : [(touffe, poids, hauteur voulue / hauteur de la zone)], part sèche)
MELANGE = {"rase": ([("GreenGrass03/SM_Greengrass03", 0.75, 1.0), ("GreenGrassLong02/SM_GreengrassLong02", 0.25, 1.0)], [("DryGrass05/SM_Drygrass05", 1.0, 1.0)]),
           "seche": ([("GreenGrassLong02/SM_GreengrassLong02", 0.6, 0.8), ("GreenGrass03/SM_Greengrass03", 0.4, 0.6)], [("DryGrass05/SM_Drygrass05", 0.62, 0.9), ("DryGrass06/SM_Drygrass06", 0.23, 1.25), ("WildGrass/SM_WildGrass03", 0.15, 0.9)]),
           "haute": ([("GreenGrassLong02/SM_GreengrassLong02", 0.75, 0.55), ("GreenGrass03/SM_Greengrass03", 0.25, 0.4)], [("DryGrass06/SM_Drygrass06", 0.72, 1.0), ("DryGrass05/SM_Drygrass05", 0.20, 0.6), ("WildGrass/SM_WildGrass03", 0.08, 0.5)])}
MINI = {"DryGrass05/SM_Drygrass05": 0.72, "GreenGrass03/SM_Greengrass03": 0.85, "GreenGrassLong02/SM_GreengrassLong02": 0.80}          # herbe rase : échelle des touffes enfoncées
BUISSON_MAXI = {"rase": 2.6, "haute": 1.15, "seche": 0.55}          # m : un « buisson » plus bas que cela, dans la zone, est en fait de l'herbe


@functools.lru_cache(maxsize=1)
def _route():
    """Chaussée (polygone Lambert-93) : aucune zone n'y déborde, même dans les épingles."""
    import plantes_du_bord as pb
    import shapely
    G, D = (pb.bords()[1][c][:, :2] for c in ("gauche", "droite")); Q = shapely.polygons(np.stack([G[:-1], D[:-1], D[1:], G[1:], G[:-1]], axis=1)); return shapely.union_all(shapely.make_valid(Q)).buffer(0.25)


@functools.lru_cache(maxsize=1)
def zones():
    """[(polygone Lambert-93, fiche)], sans la route ni les aires de gravier."""
    import plantes_du_bord as pb
    import regles_arbres
    import shapely
    pk, L = pb.bords(); aires = shapely.union_all([p for p, _ in regles_arbres.emprises_degagees(RACINE)]); out = []
    for e in json.loads(FICHIER.read_text(encoding="utf-8"))["zones"] if FICHIER.exists() else []:
        if "polygone_l93" in e:                                       # au-delà des deux bouts de l'axe mesuré, le PK ne sert plus à rien
            p = shapely.Polygon(e["polygone_l93"]).difference(_route()).difference(aires); out += [(p, e)] if not p.is_empty else []; continue
        s = np.arange(e["pk0"], e["pk1"] + 0.1, 1.5); c = "gauche" if e["cote"] == "g" else "droite"; B = np.column_stack([np.interp(s, pk, L[c][:, k]) for k in (0, 1)]); n = pb.vers_l_exterieur(s, np.full(len(s), -1.0 if c == "gauche" else 1.0)); A, Z = B + e["b0"] * n, B + e["b1"] * n
        p = shapely.union_all(shapely.make_valid(shapely.polygons(np.stack([A[:-1], Z[:-1], Z[1:], A[1:], A[:-1]], axis=1)))).buffer(0.3).buffer(-0.3).difference(_route()).difference(aires)
        if not p.is_empty:
            out.append((p, e))
    return out


def dans(xy, genres=("rase", "seche", "haute")):
    """Vrai pour les points situés dans une zone de l'un de ces genres."""
    import shapely
    P = [p for p, e in zones() if e["genre"] in genres]
    if not P:
        return np.zeros(len(xy), bool)
    U = shapely.union_all(P); shapely.prepare(U); xy = np.asarray(xy, float); return shapely.contains_xy(U, xy[:, 0], xy[:, 1])


def buissons(xy, H, buis):
    """Buissons (d'après le laser de juin) qui sont en fait l'herbe d'un pré : à ne pas poser."""
    out = np.zeros(len(xy), bool); H = np.asarray(H, float)
    for g, h in BUISSON_MAXI.items():
        out |= np.asarray(buis, bool) & (H < h) & dans(xy, (g,))
    return out


def semer(graine=2918):
    """(xy, touffe, échelle, enfoncement en m) : une grille tirée au sort par zone, dosée pour couvrir la part de sol voulue ; plus claire au loin, où le sol peint suffit."""
    import couverture_herbe as ch
    import plantes_du_bord as pb
    import shapely
    rng = np.random.default_rng(graine); largeur = {"DryGrass05/SM_Drygrass05": 1.47, "DryGrass06/SM_Drygrass06": 1.53, "WildGrass/SM_WildGrass03": 0.62, "GreenGrass03/SM_Greengrass03": 1.49, "GreenGrassLong02/SM_GreengrassLong02": 0.93}; X, N, S, F = [], [], [], []
    for p, e in zones():
        g, h, vert = e["genre"], e["haut_m"], e["vert"]; lots = [(n, w * vert, q) for n, w, q in MELANGE[g][0]] + [(n, w * (1 - vert), q) for n, w, q in MELANGE[g][1]]; ech = lambda n, q: max(q * h / HAUT[n], MINI[n]) if g == "rase" else float(np.clip(q * h / HAUT[n], 0.45, 2.6))          # noqa: E731
        aire = sum(w * float(ch.aires(largeur[n], ech(n, q))) for n, w, q in lots) * (0.72 if g == "rase" else 1.0); taux = -np.log1p(-min(e["part"], 0.96)) / aire * 0.85          # touffes par m2 ; une grille se recouvre moins qu'un tirage au sort
        pas = taux ** -0.5; x0, y0, x1, y1 = p.bounds; gx, gy = np.meshgrid(np.arange(x0, x1 + pas, pas), np.arange(y0, y1 + pas, pas)); q = np.column_stack([gx.ravel(), gy.ravel()]) + rng.uniform(-0.5, 0.5, (gx.size, 2)) * pas; shapely.prepare(p); q = q[shapely.contains_xy(p, q[:, 0], q[:, 1])]
        if not len(q):
            continue
        b = pb.au_bord(q, pb.bords())[2]; loin = np.clip((b - 9.0) / 12.0, 0, 1); garde = rng.random(len(b)) < 1.0 - 0.72 * loin; q, loin = q[garde], loin[garde]; k = rng.choice(len(lots), len(q), p=np.array([w for _, w, _ in lots]) / sum(w for _, w, _ in lots)); base = np.array([ech(n, r) for n, _, r in lots])[k]
        s = base * rng.uniform(0.78, 1.20, len(q)) * (1 + 0.35 * loin); H = np.array([HAUT[n] for n, _, _ in lots])[k] * s; X.append(q); N.append(np.array([n for n, _, _ in lots])[k]); S.append(s); F.append(np.maximum(H - h * rng.uniform(0.6, 1.3, len(q)), 0.0) if g == "rase" else np.zeros(len(q)))
    if not X:
        return np.zeros((0, 2)), np.zeros(0, str), np.zeros(0), np.zeros(0)
    return np.vstack(X), np.concatenate(N), np.concatenate(S), np.concatenate(F)


def peindre(p, forme, tr, sur_route):
    """Matière du sol dans les zones (15b) : herbe verte et herbe sèche selon la fiche, le reste comme avant."""
    from rasterio.features import rasterize
    from scipy import ndimage as ndi
    n = 0
    for z, e in zones():
        m = ndi.gaussian_filter(rasterize([(z, 1)], out_shape=forme, transform=tr, fill=0, all_touched=False, dtype="uint8").astype(np.float32), 1.0); m[sur_route] = 0.0; m *= 0.35 + 0.6 * e["part"]
        for k in p:
            p[k] *= 1.0 - m
        p["herbe_haute"] += 0.9 * e["vert"] * m; p["herbe_seche"] += 0.9 * (1.0 - e["vert"]) * m; n += float((m > 0.4).sum()) * tr.a ** 2
    print(f"prés et bas-côtés herbeux relus sur les photos : {n:.0f} m2 (scripts/prairies.py)", flush=True)


if __name__ == "__main__":
    import collections
    Z = zones(); print(len(Z), "zones,", round(sum(p.area for p, _ in Z)), "m2 ;", {g: round(sum(p.area for p, e in Z if e["genre"] == g)) for g in MELANGE}); x, n, s, f = semer(); print(len(x), "touffes ;", dict(collections.Counter(n))); print("échelles", np.percentile(s, (5, 50, 95)).round(2), "enfoncement", np.percentile(f, (5, 50, 95)).round(2))
