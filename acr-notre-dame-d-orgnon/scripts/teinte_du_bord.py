"""Teinte vraie du bord de la route, lue sur les photos 360° (27/12/2026).

    python scripts/teinte_du_bord.py        (dans le cloud seulement : lit les bandes redressées de chaussee_photos.py)

Demande du directeur : « Matières du jeu, teintes mesurées sur les photos. » La clarté d'une photo dépend de l'exposition et du soleil : on
mesure donc un RAPPORT, celui du sol du bord à l'enrobé voisin, au même PK, donc sous la même lumière (l'ombre des arbres traverse la route).
Pour chaque côté, tous les 2 m, médiane sur 14 m de long, dans quatre bandes de distance au bord de l'enrobé.
Sortie : data/reference/teinte_du_bord.csv : pk_m (final), cote, bande, r, v, b (rapports en lumière linéaire), n (mètres lus).
Photos du 12/09/2025, « Région Sud, Panoramax, Etalab 2.0 ». La course est en novembre : l'herbe y est plus verte (réglé ailleurs).
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pk_releve  # noqa: E402

FICHIER = Path(__file__).resolve().parents[1] / "data" / "reference" / "teinte_du_bord.csv"
BANDES = ((-0.12, 0.12), (0.12, 0.6), (0.6, 1.4), (1.4, 2.6), (2.6, 4.4))          # distance au bord de l'enrobé, m (négatif : sur l'enrobé)
ENROBE = (-1.3, -0.45)
PAS, FENETRE = 2.0, 7.0


def mesurer():
    import bords_mesures
    import chaussee_photos as cp
    lin = lambda x: np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4)                     # noqa: E731
    B = bords_mesures.lire(); T = {c: pk_releve.reperer(B[c], "releve") for c in ("gauche", "droite")}; pk0, pk1 = B["pk"].min() + 1, B["pk"].max() - 1; brut = {c: [] for c in T}
    a = np.floor(pk0 / cp.LONG) * cp.LONG
    while a < pk1:
        im = lin(cp.lire(a, a + cp.LONG).astype(np.float32) / 255.0)
        for m in np.arange(max(a, pk0), min(a + cp.LONG, pk1) - 0.5, 1.0):
            col = im[:, int((m - a) / cp.RES):int((m - a + 1) / cp.RES)]
            for c, s in (("gauche", -1), ("droite", 1)):
                tb = float(np.interp(m + 0.5, *[v[np.argsort(T[c][0])] for v in T[c]]))

                def zone(d0, d1):
                    u = sorted((tb + s * d0, tb + s * d1)); j0, j1 = (int(round((q + cp.DEMI) / cp.RES)) for q in u); z = col[max(j0, 0):min(j1, col.shape[0])].reshape(-1, 3); z = z[z.sum(1) > 0.004]
                    return np.exp(np.log(z + 1e-3).mean(0)) if len(z) > 0.4 * abs(j1 - j0) * col.shape[1] else np.full(3, np.nan)
                e = zone(*ENROBE); brut[c].append([m + 0.5] + [x for b in BANDES for x in zone(*b) / e])
        a += cp.LONG
    L = []
    for c in brut:
        M = np.array(brut[c])
        for pk in np.arange(np.ceil(pk0), pk1, PAS):
            w = np.abs(M[:, 0] - pk) < FENETRE
            for k in range(len(BANDES)):
                z = M[w, 1 + 3 * k:4 + 3 * k]; z = z[np.isfinite(z).all(1)]
                if len(z) >= 4:
                    L.append((float(pk), c, k, *np.exp(np.median(np.log(np.clip(z, 0.05, 12)), 0)), len(z)))
    return L


def lire():
    """{côté : (pk, rapports (n, bandes, 3))}, au PK final, trous comblés le long de la route."""
    L = list(csv.DictReader(open(FICHIER, encoding="utf-8"))); out = {}
    for c in ("gauche", "droite"):
        pk = np.array(sorted({float(r["pk_m"]) for r in L if r["cote"] == c})); R = np.full((len(pk), len(BANDES), 3), np.nan); rang = {p: i for i, p in enumerate(pk)}
        for r in L:
            if r["cote"] == c:
                R[rang[float(r["pk_m"])], int(r["bande"])] = [float(r[k]) for k in "rvb"]
        for k in range(len(BANDES)):
            ok = np.isfinite(R[:, k, 0])
            for j in range(3):
                R[:, k, j] = np.interp(pk, pk[ok], R[ok, k, j])
        out[c] = (pk, R)
    return out


def main():
    L = mesurer(); pk = pk_releve.convertir([x[0] for x in L])
    with open(FICHIER, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n"); w.writerow(["pk_m", "cote", "bande", "r", "v", "b", "n"])
        w.writerows([(f"{p:.1f}", x[1], x[2], *(f"{v:.3f}" for v in x[3:6]), x[6]) for p, x in zip(pk, L)])
    for c, (p, R) in lire().items():
        print(c, len(p), "médianes par bande :", [np.round(np.median(R[:, k], 0), 2).tolist() for k in range(len(BANDES))])


if __name__ == "__main__":
    main()
