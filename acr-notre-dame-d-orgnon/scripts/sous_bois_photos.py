"""Sous-bois et couvre-sol verts que les photos 360° montrent là où le décor laissait la terre nue (29/12/2026).

    python scripts/sous_bois_photos.py lire          # cloud : part de feuillage de chaque photo (5 min), gardée hors du dépôt
    python scripts/sous_bois_photos.py chercher      # cloud : après 10b -> data/reference/sous_bois_photos.csv.gz (80 s), puis relancer 10b
    python scripts/sous_bois_photos.py controler     # cloud : ce qui reste de vert sur le sol nu, avec ces plantes (80 s)

Constat du tour 1 : au PK 400, les photos montrent des talus couverts de lierre et de petites plantes ; nos talus restaient bruns entre les
buissons. Le laser (juin 2021, feuilles aux arbres) voit mal ce tapis, et la carte du sol des photos s'arrête à 10 m du bord.
Méthode : chaque photo regarde le sol de NOTRE décor, carreau de 50 cm par carreau de 50 cm, jusqu'à 20 m du bord. Si rien chez nous ne cache un
carreau et que la photo y est verte, elle vote pour une plante ; si elle y voit de la terre, des feuilles mortes ou des cailloux, elle vote
contre. Une plante qui manque plus près ne trompe qu'une photo ou deux : les autres, prises 5 m plus loin, voient le vrai sol.
10b_vegetation_reelle.py appelle poser() : une petite plante par carreau vert, au plus à la hauteur mesurée par le laser (18 cm à 1,2 m).
Herbe ou feuilles ? Là où le laser ne voit rien de haut, la part d'herbe sèche mêlée au vert (carte du sol des photos) tranche, carreau par carreau ;
après l'arrivée (jardins, prés tondus, oliveraies), c'est de l'herbe. Ces carreaux-là reçoivent des touffes (16_paquet_unreal.py appelle herbes()).
Photos : Région Sud, Panoramax, Etalab 2.0.
"""
from __future__ import annotations

import csv
import gzip
import multiprocessing
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

RACINE = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(RACINE / "scripts"))
FICHIER = RACINE / "data" / "reference" / "sous_bois_photos.csv.gz"
CASE, PORTEE, LARGE = 0.5, (2.3, 22.0), 20.0             # m : carreau, distances à l'appareil, largeur au-delà du bord
GARRIGUE = (2900.0, 5000.0)                                # PK final : talus et dessus des parois couverts de garrigue ; ses taches vertes ne sont pas de l'herbe
APRES_ARRIVEE = 5850.0                                    # PK final : au-delà, jardins et prés tondus
PLEIN = 0.62                                             # part de pixels verts dans un tapis de feuilles continu (ombres et tiges comprises)
TOUFFES = (("GreenGrass03/SM_Greengrass03", 0.45, 0.8, 1.3), ("GreenGrassLong02/SM_GreengrassLong02", 0.30, 0.6, 1.1), ("DryGrass05/SM_Drygrass05", 0.25, 0.55, 0.9))      # modèle, part, échelles : l'herbe de novembre est surtout verte
DEMI, FIN, BAS, ETAGES = 24.0, 0.25, 14.0, 104           # m : demi-côté et maille du décor autour d'une photo, profondeur sous l'appareil, nombre de couches


def _cache():
    import photos360 as p3
    return p3.PHOTOS / "sous_bois"


def _lire(i):
    """Part de feuillage (0-255) d'une photo, au huitième de sa taille, de 36 degrés au-dessus à 54 au-dessous de l'horizon."""
    import cv2

    import chaussee_photos as cp
    import lumiere_photos as lp
    import sol_des_photos as sp
    cv2.setNumThreads(1); ids, q, C, s = cp.poses(); f = _cache() / f"{ids[i]}.png"
    if f.exists():
        return 0
    lin, H, L, y0 = sp.image(ids[i], 4); ds, t = np.meshgrid(np.concatenate([np.arange(-16, -4.9, 0.5), np.arange(5, 16.1, 0.5)]), np.arange(-1.5, 1.6, 0.5)); ss = s[i] + ds.ravel(); x, y = cp.sur_axe(ss, t.ravel())
    az, el, _ = cp.projeter(np.column_stack([x, y, cp.altitude(ss, t.ravel(), x, y)]), q[i], C[i]); route = cv2.remap(lin, ((az / 360 + 0.5) * L - 0.5).astype(np.float32)[None], ((0.5 - el / 180) * H - 0.5 - y0).astype(np.float32)[None], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)[0]
    a = sp.classes(lin, *sp.lumiere(route), 0.5)[0]                                        # d'après la teinte telle quelle
    G, S0, _ = lp.lire_table()[ids[i]]; rel = cv2.GaussianBlur((lp.vraie(lin) - (lp.gain(G, (np.arange(L) + 0.5) / L * 360 - 180) + S0)[None]).astype(np.float32), (0, 0), 1.0); c = lambda v, z0, z1: np.clip((v - z0) / (z1 - z0), 0, 1)  # noqa: E731
    b = c(rel[..., 1] - rel[..., 0], -0.04, 0.10) * c(rel[..., 1] - rel[..., 2], 0.06, 0.22)     # et comparée à l'enrobé : plus vert que rouge, plus vert que bleu
    cv2.imwrite(str(f), (cv2.resize((0.5 * (a + b)).astype(np.float32), (L // 2, lin.shape[0] // 2), interpolation=cv2.INTER_AREA) * 255 + 0.5).astype(np.uint8)); return 1


def lire():
    import chaussee_photos as cp
    _cache().mkdir(exist_ok=True); t0 = time.time(); n = len(cp.poses()[0])
    with ProcessPoolExecutor(4, mp_context=multiprocessing.get_context("spawn")) as ex:
        print(f"{sum(ex.map(_lire, range(n), chunksize=10))} photos lues sur {n} en {time.time() - t0:.0f} s")


def _decor(tout=False):
    """Plantes posées par 10b, sans celles de ce script (sauf `tout`) : position du modèle, altitude de sa base, hauteur, dix rayons ; et carreaux de sol à regarder."""
    import pandas as pd

    import buissons_photos as bp
    import plantes_du_bord as pb
    F = pb.formes(); B = pb.bords(); L = []
    for f in ("arbres.csv", "arbustes.csv.gz"):
        a = pd.read_csv(RACINE / "data" / "processed" / f, low_memory=False); a = a[a.maillage.notna()]; m = np.array([str(x).rsplit("/", 1)[-1] for x in a.maillage]); k = np.isin(m, list(F)) & (a.dist_axe_m.values < 48); a, m = a[k], m[k]; s = a.echelle.values.astype(float); pied = a.rehausse_m.values.astype(float); u = lambda c: np.nan_to_num(a[c].values.astype(float)) if c in a else np.zeros(len(a))  # noqa: E731
        pen = np.tan(np.radians(-u("tangage_deg"))) * pied; la = np.radians(u("lacet_deg")); L.append(np.column_stack([a.x_l93 + u("decale_x_m") + pen * np.cos(la), a.y_l93 + u("decale_y_m") - pen * np.sin(la), a.z_sol_m + pied, np.array([F[x][1] for x in m]) * s, np.array([F[x][2] for x in m]) * s[:, None]]))
    P = np.vstack(L)
    if FICHIER.exists() and not tout:                                                       # nos propres petites plantes : on repart sans elles
        from scipy.spatial import cKDTree
        P = P[~((cKDTree(np.array([[float(r["x_l93"]), float(r["y_l93"])] for r in table()])).query(P[:, :2])[0] < 0.02) & (P[:, 3] < 1.6))]
    axe = B[1]["axe"][:, :2]; X = np.unique(np.round((axe[::2, None] + np.stack(np.meshgrid(np.arange(-27, 27.1, CASE), np.arange(-27, 27.1, CASE)), -1).reshape(1, -1, 2)) / CASE).astype(np.int64).reshape(-1, 2)[::1], axis=0) * CASE; pk, tt, b, _ = pb.au_bord(X, B); k = (b > 0.3) & (b < LARGE); X, pk, tt, b = X[k], pk[k], tt[k], b[k]
    return P, X, bp._sol(X), pk, tt, b


_G = {}


def _ouvrir(f):
    from scipy.spatial import cKDTree
    d = np.load(f); _G.update({k: d[k] for k in d.files}); _G["AP"], _G["AX"] = cKDTree(_G["P"][:, :2]), cKDTree(_G["X"])


def _voter(i):
    """Carreaux que la photo i voit sur le sol de notre décor : rang, part de vert (0-255), distance (dm)."""
    import cv2

    import buissons_photos as bp
    import chaussee_photos as cp
    import sol_des_photos as sp
    cv2.setNumThreads(1); ids, q, C, _ = cp.poses(); c = C[i]; im = cv2.imread(str(_cache() / f"{ids[i]}.png"), cv2.IMREAD_GRAYSCALE); P, X, Z = _G["P"], _G["X"], _G["Z"]; k = np.array(_G["AX"].query_ball_point(c[:2], PORTEE[1]), int); D = np.hypot(*(X[k] - c[:2]).T); k, D = k[D > PORTEE[0]], D[D > PORTEE[0]]
    if im is None or not len(k):
        return i, np.zeros(0, int), np.zeros(0, np.uint8), np.zeros(0, np.uint8)
    n = int(2 * DEMI / FIN); o = c[:2] - DEMI; z0 = c[2] - BAS; g = o[0] + (np.arange(n) + 0.5) * FIN, o[1] + (np.arange(n) + 0.5) * FIN; O = np.zeros((n, n, ETAGES), bool); G = np.stack(np.meshgrid(*g, indexing="ij"), -1); sol = bp._sol(G)
    for p in P[_G["AP"].query_ball_point(c[:2], DEMI + 4.0)]:
        h = p[3] / 10; r = p[4:] * 0.88
        for e in range(10):
            a, b_ = int((p[2] + e * h - z0) / FIN), int(np.ceil((p[2] + (e + 1) * h - z0) / FIN))
            if b_ <= 0 or a >= ETAGES or r[e] < 0.05:
                continue
            x0, x1, y0, y1 = (int(np.floor((p[0] - r[e] - o[0]) / FIN)), int(np.ceil((p[0] + r[e] - o[0]) / FIN)), int(np.floor((p[1] - r[e] - o[1]) / FIN)), int(np.ceil((p[1] + r[e] - o[1]) / FIN))); x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, n), min(y1, n)
            if x1 > x0 and y1 > y0:
                O[x0:x1, y0:y1, max(a, 0):min(b_, ETAGES)] |= ((g[0][x0:x1, None] - p[0]) ** 2 + (g[1][None, y0:y1] - p[1]) ** 2 <= max(r[e], 0.14) ** 2)[..., None]
    T = np.column_stack([X[k], Z[k] + 0.12]); d = np.arange(1.0, PORTEE[1], FIN); f = d[None] / D[:, None]; ok = d[None] < D[:, None] - 0.40; R = c[None, None] + (T - c)[:, None] * f[..., None]; I = np.clip(((R[..., :2] - o) / FIN).astype(int), 0, n - 1); J = np.clip(((R[..., 2] - z0) / FIN).astype(int), 0, ETAGES - 1)
    cache = (ok & (O[I[..., 0], I[..., 1], J] | (R[..., 2] < sol[I[..., 0], I[..., 1]] - 0.10))).any(1); u = np.clip(((T[:, :2] - o) / FIN).astype(int), 0, n - 1); w = np.clip(((T[:, 2] - z0) / FIN).astype(int), 0, ETAGES - 2); couvert = O[u[:, 0], u[:, 1], w] | O[u[:, 0], u[:, 1], w + 1]
    vu = ~cache & ~couvert; k, D, T = k[vu], D[vu], T[vu]; v = 0.0; L = im.shape[1]; H = L / 2
    if not len(k):
        return i, np.zeros(0, int), np.zeros(0, np.uint8), np.zeros(0, np.uint8)
    im = cv2.GaussianBlur(im, (0, 0), 1.0).astype(np.float32); bon = np.ones(len(k), bool)
    for a, b_ in ((0, 0), (-0.16, -0.16), (0.16, -0.16), (-0.16, 0.16), (0.16, 0.16)):
        az, el, _ = cp.projeter(T + (a, b_, 0.0), q[i], c); bon &= (el > np.interp(np.abs(az), *sp.VOITURE)) & (el < 34); v = v + cv2.remap(im, ((az / 360 + 0.5) * L - 0.5).astype(np.float32)[None], ((0.5 - el / 180) * H - 0.5 - 0.30 * H).astype(np.float32)[None], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)[0] / 5
    return i, k[bon], np.clip(v[bon] + 0.5, 0, 255).astype(np.uint8), np.clip(D[bon] * 10, 0, 255).astype(np.uint8)


def votes(tout=False):
    """Tous les votes : (plantes, carreaux X, Z, pk, t, bord), rangs, vert (0-1), distances."""
    import chaussee_photos as cp
    d = _decor(tout); f = _cache() / "decor.npz"; np.savez(f, **dict(zip(("P", "X", "Z", "pk", "t", "b"), d))); K, V, D = [], [], []
    with ProcessPoolExecutor(4, mp_context=multiprocessing.get_context("spawn"), initializer=_ouvrir, initargs=(str(f),)) as ex:
        for _, k, v, r in ex.map(_voter, range(len(cp.poses()[0])), chunksize=16):
            K.append(k); V.append(v); D.append(r)
    return d, np.concatenate(K), np.concatenate(V) / 255.0, np.concatenate(D) / 10.0


def part_verte(n, K, V):
    """Par carreau : nombre de photos et part de vert que les deux tiers d'entre elles dépassent (NaN si une seule le voit)."""
    o = np.lexsort((V, K)); k, v = K[o], V[o]; nb = np.bincount(k, minlength=n); a = np.concatenate([[0], np.cumsum(nb)[:-1]]); q = np.full(n, np.nan); m = nb >= 2; q[m] = v[(a + np.floor(0.35 * (nb - 1) + 1e-6).astype(int))[m]]; return nb, q


def table():
    with gzip.open(FICHIER, "rt", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _pres(pk, t):
    """Points au droit d'un pré : ses taches vertes sont de l'herbe rase."""
    import importlib
    lus = importlib.import_module("10b_vegetation_reelle").bords_lus(); out = np.zeros(len(pk), bool)
    for c, m in (("g", t < 0), ("d", t >= 0)):
        e = lus[c]; p = np.array([x[0] for x in e]); pre = np.array([x[2] <= 0.12 and x[4] >= 0.6 for x in e]); j = np.clip(np.searchsorted(p, pk[m]), 1, len(p) - 1); j -= (pk[m] - p[j - 1]) < (p[j] - pk[m]); out[m] = pre[j]
    return out


def _part_seche(pk, t, b):
    """Part d'herbe sèche dans ce qui n'est pas brun, à 1 m près (carte du sol des photos, 0 à 10 m du bord ; plus loin, la valeur à 9,5 m)."""
    from scipy.ndimage import uniform_filter
    d = np.load(RACINE / "data" / "reference" / "sol_des_photos.npz"); out = np.full(len(pk), 0.45)
    for c, m in (("g", t < 0), ("d", t >= 0)):
        v, s = (d[f"{c}_{k}"].astype(np.float32) for k in ("vert", "sec")); vu = (v < 255) & (s < 255); a, w = (uniform_filter(np.where(vu, x, 0.0), (9, 9)) for x in (s, v + s))
        i = np.clip(np.round((pk[m] - float(d["pk0"])) / 0.25).astype(int), 0, len(v) - 1); j = np.clip((b[m] / 0.25).astype(int), 0, 38); out[m] = np.where(w[i, j] > 4.0, a[i, j] / np.maximum(w[i, j], 1e-3), 0.45)
    return out


def choisir(P, X, Z, pk, t, b, nb, q, rng):
    """Petites plantes : (x, y, hauteur, rayon, part de vert, sous un arbre ?, herbe ?)."""
    import bords_lus
    from scipy.ndimage import gaussian_filter
    from scipy.spatial import cKDTree
    ij = np.round(X / CASE).astype(int); ij -= ij.min(0); forme = ij.max(0) + 1; A = np.zeros(forme, np.float32); N = np.zeros(forme, np.float32); m = np.isfinite(q); p = np.minimum(nb[m], 6).astype(np.float32); A[ij[m, 0], ij[m, 1]] = q[m] * p; N[ij[m, 0], ij[m, 1]] = p
    a, n = gaussian_filter(A, 0.6), gaussian_filter(N, 0.6); c = np.clip(np.where(n > 0.4, a / np.maximum(n, 1e-6), 0.0)[ij[:, 0], ij[:, 1]] / PLEIN, 0, 1); c = np.where((pk > GARRIGUE[0]) & (pk < GARRIGUE[1]) & (b > 1.5), np.minimum(1.45 * c, 1.0), c); c = np.where((nb >= 1) & (c > 0.22) & (b > 0.5) & ~_pres(pk, t), c, 0.0)
    pas = CASE / 2; sol = {(u, v): z for (u, v), z in zip(map(tuple, ij), Z)}; raide = np.array([max(abs(sol.get((u + 1, v), z) - sol.get((u - 1, v), z)), abs(sol.get((u, v + 1), z) - sol.get((u, v - 1), z))) for (u, v), z in zip(map(tuple, ij[c > 0]), Z[c > 0])]) / (4 * pas)
    k = np.flatnonzero(c > 0); k = k[raide < 1.35]; k = k[rng.random(len(k)) < c[k]]; Y = X[k] + rng.uniform(-0.22, 0.22, (len(k), 2))                                                             # au-delà de 53 degrés, c'est de la roche
    L = np.load(RACINE / "data" / "reference" / "couvert_bas.npz"); i = np.clip(np.round((pk[k] - float(L["pk0"])) / float(L["pas"])).astype(int), 0, len(L["g_part"]) - 1); j = np.clip((b[k] / 0.5).astype(int), 0, 39); part, haut = (np.where(t[k] < 0, L[f"g_{z}"][i, j], L[f"d_{z}"][i, j]).astype(float) for z in ("part", "haut_cm"))
    part = np.where(part > 100, 0, part); H = np.where((part >= 12) & (haut < 255), np.clip(haut / 100 * rng.uniform(0.8, 1.05, len(k)), 0.22, 1.2), rng.uniform(0.18, 0.42, len(k))); r = np.minimum(np.clip(0.24 + 0.35 * H + rng.uniform(-0.05, 0.08, len(k)), 0.24, 0.62), np.maximum(b[k] - 0.12, 0.2)); ga = (pk[k] > GARRIGUE[0]) & (pk[k] < GARRIGUE[1]) & (b[k] > 1.5); H = np.where(ga & (part < 12), rng.uniform(0.32, 0.68, len(k)), H); r = np.where(ga, np.maximum(r, np.minimum(0.26 + 0.38 * H, b[k] - 0.4)), r); H = np.maximum(H, 1.25 * r)                     # le modèle du jeu garde ses proportions : aussi haut que sa largeur le demande
    G = P[P[:, 3] > 1.0]; R = G[:, 4:].max(1); sous = np.zeros(len(k), bool)
    for s, v in enumerate(cKDTree(G[:, :2]).query_ball_point(Y, 5.0)):
        v = np.array(v, int); sous[s] = len(v) > 0 and bool(((np.hypot(*(G[v, :2] - Y[s]).T) < 0.9 * R[v]) & (G[v, 2] + 0.5 * G[v, 3] - Z[k[s]] > 2.0)).any())
    herbe = (part < 12) & (rng.random(len(k)) < np.where((pk[k] > APRES_ARRIVEE) & (b[k] > 2.5), 1.0, np.clip((_part_seche(pk[k], t[k], b[k]) - 0.30) / 0.30, 0.0, 1.0) * np.where(ga, 0.08, 1.0) * (0.2 + 0.8 * bords_lus.herbe_lue(pk[k], t[k] < 0))))
    return np.column_stack([Y, H, r, c[k], sous, herbe])


def _bilan(nom, b, nb, q):
    print(nom); print("  bord (m)  carreaux nus vus  part de vert  >= 0,2 / 0,35 / 0,5")
    for a, c in ((0.3, 2), (2, 4), (4, 6), (6, 9), (9, 12), (12, 16), (16, 20)):
        m = (nb >= 2) & (b >= a) & (b < c); print(f"  {a:4.1f}-{c:<3d} {m.sum():8d}          {q[m].mean():.2f}         {(q[m] >= .2).mean():.2f}  {(q[m] >= .35).mean():.2f}  {(q[m] >= .5).mean():.2f}")


def chercher():
    t0 = time.time(); (P, X, Z, pk, t, b), K, V, _ = votes(); nb, q = part_verte(len(X), K, V); _bilan(f"sol nu de notre décor, vu par les photos ({time.time() - t0:.0f} s)", b, nb, q); rng = np.random.default_rng(2912)
    np.savez_compressed(_cache() / "votes.npz", X=X, Z=Z, pk=pk, t=t, b=b, nb=nb, q=q); W = choisir(P, X, Z, pk, t, b, nb, q, rng)
    with open(FICHIER, "wb") as f0, gzip.GzipFile(filename="", mode="wb", fileobj=f0, mtime=0) as f1:
        f1.write(("x_l93,y_l93,hauteur_m,rayon_m,part_verte,sous_arbre,herbe\n" + "".join(f"{x:.2f},{y:.2f},{h:.2f},{r:.2f},{c:.2f},{int(s)},{int(e)}\n" for x, y, h, r, c, s, e in W)).encode())
    print(f"{int(W[:, 6].sum())} carreaux d'herbe ; le reste :"); W = W[W[:, 6] == 0]; print(f"{len(W)} petites plantes, dont {int(W[:, 5].sum())} sous un arbre ; hauteur médiane {np.median(W[:, 2]):.2f} m ; {np.pi * (W[:, 3] ** 2).sum():.0f} m2 ; {time.time() - t0:.0f} s -> {FICHIER.name}")


def controler():
    """Ce qui reste de vert sur le sol nu du décor complet, et ce que les plantes ajoutées cachent de sol brun."""
    (_, X, *_, b), K, V, _ = votes(True); nb, q = part_verte(len(X), K, V); _bilan("sol nu du décor complet, vu par les photos", b, nb, q); d = np.load(_cache() / "votes.npz"); avant, qa = d["nb"], d["q"]; m = (avant >= 2) & (nb == 0); print(f"carreaux maintenant couverts ou cachés : {m.sum()}, part de vert moyenne {np.nanmean(qa[m]):.2f} ; restés nus : {((avant >= 2) & (nb > 0)).sum()}, {np.nanmean(qa[(avant >= 2) & (nb > 0)]):.2f}")


def poser(V, lus, rng):
    """Ajoute ces plantes à celles de l'étape 10b (dict de tableaux). Renvoie (V complété, nombre)."""
    import plantes_du_bord as pb
    if not FICHIER.exists():
        return V, 0
    T = np.array([[float(v) for v in r.values()] for r in table()]); T = T[T[:, 6] == 0]; m = len(T); pk, t, _, _ = pb.au_bord(T[:, :2], pb.bords()); ess = np.empty(m, dtype=object)
    for c, k in (("g", t < 0), ("d", t >= 0)):
        p = np.array([x[0] for x in lus[c]])
        for i in np.flatnonzero(k):
            w = dict(lus[c][int(np.abs(p - pk[i]).argmin())][5]); w["garrigue"] = w.get("garrigue", 0.0) + 0.8 * max(sum(w.values()), 0.1); n = list(w); v = np.array([w[x] for x in n], float); g = n[rng.choice(len(n), p=v / v.sum())]
            ess[i] = "buisson_sous_bois" if T[i, 5] or pk[i] > APRES_ARRIVEE else f"buisson_{g}" + ("_bas" if g == "caduc" else "")
    W = {"xy": T[:, :2], "c": T[:, :2].copy(), "H": T[:, 2], "base": np.zeros(m), "R": T[:, 3], "diam": np.full(m, np.nan), "etage": np.full(m, 3), "ess": ess, "photo": np.zeros(m, bool), "forme": np.full(m, "", dtype=object)}
    return {k: np.concatenate([V[k], W[k]]) for k in V}, m


def herbes(rng, ecart=0.75):
    """Touffes d'herbe des carreaux verts sans rien de haut (16_paquet_unreal.py) : (positions L93, modèles, échelles)."""
    from scipy.spatial import cKDTree
    X = np.array([(float(r["x_l93"]), float(r["y_l93"])) for r in table() if r["herbe"] == "1"]) if FICHIER.exists() else np.zeros((0, 2)); pris = np.zeros(len(X), bool); garde = []
    A = cKDTree(X) if len(X) else None
    for i in rng.permutation(len(X)):
        if not pris[i]:
            garde.append(i); pris[A.query_ball_point(X[i], ecart)] = True
    k = rng.choice(len(TOUFFES), len(garde), p=[e[1] for e in TOUFFES]); return X[garde], np.array([e[0] for e in TOUFFES], dtype=object)[k], rng.uniform(np.array([e[2] for e in TOUFFES])[k], np.array([e[3] for e in TOUFFES])[k])


if __name__ == "__main__":
    if sys.argv[1:] == ["lire"]:
        lire()
    elif sys.argv[1:] == ["chercher"]:
        chercher()
    elif sys.argv[1:] == ["controler"]:
        controler()
    else:
        print(__doc__)
