"""Silhouette des arbres et du relief : part de ciel visible au-dessus de l'horizon, photo contre rendu, secteur par secteur (29/12/2026).

    python scripts/outils/silhouettes.py <dossier du tour> [--seuil 25] [--ecrire]

Pour chaque panorama de comparaison_photos.py (« tour »), l'image est coupée en 27 secteurs de 10°, de la gauche à la droite de la route. Dans chacun,
on compte la part de ciel entre l'horizon et 31° de haut, sur la photo et sur le rendu. Plus de ciel sur la photo : nos arbres sont trop hauts, trop pleins
ou en trop ; moins de ciel : il en manque. `--ecrire` : docs/releve/silhouettes.csv. Cloud seulement (il faut les photos et les rendus).
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

import numpy as np

RACINE = Path(__file__).resolve().parents[2]; sys.path[:0] = [str(RACINE / "scripts"), str(RACINE / "scripts" / "outils")]
SECTEURS, HAUT, BAS = 27, 31.0, -35.0


def ciel_photo(P):
    """Ciel de la photo (linéaire, BGR) : clair et bleuté, ou brûlé."""
    x = np.clip(P, 0, None).astype(np.float32); b, g, r = x[..., 0], x[..., 1], x[..., 2]; return ((b > 0.30) & (b >= 0.92 * g) & (b >= 0.80 * r)) | (np.clip(x, 0, 1).mean(-1) > 0.80)


def main():
    import teintes_des_vues as tv
    ap = argparse.ArgumentParser(); ap.add_argument("dossier"); ap.add_argument("--seuil", type=float, default=25.0); ap.add_argument("--ecrire", action="store_true"); a = ap.parse_args(); L = []
    for c, P, _, _, m, z, *_ in tv.vues(Path(a.dossier)):
        if c.get("regard") != "tour":
            continue
        h = int(m.shape[0] * HAUT / (HAUT - BAS)); s = [np.array([100 * q.mean() for q in np.array_split(e, SECTEURS, axis=1)]) for e in (ciel_photo(P)[:h], (z[:h] > 5e3) | ~np.isfinite(z[:h]))]
        for k in range(SECTEURS):
            L.append((round(c["pk_final"], 1), int(round(-130 + 10 * k)), round(s[0][k], 1), round(s[1][k], 1)))
    E = np.array(L); d = E[:, 3] - E[:, 2]; print(f"{len(np.unique(E[:, 0]))} vues ; ciel : photo {E[:, 2].mean():.1f} %, rendu {E[:, 3].mean():.1f} % ; écart moyen par secteur {np.abs(d).mean():.1f} points ; {(np.abs(d) > a.seuil).sum()} secteurs sur {len(d)} à plus de {a.seuil:.0f} points")
    v = np.array([(p, np.abs(d[E[:, 0] == p]).mean(), d[E[:, 0] == p].mean()) for p in np.unique(E[:, 0])]); print("vues les moins ressemblantes (PK, écart moyen, rendu moins photo) :", [(int(p), round(x), round(y)) for p, x, y in v[np.argsort(-v[:, 1])][:12]])
    for i in np.argsort(-np.abs(d))[:24]:
        if abs(d[i]) > a.seuil:
            print(f"  PK {E[i, 0]:6.0f}  {'gauche' if E[i, 1] < -25 else 'droite' if E[i, 1] > 25 else 'avant '} {E[i, 1]:+4.0f}°  photo {E[i, 2]:3.0f} %  rendu {E[i, 3]:3.0f} %  {'arbre ou relief qui manque' if d[i] > 0 else 'trop haut, trop plein ou en trop'}")
    if a.ecrire:
        with open(RACINE / "docs" / "releve" / "silhouettes.csv", "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f, lineterminator="\n"); w.writerow(["pk_m", "azimut_deg", "ciel_photo_pct", "ciel_rendu_pct"]); w.writerows(L)


if __name__ == "__main__":
    main()
