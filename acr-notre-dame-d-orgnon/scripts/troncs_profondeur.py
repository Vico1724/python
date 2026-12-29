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
  python scripts/troncs_profondeur.py reunir               # troncs réunis -> data/reference/troncs_profondeur.csv
"""
from __future__ import annotations

import csv
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent)); sys.path.insert(0, str(Path(__file__).resolve().parent / "outils"))
import profondeur_photos as pp  # noqa: E402

REF = Path(__file__).resolve().parents[1] / "data" / "reference"; SORTIE = REF / "troncs_profondeur.csv"; BANDES = Path("/home/user/donnees/journaux/troncs/bandes.npz")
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
    """(a, b) : D = a / profondeur + b sur le sol visible. La route et l'accotement donnent l'échelle ; plus loin, les plantes sont devant le sol, jamais
    derrière : on suit le quart le plus lointain. Le décalage b, presque constant, est tenu près de sa valeur habituelle."""
    Z = sol(i, c); d = D[3::6, 3::6]; ok = np.isfinite(Z) & (Z < 25) & (d > 0.02); x, y = 1 / Z[ok], d[ok]
    if ok.sum() < 200:
        return None
    n = np.digitize(x, np.arange(0.04, 0.9, 0.04)); w = 1 / np.bincount(n)[n]; pres = x > 1 / (_bord(i, c) + 0.3); w = w * np.where(pres, 1.0, 0.35); q = np.where(pres, 0.45, 0.25); w /= w.sum(); mieux = None
    for rho in np.arange(-0.01, 0.0901, 0.01):
        v = y / (x + rho); o = np.argsort(v); g = np.cumsum((w * (x + rho))[o]); a = float(v[o][np.searchsorted(g, float((w * (x + rho) * q).sum() / (w * (x + rho)).sum()) * g[-1])]); r = y / a - (x + rho); cout = float((w * np.where(r > 0, q, 1 - q) * np.abs(r)).sum()) + 0.004 * ((rho - RHO) / S_RHO) ** 2
        if mieux is None or cout < mieux[0]:
            mieux = (cout, a, rho, float(np.median(np.abs(r[pres]) / (x[pres] + rho))) if pres.any() else 9.0)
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
                if len(l) and l.max() - l.min() < 0.14:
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
        if abs(pente) > 1.0 or reste > 0.12 or long < 0.6:
            continue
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
SIGMA_AZ, SIGMA_R = np.radians(0.5), 0.11                                              # direction, et distance relative, d'une bande


def _traverse(X, vue, mnt):
    """Pour des points (n, 2) : +1 si la photo voit nettement plus loin que le point à sa hauteur d'homme (rien là), -1 si quelque chose est devant, 0 sinon ou hors champ."""
    C, cap, L, a = vue; v = X - C[:2]; av, dr = np.array([np.sin(cap), np.cos(cap)]), np.array([np.cos(cap), -np.sin(cap)]); z = v @ av; u = pp.W / 2 - 0.5 + pp.F * (v @ dr) / np.maximum(z, 0.1); ok = (z > 1.2) & (u > 4) & (u < pp.W - 5); out = np.zeros(len(X)); zs = mnt(X[:, 0], X[:, 1]); H = np.arange(0.6, 2.3, 0.2)
    w = np.round(pp.H / 2 - 0.5 - pp.F * (zs[:, None] + H - C[2]) / np.maximum(z, 0.1)[:, None]).astype(int); dans = (w > 0) & (w < pp.H - 1) & ok[:, None]; Z = a / np.exp(L[np.clip(w, 0, pp.H - 1), np.clip(np.round(u).astype(int), 0, pp.W - 1)[:, None]]); n = dans.sum(1); loin = ((Z > z[:, None] * 1.22 + 0.35) & dans).sum(1); pres = ((Z < z[:, None] * 0.80 - 0.25) & dans).sum(1); k = n >= 5
    out[k & (loin >= 0.65 * n)] = 1; out[k & (pres >= 0.6 * n)] = -1; return np.where(ok & (n >= 5), out, np.nan)


def _reunir(a):
    """Troncs d'un morceau de route : (x, y, diamètre, note, photos pour, contre, pente Est, pente Nord, haut vu, bandes)."""
    import chaussee_photos as cp
    pk0, pk1 = a; ids, q, C, s = cp.poses(); mnt = cp._mnt(); Z = np.load(BANDES); ph = Z["photo"].astype(int); k = np.flatnonzero((s[ph] > pk0 - 14) & (s[ph] < pk1 + 14)); out = []
    if not len(k):
        return out
    B = {n: Z[n][k] for n in Z.files}; ph = ph[k]; rho = B["z"] / B["cos"] + B["diam"] / 2; rs = B["z_sol"] / B["cos"] + B["diam"] / 2; contact = np.isfinite(rs) & (B["h0"] < 0.5); r = np.where(contact & (rs < rho), 0.5 * rho + 0.5 * np.maximum(rs, 0.75 * rho), rho); D = np.stack([np.sin(B["az"]), np.cos(B["az"])], 1); O = C[ph, :2]; X1 = O + D * r[:, None]; qual = np.clip(B["n"] / 45, 0.35, 1.0) * np.clip(1.15 - 0.06 * r, 0.4, 1.0); vues_ = {}
    for i in np.unique(ph):
        for c in pp.COTES:
            f = pp.SORTIE / f"{i:04d}_{c}.npy"
            if f.exists():
                E = np.load(f).astype(np.float32); m = caler(i, c, E)
                if m and m[0] > 0.5:
                    vues_[i, c] = (C[i], np.radians(pp.cap(i, c)), np.log(np.maximum(E - m[1], m[0] / 80)), m[0])
    n = len(k); ii, jj = np.triu_indices(n, 1); m = (ph[ii] != ph[jj]) & (np.hypot(*(X1[ii] - X1[jj]).T) < 0.8 + 0.25 * (r[ii] + r[jj]) / 2 + 0.6) & (np.abs(np.log(B["diam"][ii] / B["diam"][jj])) < 0.6); ii, jj = ii[m], jj[m]; det = D[ii, 0] * -D[jj, 1] + D[jj, 0] * D[ii, 1]; m = np.abs(det) > 0.10; ii, jj, det = ii[m], jj[m], det[m]; w = O[jj] - O[ii]; ti = (w[:, 0] * -D[jj, 1] + D[jj, 0] * w[:, 1]) / det; tj = (D[ii, 0] * w[:, 1] - D[ii, 1] * w[:, 0]) / det
    m = (np.abs(ti / r[ii] - 1) < 2.6 * SIGMA_R) & (np.abs(tj / r[jj] - 1) < 2.6 * SIGMA_R); P = np.vstack([O[ii[m]] + D[ii[m]] * ti[m, None], X1]); libre = np.ones(n, bool)
    vus = {}

    def contre(p):
        cle = (round(p[0], 1), round(p[1], 1))
        if cle not in vus:
            T = {}
            for (i, c), v in vues_.items():
                if np.hypot(*(p - v[0][:2])) < 11:
                    e = _traverse(p[None], v, mnt)[0]
                    if np.isfinite(e):
                        T[i] = max(T.get(i, -2), e)
            vus[cle] = T
        return vus[cle]

    def soutien(p):
        """Bandes qui désignent p (une par photo) et leur poids."""
        v = p - O; d = np.hypot(*v.T); da = np.abs((np.arctan2(v[:, 0], v[:, 1]) - B["az"] + np.pi) % (2 * np.pi) - np.pi); m2 = (da / (SIGMA_AZ + 0.05 / np.maximum(d, 1))) ** 2 + ((d / r - 1) / SIGMA_R) ** 2; g = np.where(libre & (d < 14), qual * (1 - m2 / 9), -1.0); j = {}
        for b in np.flatnonzero(g > 0):
            if ph[b] not in j or g[b] > g[j[ph[b]]]:
                j[ph[b]] = b
        return list(j.values()), g
    note = np.full(len(P), 9.0); fini = np.zeros(len(P), bool)
    while not fini.all():
        # évaluation paresseuse : la note ne peut que baisser quand des bandes sont prises
        e = int(np.where(fini, -9, note).argmax())
        if note[e] < 0.30:
            break
        J, g = soutien(P[e]); val = float(sum(g[b] for b in J))
        if val < note[e] - 1e-6:
            note[e] = val; fini[e] |= val < 0.30; continue
        if len(J) > 1:                                                               # place exacte : directions, distances
            A = np.vstack([np.column_stack([D[J, 1], -D[J, 0]]) / (SIGMA_AZ * r[J] + 0.05)[:, None], D[J] / (SIGMA_R * r[J])[:, None]]); y = np.concatenate([(O[J, 0] * D[J, 1] - O[J, 1] * D[J, 0]) / (SIGMA_AZ * r[J] + 0.05), (np.einsum("ij,ij->i", O[J], D[J]) + r[J]) / (SIGMA_R * r[J])]); p = np.linalg.lstsq(A, y, rcond=None)[0]; J2, g2 = soutien(p); J, g = (J2, g2) if sum(g2[b] for b in J2) >= val - 0.2 and J2 else (J, g)
        else:
            p = P[e]
        fini[e] = True; T = contre(p); pour = {int(ph[b]) for b in J}; non = sum(1 for i, x in T.items() if x == 1 and i not in pour); val = float(sum(g[b] for b in J)); w = np.array([g[b] for b in J]); diam = float(np.exp(np.average(np.log(B["diam"][J]), weights=w)))
        if val - 0.45 * non < 0.30:
            if len(J) == 1:
                libre[J] = False
            continue
        t = (B["u0"][J] + 0.5 - pp.W / 2) / pp.F; cap = np.array([np.radians(pp.cap(int(ph[b]), str(B["cote"][b]))) for b in J]); av, dr = np.stack([np.sin(cap), np.cos(cap)], 1), np.stack([np.cos(cap), -np.sin(cap)], 1); M = dr - t[:, None] * av; pe = np.linalg.solve(M.T @ (M * w[:, None]) + 0.05 * np.eye(2), M.T @ (B["pente"][J] * w)); out.append((*p, diam, val, len(J), non, *pe, float(B["h1"][J].max()), float(np.std(np.log(B["diam"][J]))) if len(J) > 1 else np.nan)); libre[J] = False
        v = p - O; d = np.hypot(*v.T); da = np.abs((np.arctan2(v[:, 0], v[:, 1]) - B["az"] + np.pi) % (2 * np.pi) - np.pi); libre[(da * d < 0.6 * diam) & (np.abs(d / r - 1) < 0.3)] = False                # autres morceaux du même tronc
    return out


def reunir(fils=3, pk0=-130, pk1=6180, ecrire=True):
    import multiprocessing as mp
    from concurrent.futures import ProcessPoolExecutor
    import pk_releve
    import plantes_du_bord as pb
    t = time.time(); lots = [(a, min(a + 60, pk1)) for a in range(int(pk0), int(pk1), 60)]
    with ProcessPoolExecutor(fils, mp_context=mp.get_context("spawn")) as ex:
        R = [(l, o) for l, L in zip(lots, ex.map(_reunir, lots)) for o in L]
    X = np.array([o for _, o in R]); s, _ = pk_releve.reperer(X[:, :2], "releve"); garde = np.array([l[0] <= q < l[1] for (l, _), q in zip(R, s)]); X = X[garde]; pk, tt, b, _ = pb.au_bord(X[:, :2], pb.bords()); o = np.argsort(pk); X, pk, tt, b = X[o], pk[o], tt[o], b[o]
    if ecrire:
        with open(SORTIE, "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f, lineterminator="\n"); w.writerow(["x_l93", "y_l93", "diametre_m", "note", "photos_pour", "photos_contre", "pente_est", "pente_nord", "haut_vu_m", "ecart_diametre", "pk_m", "ecart_axe_m", "bord_m"])
            w.writerows([f"{r[0]:.2f}", f"{r[1]:.2f}", f"{r[2]:.3f}", f"{r[3]:.2f}", int(r[4]), int(r[5]), f"{r[6]:.3f}", f"{r[7]:.3f}", f"{r[8]:.1f}", "" if np.isnan(r[9]) else f"{r[9]:.2f}", f"{p:.1f}", f"{q:.2f}", f"{e:.2f}"] for r, p, q, e in zip(X, pk, tt, b))
    print(len(X), "troncs,", int(((b < 6) & (X[:, 4] > 1)).sum()), "à moins de 6 m du bord et vus par deux photos ;", round(time.time() - t), "s"); return X, pk, tt, b


if __name__ == "__main__":
    if sys.argv[1:2] == ["vues"]:
        vues(int(sys.argv[2]) if len(sys.argv) > 2 else 3)
    elif sys.argv[1:2] == ["reunir"]:
        reunir(int(sys.argv[2]) if len(sys.argv) > 2 else 3)
    else:
        print(__doc__)
