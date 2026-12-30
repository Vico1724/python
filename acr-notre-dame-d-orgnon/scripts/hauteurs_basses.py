"""Hauteur des plantes basses du bord, lue sur les photos 360° (30/12/2026).

Pourquoi : volumes_photos.py dit, cube par cube, où une photo voit une surface, avec une tolérance d'un dixième de la distance le long du regard. Sur un talus qui
monte, cette tolérance place des « surfaces » jusqu'à 0,75 m au-dessus d'une litière nue : un tapis de lierre et de jeunes pousses de 10 à 40 cm devenait des
buissons de 1 à 2 m (PK 400 et 501, côté droit). Ici, chaque pixel donne la hauteur de ce qu'il voit au-dessus du sol laser, une fois la carte de profondeur
recalée sur le sol nu de la même image (litière, terre, gravier : leur vraie distance est connue). On garde, par case de 50 cm, la part de vert et sa hauteur.

  python scripts/hauteurs_basses.py lire [processus]    # cloud seulement (photos et cartes de profondeur) -> data/reference/hauteurs_basses.npz (petit), lu par 10b et par nappes.py
  python scripts/hauteurs_basses.py voir pk0 pk1 g|d    # coupe en travers : part de vert et hauteur, par 50 cm depuis le bord
"""
from __future__ import annotations

import functools
import sys
import time
from pathlib import Path

import numpy as np

RACINE = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(RACINE / "scripts")); sys.path.insert(0, str(RACINE / "scripts" / "outils"))
FICHIER = RACINE / "data" / "reference" / "hauteurs_basses.npz"; BRUT = Path("/home/user/donnees/journaux/hauteurs_basses.npz")
PAS, RANGS, PK0, PK1 = 0.5, 14, -120.0, 6160.0                                        # cases de 50 cm, 7 m depuis le bord
TRANCHES = np.array([-0.6, 0.15, 0.30, 0.45, 0.65, 0.90, 1.25, 1.75, 2.5, 3.5])       # hauteurs au-dessus du sol (m) ; plus haut : houppiers
LOIN = 11.0                                                                          # au-delà, la profondeur du réseau n'est plus assez sûre


def _lot(L):
    """Comptes (deux classes : vert, le reste) par côté, case et tranche de hauteur, d'un lot de vues."""
    import cv2
    import chaussee_photos as cp
    import plantes_du_bord as pb
    import profondeur_photos as pp
    import sol_des_photos as sp
    import troncs_profondeur as tr
    import lumiere_photos as lp
    cv2.setNumThreads(1); ids, _, C, _ = cp.poses(); mnt = cp._mnt(); B = pb.bords(); T = lp.lire_table(); n = int((PK1 - PK0) / PAS); N = np.zeros((2, n, RANGS, 2, len(TRANCHES) - 1), np.float32); bilan = []
    for i, c in L:
        E = tr.profondeur(i, c)
        if E is None or ids[i] not in T:
            continue
        Z = tr.sol(i, c); q = E[3::6, 3::6]; R = pp.rayons(pp.cap(i, c))[3::6, 3::6]; im = pp.vue(i, c)[..., ::-1]; s = im.astype(np.float32) / 255; lin = np.where(s < 0.04045, s / 12.92, ((s + 0.055) / 1.055) ** 2.4)
        G, S0, O = T[ids[i]]; g = np.exp(lp.gain(G, 90.0 if c == "g" else -90.0)); V = [cv2.blur(v, (5, 5))[3::6, 3::6] for v in sp.classes(cv2.GaussianBlur(lin, (0, 0), 1.0), np.exp(S0) * g, np.exp(O) * g, 0.5)[:3]]
        ok = np.isfinite(q) & (q < LOIN) & (q > 1.0); P = C[i] + q[..., None] * R; net = ok & np.isfinite(Z) & (Z < LOIN) & (V[0] < 0.15) & (V[1] + V[2] > 0.35)
        if net.sum() < 60:                                                            # pas de sol nu à l'image : rien pour recaler, la vue ne compte pas
            bilan.append((i, c, 0, 0, 0)); continue
        # la profondeur du sol nu est connue : écart (log) en plan incliné sur l'image, ajusté sans les troncs ni ce qui dépasse
        v, u = np.nonzero(net); r = np.log(q[net] / Z[net]); X = np.column_stack([np.ones(len(u)), u / 140.0 - 0.5, v / 101.0 - 0.75]); w = 1.0 / (1.0 + (r - np.median(r)) ** 2 / 0.05 ** 2); k = np.array([np.median(r), 0.0, 0.0])
        for _ in range(12):
            A = X.T * w; k = np.linalg.solve(A @ X + np.diag([0.02, 0.6, 0.6]) * len(u) * 0.05, A @ r); e = r - X @ k; w = 1.0 / (1.0 + (e / 0.06) ** 2) ** 1.5
        VV, UU = np.mgrid[0:q.shape[0], 0:q.shape[1]]; q = q * np.exp(-np.clip(k[0] + k[1] * (UU / 140.0 - 0.5) + k[2] * (VV / 101.0 - 0.75), -0.45, 0.45)); bilan.append((i, c, float(k[0]), float(np.median(np.abs(e))), int(net.sum())))
        P = C[i] + q[..., None] * R; ok &= q > 1.0; p = P[ok]; h = p[:, 2] - mnt(p[:, 0], p[:, 1]); g = (h > TRANCHES[0]) & (h < TRANCHES[-1]); p, h = p[g], h[g]; vert = V[0][ok][g] > 0.5; pk, t, b, _ = pb.au_bord(p[:, :2], B); m = ((t < 0) == (c == "g")) & (b >= 0) & (b < RANGS * PAS) & (pk >= PK0) & (pk < PK1)
        np.add.at(N, (0 if c == "g" else 1, ((pk[m] - PK0) / PAS).astype(int), (b[m] / PAS).astype(int), np.where(vert[m], 0, 1), np.digitize(h[m], TRANCHES[1:-1])), 1.0)
    return N, bilan


def lire(fils=3, n0=0, n1=None):
    import multiprocessing as mp
    from concurrent.futures import ProcessPoolExecutor
    import chaussee_photos as cp
    t0 = time.time(); n1 = n1 or len(cp.poses()[0]); L = [(i, c) for i in range(n0, n1) for c in "gd"]; N = 0.0; bilan = []
    with ProcessPoolExecutor(fils, mp_context=mp.get_context("spawn")) as ex:
        for a, b in ex.map(_lot, [L[k:k + 60] for k in range(0, len(L), 60)]):
            N = N + a; bilan += b
    b = np.array([x[2:] for x in bilan]); print(f"{len(bilan)} vues, {int((b[:, 2] == 0).sum())} sans sol nu ; recalage médian {np.exp(np.median(b[b[:, 2] > 0, 0])):.3f}, 5-95 % {np.exp(np.percentile(b[b[:, 2] > 0, 0], [5, 95])).round(2)} ; reste {np.median(b[b[:, 2] > 0, 1]):.3f} ; {time.time() - t0:.0f} s"); return N


def ecrire(N):
    """Comptes ramenés à des octets (racine carrée, 255 au plus), pour un petit fichier."""
    np.savez_compressed(FICHIER, n=np.minimum(np.round(4.0 * np.sqrt(N)), 255).astype(np.uint8), pk0=PK0, pas=PAS, tranches=TRANCHES)


@functools.lru_cache(maxsize=1)
def charger():
    """Comptes de pixels (côté, case en long, case en travers, vert/reste, tranche de hauteur), lissés sur les cases voisines ; None sans le fichier."""
    if not FICHIER.exists():
        return None
    from scipy.ndimage import gaussian_filter
    return gaussian_filter((np.load(FICHIER)["n"].astype(np.float32) / 4.0) ** 2, (0, 0.8, 0.5, 0, 0), mode="nearest")


def au_point(pk, gauche, bord):
    """(pixels vus, part de vert, hauteur du vert (m)) aux points donnés. Hauteur : celle que 85 % du vert vu d'un seul tenant depuis le sol ne dépasse pas."""
    N = charger(); s, k = np.clip(((np.asarray(pk) - PK0) / PAS).astype(int), 0, N.shape[1] - 1), np.clip((np.asarray(bord) / PAS).astype(int), 0, RANGS - 1); q = N[np.where(gauche, 0, 1), s, k]; v, tout = q[:, 0], q.sum((1, 2)); part = v.sum(1) / np.maximum(tout, 1e-3)
    # une branche de houppier au-dessus d'un sol dégagé n'est pas un buisson : on s'arrête au premier vide net
    d = v / np.maximum(v.sum(1), 1e-3)[:, None]; vide = (d < 0.025) & (np.cumsum(d, 1) > 0.05); arret = np.cumsum(vide, 1) > 0; d = np.where(arret, 0.0, d); c = np.cumsum(d, 1) / np.maximum(d.sum(1), 1e-6)[:, None]; bas = np.maximum(TRANCHES[:-1], 0.0); haut = TRANCHES[1:]
    j = (c >= 0.85).argmax(1); r = np.arange(len(j)); avant = np.where(j > 0, c[r, np.maximum(j - 1, 0)], 0.0); f = np.clip((0.85 - avant) / np.maximum(c[r, j] - avant, 1e-6), 0, 1); return tout, part, np.where(tout > 0, bas[j] + f * (haut[j] - bas[j]), np.nan)


def dans_le_rond(pk, gauche, bord, rayon):
    """Comptes (n, vert/reste, tranche) moyens dans un rond autour de chaque point : son centre et six points aux six dixièmes du rayon."""
    N = charger(); M = 0.0
    for q in [None] + list(np.radians(np.arange(0, 360, 60))):
        ds, db = (0.0, 0.0) if q is None else (0.6 * np.cos(q), 0.6 * np.sin(q)); s = np.clip(((pk + ds * rayon - PK0) / PAS).astype(int), 0, N.shape[1] - 1); k = np.clip(((bord + db * rayon) / PAS).astype(int), 0, RANGS - 1); M = M + N[np.where(gauche, 0, 1), s, k]
    return M / 7.0


HAUT = 3                                                                             # première tranche « plus haut qu'un tapis » : 45 cm


def _lire(M, dur):
    """(pixels vus, part au-dessus de 45 cm, part de vert, hauteur de la plante) ; `dur` : roche ou tronc tout près, dont les pixels hauts ne sont pas des plantes.
    À contre-jour, un feuillage sombre passe pour de la terre : ses pixels hauts comptent aussi, un peu moins."""
    tout = M.sum((1, 2)); w = np.where(dur, 0.0, 0.7)[:, None]; P = M[:, 0].copy(); P[:, HAUT:] += w * M[:, 1, HAUT:]; part = P[:, HAUT:].sum(1) / np.maximum(M[:, :, :HAUT].sum((1, 2)) + P[:, HAUT:].sum(1), 1e-3)
    d = P / np.maximum(P.sum(1), 1e-3)[:, None]; vide = d < 0.02; vide[:, :2] = False; d = np.where(np.cumsum(vide, 1) > 0, 0.0, d); c = np.cumsum(d, 1) / np.maximum(d.sum(1), 1e-6)[:, None]; j = (c >= 0.88).argmax(1); r = np.arange(len(j)); av = np.where(j > 0, c[r, np.maximum(j - 1, 0)], 0.0)
    bas = np.maximum(TRANCHES[:-1], 0.0); h = bas[j] + np.clip((0.88 - av) / np.maximum(c[r, j] - av, 1e-6), 0, 1) * (TRANCHES[1:][j] - bas[j]); return tout, part, M[:, 0].sum(1) / np.maximum(tout, 1e-3), h


def _relues():
    """Places (Lambert-93) des plantes relues une à une sur les photos (plantes_corrigees.json) : elles ne sont pas retouchées ici."""
    import json
    import plantes_du_bord as pb
    B = pb.bords(); P = [np.zeros((0, 2))]
    for e in json.loads((RACINE / "data" / "reference" / "plantes_corrigees.json").read_text(encoding="utf-8")).get("plantes", []):
        u = np.asarray(pb.vers_l_exterieur(np.array([e["pk_m"]]), np.array([-1.0 if e["cote"] == "gauche" else 1.0]))).reshape(1, 2); P.append(np.array([[np.interp(e["pk_m"], B[0], B[1][e["cote"]][:, k]) for k in (0, 1)]]) + e["bord_m"] * u)
    return np.vstack(P)


def _dur(xy):
    """Vrai à moins de 40 cm d'une paroi, d'un tronc ou d'un objet du bord : ce qui dépasse là n'est pas forcément une plante."""
    from scipy.spatial import cKDTree
    import mobilier
    import tapis
    import troncs_photos
    T = troncs_photos.troncs(); O = np.array([[o["x"], o["y"]] for o in mobilier.objets()[0]]); d = cKDTree(T[:, :2]).query(xy); return (tapis._roche().query(xy)[0] < 0.40) | (d[0] < 0.30 + 0.5 * np.nan_to_num(T[d[1], 2], nan=0.25)) | (cKDTree(O).query(xy)[0] < 0.60)


PRES_, VUS = 6.6, 14.0                                                               # distance au bord jusqu'où l'on corrige ; pixels qu'il faut avoir vus


def accorder(V, lus, rng):
    """Table V de l'étape 10b (dict de tableaux) mise d'accord avec la hauteur lue : un buisson posé là où les photos ne montrent qu'un sol ou un tapis vert est ôté, un buisson
    trop haut est rabattu, et là où elles montrent une plante haute sans rien de chez nous, un buisson est ajouté. Renvoie (V, bilan)."""
    from scipy.spatial import cKDTree
    import plantes_du_bord as pb
    N = charger()
    if N is None:
        return V, {}
    B = pb.bords(); pk, t, b, _ = pb.au_bord(V["c"], B); buis = np.array([str(e).startswith("buisson") for e in V["ess"]]); relu = cKDTree(_relues()).query(V["c"])[0] < 0.5; i = np.flatnonzero(buis & ~relu & (b > -0.3) & (b < PRES_) & (pk > PK0) & (pk < PK1))
    tout, part, vert, h = _lire(dans_le_rond(pk[i], t[i] < 0, np.maximum(b[i], 0.05), np.maximum(V["R"][i], 0.30)), _dur(V["c"][i])); vu = tout > VUS; H = V["H"][i]
    ote = vu & (part < 0.12) & (H > 0.55); but = np.maximum(h * rng.uniform(0.95, 1.15, len(i)), 0.42); bas = vu & ~ote & (H > 1.2 * h + 0.12) & (but < H)
    k = np.where(bas, but / np.maximum(H, 1e-6), 1.0); V = {a: v.copy() for a, v in V.items()}; V["H"][i] = H * k; V["R"][i] = np.where(bas, np.maximum(V["R"][i] * np.sqrt(k), np.minimum(V["R"][i], 0.30)), V["R"][i]); g = np.ones(len(V["H"]), bool); g[i[ote]] = False; bilan = {"buissons_regardes": int(len(i)), "vus": int(vu.sum()), "otes": int(ote.sum()), "rabattus": int(bas.sum())}
    V = {a: v[g] for a, v in V.items()}; V, bilan["ajoutes"] = _ajouter(V, lus, rng, B); return V, bilan


def _ajouter(V, lus, rng, B):
    """Buissons là où les photos montrent une plante de plus de 50 cm et où rien de chez nous ne pousse."""
    from scipy.spatial import cKDTree
    import plantes_du_bord as pb
    N = charger(); s, k = np.meshgrid(np.arange(N.shape[1]), np.arange(1, int(PRES_ / PAS)), indexing="ij"); X = []
    for c, sg, nom in ((0, -1.0, "gauche"), (1, 1.0, "droite")):
        p, d = PK0 + (s.ravel() + 0.5) * PAS, (k.ravel() + 0.5) * PAS; xy = np.column_stack([np.interp(p, B[0], B[1][nom][:, j]) for j in (0, 1)]) + d[:, None] * pb.vers_l_exterieur(p, np.full(len(p), sg)); X.append(np.column_stack([xy, p, np.full(len(p), sg), d]))
    X = np.vstack(X); X = X[(X[:, 2] > -118) & (X[:, 2] < 6156)]; _, t, b, _ = pb.au_bord(X[:, :2], B); X = X[(np.abs(b - X[:, 4]) < 0.6) & (np.sign(t) == X[:, 3])]                 # épingles : pas sur l'autre bras
    tout, part, vert, h = _lire(dans_le_rond(X[:, 2], X[:, 3] < 0, X[:, 4], np.full(len(X), 0.35)), _dur(X[:, :2])); note = part * np.minimum(tout, 60.0); ok = (tout > VUS) & (part > 0.38) & (vert > 0.30) & (h > 0.55); X, h, note = X[ok], h[ok], note[ok]
    basse = V["base"] < 1.2; A = cKDTree(V["c"][basse]); R = np.maximum(V["R"][basse], 0.3); pris = np.zeros(len(X), bool)
    for m in np.array_split(np.arange(len(X)), max(1, len(X) // 5000)):
        pris[m] = [bool(len(v)) and bool((np.hypot(*(V["c"][basse][v] - x).T) < 0.9 * R[v]).any()) for v, x in zip(A.query_ball_point(X[m, :2], 4.0), X[m, :2])]
    X, h, note = X[~pris], h[~pris], note[~pris]
    if not len(X):
        return V, 0
    T = cKDTree(X[:, :2]); libre = np.ones(len(X), bool); out = []; L = {c: np.array([e[0] for e in lus[c]]) for c in "gd"}
    for q in np.argsort(-note, kind="stable"):
        if not libre[q]:
            continue
        r = float(np.clip(0.28 + 0.30 * h[q], 0.35, 0.95)); libre[T.query_ball_point(X[q, :2], 1.05 * r)] = False; c = "g" if X[q, 3] < 0 else "d"; e = lus[c][int(np.abs(L[c] - X[q, 2]).argmin())]
        if e[6] in ("parapet", "aire", "chemin", "mur") and X[q, 4] < e[1] + 1.0:
            continue
        w = dict(e[5]); w = {a: v * (0.15 if a in ("garrigue", "ronces") and h[q] > 1.3 else 1.0) for a, v in w.items()}; w["persistant"] = w.get("persistant", 0.0) + 0.3; noms = list(w); p = np.array([w[a] for a in noms]); a = noms[rng.choice(len(noms), p=p / p.sum())]
        out.append((X[q, 0] + rng.uniform(-0.15, 0.15), X[q, 1] + rng.uniform(-0.15, 0.15), float(h[q]) * rng.uniform(0.95, 1.12), r, f"buisson_{a}" + ("_bas" if a == "caduc" and h[q] < 1.8 else "")))
    if not out:
        return V, 0
    m = len(out); P = np.array([[o[0], o[1]] for o in out]); W = {"xy": P, "c": P.copy(), "H": np.array([o[2] for o in out]), "base": np.zeros(m), "R": np.array([o[3] for o in out]), "diam": np.full(m, np.nan), "etage": np.full(m, 3), "ess": np.array([o[4] for o in out], dtype=object), "photo": np.ones(m, bool), "forme": np.full(m, "", dtype=object)}
    return {a: np.concatenate([V[a], W[a]]) for a in V}, m


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["lire"]:
        N = lire(int(a[1]) if len(a) > 1 else 3); np.savez_compressed(BRUT, N=N); ecrire(N); print("écrit", FICHIER.stat().st_size // 1024, "Ko")
    elif a[:1] == ["voir"]:
        s = np.arange(float(a[1]), float(a[2]), PAS)
        for k in range(RANGS):
            n, v, h = au_point(s, np.full(len(s), a[3] == "g"), np.full(len(s), (k + 0.5) * PAS)); print(f"{k * PAS:4.1f} m : vus {np.median(n):6.0f}  vert {np.nanmedian(v):4.0%}  hauteur {np.nanpercentile(h, [25, 50, 75]).round(2)}")
    else:
        print(__doc__)
