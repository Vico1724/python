"""Où la photo montre-t-elle du feuillage, sur les bords et les parois ? (28/12/2026)

    python scripts/vert_des_photos.py            # cloud seulement (il faut les photos), 5 min -> data/reference/vert_des_photos.npz
    python scripts/vert_des_photos.py plantes    # seulement les plantes basses de la table, 3 min

Le laser (2021) voit des buissons que l'on a coupés depuis, et prend parfois une bosse de rocher pour une plante. Ici, chaque point des
bords (relief de roche_lidar.py, tous les 25 cm) est regardé sur les photos 360° les plus proches (12/09/2025). Résultat rangé en plan :
colonnes de 25 cm le long de la route, cases de 25 cm depuis le bord de l'enrobé (10 m) ; part de feuillage vert, de 0 à 100 ; 255 = caché
ou vu trop en biais. L'étape 10b n'ajoute de buissons que là où c'est vert.

Pour les plantes basses de vegetation_reelle.csv.gz, la mesure se fait dans leur volume (ellipse vue sur les trois photos les plus proches) :
sous un arbre, le sol est brun alors que la plante est bien là. « plantes » : une valeur par ligne de la table. L'étape 10b retire celles dont
le volume n'a rien de vert.
Photos : Région Sud, Panoramax, Etalab 2.0.
"""
from __future__ import annotations

import multiprocessing
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent)); sys.path.insert(0, str(Path(__file__).resolve().parent / "outils"))
import roche_lidar as rl  # noqa: E402

FICHIER = rl.REF / "vert_des_photos.npz"
RANGS, AVANCE, CASES, CASE = 56, 6.0, 40, 0.25      # rangs de 25 cm lus ; m de route de part et d'autre d'une photo ; cases en plan


def lire():
    """{côté: part verte (colonnes de 25 cm, cases de 25 cm depuis le bord), nan = non vu}, PK final de la première colonne ; ou None."""
    if not FICHIER.exists():
        return None
    d = np.load(FICHIER); return {c: np.where(d[c] == 255, np.nan, d[c] / 100.0).astype(np.float32) for c in "gd"}, float(d["pk0"])


def part_verte(L, pk, cote, bord, rayon):
    """Part de vert vue à la place d'une plante (PK final, « g » ou « d », m depuis le bord de l'enrobé, rayon) ; nan si la photo ne montre rien."""
    A, r = L[0][cote], max(rayon, 0.35); a0, a1 = (int(round((pk - L[1] + q) / CASE)) for q in (-r, r)); k0, k1 = (int(np.clip((bord + q) / CASE, 0, CASES)) for q in (-r, r + CASE)); v = A[max(a0, 0):a1 + 1, k0:k1]; v = v[np.isfinite(v)]; return float(v.mean()) if len(v) >= 4 else float("nan")


def lire_plantes(n):
    """Part de vert (0 à 1) dans le volume de chaque plante basse de la table (n lignes) ; nan : pas mesurée."""
    if FICHIER.exists():
        d = np.load(FICHIER)
        if "plantes" in d and len(d["plantes"]) == n:
            return np.where(d["plantes"] == 255, np.nan, d["plantes"] / 100.0)
    return np.full(n, np.nan)


def feuillage(lin):
    """Feuillage (0 à 1) d'après la teinte : vert franc, ou vert gris des chênes et de la garrigue ; ni roche, ni herbe jaune, ni ciel."""
    r, g, b = lin[..., 0], lin[..., 1], lin[..., 2]; mx, mn = lin.max(-1), lin.min(-1); e = np.maximum(mx - mn, 1e-9); sat = e / np.maximum(mx, 1e-6)
    t = np.where(mx == r, (g - b) / e, np.where(mx == g, 2 + (b - r) / e, 4 + (r - g) / e)) * 60 % 360
    return (np.clip((sat - 0.30) / 0.15, 0, 1) * np.clip((t - 44) / 10, 0, 1) * (t < 190) * (mx < 0.6)).astype(np.float32)


def _photo(a):
    import cv2
    import chaussee_photos as cp
    cv2.setNumThreads(1); i, lots = a; ids, q, C, _ = cp.poses(); lin = _image(ids[i]); H, L = lin.shape[:2]; V = [cv2.GaussianBlur(feuillage(lin), (0, 0), s) for s in (1.5, 3.0, 6.0)]; out = []
    for c, j0, X in lots:
        n, K = X.shape[:2]; az, el, D = cp.projeter(X.reshape(-1, 3), q[i], C[i]); az, el, D = (v.reshape(n, K) for v in (az, el, D)); d = X - C[i]; haut = np.degrees(np.arctan2(d[..., 2], np.hypot(d[..., 0], d[..., 1])))
        avant = np.maximum.accumulate(np.concatenate([np.full((n, 1), -90.0), haut[:, :-1]], 1), axis=1); vu = np.isfinite(haut) & (haut > avant - 0.4); taille = np.degrees(np.gradient(np.radians(haut), axis=1)); vu &= np.abs(taille) > 0.12
        k = np.where(D < 3.0, 2, np.where(D < 7.0, 1, 0)); x, y = (az / 360 + 0.5) * L - 0.5, (0.5 - el / 180) * H - 0.5; v = np.zeros((n, K), np.float32)
        for z in range(3):
            v = np.where(k == z, cv2.remap(V[z], x.astype(np.float32), y.astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP), v)
        out.append((c, j0, np.where(vu, v, 0), vu / np.maximum(D, 1.0) ** 2))
    return out


def _image(id_):
    import cv2
    import photos360 as p3
    im = cv2.imread(str(p3.PHOTOS / "hd" / f"{id_}.jpg"), cv2.IMREAD_REDUCED_COLOR_4)[..., ::-1]; H, L = im.shape[:2]; lin = cv2.resize(im, (L // 2, H // 2), interpolation=cv2.INTER_AREA).astype(np.float32) / 255
    return np.where(lin < 0.04045, lin / 12.92, ((lin + 0.055) / 1.055) ** 2.4)


def _volumes(a):
    """Part de vert dans la silhouette de quelques plantes vues d'une photo : [(rang de la plante, part, poids)]."""
    import cv2
    import chaussee_photos as cp
    from ponts_photos import VOITURE
    cv2.setNumThreads(1); i, rangs, C0, R, DZ = a; ids, q, C, _ = cp.poses(); V = cv2.GaussianBlur(feuillage(_image(ids[i])), (0, 0), 1.2); H, L = V.shape; g = np.linspace(-0.86, 0.86, 9); gx, gy = (v.ravel() for v in np.meshgrid(g, g)); k = np.hypot(gx, gy) <= 0.9; gx, gy = gx[k], gy[k]; out = []
    for n, c, r, dz in zip(rangs, C0, R, DZ):
        d = c - C[i]; h = np.hypot(d[0], d[1]); droite = np.array([d[1], -d[0], 0.0]) / max(h, 0.1); X = c + droite * (gx * r)[:, None] + np.array([0, 0, 1.0]) * (gy * dz)[:, None]; az, el, _ = cp.projeter(X, q[i], C[i]); vu = el > np.interp(np.abs(az), np.arange(13) * 15.0, VOITURE) + 0.5
        if vu.mean() > 0.6:
            x, y = ((az[vu] / 360 + 0.5) * L - 0.5).astype(np.float32), ((0.5 - el[vu] / 180) * H - 0.5).astype(np.float32); out.append((int(n), float(cv2.remap(V, x[None], y[None], cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP).mean()), 1.0 / max(h, 2.0) ** 2))
    return out


def plantes():
    """Une valeur par ligne de la table des plantes : part de vert dans le volume des plantes basses à moins de 10 m du bord."""
    import importlib.util
    import chaussee_photos as cp
    import plantes_du_bord as pb
    from scipy.spatial import cKDTree
    f = importlib.util.spec_from_file_location("v10b", Path(__file__).with_name("10b_vegetation_reelle.py")); m = importlib.util.module_from_spec(f); f.loader.exec_module(m); V = m.lire_table(); n = len(V["H"]); _, _, b, zr = pb.au_bord(V["c"], pb.bords())
    j = np.flatnonzero((np.array([e.startswith("buisson") for e in V["ess"]]) | (V["H"] < 5.0)) & (V["base"] < 1.3) & (b > 0.0) & (b < 10.0)); z = m.sol(V["c"][j]); z = np.where(np.isfinite(z), z, zr[j]); C0 = np.column_stack([V["c"][j], z + (V["base"][j] + V["H"][j]) / 2]); DZ = np.maximum((V["H"][j] - V["base"][j]) / 2, 0.15)
    _, _, C, _ = cp.poses(); d, k = cKDTree(C[:, :2]).query(C0[:, :2], 3, distance_upper_bound=18.0); J = []
    for i in range(len(C)):
        e = np.flatnonzero((k == i).any(1))
        if len(e):
            J.append((i, j[e], C0[e], np.maximum(V["R"][j][e], 0.2), DZ[e]))
    N, D = np.zeros(n), np.zeros(n)
    with ProcessPoolExecutor(3, mp_context=multiprocessing.get_context("spawn")) as ex:
        for r in ex.map(_volumes, J, chunksize=8):
            for i, v, w in r:
                N[i] += v * w; D[i] += w
    out = np.where(D > 0, np.clip(np.round(100 * N / np.maximum(D, 1e-9)), 0, 100), 255).astype(np.uint8); print(f"plantes basses : {len(j)}, mesurées {int((D > 0).sum())}, déciles {np.percentile(out[D > 0], np.arange(10, 100, 10)).astype(int)}"); return out


def main():
    if sys.argv[1:] == ["plantes"]:
        t0 = time.time(); a = dict(np.load(FICHIER)); a["plantes"] = plantes(); np.savez_compressed(FICHIER, **a); print(f"{time.time() - t0:.0f} s"); return
    import chaussee_photos as cp
    import pk_releve
    t0 = time.time(); s, P, M = rl.relief(); print(f"relief : {time.time() - t0:.0f} s", flush=True); sr = pk_releve.convertir(s, de="final", vers="releve"); ids, q, C, sp = cp.poses(); o = np.argsort(sp); J = []
    for k, i in enumerate(o):
        m0, m1 = (sp[i] - AVANCE, sp[i] + AVANCE); j = np.flatnonzero((sr >= m0) & (sr <= m1))
        if len(j):
            J.append((int(i), [(c, int(j[0]), P[c][j[0]:j[-1] + 1, :RANGS].astype(np.float64)) for c in "gd"]))
    N = {c: np.zeros((len(s), RANGS), np.float32) for c in "gd"}; D = {c: np.zeros((len(s), RANGS), np.float32) for c in "gd"}
    with ProcessPoolExecutor(3, mp_context=multiprocessing.get_context("spawn")) as ex:
        for r in ex.map(_photo, J, chunksize=8):
            for c, j0, v, w in r:
                e = np.s_[j0:j0 + len(v)]; N[c][e] += v * w; D[c][e] += w
    B = rl.rubans(); out = {}
    for c in "gd":
        E, Nn = B[c]; u = ((P[c][:, :RANGS, :2] - E[:, None, :2]) * Nn[:, None]).sum(2); i, k = np.nonzero((D[c] > 0) & (u >= 0) & (u < CASES * CASE)); q = (u[i, k] / CASE).astype(int); a, b = np.zeros((len(s), CASES), np.float32), np.zeros((len(s), CASES), np.float32)
        np.add.at(a, (i, q), N[c][i, k]); np.add.at(b, (i, q), D[c][i, k]); out[c] = np.where(b > 0, np.clip(np.round(100 * a / np.maximum(b, 1e-9)), 0, 100), 255).astype(np.uint8); R = M[c][:, :RANGS] & (D[c] > 0)
        v = out[c]; k = v < 255; print(c, f"vus {k.mean():.2f} ; part verte par mètre :", [round(float(v[:, a:a + 4][k[:, a:a + 4]].mean()) / 100, 2) for a in range(0, CASES, 4)], f"sur la roche {(N[c][R].sum() / D[c][R].sum()):.2f}")
    np.savez_compressed(FICHIER, pk0=s[0], plantes=plantes(), **out)
    print(f"{FICHIER.name} : {FICHIER.stat().st_size / 1e3:.0f} ko, {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
