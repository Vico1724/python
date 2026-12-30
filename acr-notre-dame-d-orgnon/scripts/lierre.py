"""Lierre sur les troncs du bord (29/12/2026).

Dans les trois premiers kilomètres surtout, les gros chênes du bord sont gainés de lierre : tronc sombre et feuillu sur les photos 360°, écorce nue et claire chez nous.
    python scripts/lierre.py lire [n]       # part de vert sur chaque tronc posé, lue sur ses trois photos les plus proches (n processus) -> data/reference/troncs_lierre.csv
Lu par paquet_vegetation.poser : une gaine de feuilles, au même endroit et au même penchant que le tronc, jusqu'à la hauteur lue.
"""
from __future__ import annotations

import csv
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from acr_geo import ROOT  # noqa: E402

FICHIER = ROOT / "data" / "reference" / "troncs_lierre.csv"
H = np.arange(0.3, 4.01, 0.1)          # hauteurs lues au-dessus du pied
COL = np.array([-0.30, -0.15, 0.0, 0.15, 0.30])          # part du diamètre, de part et d'autre de l'axe
SEUIL, PRES = 0.42, 0.35               # part de vert d'un tronc gainé ; distance (m) entre le tronc lu et le tronc posé


def _troncs():
    """Troncs posés près de la route et vus sur les photos : x, y, z du pied, diamètre, PK, bord, traces (Est, Nord) aux hauteurs H."""
    import plantes_du_bord as pb
    L = []
    for r in csv.DictReader(open(ROOT / "data" / "processed" / "arbres.csv", encoding="utf-8")):
        if r["tronc"] and r["bord_m"] and -0.5 < float(r["bord_m"]) < 7.5 and float(r["tronc_diam_m"] or 0) >= 0.14 and r["tronc"][:5] != "Cepee" and not r["tronc"].endswith(("Mort", "Nu")):
            L.append((float(r["x_l93"]), float(r["y_l93"]), float(r["z_sol_m"]), float(r["tronc_diam_m"]), float(r["pk_m"]), float(r["bord_m"]), r["cote"][0], pb.axes_des_troncs(r, H)[0], "Pin" in r["tronc"], float(r["rehausse_m"] or 0)))
    return L


def _lire(a):
    """Part de vert par hauteur des troncs J sur la photo i."""
    import cv2
    import chaussee_photos as cp
    import troncs_photos as tp
    cv2.setNumThreads(1); i, J = a; _, q, C, _ = cp.poses(); im = cv2.GaussianBlur(tp.photo(i)[4], (0, 0), 0.7).astype(np.float32) / 255; lin = np.where(im < 0.04045, im / 12.92, ((im + 0.055) / 1.055) ** 2.4); hh, ll = lin.shape[:2]; out = []
    for j, (x, y, z, d, T) in J:
        v = np.array([x, y]) - C[i, :2]; n = np.array([v[1], -v[0]]) / np.hypot(*v); P = np.empty((len(H), len(COL), 3)); P[..., :2] = np.array([x, y]) + T[:, None] + COL[None, :, None] * d * n; P[..., 2] = z + H[:, None]
        az, el, _ = cp.projeter(P.reshape(-1, 3), q[i], C[i]); s = cv2.remap(lin, ((az / 360 + 0.5) * ll - 0.5).astype(np.float32).reshape(len(H), -1), ((0.5 - el / 180) * hh - 0.5).astype(np.float32).reshape(len(H), -1), cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
        b, g, r = s[..., 0], s[..., 1], s[..., 2]; mx, mn = s.max(-1), s.min(-1); e = np.maximum(mx - mn, 1e-9); sat = e / np.maximum(mx, 1e-6); t = np.where(mx == r, (g - b) / e, np.where(mx == g, 2 + (b - r) / e, 4 + (r - g) / e)) * 60
        vert = np.clip((sat - 0.30) / 0.15, 0, 1) * np.clip((t - 44) / 10, 0, 1) * (t < 190) * (mx < 0.6); out.append((j, i, float(np.hypot(*v)), vert.mean(1).astype(np.float32), np.median(s, 1).astype(np.float32), float(np.std(np.log(np.maximum(s @ np.array([.07, .72, .21], np.float32), 1e-4))))))
    return out


def lire(n=2):
    import multiprocessing as mp
    from concurrent.futures import ProcessPoolExecutor
    from scipy.spatial import cKDTree
    import chaussee_photos as cp
    L = _troncs(); C = cp.poses()[2]; D, I = cKDTree(C[:, :2]).query([l[:2] for l in L], k=4, distance_upper_bound=11.0); par = {}
    for j, (d, i) in enumerate(zip(D, I)):
        for a, b in zip(d, i):
            if np.isfinite(a) and a > 1.8:
                par.setdefault(int(b), []).append((j, (*L[j][:4], L[j][7])))
    with ProcessPoolExecutor(n, mp_context=mp.get_context("spawn")) as ex:
        R = [r for o in ex.map(_lire, sorted(par.items()), chunksize=8) for r in o]
    return L, R


# --- feuilles et pose ------------------------------------------------------------------------------------------
PX, TUILE_M, FEUILLES = 1024, 0.60, 24            # image : 0,60 m de lierre par côté ; les dernières feuilles peintes, entières, servent aussi aux feuilles en relief
CONTOUR = np.array([(0, 0), (-0.26, -0.10), (-0.50, 0.14), (-0.33, 0.36), (-0.42, 0.62), (-0.16, 0.62), (0, 1.0), (0.16, 0.62), (0.42, 0.62), (0.33, 0.36), (0.50, 0.14), (0.26, -0.10)])
TEINTE = (0.070, 0.084, 0.040)                    # couleur moyenne (linéaire) : clarté et rapport des couleurs lus sur 71 troncs gainés, comparés aux écorces nues (paquet_vegetation.TEINTE_ECORCE)
PAR_M2, TAILLE_M, TRONCON_M = 270.0, (0.045, 0.072, 0.105), 100.0


def _tirage():
    """Feuilles de l'image : (x, y, angle, taille en m), de la plus profonde à la plus en vue."""
    g = np.random.default_rng(1917); n = 330; F = np.column_stack([g.uniform(0, TUILE_M, n), g.uniform(0, TUILE_M, n), g.normal(0, 0.9, n), g.uniform(0.050, 0.095, n)])
    k = np.array([(i, j) for i in range(5) for j in range(5)][:FEUILLES], float); D = np.column_stack([(k + 0.5 + g.uniform(-0.12, 0.12, k.shape)) * TUILE_M / 5, g.normal(0, 0.5, FEUILLES), g.uniform(0.066, 0.088, FEUILLES)]); return np.vstack([F, D])


def image():
    """(couleur, relief DirectX) : feuilles de lierre peintes les unes sur les autres, sans couture ; pointe vers le bas de l'image."""
    import cv2
    from PIL import Image
    g = np.random.default_rng(1918); ech = PX / TUILE_M; C = np.zeros((PX, PX, 3), np.float32) + np.array([0.010, 0.012, 0.007], np.float32); Z = np.zeros((PX, PX), np.float32); L = _tirage()
    for k, (x, y, a, s) in enumerate(L):
        ca, sa = math.cos(a), math.sin(a); R = np.array([[ca, -sa], [sa, ca]]); P = (CONTOUR - (0, 0.35)) @ R.T * s; clair = (0.45 + 0.55 * k / len(L)) * g.uniform(0.72, 1.28); jeune = g.random() < 0.10; ton = np.array([0.105, 0.125, 0.045] if jeune else [0.060, 0.078, 0.036]) * clair * np.array([g.uniform(0.85, 1.2), 1.0, g.uniform(0.85, 1.15)])
        N = [((np.array([0, -0.35]) @ R.T) * s, (np.array(v) - (0, 0.35)) @ R.T * s) for v in ((0, 0.93), (-0.38, 0.58), (0.38, 0.58), (-0.44, 0.15), (0.44, 0.15))]
        for dx in (-TUILE_M, 0, TUILE_M):
            for dy in (-TUILE_M, 0, TUILE_M):
                c = np.array([x + dx, y + dy]); 
                if (np.abs(c - TUILE_M / 2) > TUILE_M / 2 + s).any():
                    continue
                q = np.round((c + P) * ech * 16).astype(np.int32); ombre = np.zeros((PX, PX), np.float32); cv2.fillPoly(ombre, [q + 16 * 4], 1.0, cv2.LINE_AA, 4); C *= 1 - 0.45 * cv2.GaussianBlur(ombre, (0, 0), 5)[..., None]
                m = np.zeros((PX, PX), np.float32); cv2.fillPoly(m, [q], 1.0, cv2.LINE_AA, 4); w = np.zeros((PX, PX), np.float32)
                for p, r in N:
                    cv2.line(w, *(tuple(int(v) for v in np.round((c + e) * ech * 16)) for e in (p, r)), 1.0, 2, cv2.LINE_AA, 4)
                w = np.clip(cv2.GaussianBlur(w, (0, 0), 0.8), 0, 1) * m; C = C * (1 - m[..., None]) + m[..., None] * ton.astype(np.float32) * (1 + 0.55 * w[..., None]); Z = Z * (1 - m) + m * (0.4 + 0.6 * k / len(L) + 0.10 * cv2.GaussianBlur(m, (0, 0), 9) - 0.05 * w)
    C = C * (np.array(TEINTE, np.float32) / C.mean((0, 1))); s = np.where(C <= 0.0031308, 12.92 * C, 1.055 * np.maximum(C, 1e-9) ** (1 / 2.4) - 0.055); Z = np.pad(Z, 16, mode="wrap"); Z = cv2.GaussianBlur(Z, (0, 0), 1.6); gx, gy = (cv2.Sobel(Z, cv2.CV_32F, *o, ksize=3)[16:-16, 16:-16] * 3.0 for o in ((1, 0), (0, 1))); n = np.dstack([-gx, -gy, np.ones_like(gx)]); n /= np.linalg.norm(n, axis=2, keepdims=True)
    return Image.fromarray((np.clip(s, 0, 1) * 255 + 0.5).astype(np.uint8)), Image.fromarray(((n * 0.5 + 0.5) * 255 + 0.5).astype(np.uint8))


def table():
    """Troncs gainés lus sur les photos : x, y, densité (0 à 1), hauteur (m)."""
    return np.array([[float(r[k]) for k in ("x_l93", "y_l93", "densite", "hauteur_m")] for r in csv.DictReader(open(FICHIER, encoding="utf-8"))]).reshape(-1, 4) if FICHIER.exists() else np.zeros((0, 4))


def gaine(V, N, U, T, sol, dens, haut, graine):
    """Lierre d'un tronc (V, N en mètres, Y vers le haut) depuis le sol `sol` (altitude) : une peau de feuilles si le tronc est tout couvert, et des feuilles en relief."""
    g = np.random.default_rng(graine); h = V[:, 1] - sol; A, B, D = [], [], []; n0 = 0
    v = V[T]; aire = 0.5 * np.linalg.norm(np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0]), axis=1); ht = h[T].mean(1); ok = (ht > -0.15) & (ht < haut)
    if dens >= 0.88:                                             # peau : le tronc, 3 cm plus gros, au bord du haut déchiré
        lim = haut * 0.86 + g.uniform(-0.5, 0.1, len(V)); k = T[(h[T] < lim[T]).all(1)]; A.append(V + N * (0.045 + 0.022 * np.sin(9 * V[:, 1:2] + 5 * V[:, :1]))); B.append(N); D.append(U); F = [k]; n0 = len(V)
    else:
        F = []
    p = aire * ok * np.clip((haut - ht) / (0.45 * haut), 0.12, 1.0); n = int(PAR_M2 * dens * p.sum())
    if n and p.sum() > 0:
        i = g.choice(len(T), n, p=p / p.sum()); r = g.random((n, 2)); r = np.where(r.sum(1, keepdims=True) > 1, 1 - r, r); W = v[i, 0] + r[:, :1] * (v[i, 1] - v[i, 0]) + r[:, 1:] * (v[i, 2] - v[i, 0]); nn = N[T[i]].mean(1); nn = nn + g.normal(0, 0.38, (n, 3)); nn /= np.linalg.norm(nn, axis=1, keepdims=True)
        bas = np.array([0.0, -1.0, 0.0]) + g.normal(0, 0.45, (n, 3)); b = bas - (bas * nn).sum(1, keepdims=True) * nn; b /= np.maximum(np.linalg.norm(b, axis=1, keepdims=True), 1e-6); a = np.cross(b, nn); s = np.clip(TAILLE_M[1] * np.exp(g.normal(0, 0.24, n)), TAILLE_M[0], TAILLE_M[2]); W = W + nn * (0.012 + (0.13 if dens >= 0.88 else 0.055) * g.random((n, 1)) ** 1.4)
        S = np.array([(0, -0.02, 0), (-0.47, 0.12, 0.10), (-0.40, 0.62, 0.08), (0, 1.0, -0.05), (0.40, 0.62, 0.08), (0.47, 0.12, 0.10)]); q = S - (0, 0.35, 0); X = W[:, None] + s[:, None, None] * (q[None, :, :1] * a[:, None] + q[None, :, 1:2] * b[:, None] + q[None, :, 2:] * nn[:, None])
        L = _tirage()[-FEUILLES:][g.integers(0, FEUILLES, n)]; ca, sa = np.cos(L[:, 2]), np.sin(L[:, 2]); e = 0.93 * L[:, 3]; uv = np.stack([L[:, :1] + e[:, None] * (q[None, :, 0] * ca[:, None] - q[None, :, 1] * sa[:, None]), L[:, 1:2] + e[:, None] * (q[None, :, 0] * sa[:, None] + q[None, :, 1] * ca[:, None])], -1) / TUILE_M
        A.append(X.reshape(-1, 3)); cote = np.array([0, -0.35, -0.3, 0, 0.3, 0.35]); m = nn[:, None] + cote[None, :, None] * a[:, None]; B.append((m / np.linalg.norm(m, axis=2, keepdims=True)).reshape(-1, 3)); D.append(uv.reshape(-1, 2)); f = np.array([(0, 1, 2), (0, 2, 3), (0, 3, 4), (0, 4, 5)]); F.append((f[None] + n0 + 6 * np.arange(n)[:, None, None]).reshape(-1, 3))
    return np.vstack(A), np.vstack(B), np.vstack(D), np.vstack(F).astype(np.int64)


def sur_les_troncs(P, m16, rows, ue, lac, tan, pk):
    """Gaines des troncs que 10b a posés (rows : lignes d'arbres.csv ; ue : pieds en cm, enfoncés de 5 cm), avec le même placement que paquet_vegetation.poser."""
    from scipy.spatial import cKDTree
    import plantes_du_bord as pb
    L = table()
    if not len(L):
        return {}
    xy = np.array([[float(r["x_l93"]), float(r["y_l93"])] for r in rows]); d = cKDTree(L[:, :2]).query(xy)[0]; S = []
    for i in np.flatnonzero(d < PRES):
        r = rows[i]
        if not r["tronc"]:                                       # arbre entier du jeu : la gaine se tient sur un fût du projet de même grosseur, caché dedans
            if abs(float(r["rehausse_m"] or 9)) > 0.3 or float(r.get("tronc_diam_m") or 0) < 0.14:
                continue
            r = r | {"tronc": "FutChene4A", "tronc_echelle": 1.12 * float(r["tronc_diam_m"]) / (2 * pb.RAYON_FUT), "tronc_base_m": -0.6}
        if "Mort" in r["tronc"]:
            continue
        e = float(r["tronc_echelle"]); X, Y, Z = (np.asarray(a, float) for a in m16._axes_ue(float(r.get("tronc_tangage_deg") or tan[i]), float(r.get("tronc_lacet_deg") or lac[i]), float(r.get("tronc_roulis_deg") or 0))); V, N, U, T = pb.forme_de_tronc(r["tronc"]); u, n = m16.Axes.ue(V), np.asarray(N)[:, [0, 2, 1]]
        W = ue[i] + Z * 100 * float(r["tronc_base_m"]) + e * (u[:, :1] * X + u[:, 1:2] * Y + u[:, 2:] * Z); n = n[:, :1] * X + n[:, 1:2] * Y + n[:, 2:] * Z; S.append((xy[i, 0], xy[i, 1], float(pk[i]), (ue[i, 2] + 5.0) / 100, W[:, [0, 2, 1]] / 100, n[:, [0, 2, 1]], np.asarray(U) * (0.75 * e, -1.5 * e), np.asarray(T)))
    return poser(P, m16, S)


def poser(P, m16, troncs):
    """Maillages de lierre, un par tranche de 100 m. troncs : (x, y, PK, altitude du sol en m, sommets, normales, UV, triangles) des troncs posés, repère du projet (glTF, m)."""
    from scipy.spatial import cKDTree
    L = table()
    if not len(L) or not troncs:
        return {}
    d, k = cKDTree([t[:2] for t in troncs]).query(L[:, :2]); G, vus = {}, set()
    for j in np.flatnonzero(d < PRES):
        if k[j] not in vus:
            vus.add(int(k[j])); x, y, pk, z, V, N, U, T = troncs[k[j]]; G.setdefault(int(pk // TRONCON_M), []).append(gaine(V, N, U, T, z, L[j, 2], L[j, 3], int(abs(x * 100 + y * 7)) % 2 ** 31))
    D = f"{m16.UE}/Shared"; c, r = image(); P.texture("T_GC_Lierre", "commun", f"{D}/Textures", c, ["complet"]); P.texture("T_GC_Lierre_N", "commun", f"{D}/Textures", r, ["complet"], relief=True)
    if "T_GC_ORM_R140M000" not in P.vus:
        P.texture("T_GC_ORM_R140M000", "commun", f"{D}/Textures", m16.image_unie((255, 140, 0)), ["complet"])
    P.materiau("MI_GC_Lierre", f"{D}/Materials", {"couleur": "T_GC_Lierre", "orm": "T_GC_ORM_R140M000", "relief": "T_GC_Lierre_N"}, ["complet"], note="lierre des troncs, peint par scripts/lierre.py"); n = 0
    for a, M in sorted(G.items()):
        o = np.cumsum([0] + [len(m[0]) for m in M]); T = np.vstack([m[3] + o[i] for i, m in enumerate(M)]); V, N, U = (np.vstack([m[i] for m in M]) for i in range(3)); v = V[T]; neg = (np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0]) * N[T].mean(1)).sum(1) < 0; T[neg] = T[neg][:, [0, 2, 1]]; n += len(T)
        P.maillage(f"SM_{m16.NOM}Ivy_{'M' if a < 0 else ''}{abs(a):02d}", "lierre", f"{m16.UE}/Props/Trunks", V, N, U, T.astype(np.uint32), "MI_GC_Lierre", ["complet"], pk=(a * TRONCON_M, (a + 1) * TRONCON_M))
    print(f"  lierre : {len(vus)} troncs gainés sur {len(L)} lus, {len(G)} maillages, {n} triangles"); return {"troncs": len(vus), "triangles": n}


def main():
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 2; L, R = lire(n); np.savez_compressed("/home/user/donnees/journaux/lierre_brut.npz", j=[r[0] for r in R], i=[r[1] for r in R], d=[r[2] for r in R], vert=np.array([r[3] for r in R]), coul=np.array([r[4] for r in R]), relief=[r[5] for r in R], T=np.array([[*l[:6], l[8], l[9], l[6] == "g"] for l in L], float))
    print(len(L), "troncs,", len(R), "lectures")


if __name__ == "__main__":
    main()
