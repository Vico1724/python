"""Talus et parois de roche du bord de route, tirés du nuage LiDAR brut et des photos 360° (27/12/2026).

    python scripts/roche_lidar.py            # relief et couleurs -> data/reference/roche_lidar.npz et .json (1 à 2 min)
    python scripts/roche_lidar.py relief     # relief seul (20 s) ; garde les couleurs si la grille n'a pas changé

Demande du directeur : de la roche seulement là où les photos la montrent, au relief du nuage brut (le MNT à 50 cm rabote les
parois), à la teinte des photos, avec nos propres parois. Méthode :
  - un ruban de chaque côté de la route : une colonne tous les 25 cm le long du bord de l'enrobé, un rang tous les 25 cm de pente
    (longueur mesurée sur le talus : une paroi verticale a donc autant de mailles qu'un sol plat) ;
  - altitude : sol du nuage brut (classe 2, une vingtaine de points par m²) lissé à 14 cm ;
  - part et hauteur de roche nue lues sur chaque photo (data/reference/releve_bords), interpolées le long de la route : dans chaque
    tranche, la roche va aux mailles les plus raides et les plus accidentées, jusqu'à la part lue, et s'arrête à la crête du talus ;
  - couleur : celle de la photo la mieux placée, tous les 12,5 cm, rapportée à celle de l'enrobé dans la même lumière.
Le nuage et les photos ne sont pas dans le dépôt : le résultat, petit, y est gardé ; 08 (terrain) et paquet_roche.py ne lisent que lui.
"""
from __future__ import annotations

import csv
import functools
import json
import multiprocessing
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent)); sys.path.insert(0, str(Path(__file__).resolve().parent / "outils"))
RACINE = Path(__file__).resolve().parents[1]
REF, OUT = RACINE / "data" / "reference", RACINE / "data" / "processed"
FIN, PAS, SIGMA, DD = 0.125, 0.25, 0.14, 0.125     # m : grille du nuage, maille du ruban, lissage, pas de lecture en travers
PORTEE, RANGS, LOT = 15.0, 90, 240.0                # m au-delà du bord ; rangs de 25 cm de pente ; m de route par lot
FICHIER = REF / "roche_lidar.npz"


@functools.lru_cache(maxsize=1)
def rubans():
    """Bords de l'enrobé final tous les 25 cm : PK final, et par côté points, normales vers l'extérieur, altitudes."""
    from scipy.ndimage import gaussian_filter1d
    with open(OUT / "chaussee_precise.csv", encoding="utf-8") as f:
        r = list(csv.DictReader(f))
    pk = np.array([float(v["pk_m"]) for v in r]); s = np.arange(pk[0], pk[-1] + 1e-6, PAS); R = {"s": s, "axe": np.column_stack([np.interp(s, pk, [float(v[k]) for v in r]) for k in ("x_axe", "y_axe")])}
    for c, nom, sg in (("g", "gauche", 1.0), ("d", "droite", -1.0)):
        E = np.column_stack([np.interp(s, pk, [float(v[f"{a}_{nom}"]) for v in r]) for a in "xyz"]); L = gaussian_filter1d(E[:, :2], 6.0, axis=0, mode="nearest"); T = np.gradient(L, axis=0); T /= np.maximum(np.linalg.norm(T, axis=1), 1e-9)[:, None]
        N = gaussian_filter1d(sg * np.column_stack([-T[:, 1], T[:, 0]]), 4.0, axis=0, mode="nearest"); R[c] = (E, N / np.linalg.norm(N, axis=1)[:, None])
    return R


@functools.lru_cache(maxsize=1)
def releves():
    """Relevés photo triés par PK final ; par côté : roche (0..1), hauteur, largeur d'accotement, genre de ce qui suit."""
    import pk_releve
    P, vus = [], set()
    for f in sorted((REF / "releve_bords").glob("bords_*.json")):
        P += json.loads(f.read_text(encoding="utf-8"))
    P = [e for e in P if not (e["photo"] in vus or vus.add(e["photo"]))]; pk = pk_releve.convertir([e["pk"] for e in P]); o = np.argsort(pk); P = [P[k] for k in o]; n = lambda v: float(v or 0)  # noqa: E731
    R = {"pk": pk[o]}
    for c in "gd":
        ap = np.array([e[c].get("apres") or "" for e in P]); ro = np.array([n(e[c].get("roche")) / 100 for e in P])
        R[c] = {"roche": np.where(ap == "paroi", np.maximum(ro, 0.6), ro), "h": np.array([max(n(e[c].get("hroche")), 0.4) for e in P]), "larg": np.array([min(n(e[c].get("larg")), 6.0) for e in P]), "apres": ap}
    return R


def murets():
    """Murs de pierres sèches relevés à la main (data/reference/murets.json)."""
    f = REF / "murets.json"; return json.loads(f.read_text(encoding="utf-8"))["murets"] if f.exists() else []


def corrections():
    """Relecture à l'œil du masque (data/reference/roche_corrections.json) : « otees » = pas de roche ici ; « pleines » = tout ce qui y est raide est de la roche. Zones : cote, pk_debut_m, pk_fin_m,
    de_m et a_m (distance au bord), haut_mini_m et haut_maxi_m (au-dessus du bord), pente_mini_deg."""
    f = REF / "roche_corrections.json"; return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


def _zone(m, s, d, h):
    return ((s >= m["pk_debut_m"]) & (s <= m["pk_fin_m"]))[:, None] & (d >= m.get("de_m", 0.0)) & (d <= m.get("a_m", PORTEE)) & (h >= m.get("haut_mini_m", -9.0)) & (h <= m.get("haut_maxi_m", 99.0))


def lot(a):
    """Ruban d'un lot de route (PK final a à a + LOT) : par côté, positions (colonnes, rangs, 3) et masque de roche."""
    import lidar_brut as lb
    import pk_releve
    from scipy.ndimage import gaussian_filter, gaussian_filter1d, map_coordinates
    from scipy.spatial import cKDTree
    V = rubans(); R = releves(); s = V["s"]; J = np.flatnonzero((s >= a - 10) & (s < a + LOT + 10)); u0, u1 = pk_releve.convertir([max(a - 10, s[0]), min(a + LOT + 10, s[-1])], de="final", vers="releve")
    D = lb.troncon(u0 - 25, u1 + 25); k = np.isin(D["classe"], (2, 17)); X = D["xyz"][k]; del D; lo, hi = V["axe"][J].min(0) - 24, V["axe"][J].max(0) + 24; X = X[((X[:, :2] > lo) & (X[:, :2] < hi)).all(1)]
    o = np.floor(lo); n = np.ceil((hi - o) / FIN).astype(int) + 2; i = np.rint((X[:, :2] - o) / FIN).astype(int); z0 = float(np.median(X[:, 2])); S, C = np.zeros(n, np.float32), np.zeros(n, np.float32); np.add.at(S, (i[:, 0], i[:, 1]), X[:, 2] - z0); np.add.at(C, (i[:, 0], i[:, 1]), 1.0)
    S2, C2 = gaussian_filter(S, 3.2 * SIGMA / FIN), gaussian_filter(C, 3.2 * SIGMA / FIN); S, C = gaussian_filter(S, SIGMA / FIN), gaussian_filter(C, SIGMA / FIN); w = np.clip(C / 0.08, 0, 1); Z = w * S / np.maximum(C, 1e-6) + (1 - w) * S2 / np.maximum(C2, 1e-6)
    gx, gy = np.gradient(gaussian_filter(Z, 2.0), FIN); pente = np.degrees(np.arctan(np.hypot(gx, gy))); rug = np.sqrt(gaussian_filter((Z - gaussian_filter(Z, 6.0)) ** 2, 4.0)); vide = C2 < 0.002
    lire = lambda A, P, ordre=1: map_coordinates(A, [(P[..., 0] - o[0]) / FIN, (P[..., 1] - o[1]) / FIN], order=ordre, mode="nearest")  # noqa: E731
    arbre = cKDTree(V["axe"][::2]); d = np.arange(0, PORTEE + 1e-6, DD); rng = np.random.default_rng(int(a) + 5000); out = {}
    for c in "gd":
        E, N = V[c][0][J], V[c][1][J]; P = E[:, None, :2] + N[:, None] * d[None, :, None]; demi = np.linalg.norm(E[:, :2] - V["axe"][J], axis=1); loin = arbre.query(P.reshape(-1, 2))[0].reshape(P.shape[:2]); bon = np.logical_and.accumulate(loin > 0.78 * (d + demi[:, None]) - 0.2, axis=1) & (lire(vide.astype(np.float32), P) < 0.5)
        z = lire(Z, P); h = z - (E[:, 2:] - z0); L = R[c]; ro, H, la = (np.interp(s[J], R["pk"], L[q]) for q in ("roche", "h", "larg")); br = gaussian_filter(rng.normal(size=h.shape), (6.0, 12.0)); br /= br.std()
        sc = lire(pente, P) + 60.0 * np.clip(lire(rug, P), 0, 0.25) + 4.0 * br; zone = bon & (d > np.maximum(0.5 * la, 0.15)[:, None]) & (h < H[:, None] + 0.6) & (h > -0.6) & (ro > 0.08)[:, None]
        pe = lire(pente, P); zone |= bon & (d > 0.12) & (pe > 38.0) & (h > 0.12) & (h < H[:, None] + 0.6) & (ro > 0.30)[:, None]          # 29/12 : front rocheux au ras de l'enrobé (PK 36 à 90 à droite), plus près que l'accotement lu
        # crête : première rupture de pente (moins de 22°) passé 60 % de la hauteur lue sur la photo ; au-dessus, ce n'est plus la roche vue
        hs = gaussian_filter1d(h, 4.0, axis=0); p1 = (hs[:, 8:] - hs[:, :-8]) / (8 * DD); cr = (p1 < 0.40) & (hs[:, :-8] >= 0.6 * H[:, None]); fin = np.where(cr.any(1), d[np.argmax(cr, 1)] + 0.35, PORTEE); fin = np.minimum(fin, np.interp(np.arange(len(fin)), np.arange(len(fin)), gaussian_filter1d(fin, 4.0) + 0.8)); zone &= d[None] < fin[:, None] + 0.2 * br
        aire = np.sqrt(1 + np.gradient(h, DD, axis=1) ** 2); F = np.zeros(h.shape, bool)
        for u in range(0, len(J), 8):
            v = slice(max(u - 20, 0), u + 28); zz = zone[v]
            if zz.any():
                q = sc[v][zz]; g = np.argsort(-q); cum = np.cumsum(aire[v][zz][g]); r = ro[min(u + 4, len(J) - 1)]; seuil = q[g][min(np.searchsorted(cum, r * cum[-1]), len(g) - 1)]; F[u:u + 8] = zone[u:u + 8] & (sc[u:u + 8] >= max(seuil, 24.0 - 10.0 * min(max((r - 0.5) / 0.2, 0.0), 1.0)))          # talus de marne nue : roche même en pente douce, si la photo la montre partout
        for m in murets():                                   # murs de pierres sèches : zones données, sur leur partie raide
            if m["cote"] == c:
                F |= bon & ((s[J] >= m["pk_debut_m"]) & (s[J] <= m["pk_fin_m"]))[:, None] & (d >= m["de_m"]) & (d <= m["a_m"]) & (lire(pente, P) > 20)
        for m in corrections().get("pleines", []):
            if m["cote"] == c:
                F |= bon & _zone(m, s[J], d[None], h) & (pe > m.get("pente_mini_deg", 25.0))
        W = np.concatenate([np.zeros((len(J), 1)), np.cumsum(np.hypot(DD, np.diff(gaussian_filter1d(h, 1.0, axis=0), axis=1)), 1)], 1); W = gaussian_filter1d(W, 4.0, axis=0); vk = np.arange(RANGS) * PAS
        dk = np.stack([np.interp(vk, W[q], d, right=np.nan) for q in range(len(J))]); ok = np.isfinite(dk); dk = np.where(ok, dk, PORTEE); Q = E[:, None, :2] + N[:, None] * dk[..., None]; zq = lire(Z, Q)
        col = np.broadcast_to(np.arange(len(J))[:, None], dk.shape); M = map_coordinates(F.astype(np.float32), [col, dk / DD], order=1) > 0.5; coeur = (s[J] >= a) & (s[J] < a + LOT)
        out[c] = (J[coeur], np.concatenate([Q, zq[..., None] + z0], -1)[coeur], (M & ok)[coeur], bon[:, 0][coeur])
    return out


def nettoyer(M):
    """Taches trop petites, trous et dentelures retirés, sur le ruban entier."""
    from scipy.ndimage import binary_closing, binary_opening, label
    e = np.ones((3, 3), bool); G = np.pad(M, 3); G = binary_closing(G, e, iterations=2); G = binary_opening(G, e, iterations=1)[3:-3, 3:-3]
    t, n = label(G); T = np.bincount(t.ravel()); T[0] = 0; G &= T[t] * PAS * PAS > 0.9; t, n = label(~G); T = np.bincount(t.ravel()); return G | ((~G) & (T[t] * PAS * PAS < 0.4))


def _taches(M, mini=0.9):
    """Cellules des taches d'au moins `mini` m² (les restes d'une zone ôtée à la main disparaissent)."""
    from scipy.ndimage import label
    t, n = label(M); T = np.bincount(t.ravel()); T[0] = 0; return (T * PAS * PAS > mini)[t], n


def combler(P, M, long_m=4.0, pente_mini=50.0):
    """Creux de moins de quatre mètres au milieu d'une paroi, là où le laser n'a presque pas reçu de points (dalle lisse, angle mort) : si le relief y est aussi
    raide que la roche voisine, c'est de la roche. Vu au PK 2686 : un pan de terre lisse au milieu d'une grande dalle blanche. La surface est tendue
    entre les deux bords là où la mesure s'en écarte. Rend (positions, masque)."""
    from scipy.ndimage import binary_closing, gaussian_filter, label
    n, R = M.shape; m = int(long_m / PAS); G = binary_closing(np.pad(M, ((m + 4, m + 4), (0, 0))), np.ones((m + 1, 1), bool))[m + 4:-m - 4] & ~M
    def pente(A):
        v = A[:, 2:] - A[:, :-2]; o = np.zeros(A.shape[:2]); o[:, 1:-1] = np.degrees(np.arctan2(v[..., 2], np.hypot(v[..., 0], v[..., 1]))); return gaussian_filter(o, 1.0)
    idx = np.broadcast_to(np.arange(n)[:, None], M.shape); g = np.maximum.accumulate(np.where(M, idx, -10 ** 6), 0); d = np.minimum.accumulate(np.where(M, idx, 10 ** 6)[::-1], 0)[::-1]; i, k = np.nonzero(G)
    if not len(i):
        return P, M
    w = ((i - g[i, k]) / np.maximum(d[i, k] - g[i, k], 1))[:, None]; T = P[g[i, k], k] * (1 - w) + P[d[i, k], k] * w; e = np.linalg.norm(T - P[i, k], axis=1); U = P.copy(); U[i, k] = T; p0, p1 = pente(P)[i, k], pente(U)[i, k]
    F = np.zeros_like(M); q = (p0 > pente_mini) | ((p1 > pente_mini + 8) & (e < 0.8)); F[i[q], k[q]] = True; t, _ = label(F, np.ones((3, 3))); c = np.bincount(t.ravel()); c[0] = 0; F &= c[t] >= 10; q = F[i, k]; i, k = i[q], k[q]; v = np.clip((e[q] - 0.25) / 0.4, 0, 1)[:, None]
    P = P.copy(); P[i, k] = P[i, k] * (1 - v) + T[q] * v; return P, M | F


def autour(M, devant=5, colonnes=5):
    """Sol voisin de la roche, sur le ruban : du bord de l'enrobé jusqu'à un peu plus d'un mètre au-delà du dernier rang de roche."""
    from scipy.ndimage import maximum_filter1d
    k = np.where(M.any(1), RANGS - np.argmax(M[:, ::-1], 1) + devant, 0); k = maximum_filter1d(k, 2 * colonnes + 1); return (np.arange(RANGS)[None] < k[:, None]) & ~M


def relief():
    V = rubans(); s = V["s"]; A = np.arange(np.floor(s[0] / LOT) * LOT, s[-1], LOT); P = {c: np.zeros((len(s), RANGS, 3)) for c in "gd"}; M = {c: np.zeros((len(s), RANGS), bool) for c in "gd"}
    with ProcessPoolExecutor(3) as ex:
        for r in ex.map(lot, A):
            for c in "gd":
                P[c][r[c][0]], M[c][r[c][0]] = r[c][1], r[c][2]
    for c in "gd":
        P[c], M[c] = combler(P[c], nettoyer(M[c])); E, N = V[c]; d = ((P[c][..., :2] - E[:, None, :2]) * N[:, None]).sum(2); h = P[c][..., 2] - E[:, None, 2]
        for m in corrections().get("otees", []):
            if m["cote"] == c:
                M[c] &= ~_zone(m, s, d, h)
        t, _ = _taches(M[c]); M[c] &= t
    return s, P, M


# --- couleurs -------------------------------------------------------------------------------------------------
def fin2(A):
    """Tableau du ruban doublé dans les deux sens (12,5 cm)."""
    B = np.empty((2 * A.shape[0] - 1,) + A.shape[1:]); B[::2] = A; B[1::2] = (A[1:] + A[:-1]) / 2; C = np.empty((B.shape[0], 2 * B.shape[1] - 1) + B.shape[2:]); C[:, ::2] = B; C[:, 1::2] = (B[:, 1:] + B[:, :-1]) / 2; return C


def _photo(a):
    """Couleurs linéaires (R, V, B) lues sur une photo aux points demandés, et enrobé au soleil et à l'ombre de la même photo."""
    import cv2
    import chaussee_photos as cp
    import photos360 as p3
    cv2.setNumThreads(1); i, Q = a; ids, q, C, sp = cp.poses(); im = cv2.imread(str(p3.PHOTOS / "hd" / f"{ids[i]}.jpg"), cv2.IMREAD_REDUCED_COLOR_4)[..., ::-1].astype(np.float32) / 255; im = np.where(im <= 0.04045, im / 12.92, ((im + 0.055) / 1.055) ** 2.4).astype(np.float32)
    pyr = [im]
    for _ in range(3):
        pyr.append(cv2.resize(pyr[-1], None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA))

    def lire(P):
        az, el, _ = cp.projeter(P, q[i], C[i]); D = np.linalg.norm(P - C[i], axis=1); px = D * 2 * np.pi / im.shape[1]; niv = np.clip(np.round(np.log2(0.055 / px)), 0, 3).astype(int); r = np.zeros((len(P), 3), np.float32)
        for k in range(4):
            m = niv == k
            if m.any():
                h, w = pyr[k].shape[:2]; r[m] = cv2.remap(pyr[k], ((az[m] / 360 + 0.5) * w - 0.5).astype(np.float32)[None], ((0.5 - el[m] / 180) * h - 0.5).astype(np.float32)[None], cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)[0]
        return r
    ds, t = np.meshgrid(np.concatenate([np.arange(-16, -4.9, 0.5), np.arange(5, 16.1, 0.5)]), np.arange(-1.5, 1.6, 0.5)); ss = sp[i] + ds.ravel(); x, y = cp.sur_axe(ss, t.ravel()); P = np.column_stack([x, y, cp.altitude(ss, t.ravel(), x, y)]); route = lire(P)
    return i, lire(Q), route


def couleurs(s, P, M):
    """Par côté : couleur brute (linéaire) tous les 12,5 cm, sur les mailles de roche élargies d'un rang."""
    import chaussee_photos as cp
    from scipy.ndimage import binary_dilation
    ids, q, C, sp = cp.poses(); T, I = {}, {}
    for c in "gd":
        F = fin2(P[c]); D = fin2(binary_dilation(M[c], np.ones((3, 3), bool)).astype(float)) > 0.4; du, dv = np.gradient(F, axis=0), np.gradient(F, axis=1); N = np.cross(du, dv); N /= np.maximum(np.linalg.norm(N, axis=2), 1e-9)[..., None]; N *= np.sign(N[..., 2:] + 1e-9)
        k = np.flatnonzero(D.ravel()); X, NN = F.reshape(-1, 3)[k], N.reshape(-1, 3)[k]; best = np.full(len(k), -1.0); qui = np.zeros(len(k), int)
        from scipy.spatial import cKDTree
        d, v = cKDTree(C[:, :2]).query(X[:, :2], k=8)
        for m in range(8):
            r = C[v[:, m]] - X; L = np.linalg.norm(r, axis=1); co = (r * NN).sum(1) / L; note = np.clip(co, 0.02, 1) ** 0.7 / np.maximum(L, 2.5); g = note > best; best[g], qui[g] = note[g], v[g, m]
        T[c] = (k, D.shape, X, qui)
    J = []
    for i in np.unique(np.concatenate([T[c][3] for c in "gd"])):
        J.append((int(i), np.vstack([T[c][2][T[c][3] == i] for c in "gd"])))
    R = {c: np.zeros((len(T[c][0]), 3), np.float32) for c in "gd"}; route = {}
    with ProcessPoolExecutor(3, mp_context=multiprocessing.get_context("spawn")) as ex:       # « fork » se bloque après OpenCV
        for i, val, ro in ex.map(_photo, J, chunksize=4):
            n = int((T["g"][3] == i).sum()); R["g"][T["g"][3] == i], R["d"][T["d"][3] == i] = val[:n], val[n:]; route[i] = ro
    return {c: {"k": T[c][0], "forme": T[c][1], "photo": T[c][3], "lin": R[c]} for c in "gd"}, route


LUM = np.array([0.2126, 0.7152, 0.0722])
ENROBE = np.array([0.214, 0.205, 0.187])           # albédo linéaire admis pour l'enduit gris de la D480 (sRVB 0,50 0,49 0,47)


def srgb(c):
    c = np.clip(c, 0, None); return np.where(c <= 0.0031308, 12.92 * c, 1.055 * c ** (1 / 2.4) - 0.055)


def flou(A, W, sig):
    from scipy.ndimage import gaussian_filter
    n = gaussian_filter(W, sig); return np.stack([gaussian_filter(A[..., k] * W, sig) for k in range(A.shape[-1])], -1) / np.maximum(n, 1e-6)[..., None], n


def lumieres(photos, route):
    """Enrobé au soleil et à l'ombre de chaque photo (linéaire) : deux groupes de clarté ; valeurs des voisines quand un groupe manque."""
    n = len(photos); S, O = np.full((n, 3), np.nan), np.full((n, 3), np.nan); L = route @ LUM
    for i in range(n):
        l = np.log(np.maximum(L[i], 1e-4)); o = np.argsort(l); l = l[o]; k = np.arange(8, len(l) - 8); m = [abs(l[j:].mean() - l[:j].mean()) - 0.9 * (l[j:].std() + l[:j].std()) for j in k]; j = int(k[int(np.argmax(m))])
        if l[j:].mean() - l[:j].mean() > 0.75:
            O[i], S[i] = np.median(route[i][o[:j]], 0), np.median(route[i][o[j:]], 0)
        else:                                       # une seule lumière : le bleu dit laquelle (l'ombre, éclairée par le ciel, est plus bleue)
            c = np.median(route[i], 0); (O if c[2] / c[0] > 0.80 else S)[i] = c
    r = np.nanmedian(S / O, 0); return np.where(np.isnan(S), O * r, S), np.where(np.isnan(O), S / r, O), r


def albedo(forme, k, photo, lin, photos, S, O):
    """Couleur de la roche sans lumière ni ombre ni feuillage, tous les 12,5 cm (sRVB, uint8), et mailles lues."""
    from scipy.ndimage import binary_dilation, gaussian_filter
    ix = np.searchsorted(photos, photo); T = forme[0] * forme[1]; pleine = lambda v: (lambda A: (A.__setitem__(k, v), A)[1])(np.zeros((T,) + v.shape[1:], np.float32)).reshape(forme + v.shape[1:])     # noqa: E731
    l, ls, lo = (np.log(np.maximum(v @ LUM, 1e-5)) for v in (lin, S[ix], O[ix])); mx, mn = lin.max(1), np.maximum(lin.min(1), 1e-6); sat = (mx - mn) / np.maximum(mx, 1e-6); r, g, b = lin.T; e = np.maximum(mx - mn, 1e-9)
    t = np.where(mx == r, (g - b) / e, np.where(mx == g, 2 + (b - r) / e, 4 + (r - g) / e)) * 60 % 360; V = pleine(np.ones(len(k), np.float32)) > 0; blanc = pleine((mx > 0.93).astype(np.float32)) > 0
    # part de soleil, lue sur la clarté moyenne à 60 cm près (point par point, elle ferait des taches bleues et orange)
    W0 = V.astype(np.float32); lm = flou(pleine(l)[..., None], W0, 4.0)[0][..., 0][V]; w = 1 / (1 + np.exp(-(lm - (0.55 * ls + 0.45 * lo + 0.12)) / 0.30)); ill = np.exp(w[:, None] * np.log(np.maximum(S[ix], 1e-5)) + (1 - w[:, None]) * np.log(np.maximum(O[ix], 1e-5)))
    a = lin / np.maximum(ill, 1e-6) * ENROBE; mxa, mna = a.max(1), a.min(1); tv = ((t > 50) & (t < 190) & (sat > 0.42)); G = pleine(tv.astype(np.float32)) > 0; A = pleine(a.astype(np.float32)); ok = V & ~binary_dilation(gaussian_filter(G.astype(np.float32), 1.0) > 0.45, iterations=1)
    lA = np.log(np.maximum(A, 1e-3)); L = lA @ LUM.astype(np.float32); C = lA - L[..., None]; C[blanc] = (0.03, 0.0, -0.09); X = np.concatenate([L[..., None], C], -1); W = ok.astype(np.float32); moy, n1 = flou(X, W, 6.0); loin, n2 = flou(X, W, 40.0)
    p = np.clip(n1 / 0.10, 0, 1)[..., None]; moy = p * moy + (1 - p) * np.where(n2[..., None] > 1e-3, loin, np.array([np.log(0.27), 0.03, 0.0, -0.09])); niv = np.clip(np.where(n2 > 1e-3, 0.6 * loin[..., 0] + 0.4 * moy[..., 0], np.log(0.27)), np.log(0.19), np.log(0.42))
    fin = np.where(ok, np.clip(L - moy[..., 0], -1.0, 0.6) * 0.8, 0.0); proche, n0 = flou(C, W, 1.2); q = np.clip(n0 / 0.35, 0, 1)[..., None]; ch = q * proche + (1 - q) * moy[..., 1:]
    ch = np.clip(ch, (-0.06, -0.12, -0.50), (0.42, 0.06, 0.04)) * 0.78         # la roche va du gris clair à la terre rouge, jamais au bleu ni au vert
    return (np.clip(srgb(np.exp(ch + (niv + fin)[..., None])), 0, 1) * 255 + 0.5).astype(np.uint8), V, ok


# --- fichiers gardés ----------------------------------------------------------------------------------------------
PLIS = 8                                          # l'image déroulée (50 000 x 179) est pliée en huit bandes


def fines(M):
    """Mailles de 12,5 cm coloriées : la roche, élargie d'un rang."""
    from scipy.ndimage import binary_dilation
    return fin2(binary_dilation(M, np.ones((3, 3), bool)).astype(float)) > 0.4


def plier(A):
    n = int(np.ceil(len(A) / PLIS)); B = np.concatenate([A, np.repeat(A[-1:], n * PLIS - len(A), 0)]); return np.concatenate(np.split(B, PLIS), 1).transpose(1, 0, 2)


def deplier(I, forme):
    return np.concatenate(np.split(I.transpose(1, 0, 2), PLIS, 1), 0)[:forme[0]]


def charger():
    """Relit le relevé : {côté: (positions (colonnes, rangs, 3) en Lambert-93, masque, couleurs sRVB tous les 12,5 cm)}, PK de la colonne 0."""
    from PIL import Image
    d = np.load(FICHIER); out = {}; n = int(d["colonnes"])
    for c in "gd":
        P, M = np.zeros((n, RANGS, 3)), np.zeros((n, RANGS), bool); i, k = d[f"{c}_col"], d[f"{c}_rang"]; P[i, k] = d["origine"] + d[f"{c}_xyz_cm"] / 100.0; M[i, k] = True
        f = REF / "textures_projet" / f"roche_couleurs_{c}.jpg"; out[c] = (P, M, deplier(np.asarray(Image.open(f).convert("RGB")), (2 * n - 1, 2 * RANGS - 1)) if f.exists() else None)
    return out, float(d["pk0"])


def sol_voisin():
    """{côté: (positions, masque)} du sol voisin des parois, au relief du nuage brut (vide si le relevé est ancien)."""
    d = np.load(FICHIER); out = {}; n = int(d["colonnes"])
    for c in "gd":
        P, M = np.zeros((n, RANGS, 3)), np.zeros((n, RANGS), bool)
        if f"{c}s_col" in d.files:
            i, k = d[f"{c}s_col"], d[f"{c}s_rang"]; P[i, k] = d["origine"] + d[f"{c}s_xyz_cm"] / 100.0; M[i, k] = True
        out[c] = (P, M)
    return out


def main():
    t0 = time.time(); s, P, M = relief(); D = {}; o = np.floor(P["g"][:, 0].min(0)) - 40
    for c in "gd":
        i, k = np.nonzero(M[c]); D |= {f"{c}_col": i.astype(np.uint16), f"{c}_rang": k.astype(np.uint8), f"{c}_xyz_cm": np.rint((P[c][i, k] - o) * 100).astype(np.int32)}
        i, k = np.nonzero(autour(M[c]) & (P[c][..., 2] != 0)); D |= {f"{c}s_col": i.astype(np.uint16), f"{c}s_rang": k.astype(np.uint8), f"{c}s_xyz_cm": np.rint((P[c][i, k] - o) * 100).astype(np.int32)}
    J = {"description": "roche nue du bord de route : ruban de mailles de 25 cm (le long du bord, puis de la pente), relief du nuage LiDAR brut ; scripts/roche_lidar.py", "surface_m2": {c: round(float(M[c].sum()) * PAS * PAS) for c in "gd"},
         "part_des_bords": {c: round(float(M[c].any(1).mean()), 3) for c in "gd"}, "hauteur_max_m": round(max(float((P[c][..., 2] - P[c][:, :1, 2])[M[c]].max()) for c in "gd"), 1)}
    print(f"relief : {time.time() - t0:.0f} s", J["surface_m2"], J["part_des_bords"], J["hauteur_max_m"], flush=True)
    np.savez_compressed(FICHIER, origine=o, pas=PAS, pk0=s[0], colonnes=len(s), **D)
    if "relief" not in sys.argv[1:]:
        from PIL import Image
        K, route = couleurs(s, P, M); ph = np.array(sorted(route)); S, O, rap = lumieres(ph, np.array([route[i] for i in ph])); J["photos"] = len(ph); J["enrobe_soleil_sur_ombre"] = rap.round(2).tolist(); J["couleur_mediane_srvb"] = {}
        for c in "gd":
            A, _, ok = albedo(K[c]["forme"], K[c]["k"], K[c]["photo"], K[c]["lin"], ph, S, O); J["couleur_mediane_srvb"][c] = np.median(A[ok], 0).tolist()
            Image.fromarray(plier(A)).save(REF / "textures_projet" / f"roche_couleurs_{c}.jpg", quality=90, subsampling=0, optimize=True)
        print(f"couleurs : {len(ph)} photos, {time.time() - t0:.0f} s", flush=True)
    (REF / "roche_lidar.json").write_text(json.dumps(J, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
