"""Bâtiments que le pilote voit vraiment depuis la route (28/12/2026). Idée reprise de la montée de Ceyreste (scripts/38_visibilite.py).

    python scripts/outils/visibilite_batiments.py        # 20 s -> data/processed/visibilite_batiments.json

Œil à 1,2 m, tous les 5 m, du départ au stop, à 80° au plus de part et d'autre du sens de la course. Un rayon va de l'œil aux murs et au toit de chaque
bâtiment (constructions.json) ; il est arrêté par le relief, par un autre bâtiment ou par 5 m de feuillage (laser de l'IGN, MNS - MNT).
Les bâtiments jamais vus n'ont pas besoin de façades soignées ; les autres sont à comparer aux photos.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import rasterio
import shapely

ROOT = Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT / "scripts"))
OEIL, PAS, CHAMP, PORTEE, FEUILLES = 1.2, 5.0, 80.0, 400.0, 5.0


def lire(nom, b):
    with rasterio.open(ROOT / "data" / "raw" / nom) as s:
        f = rasterio.windows.from_bounds(*b, s.transform).round_offsets().round_lengths(); A = s.read(1, window=f, boundless=True, fill_value=-9999).astype(np.float32); t = s.window_transform(f); return A, t.c, t.f, s.res[0]


def main():
    import csv
    ch = [r for r in csv.DictReader(open(ROOT / "data" / "processed" / "chaussee_precise.csv", encoding="utf-8"))]; pk, X, Y, Z = (np.array([float(r[k]) for r in ch]) for k in ("pk_m", "x_axe", "y_axe", "z_axe"))
    B = json.loads((ROOT / "data" / "reference" / "constructions.json").read_text(encoding="utf-8"))["batiments"]; e = (X.min() - 450, Y.min() - 450, X.max() + 450, Y.max() + 450); T, x0, y1, r = lire("mnt_lidarhd_50cm.tif", e); H, *_ = lire("mns_lidarhd_50cm.tif", e); V = np.maximum(H - T, 0); V[T < -100] = 0
    dedans = np.zeros(T.shape, np.uint8); P = [shapely.Polygon(b["polygone_l93"]) for b in B]
    from rasterio.features import rasterize
    dedans = rasterize([(p.buffer(0.5), i + 1) for i, p in enumerate(P)], out_shape=T.shape, transform=rasterio.Affine(r, 0, x0, 0, -r, y1), fill=0, dtype=np.uint8)
    pris = lambda A, x, y: A[np.clip(((y1 - y) / r).astype(int), 0, A.shape[0] - 1), np.clip(((x - x0) / r).astype(int), 0, A.shape[1] - 1)]  # noqa: E731
    i = np.searchsorted(pk, np.arange(pk[0], pk[-1], PAS)); i = i[i < len(pk) - 1]; D = np.column_stack([np.gradient(X), np.gradient(Y)]); D /= np.linalg.norm(D, axis=1)[:, None]; sortie = []
    for q, (b, p) in enumerate(zip(B, P)):
        C = np.array(p.exterior.coords)[:-1]; M = (C + np.roll(C, -1, 0)) / 2; c = np.vstack([C, M]); c = c + (np.array(p.centroid.coords[0]) - c) * 0.05; sol = float(np.median(pris(T, c[:, 0], c[:, 1]))); h = float(np.percentile(pris(V, c[:, 0], c[:, 1]), 80)); h = h if h > 1.5 else float(b.get("hauteur_bd_topo_m") or 3.5)
        S = np.vstack([np.column_stack([c, np.full(len(c), sol + f * h)]) for f in (0.35, 0.7, 0.95)]); vus = []
        for k in i:
            o = np.array([X[k], Y[k], Z[k] + OEIL]); v = S - o; d = np.linalg.norm(v[:, :2], axis=1); ok = (d < PORTEE) & ((v[:, :2] @ D[k]) / d > np.cos(np.radians(CHAMP)))
            if not ok.any():
                continue
            n = 0
            for w, L in zip(v[ok], d[ok]):
                t = np.arange(1.0, max(L - 1.0, 1.1), 0.5) / L; x, y, z = (o[:, None] + w[:, None] * t); g = pris(T, x, y); f = pris(V, x, y); u = pris(dedans, x, y); mur = (u > 0) & (u != q + 1) & (z < g + f)
                n += not ((z < g - 0.1).any() or mur.any() or ((u == 0) & (f > 0.8) & (z < g + f)).sum() * 0.5 > FEUILLES)
            if n:
                vus.append((float(pk[k]), n / len(S), float(d.min())))
        if vus:
            m = max(vus, key=lambda a: a[1] / max(a[2], 8)); sortie.append({"nom": b["nom"], "vu_sur_m": len(vus) * PAS, "pk_vus": [round(vus[0][0]), round(vus[-1][0])], "meilleur_pk": round(m[0]), "part_vue": round(m[1], 2), "distance_m": round(m[2]), "hauteur_m": round(h, 1), "sol_m": round(sol, 1), "centre_l93": [round(a, 1) for a in p.centroid.coords[0]]})
        else:
            sortie.append({"nom": b["nom"], "vu_sur_m": 0, "hauteur_m": round(h, 1), "sol_m": round(sol, 1), "centre_l93": [round(a, 1) for a in p.centroid.coords[0]]})
    (ROOT / "data" / "processed" / "visibilite_batiments.json").write_text(json.dumps(sortie, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for s in sorted(sortie, key=lambda s: -s["vu_sur_m"]):
        if s["vu_sur_m"]:
            print(f"{s['nom'][:60]:62s} vu sur {s['vu_sur_m']:4.0f} m (PK {s['pk_vus'][0]} à {s['pk_vus'][1]}), au mieux PK {s['meilleur_pk']} : {s['part_vue']:.0%} à {s['distance_m']} m, haut de {s['hauteur_m']} m")
    print(sum(s["vu_sur_m"] == 0 for s in sortie), "bâtiments jamais vus sur", len(sortie))


if __name__ == "__main__":
    main()
