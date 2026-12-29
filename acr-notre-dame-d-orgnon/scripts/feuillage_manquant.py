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


# --- 10b : feuillage manquant ---------------------------------------------------------------------------------
def famille(essence):
    e = essence.lower(); return "pin" if e.startswith("pin") else "persistant" if any(k in e for k in ("vert", "olivier", "cypr", "genévrier", "thuya", "cèdre")) else "caduc"


def _objets():
    """Places (L93) des objets de la course et des panneaux, là où aucun feuillage bas ne doit venir."""
    import mobilier
    R = mobilier.Route(); out = []
    for o in mobilier.objets()[0]:
        if not o["type"].startswith(("rocher", "projet_Poteau", "projet_Grillage", "projet_JambeDeForce", "projet_PiquetBois")):
            try:
                out.append([float(v) for v in R.point(o["pk_m"], o["cote"], o["decalage_m"])[:2]])
            except (KeyError, TypeError, ValueError):
                continue
    return np.array(out).reshape(-1, 2)


def completer(S, F, arbres, arbustes, otes, lignes, B, axe, sol, marque):
    """arbres, arbustes : lignes déjà faites par 10b ; otes : (centres, rayons, hauteurs) des plantes que les photos ne montrent plus ou ôtées à la main ;
    lignes : troncs_photos.lignes_de_vue(). Rend (lignes d'arbres.csv à ajouter, bilan)."""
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
    co, Ro, Ho = otes; Ko = cKDTree(co) if len(co) else None; obj = _objets(); Kobj = cKDTree(obj) if len(obj) else None; rng = np.random.default_rng(2912); L = []; refus = {"deborde": 0, "peu_de_gain": 0, "sur_la_route": 0, "ote_des_photos": 0, "objet": 0}
    for X in boules:
        m0 = X.mean(0); R = max(2.0 * math.sqrt(0.5 * (X[:, 0].var() + X[:, 1].var())), 0.6); ht = max(3.46 * X[:, 2].std(), 0.9); w = Ka.query_ball_point(m0, 7.0) or [int(Ka.query(m0)[1])]; i = min(w, key=lambda j: np.linalg.norm(Xa[j] - m0) - Ra[j])
        m = min((x for x in MODELES[famille(A[i]["essence"])] if x in chemin), key=lambda x: abs(math.log(F[x][1] / (2 * F[x][2].max()) / (ht / (2 * R))))); _, hm, prof, _, _ = F[m]; s0 = math.sqrt(ht / hm * R / prof.max()); zc = float((prof ** 2 * (np.arange(10) + 0.5)).sum() / (prof ** 2).sum()) * hm / 10
        if Ko is not None and any(math.hypot(*(co[j] - m0[:2])) < max(Ro[j], 1.0) and Ho[j] > 1.5 for j in Ko.query_ball_point(m0[:2], 5.0)):
            refus["ote_des_photos"] += 1; continue
        cause = "peu_de_gain"
        for f in (1.0, 0.88, 0.77, 0.67, 0.58):
            s = s0 * f; zp = m0[2] - zc * s; k, D = dedans(S, F, m0[0], m0[1], zp, m, s, 0.0, 0.0); nb, gain = int(D.sum()), int((D & man[k]).sum())
            if gain < GAIN_MINI:
                break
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
    pk, t, b, zr = pb.au_bord(X[:, :2], B); z = sol(X[:, :2]); z = np.where(np.isfinite(z), z, zr); da = cKDTree(axe).query(X[:, :2])[0]; out = []
    for i, (x, y, zp, m, s, ess) in enumerate(L):
        pied = max(zp - float(z[i]), 0.0); ch = chemin[m]
        out.append({"x_l93": f"{x:.2f}", "y_l93": f"{y:.2f}", "z_sol_m": f"{z[i]:.2f}", "hauteur_m": f"{pied + F[m][1] * s:.2f}", "diametre_houppier_m": f"{2 * F[m][2].max() * s:.1f}", "essence": ess, "famille_jeu": ch[len("/Game/"):].rsplit("/", 1)[0], "element_jeu_propose": m, "regle_essence": marque, "dist_axe_m": f"{da[i]:.1f}", "pk_m": f"{pk[i]:.1f}",
                    "cote": "gauche" if t[i] < 0 else "droite", "detection": ORIGINE, "maillage": ch, "echelle": f"{s:.3f}", "rehausse_m": f"{pied:.2f}", "lacet_deg": f"{rng.uniform(-180, 180):.1f}", "tangage_deg": "0.0", "tronc_diam_m": "0.00", "bord_m": f"{b[i]:.2f}", "decale_x_m": "0.00", "decale_y_m": "0.00"})
    return out, {"cubes_du_laser": total, "nus_avant": nus, "nus_apres": int(man.sum()), "ajoutes": len(out), "otes_devant_un_tronc": int(devant.sum()), "refus": refus}


if __name__ == "__main__":
    if sys.argv[1:2] == ["garder"]:
        garder()
    else:
        print(__doc__)
