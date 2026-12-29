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
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT / "scripts")); sys.path.insert(0, str(ROOT / "scripts" / "outils"))
REF = ROOT / "data" / "reference"; SORTIE = REF / "troncs_inclinaison.csv"
PIX, DEMI, HM = 0.025, 2.9, 0.04                                               # m : pas en largeur, demi-largeur déroulée, pas en hauteur
TR = 5; HAUTEURS = np.arange(0.3, 5.1, HM * TR) + HM * (TR - 1) / 2             # milieu des tranches de 20 cm
GRILLE = np.arange(-0.42, 0.421, 0.03); LOIN, PRES, PIVOT = 11.0, 1.8, 0.0                                           # PIVOT : hauteur où le tronc est à la place écrite (le pied, dans l'inventaire par profondeur)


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
        x = p[0] + G[:, :1] * (h - PIVOT) - c[0]; y = p[1] + G[:, 1:] * (h - PIVOT) - c[1]; d = np.hypot(x, y); da = (np.arctan2(x, y) - a + np.pi) % (2 * np.pi) - np.pi; zc = c[2] - z0; ha = zc + (h - zc) * r / np.maximum(d, 0.3)
        N.append((map_coordinates(M, [((ha - HAUTEURS[0]) / (HM * TR)).ravel(), ((da * r + DEMI) / PIX).ravel()], order=1, mode="constant", cval=0.0).reshape(d.shape) * poids).sum(1))
    return np.array(N)


def mesurer(p, w, nb=6, connu=None):
    """(pente est, pente nord, note, gain sur la verticale, nombre de photos, désaccord) du tronc de pied p et de largeur w. `connu` = (pente le long de la route,
    confiance, direction de la route (Est, Nord)) : la vue de côté donne bien ce penchant-là ; les photos d'avant et d'après donnent l'autre, vers la route ou le talus."""
    import chaussee_photos as cp
    C = cp.poses()[2]; z0 = float(np.ravel(cp._mnt()(np.array([p[0]]), np.array([p[1]])))[0]); d = np.hypot(*(C[:, :2] - p).T); I = [int(i) for i in np.argsort(d)[:nb + 2] if PRES < d[i] < LOIN][:nb]
    if len(I) < 2 or not np.isfinite(z0):
        return None
    T = [traces(i, p, z0, w) for i in I]; l0, s0, u = connu if connu is not None else (0.0, 9.0, np.array([1.0, 0.0])); v = np.array([u[1], -u[0]]); X = np.arange(-0.66, 0.661, 0.03); L = GRILLE if s0 > 1 else np.arange(l0 - 0.15, l0 + 0.151, 0.03); g = np.array([x * v + y * u for x in X for y in L]); cout = lambda G: 0.05 * np.hypot(*G.T) + 0.012 * ((G @ u - l0) / s0) ** 2; N = note(T, p, z0, g); t = N.mean(0) - cout(g); k = int(t.argmax())  # noqa: E731
    f = g[k] + np.array([(x, y) for x in np.arange(-0.03, 0.031, 0.01) for y in np.arange(-0.03, 0.031, 0.01)]); Nf = note(T, p, z0, f); q = int((Nf.mean(0) - cout(f)).argmax()); G = f[q]
    # désaccord : ce que chaque photo préférerait seule, dans sa direction de travers
    des = []
    for (r, a, c, M), n in zip(T, N):
        tau = np.array([np.cos(a), -np.sin(a)]); s = g @ tau; best = s[int((n - 0.05 * np.hypot(*g.T)).argmax())]; des.append(abs(best - G @ tau))
    return float(G[0]), float(G[1]), float(Nf[:, q].mean()), float(Nf[:, q].mean() - note(T, p, z0, np.zeros((1, 2))).mean()), len(I), float(np.median(des))


def ajuster(p, w, i0, seul, pente, nb=6, detail=False, sl=0.04):
    """Tronc vu sur la photo i0 (pied p, largeur w, `pente` mesurée (Est, Nord)) : une photo donne bien le penchant en travers de son regard, mal celui qui va vers elle, et la
    distance à quelques décimètres près. Les photos d'avant et d'après précisent les deux. Renvoie (x, y, pente est, pente nord, note, gain, photos, désaccord,
    photos qui gagnent nettement à la correction, photos qui y perdent) ou None."""
    import chaussee_photos as cp
    C = cp.poses()[2]; mnt = cp._mnt(); z0 = float(np.ravel(mnt(p[:1], p[1:2]))[0]); d = np.hypot(*(C[:, :2] - p).T); I = [int(i) for i in np.argsort(d)[:nb + 3] if PRES < d[i] < LOIN][:nb]
    if len(I) < 2 or not np.isfinite(z0):
        return None
    ray = p - C[i0, :2]; d0 = float(np.hypot(*ray)); ray = ray / d0; lat = np.array([ray[1], -ray[0]]); a0, l0 = float(pente @ ray), float(pente @ lat); zc = float(C[i0, 2] - z0); T = [(*traces(i, p, z0, w), z0) for i in I]
    # une photo ne dit rien d'un tronc aligné avec elle et la photo i0 : poids = écart de direction entre les deux regards
    P = np.array([0.35 + abs(float((p - C[i, :2]) @ lat)) / float(np.hypot(*(p - C[i, :2]))) for i in I]); P = P / P.sum(); sd, sa = (0.11 if seul else 0.05) * d0, 0.30 if seul or sl > 0.1 else 0.16

    def essai(D, A, L):
        g = np.array([(x, a, l) for x in D for a in A for l in L]); G = g[:, 1:2] * ray + (g[:, 2] * (1 + g[:, 1] * zc / (d0 + g[:, 0])))[:, None] * lat; dz = np.ravel(mnt(p[0] + g[:, 0] * ray[0], p[1] + g[:, 0] * ray[1])) - z0
        N = np.array([_note3(q, p + g[:, :1] * ray, z0 + np.where(np.isfinite(dz), dz, 0.0), G) for q in T]); return g, G, N, 0.012 * ((g[:, 0] / sd) ** 2 + ((g[:, 1] - a0) / sa) ** 2 + ((g[:, 2] - l0) / sl) ** 2)
    g, G, N, c = essai(np.arange(-2.2 * sd, 2.21 * sd, max(0.08, 0.3 * sd)), np.arange(-0.66, 0.661, 0.06), np.array([l0 - 0.04, l0, l0 + 0.04]) if sl < 0.1 else np.arange(-0.36, 0.361, 0.06)); k = int((P @ N - c).argmax()); a = g[k]
    g, G, N, c = essai(a[0] + np.arange(-0.09, 0.091, 0.03), a[1] + np.arange(-0.06, 0.061, 0.02), a[2] + np.arange(-0.03, 0.031, 0.015)); k = int((P @ N - c).argmax()); b = g[k]
    _, G0, N0, _ = essai(np.zeros(1), np.array([a0]), np.array([l0])); e = []                                           # sans correction : pour comparer
    for m in range(len(T)):                                                                                         # sans la photo m, la réponse reste-t-elle la même ?
        if len(T) > 2:
            q = int((np.delete(P, m) / np.delete(P, m).sum() @ np.delete(N, m, 0) - c).argmax()); e.append(abs(g[q][1] - b[1]) * 3 + abs(g[q][0] - b[0]))
    q = p + b[0] * ray; R = float(q[0]), float(q[1]), float(G[k][0]), float(G[k][1]), float(P @ N[:, k]), float(P @ (N[:, k] - N0[:, 0])), len(I), float(np.median(e)) if e else 1.0, int((N[:, k] - N0[:, 0] >= 0.03).sum()), int((N[:, k] - N0[:, 0] <= -0.03).sum())
    return (*R, b, (a0, l0), [(I[m], float(N[m, k]), float(N0[m, 0])) for m in range(len(I))]) if detail else R


def _note3(t, P, Z, G):
    """Note d'une photo pour chaque hypothèse : pied P (n, 2), altitude Z (n), pente G (n, 2)."""
    from scipy.ndimage import map_coordinates
    r, a, c, M, z0 = t; h = HAUTEURS[None]; poids = np.where(HAUTEURS < 3.0, 1.0, 1.0 - 0.25 * (HAUTEURS - 3.0)); poids = poids / poids.sum(); x = P[:, :1] + G[:, :1] * h - c[0]; y = P[:, 1:] + G[:, 1:] * h - c[1]; d = np.hypot(x, y); da = (np.arctan2(x, y) - a + np.pi) % (2 * np.pi) - np.pi; zc = c[2] - z0; ha = zc + (Z[:, None] - z0 + h - zc) * r / np.maximum(d, 0.3)
    return (map_coordinates(M, [((ha - HAUTEURS[0]) / (HM * TR)).ravel(), ((da * r + DEMI) / PIX).ravel()], order=1, mode="constant", cval=0.0).reshape(d.shape) * poids).sum(1)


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
    """Pente mesurée (est, nord, en m par m) du tronc le plus proche de chaque point ; NaN s'il n'y en a pas à moins de `ecart` m ou si les photos se contredisent.
    Une pente que les photos voisines n'ont pas confirmée est réduite d'un sixième : une erreur de mesure penche toujours trop, jamais trop peu."""
    from scipy.spatial import cKDTree
    out = np.full((len(xy), 2), np.nan); f = SORTIE.with_name("troncs_profondeur.csv")
    if f.exists():                                                                    # mesurée avec le tronc lui-même sur deux photos au moins (troncs_profondeur.py)
        L = [r for r in csv.DictReader(open(f, encoding="utf-8")) if r["garde"] == "1" and r["pente_est"]]; d, k = cKDTree(np.array([(float(r["x_l93"]), float(r["y_l93"])) for r in L])).query(xy, distance_upper_bound=ecart); j = np.isfinite(d); out[j] = (np.array([(float(r["pente_est"]), float(r["pente_nord"])) for r in L]) * np.array([1.0 if r.get("precise") == "1" else 0.85 for r in L])[:, None])[k[j]]
    import troncs_photos
    W = troncs_photos.relus()[1]; W = W[np.isfinite(W[:, 3])]
    if len(W):                                                                        # penchants relus à l'œil sur deux photos
        d, k = cKDTree(W[:, :2]).query(xy, distance_upper_bound=ecart); j = np.isfinite(d); out[j] = W[k[j], 3:5]
    if not SORTIE.exists():
        return out
    L = list(csv.DictReader(open(SORTIE, encoding="utf-8"))); N = lambda k: np.array([float(r[k]) for r in L])  # noqa: E731
    ok = (N("note") >= note_min) & (N("desaccord") <= desaccord); T = cKDTree(np.column_stack([N("x_l93"), N("y_l93")])[ok]); G = np.column_stack([N("pente_est"), N("pente_nord")])[ok]; d, k = T.query(xy, distance_upper_bound=ecart); j = np.isfinite(d) & np.isnan(out[:, 0]); out[j] = 0.85 * G[k[j]]; return out


PRECIS = ("precise", "x0_l93", "y0_l93", "pente0_est", "pente0_nord", "gain", "desaccord")


def _lot_precis(X):
    import cv2
    cv2.setNumThreads(1); return [ajuster(np.array(x[:2]), float(np.clip(x[2], 0.08, 0.7)), int(x[3]), bool(x[4]), np.array(x[5:7]), sl=x[7]) for x in X]


def preciser(fils=4, relire=False):
    """Inventaire troncs_profondeur.csv : pied et penchant de chaque tronc précisés avec les photos voisines (ajuster). Les valeurs de départ restent dans x0_l93, y0_l93,
    pente0_est, pente0_nord : on peut relancer. À lancer après `troncs_profondeur.py fondre`."""
    import multiprocessing as mp
    import time
    from concurrent.futures import ProcessPoolExecutor
    from scipy.spatial import cKDTree
    import chaussee_photos as cp
    import pk_releve
    import plantes_du_bord as pb
    f = SORTIE.with_name("troncs_profondeur.csv"); L = list(csv.DictReader(open(f, encoding="utf-8"))); noms = [k for k in L[0] if k not in PRECIS]; ids, _, C, _ = cp.poses(); ID = {x[:8]: k for k, x in enumerate(ids)}; T = cKDTree(C[:, :2]); X = []; t0 = time.time()
    for r in L:
        for a, b in (("x0_l93", "x_l93"), ("y0_l93", "y_l93"), ("pente0_est", "pente_est"), ("pente0_nord", "pente_nord")):
            r[a] = r.get(a) or r[b]; r[b] = r[a]                                      # toujours repartir des valeurs de `fondre`
        r["precise"], r["gain"], r["desaccord"] = "0", "", ""
        if r["garde"] == "1":
            p = np.array([float(r["x0_l93"]), float(r["y0_l93"])]); v = [ID[x] for x in r["vu_de"].split() if x in ID]; i0 = min(v, key=lambda k: float(np.hypot(*(C[k, :2] - p)))) if v else int(T.query(p)[1]); seul = int(r["photos"]) < 2; sait = r["source"] == "profondeur" and r["pente0_est"] != ""; s = 0.6
            X.append((len(X), r, (p[0], p[1], float(r["diametre_m"]), i0, seul, *(np.array([float(r["pente0_est"]), float(r["pente0_nord"])]) * ((s + 0.34) / s if seul else 1.0) if sait else (0.0, 0.0)), 0.04 if sait else 0.15)))
    X.sort(key=lambda x: x[2][3]); lots = [X[k:k + 30] for k in range(0, len(X), 30)]; R = []; print(len(X), "troncs", flush=True); brut = Path("/home/user/donnees/journaux/troncs/precis.npy")
    if relire and brut.exists() and len(np.load(brut)) == len(X):                       # seuls les seuils ont changé
        R = [(x, tuple(q) if np.isfinite(q[0]) else None) for x, q in zip(X, np.load(brut))]; lots = []
    with ProcessPoolExecutor(fils, mp_context=mp.get_context("spawn")) as ex:
        for n, (Y, Q) in enumerate(zip(lots, ex.map(_lot_precis, [[x[2] for x in Y] for Y in lots]))):
            R += [(x, q) for x, q in zip(Y, Q)]
            if n % 15 == 14:
                print(n + 1, "/", len(lots), "lots,", round(time.time() - t0), "s", flush=True)
    brut.parent.mkdir(parents=True, exist_ok=True); np.save(brut, np.array([q if q is not None else (np.nan,) * 10 for _, q in R], float)); P0 = np.array([x[2][:2] for x, _ in R])
    # retenu : bonne trace, gain net, réponse stable ; une grosse correction doit en plus être vue par deux photos au moins (une perte annule un gain), ou gagner beaucoup
    bon = np.array([q is not None and q[4] >= 0.15 and q[5] >= 0.02 and q[7] <= 0.25 and np.hypot(q[2], q[3]) < 0.75 and (np.hypot(q[2] - x[2][5], q[3] - x[2][6]) <= 0.10 or q[8] - q[9] >= 2 and q[5] >= 0.04 or q[5] >= 0.10) for x, q in R]); P1 = np.array([q[:2] if q is not None else p for (_, q), p in zip(R, P0)]); b = pb.au_bord(P1, pb.bords())[2]; bon &= b > 0.15
    for i, j in sorted(cKDTree(np.where(bon[:, None], P1, P0)).query_pairs(0.40)):                # deux troncs voisins ramenés sur la même trace : le moins sûr reste à sa place
        if np.hypot(*(P0[i] - P0[j])) > 0.40 and (bon[i] or bon[j]):
            k = i if not bon[j] or (bon[i] and R[i][1][5] < R[j][1][5]) else j; bon[k] = False
    for (x, q), ok, p in zip(R, bon, P0):
        r = x[1]; g = np.array(x[2][5:7])
        if ok:
            r.update(precise="1", x_l93=f"{q[0]:.2f}", y_l93=f"{q[1]:.2f}", pente_est=f"{q[2]:.3f}", pente_nord=f"{q[3]:.3f}", gain=f"{q[5]:.3f}", desaccord=f"{q[7]:.3f}")
        elif r["pente0_est"] != "":
            r.update(pente_est=f"{g[0]:.3f}", pente_nord=f"{g[1]:.3f}")
    G = [r for r in L if r["precise"] == "1"]; xy = np.array([(float(r["x_l93"]), float(r["y_l93"])) for r in G]); pk, t, b, _ = pb.au_bord(xy, pb.bords())
    for r, a, c, d in zip(G, pk, t, b):
        r.update(pk_m=f"{a:.1f}", ecart_axe_m=f"{c:.2f}", bord_m=f"{d:.2f}")
    with open(f.with_suffix(".neuf"), "w", encoding="utf-8", newline="") as h:
        w = csv.DictWriter(h, noms + list(PRECIS), lineterminator="\n"); w.writeheader(); w.writerows(L)
    f.with_suffix(".neuf").replace(f); d = np.hypot(*(P1 - P0).T)[bon]; a = np.degrees(np.arctan([np.hypot(float(r["pente_est"]), float(r["pente_nord"])) for r in G])); print(int(bon.sum()), "précisés sur", len(X), "; déplacement (m) quantiles 50 90 99 :", np.percentile(d, (50, 90, 99)).round(2), "; penchant (degrés) 10 25 50 75 90 :", np.percentile(a, (10, 25, 50, 75, 90)).round(1), ";", round(time.time() - t0), "s")


def planche(sortie, n=12, graine=3):
    import cv2
    import chaussee_photos as cp
    import vues_photos as vp
    L = [r for r in csv.DictReader(open(SORTIE, encoding="utf-8")) if float(r["bord_m"]) < 7]; rng = np.random.default_rng(graine); C = cp.poses()[2]; T = []
    for r in [L[k] for k in rng.choice(len(L), n, replace=False)]:
        p = np.array([float(r["x_l93"]), float(r["y_l93"])]); g = np.array([float(r["pente_est"]), float(r["pente_nord"])]); z0 = float(np.ravel(cp._mnt()(p[:1], p[1:]))[0]); d = np.hypot(*(C[:, :2] - p).T); i = [int(k) for k in np.argsort(d) if d[k] > PRES][0]; v = p - C[i, :2]
        c = vp.camera(i, regard=np.degrees(np.arctan2(*v)), fov=80, largeur=420, hauteur=560, elevation=12); im = vp.image(c, i).copy(); h = np.linspace(0.2, 5.5, 40)
        for G, col in ((np.zeros(2), (255, 160, 0)), (g, (0, 0, 255))):
            U, V, D = vp.pixels(c, np.column_stack([p + G * (h - PIVOT)[:, None], z0 + h])); cv2.polylines(im, [np.round(np.column_stack([U, V])[D > 0.2]).astype(np.int32).reshape(-1, 1, 2)], False, col, 2, cv2.LINE_AA)
        cv2.putText(im, f"{np.degrees(np.arctan(np.hypot(*g))):.0f} deg n{float(r['note']):.2f} g{float(r['gain']):.2f} d{float(r['desaccord']):.2f}", (6, 20), 0, 0.55, (0, 255, 255), 2); T.append(im)
    cv2.imwrite(sortie, np.vstack([np.hstack(T[k:k + 6]) for k in range(0, len(T) // 6 * 6, 6)]), [1, 84])


if __name__ == "__main__":
    if sys.argv[1:2] == ["planche"]:
        planche(sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 12, int(sys.argv[4]) if len(sys.argv) > 4 else 3)
    elif sys.argv[1:2] == ["preciser"]:
        preciser(int(sys.argv[2]) if len(sys.argv) > 2 else 4, "relire" in sys.argv)
    else:
        tous(int(sys.argv[1]) if len(sys.argv) > 1 else 2)
