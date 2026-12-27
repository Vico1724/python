"""Orientation fine de chaque photo 360°, calée sur la chaussée elle-même (27/12/2026).

Le cap publié est bon à un ou deux degrés ; le tangage et le roulis ne sont pas publiés, et l'image suit l'inclinaison du
véhicule (le capot est toujours au même endroit de l'image) : ils valent donc, à peu près, la pente et le dévers de la
chaussée sous les roues, lus sur le LiDAR. On affine ainsi :
1. « bandes » : chaque photo est redressée à plat sur le relief LiDAR, de 4,6 à 13 m devant et derrière le véhicule ;
2. « ajuster » : les mêmes taches, fissures et feuilles vues par deux photos voisines doivent tomber au même endroit du
   sol. Les décalages mesurés par corrélation donnent, par moindres carrés robustes, trois angles et une petite
   correction de position par photo (la position GPS reste la référence : 3 cm en plan, 4 cm en hauteur).

    python scripts/outils/orientation_photos360.py bandes      # 2 à 3 min, en cache hors dépôt
    python scripts/outils/orientation_photos360.py ajuster     # 1 min

Sortie : data/reference/orientation_photos360.csv (id, cap, tangage, roulis, x, y, z), lu par chaussee_photos.py et par
les outils de comparaison photo / rendu.
"""
from __future__ import annotations

import os
for _v in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ.setdefault(_v, "1")
import csv
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import photos360 as p  # noqa: E402
from acr_geo import RAW, REF  # noqa: E402

CACHE = p.PHOTOS / "sol"
SORTIE = REF / "orientation_photos360.csv"
H0 = 1.98                                          # caméra au-dessus de la chaussée ; première mesure du 27/12/2026 (et non 2,5 m)
TANGAGE0, CAP0 = np.radians(1.1), 0.90              # caméra penchée sur le toit ; écart moyen au cap publié (°)
W, H = 12288, 6144
RES, PRES, LOIN, DEMI = 0.03, 4.6, 13.0, 4.2      # bandes au sol : pas, distances mini et maxi, demi-largeur (m)
PONTS = ((118, 143), (1908, 1929), (3148, 3176))


def matrices(q):
    """n x 3 angles (rad : cap, tangage, roulis) -> n matrices monde -> caméra ; X droite de l'image, Y centre (vers la
    descente), Z haut. Tangage > 0 : nez en l'air ; roulis > 0 : côté droit de l'image en bas."""
    a, b, c = q[:, 0], q[:, 1], q[:, 2]
    o, z = np.ones_like(a), np.zeros_like(a)
    M = lambda *l: np.stack([np.stack(x, -1) for x in l], -2)
    Rz = M((np.cos(a), -np.sin(a), z), (np.sin(a), np.cos(a), z), (z, z, o))
    Rx = M((o, z, z), (z, np.cos(b), np.sin(b)), (z, -np.sin(b), np.cos(b)))
    Ry = M((np.cos(c), z, -np.sin(c)), (z, o, z), (np.sin(c), z, np.cos(c)))
    return Ry @ Rx @ Rz


def relief():
    import rasterio
    from scipy.ndimage import map_coordinates
    with rasterio.open(RAW / "mnt_lidarhd_50cm.tif") as s:
        a, inv = s.read(1), ~s.transform

    def z(x, y):
        c, l = inv * (np.atleast_1d(x), np.atleast_1d(y))
        return map_coordinates(a, [l - 0.5, c - 0.5], order=1)
    return z


def depart():
    """Positions GPS et orientation de départ (pente et dévers LiDAR sous le véhicule)."""
    from scipy.ndimage import median_filter
    L = p.liste(); Z = relief(); n = len(L)
    x = np.array([r["x_l93"] for r in L]); y = np.array([r["y_l93"] for r in L]); zg = np.array([r["z_gps"] for r in L])
    g = median_filter(zg - Z(x, y), 41, mode="nearest")                       # géoïde + hauteur de caméra
    C = np.column_stack([x, y, zg - g + H0])
    q = np.zeros((n, 3)); cap = np.radians([r["cap_l93_deg"] + CAP0 for r in L]); q[:, 0] = cap
    s, d = np.meshgrid(np.linspace(-1.5, 1.5, 7), np.linspace(-0.8, 0.8, 5)); s, d = s.ravel(), d.ravel()
    X = x[:, None] + s * np.sin(cap)[:, None] + d * np.cos(cap)[:, None]
    Y = y[:, None] + s * np.cos(cap)[:, None] - d * np.sin(cap)[:, None]
    P = np.linalg.lstsq(np.column_stack([s, d, np.ones(len(s))]), Z(X.ravel(), Y.ravel()).reshape(n, -1).T, rcond=None)[0]
    sur = np.array([any(a <= r["pk_m"] <= b for a, b in PONTS) for r in L])    # sur un pont, le MNT décrit le vallon
    for k, v in ((1, np.arctan(P[0])), (2, -np.arctan(P[1]))):
        q[:, k] = median_filter(np.interp(np.arange(n), np.flatnonzero(~sur), v[~sur]), 3)
    q[:, 1] += TANGAGE0
    return L, C, q


# --- bandes au sol --------------------------------------------------------------------------------------------------
def _repere(L, C):
    """PK et écart de chaque caméra sur l'axe de relevé."""
    import lidar_brut as lb
    return lb.repere_route(C[:, :2])


_E = {}


def _init():
    import chaussee_photos as cp
    cv2.setNumThreads(1)
    _E["L"], _E["C"], _E["q"] = depart(); _E["s"], _E["t"] = _repere(_E["L"], _E["C"]); _E["cp"] = cp


def grille_sol(s0, sens):
    """Indices entiers (dans une grille commune à toutes les photos) de la bande devant (+1 : vers la montée) ou derrière."""
    a, b = (s0 + PRES, s0 + LOIN) if sens > 0 else (s0 - LOIN, s0 - PRES)
    return np.arange(int(np.ceil(a / RES)), int(np.floor(b / RES)))


def _bandes(i):
    f = CACHE / f"{i:04d}.npz"
    if f.exists():
        return
    cp = _E["cp"]; r = _E["L"][i]; R = matrices(_E["q"][i][None])[0]; c = _E["C"][i]
    im = cv2.cvtColor(cv2.imread(str(p.chemin(r)))[3300:5200], cv2.COLOR_BGR2GRAY)
    d = {}
    tt = np.arange(-round(DEMI / RES), round(DEMI / RES))
    for sens in (1, -1):
        ss = grille_sol(_E["s"][i], sens)
        S, T = np.meshgrid(ss * RES, tt * RES); X, Y = cp.sur_axe(S, T); Z = cp.altitude(S, T, X, Y)
        v = (np.column_stack([X.ravel(), Y.ravel(), Z.ravel()]) - c) @ R.T
        lon, lat = np.arctan2(v[:, 0], v[:, 1]), np.arctan2(v[:, 2], np.hypot(v[:, 0], v[:, 1]))
        u = ((lon / (2 * np.pi) + 0.5) * W - 0.5).reshape(S.shape).astype(np.float32)
        w = ((0.5 - lat / np.pi) * H - 0.5 - 3300).reshape(S.shape).astype(np.float32)
        # moyenne de quatre sous-points : l'image est plus fine que 3 cm près du véhicule
        g = sum(cv2.remap(im, u + a, w + b, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP).astype(np.float32) for a in (-1.5, 1.5) for b in (-1, 1)) / 4
        bord = np.interp(np.degrees(lon), cp.VOITURE[:, 0], cp.VOITURE[:, 1]) + cp.MARGE_VOITURE
        g[(np.degrees(lat) < bord).reshape(S.shape)] = 0
        d["m" if sens > 0 else "d"] = np.clip(g, 0, 255).astype(np.uint8); d["s" + ("m" if sens > 0 else "d")] = ss[0]
    np.savez(f, **d)


def bandes():
    CACHE.mkdir(parents=True, exist_ok=True); t0 = time.time(); n = len(p.liste())
    with ProcessPoolExecutor(4, initializer=_init) as ex:
        for k, _ in enumerate(ex.map(_bandes, range(n), chunksize=10), 1):
            if k % 300 == 0:
                print(f"{k}/{n} photos, {time.time() - t0:.0f} s", flush=True)
    print(f"FIN : {n} photos en {time.time() - t0:.0f} s")


# --- décalages entre photos voisines -----------------------------------------------------------------------------------
def _prepare(g):
    m = (g > 0).astype(np.float32); v = np.log(g.astype(np.float32) + 8)
    v = cv2.GaussianBlur(v * m, (0, 0), 1.2) / np.maximum(cv2.GaussianBlur(m, (0, 0), 1.2), 0.05)
    b = cv2.GaussianBlur(v * m, (0, 0), 12) / np.maximum(cv2.GaussianBlur(m, (0, 0), 12), 0.05)
    v = (v - b) * m
    return v, m


def _paire(a):
    """Décalages (ds, dt) de petites fenêtres entre les bandes de deux photos : [(i, j, sensi, sensj, s, t, ds, dt, qualité)]."""
    i, j, si, sj = a
    cv2.setNumThreads(1)
    A, B = np.load(CACHE / f"{i:04d}.npz"), np.load(CACHE / f"{j:04d}.npz")
    ga, gb, a0, b0 = A[si], B[sj], int(A["s" + si]), int(B["s" + sj])
    d, f = max(a0, b0), min(a0 + ga.shape[1], b0 + gb.shape[1])
    if f - d < 60:
        return []
    va, ma = _prepare(ga); vb, mb = _prepare(gb)
    va, ma, vb, mb = va[:, d - a0:f - a0], ma[:, d - a0:f - a0], vb[:, d - b0:f - b0], mb[:, d - b0:f - b0]
    w, r = 16, 14                                                             # fenêtre ±0,48 m, recherche ±0,42 m
    out = []
    n, m = va.shape
    for y in range(w + r, n - w - r, 13):
        for x in range(w, m - w, 13):
            x0, x1 = max(0, x - w - r), min(m, x + w + r + 1)
            if x1 - x0 < 2 * w + 8:
                continue
            if ma[y - w:y + w + 1, x - w:x + w + 1].mean() < 0.97 or mb[y - w - r:y + w + r + 1, x0:x1].mean() < 0.97:
                continue
            mod = va[y - w:y + w + 1, x - w:x + w + 1]
            if mod.std() < 0.02:
                continue
            c = cv2.matchTemplate(vb[y - w - r:y + w + r + 1, x0:x1], mod, cv2.TM_CCOEFF_NORMED)
            _, mx, _, (px, py) = cv2.minMaxLoc(c)
            if mx < 0.35 or not (0 < px < c.shape[1] - 1 and 0 < py < c.shape[0] - 1):
                continue
            e = c.copy(); e[max(0, py - 4):py + 5, max(0, px - 4):px + 5] = -1
            nette = mx - e.max()
            if nette < 0.06:
                continue
            sx = 0.5 * (c[py, px - 1] - c[py, px + 1]) / (c[py, px - 1] - 2 * mx + c[py, px + 1] - 1e-9)
            sy = 0.5 * (c[py - 1, px] - c[py + 1, px]) / (c[py - 1, px] - 2 * mx + c[py + 1, px] - 1e-9)
            out.append((i, j, 1 if si == "m" else -1, 1 if sj == "m" else -1, (d + x) * RES, (y - n / 2) * RES,
                        (px + x0 + w + sx - x) * RES, (py - r + sy) * RES, min(mx, nette * 3)))
    return out


def jacobien(P, q, C, nr):
    """Dérivées de la position au sol (le long, en travers de la route) d'un point P par rapport à cap, tangage, roulis,
    x, y, z de la photo. Sol localement plan : on projette le déplacement du rayon sur le plan horizontal du point."""
    n = len(P); D = np.zeros((n, 2, 6)); tg = np.column_stack([-nr[:, 1], nr[:, 0]])      # tangente (vers les PK croissants)
    v = P - C; R = matrices(q); cam = np.einsum("nij,nj->ni", R, v); h = 1e-5
    for k in range(3):
        q2 = q.copy(); q2[:, k] += h
        w = np.einsum("nji,nj->ni", matrices(q2), cam)                        # même pixel, orientation un peu différente
        X = C + w * (v[:, 2] / w[:, 2])[:, None]
        e = (X - P)[:, :2] / h
        D[:, 0, k], D[:, 1, k] = (e * tg).sum(1), (e * nr).sum(1)
    for k, e in enumerate(np.eye(3)):
        dX = np.tile(e[:2], (n, 1)) if k < 2 else -v[:, :2] / v[:, 2:3]          # monter la caméra éloigne le point visé
        D[:, 0, 3 + k], D[:, 1, 3 + k] = (dX * tg).sum(1), (dX * nr).sum(1)
    return D


def ajuster():
    from scipy.sparse import coo_matrix, diags
    from scipy.sparse.linalg import spsolve
    import chaussee_photos as cp
    t0 = time.time(); L, C0, q0 = depart(); n = len(L)
    P = [(i, i + 1, "m", "m") for i in range(n - 1)] + [(i, i + 1, "d", "d") for i in range(n - 1)] + \
        [(i, i + k, "m", "d") for k in (2, 3, 4) for i in range(n - k)]
    with ProcessPoolExecutor(4) as ex:
        M = np.array([m for l in ex.map(_paire, P, chunksize=40) for m in l])
    I, J = M[:, 0].astype(int), M[:, 1].astype(int)
    print(f"{len(M)} fenêtres communes, {len(set(zip(I, J)))} couples de photos, {time.time() - t0:.0f} s", flush=True)
    s, t = M[:, 4], M[:, 5]; x, y = cp.sur_axe(s, t); z = cp.altitude(s, t, x, y)
    pk, _, _, _, nr = cp.axe(); N = np.column_stack([np.interp(s, pk, nr[:, k]) for k in (0, 1)]); N /= np.linalg.norm(N, axis=1)[:, None]
    X = np.column_stack([x, y, z]); d = M[:, 6:8]
    Ji, Jj = jacobien(X, q0[I], C0[I], N), jacobien(X, q0[J], C0[J], N)
    # au même pixel de la bande j se trouve le détail décalé de d : (P + d) vu par j = P vu par i. Correction : on cherche
    # les petites variations qui ramènent les deux projections au même point : Ji.dqi - Jj.dqj = d
    A = np.concatenate([Ji, -Jj], axis=2)                                     # n x 2 x 12
    # 1. d'abord les décalages communs à toutes les photos (caméra pas tout à fait droite sur le toit)
    com = (Ji - Jj)[:, :, [0, 1, 2, 5]].reshape(-1, 4); b = d.ravel(); w = np.ones(len(b)); g = np.zeros(4)
    for k in range(40):
        g = np.linalg.lstsq(com * w[:, None], b * w, rcond=None)[0]; e = b - com @ g
        w = np.sqrt(1 / (1 + (e / (0.2 if k < 10 else 0.08)) ** 2))
    print(f"commun : cap {np.degrees(g[0]) + CAP0:+.2f}° par rapport au cap publié, tangage {np.degrees(g[1] + TANGAGE0):+.2f}°, roulis {np.degrees(g[2]):+.2f}°, "
          f"hauteur de caméra {H0 + g[3]:.3f} m ; écart entre deux vues : {np.median(np.hypot(*d.T)) * 100:.1f} -> "
          f"{np.median(np.hypot(*e.reshape(-1, 2).T)) * 100:.1f} cm", flush=True)
    g6 = np.array([g[0], g[1], g[2], 0, 0, g[3]])
    # 2. puis chaque photo
    X6 = np.tile(g6, (n, 1)); a_priori = 1 / np.array([np.radians(1.2), np.radians(0.7), np.radians(0.7), 0.03, 0.03, 0.04]) ** 2
    lig = np.repeat(np.arange(2 * len(M)), 12)
    col = np.repeat(np.concatenate([I[:, None] * 6 + np.arange(6), J[:, None] * 6 + np.arange(6)], 1)[:, None], 2, 1).ravel()
    G = coo_matrix((A.ravel(), (lig, col)), shape=(2 * len(M), 6 * n)).tocsr()
    for k in range(30):
        e = (b - G @ X6.ravel()).reshape(-1, 2); r = np.hypot(*e.T); sc = 0.25 if k < 5 else 0.12 if k < 12 else 0.06
        w = np.repeat(1 / (1 + (r / sc) ** 2) ** 2, 2) / 0.03 ** 2 * 0.15       # 0,15 : fenêtres voisines en partie redondantes
        Nn = G.T @ diags(w) @ G + diags(np.tile(a_priori, n)) + 1e-6 * diags(np.ones(6 * n))
        new = spsolve(Nn.tocsc(), G.T @ (w * b) + np.tile(a_priori, n) * np.tile(g6, n)).reshape(n, 6)
        ch = np.abs(new - X6)[:, :3].max(); X6 = new
        if k > 14 and ch < 1e-5:
            break
    e = (b - G @ X6.ravel()).reshape(-1, 2); r = np.hypot(*e.T); bon = r < 0.15
    dq = np.degrees(X6[:, :3] - g6[:3])
    print(f"par photo : écart entre deux vues {np.median(r[bon]) * 100:.1f} cm (médiane), {np.percentile(r[bon], 90) * 100:.1f} cm (9e décile), "
          f"{bon.mean() * 100:.0f} % de fenêtres retenues ; dispersion cap {dq[:, 0].std():.2f}°, tangage {dq[:, 1].std():.2f}°, roulis {dq[:, 2].std():.2f}° ; "
          f"position {np.median(np.hypot(*X6[:, 3:5].T)) * 100:.1f} cm ; {time.time() - t0:.0f} s", flush=True)
    nb = np.bincount(np.concatenate([I[bon], J[bon]]), minlength=n)
    q, C = q0 + X6[:, :3], C0 + X6[:, 3:]
    print("photos peu reliées (< 12 fenêtres) :", int((nb < 12).sum()), [round(L[k]["pk_m"]) for k in np.flatnonzero(nb < 12)][:40])
    with open(SORTIE, "w", newline="", encoding="utf-8") as h:
        w = csv.writer(h); w.writerow(["id", "pk_m", "cap_l93_deg", "tangage_deg", "roulis_deg", "x_l93", "y_l93", "z_ngf", "fenetres"])
        for r_, a, c, k in zip(L, np.degrees(q), C, nb):
            w.writerow([r_["id"], r_["pk_m"], round(a[0] % 360, 3), round(a[1], 3), round(a[2], 3), *np.round(c, 3), k])
    np.savez(CACHE.parent / "decalages.npz", M=M, e=e)


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    bandes() if sys.argv[1:] == ["bandes"] else ajuster()
