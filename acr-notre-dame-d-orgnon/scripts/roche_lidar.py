"""Talus et parois de roche du bord de route, tirés du nuage LiDAR brut et des photos 360° (27/12/2026).

    python scripts/roche_lidar.py            # -> data/reference/roche_lidar.npz et roche_lidar.json (environ 1 min)

Demande du directeur : de la roche seulement là où les photos la montrent, au relief du nuage brut (le MNT à 50 cm rabote les
parois), à la teinte des photos. Méthode :
  - sol du nuage brut (classe 2, une vingtaine de points par m²) lissé à 16 cm, lu sur une grille de 25 cm ;
  - part et hauteur de roche nue lues sur chaque photo (data/reference/releve_bords), des deux côtés, interpolées le long de la route ;
  - dans chaque tranche de route, la roche va aux mailles les plus raides et les plus accidentées, jusqu'à la part lue sur la photo ;
  - teinte : couleur de la roche sur la photo, rapportée à celle de l'enrobé de la même photo (même lumière).
Le nuage et les photos ne sont pas dans le dépôt : le résultat, petit, y est gardé, et scripts/paquet_roche.py s'en sert seul.
"""
from __future__ import annotations

import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
REF = Path(__file__).resolve().parents[1] / "data" / "reference"
FIN, PAS, SIGMA = 0.125, 0.25, 0.16               # m : grille de calcul, grille gardée, lissage
PORTEE = 15.0                                     # m au-delà du bord de l'enrobé
LOT = 240.0                                       # m de route par lot


def releves():
    """Relevés photo triés : pk de relevé et, par côté, roche (0..1), hauteur, largeur d'accotement, genre de ce qui suit."""
    P, vus = [], set()
    for f in sorted((REF / "releve_bords").glob("bords_*.json")):
        P += json.loads(f.read_text(encoding="utf-8"))
    P = [e for e in sorted(P, key=lambda e: e["pk"]) if not (e["photo"] in vus or vus.add(e["photo"]))]; n = lambda v: float(v or 0)  # noqa: E731
    R = {"pk": np.array([e["pk"] for e in P], float), "photo": [e["photo"] for e in P]}
    for c in "gd":
        R[c] = {"roche": np.array([n(e[c].get("roche")) / 100 for e in P]), "h": np.array([n(e[c].get("hroche")) for e in P]), "larg": np.array([min(n(e[c].get("larg")), 6.0) for e in P]),
                "apres": np.array([e[c].get("apres") or "" for e in P])}
    return R


def lot(a):
    """Un lot de route : nœuds de la grille de 25 cm classés « roche », avec leur altitude."""
    import lidar_brut as lb
    import pk_releve
    from scipy.ndimage import gaussian_filter, label, binary_closing, binary_opening
    from scipy.spatial import cKDTree
    b = a + LOT; D = lb.troncon(a - 25, b + 25); k = np.isin(D["classe"], (2, 17)); X = D["xyz"][k]; del D
    s, t = lb.repere_route(X[:, :2]); ok = np.abs(t) < PORTEE + 6; X, s, t = X[ok], s[ok], t[ok]; o = np.floor(X[:, :2].min(0)) - 1; n = np.ceil((X[:, :2].max(0) + 1 - o) / FIN).astype(int) + 1
    i = np.rint((X[:, :2] - o) / FIN).astype(int); z0 = float(np.median(X[:, 2])); S, C = np.zeros(n, np.float32), np.zeros(n, np.float32); np.add.at(S, (i[:, 0], i[:, 1]), X[:, 2] - z0); np.add.at(C, (i[:, 0], i[:, 1]), 1.0)
    S2, C2 = gaussian_filter(S, 3 * SIGMA / FIN), gaussian_filter(C, 3 * SIGMA / FIN); S, C = gaussian_filter(S, SIGMA / FIN), gaussian_filter(C, SIGMA / FIN); w = np.clip(C / 0.06, 0, 1); z = w * S / np.maximum(C, 1e-6) + (1 - w) * S2 / np.maximum(C2, 1e-6)
    q = round(PAS / FIN); o2 = o; Z = z[::q, ::q]; vide = C2[::q, ::q] < 0.004; ii, jj = np.nonzero(~vide); xy = np.column_stack([o2[0] + ii * PAS, o2[1] + jj * PAS]); s, t = lb.repere_route(xy)
    gx, gy = np.gradient(gaussian_filter(Z, 1.0), PAS); pente = np.degrees(np.arctan(np.hypot(gx, gy))); lisse = gaussian_filter(Z, 3.0); rugueux = np.sqrt(gaussian_filter((Z - lisse) ** 2, 2.0))
    # bords de l'enrobé (relevés, PK de relevé) et altitude de la route
    R = releves(); zr = pk_releve.z_route(s, de="releve") - z0; h = Z[ii, jj] - zr; rng = np.random.default_rng(int(a) + 5000)
    tb = bord(s, t); d = np.abs(t) - tb; F = np.zeros(len(s), bool); sc = pente[ii, jj] + 60.0 * np.clip(rugueux[ii, jj], 0, 0.25)
    m = gaussian_filter(rng.normal(size=Z.shape), 3.0); m /= m.std(); sc = sc + 4.0 * m[ii, jj]
    for c in "gd":
        L = R[c]; ro = np.interp(s, R["pk"], np.where(np.isin(L["apres"], ("paroi",)), np.maximum(L["roche"], 0.6), L["roche"])); H = np.interp(s, R["pk"], np.maximum(L["h"], 0.4)); la = np.interp(s, R["pk"], L["larg"])
        cote = (t < 0) if c == "g" else (t > 0); zone = cote & (d > np.maximum(0.5 * la, 0.15)) & (d < PORTEE) & (h < H + 0.6) & (h > -0.6) & (ro > 0.08) & (s >= a - 8) & (s < b + 8)
        if not zone.any():
            continue
        # le talus s'arrête à sa crête : première rupture de pente (moins de 22°) passé 60 % de la hauteur lue sur la photo ; au-dessus, la
        # pente boisée reprend souvent, mais ce n'est plus la roche vue sur la photo
        bt = np.floor(d[zone] / 0.5).astype(int); bs = np.floor(s[zone] / 2.0).astype(int); bs0 = bs.min(); prof = np.full((bs.max() - bs0 + 1, int(PORTEE / 0.5) + 1), np.nan); clef = (bs - bs0) * prof.shape[1] + bt
        ordre = np.argsort(clef, kind="stable"); u_, deb = np.unique(clef[ordre], return_index=True); hz = h[zone][ordre]
        for k_, grp in zip(u_, np.split(hz, deb[1:])):
            prof[k_ // prof.shape[1], k_ % prof.shape[1]] = np.median(grp)
        fin = np.full(len(prof), PORTEE); Hs = np.interp((np.arange(len(prof)) + bs0) * 2.0 + 1.0, R["pk"], np.maximum(L["h"], 0.4))
        for u_ in range(len(prof)):
            lig = prof[u_]; bons = np.flatnonzero(np.isfinite(lig))
            for x0, x1 in zip(bons[:-1], bons[1:]):
                if lig[x0] >= 0.6 * Hs[u_] and (lig[x1] - lig[x0]) / (0.5 * (x1 - x0)) < 0.40:
                    fin[u_] = 0.5 * x0 + 0.5; break
        fin = np.minimum(fin, np.maximum(np.roll(fin, 1), np.roll(fin, -1)) + 0.5); idx = np.flatnonzero(zone); zone[idx[d[idx] > fin[bs - bs0] + 0.25 * m[ii[idx], jj[idx]]]] = False
        if not zone.any():
            continue
        K = np.flatnonzero(zone); aire = 1.0 / np.cos(np.radians(np.minimum(pente[ii[K], jj[K]], 80))); bi = np.floor(s[K] / 2.0).astype(int)
        for u in np.unique(bi):
            v = np.abs(s[K] - (2.0 * u + 1.0)) < 6.0; o_ = np.argsort(-sc[K][v]); cum = np.cumsum(aire[v][o_]) / aire[v].sum(); r = float(np.interp(2.0 * u + 1.0, R["pk"], L["roche"])); r = max(r, 0.6) if (L["apres"][np.abs(R["pk"] - (2.0 * u + 1.0)).argmin()] == "paroi") else r
            seuil = sc[K][v][o_][min(np.searchsorted(cum, r), len(o_) - 1)]; F[K[bi == u]] = sc[K[bi == u]] >= max(seuil, 24.0)
    G = np.zeros(Z.shape, bool); G[ii[F], jj[F]] = True; G = binary_opening(binary_closing(G, iterations=2), iterations=1); lab, nl = label(G)
    if nl:
        T = np.bincount(lab.ravel()); G &= T[lab] * PAS * PAS > 0.6
    iG = G[ii, jj] & (s >= a) & (s < b); return np.column_stack([xy[iG], Z[ii[iG], jj[iG]] + z0]), s[iG], t[iG], pente[ii[iG], jj[iG]]


_B = None


def bord(s, t):
    """Écart à l'axe de relevé du bord de l'enrobé, du côté de t (m, > 0), d'après la chaussée finale."""
    global _B
    if _B is None:
        import csv
        import lidar_brut as lb
        with open(REF.parents[0] / "processed" / "chaussee_precise.csv", encoding="utf-8") as f:
            r = list(csv.DictReader(f))
        _B = []
        for c in ("gauche", "droite"):
            q = np.array([[float(v[f"x_{c}"]), float(v[f"y_{c}"])] for v in r]); s_, t_ = lb.repere_route(q); o = np.argsort(s_); _B.append((s_[o], np.abs(t_[o])))
    return np.where(t < 0, np.interp(s, *_B[0]), np.interp(s, *_B[1]))


def main():
    import pk_releve
    t0 = time.time(); R = releves(); A = np.arange(np.floor(R["pk"][0] / LOT) * LOT, R["pk"][-1] + 1, LOT)
    with ProcessPoolExecutor(3) as ex:
        L = list(ex.map(lot, A))
    P = np.vstack([l[0] for l in L]); s, t, pente = (np.concatenate([l[k] for l in L]) for k in (1, 2, 3))
    ij = np.rint(P[:, :2] / PAS).astype(np.int64); o = ij.min(0); u, i = np.unique((ij[:, 0] - o[0]) * 1000000 + ij[:, 1] - o[1], return_index=True); P, s, t, pente, ij = P[i], s[i], t[i], pente[i], ij[i]
    np.savez_compressed(REF / "roche_lidar.npz", origine=o * PAS, pas=PAS, i=(ij[:, 0] - o[0]).astype(np.uint16), j=(ij[:, 1] - o[1]).astype(np.uint16), z_cm=np.rint((P[:, 2] - 200.0) * 100).astype(np.uint16), t_cm=np.rint(t * 100).astype(np.int16),
                        s_dm=np.rint((s + 200) * 10).astype(np.uint16))
    J = {"description": "mailles de roche nue du bord de route (25 cm), altitude du nuage LiDAR brut ; scripts/roche_lidar.py", "mailles": len(P), "surface_en_plan_m2": round(len(P) * PAS * PAS), "surface_de_paroi_m2": round(float((1 / np.cos(np.radians(np.minimum(pente, 80)))).sum()) * PAS * PAS),
         "pente_mediane_deg": round(float(np.median(pente)), 1), "gauche": int((t < 0).sum()), "droite": int((t > 0).sum())}
    (REF / "roche_lidar.json").write_text(json.dumps(J, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n"); print(json.dumps(J, ensure_ascii=False)); print(f"{time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
