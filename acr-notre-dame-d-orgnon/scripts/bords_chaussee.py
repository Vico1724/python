"""Vrais bords de l'enrobé, au mètre, d'après deux sources indépendantes (27/12/2026).

1. LiDAR brut : l'enrobé renvoie environ deux fois moins de lumière que l'herbe, la terre et le gravier (intensité des
   retours uniques : 1 250 à 1 550 contre 2 700 à 3 200). Le passage de l'un à l'autre est net à 10 ou 15 cm, et l'aire de
   gravier qui trompe l'étape 07 (plate-forme aussi plate que la route) ressort en clair.
2. Photos 360° redressées (chaussee_photos.py) : couleur de l'enrobé (gris) contre terre rouge, aiguilles et herbe.
Chaque source donne une vraisemblance « enrobé » par case (PK 0,5 m x écart 5 cm). Le bord gauche et le bord droit sont le
chemin le plus vraisemblable le long de la route, avec une pénalité sur les à-coups (programmation dynamique).

    python scripts/bords_chaussee.py recentrer | lidar | photos | fusion | ecrire | planches <pk0> <pk1> <sortie>
Les trois dernières étapes donnent data/reference/bords_mesures.csv, que l'étape 07 prend pour bords de la chaussée.
"""
from __future__ import annotations

import csv
import json
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import chaussee_photos as cp  # noqa: E402
import lidar_brut as lb  # noqa: E402
import ponts  # noqa: E402
from acr_geo import OUT, REF  # noqa: E402

DS, DT, DEMI = 0.5, 0.05, 7.0
CACHE = lb.LIDAR / "bords"


def grille():
    pk = cp.axe()[0]
    return np.arange(pk[0], pk[-1], DS) + DS / 2, np.arange(-DEMI, DEMI, DT) + DT / 2


def carte_lidar():
    """Intensité moyenne du sol par case, et poids (nombre de points lissé). Les retours uniques font foi ; sous les arbres,
    l'impulsion est partagée : le dernier retour est ramené à l'échelle des retours uniques et ne pèse qu'un quart."""
    from scipy.ndimage import gaussian_filter
    S, T = grille(); n = (len(S), len(T)); a = np.zeros(n); b = np.zeros(n)
    facteur = np.array([0, 1.0, 2.05, 3.1, 3.8, 4.2, 4.5, 4.5])                # rapports médians mesurés le 27/12/2026
    for k in np.arange(S[0] // 500 * 500, S[-1], 500):
        D = lb.troncon(k - 20, k + 520)
        m = np.isin(D["classe"], (2, 17)) & (D["retours"] == D["retour"])
        s, t = lb.repere_route(D["xyz"][m, :2]); r = np.minimum(D["retours"][m], 7)
        v = np.minimum(D["intensite"][m] * facteur[r], 4500.0); w = np.where(r == 1, 1.0, np.where(r == 2, 0.25, 0.1))
        i, j = np.floor((s - S[0] + DS / 2) / DS).astype(int), np.floor((t + DEMI) / DT).astype(int)
        ok = (s >= k) & (s < k + 500) & (i >= 0) & (i < n[0]) & (j >= 0) & (j < n[1])
        np.add.at(a, (i[ok], j[ok]), (v * w)[ok]); np.add.at(b, (i[ok], j[ok]), w[ok])
    sg = (0.7 / DS, 0.10 / DT)
    A, B = gaussian_filter(a, sg), gaussian_filter(b, sg)
    return A / np.maximum(B, 1e-9), B


def recentrer(tours=3):
    """Ramène l'axe de relevé au milieu de l'enrobé vu par le LiDAR (l'étape 07 le décale là où une aire borde la route)."""
    from scipy.ndimage import gaussian_filter, gaussian_filter1d, uniform_filter1d
    for tour in range(tours):
        S, T = grille(); I, B = carte_lidar()
        I2, B2 = gaussian_filter(I * B, (3, 2)) / np.maximum(gaussian_filter(B, (3, 2)), 1e-9), gaussian_filter(B, (3, 2))
        ref = np.nanpercentile(np.where(B2 > 0.02, I2, np.nan), 22, axis=1)
        ref = gaussian_filter1d(np.nan_to_num(ref, nan=1400.0), 30)
        L = np.clip((ref[:, None] * 1.35 - I2) / (0.2 * ref[:, None]), -2, 1) * np.clip(B2 / 0.1, 0, 1)
        coeur = uniform_filter1d(L, round(3.0 / DT), axis=1)                    # 3 m d'enrobé centrés
        bord = uniform_filter1d(L, round(5.6 / DT), axis=1)
        j = chemin(-(coeur - 0.25 * bord) + 0.02 * np.abs(T)[None], pas_max=3, raideur=0.02)
        c = gaussian_filter1d(T[j], 6.0, mode="nearest")
        pk, x, y, z, nr = cp.axe()
        d = np.interp(pk, S, c); X = np.column_stack([x, y]) + d[:, None] * nr
        z2 = z + 0
        ok = ~np.any([(pk > a) & (pk < b) for a, b in cp.PONTS], axis=0)
        z2[ok] = cp._mnt()(X[ok, 0], X[ok, 1])
        with open(cp.AXE_RELEVE, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f); w.writerow(["pk_m", "x_l93", "y_l93", "z_ngf"]); w.writerows(np.round(np.column_stack([pk, X, z2]), 3).tolist())
        cp.axe.cache_clear()
        print(f"recentrage {tour + 1} : décalage médian {np.median(np.abs(d)):.2f} m, max {np.abs(d).max():.2f} m au PK {pk[np.abs(d).argmax()]:.0f}")


def chemin(cout, pas_max=4, raideur=0.06):
    """Chemin de coût minimal le long des lignes (PK) ; cout[i, j] ; déplacement limité à pas_max cases par ligne."""
    n, m = cout.shape; D = cout[0].copy(); P = np.zeros((n, m), np.int8)
    dec = np.arange(-pas_max, pas_max + 1); pen = raideur * dec.astype(float) ** 2
    for i in range(1, n):
        V = np.full((len(dec), m), np.inf)
        for k, d in enumerate(dec):
            if d < 0:
                V[k, -d:] = D[:d] + pen[k]
            elif d > 0:
                V[k, :-d] = D[d:] + pen[k]
            else:
                V[k] = D
        q = V.argmin(0); P[i] = dec[q]; D = V[q, np.arange(m)] + cout[i]
    j = np.empty(n, int); j[-1] = D.argmin()
    for i in range(n - 1, 0, -1):
        j[i - 1] = j[i] + P[i, j[i]]
    return j


def bords(L, fen=0.6, raideur=0.06):
    """L[i, j] : log-vraisemblance (enrobé - accotement), positive sur l'enrobé. -> bords gauche et droit (m), confiance."""
    _, T = grille(); f = round(fen / DT)
    c = np.cumsum(np.pad(L, ((0, 0), (1, 0))), axis=1); m = L.shape[1]
    j = np.arange(m + 1); a, b = np.clip(j - f, 0, m), np.clip(j + f, 0, m)
    dedans_d, dedans_g = c[:, j] - c[:, a], c[:, b] - c[:, j]              # enrobé juste à gauche / à droite du bord j
    gain_droit = dedans_d - dedans_g; gain_gauche = dedans_g - dedans_d
    pos = -DEMI + j * DT
    out, conf = [], []
    for g, ok in ((gain_gauche, (pos > -5.5) & (pos < -0.6)), (gain_droit, (pos > 0.6) & (pos < 5.5))):
        C = np.where(ok[None], -g * DT / fen, 1e3)
        k = chemin(C, raideur=raideur)
        out.append(pos[k]); conf.append(np.take_along_axis(g, k[:, None], 1)[:, 0] * DT / fen)
    return np.array(out).T, np.array(conf).T


def lidar():
    t0 = time.time(); CACHE.mkdir(exist_ok=True)
    I, B = carte_lidar(); S, T = grille()
    # niveaux locaux de l'enrobé et de l'accotement (la densité et l'altitude de vol changent d'une bande à l'autre)
    from scipy.ndimage import median_filter
    def niveau(sel, q, fen):
        v = np.array([np.nanpercentile(np.where(B[i, sel] > 0.02, I[i, sel], np.nan), q) if (B[i, sel] > 0.02).sum() > 5 else np.nan for i in range(len(S))])
        ok = np.isfinite(v); v = np.interp(np.arange(len(v)), np.flatnonzero(ok), v[ok]); return median_filter(v, fen, mode="nearest")
    ch = niveau(np.abs(T) < 1.2, 50, 41); ac = np.maximum(niveau((np.abs(T) > 3.2) & (np.abs(T) < 5.5), 65, 121), ch + 700)
    mi, ec = (ch + 0.36 * (ac - ch))[:, None], (0.14 * (ac - ch))[:, None]
    L = np.clip((mi - I) / ec, -3, 3) * np.clip(B / 0.10, 0, 1)
    E, conf = bords(L)
    np.savez(CACHE / "lidar.npz", L=L.astype(np.float32), I=I.astype(np.float32), B=B.astype(np.float32), E=E, conf=conf, ch=ch, ac=ac)
    w = E[:, 1] - E[:, 0]; es = (S > 0) & (S < 5862)
    print(f"LiDAR : largeur médiane {np.median(w[es]):.2f} m, 5-95 % {np.percentile(w[es], 5):.2f}-{np.percentile(w[es], 95):.2f} ; "
          f"confiance médiane {np.median(conf[es], 0).round(2)}, part < 0,8 : {(conf[es] < 0.8).mean(0).round(3)} ; {time.time() - t0:.0f} s")


def _cases_photo(k0):
    """Couleur médiane (Lab, 0-100 / ±) et rugosité par case PK 0,5 m x écart 5 cm, pour une bande de 50 m."""
    import cv2
    cv2.setNumThreads(1)
    im = cv2.imread(str(cp.BANDES / f"pk_{k0:+06.0f}.jpg"))
    vu = (im.max(2) > 6)
    lab = cv2.cvtColor(im.astype(np.float32) / 255, cv2.COLOR_BGR2LAB)
    g = cv2.GaussianBlur(lab[:, :, 0], (0, 0), 1.0)
    rug = np.abs(lab[:, :, 0] - cv2.GaussianBlur(lab[:, :, 0], (0, 0), 3.0)); del g
    nc = round(DS / cp.RES)                                                    # 25 colonnes par case
    n = im.shape[1] // nc
    # lignes : 2 cm -> 5 cm par moyenne sur 6 cm
    out = np.full((n, round(2 * DEMI / DT), 5), np.nan, np.float32)
    yy = ((np.arange(out.shape[1]) + 0.5) * DT / cp.RES).astype(int)
    for i in range(n):
        c = slice(i * nc, (i + 1) * nc)
        v = vu[:, c].mean(1)
        L = np.median(lab[:, c], axis=1); r = np.median(rug[:, c], axis=1)
        X = np.column_stack([L, r, v])
        X = (np.vstack([X[:1], X[:-1]]) + X + np.vstack([X[1:], X[-1:]])) / 3
        out[i] = X[np.clip(yy, 0, len(X) - 1)]
    return k0, out


def cases_photo():
    from concurrent.futures import ProcessPoolExecutor
    f = CACHE / "photo_cases.npy"
    S, T = grille(); n = (len(S), len(T)); C = np.full(n + (5,), np.nan, np.float32)
    k = np.arange(np.floor(S[0] / cp.LONG) * cp.LONG, S[-1], cp.LONG)
    with ProcessPoolExecutor(4) as ex:
        for k0, o in ex.map(_cases_photo, k):
            i0 = round((k0 + DS / 2 - S[0]) / DS); a, b = max(0, i0), min(n[0], i0 + len(o))
            C[a:b] = o[a - i0:b - i0]
    np.save(f, C); return C


def photos():
    """Vraisemblance « enrobé » d'après la couleur. L'ombre change la clarté et bleuit un peu : on compare surtout la
    teinte (a*, b*) à celle du milieu de la route au même PK, à clarté égale."""
    from scipy.ndimage import gaussian_filter, median_filter
    t0 = time.time(); C = cases_photo(); S, T = grille()
    vu = C[:, :, 4] > 0.5; C = np.where(vu[..., None], C, np.nan)
    Li, a, b, r = (C[:, :, k] for k in range(4))
    milieu = np.abs(T) < 1.3
    # teinte de l'enrobé selon la clarté : droite ajustée sur le milieu de la route, par fenêtre glissante de 30 m
    A = np.zeros((len(S), 2, 2)); e = np.zeros((len(S), 2)); p = 60
    x, ya, yb = Li[:, milieu], a[:, milieu], b[:, milieu]
    for i in range(0, len(S), 10):
        s = slice(max(0, i - p // 2), i + p // 2 + 1); u = x[s].ravel(); ok = np.isfinite(u)
        for q, y in enumerate((ya, yb)):
            w = y[s].ravel()
            if ok.sum() < 200:
                A[i:i + 10, q] = (0, 0); e[i:i + 10, q] = 3; continue
            g = np.array([np.clip(np.cov(u[ok], w[ok])[0, 1] / max(u[ok].var(), 4.0), -0.15, 0.25), 0.0]); g[1] = np.median(w[ok] - g[0] * u[ok])
            A[i:i + 10, q] = g; e[i:i + 10, q] = max(1.0, 1.48 * np.median(np.abs(w[ok] - g[0] * u[ok] - g[1])))
    da = (a - (A[:, 0, 0][:, None] * Li + A[:, 0, 1][:, None])) / np.maximum(e[:, 0], 1.2)[:, None]
    db = (b - (A[:, 1, 0][:, None] * Li + A[:, 1, 1][:, None])) / np.maximum(e[:, 1], 1.8)[:, None]
    # terre et aiguilles : plus rouge et plus jaune ; herbe : plus verte et plus jaune ; gravier : même teinte, plus rugueux
    dist = np.sqrt(np.clip(np.abs(da), 0, 6) ** 2 + np.clip(np.where(db > 0, db, 0.5 * db), -6, 6) ** 2)
    rr = r / np.maximum(np.nanmedian(np.where(milieu[None], r, np.nan), axis=1)[:, None], 0.4)
    L = np.clip((2.2 - dist) / 1.0, -3, 1.5) + np.clip((1.7 - rr) / 0.6, -1.5, 0.5)
    L = np.where(np.isfinite(L), L, 0.0); L = gaussian_filter(L, (0.8, 1.0))
    E, conf = bords(L)
    np.savez(CACHE / "photo.npz", L=L.astype(np.float32), E=E, conf=conf)
    w = E[:, 1] - E[:, 0]; es = (S > 0) & (S < 5862); z = np.load(CACHE / "lidar.npz"); d = E - z["E"]
    print(f"photos : largeur médiane {np.median(w[es]):.2f} m, 5-95 % {np.percentile(w[es], 5):.2f}-{np.percentile(w[es], 95):.2f} ; "
          f"écart au LiDAR gauche {np.median(d[es, 0]):+.2f} m, droite {np.median(d[es, 1]):+.2f} m, "
          f"|écart| < 20 cm : {(np.abs(d[es]) < 0.2).mean(0).round(2)}, < 50 cm : {(np.abs(d[es]) < 0.5).mean(0).round(2)} ; {time.time() - t0:.0f} s")


def fusion():
    """Somme des deux vraisemblances. Le LiDAR pèse selon le nombre de retours uniques au sol (faible sous couvert dense), la
    photo selon la netteté du contraste de teinte à cet endroit. Là où les deux se contredisent, la plus sûre l'emporte."""
    from scipy.ndimage import gaussian_filter1d, uniform_filter1d
    a, b = np.load(CACHE / "lidar.npz"), np.load(CACHE / "photo.npz"); S, T = grille()
    La, Lb, B = a["L"], b["L"], a["B"]
    def separation(L, E):
        """Contraste moyen dedans / dehors autour des bords trouvés par la source seule, lissé sur 10 m."""
        c = b["conf"] if L is Lb else a["conf"]
        return np.clip(uniform_filter1d(c.min(1), 21, mode="nearest"), 0.05, 3)
    dens = uniform_filter1d(np.median(B[:, (np.abs(T) > 1.2) & (np.abs(T) < 3.2)], axis=1), 21, mode="nearest")
    pa = np.clip(separation(La, a["E"]) / 1.6, 0.15, 1.2) * np.clip(dens / 0.12, 0.25, 1); pb = np.clip(separation(Lb, b["E"]) / 1.6, 0.15, 1.2)
    L = pa[:, None] * np.clip(La, -2.2, 1.8) + pb[:, None] * np.clip(Lb, -2.2, 1.8)
    E, conf = bords(L, fen=0.5, raideur=0.05)
    brut = E.copy(); E = gaussian_filter1d(E, 1.6, axis=0, mode="nearest")                     # 0,8 m : garde les vrais à-coups du bord
    np.savez(CACHE / "fusion.npz", L=L.astype(np.float32), E=E, conf=conf, brut=brut, pa=pa, pb=pb)
    w = E[:, 1] - E[:, 0]; es = (S > 0) & (S < 5862)
    print(f"fusion : largeur médiane {np.median(w[es]):.2f} m, moyenne {w[es].mean():.2f}, 5-95 % {np.percentile(w[es], 5):.2f}-{np.percentile(w[es], 95):.2f}, "
          f"extrêmes {w[es].min():.2f}-{w[es].max():.2f} ; poids LiDAR {np.median(pa):.2f}, photo {np.median(pb):.2f}")
    for n, z in (("LiDAR", a), ("photo", b)):
        d = np.abs(E - z["E"])[es]; print(f"  écart à {n} : médian {np.median(d, 0).round(2)} m, > 50 cm : {(d > 0.5).mean(0).round(3)}")
    d = np.abs(a["E"] - b["E"]).max(1); m = es & (d > 0.8); k = np.flatnonzero(m)
    zones = [] if not len(k) else np.split(k, np.flatnonzero(np.diff(k) > 20) + 1)
    print("  désaccords > 0,8 m entre sources :", [(round(S[z[0]]), round(S[z[-1]])) for z in zones if len(z) > 6])


# Ponts à parapets de pierre : l'enrobé va d'un parapet à l'autre, sous les aiguilles. (nom, PK, fenêtres d'écart à l'axe)
PARAPETS = (("Orgnon", 110, 142, (1.9, 3.3), (1.9, 3.3)), ("Angèle", 1909, 1927, (1.9, 3.5), (1.5, 3.1)))
RECOUVERT = 0.20             # m d'enrobé caché, au-delà du bord visible, par les aiguilles et la terre
LARGEUR_MIN = 3.5            # m : en dessous, l'enrobé est caché plus loin (la voiture photo ne passerait pas)


def parapets():
    """Faces intérieure et extérieure et hauteur des parapets, tous les mètres, dans le nuage brut -> ponts_lidar.json."""
    from scipy.ndimage import gaussian_filter1d, median_filter
    out = {}
    for nom, a, b, fg, fd in PARAPETS:
        D = lb.troncon(a - 4, b + 4); P = D["xyz"]; s, t = lb.repere_route(P[:, :2]); K = np.arange(a, b + 1)
        ch = np.array([np.median(P[(np.abs(s - k) < 1) & (np.abs(t) < 1.2), 2]) for k in K])
        h = P[:, 2] - np.interp(s, K, ch); r = {"pk": K.tolist(), "z_chaussee": np.round(gaussian_filter1d(ch, 1.0, mode="nearest"), 3).tolist()}
        for c, sg, (u, v) in (("gauche", -1, fg), ("droite", 1, fd)):
            L = []
            for k in K:
                m = (np.abs(s - k) < 1.5) & (sg * t > u) & (sg * t < v) & (h > 0.25) & (h < 0.75); q = sg * t[m]
                L.append((np.percentile(q, 8), np.percentile(q, 92), np.percentile(h[m], 80)) if m.sum() > 7 else (np.nan,) * 3)
            L = np.array(L); ok = np.isfinite(L[:, 0])
            L = np.array([gaussian_filter1d(median_filter(np.interp(K, K[ok], L[ok, q]), 7, mode="nearest"), 2.0, mode="nearest") for q in range(3)]).T
            L[:, 1] = np.clip(L[:, 1], L[:, 0] + 0.35, L[:, 0] + 0.55)
            r[c] = {"interieur_m": np.round(L[:, 0], 2).tolist(), "exterieur_m": np.round(L[:, 1], 2).tolist(), "hauteur_m": np.round(L[:, 2], 2).tolist()}
        out[nom] = r
    (REF / "ponts_lidar.json").write_text(json.dumps({"note": "Parapets des deux ponts de pierre, lus dans le nuage LiDAR brut (retours à 25 à 75 cm au-dessus de la "
        "chaussée). Écarts en mètres depuis l'axe de relevé (axe_de_releve.csv), PK de ce même axe. Écrit par scripts/bords_chaussee.py parapets.", "ponts": out},
        ensure_ascii=False, indent=1), encoding="utf-8")
    for n, r in out.items():
        g, d = np.array(r["gauche"]["interieur_m"]), np.array(r["droite"]["interieur_m"])
        print(f"{n} : PK {r['pk'][0]}-{r['pk'][-1]}, entre parapets {(g + d).min():.2f}-{(g + d).max():.2f} m, hauteur {np.median(r['gauche']['hauteur_m']):.2f} / {np.median(r['droite']['hauteur_m']):.2f} m")
    return out


def corriger(s, V):
    """Bords relus un par un sur les photos (data/reference/bords_corrections.json) : là où du gravier ou de la terre avait été
    pris pour de l'enrobé. Points en Lambert-93, reliés par une courbe, fondus sur 2 m à chaque bout."""
    from scipy.interpolate import PchipInterpolator
    f = REF / "bords_corrections.json"; n = 0
    if not f.exists():
        return V, 0
    for z in json.loads(f.read_text(encoding="utf-8"))["corrections"]:
        c = 0 if z["cote"] == "gauche" else 1; k, t = lb.repere_route(np.array([[q["x_l93"], q["y_l93"]] for q in z["points"]])); o = np.argsort(k); k, t = k[o], t[o]
        m = (s >= k[0]) & (s <= k[-1]); w = np.clip(np.minimum(s[m] - k[0], k[-1] - s[m]) / 2.0, 0, 1); V[m, c] = (1 - w) * V[m, c] + w * PchipInterpolator(k, t)(s[m]); n += int(m.sum())
    return V, n


def ecrire():
    """data/reference/bords_mesures.csv : bords de l'enrobé au mètre (lus par l'étape 07), et bande recouverte de chaque côté."""
    S, _ = grille(); E = np.load(CACHE / "fusion.npz")["E"]; pk, _, _, _, _ = cp.axe()
    s = np.arange(np.ceil(S[0]), S[-1]); V = np.column_stack([np.interp(s, S, E[:, c]) for c in (0, 1)])       # bord visible
    V, relus = corriger(s.astype(float), V)
    B = V + np.array([-RECOUVERT, RECOUVERT])
    manque = np.clip(LARGEUR_MIN - (B[:, 1] - B[:, 0]), 0, None); B += np.column_stack([-manque / 2, manque / 2])
    B[:, 0] = np.minimum(B[:, 0], V[:, 0]); B[:, 1] = np.maximum(B[:, 1], V[:, 1])
    B, sur = ponts.caler_bords(s.astype(float), B)                                   # contre les murs des ponts (ponts.json)
    G, D = np.column_stack(cp.sur_axe(s, B[:, 0])), np.column_stack(cp.sur_axe(s, B[:, 1]))
    with open(REF / "bords_mesures.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["pk_releve_m", "x_gauche", "y_gauche", "x_droite", "y_droite", "recouvert_gauche_m", "recouvert_droite_m", "pont"])
        for i in range(len(s)):
            w.writerow([int(s[i]), *np.round(G[i], 3), *np.round(D[i], 3), round(V[i, 0] - B[i, 0], 2), round(B[i, 1] - V[i, 1], 2), int(sur[i])])
    l = B[:, 1] - B[:, 0]; es = (s >= 0) & (s <= 5862)
    print(f"bords_mesures.csv : {len(s)} m, dont {relus} m de bord relus sur photo ; largeur d'enrobé médiane {np.median(l[es]):.2f} m, moyenne {l[es].mean():.2f}, 5-95 % {np.percentile(l[es], 5):.2f}-{np.percentile(l[es], 95):.2f}, "
          f"extrêmes {l[es].min():.2f}-{l[es].max():.2f} ; visible : moyenne {(V[es, 1] - V[es, 0]).mean():.2f} m")


COULEURS = {"lidar": (255, 40, 40), "photo": (40, 120, 255), "fusion": (60, 255, 60)}


def planches(pk0, pk1, sortie, quoi=("lidar", "photo"), par=5, long=50.0, demi=4.6, echelle=0.5):
    """Feuille de lecture : `par` bandes de `long` mètres l'une sous l'autre, bords tracés par source."""
    import cv2
    S, _ = grille(); B = {q: np.load(CACHE / f"{q}.npz")["E"] for q in quoi if (CACHE / f"{q}.npz").exists()}
    L = []
    for k in np.arange(pk0, pk1 - 1e-6, long)[:par]:
        s = np.arange(k, k + long + 1)                                        # un point par mètre, comme planche()
        t = [(np.interp(s, S, e[:, c]), COULEURS[q]) for q, e in B.items() for c in (0, 1)]
        f = Path(str(sortie) + ".tmp.jpg"); cp.planche(k, k + long, f, demi=demi, echelle=echelle, bords=t)
        L.append(cv2.imread(str(f))); f.unlink()
    cv2.imwrite(str(sortie), np.vstack([np.vstack([x, np.full((5, x.shape[1], 3), 255, np.uint8)]) for x in L]), [cv2.IMWRITE_JPEG_QUALITY, 88])
    return sortie


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["recentrer"]:
        recentrer()
    elif a[:1] == ["lidar"]:
        lidar()
    elif a[:1] == ["photos"]:
        photos()
    elif a[:1] == ["fusion"]:
        fusion()
    elif a[:1] == ["ecrire"]:
        parapets(); ecrire()
    elif a[:1] == ["planches"]:
        print(planches(float(a[1]), float(a[2]), a[3], quoi=tuple(a[4].split(",")) if len(a) > 4 else ("lidar", "photo")))
