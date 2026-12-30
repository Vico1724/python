"""Pierres claires vues sur les photos 360°, à 25 cm près, des deux côtés de la route (29/12/2026).

    python scripts/pierres_photos.py lire [processus]     (photos hors dépôt ; une vingtaine de minutes) -> data/reference/pierres_photos.npz
    python scripts/pierres_photos.py                      (contrôle : endroits les plus pierreux)

Une pierre calcaire est à la fois plus claire et moins colorée que ce qui l'entoure à 20 cm ; une feuille morte, une herbe sèche ou une tache de soleil sont plus claires mais plus
chaudes. Ce signe-là ne dépend ni de l'ombre, ni du voile gris des photos à contre-jour, où la simple absence de couleur se lisait comme de la pierre. Les feuilles vernies du chêne vert
brillent en blanc : tout ce qui touche du vert est écarté. Lu par eboulis.py."""
from __future__ import annotations

import functools
import os
import pathlib
import multiprocessing
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
FICHIER = Path(__file__).resolve().parents[1] / "data" / "reference" / "pierres_photos.npz"
BRUTES = pathlib.Path("/home/user/donnees/journaux/pierres_brut")          # lectures photo par photo, hors dépôt
RANGS, AVANCE, PORTEE = 32, 9.0, (2.3, 9.5)             # cases de 25 cm depuis le bord ; m le long de la route ; distances utiles


def _marche(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def scores(lin, fonds=(24.0, 12.0)):
    """[part de pierre (0 à 1) de chaque pixel] d'une image linéaire R, V, B, une image par rayon de voisinage (pixels). Les grands flous se font sur une image réduite au quart."""
    import cv2
    g = lambda a, s: cv2.GaussianBlur(a, (0, 0), s)  # noqa: E731
    H, L = lin.shape[:2]; petit = lambda a: cv2.resize(a, (L // 4, H // 4), interpolation=cv2.INTER_AREA); grand = lambda a: cv2.resize(a, (L, H), interpolation=cv2.INTER_LINEAR)  # noqa: E731
    p = g(lin.astype(np.float32), 1.0) + 1e-3; l = cv2.log(p @ np.array([0.2126, 0.7152, 0.0722], np.float32)); q = cv2.log(p[..., 0] / p[..., 2]); v = np.clip((p[..., 1] - 0.5 * (p[..., 0] + p[..., 2])) / p[..., 1] - 0.04, 0, 0.12) / 0.12
    fixe = (1 - _marche(grand(g(petit(v), 1.25)), 0.18, 0.50)) * (1 - _marche(p.max(-1), 0.93, 0.995)); lp, qp = petit(l), petit(q)
    return [(_marche(l - grand(g(lp, f / 4)), 0.10, 0.34) * _marche(grand(g(qp, f / 4)) - q, 0.01, 0.10) * fixe).astype(np.float32) for f in fonds]


def _photo(a):
    import cv2
    import chaussee_photos as cp
    import sol_des_photos as sp
    cv2.setNumThreads(1); i, lots = a; ids, q, C, _ = cp.poses(); lin, H, L, y0 = sp.image(ids[i], 2); lin = lin.astype(np.float32); S = [cv2.GaussianBlur(s, (0, 0), 3.0) for s in scores(lin)]; out = []
    for c, j0, X in lots:
        n, K = X.shape[:2]; az, el, D = (v.reshape(n, K) for v in cp.projeter(X.reshape(-1, 3), q[i], C[i])); d = X - C[i]; haut = np.degrees(np.arctan2(d[..., 2], np.hypot(d[..., 0], d[..., 1]))); avant = np.maximum.accumulate(np.concatenate([np.full((n, 1), -90.0), haut[:, :-1]], 1), axis=1)
        vu = np.isfinite(haut) & (haut > avant - 0.4) & (el > np.interp(np.abs(az), *sp.VOITURE)) & (el < 34) & (np.abs(np.degrees(np.gradient(np.radians(haut), axis=1))) > 0.12) & (D > PORTEE[0]) & (D < PORTEE[1]); u, g_ = np.gradient(X, axis=1), np.gradient(X, axis=0) if n > 1 else np.zeros_like(X); m = np.zeros((n, K), np.float32)
        for a_, b_ in ((0, 0), (-0.3, -0.3), (0.3, -0.3), (-0.3, 0.3), (0.3, 0.3)):
            az_, el_, _ = cp.projeter((X + a_ * g_ + b_ * u).reshape(-1, 3), q[i], C[i]); xy = ((az_ / 360 + 0.5) * L - 0.5).reshape(n, K).astype(np.float32), ((0.5 - el_ / 180) * H - 0.5 - y0).reshape(n, K).astype(np.float32); z = [cv2.remap(s, *xy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE) for s in S]; m += np.where(D < 5.5, z[0], z[1]) / 5
        out.append((c, j0, np.where(vu, np.nan_to_num(m), 0).astype(np.float32), vu.astype(np.float32)))
    return out


def _garde(a):
    """Une photo, relue depuis son fichier si elle est déjà faite (hors dépôt) : une coupure ne fait rien perdre."""
    f = BRUTES / f"{a[0]:05d}.npz"; f.parent.mkdir(parents=True, exist_ok=True)
    if f.exists():
        try:
            Z = np.load(f); return [(c, int(Z[f"{c}_j0"]), Z[f"{c}_v"].astype(np.float32) / 65000.0, Z[f"{c}_w"].astype(np.float32)) for c in "gd" if f"{c}_j0" in Z]
        except Exception:          # fichier coupé en pleine écriture
            pass
    out = _photo(a); n = f.with_name(f.stem + "_neuf.npz"); np.savez_compressed(n, **{f"{c}_{k}": v for c, j0, m, w in out for k, v in (("j0", j0), ("v", np.round(65000 * np.clip(m, 0, 1)).astype(np.uint16)), ("w", w.astype(np.uint8)))}); os.replace(n, f)
    return out


def lire(nb=3):
    """Moyenne des photos qui voient la case, et deuxième meilleure lecture (le flou de vitesse ne fait que manquer des pierres)."""
    import chaussee_photos as cp
    import pk_releve
    import sol_des_photos as sp
    t0 = time.time(); Z = np.load(sp.BRUT); s = Z["s"]; sr = pk_releve.convertir(s, de="final", vers="releve"); G = {c: Z[f"P{c}"][:, :RANGS] for c in "gd"}; _, _, _, pp = cp.poses(); J = []
    for i in np.argsort(pp):
        j = np.flatnonzero(np.abs(sr - pp[i]) <= AVANCE)
        if len(j):
            J.append((int(i), [(c, int(j[0]), G[c][j[0]:j[-1] + 1]) for c in "gd"]))
    som, nbv, h1, h2 = ({c: np.zeros((len(s), RANGS), np.float32) for c in "gd"} for _ in range(4))
    with ProcessPoolExecutor(nb, mp_context=multiprocessing.get_context("spawn")) as ex:
        for m, out in enumerate(ex.map(_garde, J, chunksize=6)):
            for c, j0, v, w in out:
                r = slice(j0, j0 + len(v)); som[c][r] += v; nbv[c][r] += w; a, b = h1[c][r].copy(), h2[c][r].copy(); h1[c][r] = np.maximum(a, v); h2[c][r] = np.maximum(b, np.minimum(a, v))
            if m % 200 == 199:
                print(f"{m + 1} photos, {time.time() - t0:.0f} s", flush=True)
    out = {"pk0": np.float64(s[0] - 0.125)}
    for c in "gd":
        moy = som[c] / np.maximum(nbv[c], 1); out[c] = np.where(nbv[c] > 0, np.round(250 * np.clip(0.5 * moy + 0.5 * np.where(nbv[c] > 1, h2[c], moy), 0, 1)), 255).astype(np.uint8)
    np.savez_compressed(FICHIER, **out); print(f"écrit en {time.time() - t0:.0f} s : {FICHIER.stat().st_size / 1e6:.1f} Mo ; cases vues {np.mean(out['g'] < 255):.2f} {np.mean(out['d'] < 255):.2f}")


@functools.lru_cache(maxsize=2)
def _lisse(sigma=(2.0, 0.8)):
    from scipy import ndimage as ndi
    Z = np.load(FICHIER); out = {}
    for c in "gd":
        vu = (Z[c] < 255).astype(np.float32); w = ndi.gaussian_filter(vu, sigma); out[c] = np.where(w > 0.2, ndi.gaussian_filter(np.where(vu > 0, Z[c] / 250.0, 0).astype(np.float32), sigma) / np.maximum(w, 1e-3), 0)
    return out, float(Z["pk0"])


def part(pk, gauche, bord):
    """Part de pierre lue (0 à 1, avant étalonnage) aux points donnés : PK final, côté, distance au bord de l'enrobé."""
    from scipy import ndimage as ndi
    X, pk0 = _lisse(); g = np.asarray(gauche, bool); out = np.zeros(len(pk))
    for c, m in (("g", g), ("d", ~g)):
        out[m] = ndi.map_coordinates(X[c], [(np.asarray(pk)[m] - pk0) / 0.25 - 0.5, np.asarray(bord)[m] / 0.25 - 0.5], order=1, mode="nearest") * (np.asarray(bord)[m] < RANGS * 0.25)
    return out


if __name__ == "__main__":
    if sys.argv[1:2] == ["lire"]:
        lire(int(sys.argv[2]) if len(sys.argv) > 2 else 3)
    X, pk0 = _lisse()
    for c in "gd":
        e = X[c][:, 2:22].mean(1); m = np.convolve(e, np.ones(32) / 32, "same"); print(c, "moyenne", round(float(e.mean()), 3), "p50 90 99", np.percentile(e, [50, 90, 99]).round(3)); pris = []
        for j in np.argsort(-m):
            if all(abs(j - p) > 80 for p in pris):
                pris.append(j)
            if len(pris) > 23:
                break
        print("  plus pierreux :", " ".join(f"{pk0 + 0.25 * j:.0f}({m[j]:.2f})" for j in pris))
