"""Inclinaison des troncs du bord, mesurée sur les photos 360° (29/12/2026).

Pourquoi : l'inclinaison venait du décalage entre le pied et le milieu du houppier vus par le laser. Or un arbre du bord étend ses branches vers la
route sans que son tronc penche : 43 % de nos troncs penchaient de plus de 10 degrés, et un sur cinq de plus de 20.
Ici, pour chaque tronc vu, deux à cinq photos sont déroulées à sa distance, de 0,3 à 5 m de haut ; dans chacune, on note partout ce qui ressemble à un
tronc de sa largeur (deux bords nets, de même sens). On garde la pente, dans les deux directions du sol, qui suit le mieux ces traces dans toutes les
photos à la fois.

  python scripts/inclinaison_troncs.py [processus]        # écrit data/reference/troncs_inclinaison.csv (pente vers l'est et vers le nord, en m par m)
  python scripts/inclinaison_troncs.py planche <sortie.jpg> [n] [graine]     # contrôle à l'œil : l'axe trouvé, dessiné sur les photos

10b_vegetation_reelle.py lit le fichier : le tronc suit la pente mesurée et le houppier se recentre au-dessus.
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT / "scripts")); sys.path.insert(0, str(ROOT / "scripts" / "outils"))
REF = ROOT / "data" / "reference"; SORTIE = REF / "troncs_inclinaison.csv"
PIX, DEMI, HM = 0.025, 2.3, 0.04                                               # m : pas en largeur, demi-largeur déroulée, pas en hauteur
TR = 5; HAUTEURS = np.arange(0.3, 5.1, HM * TR) + HM * (TR - 1) / 2             # milieu des tranches de 20 cm
GRILLE = np.arange(-0.42, 0.421, 0.03); LOIN, PRES = 11.0, 1.8


def traces(i, p, z0, w):
    """(r, azimut, carte) : pour chaque tranche de hauteur et chaque écart en largeur, combien cela ressemble à un tronc de largeur w."""
    import cv2
    import chaussee_photos as cp
    import troncs_photos as tp
    _, q, C, _ = cp.poses(); c = C[i]; v = p - c[:2]; r = float(np.hypot(*v)); a = float(np.arctan2(v[0], v[1])); u = np.arange(-DEMI, DEMI + 1e-6, PIX); h = np.arange(0.3, 5.1, HM); n = len(HAUTEURS)
    P = np.empty((len(h), len(u), 3)); P[..., 0] = c[0] + r * np.sin(a + u / r); P[..., 1] = c[1] + r * np.cos(a + u / r); P[..., 2] = z0 + h[:, None]
    az, el, _ = cp.projeter(P.reshape(-1, 3), q[i], c); im = tp.photo(i)[4 if r > 4.0 else 8]; H, L = im.shape[:2]
    b = cv2.remap(im, ((az / 360 + 0.5) * L - 0.5).astype(np.float32).reshape(P.shape[:2]), ((0.5 - el / 180) * H - 0.5).astype(np.float32).reshape(P.shape[:2]), cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
    b = np.log(b.astype(np.float32) + 8.0)[: n * TR].reshape(n, TR, len(u), 3).mean(1); S = np.concatenate([np.zeros((n, 1, 3), np.float32), np.cumsum(b, 1)], 1); M = np.zeros((n, len(u)), np.float32)
    for k, f in enumerate((1.0, 0.8, 1.25)):
        m = max(int(round(f * w / PIX)), 3); e = max(m // 2, 3); s = np.arange(e, len(u) - m - e + 1); de = (S[:, s + m] - S[:, s]) / m; g = (S[:, s] - S[:, s - e]) / e - de; d = (S[:, s + m + e] - S[:, s + m]) / e - de
        v = np.minimum(np.minimum(np.abs(g).max(-1), np.abs(d).max(-1)), 0.6) * np.where((g * d).sum(-1) > 0, 1.0, 0.45) * (1.0 if k == 0 else 0.92); M[:, s + m // 2] = np.maximum(M[:, s + m // 2], v)
    return r, a, c, cv2.dilate(M, np.ones((1, 3), np.uint8))


def note(T, p, z0, G):
    """Note moyenne de chaque pente G (k, 2) : l'axe, posé en trois dimensions, retombe-t-il sur les traces de chaque photo ?"""
    from scipy.ndimage import map_coordinates
    h = HAUTEURS; poids = np.where(h < 3.0, 1.0, 1.0 - 0.25 * (h - 3.0)); poids = poids / poids.sum(); N = []
    for r, a, c, M in T:
        x = p[0] + G[:, :1] * (h - 1.3) - c[0]; y = p[1] + G[:, 1:] * (h - 1.3) - c[1]; d = np.hypot(x, y); da = (np.arctan2(x, y) - a + np.pi) % (2 * np.pi) - np.pi; zc = c[2] - z0; ha = zc + (h - zc) * r / np.maximum(d, 0.3)
        N.append((map_coordinates(M, [((ha - HAUTEURS[0]) / (HM * TR)).ravel(), ((da * r + DEMI) / PIX).ravel()], order=1, mode="constant", cval=0.0).reshape(d.shape) * poids).sum(1))
    return np.array(N)


def mesurer(p, w, nb=5):
    """(pente est, pente nord, note, gain sur la verticale, nombre de photos, désaccord) du tronc de pied p et de largeur w."""
    import chaussee_photos as cp
    C = cp.poses()[2]; z0 = float(np.ravel(cp._mnt()(np.array([p[0]]), np.array([p[1]])))[0]); d = np.hypot(*(C[:, :2] - p).T); I = [int(i) for i in np.argsort(d)[:nb + 2] if PRES < d[i] < LOIN][:nb]
    if len(I) < 2 or not np.isfinite(z0):
        return None
    T = [traces(i, p, z0, w) for i in I]; g = np.array([(x, y) for x in GRILLE for y in GRILLE]); N = note(T, p, z0, g); t = N.mean(0) - 0.05 * np.hypot(*g.T); k = int(t.argmax())
    f = g[k] + np.array([(x, y) for x in np.arange(-0.03, 0.031, 0.01) for y in np.arange(-0.03, 0.031, 0.01)]); Nf = note(T, p, z0, f); q = int((Nf.mean(0) - 0.05 * np.hypot(*f.T)).argmax()); G = f[q]
    # désaccord : ce que chaque photo préférerait seule, dans sa direction de travers
    des = []
    for (r, a, c, M), n in zip(T, N):
        tau = np.array([np.cos(a), -np.sin(a)]); s = g @ tau; best = s[int((n - 0.05 * np.hypot(*g.T)).argmax())]; des.append(abs(best - G @ tau))
    return float(G[0]), float(G[1]), float(Nf[:, q].mean()), float(Nf[:, q].mean() - note(T, p, z0, np.zeros((1, 2))).mean()), len(I), float(np.median(des))


def pieds():
    """Troncs du bord, chacun une fois : (n, 4) x, y, largeur, distance au bord."""
    from scipy.spatial import cKDTree
    import plantes_du_bord as pb
    import troncs_photos as tp
    P = tp.troncs(); A = np.column_stack([P[:, :2], np.where(np.isfinite(P[:, 2]), P[:, 2], 0.25), P[:, 4]]); f = lambda v: float(v) if v else np.nan  # noqa: E731
    R = np.array([(f(r["x_l93"]), f(r["y_l93"]), f(r["largeur_m"])) for r in csv.DictReader(open(REF / "troncs_releves.csv", encoding="utf-8"))]); R = R[np.isfinite(R).all(1)]; R = R[cKDTree(A[:, :2]).query(R[:, :2])[0] > 0.45]
    return np.vstack([A, np.column_stack([R, pb.au_bord(R[:, :2], pb.bords())[2]])])


def _lot(X):
    import cv2
    cv2.setNumThreads(1); return [mesurer(np.array(x[:2]), float(np.clip(x[2], 0.08, 0.7))) for x in X]


def tous(fils=2):
    import multiprocessing as mp
    import time
    from concurrent.futures import ProcessPoolExecutor
    import pk_releve
    P = pieds(); pk, t = pk_releve.reperer(P[:, :2]); P = P[np.argsort(pk)]; pk = np.sort(pk); lots = [P[k:k + 40] for k in range(0, len(P), 40)]; t0 = time.time(); print(len(P), "troncs", flush=True); L = []
    with ProcessPoolExecutor(fils, mp_context=mp.get_context("spawn")) as ex:
        for n, (X, R) in enumerate(zip(lots, ex.map(_lot, lots))):
            L += [(x, r) for x, r in zip(X, R) if r]
            if n % 10 == 9:
                print(n + 1, "/", len(lots), "lots,", round(time.time() - t0), "s", flush=True)
    with open(SORTIE, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n"); w.writerow(["x_l93", "y_l93", "largeur_m", "bord_m", "pente_est", "pente_nord", "note", "gain", "photos", "desaccord"])
        w.writerows([[f"{x[0]:.2f}", f"{x[1]:.2f}", f"{x[2]:.2f}", f"{x[3]:.2f}", f"{r[0]:.3f}", f"{r[1]:.3f}", f"{r[2]:.3f}", f"{r[3]:.3f}", r[4], f"{r[5]:.3f}"] for x, r in L])
    a = np.degrees(np.arctan([np.hypot(r[0], r[1]) for _, r in L])); print("inclinaison mesurée (degrés), quantiles 10 25 50 75 90 :", np.percentile(a, (10, 25, 50, 75, 90)).round(1), ";", len(L), "troncs,", round(time.time() - t0), "s")


def lire(xy, note_min=0.24, desaccord=0.05, ecart=0.35):
    """Pente mesurée (est, nord, en m par m) du tronc le plus proche de chaque point ; NaN s'il n'y en a pas à moins de `ecart` m ou si les photos se contredisent."""
    from scipy.spatial import cKDTree
    out = np.full((len(xy), 2), np.nan); f = SORTIE.with_name("troncs_profondeur.csv")
    if f.exists():                                                                    # mesurée avec le tronc lui-même sur deux photos au moins (troncs_profondeur.py)
        L = [r for r in csv.DictReader(open(f, encoding="utf-8")) if r["garde"] == "1" and r["pente_est"] and int(r["photos"]) > 1]; d, k = cKDTree(np.array([(float(r["x_l93"]), float(r["y_l93"])) for r in L])).query(xy, distance_upper_bound=ecart); j = np.isfinite(d); out[j] = np.array([(float(r["pente_est"]), float(r["pente_nord"])) for r in L])[k[j]]
    if not SORTIE.exists():
        return out
    L = list(csv.DictReader(open(SORTIE, encoding="utf-8"))); N = lambda k: np.array([float(r[k]) for r in L])  # noqa: E731
    ok = (N("note") >= note_min) & (N("desaccord") <= desaccord); T = cKDTree(np.column_stack([N("x_l93"), N("y_l93")])[ok]); G = np.column_stack([N("pente_est"), N("pente_nord")])[ok]; d, k = T.query(xy, distance_upper_bound=ecart); j = np.isfinite(d) & np.isnan(out[:, 0]); out[j] = G[k[j]]; return out


def planche(sortie, n=12, graine=3):
    import cv2
    import chaussee_photos as cp
    import vues_photos as vp
    L = [r for r in csv.DictReader(open(SORTIE, encoding="utf-8")) if float(r["bord_m"]) < 7]; rng = np.random.default_rng(graine); C = cp.poses()[2]; T = []
    for r in [L[k] for k in rng.choice(len(L), n, replace=False)]:
        p = np.array([float(r["x_l93"]), float(r["y_l93"])]); g = np.array([float(r["pente_est"]), float(r["pente_nord"])]); z0 = float(np.ravel(cp._mnt()(p[:1], p[1:]))[0]); d = np.hypot(*(C[:, :2] - p).T); i = [int(k) for k in np.argsort(d) if d[k] > PRES][0]; v = p - C[i, :2]
        c = vp.camera(i, regard=np.degrees(np.arctan2(*v)), fov=80, largeur=420, hauteur=560, elevation=12); im = vp.image(c, i).copy(); h = np.linspace(0.2, 5.5, 40)
        for G, col in ((np.zeros(2), (255, 160, 0)), (g, (0, 0, 255))):
            U, V, D = vp.pixels(c, np.column_stack([p + G * (h - 1.3)[:, None], z0 + h])); cv2.polylines(im, [np.round(np.column_stack([U, V])[D > 0.2]).astype(np.int32).reshape(-1, 1, 2)], False, col, 2, cv2.LINE_AA)
        cv2.putText(im, f"{np.degrees(np.arctan(np.hypot(*g))):.0f} deg n{float(r['note']):.2f} g{float(r['gain']):.2f} d{float(r['desaccord']):.2f}", (6, 20), 0, 0.55, (0, 255, 255), 2); T.append(im)
    cv2.imwrite(sortie, np.vstack([np.hstack(T[k:k + 6]) for k in range(0, len(T) // 6 * 6, 6)]), [1, 84])


if __name__ == "__main__":
    if sys.argv[1:2] == ["planche"]:
        planche(sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 12, int(sys.argv[4]) if len(sys.argv) > 4 else 3)
    else:
        tous(int(sys.argv[1]) if len(sys.argv) > 1 else 2)
