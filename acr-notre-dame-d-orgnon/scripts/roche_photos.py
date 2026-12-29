"""Texture des parois lue sur les photos 360° : vraies fissures, vraie couleur, à 6 mm près au bord de la route, à 1,25 cm au-delà (27/12/2026).

    python scripts/roche_photos.py           # cloud seulement (il faut les photos), 30 min -> data/reference/textures_projet/roche_photo_*.webp
    python scripts/roche_photos.py couleur   # refait seulement les réglages de couleur, depuis la dernière lecture (3 min)

Suite de roche_lidar.py (relief). Chaque point d'une paroi est vu par plusieurs photos, prises tous les 5 m : on garde celle qui le voit
de plus près, bien en face et sans buisson devant. L'éclairage du jour (soleil ou ombre, jugé sur l'enrobé de la même photo) est retiré ;
derrière un buisson, un vrai morceau de roche voisine est recopié ; à défaut, le grain d'une roche libre (Poly Haven, CC0) à la couleur voisine.
Une seule photo par plage d'un à deux mètres, raccords étroits : en mêler plusieurs partout rendait la roche floue.
Résultat : des images de roche déroulée, rangées comme les planches de paquet_roche.py.
Extraits de « Région Sud, Panoramax, Etalab 2.0 ».
"""
from __future__ import annotations

import functools
import json
import multiprocessing
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent)); sys.path.insert(0, str(Path(__file__).resolve().parent / "outils"))
import lumiere_photos as lp  # noqa: E402
import paquet_roche as pr  # noqa: E402
import roche_lidar as rl  # noqa: E402

VUES, LARGE, LOIN = 4, 8, 24                       # photos essayées par point ; colonnes de 25 cm calculées en plus de chaque côté ; colonnes où chercher de la roche voisine pour combler un trou
BRUT = Path("/home/user/donnees/journaux/roche_brut")   # lecture brute des photos, un fichier par morceau (hors du dépôt)
LUM = rl.LUM.astype(np.float32)
_v = np.arange(256, dtype=np.float32) / 255; LINEAIRE = np.where(_v <= 0.04045, _v / 12.92, ((_v + 0.055) / 1.055) ** 2.4).astype(np.float32)          # sRVB 8 bits -> lumière


def vegetal(lin):
    """Feuillage (0 à 1) d'après la teinte ; le ciel, vif et bleu, compte aussi comme un écran."""
    mx, mn = lin.max(-1), np.maximum(lin.min(-1), 1e-6); r, g, b = lin[..., 0], lin[..., 1], lin[..., 2]; e = np.maximum(mx - mn, 1e-9); sat = e / np.maximum(mx, 1e-6)
    t = np.where(mx == r, (g - b) / e, np.where(mx == g, 2 + (b - r) / e, 4 + (r - g) / e)) * 60 % 360
    v = np.clip((sat - 0.36) / 0.12, 0, 1) * np.clip((t - 46) / 8, 0, 1) * (t < 190); return np.maximum(v, ((b > 0.55) & (b > 1.12 * r))).astype(np.float32)


def part_de_soleil(l, ls, lo):
    return 1 / (1 + np.exp(-(l - (0.55 * ls + 0.45 * lo + 0.12)) / 0.30))


NIVEAUX, AVANT = np.array([0.0, 0.08, 0.25, 0.5, 0.75, 1.0]), np.log(np.array([0.42, 0.06, 0.07, 0.07, 0.08, 0.30]))          # parts de soleil essayées, et leur fréquence : le plus souvent tout ou rien
JEU_CLARTE, JEU_TEINTE = 0.42, 0.17                                                                               # écarts ordinaires d'une maille de 30 cm à la couleur de la roche alentour (logarithmes)


def soleil(zc, O, S0, dd, ci, bon, k, forme):
    """Part de soleil (0 à 1) de chaque maille de roche. La roche a sa couleur à elle, qui change lentement le long de la route (10 m) ; d'une maille à l'autre, ce qui rend plus clair ET
    plus chaud est le soleil. Couleur locale et lumière sont cherchées ensemble, en huit tours. Contrôle à l'œil : parois 1930-1950, 2738-2752, 4728-4744 g au soleil, 1090-1105 d à l'ombre."""
    from scipy.ndimage import gaussian_filter, gaussian_filter1d
    A, B = np.zeros((2,) + forme, np.float32); B.ravel()[k] = bon; nB = np.maximum(gaussian_filter(B, 2.4), 1e-6); T = np.zeros_like(zc)
    for j in range(3):
        A[:] = 0; A.ravel()[k] = zc[:, j] * bon; T[:, j] = (gaussian_filter(A, 2.4) / nB).ravel()[k]
    x, t = (T - O) @ LUM, (T[:, 0] - T[:, 2]) - (O[:, 0] - O[:, 2]); lu = np.stack([log_lumiere(np.full(len(k), w), S0, O, dd, ci) - O for w in NIVEAUX]); lx, lt = lu @ LUM, lu[..., 0] - lu[..., 2]
    c = k // forme[1] // 8; m = forme[0] // 8 + 1; ax, at = np.full(m, -0.05), np.full(m, 0.45); P = np.bincount(c, bon, m); poids = gaussian_filter1d(P, 5.0); k0 = 0.15 * np.median(P[P > 0])
    for _ in range(8):
        q = -0.5 * ((x - lx - ax[c]) / JEU_CLARTE) ** 2 - 0.5 * ((t - lt - at[c]) / JEU_TEINTE) ** 2 + AVANT[:, None]; p = np.exp(q - q.max(0)); p /= p.sum(0)
        fx, ft = (np.bincount(c, bon * (p * r).sum(0), m) for r in (x - lx, t - lt)); ax, at = (gaussian_filter1d(fx, 5.0) + k0 * fx.sum() / P.sum()) / (poids + k0), (gaussian_filter1d(ft, 5.0) + 2 * k0 * ft.sum() / P.sum()) / (poids + 2 * k0)
    A[:] = 0; A.ravel()[k] = (p * NIVEAUX[:, None]).sum(0) * bon; w = (gaussian_filter(A, 1.6) / np.maximum(gaussian_filter(B, 1.6), 1e-6)).ravel()[k]; return (w * pr.lisse(dd, 0.02, 0.15)).astype(np.float32)


def log_lumiere(w, S0, O, dd, ci):
    """Logarithme (…, 3) de la lumière reçue, l'enrobé servant d'unité : soleil direct selon la pente, ciel selon la part vue."""
    w, dd, ci = (np.asarray(x)[..., None] for x in (w, dd, ci)); o = np.exp(O) * ci; return w * np.log(np.maximum(np.exp(S0) - np.exp(O), 0) * np.clip(dd, 0.25, 1.95) + o) + (1 - w) * np.log(o)


# Une paroi tournée vers le soleil (243°, 31° de haut) reçoit jusqu'à 1,9 fois la lumière directe de la route, une paroi rasante bien moins :
# sans cette correction, tous les talus de gauche sortaient deux fois trop clairs.
_az, _el = np.radians(243.0), np.radians(31.0); VERS_SOLEIL = np.array([np.sin(_az) * np.cos(_el), np.cos(_az) * np.cos(_el), np.sin(_el)])


def orientation(P0):
    """Ruban (colonnes, rangs, 3) -> lumière directe reçue par rapport à la route (0 à 1,94) et part de ciel vue, au relief lissé à 40 cm."""
    from scipy.ndimage import gaussian_filter
    ok = np.ones(P0.shape[:2], bool); pas = np.maximum(np.linalg.norm(np.gradient(P0, axis=0), axis=2), np.linalg.norm(np.gradient(P0, axis=1), axis=2)); ok &= pas < 1.5; G = [np.gradient(P0, axis=k) for k in (0, 1)]
    N = np.cross(G[0], G[1]); N /= np.maximum(np.linalg.norm(N, axis=2), 1e-9)[..., None]; N *= np.where(N[..., 2:] < 0, -1.0, 1.0); f = gaussian_filter(ok.astype(np.float64), 1.6); N = np.stack([gaussian_filter(N[..., k] * ok, 1.6) for k in range(3)], -1)
    N /= np.maximum(np.linalg.norm(N, axis=2), 1e-6)[..., None]; d = np.clip(N @ VERS_SOLEIL, 0, None) / VERS_SOLEIL[2]; plat = f < 0.05
    return np.where(plat, 1.0, d).astype(np.float32), np.where(plat, 1.0, 0.80 + 0.20 * N[..., 2]).astype(np.float32)


def doublure(v, M):
    """v : part bien vue sur les photos, M : roche (mailles de 12,5 cm). Déplacement (colonnes, rangs, 2), en mailles : zéro là où la roche est vue ; dans un trou, où
    prendre un vrai morceau de roche voisine, d'un seul tenant (2,5 m au plus), à moins de 5,5 m et à peu près à la même hauteur."""
    from scipy.ndimage import binary_dilation, gaussian_filter, label
    m = M.astype(np.float32); q = np.where(M, gaussian_filter(v * m, 0.8) / np.maximum(gaussian_filter(m, 0.8), 1e-3), 0).astype(np.float32); trou = binary_dilation(M & (q < 0.5), np.ones((3, 3))) & M; D = np.zeros((*v.shape, 2), np.float32); t, n = label(trou, np.ones((3, 3))); rng = np.random.default_rng(5)
    i, k = np.nonzero(trou); e = t[i, k]; o = np.argsort(e, kind="stable"); i, k, e = i[o], k[o], e[o]; a = np.searchsorted(e, np.arange(1, n + 1)); fin = np.append(a[1:], len(e)); T = np.array([(x, y) for x in range(-LOIN * 2 + 4, LOIN * 2 - 3, 2) for y in range(-6, 7, 2) if abs(x) + abs(y) > 2]); prix = 0.12 * np.abs(T[:, 0]) / (2 * LOIN) + 0.12 * np.abs(T[:, 1]) / 6; bilan = [0, 0]
    for x, y in zip(a, fin):
        I, K = i[x:y], k[x:y]; morceaux_ = [np.arange(len(I))]
        if np.ptp(I) > 24 or np.ptp(K) > 24:
            c = (I + 3 * np.sin(K / 3.0)).astype(int) // 20 * 1000 + (K + 3 * np.sin(I / 3.0)).astype(int) // 20; morceaux_ = [np.flatnonzero(c == u) for u in np.unique(c)]
        for J in morceaux_:
            s = J if len(J) < 120 else rng.choice(J, 120, replace=False); A, B = I[s][:, None] + T[:, 0], K[s][:, None] + T[:, 1]; ok = (A >= 0) & (A < q.shape[0]) & (B >= 0) & (B < q.shape[1]); vu = np.where(ok, q[np.clip(A, 0, q.shape[0] - 1), np.clip(B, 0, q.shape[1] - 1)] > 0.5, False).mean(0); g = (1 - vu + prix + rng.uniform(0, 0.05, len(T))).argmin(); bilan[1] += len(J)
            if vu[g] > 0.6:
                D[I[J], K[J]] = T[g]; bilan[0] += len(J)
    print(f"  trous de feuillage : {bilan[1] / max(M.sum(), 1):.0%} de la roche, dont {bilan[0] / max(bilan[1], 1):.0%} comblés par la roche voisine", flush=True); return D


@functools.lru_cache(maxsize=1)
def _tremble():
    """Bruit doux et répétable, 128 mailles de 12,5 cm de côté : les bords des morceaux recopiés ne sont pas droits."""
    from scipy.ndimage import gaussian_filter
    b = gaussian_filter(np.random.default_rng(3).standard_normal((512, 512, 2)), (5, 5, 0), mode="wrap"); return (b / b.std() * 0.55).astype(np.float32)


# --- ce qui se trouve devant la paroi --------------------------------------------------------------------------
def ecrire_ecrans():
    """Bornes, panneaux, poteaux et troncs qui cachent la paroi à l'appareil (x, y, bas, haut, demi-largeur) : sans cela leur image s'imprimait sur la roche,
    parfois deux fois (borne blanche du PK 4527 à gauche). Gardé dans BRUT pour les processus de lecture."""
    import json
    import chaussee_photos as cp
    import mobilier
    import troncs_photos
    types = json.loads((rl.REF / "mobilier_bord_de_route.json").read_text(encoding="utf-8"))["types"]; E = []
    for o in mobilier.objets()[0]:
        b = types.get(o["type"], {}).get("bornes_cm")
        if o["type"].startswith("projet_") and str(o.get("source", "")).startswith("relevé") and b:
            demi = max(-b["min"][0], b["max"][0], -b["min"][1], b["max"][1]) / 100 * o.get("echelle", 1.0)
            if demi <= 0.8:
                E.append((o["x"], o["y"], o["z_sol"] - 0.3, o["z_sol"] + b["max"][2] / 100 * o.get("echelle", 1.0) + 0.1, demi + 0.08))
    n = len(E); T = troncs_photos.troncs(); z = cp._mnt()(T[:, 0], T[:, 1]); E += [(t[0], t[1], h - 0.3, h + 5.0, 0.5 * t[2] + 0.06) for t, h in zip(T, z) if np.isfinite(h)]
    BRUT.mkdir(parents=True, exist_ok=True); np.save(BRUT.parent / "ecrans.npy", np.array(E)); print(f"écrans : {n} objets, {len(E) - n} troncs", flush=True)


@functools.lru_cache(maxsize=1)
def _ecrans():
    return np.load(BRUT.parent / "ecrans.npy")


def cache(i, az, el, D):
    """Vrai pour les directions (azimut, élévation, distance) de la photo i où un objet ou un tronc passe devant la paroi."""
    import chaussee_photos as cp
    _, q, C, _ = cp.poses(); E = _ecrans(); d = np.hypot(E[:, 0] - C[i][0], E[:, 1] - C[i][1]); k = np.flatnonzero((d > 0.6) & (d < 25)); out = np.zeros(len(az), bool)
    if not len(k):
        return out
    a0, e0, _ = cp.projeter(E[k][:, [0, 1, 2]], q[i], C[i]); a1, e1, _ = cp.projeter(E[k][:, [0, 1, 3]], q[i], C[i]); o = np.argsort(az); A, L, P = az[o], el[o], D[o]
    for m, a, b, u, v in zip(k, a0, a1, e0, e1):
        h = np.degrees(np.arctan(E[m, 4] / d[m])); c = a + ((b - a + 180) % 360 - 180) / 2; h += abs((b - a + 180) % 360 - 180) / 2
        for tour in (-360.0, 0.0, 360.0):
            x, y = np.searchsorted(A, (c - h + tour, c + h + tour))
            if y > x:
                w = slice(x, y); out[o[w]] |= (L[w] > min(u, v)) & (L[w] < max(u, v)) & (P[w] > d[m] + 0.3)
    return out


# --- choix des photos, tous les 12,5 cm -----------------------------------------------------------------------
def choisir(P, M):
    """Par côté : {photo: (colonne 0, rang 0, poids)} (mailles de 12,5 cm), et éclairage de l'enrobé de chaque photo."""
    import chaussee_photos as cp
    from scipy.ndimage import gaussian_filter
    from scipy.spatial import cKDTree
    ids, q, C, sp = cp.poses(); G = {}; J = {}
    for c in "gd":
        F = rl.fin2(P[c]); D = rl.fines(M[c]); N = np.cross(np.gradient(F, axis=0), np.gradient(F, axis=1)); N /= np.maximum(np.linalg.norm(N, axis=2), 1e-9)[..., None]; N *= np.sign(N[..., 2:] + 1e-9); k = np.flatnonzero(D.ravel()); X, NN = F.reshape(-1, 3)[k], N.reshape(-1, 3)[k]
        v = cKDTree(C[:, :2]).query(X[:, :2], k=8)[1]; r = C[v] - X[:, None]; L = np.linalg.norm(r, axis=2); co = np.einsum("ijk,ik->ij", r, NN) / L; note = np.log(np.clip(co, 0.02, 1) ** 0.7 / np.maximum(L, 2.5)); o = np.argsort(-note, 1)[:, :VUES]
        G[c] = {"k": k, "forme": D.shape, "X": X, "qui": np.take_along_axis(v, o, 1), "note": np.take_along_axis(note, o, 1), "cos": np.take_along_axis(co, o, 1)}
        for i in np.unique(G[c]["qui"]):
            J.setdefault(int(i), {})[c] = np.nonzero(G[c]["qui"] == i)
    lin = {c: np.zeros(G[c]["qui"].shape + (3,), np.float32) for c in "gd"}; route = {}
    with ProcessPoolExecutor(3, mp_context=multiprocessing.get_context("spawn")) as ex:
        for i, val, ro in ex.map(rl._photo, [(i, np.vstack([G[c]["X"][j[c][0]] for c in j])) for i, j in J.items()], chunksize=4):
            a = 0; route[i] = ro
            for c, (e, m) in J[i].items():
                lin[c][e, m] = val[a:a + len(e)]; a += len(e)
    W, V, table = {}, {}, lp.lire_table(); LU = {i: table[ids[i]] for i in route}; S0 = LU[next(iter(LU))][1]
    for c in "gd":
        g = G[c]; forme = g["forme"]; n = len(g["k"]); dd, ci = (rl.fin2(A[..., None])[..., 0].ravel()[g["k"]] for A in orientation(P[c])); vert = vegetal(lin[c]); lig, col = np.divmod(g["k"], forme[1]); Z = lp.vraie(lin[c]); f = lp.fiable(lin[c]); Ol = np.zeros(lin[c].shape, np.float32)
        for i, j in J.items():                      # clarté commune : courbe de l'appareil et gain de la photo dans cette direction
            if c in j:
                e, m = j[c]; az, el, D = cp.projeter(g["X"][e], q[i], C[i]); Z[e, m] -= lp.gain(LU[i][0], az); Ol[e, m] = LU[i][2]; vert[e, m] = np.maximum(vert[e, m], cache(i, az, el, D))
        Ol = np.median(Ol, 1)

        def par_photo(val, sig):
            """Lisse une valeur (n, VUES) dans l'image de chaque photo."""
            R = np.zeros_like(val, np.float32)
            for i, j in J.items():
                if c in j:
                    e, m = j[c]; a, b = lig[e], col[e]; a0, b0 = a.min(), b.min(); A, B = np.zeros((2, a.max() - a0 + 1, b.max() - b0 + 1), np.float32); A[a - a0, b - b0] = val[e, m]; B[a - a0, b - b0] = 1; R[e, m] = (gaussian_filter(A, sig) / np.maximum(gaussian_filter(B, sig), 1e-6))[a - a0, b - b0]
            return R
        vs = par_photo(vert, 1.5); bon = f * (1 - pr.lisse(vs, 0.25, 0.65)) * pr.lisse(g["cos"], 0.03, 0.12) + 1e-4; zc = (Z * bon[..., None]).sum(1) / bon.sum(1)[:, None]; w = soleil(zc, Ol, S0, dd, ci, bon.max(1), g["k"], forme)
        l = Z @ LUM; la = l - (log_lumiere(w, S0, Ol, dd, ci) @ LUM)[:, None]; med = (zc - log_lumiere(w, S0, Ol, dd, ci)) @ LUM; med = med[:, None]
        score = par_photo(g["note"] - 0.7 * np.clip(np.abs(la - med), 0, 1.5) - 1.2 * (1 - pr.lisse(g["cos"], 0.10, 0.40)) - 2.5 * (1 - f), 5.0) - 2.2 * vs; mieux = np.zeros_like(score); b = score.argmax(1); mieux[np.arange(n), b] = 1.0; W[c] = {}
        v = np.zeros(forme, np.float32).ravel(); v[g["k"]] = pr.lisse(g["cos"][np.arange(n), b], 0.05, 0.16) * (1 - pr.lisse(vs[np.arange(n), b], 0.25, 0.65)); V[c] = doublure(v.reshape(forme), rl.fines(M[c]))
        for i, j in J.items():
            if c in j:
                e, m = j[c]; a, b = lig[e], col[e]; a0, b0 = a.min(), b.min(); A, B = np.zeros((2, a.max() - a0 + 1, b.max() - b0 + 1), np.float32); A[a - a0, b - b0] = mieux[e, m]; B[a - a0, b - b0] = pr.lisse(g["cos"][e, m], 0.10, 0.34); Q = np.zeros_like(A); Q[a - a0, b - b0] = 1; Zw = np.zeros_like(A); Zw[a - a0, b - b0] = w[e]; W[c][i] = (int(a0), int(b0), np.dstack([(gaussian_filter(A, 0.9) ** 2 + 0.003 * np.exp(-2 * vs.mean())) * B, gaussian_filter(Zw, 1.5) / np.maximum(gaussian_filter(Q, 1.5), 1e-4)]).astype(np.float32))
    return W, {int(i): LU[i] for i in LU}, np.exp(S0 - np.median([LU[i][2] for i in LU], 0)), V


@functools.lru_cache(maxsize=1)
def _soleil_sur_ombre():
    """Ce que le soleil ajoute à la lumière de l'ombre, en logarithmes (R, V, B)."""
    T = list(lp.lire_table().values()); return (T[0][1] - np.median([e[2] for e in T], 0)).astype(np.float32)


def sans_taches(la, den, f):
    """Restes de taches de soleil. La part de soleil est jugée par mailles de 30 cm, plus grosses que les taches sous les arbres : il en restait des plaques orange et trop claires (paroi du
    PK 847). Un point à la fois plus clair ET plus chaud que la roche à un mètre à la ronde, dans le rapport du soleil à l'ombre, est encore au soleil : on retire ce reste.
    Une roche claire est neutre, une terre orange est plus sombre : elles ne changent pas."""
    import cv2
    U = 2 * f; h, w = den.shape; h2, w2 = max(1, h // U), max(1, w // U); fl = pr.flou; d = _soleil_sur_ombre(); ok = (den > 0.0015).astype(np.float32); petit = lambda A: cv2.resize(A, (w2, h2), interpolation=cv2.INTER_AREA)  # noqa: E731
    o = petit(ok); n = np.maximum(fl(o, 1.5), 1e-3); x = np.stack([fl(petit(la[..., k] * ok), 1.5) / n for k in range(3)], -1); l, c = x @ LUM, x[..., 0] - x[..., 2]; r = np.zeros_like(l)
    for _ in range(4):
        q = o * (1 - r) ** 3 + 1e-3 * o + 1e-6; m = fl(q, 36.0); lo, ch = fl(l * q, 36.0) / m, fl(c * q, 36.0) / m; r = np.clip(1.25 * np.minimum((l - lo) / float(d @ LUM), (c - ch) / float(d[0] - d[2])) - 0.10, 0, 1) * o
    return la - cv2.resize(fl(r, 1.0), (w, h), interpolation=cv2.INTER_LINEAR)[..., None] * d


def _resume(n, forme, f):
    """Résumé à 25 cm d'un morceau, taches de soleil retirées (mêmes colonnes que r*.npy)."""
    import cv2
    la, den = (np.load(BRUT / f"{x}{n}.npy").astype(np.float32) for x in ("la", "d")); la = sans_taches(la, den, f); g = pr.MARGE; h, w = den.shape; ok = (den > 0.002).astype(np.float32)[..., None]; l = (la @ LUM)[..., None]
    return cv2.resize(np.concatenate([l * ok, (la - l) * ok, ok], -1)[g:h - g, g:w - g], forme, interpolation=cv2.INTER_AREA)[::-1].transpose(1, 0, 2)


# --- lecture fine ---------------------------------------------------------------------------------------------
@functools.lru_cache(maxsize=3)
def _pyramide(i):
    import cv2
    import chaussee_photos as cp
    import photos360 as p3
    im = cv2.imread(str(p3.PHOTOS / "hd" / f"{cp.poses()[0][i]}.jpg"), cv2.IMREAD_REDUCED_COLOR_2)[..., ::-1].copy(); pyr = [im]                 # en 8 bits : quatre fois moins de mémoire
    for _ in range(2):
        pyr.append(cv2.resize(pyr[-1], None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA))
    return pyr


def _morceau(a):
    """Un morceau de paroi : logarithme de la couleur sans éclairage (h, l, 3) et part vue sans feuillage, à la finesse du morceau ; écrit dans BRUT, avec un résumé à 25 cm."""
    import cv2
    import chaussee_photos as cp
    cv2.setNumThreads(1); n, P0, base, (i0, i1, k0, k1), f, vues, V = a; ids, q, C, sp = cp.poses(); m, texel, U, g = round(rl.PAS / pr.RES) * f, pr.RES / f, 2 * f, pr.MARGE          # U : pixels de 2,5 cm, unité des lissages
    w, h = (i1 - i0) * m + 2 * g, (k1 - k0) * m + 2 * g; col, rang = np.meshgrid(i0 + (np.arange(w) + 0.5 - g) / m, k0 + (h - np.arange(h) - 0.5 - g) / m); B = cv2.remap(_tremble(), (rang * 8 % 512).astype(np.float32), (col * 8 % 512).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP); D = cv2.remap(V, (rang * 2 + B[..., 0]).astype(np.float32), ((col - base[1]) * 2 + B[..., 1]).astype(np.float32), cv2.INTER_NEAREST, borderMode=cv2.BORDER_REPLICATE); col, rang = col + D[..., 0] / 2, rang + D[..., 1] / 2; lire = lambda A: cv2.remap(A, rang.astype(np.float32), (col - base[1]).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)  # noqa: E731
    X = lire(P0).astype(np.float64) + base[0]; num, den = np.zeros((h, w), np.float32), np.zeros((h, w), np.float32); nt, dt = np.zeros((h, w, 3), np.float32), np.zeros((h, w), np.float32); dd, ci = (lire(A) for A in orientation(P0.astype(np.float64))); fl = pr.flou
    for i, (a0, b0, W, Gi, S0, O) in vues.items():
        we = cv2.remap(W, (rang * 2 - b0).astype(np.float32), (col * 2 - a0).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT); we, so = we[..., 0], we[..., 1]; ok = we > 1e-4
        if ok.sum() < 50 * f * f:
            continue
        pyr = _pyramide(i); az, el, _ = cp.projeter(X[ok], q[i], C[i]); D = np.linalg.norm(X[ok] - C[i], axis=1); niv = np.clip(np.round(np.log2(texel / (D * 2 * np.pi / pyr[0].shape[1]))), 0, 2).astype(int); lin = np.zeros((len(D), 3), np.float32)
        for k in range(3):
            for z in range(0, len(D), 30000):
                s = slice(z, z + 30000); u = niv[s] == k
                if u.any():
                    H, Lg = pyr[k].shape[:2]; lin[s][u] = LINEAIRE[cv2.remap(pyr[k], ((az[s][u] / 360 + 0.5) * Lg - 0.5).astype(np.float32)[None], ((0.5 - el[s][u] / 180) * H - 0.5).astype(np.float32)[None], cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)[0]]
        la = lp.vraie(lin) - lp.gain(Gi, az) - log_lumiere(so[ok], S0, O, dd[ok], ci[ok]) + np.log(rl.ENROBE); fi = lp.fiable(lin); v = np.zeros((h, w), np.float32); v[ok] = np.maximum(vegetal(lin), cache(i, az, el, D)); p = (we * (1 - pr.lisse(fl(v, 2.0 * U), 0.15, 0.5)))[ok] * (0.02 + 0.98 * fi); l = la @ LUM; num[ok] += (l * p).astype(np.float32); den[ok] += p.astype(np.float32)
        p = p * fi * fi; nt[ok] += ((la - l[:, None]) * p[:, None]).astype(np.float32); dt[ok] += p.astype(np.float32)          # un pixel brûlé perd d'abord son rouge : sa teinte ne compte pas
    C = np.zeros_like(nt); k = np.full((h, w, 1), 1e-9, np.float32)
    for sig, po in ((60, 0.001), (16, 0.02), (4, 0.2)):          # à défaut, teinte des pixels sains à 1,5 m, puis 40 cm, puis 10 cm
        b = np.maximum(fl(dt, sig * U), 1e-9)[..., None]; C += po * b * np.stack([fl(nt[..., j], sig * U) for j in range(3)], -1) / b; k += po * b
    C = (nt + C) / (dt[..., None] + k); la = ((num / np.maximum(den, 1e-9))[..., None] + C).astype(np.float32)
    ok = (den > 0.002).astype(np.float32)[..., None]; l = (la @ LUM)[..., None]; r = cv2.resize(np.concatenate([l * ok, (la - l) * ok, ok], -1)[g:h - g, g:w - g], (i1 - i0, k1 - k0), interpolation=cv2.INTER_AREA)[::-1].transpose(1, 0, 2)
    np.save(BRUT / f"la{n}.npy", la.astype(np.float16)); np.save(BRUT / f"d{n}.npy", den.astype(np.float16)); np.save(BRUT / f"r{n}.npy", r.astype(np.float32)); return n


def paroi():
    """Relief calculé, et morceaux tels que l'étape 16 les découpera : dans le relevé gardé (roche_lidar.npz), qui doit être à jour."""
    s, P, M = rl.relief(); R, _ = rl.charger()
    if any(R[c][1].shape != M[c].shape or (R[c][1] != M[c]).any() for c in "gd"):
        sys.exit("roche_lidar.npz n'est plus à jour (bords, murets ou relevé changés) : lancer d'abord scripts/roche_lidar.py")
    return s, P, M, pr.morceaux(R)


def main():
    t0 = time.time(); s, P, M, L = paroi(); place, pages = pr.ranger(L); print(f"relief : {time.time() - t0:.0f} s, {len(L)} morceaux, {pages} planches", flush=True)
    ecrire_ecrans(); W, E, rap, V = choisir(P, M); print(f"photos choisies : {len(E)}, soleil / ombre {rap.round(1)}, {time.time() - t0:.0f} s", flush=True); J = []; BRUT.mkdir(parents=True, exist_ok=True)
    for f in BRUT.glob("*.npy"):
        f.unlink()
    for n, m in enumerate(L):
        c, i0, i1, k0, k1, _ = m; e0, e1 = max(0, i0 - LARGE), min(P[c].shape[0] - 1, i1 + LARGE); b0 = P[c][i0, (k0 + k1) // 2].copy(); p0, p1 = max(0, i0 - LOIN), min(P[c].shape[0] - 1, i1 + LOIN); vues = {i: (a0, r0, w, *E[i]) for i, (a0, r0, w) in W[c].items() if a0 <= 2 * p1 and a0 + w.shape[0] > 2 * p0}
        J.append((n, (P[c][p0:p1 + 1] - b0).astype(np.float32), (b0, p0), (e0, e1, k0, k1), pr.finesse(m), vues, V[c][2 * p0:2 * p1 + 2]))
    with ProcessPoolExecutor(3, mp_context=multiprocessing.get_context("spawn")) as ex:
        for q, _ in enumerate(ex.map(_morceau, J, chunksize=3), 1):
            if q % 60 == 0:
                print(f"  {q} morceaux, {time.time() - t0:.0f} s", flush=True)
    print(f"couleurs lues : {time.time() - t0:.0f} s", flush=True); finir(P, M, L, place, pages); print(f"planches écrites : {time.time() - t0:.0f} s")


def _planche(a):
    """Une planche : (numéro, [(morceau, côté, i0, i1, k0, k1, finesse, x, y, colonne 0 calculée, niveau de couleur, genres)]) -> (part vue, mailles)."""
    import cv2
    from PIL import Image
    cv2.setNumThreads(1); n, T = a; pg = np.full((pr.PAGE, pr.PAGE, 3), 118, np.uint8); vu, g, fl = [], pr.MARGE, pr.flou
    for q, c, i0, i1, k0, k1, f, x0, y0, e0, NIV, W in T:
        la, den = (np.load(BRUT / f"{x}{q}.npy").astype(np.float32) for x in ("la", "d")); la = sans_taches(la, den, f); m, U = round(rl.PAS / pr.RES) * f, 2 * f; h, w = den.shape
        ok = pr.lisse(fl((den > 0.0015).astype(np.float32), 1.5 * U), 0.35, 0.8).astype(np.float32); l = la @ LUM; C = la - l[..., None]; col, rang = np.meshgrid(e0 + (np.arange(w) + 0.5 - g) / m, k0 + (h - np.arange(h) - 0.5 - g) / m)
        lire = lambda Z: cv2.remap(Z, rang.astype(np.float32), (col - e0).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)  # noqa: E731
        loin, moy, chm = lire(NIV[..., 0]), lire(NIV[..., 4]), lire(NIV[..., 5:]); ch = np.stack([fl(C[..., k] * ok, 1.2 * U) for k in range(3)], -1) / np.maximum(fl(ok, 1.2 * U), 1e-3)[..., None]
        niv = np.clip(0.3 * loin + 0.7 * moy, np.log(0.11), np.log(0.45)); brut = l - moy + 0.45 * (l - fl(l, 2.0 * U)); fin = np.where(brut < 0, 1.45 * np.tanh(brut / 1.45), 0.85 * np.tanh(brut / 0.88)); G = np.zeros((e0 + W.shape[0], *W.shape[1:]), np.float32); G[e0:] = W; d = pr.detail(G, c, col, rang, 1 / f); sec = 0.8 * np.log(np.clip(d, 0.3, 1.8))
        feu = lire(W[..., 3]) * (1 - ok); niv = niv + feu * 0.5 * (np.log(0.125) - niv); chm = chm + (feu * 0.6)[..., None] * (np.array([0.22, -0.02, -0.52], np.float32) - chm)          # talus de feuilles, là où un buisson cache le sol : litière, et non roche fissurée
        plat = np.maximum(pr.lisse(brut, 0.25, 0.7), pr.lisse(-brut, 0.8, 1.6)) * (1 - pr.lisse(fl(np.abs(brut - fl(brut, 3 * U)), 3 * U), 0.03, 0.12)); fin = fin + 0.75 * plat * sec                                                # zones brûlées ou bouchées de la photo : grain ajouté
        o = ok[..., None]; col_ = np.clip(o * ch + (1 - o) * chm, (0.03, -0.12, -0.72), (0.46, 0.06, -0.09)) * 0.88 + (niv + ok * fin + (1 - ok) * sec)[..., None]; I = (np.clip(rl.srgb(np.exp(col_)), 0, 1) * 255 + 0.5).astype(np.uint8); z = (i0 - e0) * m; I = I[:, z:z + (i1 - i0) * m + 2 * g]; pg[y0:y0 + I.shape[0], x0:x0 + I.shape[1]] = I[:pr.PAGE - y0, :pr.PAGE - x0]; r = ok[:, z:z + (i1 - i0) * m]; vu.append((float(r.mean()) * (i1 - i0) * (k1 - k0), (i1 - i0) * (k1 - k0)))
    Image.fromarray(pg).save(pr.TEX / f"roche_photo_{n:02d}.webp", quality=80, method=5); return np.sum(vu, 0)


def finir(P, M, L, place, pages):
    """Niveau de couleur le long de la route, contraste borné, trous de feuillage comblés, planches écrites (trois à la fois)."""
    from scipy.ndimage import gaussian_filter
    W, _ = pr.genres(P, M); NIV = {}; J = [(q, (min(P[c].shape[0] - 1, i1 + LARGE) - max(0, i0 - LARGE), k1 - k0), pr.finesse(m)) for q, m in enumerate(L) for c, i0, i1, k0, k1, _ in [m]]
    with ProcessPoolExecutor(3, mp_context=multiprocessing.get_context("spawn")) as ex:
        RES_ = list(ex.map(_resume, *zip(*J), chunksize=4))
    for c in "gd":                                 # clarté et teinte moyennes à 5 m près, sur les seuls points vus
        n, K = P[c].shape[0], rl.RANGS; A, B = np.zeros((n, K, 4), np.float32), np.zeros((n, K), np.float32)
        for q, (cc, i0, i1, k0, k1, _) in enumerate(L):
            if cc == c:
                a = i0 - max(0, i0 - LARGE); v = RES_[q]; A[i0:i1, k0:k1] += v[a:a + i1 - i0, :, :4]; B[i0:i1, k0:k1] += v[a:a + i1 - i0, :, 4]
        f = gaussian_filter(B, 20.0); NIV[c] = np.stack([gaussian_filter(A[..., k], 20.0) for k in range(4)], -1) / np.maximum(f, 1e-4)[..., None]; NIV[c][f < 1e-3] = (np.log(0.24), 0.05, 0.0, -0.13); f, h = gaussian_filter(B, 3.0), gaussian_filter(B, 1.2); NIV[c] = np.concatenate([NIV[c], np.where(f > 0.03, gaussian_filter(A[..., 0], 3.0) / np.maximum(f, 1e-4), NIV[c][..., 0])[..., None], np.where(h[..., None] > 0.05, np.stack([gaussian_filter(A[..., k], 1.2) for k in (1, 2, 3)], -1) / np.maximum(h, 1e-4)[..., None], NIV[c][..., 1:])], -1).astype(np.float32)
    T = [[] for _ in range(pages)]
    for q, m in enumerate(L):
        c, i0, i1, k0, k1, _ = m; e0 = max(0, i0 - LARGE); e1 = min(P[c].shape[0], i1 + LARGE + 4); n, x, y = place[q]; T[n].append((q, c, i0, i1, k0, k1, pr.finesse(m), x, y, e0, NIV[c][e0:e1].astype(np.float32), W[c][e0:e1]))
    for f in [*pr.TEX.glob("roche_photo_*.jpg"), *pr.TEX.glob("roche_photo_*.webp")]:
        f.unlink()
    with ProcessPoolExecutor(3, mp_context=multiprocessing.get_context("spawn")) as ex:
        v = np.array(list(ex.map(_planche, enumerate(T))))
    (pr.TEX / "roche_photo.json").write_text(json.dumps({"note": "Morceaux de paroi dans l'ordre des planches : côté, colonnes, rangs, planche, x, y (pixels). Vérifié par paquet_roche.poser.", "morceaux": pr.ordre(L, place)}, ensure_ascii=False).replace("], [", "],\n["), encoding="utf-8", newline="\n")
    print(f"  part vue sur photo : {v[:, 0].sum() / v[:, 1].sum():.2f} ; {pages} planches, {sum(f.stat().st_size for f in pr.TEX.glob('roche_photo_*.webp')) / 1e6:.1f} Mo")


def refinir():
    """Refait les planches depuis la dernière lecture des photos (réglages de couleur, trois minutes)."""
    _, P, M, L = paroi(); finir(P, M, L, *pr.ranger(L))


if __name__ == "__main__":
    refinir() if "couleur" in sys.argv[1:] else main()
