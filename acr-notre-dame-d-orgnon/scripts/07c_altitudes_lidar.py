"""Altitudes de la chaussée lues dans le nuage LiDAR brut (27/12/2026), après 07 et 07b.

L'étape 07 lit l'altitude des bords dans le MNT à 50 cm : au ras d'un talus ou d'un fossé, la maille mélange route et
accotement, et le dévers est faux (jusqu'à 10 cm au bord). Sur un pont, elle tend une droite entre les culées (25 cm trop haut
au pont d'Orgnon, dont le tablier est en creux). Ici, à chaque station, on ajuste le profil en travers réel (bord gauche, axe,
bord droit) sur les points « sol » et « tablier » qui tombent sur l'enrobé, à ±2,5 m le long de la route ; puis on lisse
le long du parcours, assez peu pour garder les vraies bosses de plus de 5 à 6 m de long.
Le tracé en plan n'est pas touché. L'état d'avant est gardé dans data/processed/chaussee_precise_avant_07c.csv.

Le nuage brut (plusieurs Go) n'est pas dans le dépôt. Le résultat est donc écrit dans data/reference/altitudes_lidar.csv ;
sans le nuage (sur le PC), l'étape relit ce fichier et donne la même route.

    python scripts/07c_altitudes_lidar.py [--essai]
"""
from __future__ import annotations

import csv
import json
import shutil
import sys
from pathlib import Path

import numpy as np
from scipy import sparse
from scipy.sparse.linalg import spsolve
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lidar_brut as lb  # noqa: E402
from acr_geo import OUT  # noqa: E402

F = OUT / "chaussee_precise.csv"
AVANT = OUT / "chaussee_precise_avant_07c.csv"
RELEVE = Path(__file__).resolve().parents[1] / "data" / "reference" / "altitudes_lidar.csv"
FEN, SIG = 2.5, 1.1                 # demi-fenêtre le long de la route, et poids gaussien (m)
LAMBDA_Z, LAMBDA_P = 3.0, 25.0      # lissages : altitude de l'axe (coupe vers 5 m), pentes en travers (vers 9 m)
DEVERS_MAX = 0.16


def whittaker(v, w, lam, ordre=2):
    n = len(v); D = sparse.eye(n, format="csr")
    for _ in range(ordre):
        D = D[1:] - D[:-1]
    return spsolve((sparse.diags(w) + lam * D.T @ D).tocsc(), w * v)


def secousse(z, pas=1.0, v=25.0):
    """Accélération verticale (g) d'un point suivant ce profil à 90 km/h, sur 3 m."""
    d = 3; a = (z[2 * d:] - 2 * z[d:-d] + z[:-2 * d]) / (d * pas) ** 2 * v ** 2 / 9.81
    return float(a.std()), float(np.abs(a).max()), int(np.abs(a).argmax()) + d


def main():
    essai = "--essai" in sys.argv
    with open(F, encoding="utf-8") as f:
        L = list(csv.DictReader(f))
    q = lambda *k: np.array([[float(r[c]) for c in k] for r in L])
    A, G, D = q("x_axe", "y_axe"), q("x_gauche", "y_gauche"), q("x_droite", "y_droite"); pk = q("pk_m")[:, 0]
    za0, zg0, zd0 = q("z_axe", "z_gauche", "z_droite").T
    n = len(pk); lg, ld = np.linalg.norm(G - A, axis=1), np.linalg.norm(D - A, axis=1)
    if not (lb.COULOIR / "xyz.npy").exists():
        return depuis_releve(L, A, lg, ld, essai)
    nr = (D - G) / np.linalg.norm(D - G, axis=1)[:, None]; tg = np.column_stack([-nr[:, 1], nr[:, 0]])
    Z = np.full((n, 3), np.nan); N = np.zeros(n)
    for k in np.arange(pk[0], pk[-1] + 1, 500):
        Q = lb.troncon(k - 20, k + 520); m = np.isin(Q["classe"], (2, 17)); P = Q["xyz"][m]; arbre = cKDTree(P[:, :2])
        I = np.flatnonzero((pk >= k) & (pk < k + 500))
        for i, v in zip(I, arbre.query_ball_point(A[I], 5.2)):
            if len(v) < 6:
                continue
            p = P[v]; e = p[:, :2] - A[i]; u, t = e @ tg[i], e @ nr[i]
            j = (np.abs(u) < FEN) & (t > -lg[i] + 0.12) & (t < ld[i] - 0.12) & (np.abs(p[:, 2] - za0[i]) < 0.9)
            if j.sum() < 8:
                continue
            u, t, z = u[j], t[j], p[j, 2]; a, b = np.clip(-t / lg[i], 0, 1), np.clip(t / ld[i], 0, 1)
            M = np.column_stack([a, 1 - a - b, b, u]); w = np.exp(-0.5 * (u / SIG) ** 2); r = np.zeros(len(z)); x = None
            reg = np.diag([0.02, 0.0, 0.02, 0.5]); cible = np.array([zg0[i], 0, zd0[i], 0.0])       # un côté sans point suit l'ancien dévers
            for _ in range(6):
                h = w / (1 + (r / 0.04) ** 2); MM = M.T * h
                x = np.linalg.solve(MM @ M + reg + 1e-9 * np.eye(4), MM @ z + reg @ cible); r = z - M @ x
            Z[i], N[i] = x[:3], (w / (1 + (r / 0.04) ** 2)).sum()
    ok = np.isfinite(Z[:, 0])
    w = np.clip(N / 8, 0, 1.5) * ok
    za = whittaker(np.where(ok, Z[:, 1], 0), w + 1e-6 * ok, LAMBDA_Z)
    pg = whittaker(np.where(ok, (Z[:, 1] - Z[:, 0]) / lg, 0), w, LAMBDA_P); pd_ = whittaker(np.where(ok, (Z[:, 2] - Z[:, 1]) / ld, 0), w, LAMBDA_P)
    pg, pd_ = np.clip(pg, -DEVERS_MAX, DEVERS_MAX), np.clip(pd_, -DEVERS_MAX, DEVERS_MAX)
    # deux stations très proches (celle de l'arrivée exacte) : même profil, par interpolation
    pres = np.flatnonzero(np.diff(pk) < 0.95)
    for i in pres:
        a, b = max(i - 1, 0), min(i + 2, n - 1)
        for v in (za, pg, pd_):
            v[i:i + 2] = np.interp(pk[i:i + 2], [pk[a], pk[b]], [v[a], v[b]])
    zg, zd = za - pg * lg, za + pd_ * ld
    dz = za - za0
    print(f"{ok.sum()} stations sur {n} lues dans le nuage ; axe déplacé de {np.median(np.abs(dz)) * 100:.1f} cm (médiane), {np.abs(dz).max() * 100:.0f} cm au plus "
          f"(PK {pk[np.abs(dz).argmax()]:.0f}) ; bords : {np.median(np.abs(zg - zg0)) * 100:.1f} et {np.median(np.abs(zd - zd0)) * 100:.1f} cm, "
          f"au plus {np.abs(zg - zg0).max() * 100:.0f} et {np.abs(zd - zd0).max() * 100:.0f} cm")
    for nom, a, b in (("axe", za0, za), ("bord gauche", zg0, zg), ("bord droit", zd0, zd)):
        s0, s1 = secousse(a), secousse(b); print(f"  secousse à 90 km/h, {nom} : {s0[0]:.3f} g (max {s0[1]:.2f}) -> {s1[0]:.3f} g (max {s1[1]:.2f} au PK {pk[s1[2]]:.0f})")
    dev = -(zd - zg) / (lg + ld) * 100 * -1
    pente = np.gradient(za, pk); print(f"  dévers de {-(np.percentile(dev, 99)):.1f} à {-(np.percentile(dev, 1)):.1f} % (1er et 99e centiles) ; pente en long de {pente.min() * 100:.1f} à {pente.max() * 100:.1f} %")
    if essai:
        return
    with open(RELEVE, "w", newline="", encoding="utf-8") as f:
        h = csv.writer(f); h.writerow(["x_axe", "y_axe", "z_axe", "pente_gauche", "pente_droite"])
        h.writerows([round(float(A[i, 0]), 2), round(float(A[i, 1]), 2), round(float(za[i]), 3), round(float(pg[i]), 4), round(float(pd_[i]), 4)] for i in range(n))
    ecrire(L, za, zg, zd, lg, ld)


def depuis_releve(L, A, lg, ld, essai):
    """Sans le nuage brut : altitudes et pentes en travers du relevé livré, lues au point le plus proche de sa ligne."""
    if not RELEVE.exists():
        print("ni nuage LiDAR brut, ni data/reference/altitudes_lidar.csv : altitudes de l'étape 07 gardées"); return
    V = np.loadtxt(RELEVE, delimiter=",", skiprows=1); X = V[:, :2]; _, k = cKDTree(X).query(A)
    k = np.clip(k, 1, len(X) - 2); W = np.empty((len(A), 3)); best = np.full(len(A), np.inf)
    for a in (k - 1, k):                                     # segment d'avant, segment d'après
        s = X[a + 1] - X[a]; u = np.clip(((A - X[a]) * s).sum(1) / np.maximum((s * s).sum(1), 1e-9), 0, 1)
        d = np.linalg.norm(X[a] + u[:, None] * s - A, axis=1); m = d < best; best[m] = d[m]
        W[m] = (V[a, 2:] + u[:, None] * (V[a + 1, 2:] - V[a, 2:]))[m]
    loin = best > 1.5
    if loin.any():
        print(f"ATTENTION : {loin.sum()} stations à plus de 1,5 m du relevé des altitudes : altitudes de l'étape 07 gardées à ces endroits")
    z0 = np.array([[float(r[c]) for c in ("z_axe", "z_gauche", "z_droite")] for r in L])
    za = np.where(loin, z0[:, 0], W[:, 0]); zg = np.where(loin, z0[:, 1], za - W[:, 1] * lg); zd = np.where(loin, z0[:, 2], za + W[:, 2] * ld)
    print(f"altitudes relues dans data/reference/altitudes_lidar.csv (nuage brut absent) ; axe déplacé de {np.abs(za - z0[:, 0]).max() * 100:.0f} cm au plus")
    if not essai:
        ecrire(L, za, zg, zd, lg, ld)


def ecrire(L, za, zg, zd, lg, ld):
    shutil.copyfile(F, AVANT)
    for i, r in enumerate(L):
        r["z_axe"], r["z_gauche"], r["z_droite"] = (round(float(v), 3) for v in (za[i], zg[i], zd[i]))
        r["devers_pct"] = round(float(-(zd[i] - zg[i]) / (lg[i] + ld[i]) * 100), 1)                  # > 0 : bord droit plus bas
    import ponts                                                    # bords collés aux murs des ponts (data/reference/ponts.json)
    n = ponts.coller_bords(L)
    if n:
        print(f"bords collés aux murs des ponts : {n} rangs")
    with open(F, "w", newline="", encoding="utf-8") as f:
        h = csv.DictWriter(f, fieldnames=list(L[0])); h.writeheader(); h.writerows(L)
    print("écrit : data/processed/chaussee_precise.csv")


if __name__ == "__main__":
    main()
