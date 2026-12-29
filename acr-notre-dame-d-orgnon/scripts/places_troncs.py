"""Place exacte des troncs trouvés sur les photos, et fin des doublons (29/12/2026).

Pourquoi : le réseau (troncs_photos.py) hésite de part et d'autre d'un tronc. Un même pin donnait parfois deux troncs à 30 cm du vrai, et des
fantômes là où la vue d'une photo croise celle d'une autre : au PK 4737, cinq troncs posés pour deux pins. Ici, chaque tronc trouvé est cherché
au centimètre, par ses deux bords, sur les cinq photos les plus proches (largeur_troncs.reponse). Puis les troncs sont pris un à un, du plus
net au moins net ; chacun efface sa trace sur les photos : ce qui n'existait que par elle s'en va, les doublons aussi.

  python scripts/places_troncs.py [processus]     # cloud seulement (il faut les photos), environ 12 min, après « largeur_troncs.py tous »
  python scripts/places_troncs.py choix           # refait seulement le choix, depuis les dernières cartes (1 min)

Écrit dans data/reference/troncs_photos.csv : x_fin, y_fin (place affinée), garde (1 ou 0), nettete,
vu_de (photos d'où rien ne le cache). Lu par troncs_photos.troncs() et troncs_photos.degager().
"""
from __future__ import annotations

import csv
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent)); sys.path.insert(0, str(Path(__file__).resolve().parent / "outils"))
import troncs_photos as tp  # noqa: E402

CARTES = tp.TRAVAIL / "places.npz"; LARGEURS = np.array([0.08, 0.11, 0.15, 0.20, 0.27, 0.36, 0.48]); N, PAS_U, PHOTOS = 95, 0.02, 5
RAYON = 0.55; _g = np.arange(-RAYON, RAYON + 1e-6, 0.04); G0 = np.array([(x, y) for x in _g for y in _g if x * x + y * y <= RAYON ** 2]); LOIN = 0.05 * (G0 ** 2).sum(1) / RAYON ** 2
PRES, PAREIL, MOITIE, MINI = 1.6, 0.38, 0.5, 0.14          # m : portée d'un fantôme ; m : deux places qui n'en font qu'une ; netteté exigée près d'un tronc retenu, en part de la sienne ; et au moins


def carte(p):
    """Réponse des photos les plus proches autour du point p : (photo, largeur, place) et (photo, distance)."""
    import chaussee_photos as cp
    import largeur_troncs as lt
    lt.PENTES = np.arange(-0.3, 0.301, 0.1); lt.LARGEURS = LARGEURS; C = cp.poses()[2]; d = np.hypot(*(C[:, :2] - p).T); I = [int(i) for i in np.argsort(d)[:PHOTOS + 3] if 2.2 < d[i] < 10.5][:PHOTOS]; K = np.zeros((PHOTOS, len(LARGEURS), N), np.float16); M = np.full((PHOTOS, 2), -1.0)
    for n, i in enumerate(I if len(I) > 1 else []):
        u, o, _ = lt.reponse(i, p); R = np.where(o < -8, 0, o); K[n] = (R - np.median(R[:, np.abs(u) < 0.8], 1, keepdims=True))[:, :N]; M[n] = i, d[i]
    return K, M


def _lot(X):
    import cv2
    cv2.setNumThreads(1); return [carte(p) for p in X]


def cartes(X, fils=3):
    import multiprocessing as mp
    from concurrent.futures import ProcessPoolExecutor
    t = time.time(); lots = [X[a:a + 40] for a in range(0, len(X), 40)]; R = []
    with ProcessPoolExecutor(fils, mp_context=mp.get_context("spawn")) as ex:
        for j, r in enumerate(ex.map(_lot, lots)):
            R += r
            if j % 20 == 19:
                print(f"{(j + 1) * 40} troncs sur {len(X)}, {time.time() - t:.0f} s", flush=True)
    np.savez(CARTES, X=X, K=np.array([r[0] for r in R]), M=np.array([r[1] for r in R]))


def choisir(X, note, K, M):
    """(gardé, place, netteté) de chaque tronc trouvé."""
    import chaussee_photos as cp
    from scipy.spatial import cKDTree
    _, _, C, _ = cp.poses(); n = len(X); K = K.astype(np.float32); V = cKDTree(X).query_ball_point(X, 3.0); U = (np.arange(N) - N // 2) * PAS_U; az, ou = np.full((n, PHOTOS), np.nan), {}
    for j, k in zip(*np.nonzero(M[..., 0] >= 0)):
        i, r = int(M[j, k, 0]), M[j, k, 1]; v = (X[j] - C[i, :2]) / r; az[j, k] = tp.azimut(i, X[j:j + 1])[0][0]; u = np.clip(((G0 @ np.array([v[1], -v[0]])) * r / np.maximum(r + G0 @ v, 1.0) - U[0]) / PAS_U, 0, N - 1.001); ou[j, k] = u.astype(int), (u - u.astype(int))[None]

    def lire(j):
        F = [K[j, k][:, ou[j, k][0]] * (1 - ou[j, k][1]) + K[j, k][:, ou[j, k][0] + 1] * ou[j, k][1] for k in range(PHOTOS) if M[j, k, 0] >= 0]
        if len(F) < 2:
            return X[j], 0.2, 0.0
        F = np.array(F); T = (F.mean(0) if len(F) < 4 else np.sort(F, 0)[1:].mean(0)) - LOIN; k = np.unravel_index(T.argmax(), T.shape); return X[j] + G0[k[1]], LARGEURS[k[0]], float(T[k])          # sur quatre photos et plus, la moins bonne ne compte pas : tronc caché
    P = [lire(j) for j in range(n)]; lieu, larg, s = np.array([p[0] for p in P]), np.array([p[1] for p in P]), np.array([p[2] for p in P]); s0 = s.copy(); etat = np.zeros(n, int)
    while (etat == 0).any():
        j = int(np.where(etat == 0, s + 0.012 * np.minimum(note, 8.0), -9).argmax()); p = lieu[j] if s[j] > 0.10 else X[j]; v = [b for b in V[j] if etat[b] == 1]; d = np.array([np.hypot(*(lieu[b] - p)) for b in v] + [9.0]); voisin = max((s0[b] for b, x in zip(v, d) if x < PRES), default=0.0)
        if d.min() < PAREIL or (d.min() < PRES and s[j] < max(MOITIE * voisin, MINI)):
            etat[j] = -1; continue
        etat[j] = 1; lieu[j] = p
        for b in V[j]:                                                            # sa trace, sur les photos qui montrent ses voisins
            if etat[b]:
                continue
            for k in np.flatnonzero(M[b, :, 0] >= 0):
                r = M[b, k, 1]; a, q = tp.azimut(int(M[b, k, 0]), p[None]); c = np.radians((a[0] - az[b, k] + 180) % 360 - 180) * r; h = (larg[j] / 2 + 0.05) * r / q[0]
                if abs(c) - h < 1.2 and q[0] < r + 1.5:
                    m = np.abs(U - c)[None] < h + 0.25 * LARGEURS[:, None]; K[b, k][m] = np.minimum(K[b, k][m], 0.0)
            lieu[b], larg[b], s[b] = lire(b)
    return etat == 1, np.where((etat == 1)[:, None], lieu, X), s


def vus_de(X, lieu, garde, K, M, seuil=0.10):
    """Photos (début de leur identifiant) où le tronc se détache vraiment du fond à sa place retenue, entre 0,35 et 2,3 m du sol : de là, rien ne le cache.
    Sert à relever nos feuillages et à rabattre nos buissons qui le cacheraient (troncs_photos.degager)."""
    import chaussee_photos as cp
    ids = cp.poses()[0]; out = []
    for i in range(len(X)):
        v = []
        for k in np.flatnonzero(M[i, :, 0] >= 0) if garde[i] else []:
            n = int(M[i, k, 0]); a, a0 = tp.azimut(n, lieu[i:i + 1])[0][0], tp.azimut(n, X[i:i + 1])[0][0]; u = int(round(np.radians((a - a0 + 180) % 360 - 180) * M[i, k, 1] / PAS_U)) + N // 2; r = K[i, k][:, max(u - 3, 0):u + 4]
            v += [(float(r.max()), ids[n][:8])] if r.size else []
        out.append(" ".join(b for r, b in sorted(v, reverse=True) if r >= seuil))
    return out


def main(fils=3, refaire=True):
    P = tp.candidats(); t = time.time()
    if refaire:
        cartes(P[np.argsort(P[:, 6]), :2], fils)
    from scipy.spatial import cKDTree
    Z = np.load(CARTES); X = Z["X"]; d, k = cKDTree(P[:, :2]).query(X); assert d.max() < 0.02, "les troncs trouvés ont changé : relancer sans « choix »"
    g, lieu, s = choisir(X, P[k, 3], Z["K"], Z["M"]); vus = vus_de(X, lieu, g, Z["K"].astype(np.float32), Z["M"]); L = list(csv.DictReader(open(tp.SORTIE, encoding="utf-8"))); d, j = cKDTree(X).query(np.array([[float(r["x_l93"]), float(r["y_l93"])] for r in L]))
    for r, dd, i in zip(L, d, j):
        r.update({"x_fin": f"{lieu[i, 0]:.2f}", "y_fin": f"{lieu[i, 1]:.2f}", "garde": int(g[i]), "nettete": f"{s[i]:.2f}", "vu_de": vus[i]} if dd < 0.02 else {"x_fin": "", "y_fin": "", "garde": "", "nettete": "", "vu_de": ""})
    with open(tp.SORTIE, "w", encoding="utf-8", newline="") as h:
        w = csv.DictWriter(h, list(L[0]), lineterminator="\n"); w.writeheader(); w.writerows(L)
    b = P[k, 4]; print(f"{len(X)} troncs trouvés, {g.sum()} gardés ({(g & (b < 4)).sum()} sur {(b < 4).sum()} à moins de 4 m du bord) ; déplacés de {np.percentile(np.hypot(*(lieu - X)[g].T), [50, 90]).round(2)} m (médiane, 90 %) ; {time.time() - t:.0f} s")


if __name__ == "__main__":
    main(int(sys.argv[1]) if sys.argv[1:] and sys.argv[1].isdigit() else 3, sys.argv[1:2] != ["choix"])
