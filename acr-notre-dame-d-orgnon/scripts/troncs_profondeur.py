"""Troncs du bord de la route, mesurés sur les cartes de profondeur des photos 360° (29/12/2026).

Pourquoi : voir profondeur_photos.py. Dans une rangée de gros pins, la triangulation mélangeait les troncs entre eux (0,5 à 1 m d'erreur) et leur
largeur, lue sur deux bords flous, était moitié trop faible. Ici chaque photo donne la DISTANCE de chaque tronc, pas seulement sa direction.

Méthode :
  1. échelle de chaque vue : la profondeur du réseau (inverse de la distance, à deux nombres près) est calée sur le sol laser visible ;
  2. un tronc est une bande presque verticale, plus proche que ce qu'elle a de chaque côté, de 5 cm à 1,2 m de large, sur 80 cm de haut au moins ;
  3. son pied touche le sol laser : seconde mesure de la distance ;
  4. les photos se suivent tous les 5 m : les bandes qui désignent le même point du sol, avec la même grosseur, sont le même tronc ; sa place
     vient surtout des directions (0,3 degré près), les distances disent quelles directions vont ensemble. Un point que d'autres photos voient
     libre (elles voient plus loin à travers) n'a pas de tronc.

  python scripts/troncs_profondeur.py vues [processus]     # bandes de chaque vue (cloud seulement), écrit hors du dépôt
  python scripts/troncs_profondeur.py reunir [processus]   # troncs réunis d'une photo à l'autre (hors du dépôt), et échelle de chaque vue
  python scripts/troncs_profondeur.py fondre               # avec les anciens relevés -> data/reference/troncs_profondeur.csv, lu par troncs_photos.troncs()
"""
from __future__ import annotations

import csv
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent)); sys.path.insert(0, str(Path(__file__).resolve().parent / "outils"))
import profondeur_photos as pp  # noqa: E402

REF = Path(__file__).resolve().parents[1] / "data" / "reference"; SORTIE = REF / "troncs_profondeur.csv"; TRAVAIL = Path("/home/user/donnees/journaux/troncs"); BANDES = TRAVAIL / "bandes.npz"; BRUTS = TRAVAIL / "troncs_profondeur.npz"; ECHELLES = TRAVAIL / "echelles.npz"; VIDES = REF / "troncs_releves_vides.csv"
_Z = 1.0 * 1.045 ** np.arange(0, 86); PAS_V = 2


def sol(i, c, pas=6, u=None, v=None):
    """Profondeur (le long de l'axe) du sol laser pour une grille de pixels, ou pour les pixels (u, v)."""
    import chaussee_photos as cp
    C = cp.poses()[2][i]; mnt = cp._mnt(); R = pp.rayons(pp.cap(i, c)); R = R[pas // 2::pas, pas // 2::pas] if u is None else R[np.clip(np.round(v).astype(int), 0, pp.H - 1), np.clip(np.round(u).astype(int), 0, pp.W - 1)]
    P = C + R[..., None, :] * _Z[:, None]; h = P[..., 2] - mnt(P[..., 0].ravel(), P[..., 1].ravel()).reshape(P.shape[:-1]); h = np.where(np.isfinite(h), h, 1.0); b = h <= 0; k = b.argmax(-1); ok = b.any(-1) & (k > 0); k = np.maximum(k, 1)
    a, e = np.take_along_axis(h, k[..., None] - 1, -1)[..., 0], np.take_along_axis(h, k[..., None], -1)[..., 0]; f = np.clip(a / np.where(a - e > 1e-6, a - e, 1), 0, 1); return np.where(ok, _Z[k - 1] * (_Z[k] / _Z[k - 1]) ** f, np.nan)


_BORDS = {}


def _bord(i, c):
    """Distance (m) de l'appareil au bord de l'enrobé, du côté regardé."""
    if not _BORDS:
        import chaussee_photos as cp
        import plantes_du_bord as pb
        P = cp.poses()[2][:, :2]; B = pb.bords(); pk, tt, _, _ = pb.au_bord(P, B); k = np.clip(np.searchsorted(B[0], pk), 0, len(B[0]) - 1); _BORDS.update({x: np.hypot(*(B[1][n][k, :2] - P).T) for x, n in (("g", "gauche"), ("d", "droite"))})
    return float(_BORDS[c][i])


RHO, S_RHO = 0.035, 0.018                                                              # décalage du réseau, en part de l'échelle : mesuré sur 67 vues au sol bien dégagé


def caler(i, c, D):
    """(a, b, part) : D = a / profondeur + b sur le sol visible. Le sol nu donne partout le même a : un pic serré. Ce qui est devant lui (plantes, voiture
    croisée, capot) donne des valeurs plus grandes et étalées : on prend le premier pic net. Le décalage b, presque constant, est tenu près de sa valeur habituelle."""
    from scipy.ndimage import gaussian_filter1d
    Z = sol(i, c); d = D[3::6, 3::6]; ok = np.isfinite(Z) & (Z < 25) & (d > 0.02); x, y = 1 / Z[ok], d[ok]
    if ok.sum() < 200:
        return None
    n = np.digitize(x, np.arange(0.04, 0.9, 0.04)); w = 1 / np.bincount(n)[n]; w = w * np.where(x > 1 / (_bord(i, c) + 0.3), 1.0, 0.5); w /= w.sum(); mieux = None
    for rho in np.arange(-0.01, 0.0901, 0.01):
        v = np.log(y / (x + rho)); g = gaussian_filter1d(np.histogram(v, np.arange(0.0, 5.0, 0.01), weights=w)[0], 3.0); m = np.flatnonzero((g[1:-1] >= g[:-2]) & (g[1:-1] > g[2:]) & (g[1:-1] > 0.55 * g.max())) + 1; k = int(m[0]) if len(m) else int(g.argmax()); note = float(g[k] / 0.0133) - 0.09 * ((rho - RHO) / S_RHO) ** 2
        if mieux is None or note > mieux[0]:
            p = np.abs(v - (k + 0.5) * 0.01) < 0.06; o = np.argsort(v[p]); q = np.cumsum(w[p][o]); mieux = (note, float(np.exp(v[p][o][np.searchsorted(q, 0.5 * q[-1])])), rho, float(w[p].sum()))
    return mieux[1], mieux[1] * mieux[2], mieux[3]


def bandes(i, c):
    """Troncs possibles d'une vue : liste de dictionnaires (pied, direction, distance, grosseur, pente, hauteurs vues, netteté)."""
    import chaussee_photos as cp
    f = pp.SORTIE / f"{i:04d}_{c}.npy"
    if not f.exists():
        return []
    D = np.load(f).astype(np.float32); k = caler(i, c, D)
    if k is None or k[0] <= 0.5:
        return []
    a, b, _ = k; E = np.maximum(D - b, a / 80); L = np.log(E); C = cp.poses()[2][i]; R = pp.rayons(pp.cap(i, c)); mnt = cp._mnt(); W = pp.W
    G = L[:, 3:] - L[:, :-3]                                                          # saut entre les colonnes u et u + 3, au milieu : u + 1,5
    suites, ouvertes = [], []
    for v in range(pp.H - 1, -1, -PAS_V):
        g = G[v]; m = np.abs(g); pic = np.flatnonzero((m[1:-1] >= m[:-2]) & (m[1:-1] > m[2:]) & (m[1:-1] > 0.05)) + 1; pic = [int(p) for p in pic]
        if len(pic) > 1:                                                              # un bord flou fait deux pics voisins : le plus fort reste
            q = [pic[0]]
            for p in pic[1:]:
                if p - q[-1] <= 2 and g[p] * g[q[-1]] > 0:
                    q[-1] = p if m[p] > m[q[-1]] else q[-1]
                else:
                    q.append(p)
            pic = q
        runs = []
        for p, q in zip(pic[:-1], pic[1:]):
            if g[p] > 0 and g[q] < 0 and 3 <= q - p <= 260:
                l = L[v, p + 3:q + 1]
                if len(l) and (np.ptp(l) < 0.14 or np.subtract(*np.percentile(l, (88, 12))) < 0.15):
                    e = float(np.median(l)); z = a / np.exp(e); u = 0.5 * (p + q) + 1.5; ct = 1 / np.sqrt(1 + ((u + 0.5 - W / 2) / pp.F) ** 2); w = (q - p) * z * ct / pp.F
                    if 0.035 < w < 1.5:
                        runs.append([u, q - p, e, w, min(g[p], -g[q])])
        neuf = []; libres = set(range(len(runs)))
        for s in ouvertes:
            u0, l0, e0 = s[-1][1], s[-1][2], s[-1][3]; best = None
            for j in libres:
                r = runs[j]
                if abs(r[0] - u0) < 0.35 * max(l0, r[1]) + 2 and abs(r[2] - e0) < 0.08 and 0.55 < r[1] / l0 < 1.8:
                    d = abs(r[0] - u0) + 40 * abs(r[2] - e0)
                    if best is None or d < best[0]:
                        best = (d, j)
            if best is not None:
                libres.discard(best[1]); s.append([v, *runs[best[1]]]); neuf.append(s)
            elif s[-1][0] - v <= 14 * PAS_V:                                          # feuilles devant, sur quelques lignes : on attend la suite
                neuf.append(s)
            else:
                suites.append(s)
        ouvertes = neuf + [[[v, *runs[j]]] for j in libres]
    out = []
    for s in suites + ouvertes:
        if len(s) < 14:
            continue
        S = np.array(s); v, u, l, e, w, net = S.T; z = a / np.exp(e); r = R[np.clip(v.astype(int), 0, pp.H - 1), np.clip(np.round(u).astype(int), 0, W - 1)]; hz = np.hypot(r[:, 0], r[:, 1])[:, None]; P = C + r * z[:, None]; P[:, :2] += r[:, :2] / hz * (w[:, None] / 2); h = P[:, 2] - mnt(P[:, 0], P[:, 1])
        bas = (h > -0.4) & (h < 3.2)
        if not np.isfinite(h).all() or np.ptp(h) < 0.8 or h.min() > 3.0 or h.max() < 1.0:
            continue
        if bas.sum() < 10:                                                            # pied caché par un buisson : on prolonge ce qui se voit au-dessus
            bas = h < h.min() + 3.0
        zm = float(np.median(z[bas])); long = np.ptp(h[bas]); A = np.column_stack([np.ones(bas.sum()), h[bas]]); pu = np.linalg.lstsq(A, u[bas], rcond=None)[0]; reste = float(np.std(u[bas] - A @ pu) * zm / pp.F); pente = float(pu[1] * zm / pp.F)
        if abs(pente) > 1.2 or reste > 0.25 or long < 0.6:
            continue
        pb_ = h < min(h.min() + 1.3, 2.2)                                              # tronc en S : le pied se lit sur le bas du fût
        if h.min() < 0.9 and pb_.sum() >= 8 and np.ptp(h[pb_]) > 0.6:
            q2 = np.linalg.lstsq(np.column_stack([np.ones(pb_.sum()), h[pb_]]), u[pb_], rcond=None)[0]; pu = np.array([q2[0], pu[1]])
        haut = (h > 0.7) & (h < 2.2); D13 = float(np.median(w[haut])) if haut.sum() >= 6 else float(np.median(w[bas])); vb = float(v.max()); ub = float(u[v.argmax()]); zs = float(sol(i, c, u=np.array([ub]), v=np.array([min(vb + 2, pp.H - 1)]))[0]); u0 = float(pu[0]); az = np.arctan2(u0 + 0.5 - W / 2, pp.F) + np.radians(pp.cap(i, c))
        ct = float(np.cos(np.arctan2(u0 + 0.5 - W / 2, pp.F))); q = next((o for o in out if abs(o["u0"] - u0) < 0.6 * D13 * pp.F / zm + 3 and abs(o["z"] / zm - 1) < 0.12), None)
        if q is not None:                                                             # la même bande, coupée par une branche : la plus longue reste
            if q["n"] >= bas.sum():
                continue
            out.remove(q)
        out.append({"photo": i, "cote": c, "az": float(az), "cos": ct, "z": zm, "z_sol": zs, "diam": D13, "pente": pente, "h0": float(h.min()), "h1": float(h.max()), "n": int(bas.sum()), "net": float(np.median(net[bas])), "reste": reste, "u0": u0, "u1": float(pu[0] + 2 * pu[1])})
    return out


def _lot(L):
    return [b for i, c in L for b in bandes(i, c)]


def vues(fils=3, quoi=None):
    import multiprocessing as mp
    from concurrent.futures import ProcessPoolExecutor
    import chaussee_photos as cp
    t = time.time(); L = quoi or [(i, c) for i in range(len(cp.poses()[0])) for c in pp.COTES]; lots = [L[k:k + 30] for k in range(0, len(L), 30)]
    with ProcessPoolExecutor(fils, mp_context=mp.get_context("spawn")) as ex:
        R = [b for l in ex.map(_lot, lots) for b in l]
    cles = [k for k in R[0] if k != "cote"]; np.savez(BANDES, cote=np.array([r["cote"] for r in R]), **{k: np.array([r[k] for r in R]) for k in cles}); print(len(R), "bandes sur", len(L), "vues,", round(time.time() - t), "s")


# ---------------------------------------------------------------- troncs réunis d'une photo à l'autre
PRUDENCE = 0.34                                                                         # penchant : (bruit 0,07 / penchant habituel 0,12)² ; vers la route ou à l'opposé, deux photos voisines le voient mal
SIGMA_AZ = np.radians(0.5)                                                              # direction d'une bande
RHOS = np.arange(-0.04, 0.1301, 0.01)                                                   # décalages essayés pour chaque vue


def _decalages(vue, ph, xb, ld0, B, O, D, rs):
    """Décalage de chaque vue (rho : D / a = 1 / profondeur + rho). Le sol proche donne bien l'échelle a, mais pas le décalage, qui fausse les distances au-delà
    de 5 m (jusqu'à 1,5 fois). Les troncs le donnent : deux photos qui se suivent doivent placer les mêmes troncs au même endroit. Chaque paire de bandes
    qui peut être un même tronc vote pour un couple de décalages ; la suite de décalages la mieux votée le long de la route est cherchée d'un coup."""
    out = {}; k = lambda x: np.exp(-0.5 * x ** 2)
    for cote in (0, 1):
        V = np.unique(vue[vue % 2 == cote])
        if not len(V):
            continue
        N, R = len(V), len(RHOS); U = np.tile(-0.12 * ((RHOS - 0.03) / 0.03) ** 2, (N, 1)); I = [np.flatnonzero(vue == v) for v in V]
        for n, m in enumerate(I):                                                      # pied posé sur le sol laser
            for b in m[np.isfinite(rs[m]) & (B["h0"][m] < 0.4)]:
                U[n] += 0.35 * k((xb[b] - 1 / (rs[b] * B["cos"][b]) - RHOS) / (0.10 / (rs[b] * B["cos"][b])))

        def vote(n, m):
            S = np.zeros((R, R))
            if m >= N or V[m] - V[n] > 6:
                return S
            for a in I[n]:
                best = np.zeros((R, R))
                for b in I[m]:
                    det = D[a, 0] * -D[b, 1] + D[b, 0] * D[a, 1]
                    if abs(det) < 0.12:
                        continue
                    w = O[b] - O[a]; ta = (w[0] * -D[b, 1] + D[b, 0] * w[1]) / det; tb = (D[a, 0] * w[1] - D[a, 1] * w[0]) / det
                    if not (1.5 < ta < 14 and 1.5 < tb < 14):
                        continue
                    za, zb = ta * B["cos"][a], tb * B["cos"][b]; za -= 0.5 * np.exp(ld0[a]) * za; zb -= 0.5 * np.exp(ld0[b]) * zb; dd = ld0[a] + np.log(za) - ld0[b] - np.log(zb)      # ld0 : grosseur pour une distance de 1 m
                    if abs(dd) > 0.6:
                        continue
                    best = np.maximum(best, B["w"][a] * B["w"][b] * k(dd / 0.22) * np.outer(k((xb[a] - 1 / za - RHOS) / (0.06 / za + 0.004)), k((xb[b] - 1 / zb - RHOS) / (0.06 / zb + 0.004))))
                S += best
            return S
        M = [None] * N; Q = [None] * N; M[0] = np.tile(U[0], (1, 1)); V1 = [vote(n, n + 1) for n in range(N)]; V2 = [0.7 * vote(n, n + 2) for n in range(N)]
        if N == 1:
            out[int(V[0])] = float(RHOS[U[0].argmax()]); continue
        T = U[0][:, None] + U[1][None] + V1[0]; dos = []
        for n in range(2, N):
            E = T[:, :, None] + V2[n - 2][:, None, :]; dos.append(E.argmax(0)); T = E.max(0) + V1[n - 1] + U[n][None]
        p, q = np.unravel_index(int(T.argmax()), T.shape); s = [q, p]
        for d in reversed(dos):
            s.append(int(d[s[-1], s[-2]]))
        s = s[::-1]; out.update({int(v): float(RHOS[x]) for v, x in zip(V, s)})
    return out


VOIR = False


def _traverse(p, vue, mnt, diam=0.2, pente=(0.0, 0.0), haut=3.0):
    """Un fût supposé debout en p, vu d'une photo : +1 si elle voit nettement plus loin à sa place (rien là), 0 si quelque chose est bien à cette distance,
    -1 s'il est caché par ce qui est devant, None hors champ."""
    C, cap, Y, rho = vue; av, dr = np.array([np.sin(cap), np.cos(cap)]), np.array([np.cos(cap), -np.sin(cap)]); H = np.arange(0.5, max(min(haut, 4.5), 2.2), 0.2); v = p - C[:2] + np.outer(H, pente); z = v @ av; u = pp.W / 2 - 0.5 + pp.F * (v @ dr) / np.maximum(z, 0.1); zs = float(np.ravel(mnt(p[:1], p[1:2]))[0])
    w = np.round(pp.H / 2 - 0.5 - pp.F * (zs + H - C[2]) / np.maximum(z, 0.1)).astype(int); e = (0.3 * diam + 0.08) * pp.F / np.maximum(z, 0.5); ok = (z > 1.2) & (u - e > 2) & (u + e < pp.W - 3) & (w > 0) & (w < pp.H - 1)
    if ok.sum() < 5:
        return None
    U = np.round(u[:, None] + e[:, None] * np.array([-1, -0.5, 0, 0.5, 1])).astype(int); Z = 1 / np.maximum(Y[np.clip(w, 0, pp.H - 1)[:, None], np.clip(U, 0, pp.W - 1)] - rho, 1 / 80); loin = (Z.min(1) > z * 1.22 + 0.35) & ok; devant = (np.median(Z, 1) < z * 0.80 - 0.25) & ok; n = int((ok & ~devant).sum())
    return -1 if n < 4 else 1 if loin.sum() >= 0.55 * n else 0


def _ebloui(p, i, c, C, mnt):
    """Vrai si la photo est brûlée par le soleil à la place d'un fût supposé en p : elle ne dit rien."""
    cap = np.radians(pp.cap(i, c))
    if abs((np.degrees(cap) - 243.0 + 180) % 360 - 180) > 62:
        return False
    v = p - C[i, :2]; z = float(v @ np.array([np.sin(cap), np.cos(cap)])); u = int(pp.W / 2 + pp.F * float(v @ np.array([np.cos(cap), -np.sin(cap)])) / max(z, 0.5)); zs = float(np.ravel(mnt(p[:1], p[1:2]))[0]); w0, w1 = (int(np.clip(pp.H / 2 - pp.F * (zs + h - C[i, 2]) / max(z, 0.5), 0, pp.H - 1)) for h in (2.6, 0.9))
    if (i, c) not in _VUES:
        _VUES.clear(); _VUES[i, c] = pp.vue(i, c).min(2)
    m = _VUES[i, c][w0:w1 + 1, max(u - 14, 0):u + 15]; return m.size > 20 and float((m > 225).mean()) > 0.6


_VUES = {}


def _reunir(a, complet=False):
    """Troncs d'un morceau de route : (x, y, diamètre, note, photos pour, contre, pente Est, pente Nord, haut vu, écart de diamètre, distance, écart de place)."""
    import chaussee_photos as cp
    pk0, pk1 = a; ids, q, C, s = cp.poses(); mnt = cp._mnt(); Z = np.load(BANDES); ph = Z["photo"].astype(int); k = np.flatnonzero((s[ph] > pk0 - 20) & (s[ph] < pk1 + 20))
    if not len(k):
        return ([], {}) if complet else []
    B = {n: Z[n][k] for n in Z.files}; ph = ph[k]; n = len(k); O = C[ph, :2]; D = np.stack([np.sin(B["az"]), np.cos(B["az"])], 1); vue = ph * 2 + (B["cote"] == "d"); ld = np.log(B["diam"]); t = (B["u0"] + 0.5 - pp.W / 2) / pp.F; cap = np.array([np.radians(pp.cap(int(i), str(c))) for i, c in zip(ph, B["cote"])]); M = np.stack([np.cos(cap), -np.sin(cap)], 1) - t[:, None] * np.stack([np.sin(cap), np.cos(cap)], 1)
    rs = B["z_sol"] / B["cos"]; vues_, a0 = {}, {}
    for i in np.unique(ph):
        for c in pp.COTES:
            f = pp.SORTIE / f"{i:04d}_{c}.npy"
            if f.exists():
                E = np.load(f).astype(np.float32); m = caler(i, c, E)
                if m and m[0] > 0.5:
                    vues_[i, c] = [C[i], np.radians(pp.cap(i, c)), E / m[0], m[1] / m[0]]; a0[i * 2 + (c == "d")] = m[1] / m[0]
    xb = 1 / B["z"] + np.array([a0.get(v, RHO) for v in vue]); ld0 = ld - np.log(B["z"]); B["w"] = np.clip(B["n"] / 45, 0.35, 1.0); dec = _decalages(vue, ph, xb, ld0, B, O, D, rs); rho_b = np.array([dec[v] for v in vue]); z = 1 / np.maximum(xb - rho_b, 1 / 40); rho0 = z / B["cos"]; ld = ld0 + np.log(z); contact = np.isfinite(rs) & (B["h0"] < 0.5)
    for (i, c), v in vues_.items():
        v[3] = dec.get(i * 2 + (c == "d"), v[3])
    if VOIR:
        x = np.array(list(dec.values())); print("décalage des vues, quantiles 5 25 50 75 95 :", np.percentile(x, [5, 25, 50, 75, 95]).round(3), "sur", len(x), "vues")
    ii, jj = np.triu_indices(n, 1); m = (ph[ii] != ph[jj]) & (np.hypot(*(O[ii] - O[jj]).T) < 22) & (np.abs(ld[ii] - ld[jj]) < 0.6); ii, jj = ii[m], jj[m]; det = D[ii, 0] * -D[jj, 1] + D[jj, 0] * D[ii, 1]; m = np.abs(det) > 0.10; ii, jj, det = ii[m], jj[m], det[m]; w = O[jj] - O[ii]; ti = (w[:, 0] * -D[jj, 1] + D[jj, 0] * w[:, 1]) / det; tj = (D[ii, 0] * w[:, 1] - D[ii, 1] * w[:, 0]) / det; m = (ti > 1) & (tj > 1) & (ti < 16) & (tj < 16); ii, jj, ti, tj = ii[m], jj[m], ti[m], tj[m]

    def passe(ech, sr):
        """Un tri complet : ech = correction de distance de chaque bande (celle de sa vue), sr = écart relatif admis."""
        rho = rho0 * ech + np.exp(ld) / 2; r = np.where(contact & (rs + np.exp(ld) / 2 < rho), 0.35 * rho + 0.65 * np.maximum(rs + np.exp(ld) / 2, 0.75 * rho), rho); qual = np.clip(B["n"] / 45, 0.35, 1.0) * np.clip(1.15 - 0.06 * r, 0.4, 1.0); X1 = O + D * r[:, None]; m = (np.abs(ti / r[ii] - 1) < 2.6 * sr) & (np.abs(tj / r[jj] - 1) < 2.6 * sr); P = np.vstack([O[ii[m]] + D[ii[m]] * ti[m, None], X1]); graine = np.concatenate([(ld[ii[m]] + ld[jj[m]]) / 2, ld]); libre = np.ones(n, bool); out = []

        def contre(p, diam, pente, haut):
            T = {}
            for (i, c), v in vues_.items():
                if np.hypot(*(p - v[0][:2])) < 11:
                    e = _traverse(p, v, mnt, diam, pente, haut)
                    if e is not None:
                        T[i] = max(T.get(i, -2), e)
            return T

        def soutien(p, l):
            """Bandes qui désignent p, grosseur exp(l) (une par photo), et leur poids."""
            v = p - O; d = np.hypot(*v.T); da = np.abs((np.arctan2(v[:, 0], v[:, 1]) - B["az"] + np.pi) % (2 * np.pi) - np.pi); m2 = (da / (SIGMA_AZ + 0.05 / np.maximum(d, 1))) ** 2 + ((d / r - 1) / sr) ** 2 + ((ld - l) / 0.30) ** 2; g = np.where(libre & (d < 14), qual * (1 - m2 / 9), -1.0); j = {}
            for b in np.flatnonzero(g > 0):
                if ph[b] not in j or g[b] > g[j[ph[b]]]:
                    j[ph[b]] = b
            return np.array(list(j.values()), int), g
        note = np.full(len(P), 9.0); fini = np.zeros(len(P), bool)
        while True:                                                                  # évaluation paresseuse : la note ne peut que baisser quand des bandes sont prises
            e = int(np.where(fini, -9, note).argmax())
            if fini[e] or note[e] < 0.30:
                break
            J, g = soutien(P[e], graine[e]); val = float(g[J].sum())
            if val < note[e] - 1e-6:
                note[e] = val; fini[e] |= val < 0.30; continue
            p, l = P[e], graine[e]
            for _ in range(2):
                if len(J) < 2:
                    break
                sa, sd = SIGMA_AZ * r[J] + 0.05, sr * r[J]; A = np.vstack([np.column_stack([D[J, 1], -D[J, 0]]) / sa[:, None], D[J] / sd[:, None]]); y = np.concatenate([(O[J, 0] * D[J, 1] - O[J, 1] * D[J, 0]) / sa, (np.einsum("ij,ij->i", O[J], D[J]) + r[J]) / sd]); p2 = np.linalg.lstsq(A, y, rcond=None)[0]; l2 = float(np.average(ld[J], weights=g[J])); J2, g2 = soutien(p2, l2)
                if not len(J2) or g2[J2].sum() < g[J].sum() - 0.2:
                    break
                p, l, J, g = p2, l2, J2, g2
            fini[e] = True; val = float(g[J].sum()); w = g[J]; diam = float(np.exp(np.average(ld[J], weights=w))); m3 = M[J]; pe = np.linalg.solve(m3.T @ (m3 * w[:, None]) + PRUDENCE * np.eye(2), m3.T @ (B["pente"][J] * w)); T = contre(p, diam, pe, float(np.median(B["h1"][J]))); pour = {int(x) for x in ph[J]}; non = sum(1 for i, x in T.items() if x == 1 and i not in pour)
            if val - 0.45 * non < 0.30:
                if len(J) == 1:
                    libre[J] = False
                continue
            v = p - O; d = np.hypot(*v.T); da = np.abs((np.arctan2(v[:, 0], v[:, 1]) - B["az"] + np.pi) % (2 * np.pi) - np.pi); ecart = float(np.sqrt(np.average((da[J] * d[J]) ** 2, weights=w)))
            out.append(((*p, diam, val, len(J), non, *pe, float(B["h1"][J].max()), float(np.std(ld[J])) if len(J) > 1 else np.nan, float(d[J].min()), ecart, int(ph[J][int(np.argmax(g[J]))]) + (0.5 if B["cote"][J][int(np.argmax(g[J]))] == "d" else 0.0), float(np.median(B["h0"][J])), float(np.median(B["net"][J])), float(B["n"][J].max())), J, d[J] - np.exp(ld[J]) / 2)); libre[J] = False; libre[(da * d < 0.6 * diam) & (np.abs(d / r - 1) < 0.3)] = False                # et les autres morceaux du même tronc
        return out
    ech = np.ones(n)
    for sr in (0.12, 0.09):                                                          # échelle de chaque vue, corrigée deux fois par les troncs que plusieurs photos placent
        L = [(vue[b], np.log(x / rho0[b]), g[3] / g[4]) for g, J, d in passe(ech, sr) if g[4] > 1 for b, x in zip(J, d)]
        if not L:
            break
        V, E, W = np.array([x[0] for x in L]), np.array([x[1] for x in L]), np.array([x[2] for x in L]); milieu = float(np.median(E)); avant = ech.copy()
        if VOIR:
            print("échelle des vues, quantiles 10 25 50 75 90 :", np.exp(np.percentile([np.median(E[V == v]) for v in np.unique(V)], [10, 25, 50, 75, 90])).round(2), "sur", len(np.unique(V)), "vues")
        for v in np.unique(vue):
            m = V == v; f = float(np.exp((np.median(E[m]) * W[m].sum() + 0.8 * milieu) / (W[m].sum() + 0.8))) if m.any() else np.exp(milieu); f = float(np.clip(f, 0.70, 1.35)); k = np.flatnonzero(vue == v); i, c = int(v // 2), "gd"[int(v % 2)]
            if (i, c) in vues_:
                vues_[i, c][2] = vues_[i, c][2] * (avant[k[0]] / f); vues_[i, c][3] *= avant[k[0]] / f
            ech[k] = f
    G = [(g, [int(x) for x, h in zip(ph[J], B["h0"][J]) if h < 0.9]) for g, J, d in passe(ech, 0.08)]; F = {}
    for v in np.unique(vue):
        i, c = int(v // 2), "gd"[int(v % 2)]
        if (i, c) in vues_ and pk0 <= s[i] < pk1:
            F[int(v)] = (dec.get(v, RHO), float(ech[np.flatnonzero(vue == v)[0]]))
    return (G, F) if complet else [g for g, _ in G]


def profondeur(i, c, E=None):
    """Carte des distances (m, le long de l'axe) d'une vue, à l'échelle donnée par le sol et par les troncs ; None si elle n'a pas pu être calée."""
    f = pp.SORTIE / f"{i:04d}_{c}.npy"
    if not f.exists():
        return None
    if not _ECH and ECHELLES.exists():
        Z = np.load(ECHELLES); _ECH.update({int(v): (float(a), float(b)) for v, a, b in zip(Z["vue"], Z["rho"], Z["f"])})
    D = np.load(f).astype(np.float32); m = caler(i, c, D)
    if m is None or m[0] <= 0.5:
        return None
    rho, k = _ECH.get(i * 2 + (c == "d"), (RHO, 0.96)); return k / np.maximum(D / m[0] - rho, 1 / 80)


_ECH = {}


COL = ("x", "y", "diam", "note", "pour", "contre", "pente_est", "pente_nord", "haut", "ecart_diam", "distance", "ecart_place", "photo", "h0", "net", "n")


def _reunir_tout(a):
    return _reunir(a, True)


def reunir(fils=3, pk0=-130, pk1=6180):
    import multiprocessing as mp
    from concurrent.futures import ProcessPoolExecutor
    import pk_releve
    t = time.time(); lots = [(a, min(a + 60, pk1)) for a in range(int(pk0), int(pk1), 60)]; X, vus, ech = [], [], {}
    with ProcessPoolExecutor(fils, mp_context=mp.get_context("spawn")) as ex:
        for (a, b), (G, F) in zip(lots, ex.map(_reunir_tout, lots)):
            ech.update(F)
            if G:
                M = np.array([g for g, _ in G]); s = pk_releve.reperer(M[:, :2], "releve")[0]; k = np.flatnonzero((s >= a) & (s < b)); X.append(M[k]); vus += [" ".join(map(str, G[j][1])) for j in k]
    X = np.vstack(X); np.savez(BRUTS, X=X, vus=np.array(vus)); V = np.array(sorted(ech)); np.savez(ECHELLES, vue=V, rho=np.array([ech[v][0] for v in V]), f=np.array([ech[v][1] for v in V]))
    print(len(X), "troncs, vus par", np.bincount(X[:, 4].astype(int)), "photos ;", len(V), "vues à l'échelle ;", round(time.time() - t), "s")


def fondre(limite=None, sortie=None, vides=None):
    """Inventaire final : les troncs mesurés ici, puis ceux des relevés d'avant que les cartes de profondeur ne démentent pas."""
    import chaussee_photos as cp
    import plantes_du_bord as pb
    import troncs_photos as tp
    from scipy.spatial import cKDTree
    t0 = time.time(); Z = np.load(BRUTS); X, vus = Z["X"], [v.split() for v in Z["vus"]]; ids, _, C, _ = cp.poses(); mnt = cp._mnt(); K = cKDTree(C[:, :2]); B = pb.bords(); c = {k: X[:, n] for n, k in enumerate(COL)}; pk, tt, b, _ = pb.au_bord(X[:, :2], B)
    vieux = tp.troncs(ancien=True); O = [r for r in csv.DictReader(open(REF / "troncs_releves.csv", encoding="utf-8"))]
    if limite:                                                                        # essai sur un morceau de route
        vieux = vieux[pb.au_bord(vieux[:, :2], B)[0] < limite]; O = [r for r, p in zip(O, pb.au_bord(np.array([(float(r["x_l93"]), float(r["y_l93"])) for r in O]), B)[0]) if p < limite]
    oeil = np.array([(float(r["x_l93"]), float(r["y_l93"])) for r in O]); TO, TV = cKDTree(oeil), cKDTree(vieux[:, :2])
    poteaux = tp._poteaux(); obj = np.array([[float(o["x_l93"]), float(o["y_l93"])] for o in csv.DictReader(open(REF / "releve_objets.csv", encoding="utf-8")) if o["x_l93"] and o["type"].startswith(("poteau", "panneau", "borne", "barriere", "garde_corps", "citerne"))]); To = cKDTree(obj); mince = c["diam"] < 0.32
    faux = (poteaux.query(X[:, :2])[0] < 0.75) & mince | (To.query(X[:, :2])[0] < 0.7) & mince; appui = np.minimum(TO.query(X[:, :2])[0], TV.query(X[:, :2])[0]) < 0.8; pente = np.hypot(c["pente_est"], c["pente_nord"])
    sur = (c["pour"] > 1) & (c["contre"] < c["pour"]); seul = (c["pour"] == 1) & ((c["h0"] < 2.0) & (pente < 0.6) & (c["n"] >= 24) & (c["net"] >= 0.10) & (c["contre"] == 0) | appui & (c["contre"] == 0)); garde = (sur | seul) & ~faux & (b > 0.10) & (c["diam"] < 1.25)
    # doublons : le même tronc deux fois, à moins d'une grosseur l'un de l'autre
    o = np.argsort(-(c["note"] + 10 * sur)); T = cKDTree(X[:, :2]); pris = np.zeros(len(X), bool)
    for i in o:
        if not garde[i]:
            continue
        for j in T.query_ball_point(X[i, :2], max(0.45, 0.5 * (c["diam"][i] + 0.3))):
            if j != i and garde[j] and not pris[j] and np.hypot(*(X[i, :2] - X[j, :2])) < max(0.30, 0.55 * (c["diam"][i] + c["diam"][j])) and (c["pour"][j] == 1 or np.hypot(*(X[i, :2] - X[j, :2])) < 0.25):
                garde[j] = False
        pris[i] = True
    lignes = [(X[i, 0], X[i, 1], c["diam"][i], 5 + 2 * c["pour"][i], int(c["pour"][i]), c["pente_est"][i], c["pente_nord"][i], "profondeur", " ".join(ids[int(q)][:8] for q in vus[i]), int(garde[i])) for i in range(len(X)) if garde[i] or not faux[i] and c["contre"][i] == 0]; G = X[garde]; TG = cKDTree(G[:, :2])
    # relevés d'avant : ce que voient les photos à leur place
    P = np.vstack([vieux[:, :2], oeil]); dia = np.concatenate([np.nan_to_num(vieux[:, 2], nan=0.25), [float(r["largeur_m"] or r["diametre_oeil_m"] or 0.25) for r in O]]); loin = TG.query(P)[0] > 0.8; etat = {int(q): [0, 0] for q in np.flatnonzero(loin)}; par_vue = {}; cote = pb.au_bord(P, B)[1]
    for q in etat:
        for i in K.query_ball_point(P[q], 9.0):
            par_vue.setdefault((int(i), "g" if cote[q] < 0 else "d"), []).append(q)
    for (i, k), L in sorted(par_vue.items()):
        D = profondeur(i, k)
        if D is None:
            continue
        v = [C[i], np.radians(pp.cap(i, k)), 1 / D, 0.0]
        for q in L:
            e = _traverse(P[q], v, mnt, float(dia[q]), (0.0, 0.0), 2.6)
            if e is not None and e >= 0 and not (e == 1 and _ebloui(P[q], i, k, C, mnt)):
                etat[q][e] += 1
    n = len(vieux); bandes_ = np.load(BANDES); bp = bandes_["photo"].astype(int); bz, bd = bandes_["z"] / bandes_["cos"], bandes_["diam"]; ecart_az = lambda v, a: np.abs((np.arctan2(v[..., 0], v[..., 1]) - a + np.pi) % (2 * np.pi) - np.pi); prise = np.zeros(len(bp), bool); ok = []
    for m, V in enumerate(TG.query_ball_point(C[bp, :2], 13.0)):                         # bandes déjà expliquées par un tronc de l'inventaire
        if V:
            v = G[V, :2] - C[bp[m], :2]; d = np.hypot(*v.T); prise[m] = ((ecart_az(v, bandes_["az"][m]) < np.radians(1.0) + 0.5 * G[V, 2] / d) & (np.abs(np.log(bz[m] / 1.05 / d)) < 0.40)).any()
    for q, (la, libre) in etat.items():
        v = P[q] - C[bp, :2]; d = np.maximum(np.hypot(*v.T), 0.1); vise = (d < 11) & (ecart_az(v, bandes_["az"]) < np.radians(1.3)) & (np.abs(np.log(bz / 1.05 / d)) < 0.35) & ~prise; vues_ = K.query_ball_point(P[q], 9.0); V = TG.query_ball_point(P[q], 4.0); double = 0
        for i in vues_ if V else []:                                                    # dans la même direction qu'un tronc mesuré : c'est lui, mal placé autrefois
            w = P[q] - C[i, :2]; x = G[V, :2] - C[i, :2]; a = np.abs((np.arctan2(w[0], w[1]) - np.arctan2(x[:, 0], x[:, 1]) + np.pi) % (2 * np.pi) - np.pi); double += bool((a < np.radians(1.2) + 0.5 * G[V, 2] / np.hypot(*x.T)).any())
        if vise.any():                                                                  # sa vraie grosseur, à la distance où il est
            dia[q] = float(np.median((bd * d * 1.05 / bz)[vise]))
        elif q < n:
            dia[q] *= tp.TROP_MINCE
        ok.append((q, la, libre, int(vise.sum()), bool(vues_) and double >= 0.5 * len(vues_)))
    bilan = {"mesures_par_profondeur": int(garde.sum()), "dont_deux_photos": int((garde & sur).sum()), "anciens_confirmes": int((~loin[:n]).sum()), "anciens_gardes": 0, "anciens_ecartes": 0, "releves_retrouves": int((~loin[n:]).sum()), "releves_vides": 0}; W = []
    for q, la, libre, vise, double in ok:
        if q < n:
            bon = libre <= max(la, 1) and vise >= 1 or not double and libre <= la and (TO.query(P[q])[0] < 0.7 or vieux[q, 3] >= 8); bilan["anciens_gardes" if bon else "anciens_ecartes"] += 1; lignes.append((P[q, 0], P[q, 1], dia[q], float(vieux[q, 3]), la, np.nan, np.nan, "triangulation", "", int(bon)))
        elif libre >= 2 and la == 0:
            bilan["releves_vides"] += 1; W.append((O[q - n]["id"], f"{P[q, 0]:.2f}", f"{P[q, 1]:.2f}", libre))
    A = np.array([l[:2] for l in lignes]); pk, tt, b, _ = pb.au_bord(A, B); f = lambda x, k: "" if x != x else f"{x:.{k}f}"  # noqa: E731
    with open(sortie or SORTIE, "w", encoding="utf-8", newline="") as h:
        w = csv.writer(h, lineterminator="\n"); w.writerow(["x_l93", "y_l93", "diametre_m", "note", "photos", "pente_est", "pente_nord", "source", "vu_de", "garde", "pk_m", "ecart_axe_m", "bord_m"])
        w.writerows([f(l[0], 2), f(l[1], 2), f(l[2], 3), f(l[3], 1), l[4], f(l[5], 3), f(l[6], 3), l[7], l[8], l[9], f(pk[q], 1), f(tt[q], 2), f(b[q], 2)] for q, l in sorted(enumerate(lignes), key=lambda e: pk[e[0]]))
    with open(vides or VIDES, "w", encoding="utf-8", newline="") as h:
        w = csv.writer(h, lineterminator="\n"); w.writerow(["id", "x_l93", "y_l93", "photos_qui_voient_a_travers"]); w.writerows(W)
    print(bilan, round(time.time() - t0), "s"); return bilan


if __name__ == "__main__":
    if sys.argv[1:2] == ["vues"]:
        vues(int(sys.argv[2]) if len(sys.argv) > 2 else 3)
    elif sys.argv[1:2] == ["reunir"]:
        reunir(int(sys.argv[2]) if len(sys.argv) > 2 else 3)
    elif sys.argv[1:2] == ["fondre"]:
        fondre()
    else:
        print(__doc__)
