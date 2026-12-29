"""Volumes du premier plan vus par les photos 360° : où il y a une plante basse, où il n'y a rien (29/12/2026).

Pourquoi : à moins de 10 m de la route, ce que le pilote voit d'abord est entre le sol et 5 m de haut. Le laser aérien y voit mal (il est de juin 2021 et
les houppiers cachent le dessous). Les cartes de profondeur des photos (profondeur_photos.py, mises à l'échelle par troncs_profondeur.py) disent, pour
chaque petit cube d'air du bord de la route, si une photo voit À TRAVERS (rien là), si elle voit une SURFACE à cet endroit, ou si le cube est caché.

  python scripts/volumes_photos.py fondre [processus]   # cloud seulement -> hors du dépôt : votes des photos par cube de 25 cm (10 m du bord, 5 m de haut)
  python scripts/volumes_photos.py garder               # état de chaque cube -> data/reference/volumes_photos.npz (petit), lu par 10b
  python scripts/volumes_photos.py controler            # nos plantes contre ces volumes : ce qui est posé dans le vide, ce qui manque
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

import numpy as np

RACINE = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(RACINE / "scripts")); sys.path.insert(0, str(RACINE / "scripts" / "outils"))
VOTES = Path("/home/user/donnees/journaux/volumes.npz"); FICHIER = RACINE / "data" / "reference" / "volumes_photos.npz"
PAS, LARGE, NH, X0, Y0 = 0.25, 10.0, 20, 919000.0, 6252000.0                              # cube, largeur depuis le bord, étages au-dessus du sol, origine de la grille


def grille():
    """Colonnes de 25 cm à moins de 10 m du bord de la chaussée : indices (i, j), PK final, écart signé, distance au bord."""
    import plantes_du_bord as pb
    B = pb.bords(); A = B[1]["axe"]; k = int(np.ceil((LARGE + 5) / PAS)); g = np.arange(-k, k + 1); G = np.array([(a, b) for a in g for b in g if np.hypot(a, b) <= k]); ij = []
    C = np.unique(np.floor((A[::4, :2] - [X0, Y0]) / PAS).astype(int), axis=0)
    for c in np.array_split(C, max(1, len(C) // 60)):
        q = (c[:, None] + G[None]).reshape(-1, 2); ij.append(np.unique(q[:, 0].astype(np.int64) * 100000 + q[:, 1]))
    c = np.unique(np.concatenate(ij)); I = np.column_stack([c // 100000, c % 100000]).astype(np.int32); xy = (I + 0.5) * PAS + [X0, Y0]; pk, t, b = [], [], []
    for m in np.array_split(np.arange(len(I)), max(1, len(I) // 200000)):
        p, q, r, _ = pb.au_bord(xy[m], B); pk.append(p); t.append(q); b.append(r)
    pk, t, b = map(np.concatenate, (pk, t, b)); g = (b > -0.4) & (b < LARGE) & (pk > -119) & (pk < 6156); return I[g], pk[g].astype(np.float32), t[g].astype(np.float32), b[g].astype(np.float32)


def _lot(a):
    """Votes d'un lot de vues : indices des colonnes, puis libre, surface, caché."""
    import chaussee_photos as cp
    import profondeur_photos as pp
    import troncs_profondeur as tr
    from scipy.spatial import cKDTree
    L, f = a; Z = np.load(f); I, t = Z["I"], Z["t"]; C = cp.poses()[2]; mnt = cp._mnt(); h = (np.arange(NH) + 0.5) * PAS; P = C[sorted({i for i, _ in L}), :2]; xy = (I + 0.5) * PAS + [X0, Y0]; m = np.flatnonzero((xy[:, 0] > P[:, 0].min() - 11) & (xy[:, 0] < P[:, 0].max() + 11) & (xy[:, 1] > P[:, 1].min() - 11) & (xy[:, 1] < P[:, 1].max() + 11)); T = cKDTree(xy[m]); out = []
    for i, c in L:
        k = np.array(T.query_ball_point(C[i, :2], 11.0), int); E = tr.profondeur(i, c) if len(k) else None
        if E is None:
            continue
        k = m[k]; k = k[(t[k] < 0) == (c == "g")]; cap = np.radians(pp.cap(i, c)); v = xy[k] - C[i, :2]; z = v @ np.array([np.sin(cap), np.cos(cap)]); x = v @ np.array([np.cos(cap), -np.sin(cap)]); g = (z > 1.0) & (np.abs(x) < 1.36 * z); k, z, x = k[g], z[g], x[g]
        zs = mnt(xy[k, 0], xy[k, 1]); u = pp.W / 2 - 0.5 + pp.F * x / z; w = pp.H / 2 - 0.5 - pp.F * (zs[:, None] + h - C[i, 2]) / z[:, None]; e = 0.08 * pp.F / z; A, Q, n = (np.zeros((len(k), NH), np.int8) for _ in range(3))
        for du, dw in ((0, 0), (-1, 0), (1, 0), (0, -1), (0, 1)):
            a_, b_ = np.round(u + du * e).astype(int), np.round(w + dw * e[:, None]).astype(int); ok = (a_[:, None] >= 0) & (a_[:, None] < pp.W) & (b_ >= 0) & (b_ < pp.H); q = E[np.clip(b_, 0, pp.H - 1), np.clip(a_, 0, pp.W - 1)[:, None]]; n += ok; A += ok & (q > 1.16 * z[:, None] + 0.25); Q += ok & (np.abs(q - z[:, None]) < 0.10 * z[:, None] + 0.12)
        out.append((k, (n >= 4) & (A >= 4), (n >= 4) & (Q >= 2) & (A < 4), (n >= 4) & (Q < 2) & (A <= 1)))
    if not out:
        return None
    u = np.unique(np.concatenate([q[0] for q in out])); N = np.zeros((3, len(u), NH), np.uint8)
    for k, *V in out:
        j = np.searchsorted(u, k)
        for e in range(3):
            N[e, j] += V[e].astype(np.uint8)
    return u, N


def fondre(fils=3, n0=0, n1=None):
    import multiprocessing as mp
    from concurrent.futures import ProcessPoolExecutor
    import chaussee_photos as cp
    t0 = time.time(); I, pk, t, b = grille(); f = VOTES.with_name("volumes_grille.npz"); np.savez(f, I=I, pk=pk, t=t, b=b); print(len(I), "colonnes", round(time.time() - t0), "s", flush=True); n1 = n1 or len(cp.poses()[0]); L = [(i, c) for i in range(n0, n1) for c in "gd"]; lots = [(L[k:k + 40], f) for k in range(0, len(L), 40)]; V = np.zeros((3, len(I), NH), np.uint8)
    with ProcessPoolExecutor(fils, mp_context=mp.get_context("spawn")) as ex:
        for r in ex.map(_lot, lots):
            if r is not None:
                V[:, r[0]] += r[1]
    np.savez_compressed(VOTES, V=V); print("cubes vus vides, vus pleins :", int((V[0] > 0).sum()), int((V[1] > 0).sum()), round(time.time() - t0), "s")


def etats(V):
    """État de chaque cube d'après les votes : 0 inconnu, 1 vide, 2 plein. Une erreur d'échelle sur une photo ne suffit pas contre deux autres."""
    A, Q = V[0].astype(int), V[1].astype(int); return np.where((A >= 1) & (A > Q) & ((A >= 2) | (Q == 0)), 1, np.where((Q >= 1) & (Q >= 2 * A), 2, 0)).astype(np.int8)


class Cubes:
    """Volume rangé par colonne de la grille, avec l'altitude du sol de chaque colonne."""

    def __init__(self, I, E, zs, b, t, pk):
        self.I, self.E, self.zs, self.b, self.t, self.pk = I, E, zs, b, t, pk; self.lo = I.min(0); self.W = np.full(I.max(0) - self.lo + 1, -1, np.int32); q = I - self.lo; self.W[q[:, 0], q[:, 1]] = np.arange(len(I)); self.xy = (I + 0.5) * PAS + [X0, Y0]

    def de(self, x, y, z, prof, H, lacet=0.0, tangage=0.0):
        """Cubes dans un modèle de révolution (rayons par dixième de hauteur, à l'échelle), penché : (colonnes, étages)."""
        rm = float(prof.max()); a = np.radians(-tangage); d = np.array([np.cos(np.radians(lacet)), -np.sin(np.radians(lacet))]); u = np.array([d[0] * np.sin(a), d[1] * np.sin(a), np.cos(a)]); c = np.array([x, y]) + u[:2] * H / 2; e = rm + abs(np.sin(a)) * H / 2
        i0 = np.maximum(np.floor((c - e - [X0, Y0]) / PAS).astype(int) - self.lo, 0); i1 = np.minimum(np.floor((c + e - [X0, Y0]) / PAS).astype(int) - self.lo + 1, self.W.shape)
        if (i1 <= i0).any():
            return None
        r = self.W[i0[0]:i1[0], i0[1]:i1[1]].ravel(); r = r[r >= 0]
        if not len(r):
            return None
        Z = self.zs[r][:, None] + (np.arange(NH)[None] + 0.5) * PAS - z; X = self.xy[r] - [x, y]; v = X[:, None, 0] * u[0] + X[:, None, 1] * u[1] + Z * u[2]; g = (v > 0) & (v < H)
        if not g.any():
            return None
        q = np.sqrt(np.maximum((X ** 2).sum(1)[:, None] + Z ** 2 - v ** 2, 0)); g &= q <= prof[np.clip((v / H * 10).astype(int), 0, 9)]; a_, b_ = np.nonzero(g); return r[a_], b_


def charger_votes():
    import chaussee_photos as cp
    G = np.load(VOTES.with_name("volumes_grille.npz")); I, pk, t, b = (G[k] for k in ("I", "pk", "t", "b")); xy = (I + 0.5) * PAS + [X0, Y0]; zs = np.concatenate([cp._mnt()(m[:, 0], m[:, 1]) for m in np.array_split(xy, 20)]).astype(np.float32); return Cubes(I, etats(np.load(VOTES)["V"]), zs, b, t, pk)


BAS_, HAUT_, LOIN_ = 2, 14, 8.0                                                         # étages utiles aux plantes basses (0,5 à 3,5 m du sol), distance au bord
_PROFIL = np.array([0.62, 0.85, 0.97, 1.0, 1.0, 0.96, 0.88, 0.74, 0.55, 0.30])          # silhouette d'un buisson quelconque, par dixième de hauteur


def garder(pk0=-119, pk1=6156):
    """Volume réduit à ce qui sert (3,5 m de haut, 8 m du bord), écrit dans le dépôt : 10b n'a besoin ni des photos ni du réseau."""
    C = charger_votes(); k = np.flatnonzero((C.b < LOIN_) & (C.pk >= pk0) & (C.pk < pk1) & (C.E[:, :HAUT_] > 0).any(1)); c = C.I[k, 0].astype(np.int64) * 100000 + C.I[k, 1]; o = np.argsort(c); c, k = c[o], k[o]; E = C.E[k, :HAUT_].astype(np.uint8); np.savez_compressed(FICHIER, pas=np.float32(PAS), debut=c[:1], sauts=np.diff(c).astype(np.uint32), etats=np.packbits(np.unpackbits(E[..., None], axis=-1)[..., 6:].reshape(-1)), n=np.array(E.shape)); print("colonnes gardées", len(k), "fichier", FICHIER.stat().st_size // 1024, "Ko")


def lire():
    """Cubes du dépôt, ou None."""
    if not FICHIER.exists():
        return None
    import plantes_du_bord as pb
    import rasterio
    d = np.load(FICHIER); c = np.concatenate([d["debut"], d["debut"] + np.cumsum(d["sauts"].astype(np.int64))]); I = np.column_stack([c // 100000, c % 100000]).astype(np.int32); n = tuple(int(v) for v in d["n"]); q = np.unpackbits(d["etats"])[:n[0] * n[1] * 2].reshape(-1, 2); e = (2 * q[:, 0] + q[:, 1]).astype(np.int8).reshape(n); E = np.zeros((n[0], NH), np.int8); E[:, :n[1]] = e; xy = (I + 0.5) * PAS + [X0, Y0]; B = pb.bords(); pk, t, b = [], [], []
    for m in np.array_split(xy, max(1, len(xy) // 200000)):
        p, q, r, _ = pb.au_bord(m, B); pk.append(p); t.append(q); b.append(r)
    with rasterio.open(RACINE / "data/raw/mnt_lidarhd_50cm.tif") as r:
        Z = r.read(1); T = ~r.transform
    col, lig = T * (xy[:, 0], xy[:, 1]); col, lig = col - 0.5, lig - 0.5; a, f = np.clip(np.floor(col).astype(int), 0, Z.shape[1] - 2), np.clip(np.floor(lig).astype(int), 0, Z.shape[0] - 2); u, v = col - a, lig - f; zs = (Z[f, a] * (1 - u) + Z[f, a + 1] * u) * (1 - v) + (Z[f + 1, a] * (1 - u) + Z[f + 1, a + 1] * u) * v; return Cubes(I, E, zs.astype(np.float32), np.concatenate(b), np.concatenate(t), np.concatenate(pk))


def _voisins(C, U):
    """Nombre de cubes vrais dans le voisinage 3 x 3 x 3 de chaque cube."""
    L = C.I - C.lo; N = np.zeros(U.shape, np.int16)
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            a, b = L[:, 0] + dx, L[:, 1] + dy; ok = (a >= 0) & (b >= 0) & (a < C.W.shape[0]) & (b < C.W.shape[1]); r = np.full(len(L), -1); r[ok] = C.W[a[ok], b[ok]]; g = np.flatnonzero(r >= 0); h = U[r[g]].astype(np.int16); N[g] += h; N[g, 1:] += h[:, :-1]; N[g, :-1] += h[:, 1:]
    return N


def _autre_chose(C):
    """Colonnes où une surface vue n'est pas une plante : tronc, roche, objet du bord, mur de pont."""
    from scipy.spatial import cKDTree
    import mobilier
    import plantes_du_bord as pb
    import pk_releve
    import ponts
    import roche_lidar
    import troncs_photos
    A = cKDTree(C.xy); non = np.zeros(len(C.xy), bool); T = troncs_photos.troncs(); X = [T[:, :2]]; rayon = [0.5 * np.nan_to_num(T[:, 2], nan=0.25) + 0.32]; R, _ = roche_lidar.charger(); P = np.vstack([R[c][0][R[c][1]] for c in "gd"]); P = P[::2, :2]; X.append(P); rayon.append(np.full(len(P), 0.38)); O = [o for o in mobilier.objets()[0]]; X.append(np.array([[o["x"], o["y"]] for o in O])); rayon.append(np.full(len(O), 0.6))
    X, rayon = np.vstack(X), np.concatenate(rayon)
    for r in np.unique(np.round(rayon, 1)):
        for m in np.array_split(np.flatnonzero(np.round(rayon, 1) == r), 40):
            if len(m):
                v = A.query_ball_point(X[m], r); non[np.unique(np.concatenate([np.asarray(q, int) for q in v]))] = True
    for m in ponts.MURS:
        q = pk_releve.convertir(np.array([m["s"][0] - 2.0, m["s"][-1] + 2.0]), "releve"); non |= (C.pk > q[0]) & (C.pk < q[1]) & ((C.t < 0) == (m["cote"] == "gauche")) & (C.b < 1.4)
    return non


def buissons(C, couvert, non, dire=None):
    """Buissons qui manquent, d'après les surfaces vues sans plante à nous (`couvert` : cubes déjà pris). Liste (x, y, hauteur, rayon, cubes)."""
    from scipy.spatial import cKDTree
    U = C.E == 2; U[:, :BAS_] = False; U[:, HAUT_:] = False; U[non | (C.b < 0.35) | (C.b > LOIN_ - 0.5)] = False; U &= _voisins(C, U) >= 6; reste = U & ~couvert; col = np.flatnonzero(reste.any(1))
    if not len(col):
        return []
    import plantes_du_bord as pb
    A = cKDTree(C.xy[col]); n = reste[col].sum(1); note = np.zeros(len(col)); out = []; ext = pb.vers_l_exterieur(C.pk[col].astype(float), C.t[col].astype(float))
    for m in np.array_split(np.arange(len(col)), max(1, len(col) // 20000)):
        note[m] = [n[v].sum() for v in A.query_ball_point(C.xy[col[m]], 0.45)]
    tout = cKDTree(C.xy); vide = C.E == 1
    for q in np.argsort(-note, kind="stable"):
        if not reste[col[q]].any():
            continue
        v = col[A.query_ball_point(C.xy[col[q]], 0.75)]; s = reste[v]; k = int(s.sum())
        if k < 7:
            continue
        a, e = np.nonzero(s); H = float((np.percentile(e, 88) + 1) * PAS); g = e >= 0.25 * H / PAS; p = C.xy[v[a[g]]].mean(0) if g.any() else C.xy[v[a]].mean(0); r = float(np.clip(1.35 * np.sqrt(((C.xy[v[a]] - p) ** 2).sum(1).mean()), 0.30, min(0.35 + 0.42 * H, 1.15))); w = np.asarray(tout.query_ball_point(p, 0.45), int); dessous = C.E[w][:, 1:4]; suspendu = (dessous == 1).sum() > 2.0 * (dessous == 2).sum() and e.min() >= 4; c = p + 0.30 * r * ext[q]
        j = np.asarray(tout.query_ball_point(c, r + 0.22), int); reste[j, :int(np.ceil(H / PAS)) + 1] = False
        if not suspendu:
            out.append((float(c[0]), float(c[1]), H, r, k))
    return out


def _scene():
    """Volumes du dépôt et colonnes à ne pas lire (troncs, roche, objets), une seule fois."""
    if not _MEM:
        C = lire(); _MEM.append((C, None if C is None else _autre_chose(C)))
    return _MEM[0]


_MEM = []


def comptes(C, non, V, i, haut=None, bas=0.0):
    """Cubes connus dans le volume de la plante i : (vides, pleins, total), du sol + 25 cm à `haut` mètres."""
    H = min(float(V["H"][i]), haut or 99.0) - bas
    if H <= 0.3:
        return 0, 0, 0
    q = C.de(float(V["c"][i, 0]), float(V["c"][i, 1]), float(V["z"][i]) + bas, _PROFIL * max(float(V["R"][i]), 0.25), H)
    if q is None:
        return 0, 0, 0
    g = (q[1] >= 1) & ~non[q[0]]; n = np.bincount(C.E[q[0][g], q[1][g]], minlength=3); return int(n[1]), int(n[2]), int(g.sum())


def absentes(V, vert):
    """Plantes basses que les photos traversent (coupées depuis 2021, ou jamais là) et arbres dont les branches ne descendent pas si bas.
    Renvoie (masque des plantes à ôter, nouvelles hauteurs de premières branches)."""
    import plantes_du_bord as pb
    C, non = _scene(); n = len(V["H"]); ote = np.zeros(n, bool); base = V["base"].copy()
    if C is None:
        return ote, base
    pk, t, b, zr = pb.au_bord(V["c"], pb.bords()); V = V | {"z": _altitude(V["c"], zr)}; buis = np.array([e.startswith("buisson") for e in V["ess"]])
    for i in np.flatnonzero((b < LOIN_) & (b > -1.0) & ~V["photo"] & (pk > -119) & (pk < 6156) & (V["base"] < 1.5)):
        bas = buis[i] or V["H"][i] < 3.6; a, q, tot = comptes(C, non, V, i, None if bas else 2.0)
        if a + q < max(6, 0.4 * tot):
            continue
        part = q / (a + q); vide = part < 0.20 or (part < 0.45 and vert[i] < 0.30)
        if vide and bas:
            ote[i] = True
        elif vide:
            base[i] = min(max(2.2, base[i]), 0.55 * V["H"][i])
    return ote, base


def _altitude(xy, defaut):
    """Altitude du sol laser."""
    import importlib
    z = importlib.import_module("10b_vegetation_reelle").sol(xy); return np.where(np.isfinite(z), z, defaut)


def completer(V, lus, rng):
    """Ajoute à la table les buissons que les photos montrent là où rien de chez nous ne pousse. Renvoie (V, nombre)."""
    import plantes_du_bord as pb
    import vert_des_photos
    C, non = _scene()
    if C is None:
        return V, 0
    B = pb.bords(); pk, t, b, zr = pb.au_bord(V["c"], B); W = V | {"z": _altitude(V["c"], zr)}; pris = np.zeros(C.E.shape, bool)
    for i in np.flatnonzero((b < LOIN_ + 3) & (V["base"] < 3.4)):
        bas = max(float(V["base"][i]) - 0.3, 0.0); q = C.de(float(V["c"][i, 0]), float(V["c"][i, 1]), float(W["z"][i]) + bas, _PROFIL * float(V["R"][i]) * 1.05 + 0.12, float(V["H"][i]) - bas + 0.1)
        if q is not None:
            pris[q] = True
    L = buissons(C, pris, non)
    if not L:
        return V, 0
    X = np.array(L); pk, t, b, _ = pb.au_bord(X[:, :2], B); vert = vert_des_photos.lire(); v = np.array([vert_des_photos.part_verte(vert, p, "g" if s < 0 else "d", d, r) for p, s, d, r in zip(pk, t, b, X[:, 3])]); X = np.column_stack([X, pk, t, b])[~(v < 0.22)]; ess = []
    s = {c: np.array([e[0] for e in lus[c]]) for c in "gd"}; garde = np.ones(len(X), bool)
    for k, (x, y, H, r, _, p, tt, bo) in enumerate(X):
        c = "g" if tt < 0 else "d"; e = lus[c][int(np.abs(s[c] - p).argmin())]; w = dict(e[5]); garde[k] = e[6] not in ("parapet", "aire", "chemin", "mur") or bo > e[1] + 1.0
        if H > 1.3:
            w = {a: q * (0.15 if a in ("garrigue", "ronces") else 1.0) for a, q in w.items()}; w["persistant"] = w.get("persistant", 0.0) + 0.3
        elif H < 0.7:
            w["garrigue"] = w.get("garrigue", 0.0) + 0.4 * sum(w.values())
        noms = list(w); q = np.array([w[a] for a in noms]); g = noms[rng.choice(len(noms), p=q / q.sum())]; ess.append(f"buisson_{g}" + ("_bas" if g == "caduc" and H < 1.8 else ""))
    X, ess = X[garde], np.array(ess, dtype=object)[garde]; m = len(X); N = {"xy": X[:, :2].copy(), "c": X[:, :2].copy(), "H": X[:, 2] * rng.uniform(0.95, 1.08, m), "base": np.zeros(m), "R": X[:, 3], "diam": np.full(m, np.nan), "etage": np.full(m, 3), "ess": ess, "photo": np.ones(m, bool), "forme": np.full(m, "", dtype=object)}
    return {k: np.concatenate([V[k], N[k]]) for k in V}, m


def controler(pk0=-119, pk1=6156, dire=print):
    """Nos plantes contre les volumes des photos : tableau par distance au bord et par hauteur au-dessus du sol. Rend (volume, modèles, bilan de chacun, cubes à nous)."""
    import controle_feuillage as cf
    import plantes_du_bord as pb
    t0 = time.time(); C = charger_votes(); F = pb.formes(); R = [r for r in cf.poses(LARGE + 4)]; P = np.array([r[:2] for r in R]); pk = pb.au_bord(P, pb.bords())[0]; R = [r for r, p in zip(R, pk) if pk0 <= p < pk1]; N = np.zeros((len(R), 3), np.int32); M = np.zeros(C.E.shape, bool)
    for n, (x, y, z, m, s, lac, tan) in enumerate(R):
        _, hm, prof, _, _ = F[m]; q = C.de(x, y, z, np.asarray(prof) * s, hm * s, lac, tan)
        if q is not None:
            N[n] = np.bincount(C.E[q], minlength=3); M[q] = True
    g0 = (C.pk >= pk0) & (C.pk < pk1); dire(f"{len(R)} modèles, {time.time() - t0:.0f} s ; état des cubes : à nous dans le vide / dans le plein / inconnu ; pleins des photos : sans plante à nous")
    for b0, b1 in ((-0.4, 1), (1, 2), (2, 4), (4, 7), (7, 10)):
        for h0, h1 in ((0, 1), (1, 3), (3, 6), (6, 12), (12, 20)):
            g = np.flatnonzero(g0 & (C.b >= b0) & (C.b < b1)); e, m = C.E[g, h0:h1], M[g, h0:h1]; nm, np_ = max(int(m.sum()), 1), max(int((e == 2).sum()), 1); dire(f"{b0:4.1f} à {b1:2d} m, {h0 * PAS:4.2f} à {h1 * PAS:4.2f} m : à nous {int(m.sum()):7d} | vide {(m & (e == 1)).sum() / nm:4.0%} plein {(m & (e == 2)).sum() / nm:4.0%} inconnu {(m & (e == 0)).sum() / nm:4.0%} | pleins {int((e == 2).sum()):7d} sans nous {((e == 2) & ~m).sum() / np_:4.0%} | connus {(e > 0).mean():4.0%}")
    return C, R, N, M


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["fondre"]:
        fondre(*map(int, a[1:]))
    elif a[:1] == ["garder"]:
        garder(*map(float, a[1:]))
    elif a[:1] == ["controler"]:
        controler(*map(float, a[1:]))
    else:
        print(__doc__)
