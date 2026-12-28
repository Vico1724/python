"""Le feuillage posé près de la route contre le nuage laser, cube par cube (28/12/2026).

    python scripts/outils/controle_feuillage.py            # tableau par distance au bord et par hauteur au-dessus de la route (30 s, cloud seulement)

Deux ensembles de cubes de 50 cm dans le couloir de 12 m de part et d'autre de la chaussée :
  - le nuage LiDAR brut (points de végétation à plus de 50 cm du sol, vol de juin 2021, feuilles sorties) ;
  - les modèles posés par 10b (data/processed/arbres.csv et arbustes.csv.gz) : profil de révolution du modèle, à son échelle, penché.
« vu » : part des cubes du laser que nos modèles couvrent (à 50 cm près) ; « juste » : part des cubes de nos modèles où le laser a vu
une plante (à 1 m près : le laser d'avion voit mal le bas et le dedans des houppiers).
"""
from __future__ import annotations

import csv
import gzip
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import lidar_brut as lb  # noqa: E402
import plantes_du_bord as pb  # noqa: E402
import vegetation_lidar as vl  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
PAS, LARGE, BAS, ETAGES = 0.5, 12.0, -12.0, 68             # cube, couloir de part et d'autre, étage le plus bas (m sous la route), nombre d'étages


def couloir():
    """Colonnes de 50 cm du couloir : indices (i, j), PK final, écart, distance au bord, altitude de la route, altitude du sol."""
    B = pb.bords(); A = B[1]["axe"]; ij = set()
    k = int(np.ceil((LARGE + 5) / PAS)); g = np.arange(-k, k + 1); G = np.array([(a, b) for a in g for b in g if np.hypot(a, b) <= k])
    C = np.unique(np.floor((A[::4, :2] - [lb.X0, lb.Y0]) / PAS).astype(int), axis=0)
    for c in np.array_split(C, max(1, len(C) // 200)):
        ij.update(map(tuple, np.unique((c[:, None] + G[None]).reshape(-1, 2), axis=0)))
    I = np.array(sorted(ij)); xy = (I + 0.5) * PAS + [lb.X0, lb.Y0]; pk, t, b, zr = pb.au_bord(xy, B); g = (b < LARGE) & (pk > -60) & (pk < 6170)
    return I[g], pk[g], t[g], b[g], zr[g], xy[g]


def cubes_laser(I, zs, zr):
    """Tableau (colonnes, étages) des cubes touchés par la végétation à plus de 50 cm du sol ; étage 0 : BAS sous la route."""
    lo = I.min(0); W = _rangs(I, lo, I.max(0) - lo + 1); T, A = vl._table(); C = np.zeros((len(I), ETAGES), bool)
    for u, (a, c) in T.items():
        P = np.asarray(A["xyz"][a:a + c]); P = P[np.isin(np.asarray(A["classe"][a:a + c]), (3, 4, 5))]; q = np.floor(P[:, :2] / PAS).astype(int) - lo; g = (q >= 0).all(1) & (q < W.shape).all(1); P, q = P[g], q[g]
        r = W[q[:, 0], q[:, 1]]; g = r >= 0; r, z = r[g], P[g, 2]; h = z - zs[r]; e = np.floor((z - zr[r] - BAS) / PAS).astype(int); g = (h > 0.5) & (h < 38) & (e >= 0) & (e < ETAGES); C[r[g], e[g]] = True
    return C


def cubes_poses(R, I, zs, zr, xy):
    """Cubes couverts par des modèles : R = liste de (x, y, z du pied, maillage, échelle, lacet °, tangage °)."""
    F = pb.formes(); lo = I.min(0); W = _rangs(I, lo, I.max(0) - lo + 1); C = np.zeros((len(I), ETAGES), bool)
    for x, y, z, m, s, lac, tan in R:
        _, hm, prof, _, _ = F[m]; H, rm = hm * s, prof.max() * s; a = np.radians(-tan); d = np.array([np.cos(np.radians(lac)), -np.sin(np.radians(lac))])                        # la cime part vers le lacet (Y d'Unreal = sud)
        u = np.array([d[0] * np.sin(a), d[1] * np.sin(a), np.cos(a)]); c = np.array([x, y]) + u[:2] * H / 2; e = rm + abs(np.sin(a)) * H / 2
        i0 = np.maximum(np.floor((c - e - [lb.X0, lb.Y0]) / PAS).astype(int) - lo, 0); i1 = np.minimum(np.floor((c + e - [lb.X0, lb.Y0]) / PAS).astype(int) - lo + 1, W.shape)
        if (i1 <= i0).any():
            continue
        r = W[i0[0]:i1[0], i0[1]:i1[1]].ravel(); r = r[r >= 0]
        if not len(r):
            continue
        n0, n1 = int(max(np.floor((z - zr[r].max() - BAS) / PAS), 0)), int(min(np.ceil((z + H - zr[r].min() - BAS) / PAS) + 1, ETAGES))
        if n1 <= n0:
            continue
        nz = np.arange(n0, n1); Z = zr[r][:, None] + BAS + (nz[None] + 0.5) * PAS - z; X = xy[r] - [x, y]; v = X[:, None, 0] * u[0] + X[:, None, 1] * u[1] + Z * u[2]; q = np.sqrt(np.maximum((X ** 2).sum(1)[:, None] + Z ** 2 - v ** 2, 0))
        g = (v > 0) & (v < H) & (q <= prof[np.clip((v / H * 10).astype(int), 0, 9)] * s) & (Z + z - zs[r][:, None] > 0.5); a_, b_ = np.nonzero(g); C[r[a_], nz[b_]] = True
    return C


def _rangs(I, lo, forme):
    W = np.full(forme, -1, np.int32); W[I[:, 0] - lo[0], I[:, 1] - lo[1]] = np.arange(len(I)); return W


def poses(jusqua=LARGE + 8):
    L = [r for r in csv.DictReader(open(ROOT / "data/processed/arbres.csv", encoding="utf-8")) if r["bord_m"] and float(r["bord_m"]) < jusqua and r["maillage"] and r["maillage"] != "aucun"]
    L += [r | {"rehausse_m": r.get("rehausse_m") or 0} for r in csv.DictReader(gzip.open(ROOT / "data/processed/arbustes.csv.gz", "rt", encoding="utf-8")) if r.get("bord_m") and float(r["bord_m"]) < jusqua and r.get("maillage")]
    R = []
    for r in L:
        lac, tan, h = np.radians(float(r["lacet_deg"] or 0)), np.radians(-float(r["tangage_deg"] or 0)), float(r["rehausse_m"] or 0)                                # pied du modèle : sur l'axe penché, plus le décalage du houppier
        R.append((float(r["x_l93"]) + h * np.sin(tan) * np.cos(lac) + float(r.get("decale_x_m") or 0), float(r["y_l93"]) - h * np.sin(tan) * np.sin(lac) + float(r.get("decale_y_m") or 0), float(r["z_sol_m"]) + h * np.cos(tan),
                  r["maillage"].rsplit("/", 1)[1], float(r["echelle"]), float(r["lacet_deg"] or 0), float(r["tangage_deg"] or 0)))
    return R


def gonfler(C, I, k, haut=1):
    """Cubes voisins ajoutés (k colonnes autour, `haut` étages au-dessus et au-dessous)."""
    lo = I.min(0) - k; W = _rangs(I, lo, I.max(0) - lo + 1 + 2 * k); q = I - lo; O = C.copy()
    for e in range(1, haut + 1):
        O[:, e:] |= C[:, :-e]; O[:, :-e] |= C[:, e:]
    D = O.copy()
    for a in range(-k, k + 1):
        for b in range(-k, k + 1):
            if a or b:
                n = W[q[:, 0] + a, q[:, 1] + b]; g = np.flatnonzero(n >= 0); D[g] |= O[n[g]]
    return D


def tableau(L, M, I, b, dire=print):
    L1, M1 = gonfler(L, I, 2), gonfler(M, I, 1); h = BAS + (np.arange(ETAGES) + 0.5) * PAS; T = {}; dire("distance au bord   hauteur/route     cubes laser   vu     cubes posés  juste   posé/laser")
    for b0, b1, nb in ((-9, 0, "sur la route"), (0, 2, "0 à 2 m"), (2, 5, "2 à 5 m"), (5, 12, "5 à 12 m")):
        g = np.flatnonzero((b >= b0) & (b < b1))
        for h0, h1 in ((0.5, 2), (2, 4), (4, 6), (6, 9), (9, 14), (14, 22)):
            e = np.flatnonzero((h >= h0) & (h < h1)); e0, e1 = e[0], e[-1] + 1; l, m = L[g, e0:e1], M[g, e0:e1]; nl, nm = int(l.sum()), int(m.sum()); vu, ju = float((l & M1[g, e0:e1]).sum() / max(nl, 1)), float((m & L1[g, e0:e1]).sum() / max(nm, 1))
            T[(nb, h0)] = (nl, vu, nm, ju); dire(f"{nb:14s} {h0:5.1f} à {h1:4.1f} m {nl:12d}  {vu:5.0%} {nm:13d}  {ju:5.0%} {nm / max(nl, 1):8.2f}")
    return T


def scene():
    """Couloir et nuage, gardés dans un fichier hors dépôt : (I, pk, t, b, zr, zs, xy, L)."""
    f = lb.LIDAR / "feuillage_couloir.npz"
    if f.exists():
        d = np.load(f); return tuple(d[k] for k in ("I", "pk", "t", "b", "zr", "zs", "xy", "L"))
    import rasterio
    I, pk, t, b, zr, xy = couloir()
    with rasterio.open(ROOT / "data/raw/mnt_lidarhd_50cm.tif") as r:
        Z = r.read(1); T = ~r.transform
    c, l = T * (xy[:, 0], xy[:, 1]); zs = Z[np.clip(np.floor(l).astype(int), 0, Z.shape[0] - 1), np.clip(np.floor(c).astype(int), 0, Z.shape[1] - 1)].astype(float); L = cubes_laser(I, zs, zr)
    np.savez(f, I=I, pk=pk, t=t, b=b, zr=zr, zs=zs, xy=xy, L=L); return I, pk, t, b, zr, zs, xy, L


def main():
    t0 = time.time(); I, pk, t, b, zr, zs, xy, L = scene(); print(f"{len(I)} colonnes, {int(L.sum())} cubes au laser, {time.time() - t0:.0f} s"); R = poses(); M = cubes_poses(R, I, zs, zr, xy); print(f"{len(R)} modèles, {int(M.sum())} cubes posés, {time.time() - t0:.0f} s")
    tableau(L, M, I, b); print(f"{time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
