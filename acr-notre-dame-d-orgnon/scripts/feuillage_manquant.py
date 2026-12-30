"""Nos arbres accordés, cube par cube, au feuillage que le laser a vu (29/12/2026).

    python scripts/feuillage_manquant.py garder       # dans le cloud seulement (nuage brut) : écrit data/reference/feuillage_laser.npz (1,5 Mo)
    puis scripts/10b_vegetation_reelle.py, qui appelle elaguer() et completer()

Demande du directeur : « position, hauteur et essence réelles, feuillage dense ». Un arbre du relevé est un disque et une hauteur ; un vrai houppier est
souvent de travers (tronc au bord de son houppier, plusieurs cimes, branches tendues vers la lumière au-dessus de la route). Carte : cubes de 50 cm du
couloir de 12 m de part et d'autre de la route où le nuage brut (vol de juin 2021) a des feuilles. Contrôle du 29/12 : un cube sur dix n'était couvert par
aucun modèle, parfois un houppier entier ; ailleurs, des étages de feuillage remplissaient le vide sous les houppiers.
  elaguer()   : étage de feuillage surtout hors de ce que le laser a vu : rétréci, sinon ôté ; tête d'arbre trop grosse : rétrécie, cime à sa hauteur ;
  completer() : cubes encore nus regroupés en boules de 1 à 7 m ; chacune reçoit un modèle feuillu jusqu'au pied, de l'essence de l'arbre voisin, sans
                tronc, à l'échelle uniforme. Refusé : ce qui déborde d'un tiers hors du feuillage du laser, ce qui pend sur la route, ce qui cacherait un
                tronc visible sur les photos, ce que les photos de 2025 ne montrent plus, ce qui toucherait un objet de la course.
"""
from __future__ import annotations

import csv
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
RACINE = Path(__file__).resolve().parents[1]
CARTE = RACINE / "data" / "reference" / "feuillage_laser.npz"
ORIGINE = "feuillage du laser"
X0, Y0 = 919000.0, 6252000.0
PAS, LARGE, BAS, ETAGES = 0.5, 12.0, -12.0, 68              # cube, couloir de part et d'autre, étage le plus bas (m sous la route), nombre d'étages
PAR_BOULE, GAIN_MINI, HORS_MAXI = 130, 22, 0.33             # cubes par boule, cubes gagnés au moins, part de la boule hors du feuillage au plus
MODELES = {"pin": ("SM_AleppoPine06", "SM_AleppoPine07"), "caduc": ("SM_BlackmapleMonteCarlo03",), "persistant": ("SM_Boxthorn01", "SM_Boxthorn02", "SM_Boxthorn03")}      # feuillus jusqu'au pied : aucun tronc coupé
H = BAS + (np.arange(ETAGES) + 0.5) * PAS


# --- la carte --------------------------------------------------------------------------------------------------
def garder():
    """Cloud : range la carte du laser dans data/reference (colonnes triées, écarts entre voisines, 5 cm près pour les altitudes)."""
    sys.path.insert(0, str(Path(__file__).resolve().parent / "outils"))
    import controle_feuillage as cf
    I, _, _, b, zr, zs, _, L = cf.scene(); d = lambda v: np.diff(np.round(v / 0.05).astype(np.int64), prepend=0).astype(np.int32)  # noqa: E731
    np.savez_compressed(CARTE, I0=I[0], dI=np.diff(I, axis=0, prepend=I[:1]).astype(np.int16), b=d(b), zr=d(zr), zs=d(zs), L=np.packbits(L, axis=1).T); print(f"{len(I)} colonnes, {int(L.sum())} cubes de feuillage -> {CARTE.name} ({CARTE.stat().st_size / 1e6:.1f} Mo)")


class Scene:
    """Colonnes de 50 cm du couloir : I, xy, b (distance au bord), zr (altitude de la route), zs (sol), L (colonnes, étages)."""

    def __init__(self):
        from scipy.spatial import cKDTree
        d = np.load(CARTE); v = lambda k: np.cumsum(d[k].astype(np.int64)) * 0.05  # noqa: E731
        self.I = d["I0"] + np.cumsum(d["dI"].astype(np.int64), 0); self.xy = (self.I + 0.5) * PAS + [X0, Y0]; self.b, self.zr, self.zs = v("b"), v("zr"), v("zs"); self.L = np.unpackbits(d["L"].T, axis=1)[:, :ETAGES].astype(bool); self.Z = self.zr[:, None] + H[None]; self.K = cKDTree(self.xy)


def _rangs(I, lo, forme):
    W = np.full(forme, -1, np.int32); W[I[:, 0] - lo[0], I[:, 1] - lo[1]] = np.arange(len(I)); return W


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


def dedans(S, F, x, y, z, m, s, lac, tan, marge=0.0):
    """Cubes couverts par un modèle (pied x, y, z ; échelle s ; lacet, tangage en degrés) : (colonnes, tableau colonnes × étages)."""
    _, hm, prof, _, _ = F[m]; h = hm * s; a = math.radians(-tan); dx, dy = math.cos(math.radians(lac)) * math.sin(a), -math.sin(math.radians(lac)) * math.sin(a)
    k = np.array(S.K.query_ball_point((x + dx * h / 2, y + dy * h / 2), prof.max() * s + math.hypot(dx, dy) * h / 2 + marge + 0.3), int)
    if not len(k):
        return k, np.zeros((0, ETAGES), bool)
    f = (S.Z[k] - z) / (h * math.cos(a)); q = np.hypot(S.xy[k, 0][:, None] - (x + f * h * dx), S.xy[k, 1][:, None] - (y + f * h * dy)); return k, (f > -marge / h) & (f < 1 + marge / h) & (q <= prof[np.clip((f * 10).astype(int), 0, 9)] * s + marge) & (S.Z[k] - S.zs[k][:, None] > 0.5)


# --- 10b : étages en trop -------------------------------------------------------------------------------------
def elaguer(S, F, modeles):
    """modeles : [(clé, étage ?, pied x, y, z, maillage, échelle, lacet, tangage, hauteur du pied au-dessus du sol)] ; rend {clé : facteur d'échelle (0 : à ôter)}."""
    L2 = gonfler(S.L, S.I, 2); out = {}; n = [0, 0, 0]
    for cle, etage, x, y, z, m, s, lac, tan, pied in modeles:
        def hors(f):
            zc = z + (0.5 if etage else 1.0) * (1 - f) * F[m][1] * s; k, D = dedans(S, F, x, y, zc, m, s * f, lac, tan); nb = int(D.sum()); return (float((D & ~L2[k]).sum()) / nb if nb >= 40 else 0.0)
        p = hors(1.0)
        if p <= 0.35 or (not etage and pied < 0.6):
            continue
        f = next((f for f in (0.85, 0.72) if hors(f) <= 0.35), 0.0 if etage else 0.72)
        if etage and f == 0.0 and p < 0.5:
            f = 0.72
        out[cle] = f; n[0 if f == 0.0 else 1 if etage else 2] += 1
    return out, {"etages_otes": n[0], "etages_retrecis": n[1], "cimes_retrecies": n[2]}


# --- 10b : devant la roche nue --------------------------------------------------------------------------------
NU, PLAGE_ROCHE = 0.70, 10                                  # part de roche nue derrière un modèle, et nombre de regards (mailles de 50 cm) à partir desquels il est de trop


def regards_vers_la_roche():
    """Regards des deux photos les plus proches vers les parois, une maille de 50 cm sur l'autre : (maille, appareil, part de vert que la photo y montre)."""
    import chaussee_photos as cp
    import roche_lidar
    from scipy.ndimage import gaussian_filter
    from scipy.spatial import cKDTree
    R = roche_lidar.charger()[0]; d = np.load(RACINE / "data" / "reference" / "sol_des_photos.npz"); C = cp.poses()[2]; K = cKDTree(C[:, :2]); X, V, A = [], [], []
    for c in "gd":
        v = d[f"roche_{c}_vert"]; n, k = min(len(v), len(R[c][0])), v.shape[1]; v = v[:n]; vu = R[c][1][:n, :k] & (v < 255); g = gaussian_filter(np.where(vu, v / 100.0, 0.0).astype(np.float32), 0.8) / np.maximum(gaussian_filter(vu.astype(np.float32), 0.8), 1e-3); w = np.zeros_like(vu); w[::2, ::2] = True; i, j = np.nonzero(vu & w); P = R[c][0][i, j]; dist, q = K.query(P[:, :2], 2)
        for e in range(2):
            m = dist[:, e] < 9.0; X.append(P[m]); V.append(g[i, j][m]); A.append(C[q[m, e]])
    return np.concatenate(X), np.concatenate(A), np.concatenate(V)


def devant_la_roche(F, lignes_csv, regards):
    """Lignes d'arbres.csv et d'arbustes dont le modèle cache surtout de la roche que les photos montrent nue : {rang : regards cachés}."""
    from scipy.spatial import cKDTree
    X, A, V = regards; v = lambda r, k: float(r.get(k) or 0)  # noqa: E731
    I = [i for i, r in enumerate(lignes_csv) if v(r, "bord_m") < 11 and r["maillage"] not in ("", "aucun")]; T = [lignes_csv[i] for i in I]; m = [r["maillage"].rsplit("/", 1)[1] for r in T]; s = np.array([float(r["echelle"]) for r in T]); a = np.radians([-float(r["tangage_deg"]) for r in T]); lac = np.radians([float(r["lacet_deg"]) for r in T]); h = np.array([v(r, "rehausse_m") for r in T])
    pen = np.column_stack([np.sin(a) * np.cos(lac), -np.sin(a) * np.sin(lac)]); xy = np.array([(float(r["x_l93"]) + v(r, "decale_x_m"), float(r["y_l93"]) + v(r, "decale_y_m")) for r in T]) + pen * h[:, None]; zp = np.array([float(r["z_sol_m"]) for r in T]) + h * np.cos(a); H_ = np.array([F[n][1] for n in m]) * s; P = np.array([F[n][2] for n in m]) * s[:, None]
    cache, nu = np.zeros(len(T)), np.zeros(len(T)); r = np.linspace(0.1, 0.985, 28); K = cKDTree(xy + pen * H_[:, None] / 2)
    for i0 in range(0, len(X), 4000):
        e = slice(i0, i0 + 4000); D = X[e] - A[e]; Q = (A[e][:, None] + r[None, :, None] * D[:, None]).reshape(-1, 3); L = np.linalg.norm(D, axis=1); pres = K.query_ball_point(Q[:, :2], 3.2); nb = np.array([len(p) for p in pres])
        if not nb.sum():
            continue
        j = np.repeat(np.arange(len(Q)), nb); k = np.concatenate([np.array(p, int) for p in pres if p]); f = (Q[j, 2] - zp[k]) / H_[k]; ok = (f > 0) & (f < 1); j, k, f = j[ok], k[ok], f[ok]; q = np.hypot(*(Q[j, :2] - xy[k] - pen[k] * (f * H_[k])[:, None]).T); ok = q < 0.8 * P[k, np.clip((f * 10).astype(int), 0, 9)]
        c, n = np.unique(k[ok].astype(np.int64) * 4000 + j[ok] // len(r), return_counts=True); k, j = c // 4000, (c % 4000).astype(int); ok = n * L[j] * 0.885 / 27 > 0.3; np.add.at(cache, k[ok], 1); np.add.at(nu, k[ok], V[e][j[ok]] < 0.15)
    return {I[i]: int(cache[i]) for i in np.flatnonzero((cache >= PLAGE_ROCHE) & (nu > NU * cache))}


# --- 10b : feuillage manquant ---------------------------------------------------------------------------------
def famille(essence):
    e = essence.lower(); return "pin" if e.startswith("pin") else "persistant" if any(k in e for k in ("vert", "olivier", "cypr", "genévrier", "thuya", "cèdre")) else "caduc"


def _objets():
    """Places (L93) des objets de la course et des panneaux, là où aucun feuillage bas ne doit venir."""
    import mobilier
    R = mobilier.Route(); out = []
    for o in mobilier.objets()[0]:
        if not o["type"].startswith(("rocher", "gris_", "projet_Poteau", "projet_Grillage", "projet_JambeDeForce", "projet_PiquetBois")):
            try:
                out.append([float(v) for v in R.point(o["pk_m"], o["cote"], o["decalage_m"])[:2]])
            except (KeyError, TypeError, ValueError):
                continue
    return np.array(out).reshape(-1, 2)


def completer(S, F, arbres, arbustes, otes, lignes, B, axe, sol, marque, vides=None):
    """arbres, arbustes : lignes déjà faites par 10b ; otes : (centres, rayons, hauteurs) des plantes que les photos ne montrent plus ou ôtées à la main ;
    lignes : troncs_photos.lignes_de_vue() ; vides : cubes où les photos voient le ciel (ciel_photos.vide), à ne pas remplir. Rend (lignes d'arbres.csv à ajouter, bilan)."""
    import plantes_du_bord as pb
    import troncs_photos
    from scipy.cluster.vq import kmeans2
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    from scipy.spatial import cKDTree
    C = np.zeros_like(S.L); v = lambda r, k: float(r.get(k) or 0)  # noqa: E731
    for r in [*arbres, *arbustes]:
        if v(r, "bord_m") < LARGE + 8 and r["maillage"] not in ("", "aucun"):
            lac, tan = float(r["lacet_deg"]), float(r["tangage_deg"]); a, h = math.radians(-tan), v(r, "rehausse_m"); k, D = dedans(S, F, float(r["x_l93"]) + h * math.sin(a) * math.cos(math.radians(lac)) + v(r, "decale_x_m"), float(r["y_l93"]) - h * math.sin(a) * math.sin(math.radians(lac)) + v(r, "decale_y_m"), float(r["z_sol_m"]) + h * math.cos(a), r["maillage"].rsplit("/", 1)[1], float(r["echelle"]), lac, tan); C[k] |= D
    M1, L1 = gonfler(C, S.I, 1), gonfler(S.L, S.I, 1); man = S.L & ~M1 & (H > 1.2)[None] & (S.Z - S.zs[:, None] > 1.0); total = int(S.L.sum()); nus = int(man.sum())
    c, e = np.nonzero(man); P = np.column_stack([S.xy[c], S.Z[c, e]]); P = P[cKDTree(P).query_ball_point(P, 0.95, return_length=True) >= 6]; q = cKDTree(P).query_pairs(0.95, output_type="ndarray"); _, lab = connected_components(coo_matrix((np.ones(len(q), np.int8), (q[:, 0], q[:, 1])), shape=(len(P), len(P))), directed=False)
    o = np.argsort(lab, kind="stable"); bornes = np.flatnonzero(np.diff(np.r_[-1, lab[o]])); boules = []
    for a, z in zip(bornes, np.r_[bornes[1:], len(o)]):
        if z - a >= GAIN_MINI:
            X = P[o[a:z]]; k = int(math.ceil(len(X) / PAR_BOULE)); l = kmeans2(X, k, minit="++", seed=29, iter=25)[1] if k > 1 else np.zeros(len(X), int); boules += [X[l == i] for i in range(k) if (l == i).sum() >= GAIN_MINI]
    boules.sort(key=lambda X: -len(X))
    A = [r for r in arbres if v(r, "bord_m") < 25 and r["maillage"] not in ("", "aucun")]; chemin = {r["maillage"].rsplit("/", 1)[-1]: r["maillage"] for r in A}; Xa = np.array([(float(r["x_l93"]) + v(r, "decale_x_m"), float(r["y_l93"]) + v(r, "decale_y_m"), float(r["z_sol_m"]) + 0.5 * (v(r, "rehausse_m") + float(r["hauteur_m"]))) for r in A]); Ra = np.array([0.5 * float(r["diametre_houppier_m"]) for r in A]); Ka = cKDTree(Xa)
    bas_du_houppier = [float(r["z_sol_m"]) + v(r, "rehausse_m") if r.get("tronc") else -1e9 for r in A]; yeuse = next((j for j, r in enumerate(A) if r["essence"].startswith("chêne vert")), 0); sous_pins = 0
    co, Ro, Ho = otes; Ko = cKDTree(co) if len(co) else None; obj = _objets(); Kobj = cKDTree(obj) if len(obj) else None; rng = np.random.default_rng(2912); L = []; refus = {"deborde": 0, "peu_de_gain": 0, "sur_la_route": 0, "ote_des_photos": 0, "objet": 0, "dans_le_ciel": 0}
    for X in boules:
        m0 = X.mean(0); R = max(2.0 * math.sqrt(0.5 * (X[:, 0].var() + X[:, 1].var())), 0.6); ht = max(3.46 * X[:, 2].std(), 0.9); w = Ka.query_ball_point(m0, 7.0) or [int(Ka.query(m0)[1])]; i = min(w, key=lambda j: np.linalg.norm(Xa[j] - m0) - Ra[j])
        if famille(A[i]["essence"]) == "pin" and m0[2] + 0.5 * ht < bas_du_houppier[i] - 0.3:          # sous la première branche d'un pin : c'est le sous-bois de chênes verts, pas du pin (30/12/2026 : mur pâle d'aiguilles au bord du PK 2902 d, là où les photos montrent des chênes verts sombres)
            q_ = [j for j in w if famille(A[j]["essence"]) != "pin"]; i = min(q_, key=lambda j: np.linalg.norm(Xa[j] - m0) - Ra[j]) if q_ else yeuse; sous_pins += 1
        m = min((x for x in MODELES[famille(A[i]["essence"])] if x in chemin), key=lambda x: abs(math.log(F[x][1] / (2 * F[x][2].max()) / (ht / (2 * R))))); _, hm, prof, _, _ = F[m]; s0 = math.sqrt(ht / hm * R / prof.max()); zc = float((prof ** 2 * (np.arange(10) + 0.5)).sum() / (prof ** 2).sum()) * hm / 10
        if Ko is not None and any(math.hypot(*(co[j] - m0[:2])) < max(Ro[j], 1.0) and Ho[j] > 1.5 for j in Ko.query_ball_point(m0[:2], 5.0)):
            refus["ote_des_photos"] += 1; continue
        cause = "peu_de_gain"
        for f in (1.0, 0.88, 0.77, 0.67, 0.58):
            s = s0 * f; zp = m0[2] - zc * s; k, D = dedans(S, F, m0[0], m0[1], zp, m, s, 0.0, 0.0); nb, gain = int(D.sum()), int((D & man[k]).sum())
            if gain < GAIN_MINI:
                break
            if vides is not None and (D & vides[k]).sum() > 0.06 * nb:
                cause = "dans_le_ciel"; continue
            if (D & ((S.b[k] < 0.3)[:, None] & (H < 4.3)[None])).any():
                cause = "sur_la_route"; continue
            if (D & ~L1[k]).sum() > HORS_MAXI * nb:
                cause = "deborde"; continue
            if Kobj is not None and zp - S.zs[k].min() < 3.5 and Kobj.query(m0[:2])[0] < prof.max() * s + 0.6:
                cause = "objet"; continue
            k, D = dedans(S, F, m0[0], m0[1], zp, m, s, 0.0, 0.0, 0.5); w = man[k]; w[D] = False; man[k] = w; L.append((m0[0], m0[1], zp, m, s, A[i]["essence"])); cause = ""; break
        if cause:
            refus[cause] += 1
    if not L:
        return [], {"cubes_du_laser": total, "nus_avant": nus}
    X = np.array([q[:3] for q in L]); mini, _ = troncs_photos.encore_caches(X, np.array([F[q[3]][1] * q[4] for q in L]), np.array([F[q[3]][2] * q[4] for q in L]), lignes); devant = mini > 0; L, X = [q for q, d in zip(L, devant) if not d], X[~devant]
    pk, t, b, zr = pb.au_bord(X[:, :2], B); z = sol(X[:, :2]); z = np.where(np.isfinite(z), z, zr); da = cKDTree(axe).query(X[:, :2])[0]; out = []; verts = pb.encore_verts(pk, t, b)
    for i, (x, y, zp, m, s, ess) in enumerate(L):
        pied = max(zp - float(z[i]), 0.0); ch = pb.saison(chemin[m], (x, y), verts[i]); m = ch.rsplit("/", 1)[1]          # même couleur que le bouquet voisin
        out.append({"x_l93": f"{x:.2f}", "y_l93": f"{y:.2f}", "z_sol_m": f"{z[i]:.2f}", "hauteur_m": f"{pied + F[m][1] * s:.2f}", "diametre_houppier_m": f"{2 * F[m][2].max() * s:.1f}", "essence": ess, "famille_jeu": ch[len("/Game/"):].rsplit("/", 1)[0], "element_jeu_propose": m, "regle_essence": marque, "dist_axe_m": f"{da[i]:.1f}", "pk_m": f"{pk[i]:.1f}",
                    "cote": "gauche" if t[i] < 0 else "droite", "detection": ORIGINE, "maillage": ch, "echelle": f"{s:.3f}", "rehausse_m": f"{pied:.2f}", "lacet_deg": f"{rng.uniform(-180, 180):.1f}", "tangage_deg": "0.0", "tronc_diam_m": "0.00", "bord_m": f"{b[i]:.2f}", "decale_x_m": "0.00", "decale_y_m": "0.00"})
    return out, {"cubes_du_laser": total, "nus_avant": nus, "nus_apres": int(man.sum()), "ajoutes": len(out), "otes_devant_un_tronc": int(devant.sum()), "sous_les_pins": sous_pins, "refus": refus}


# --- 10b : rien ne flotte -------------------------------------------------------------------------------------
ECART_MAXI, JEU = 1.35, 0.25                                # m : un feuillage sans support est rapproché de son voisin d'autant au plus ; recouvrement voulu


def _tranches(F, T):
    """Dix tranches par modèle, plus une tous les 50 cm le long des troncs posés : (rang du modèle, centre, rayon, demi-hauteur)."""
    import plantes_du_bord
    v = lambda r, k: float(r.get(k) or 0)  # noqa: E731
    n = len(T); m = [r["maillage"].rsplit("/", 1)[1] for r in T]; s = np.array([float(r["echelle"]) for r in T]); a = np.radians([-float(r["tangage_deg"]) for r in T]); lac = np.radians([float(r["lacet_deg"]) for r in T]); h = np.array([v(r, "rehausse_m") for r in T]); H_ = np.array([F[q][1] for q in m]) * s; P = np.array([F[q][2] for q in m]) * s[:, None]
    pen = np.column_stack([np.sin(a) * np.cos(lac), -np.sin(a) * np.sin(lac)]); pied = np.array([(float(r["x_l93"]), float(r["y_l93"]), float(r["z_sol_m"])) for r in T]); xy = pied[:, :2] + [[v(r, "decale_x_m"), v(r, "decale_y_m")] for r in T] + pen * h[:, None]; z = pied[:, 2] + h * np.cos(a)
    I = np.repeat(np.arange(n), 10); f = np.tile((np.arange(10) + 0.5) / 10, n); Q = np.column_stack([xy[I] + pen[I] * (f * H_[I])[:, None], z[I] + f * H_[I]]); R = P[I, np.tile(np.arange(10), n)]; feuille = R > 0.15 * P.max(1)[I]; seul = np.array([bool(r.get("tronc")) or v(r, "rehausse_m") < 1.0 for r in T]); ok = feuille | seul[I]; X = [(I[ok], Q[ok], np.maximum(R[ok], 0.2), 0.06 * H_[I[ok]] + 0.17)]
    for i, r in enumerate(T):
        if r.get("tronc"):
            t = np.arange(0.5, h[i] + 0.3 * H_[i], 0.5)
            if len(t):
                X.append((np.full(len(t), i), pied[i] + np.column_stack([plantes_du_bord.trace_du_tronc(r, t), t]), np.full(len(t), 0.2), np.full(len(t), 0.3)))
    return [np.concatenate([x[k] for x in X]) for k in range(4)] + [seul, P.max(1)]


def _prise(a, b):
    """Recouvrement qu'il faut entre deux feuillages pour qu'ils tiennent ensemble à l'œil : le tiers du plus petit ; un tronc (20 cm) doit passer dans le feuillage."""
    m = np.minimum(a, b); return np.where(m <= 0.201, 0.2 + 0.25 * np.maximum(a, b), np.maximum(JEU - 0.10, 0.33 * m))


def _pieds_vus():
    """Troncs que les photos suggèrent sans que l'inventaire les garde (deux photos au moins) : x, y, diamètre, note."""
    f = Path(__file__).resolve().parents[1] / "data" / "reference" / "troncs_photos.csv"; g = f.with_name("troncs_profondeur.csv")
    v = lambda r, k: float(r[k] or 0)  # noqa: E731
    if g.exists():
        return np.array([(v(r, "x_l93"), v(r, "y_l93"), v(r, "diametre_m"), v(r, "note")) for r in csv.DictReader(open(g, encoding="utf-8")) if r["garde"] != "1" and v(r, "bord_m") > 1.0]).reshape(-1, 4)
    if not f.exists():
        return np.zeros((0, 4))
    return np.array([(v(r, "x_l93"), v(r, "y_l93"), v(r, "diametre_m"), v(r, "note")) for r in csv.DictReader(open(f, encoding="utf-8")) if v(r, "garde") != 1 and v(r, "photos_pour") >= 2 and v(r, "bord_m") > 1.0]).reshape(-1, 4)


def _planter(pb, F, r, ess, sol, B, vus):
    """Donne un tronc au gros houppier r : le pied vu sur les photos s'il y en a un à portée, sinon à l'aplomb, écarté de la route jusqu'à 4,2 m. Vrai si c'est possible."""
    import inclinaison_troncs
    v = lambda k: float(r.get(k) or 0)  # noqa: E731
    xy = np.array([v("x_l93"), v("y_l93")]); dec = np.array([v("decale_x_m"), v("decale_y_m")]); cime = xy + dec; h = v("rehausse_m"); m = r["maillage"].rsplit("/", 1)[1]; portee = min(0.40 * h + 0.6, 5.0); P, diam = None, float(pb.diametre(ess, v("hauteur_m")))
    if len(vus):
        d = np.hypot(*(vus[:, :2] - cime).T); k = np.flatnonzero(d < portee)
        if len(k):
            k = k[int(np.argmax(vus[k, 3] / (1 + 0.5 * d[k])))]; P, diam = vus[k, :2], float(np.clip(vus[k, 2], 0.12, min(1.5 * diam + 0.05, 0.8)))
    if P is None:
        pk, t, b, _ = pb.au_bord(cime[None], B); recul = max(4.2 - float(b[0]), 0.0)
        if recul > 0.32 * h:
            return False
        P = cime + pb.vers_l_exterieur(pk, t)[0] * recul
    z = float(sol(P[None])[0])
    if not np.isfinite(z):
        return False
    pk, t, b, _ = pb.au_bord(P[None], B); pied = h + v("z_sol_m") - z; haut = v("hauteur_m") + v("z_sol_m") - z; dec = cime - P
    if pied < 0.6:
        return False
    T = pb.tronc([(r["maillage"], v("echelle"), pied, 0.0, 0.0)], haut, ess, diam, 0.7, 0.0, "")
    if not T:
        return False
    hj = pb.vise(m, v("echelle"), pied, 1); l, a = np.radians(v("lacet_deg")), np.radians(-v("tangage_deg")); w = dec + np.array([np.cos(l), -np.sin(l)]) * np.sin(a) * hj; pente = inclinaison_troncs.lire(P[None])[0]; pente = np.clip(pente, -0.35, 0.35) if np.isfinite(pente[0]) else 0.4 * w / hj; n, s, base, la, ta, ro = pb.courber(T, w, hj, pente)
    r |= {"x_l93": f"{P[0]:.2f}", "y_l93": f"{P[1]:.2f}", "z_sol_m": f"{z:.2f}", "rehausse_m": f"{pied:.2f}", "hauteur_m": f"{haut:.2f}", "decale_x_m": f"{dec[0]:.2f}", "decale_y_m": f"{dec[1]:.2f}", "bord_m": f"{b[0]:.2f}", "pk_m": f"{pk[0]:.1f}",
          "tronc": n, "tronc_echelle": f"{s:.3f}", "tronc_base_m": f"{base:.2f}", "tronc_lacet_deg": f"{la:.1f}", "tronc_tangage_deg": f"{ta:.1f}", "tronc_roulis_deg": f"{ro:.1f}", "tronc_diam_m": f"{diam:.2f}"}; return True


def raccrocher(F, arbres, B, sol):
    """Aucun feuillage ne reste en l'air : un modèle sans tronc et qui ne touche aucun arbre porté est rapproché de son voisin (1,35 m au plus) ; un gros houppier
    reçoit un tronc (_planter) ; le reste est ôté. Rend (lignes gardées, bilan)."""
    import plantes_du_bord as pb
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    from scipy.spatial import cKDTree
    pris = [i for i, r in enumerate(arbres) if r["maillage"] not in ("", "aucun")]; T = [arbres[i] for i in pris]; n = len(T); I, Q, R, D, seul, large = _tranches(F, T); K = cKDTree(Q); k = np.flatnonzero(~seul[I]); L = K.query_ball_point(Q[k], np.minimum(R[k], 6.0) + 3.5); nb = np.array([len(x) for x in L]); u = np.repeat(k, nb); w = np.concatenate([np.array(x, int) for x in L])
    ok = (I[u] != I[w]) & (np.hypot(*(Q[u, :2] - Q[w, :2]).T) < R[u] + R[w] - _prise(R[u], R[w])) & (np.abs(Q[u, 2] - Q[w, 2]) < D[u] + D[w]); _, lab = connected_components(coo_matrix((np.ones(int(ok.sum()), np.int8), (I[u[ok]], I[w[ok]])), shape=(n, n)), directed=False); porte = np.zeros(lab.max() + 1, bool); porte[lab[seul]] = True; vole = ~porte[lab]
    g = np.flatnonzero(~vole[I]); Kg = cKDTree(Q[g]); bilan = {"en_l_air": int(vole.sum()), "rapproches": 0, "troncs_donnes": 0, "otes": 0}; oter = set(); b = np.array([float(r.get("bord_m") or 99) for r in T]); tr = {i: [] for i in np.flatnonzero(vole)}
    for q in np.flatnonzero(vole[I]):
        tr[I[q]].append(q)
    cle = {x[0]: c for c, x in pb.MODELES.items()}; vus = _pieds_vus()
    for c in np.unique(lab[vole]):
        J = np.flatnonzero(lab == c); q = np.concatenate([tr[j] for j in J]).astype(int); mieux = (99.0, None)
        for a, x in zip(q, Kg.query_ball_point(Q[q], R[q] + 5.0)):
            if x:
                x = g[np.array(x, int)]; dh = np.hypot(*(Q[x, :2] - Q[a, :2]).T) - R[a] - R[x]; dv = np.abs(Q[x, 2] - Q[a, 2]) - D[a] - D[x]; je = _prise(R[a], R[x]) + 0.10; e = np.hypot(np.maximum(dh + je, 0), np.maximum(dv + 0.1, 0)); j = int(e.argmin())
                if e[j] < mieux[0]:
                    d = Q[x[j]] - Q[a]; l = max(float(np.hypot(d[0], d[1])), 1e-6); mieux = (float(e[j]), np.array([d[0] / l * max(dh[j] + je[j], 0), d[1] / l * max(dh[j] + je[j], 0), math.copysign(max(dv[j] + 0.1, 0), d[2])]))
        if mieux[0] <= ECART_MAXI:
            for j in J:
                r = T[j]; r["decale_x_m"] = f"{float(r.get('decale_x_m') or 0) + mieux[1][0]:.2f}"; r["decale_y_m"] = f"{float(r.get('decale_y_m') or 0) + mieux[1][1]:.2f}"; r["rehausse_m"] = f"{float(r['rehausse_m']) + mieux[1][2]:.2f}"; r["hauteur_m"] = f"{float(r['hauteur_m']) + mieux[1][2]:.2f}"
            bilan["rapproches"] += len(J); continue
        if any(large[j] >= 1.0 and T[j]["essence"] in cle and _planter(pb, F, T[j], cle[T[j]["essence"]], sol, B, vus) for j in J[np.argsort(-large[J])][:4]):
            bilan["troncs_donnes"] += 1; continue
        oter |= {pris[i] for i in J}; bilan["otes"] += len(J)
    return [r for i, r in enumerate(arbres) if i not in oter], bilan


if __name__ == "__main__":
    if sys.argv[1:2] == ["garder"]:
        garder()
    else:
        print(__doc__)
