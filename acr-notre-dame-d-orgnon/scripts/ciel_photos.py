"""Silhouettes sur le ciel : ce que les 1 241 photos 360° voient à travers nos arbres, cube par cube (29/12/2026).

Pourquoi : le feuillage posé vient du laser aérien de juin 2021. Depuis, des arbres ont poussé, d'autres ont perdu leurs branches ou sont tombés. Or une
photo qui voit le CIEL dans une direction prouve qu'il n'y a rien de plein sur toute cette ligne ; et si elle voit autre chose que le ciel là où notre décor
est ouvert, il manque un arbre ou un buisson. La silhouette contre le ciel est ce qui se remarque le plus, après la route et ses bords.

  python scripts/ciel_photos.py lire [processus]     # cloud seulement : part de ciel de chaque direction, photo par photo (hors du dépôt, 2 min)
  python scripts/ciel_photos.py voter [processus]    # cloud seulement : par cube de 50 cm, photos qui voient le ciel au travers, photos qui voient du plein (2 min)
  python scripts/ciel_photos.py garder               # cubes prouvés vides, et feuillage qui manque -> data/reference/ciel_photos.npz, lu par 10b (accorder)
  python scripts/ciel_photos.py manquer [processus]  # cloud seulement, après 10b : ce que les photos montrent plein là où notre décor laisse voir le ciel (40 s) ; puis garder et 10b
  python scripts/ciel_photos.py comparer [processus] # cloud seulement : nos arbres posés contre le ciel des photos, case de 1° par case de 1° (30 s)
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

import numpy as np

RACINE = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(RACINE / "scripts"), str(RACINE / "scripts" / "outils")]
FICHIER = RACINE / "data" / "reference" / "ciel_photos.npz"
CACHE = Path("/home/user/donnees/panoramax/ciel"); VOTES, MANQUES = Path("/home/user/donnees/journaux/ciel_votes.npz"), Path("/home/user/donnees/journaux/ciel_manques.npz")
DEG, BAS, HAUT = 0.5, -10.0, 70.0                             # maille (degrés), élévations gardées
NA, NE = int(360 / DEG), int((HAUT - BAS) / DEG); INCONNU = 255    # autour du soleil, tout est brûlé : on ne sait pas
SOLEIL, HALO = (243.0, 31.0), 9.0                             # azimut et hauteur du soleil des photos (12/09/2025, 14 h 45 UTC), rayon écarté
PORTEE = (2.0, 30.0)                                          # distances (m) où une photo juge un cube
ETAGES = 68; H = -12.0 + (np.arange(ETAGES) + 0.5) * 0.5        # étages de feuillage_manquant.py : cubes de 50 cm, de 12 m sous la route à 22 m au-dessus


def _directions():
    a = np.radians((np.arange(NA) + 0.5) * DEG); e = np.radians(HAUT - (np.arange(NE) + 0.5) * DEG); E, A = np.meshgrid(e, a, indexing="ij"); return np.stack([np.sin(A) * np.cos(E), np.cos(A) * np.cos(E), np.sin(E)], -1)


def ciel(im):
    """Part de ciel (0 à 1) de chaque pixel d'une photo BGR 8 bits : clair et bleuté, ou brûlé."""
    x = im.astype(np.float32) / 255; x = np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4); b, g, r = x[..., 0], x[..., 1], x[..., 2]; return ((b > 0.30) & (b >= 0.92 * g) & (b >= 0.80 * r)) | (x.mean(-1) > 0.80)


def _lire(lot):
    import cv2
    import chaussee_photos as cp
    import photos360
    from outils import orientation_photos360 as ori
    cv2.setNumThreads(1); ids, q, _, _ = cp.poses(); D = _directions(); s = np.radians(SOLEIL); so = np.array([np.sin(s[0]) * np.cos(s[1]), np.cos(s[0]) * np.cos(s[1]), np.sin(s[1])]); halo = D @ so > np.cos(np.radians(HALO))
    for i in lot:
        im = cv2.imread(str(photos360.PHOTOS / "hd" / f"{ids[i]}.jpg"), cv2.IMREAD_REDUCED_COLOR_8)
        if im is None:
            continue
        m = cv2.blur(ciel(im).astype(np.float32), (3, 3), borderType=cv2.BORDER_REPLICATE); h, L = m.shape; v = D @ ori.matrices(q[i][None])[0].T
        x = (np.degrees(np.arctan2(v[..., 0], v[..., 1])) / 360 + 0.5) * L - 0.5; y = (0.5 - np.degrees(np.arctan2(v[..., 2], np.hypot(v[..., 0], v[..., 1]))) / 180) * h - 0.5
        o = np.round(200 * cv2.remap(np.hstack([m, m[:, :2]]), (x % L).astype(np.float32), y.astype(np.float32), cv2.INTER_LINEAR)).astype(np.uint8); o[halo] = INCONNU; cv2.imwrite(str(CACHE / f"{ids[i]}.png"), o)
    return len(lot)


def _paquets(n, k):
    return [list(range(a, min(a + k, n))) for a in range(0, n, k)]


def _pool(f, lots, fils):
    from concurrent.futures import ProcessPoolExecutor
    from multiprocessing import get_context
    if fils <= 1:
        return map(f, lots)
    return ProcessPoolExecutor(fils, mp_context=get_context("spawn")).map(f, lots)


def lire(fils=3):
    import chaussee_photos as cp
    CACHE.mkdir(exist_ok=True); t0 = time.time(); n = sum(_pool(_lire, _paquets(len(cp.poses()[0]), 40), fils)); print(f"{n} photos en {time.time() - t0:.0f} s")


# --- relief et modèles vus de chaque photo ---------------------------------------------------------------------
_G = {}


def horizon(c, mnt, loin):
    """Élévation du relief (degrés) dans 360 directions de 1°."""
    a = np.radians(np.arange(360) + 0.5); r = np.geomspace(1.5, 380.0, 130); X, Y = c[0] + np.sin(a)[:, None] * r, c[1] + np.cos(a)[:, None] * r
    z = np.nan_to_num(np.ravel(mnt(X.ravel(), Y.ravel())).reshape(X.shape), nan=-9e3); e = np.degrees(np.arctan2(z - c[2], r)).max(1)
    r = np.geomspace(380.0, 9000.0, 70); z = np.nan_to_num(loin(c[0] + np.sin(a)[:, None] * r, c[1] + np.cos(a)[:, None] * r), nan=-9e3); return np.maximum(e, np.degrees(np.arctan2(z - c[2], r)).max(1))


def _loin():
    import rasterio
    with rasterio.open(RACINE / "data" / "raw" / "lointain" / "rgealti_25m.tif") as r:
        z, T = r.read(1).astype(np.float32), ~r.transform; vide = r.nodata
    if vide is not None:
        z[z == vide] = np.nan
    def f(x, y):
        j, i = T * (x, y); i, j = np.floor(i).astype(int), np.floor(j).astype(int); ok = (i >= 0) & (j >= 0) & (i < z.shape[0]) & (j < z.shape[1]); return np.where(ok, z[np.clip(i, 0, z.shape[0] - 1), np.clip(j, 0, z.shape[1] - 1)], np.nan)
    return f


def tranches(jusqua=60.0):
    """Vingt tranches par plante posée : (n, 20, 5) x, y, z, rayon, épaisseur (le rayon du modèle est lissé entre ses dix mesures, nul tout en haut) ; et la table des plantes."""
    import controle_feuillage as cf
    import plantes_du_bord as pb
    F = pb.formes(); L = [r for r in cf.poses(jusqua) if r[3] in F]; T = np.zeros((len(L), 20, 5), np.float32); X0 = np.array([919000.0, 6252000.0]); f = (np.arange(20) + 0.5) / 20; g = np.r_[0.0, (np.arange(10) + 0.5) / 10, 1.0]
    for i, (x, y, z, m, s, lac, tan) in enumerate(L):
        _, hm, prof, _, _ = F[m]; h = hm * s; a, l = np.radians(-tan), np.radians(lac)
        T[i] = np.column_stack([x - X0[0] + f * h * np.sin(a) * np.cos(l), y - X0[1] - f * h * np.sin(a) * np.sin(l), z + f * h * np.cos(a), np.interp(f, g, np.r_[prof[0], prof, 0.0]) * s, np.full(20, h / 20)])
    return T, L


def silhouette(c, T):
    """Nombre de tranches de feuillage dans chaque case de 1° (lignes de HAUT à BAS, colonnes 0 à 359°) ; c : place de l'appareil dans le repère de T."""
    q = T.reshape(-1, 5); q = q[q[:, 3] > 0.05]; dx, dy = q[:, 0] - c[0], q[:, 1] - c[1]; d = np.hypot(dx, dy); r = q[:, 3]; A = np.degrees(np.arctan2(dx, dy)); phi = np.where(d > r, np.degrees(np.arcsin(np.clip(r / np.maximum(d, 1e-3), 0, 1))), 180.0)
    j0 = np.ceil(A - phi - 0.5).astype(int); n = np.minimum(np.floor(A + phi - 0.5).astype(int) - j0 + 1, 360); g = np.flatnonzero(n > 0); n = n[g]; k = np.repeat(g, n); j = j0[k] + (np.arange(len(k)) - np.repeat(np.cumsum(n) - n, n))
    delta = np.radians(j + 0.5 - A[k]); u = d[k] * np.cos(delta); w = np.sqrt(np.maximum(r[k] ** 2 - (d[k] * np.sin(delta)) ** 2, 0)); ok = u + w > 0.05; k, j, u, w = k[ok], j[ok], u[ok], w[ok]; p1, p2 = np.maximum(u - w, 0.05), u + w
    b, h = q[k, 2] - q[k, 4] / 2 - c[2], q[k, 2] + q[k, 4] / 2 - c[2]; e0, e1 = np.degrees(np.arctan2(b, np.where(b > 0, p2, p1))), np.degrees(np.arctan2(h, np.where(h > 0, p1, p2)))
    N = int(HAUT - BAS); i0, i1 = np.clip(np.round(HAUT - e1), 0, N).astype(int), np.clip(np.round(HAUT - e0), 0, N).astype(int); j %= 360
    D = np.bincount(i0 * 360 + j, minlength=(N + 1) * 360) - np.bincount(i1 * 360 + j, minlength=(N + 1) * 360); return np.cumsum(D.reshape(N + 1, 360), 0)[:N]


def photo(nom):
    """Part de ciel par case de 1° (nan : inconnu)."""
    import cv2
    m = cv2.imread(str(CACHE / f"{nom}.png"), cv2.IMREAD_GRAYSCALE)
    if m is None:
        return None
    x = np.where(m == INCONNU, np.nan, m / 200.0).astype(np.float32); return (x[::2, ::2] + x[1::2, ::2] + x[::2, 1::2] + x[1::2, 1::2]) / 4


def _comparer(a):
    import chaussee_photos as cp
    from scipy.spatial import cKDTree
    lot, f = a
    if "T" not in _G:
        Z = np.load(f); _G["T"] = Z["T"]; _G["K"] = cKDTree(Z["T"][:, 0, :2]); _G["mnt"], _G["loin"] = cp._mnt(), _loin()
    T, K = _G["T"], _G["K"]; ids, _, C, _ = cp.poses(); O = []
    for i in lot:
        P = photo(ids[i])
        if P is None:
            continue
        c = C[i] - [919000.0, 6252000.0, 0.0]; M = silhouette(c, T[K.query_ball_point(c[:2], 70.0)]); O.append((i, np.where(np.isnan(P), 255, np.round(np.nan_to_num(P) * 200)).astype(np.uint8), np.minimum(M, 255).astype(np.uint8), horizon(C[i], _G["mnt"], _G["loin"]).astype(np.float32)))
    return O


def comparer(fils=3, sortie="/home/user/donnees/journaux/ciel_compare.npz"):
    """Photo et modèles posés, case par case de 1°, pour toutes les photos."""
    import chaussee_photos as cp
    t0 = time.time(); T, _ = tranches(); f = CACHE.parent / "ciel_tranches.npz"; np.savez(f, T=T); n = len(cp.poses()[0]); O = [o for r in _pool(_comparer, [(l, str(f)) for l in _paquets(n, 40)], fils) for o in r]
    np.savez_compressed(sortie, i=np.array([o[0] for o in O]), P=np.stack([o[1] for o in O]), M=np.stack([o[2] for o in O]), E=np.stack([o[3] for o in O])); print(f"{len(O)} photos, {len(T)} plantes, {time.time() - t0:.0f} s -> {sortie}")


def fuseaux():
    """Troncs posés et poteaux, en tranches de 50 cm (même forme que tranches()) : sans eux, un tronc de la photo passerait pour un feuillage qui manque."""
    import csv
    import mobilier
    import plantes_du_bord as pb
    L = []
    for r in csv.DictReader(open(RACINE / "data" / "processed" / "arbres.csv", encoding="utf-8")):
        if r["bord_m"] and float(r["bord_m"]) < 40 and r.get("tronc") and float(r["tronc_diam_m"] or 0) > 0.05:
            h = np.arange(0.25, float(r["rehausse_m"] or 0) + 1.5, 0.5); q = pb.trace_du_tronc(r, h); L += [(float(r["x_l93"]) - 919000 + q[i, 0], float(r["y_l93"]) - 6252000 + q[i, 1], float(r["z_sol_m"]) + h[i], float(r["tronc_diam_m"]) / 2 + 0.05, 0.5) for i in range(len(h))]
    for o in mobilier.objets()[0]:
        if "Poteau" in o["type"]:
            L += [(o["x"] - 919000, o["y"] - 6252000, o["z_sol"] + h, 0.2, 0.5) for h in np.arange(0.25, 8.5, 0.5)]
    T = np.array(L, np.float32); T = T[np.argsort(T[:, 0])]; n = len(T) // 20 * 20; return T[:n].reshape(-1, 20, 5)


# --- votes par cube de 50 cm ----------------------------------------------------------------------------------
def _voter(a):
    """Votes d'un lot de photos sur les cubes du couloir : (colonnes touchées, ciel vu au travers, plein, photos)."""
    import chaussee_photos as cp
    import cv2
    from scipy.spatial import cKDTree
    lot, f = a
    if "xy" not in _G:
        Z = np.load(f); _G["xy"], _G["zr"] = Z["xy"], Z["zr"]; _G["Kc"] = cKDTree(_G["xy"]); _G["mnt"], _G["loin"] = cp._mnt(), _loin()
    xy, zr = _G["xy"], _G["zr"]; ids, _, C, _ = cp.poses(); dedans = []; el = HAUT - (np.arange(NE) + 0.5) * DEG
    P = C[lot, :2]; m = np.unique(np.concatenate([np.array(k, int) for k in _G["Kc"].query_ball_point(P, PORTEE[1])])); N = np.zeros((3, len(m), ETAGES), np.uint8); T = cKDTree(xy[m])
    for i in lot:
        x = cv2.imread(str(CACHE / f"{ids[i]}.png"), cv2.IMREAD_GRAYSCALE)
        if x is None:
            continue
        E = horizon(C[i], _G["mnt"], _G["loin"]); haut = np.repeat(np.maximum(E, np.maximum(np.roll(E, 1), np.roll(E, -1))), 2); ok = (x != INCONNU) & (el[:, None] > haut[None] + 0.75)
        g = 24; I = [np.pad(np.cumsum(np.cumsum(np.hstack([v[:, -g:], v, v[:, :g]]), 0), 1), ((1, 0), (1, 0))) for v in (np.where(ok, x, 0).astype(np.float64), ok.astype(np.float64))]
        k = np.array(T.query_ball_point(C[i, :2], PORTEE[1]), int); v = xy[m[k]] - C[i, :2]; d = np.hypot(v[:, 0], v[:, 1]); q = d > PORTEE[0]; k, v, d = k[q], v[q], d[q]
        z = zr[m[k]][:, None] + H[None] - C[i, 2]; e = np.degrees(np.arctan2(z, d[:, None])); az = np.degrees(np.arctan2(v[:, 0], v[:, 1])) % 360; c, h = np.nonzero((e > haut[np.minimum((az / DEG).astype(int), NA - 1)][:, None]) & (e < HAUT - 1.5))
        if not len(c):
            continue
        r = np.clip(np.round(np.degrees(np.arctan2(0.27, np.hypot(d[c], z[c, h]))) / DEG).astype(int), 3, 20); j = (az[c] / DEG).astype(int) + g; n = ((HAUT - e[c, h]) / DEG).astype(int)
        i0, i1, j0, j1 = np.clip(n - r, 0, NE), np.clip(n + r + 1, 0, NE), j - r, j + r + 1; s, w = (A[i1, j1] - A[i0, j1] - A[i1, j0] + A[i0, j0] for A in I); juge = w > 0.8 * (2 * r + 1) ** 2; p = s / np.maximum(w, 1) / 200
        for u, b in enumerate((juge & (p > 0.92), juge & (p < 0.30), juge)):
            N[u, k[c[b]], h[b]] += 1
    return m, N


def _manquer(a):
    """Cubes qui expliqueraient ce que la photo montre plein là où notre décor laisse voir le ciel."""
    import chaussee_photos as cp
    from scipy.ndimage import uniform_filter
    from scipy.spatial import cKDTree
    lot, f, g = a
    if "xy" not in _G:
        Z = np.load(f); _G["xy"], _G["zr"] = Z["xy"], Z["zr"]; _G["Kc"] = cKDTree(_G["xy"]); _G["mnt"], _G["loin"] = cp._mnt(), _loin(); Z = np.load(g); _G["T"] = Z["T"]; _G["K"] = cKDTree(Z["T"][:, :, :2].mean(1)); _G["Q"] = Z["Q"]
    xy, zr, T = _G["xy"], _G["zr"], _G["T"]; ids, _, C, _ = cp.poses(); el = HAUT - np.arange(int(HAUT - BAS)) - 0.5; m = np.unique(np.concatenate([np.array(k, int) for k in _G["Kc"].query_ball_point(C[lot, :2], PORTEE[1])])); N = np.zeros((len(m), ETAGES), np.uint8); K = cKDTree(xy[m]); lisse = lambda v: uniform_filter(np.hstack([v[:, -3:], v, v[:, :3]]), 3, mode="nearest")[:, 3:-3]  # noqa: E731
    for i in lot:
        P = photo(ids[i])
        if P is None:
            continue
        c = C[i] - [919000.0, 6252000.0, 0.0]; q = _G["Q"]; q = q[np.hypot(q[:, 0] - c[0], q[:, 1] - c[1]) < 40]; M = silhouette(c, T[_G["K"].query_ball_point(c[:2], 70.0)]) + (silhouette(c, q) if len(q) else 0); E = horizon(C[i], _G["mnt"], _G["loin"]); vu = ~np.isnan(P)
        trou = (lisse(np.nan_to_num(P, nan=1.0)) < 0.25) & (lisse((M > 0).astype(float)) < 0.15) & vu & (el[:, None] > E[None] + 1.5); g_ = 24; I = np.pad(np.cumsum(np.cumsum(np.hstack([trou[:, -g_:], trou, trou[:, :g_]]).astype(np.float64), 0), 1), ((1, 0), (1, 0)))
        k = np.array(K.query_ball_point(C[i, :2], PORTEE[1]), int); v = xy[m[k]] - C[i, :2]; d = np.hypot(v[:, 0], v[:, 1]); o = d > PORTEE[0]; k, v, d = k[o], v[o], d[o]
        z = zr[m[k]][:, None] + H[None] - C[i, 2]; e = np.degrees(np.arctan2(z, d[:, None])); az = np.degrees(np.arctan2(v[:, 0], v[:, 1])) % 360; a_, h = np.nonzero((e > E[np.minimum(az.astype(int), 359)][:, None]) & (e < HAUT - 1.5))
        if not len(a_):
            continue
        r = np.clip(np.round(np.degrees(np.arctan2(0.25, np.hypot(d[a_], z[a_, h]))) - 0.5).astype(int), 0, 10); j = az[a_].astype(int) + g_; n = (HAUT - e[a_, h]).astype(int); i0, i1, j0, j1 = np.clip(n - r, 0, len(el)), np.clip(n + r + 1, 0, len(el)), j - r, j + r + 1
        b = (I[i1, j1] - I[i0, j1] - I[i1, j0] + I[i0, j0]) > 0.7 * (2 * r + 1) ** 2; N[k[a_[b]], h[b]] += 1
    return m, N


def manquer(fils=3):
    """Votes « il manque quelque chose ici » -> hors du dépôt ; à lancer après 10b."""
    import chaussee_photos as cp
    import feuillage_manquant as fm
    t0 = time.time(); S = fm.Scene(); f, g = CACHE.parent / "ciel_colonnes.npz", CACHE.parent / "ciel_modeles.npz"; np.savez(f, xy=S.xy, zr=S.zr); np.savez(g, T=tranches()[0], Q=fuseaux().reshape(-1, 5)); V = np.zeros((len(S.xy), ETAGES), np.uint16); n = len(cp.poses()[0])
    for m, N in _pool(_manquer, [(l, str(f), str(g)) for l in _paquets(n, 60)], fils):
        V[m] += N
    np.savez(MANQUES, manque=np.minimum(V, 255).astype(np.uint8)); Z = np.load(VOTES)
    for k in (2, 3, 4, 6):
        b = (V >= k) & (Z["ciel"] == 0); print(f"  {k} photos au moins : {int(b.sum())} cubes, dont {int((b & S.L).sum())} dans le laser")
    print(f"{time.time() - t0:.0f} s")


def voter(fils=3):
    import feuillage_manquant as fm
    import chaussee_photos as cp
    t0 = time.time(); S = fm.Scene(); f = CACHE.parent / "ciel_colonnes.npz"; np.savez(f, xy=S.xy, zr=S.zr); V = np.zeros((3, len(S.xy), ETAGES), np.uint16); n = len(cp.poses()[0])
    for m, N in _pool(_voter, [(l, str(f)) for l in _paquets(n, 60)], fils):
        V[:, m] += N
    V = np.minimum(V, 255).astype(np.uint8); np.savez(VOTES, ciel=V[0], plein=V[1], vu=V[2]); print(f"{int((V[2] > 0).sum())} cubes jugés sur {V[2].size} ; {time.time() - t0:.0f} s"); bilan(); garder()


def _signature(S):
    import zlib
    return zlib.crc32(np.ascontiguousarray(S.I.astype(np.int32)).tobytes() + np.round(S.zr * 20).astype(np.int32).tobytes())


def garder(neuf=0):
    """Vide prouvé : le ciel vu au travers par deux photos, ou par une seule qu'aucune autre ne contredit. Plein à ajouter : ce que deux photos au moins montrent plein là où
    notre décor était ouvert, jamais traversé par le ciel, à moins d'un mètre du feuillage de 2021 (les arbres ont poussé) ; s'ajoute à ce qui était déjà gardé, sauf `neuf` = 1."""
    import feuillage_manquant as fm
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    from scipy.spatial import cKDTree
    S = fm.Scene(); Z = np.load(VOTES); C = (Z["ciel"] >= 2) | ((Z["ciel"] == 1) & (Z["plein"] == 0)); A = np.zeros_like(C)
    if MANQUES.exists():
        b = (np.load(MANQUES)["manque"] >= 2) & (Z["ciel"] == 0) & (S.Z - S.zs[:, None] > 0.5) & fm.gonfler(fm.gonfler(S.L, S.I, 1), S.I, 1); c, e = np.nonzero(b); P = np.column_stack([S.xy[c], S.Z[c, e]]); q = cKDTree(P).query_pairs(0.9, output_type="ndarray")
        _, lab = connected_components(coo_matrix((np.ones(len(q), np.int8), (q[:, 0], q[:, 1])), shape=(len(P), len(P))), directed=False); g = np.bincount(lab)[lab] >= 15; A[c[g], e[g]] = True
    if FICHIER.exists() and not neuf and "A" in np.load(FICHIER) and int(np.load(FICHIER)["signature"]) == _signature(S):
        A |= np.unpackbits(np.load(FICHIER)["A"].T, axis=1)[:, :ETAGES].astype(bool) & ~C
    np.savez_compressed(FICHIER, signature=_signature(S), C=np.packbits(C, axis=1).T, A=np.packbits(A, axis=1).T); print(f"{int(C.sum())} cubes vides, {int(A.sum())} cubes de feuillage à ajouter -> {FICHIER.name} ({FICHIER.stat().st_size / 1e6:.1f} Mo)")


def vide(S, quoi="C"):
    """10b : cubes prouvés vides (« C ») ou feuillage à ajouter (« A »), dans l'ordre des colonnes de feuillage_manquant.Scene (rien si le fichier manque)."""
    if not FICHIER.exists():
        return np.zeros_like(S.L)
    Z = np.load(FICHIER)
    if int(Z["signature"]) != _signature(S):
        raise SystemExit("ciel_photos.npz ne va pas avec feuillage_laser.npz : relancer « ciel_photos.py voter » (il faut les photos)")
    return np.unpackbits(Z[quoi].T, axis=1)[:, :ETAGES].astype(bool)


# --- 10b : houppiers et buissons ramenés sous la silhouette vraie ----------------------------------------------
TAILLES, POUSSES, ANCRES = (1.0, 0.92, 0.84, 0.76, 0.68, 0.6, 0.52, 0.44), (0.0, 0.4, 0.8, 1.2), {"cime": (1.0, 0.5, 0.0), "etage": (0.5, 1.0, 0.0), "buisson": (0.0,)}
GAIN, TROP, RIEN = 0.6, 0.03, 0.5                            # poids d'un cube de vrai feuillage couvert ; part de vide à partir de laquelle on corrige ; part de vide qui condamne la plante


def accorder(S, F, C, modeles, gain=GAIN, trop=TROP):
    """modeles : [(clé, « cime » / « etage » / « buisson », x, y, z du pied, maillage, échelle, lacet, tangage, poussée admise en m)] ;
    C : cubes prouvés vides. Rend {clé : None (à ôter) ou (facteur, part de la hauteur perdue rattrapée au pied, dx, dy)} et le bilan."""
    import feuillage_manquant as fm
    W = fm.gonfler(S.L, S.I, 1) & ~C; out = {}; n = dict.fromkeys(("juges", "corriges", "otes"), 0); av, ap = [0, 0], [0.0, 0]
    E = {k: np.array([(1.0, 0.0, p) for p in POUSSES] + [(f, a, p) for f in TAILLES if f < 1 for a in v for p in POUSSES]).T for k, v in ANCRES.items()}
    for cle, sorte, x, y, z, m, s, lac, tan, libre in modeles:
        _, hm, prof, _, _ = F[m]; h = hm * s; a = np.radians(-tan); dx, dy = np.cos(np.radians(lac)) * np.sin(a), -np.sin(np.radians(lac)) * np.sin(a); ca = np.cos(a); r2 = (np.asarray(prof) * s) ** 2
        k = np.array(S.K.query_ball_point((x + dx * h / 2, y + dy * h / 2), np.sqrt(r2.max()) + np.hypot(dx, dy) * h / 2 + (1.5 if libre else 0.3)), int)
        if len(k) < 4:
            continue
        Zk = S.Z[k]; haut = (Zk > z) & (Zk < z + h) & (Zk - S.zs[k][:, None] > 0.5); ck = C[k] & haut
        if not ck.any():
            continue
        q = (Zk - z) / (h * ca); D = haut & (q < 1) & ((S.xy[k, 0][:, None] - (x + q * h * dx)) ** 2 + (S.xy[k, 1][:, None] - (y + q * h * dy)) ** 2 <= r2[np.clip((q * 10).astype(int), 0, 9)]); nb, v = int(D.sum()), int((D & ck).sum())
        if nb < 8:
            continue
        n["juges"] += 1; av[0] += nb; av[1] += v
        if v <= trop * nb:
            ap[0] += nb; ap[1] += v; continue
        i, e = np.nonzero(ck | (W[k] & haut)); X, Y, Z_, vide_ = S.xy[k[i], 0], S.xy[k[i], 1], Zk[i, e], ck[i, e]; dd = D[i, e]; u = np.zeros(2)
        if libre > 0 and (dd & ~vide_).any():                 # du ciel vers le vrai feuillage
            u = np.array([X[dd & ~vide_].mean() - X[dd & vide_].mean(), Y[dd & ~vide_].mean() - Y[dd & vide_].mean()]); u /= max(np.hypot(*u), 1e-6)
        f, ancre, p = E[sorte]
        if libre <= 0:
            g = p == 0; f, ancre, p = f[g], ancre[g], p[g]
        hf = (h * f)[:, None]; q = (Z_[None] - z - (ancre * (1 - f) * h)[:, None]) / (hf * ca); D = (q > 0) & (q < 1); D &= (X[None] - x - (u[0] * p)[:, None] - q * hf * dx) ** 2 + (Y[None] - y - (u[1] * p)[:, None] - q * hf * dy) ** 2 <= r2[np.clip((q * 10).astype(int), 0, 9)] * (f ** 2)[:, None]
        v = D[:, vide_].sum(1); w = D[:, ~vide_].sum(1); nf = nb * f ** 3; note = v - gain * w + 0.05 * np.maximum(nf - v - w, 0) + 0.02 * nb * p; note[nf < 4] = np.inf; j = int(np.argmin(note)); j = j if note[j] < note[0] - 0.01 * nb else 0
        if note[j] >= 0 or v[j] > RIEN * nf[j]:
            out[cle] = None; n["otes"] += 1; continue
        ap[0] += nf[j]; ap[1] += int(v[j])
        if j:
            out[cle] = (float(f[j]), float(ancre[j]), float(u[0] * p[j]), float(u[1] * p[j])); n["corriges"] += 1
    return out, n | {"part_dans_le_ciel_avant": round(av[1] / max(1, av[0]), 3), "part_dans_le_ciel_apres": round(ap[1] / max(1, ap[0]), 3)}


def bilan():
    import feuillage_manquant as fm
    S = fm.Scene(); Z = np.load(VOTES); c, p, v = Z["ciel"], Z["plein"], Z["vu"]; print("cubes du laser jugés par les photos :", int((S.L & (v > 0)).sum()), "sur", int(S.L.sum()))
    for n in (1, 2, 3, 5):
        print(f"  ciel vu au travers par {n} photos au moins : {int((c >= n).sum())} cubes, dont {int(((c >= n) & S.L).sum())} où le laser voyait du feuillage en 2021 ; vus pleins aussi par d'autres : {100 * ((c >= n) & S.L & (p >= 2)).sum() / max(1, ((c >= n) & S.L).sum()):.0f} %")


def pied(r):
    """Pied du modèle d'une ligne d'arbres.csv ou d'arbustes.csv (sur l'axe penché, plus le décalage du houppier)."""
    v = lambda c: float(r.get(c) or 0); lac, tan, h = np.radians(v("lacet_deg")), np.radians(-v("tangage_deg")), v("rehausse_m")  # noqa: E731
    return v("x_l93") + h * np.sin(tan) * np.cos(lac) + v("decale_x_m"), v("y_l93") - h * np.sin(tan) * np.sin(lac) + v("decale_y_m"), v("z_sol_m") + h * np.cos(tan)


def accorder_les_arbres(S, F, C, arbres, cles, feuillage, pousse, vrais):
    """10b, entre ses deux passes : arbres (lignes), cles [(plante, étage)] ; corrige `feuillage` (listes d'étages) et `pousse` en place ; `vrais` : plantes dont une photo montre le tronc.
    Rend les plantes dont tout le feuillage est dans le ciel (arbres disparus depuis le laser de 2021) et le bilan."""
    M = [(c, "etage" if c[1] else "cime", *pied(r), r["maillage"].rsplit("/", 1)[1], float(r["echelle"]), float(r["lacet_deg"]), float(r["tangage_deg"]), 1.2) for r, c in zip(arbres, cles) if float(r["bord_m"]) < 14]
    O, b = accorder(S, F, C, M); absents = set(); gardes = 0
    for i in {c[0] for c in O}:
        L = []
        for e, (chemin, s, h0, *w) in enumerate(feuillage[i]):
            o = O.get((i, e), (1.0, 0.0, 0.0, 0.0))
            if o is None and e == 0 and i in vrais:           # le tronc est là : un petit houppier, à sa place
                o = (TAILLES[-1], 0.5, 0.0, 0.0); gardes += 1
            if o is not None:
                f, ancre, dx, dy = o; pousse[(i, len(L))] = np.array([dx, dy]); L.append((chemin, s * f, h0 + ancre * (1 - f) * F[chemin.rsplit("/", 1)[1]][1] * s, *w))
            elif e == 0:
                L = []; break
        feuillage[i] = L
        if not L:
            absents.add(i)
    return absents, b | {"arbres_disparus": len(absents), "troncs_gardes_a_petit_houppier": gardes}


def accorder_les_etages(S, F, C, arbres):
    """10b, après feuillage_manquant.completer : les étages et feuillages sans tronc, une seconde fois, directement sur leurs lignes."""
    I = [i for i, r in enumerate(arbres) if float(r["bord_m"]) < 14 and r["detection"] in ("étage de feuillage", "feuillage du laser") and r["maillage"] not in ("", "aucun")]
    O, b = accorder(S, F, C, [(i, "etage", *pied(arbres[i]), arbres[i]["maillage"].rsplit("/", 1)[1], float(arbres[i]["echelle"]), float(arbres[i]["lacet_deg"]), float(arbres[i]["tangage_deg"]), 1.2) for i in I]); L = []
    for i, r in enumerate(arbres):
        o = O.get(i, (1.0, 0.0, 0.0, 0.0))
        if o is None:
            continue
        if i in O:
            f, ancre, dx, dy = o; s = float(r["echelle"]); h = F[r["maillage"].rsplit("/", 1)[1]][1] * s; h0 = float(r["rehausse_m"]) + ancre * (1 - f) * h
            r = r | {"echelle": f"{s * f:.3f}", "rehausse_m": f"{h0:.2f}", "hauteur_m": f"{h0 + f * h:.2f}", "diametre_houppier_m": f"{float(r['diametre_houppier_m']) * f:.1f}", "decale_x_m": f"{float(r['decale_x_m']) + dx:.2f}", "decale_y_m": f"{float(r['decale_y_m']) + dy:.2f}"}
        L.append(r)
    return L, b


if __name__ == "__main__":
    a = sys.argv[1:] or ["bilan"]; {"lire": lire, "comparer": comparer, "voter": voter, "bilan": bilan, "garder": garder, "manquer": manquer}[a[0]](*[int(v) if v.isdigit() else v for v in a[1:]])
