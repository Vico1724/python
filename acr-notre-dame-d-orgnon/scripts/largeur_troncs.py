"""Diamètre des troncs trouvés, mesuré sur les photos 360° (29/12/2026).

Pourquoi : le réseau qui cherche les troncs (troncs_photos.py) a appris le diamètre sur les gros arbres relevés à l'œil : il donne 0,30 à 0,39 m à
presque tous, jeunes tiges comprises. Ici, chaque photo voisine est déroulée à la distance du tronc et redressée selon son inclinaison ; ses deux
bords donnent la largeur. Une largeur n'est gardée que si les photos sont d'accord ; sinon, c'est la hauteur de l'arbre qui donne le diamètre.
Contrôle à l'image : la mesure colle au tronc ; les diamètres relevés à l'œil étaient un tiers trop gros.

  python scripts/largeur_troncs.py tous [note min] [processus]    # ajoute largeur_m et accord à data/reference/troncs_photos.csv et troncs_releves.csv
  python scripts/largeur_troncs.py [n] [graine]                   # comparaison aux diamètres relevés
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT / "scripts")); sys.path.insert(0, str(ROOT / "scripts" / "outils"))
PIX, H = 0.02, np.arange(2.3, 0.35, -0.02); PENTES = np.arange(-0.36, 0.361, 0.06); LARGEURS = np.array([0.06, 0.08, 0.10, 0.12, 0.14, 0.17, 0.20, 0.24, 0.28, 0.33, 0.39, 0.46, 0.55, 0.65]); DEMI = 0.95


def bande(i, r, a):
    """Couleurs (logarithme, trois canaux) déroulées à la distance r de la photo i, de 2,3 à 0,35 m de haut, sur 1,9 m centré sur l'azimut a."""
    import cv2
    import chaussee_photos as cp
    import troncs_photos as tp
    n = int(2 * DEMI / PIX) // 2 * 2 + 1; _, q, C, _ = cp.poses(); c = C[i]; w = q[i, 0] + np.radians(a) + (np.arange(n) - (n - 1) / 2) * PIX / r; x, y = c[0] + r * np.sin(w), c[1] + r * np.cos(w); z = cp._mnt()(x, y); P = np.empty((len(H), n, 3)); P[..., 0] = x; P[..., 1] = y; P[..., 2] = z + H[:, None]
    az, el, _ = cp.projeter(P.reshape(-1, 3), q[i], c); f = 4 if r > 4.5 else 8; im = tp.photo(i)[f]; h, L = im.shape[:2]
    v = cv2.remap(im, ((az / 360 + 0.5) * L - 0.5).astype(np.float32).reshape(len(H), n), ((0.5 - el / 180) * h - 0.5).astype(np.float32).reshape(len(H), n), cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP); return np.log(v.astype(np.float32) + 8.0)


def reponse(i, p):
    """Vraisemblance de chaque largeur (LARGEURS) et de chaque place (u) du tronc p dans la photo i, au mieux des inclinaisons."""
    import troncs_photos as tp
    a, r = tp.azimut(i, p[None]); a, r = float(a[0]), float(r[0]); L = bande(i, r, a); n = L.shape[1]; u = (np.arange(n) - (n - 1) / 2) * PIX; out = np.full((len(LARGEURS), n), -9.0); incl = np.zeros((len(LARGEURS), n)); hm = H - 1.3
    for t in PENTES:
        j = np.clip(np.arange(n)[None] + np.round(t * hm / PIX).astype(int)[:, None], 0, n - 1); S = np.concatenate([np.zeros((L.shape[0], 1, 3), np.float32), np.cumsum(np.take_along_axis(L, j[..., None], 1), 1)], 1)
        for k, w in enumerate(LARGEURS):
            m = max(int(round(w / PIX)), 3); e = max(m // 2, 3); s = np.arange(e, n - m - e + 1); dedans = (S[:, s + m] - S[:, s]) / m; g = (S[:, s] - S[:, s - e]) / e - dedans; d = (S[:, s + m + e] - S[:, s + m]) / e - dedans
            # tranches de hauteur : le tronc doit se détacher des deux côtés sur presque toute la hauteur, dans le même sens
            v = np.minimum(np.abs(g).max(-1), np.abs(d).max(-1)) * np.where((g * d).sum(-1) > 0, 1.0, 0.45); q = (np.minimum(v, 0.6).mean(0) + 0.5 * np.minimum(np.abs(g.mean(0)).max(-1), np.abs(d.mean(0)).max(-1))) * (1 - 0.35 * abs(t)); c = s + m // 2; mieux = q > out[k, c]; out[k, c[mieux]] = q[mieux]; incl[k, c[mieux]] = t
    return u, out, incl


def mesurer(p, nb=5):
    """(diamètre, accord des photos, nombre de photos, décalage médian) d'un tronc de pied p."""
    import chaussee_photos as cp
    C = cp.poses()[2]; d = np.hypot(*(C[:, :2] - p).T); I = [int(i) for i in np.argsort(d)[:nb + 2] if 2.0 < d[i] < 10.5][:nb]; R = []
    if len(I) < 2:
        return np.nan, 0.0, len(I)
    for i in I:
        u, o, _ = reponse(i, p); m = np.abs(u) < 0.45; R.append((o[:, m] - 0.10 * (np.abs(u[m]) / 0.45) ** 2).max(1))
    R = np.array(R); T = R.mean(0); k = int(T.argmax()); seul = LARGEURS[R.argmax(1)]; return float(LARGEURS[k]), float(np.mean(np.abs(np.log(seul / LARGEURS[k])) < 0.35)), len(I)


def essai(n=140, graine=1):
    """Compare aux diamètres relevés à l'œil."""
    import time
    import troncs_photos as tp
    R, _ = tp.releves(); d = np.load(tp.TRAVAIL / "recales.npz"); lieu = {str(a): (b, float(c)) for a, b, c in zip(d["id"], d["xy"], d["note"])}; R = [e for e in R if e["sur"] and e["id"] in lieu and lieu[e["id"]][1] > 0.5 and e["diam"] > 0]; rng = np.random.default_rng(graine); t = time.time(); X = []
    R.sort(key=lambda e: e["pk"]); k0 = int(rng.integers(0, max(len(R) - n, 1)))
    for k in range(k0, min(k0 + n, len(R))):
        w, acc, nb = mesurer(np.asarray(lieu[R[k]["id"]][0], float)); X.append((R[k]["diam"], w, acc, nb))
    X = np.array(X); ok = np.isfinite(X[:, 1]); X = X[ok]; print(len(X), "troncs,", round(time.time() - t), "s ; corrélation", np.corrcoef(np.log(X[:, 0]), np.log(X[:, 1]))[0, 1].round(2), "; rapport mesuré / relevé", np.percentile(X[:, 1] / X[:, 0], (10, 25, 50, 75, 90)).round(2))
    for a in (0.4, 0.6, 0.8):
        m = X[:, 2] >= a; print("accord >=", a, int(m.sum()), "corrélation", np.corrcoef(np.log(X[m, 0]), np.log(X[m, 1]))[0, 1].round(2), np.percentile(X[m, 1] / X[m, 0], (10, 50, 90)).round(2))
    for a, b in ((0, 0.2), (0.2, 0.3), (0.3, 0.4), (0.4, 0.55), (0.55, 2)):
        m = (X[:, 0] >= a) & (X[:, 0] < b); print("relevé", a, b, int(m.sum()), "mesuré", np.percentile(X[m, 1], (10, 50, 90)).round(2) if m.any() else "")


def _lot(X):
    import cv2
    cv2.setNumThreads(1); return [mesurer(np.asarray(p, float), 4) for p in X]


def tous(note_min=2.6, fils=3, releves=True):
    """Mesure tous les troncs trouvés (assez sûrs, à moins de 6,5 m du bord) et, sauf avis contraire, tous ceux relevés à l'œil."""
    import csv
    import multiprocessing as mp
    import time
    from concurrent.futures import ProcessPoolExecutor

    import troncs_photos as tp
    f = ROOT / "data" / "reference" / "troncs_photos.csv"; L = list(csv.DictReader(open(f, encoding="utf-8"))); I = [k for k, r in enumerate(L) if float(r["note"]) >= note_min and float(r["bord_m"]) < 6.5]; I.sort(key=lambda k: float(L[k]["pk_m"]))
    R, _ = tp.releves(); R = R if releves else []; d = np.load(tp.TRAVAIL / "recales.npz"); lieu = {str(a): (b, float(c)) for a, b, c in zip(d["id"], d["xy"], d["note"])}; R = sorted((e for e in R if e["sur"]), key=lambda e: e["pk"]); Q = [lieu[e["id"]][0] if e["id"] in lieu and lieu[e["id"]][1] > 0.5 else e["xy"] for e in R]
    X = [(float(L[k]["pk_m"]), 0, k, (float(L[k]["x_l93"]), float(L[k]["y_l93"]))) for k in I] + [(float(e["pk"]), 1, k, (float(q[0]), float(q[1]))) for k, (e, q) in enumerate(zip(R, Q))]; X.sort(); lots = [X[k:k + 60] for k in range(0, len(X), 60)]; t = time.time(); print(len(I), "troncs trouvés,", len(R), "relevés,", len(lots), "lots", flush=True)
    for r in L:
        r["largeur_m"] = r["accord"] = ""
    S = []
    with ProcessPoolExecutor(fils, mp_context=mp.get_context("spawn")) as ex:
        for n, (lot, W) in enumerate(zip(lots, ex.map(_lot, [[x[3] for x in lot] for lot in lots]))):
            for (_, g, k, p), (w, a, nb) in zip(lot, W):
                if g == 0 and np.isfinite(w):
                    L[k]["largeur_m"], L[k]["accord"] = f"{w:.2f}", f"{a:.2f}"
                elif g == 1:
                    S.append({"id": R[k]["id"], "x_l93": f"{p[0]:.2f}", "y_l93": f"{p[1]:.2f}", "diametre_oeil_m": f"{R[k]['diam']:.2f}", "largeur_m": f"{w:.2f}" if np.isfinite(w) else "", "accord": f"{a:.2f}", "photos": nb})
            if n % 10 == 9:
                print(n + 1, "lots,", round(time.time() - t), "s", flush=True)
    for g, T in ((f, L), (ROOT / "data" / "reference" / "troncs_releves.csv", S)):
        if not T:
            continue
        with open(g, "w", encoding="utf-8", newline="") as h:
            w = csv.DictWriter(h, list(T[0]), lineterminator="\n"); w.writeheader(); w.writerows(T)
    print("largeurs : fini en", round(time.time() - t), "s", flush=True)


if __name__ == "__main__":
    if sys.argv[1:2] == ["tous"]:
        tous(float(sys.argv[2]) if len(sys.argv) > 2 else 2.6, int(sys.argv[3]) if len(sys.argv) > 3 else 3, "trouves" not in sys.argv[4:]); sys.exit()
    essai(int(sys.argv[1]) if len(sys.argv) > 1 else 140, int(sys.argv[2]) if len(sys.argv) > 2 else 1)
