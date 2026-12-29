"""Sous-bois clairs : la vraie densité du feuillage, par tranche de hauteur (29/12/2026).

    python scripts/densite_feuillage.py mesurer      # dans le cloud seulement (nuage brut) : écrit data/reference/densite_feuillage.npz (0,8 Mo)
    puis scripts/10b_vegetation_reelle.py, qui appelle eclaircir()

Défaut vu au premier tour (602 g, 900 g, 1601 g, 5202 g, 5399 g, 6142 g…) : des arbres « en boule jusqu'au sol » cachaient les troncs, alors que les photos
montrent un sous-bois sombre où le regard passe. Cause : un seul retour laser dans un cube de 50 cm suffisait pour y mettre du feuillage plein.
Mesure : la part des retours laser qui passent sous une tranche de 1,5 m donne sa densité (surface de feuilles par mètre cube) : densité = -ln(retours
dessous / retours dessous et dedans) / (0,5 × 1,5). Un vrai houppier fait 0,4 à 0,7 (chêne) ou 0,25 à 0,5 (pin) ; un sous-bois où l'on voit loin, moins de 0,2.
Contrôle du 29/12 : sur 628 étages posés dans du feuillage de densité < 0,1 et jugés par les photos, 91 % sont dans du vide sur les photos aussi.
  eclaircir() : étage de feuillage trop clair, ou que les photos traversent : ôté ; un peu clair : rétréci ; arbre d'une pièce dont le bas est vide : relevé
                autour de sa cime, son tronc redevient visible.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
RACINE = Path(__file__).resolve().parents[1]
FICHIER = RACINE / "data" / "reference" / "densite_feuillage.npz"
MAXI, CRAN = 1.5, 0.1                                       # densité gardée jusqu'à 1,5, par crans de 0,1 (16 valeurs, quatre bits)
PLEIN = {"AleppoPine": 0.32, "BlackpineMonteCarlo": 0.32, "Boxthorn": 0.50}; PLEIN_AUTRE = 0.45      # densité d'un houppier franc de cette essence (médianes mesurées au laser sur nos arbres)
VIDE, CLAIR = 0.50, 0.90                                    # part de cette densité : au-dessous de VIDE l'étage est ôté ; entre les deux il est rétréci
VU_PLEIN, VU_VIDE, JUGES = 0.35, 0.04, 30                   # part de cubes pleins vus par les photos : garde l'étage ; l'ôte ; cubes jugés au moins


def mesurer():
    """Cloud : densité par cube de 50 cm (moyennée sur 1,5 m), rangée par mailles de 1 m."""
    import feuillage_manquant as fm
    import vegetation_lidar as vl
    S = fm.Scene(); I = S.I; lo = I.min(0); W = fm._rangs(I, lo, I.max(0) - lo + 1); T, A = vl._table(); N = np.zeros((len(I), fm.ETAGES), np.int32); G = np.zeros(len(I), np.int32)
    for a, c in T.values():
        cl = np.asarray(A["classe"][a:a + c]); g = np.isin(cl, (2, 3, 4, 5)); P, cl = np.asarray(A["xyz"][a:a + c])[g], cl[g]; q = np.floor(P[:, :2] / fm.PAS).astype(int) - lo; g = (q >= 0).all(1) & (q < W.shape).all(1); P, q, cl = P[g], q[g], cl[g]
        r = W[q[:, 0], q[:, 1]]; g = r >= 0; r, z, cl = r[g], P[g, 2], cl[g]; h = z - S.zs[r]; sol = (cl == 2) | (h < 0.3); np.add.at(G, r[sol], 1); e = np.floor((z - S.zr[r] - fm.BAS) / fm.PAS).astype(int); g = ~sol & (h < 38) & (e >= 0) & (e < fm.ETAGES); np.add.at(N, (r[g], e[g]), 1)
    lo = I.min(0) - 1; W = fm._rangs(I, lo, I.max(0) - lo + 3); q = I - lo; Ns, Gs = np.zeros_like(N), np.zeros_like(G)
    for a in (-1, 0, 1):
        for b in (-1, 0, 1):
            n = W[q[:, 0] + a, q[:, 1] + b]; g = np.flatnonzero(n >= 0); Ns[g] += N[n[g]]; Gs[g] += G[n[g]]
    tranche = Ns.copy(); tranche[:, 1:] += Ns[:, :-1]; tranche[:, :-1] += Ns[:, 1:]; dessous = Gs[:, None] + np.concatenate([np.zeros((len(I), 2), np.int32), np.cumsum(Ns, 1)[:, :-2]], 1); tout = dessous + tranche
    D = np.where(tout >= 6, -np.log(np.maximum(dessous, 0.5) / np.maximum(tout, 1)) / (0.5 * 1.5), 2.0); D = np.minimum(D, 2.0)                       # trop peu de retours pour juger (feuillage très épais au-dessus) : tenu pour plein
    J = I // 2; u, inv = np.unique(J[:, 0].astype(np.int64) * 100000 + J[:, 1], return_inverse=True); nb = np.bincount(inv); M = np.stack([np.bincount(inv, weights=0.5 * (D[:, 2 * e] + D[:, 2 * e + 1])) / nb for e in range(fm.ETAGES // 2)], 1)
    Q = np.round(np.minimum(M, MAXI) / CRAN).astype(np.uint8); np.savez_compressed(FICHIER, colonnes=np.diff(u, prepend=0), densite=((Q[:, ::2] << 4) | Q[:, 1::2]).T); print(f"{len(u)} mailles de 1 m, {int(N.sum())} retours de végétation, {int(G.sum())} au sol -> {FICHIER.name} ({FICHIER.stat().st_size / 1e6:.1f} Mo)")


def lire(S):
    """Densité (colonnes, étages) de la scène de feuillage_manquant, ou None si le fichier manque."""
    if not FICHIER.exists():
        return None
    d = np.load(FICHIER); u = np.cumsum(d["colonnes"]); P = d["densite"].T; Q = np.stack([P >> 4, P & 15], 2).reshape(len(P), -1); k = (S.I[:, 0] // 2).astype(np.int64) * 100000 + S.I[:, 1] // 2; r = np.minimum(np.searchsorted(u, k), len(u) - 1)
    D = np.repeat(Q[r], 2, axis=1)[:, :S.L.shape[1]].astype(np.float32) * CRAN; D[u[r] != k] = MAXI; return D


def _famille(m):
    return m.replace("SM_", "").rstrip("0123456789")


def _vus(C, K, F, x, y, z, m, s, bas=0.0, haut=1.0):
    """Ce que les photos voient dans la part [bas, haut] du modèle : (cubes jugés, part pleine)."""
    if C is None:
        return 0, 0.0
    _, hm, prof, _, _ = F[m]; h = hm * s; k = np.array(K.query_ball_point((x, y), prof.max() * s), int)
    if not len(k):
        return 0, 0.0
    Z = C.zs[k][:, None] + (np.arange(C.E.shape[1]) + 0.5) * 0.25; f = (Z - z) / h; q = np.hypot(*(C.xy[k] - [x, y]).T)[:, None]; e = C.E[k][(f > bas) & (f < haut) & (q <= prof[np.clip((f * 10).astype(int), 0, 9)] * s) & (Z - C.zs[k][:, None] > 0.6)]
    a, b = int((e == 1).sum()), int((e == 2).sum()); return a + b, b / max(a + b, 1)


def eclaircir(S, F, modeles, facteur, D):
    """modeles et facteur : ceux de feuillage_manquant.elaguer ; D : lire(S). Complète facteur sur place ; rend le bilan."""
    import feuillage_manquant as fm
    import volumes_photos
    from scipy.spatial import cKDTree
    C = volumes_photos.lire(); K = None if C is None else cKDTree(C.xy); n = {"etages_dans_le_vide": 0, "etages_traverses_par_les_photos": 0, "etages_retrecis": 0, "arbres_releves": 0, "gardes_car_vus_pleins": 0}
    for cle, etage, x, y, z, m, s, lac, tan, pied in modeles:
        f0 = facteur.get(cle, 1.0)
        if f0 == 0.0:
            continue
        h = F[m][1] * s; z0 = z + (0.5 if etage else 1.0) * (1 - f0) * h; s0 = s * f0; h0 = h * f0; plein = PLEIN.get(_famille(m), PLEIN_AUTRE); a = math.radians(-tan); u = np.array([math.cos(math.radians(lac)), -math.sin(math.radians(lac))]) * math.sin(a)
        def note(bas, haut, zp, sp):
            k, M = fm.dedans(S, F, x, y, zp, m, sp, lac, tan); fr = (S.Z[k] - zp) / (F[m][1] * sp * math.cos(a)); M &= (fr >= bas) & (fr < haut); return (float(np.minimum(D[k][M], 1.5 * plein).mean()) / plein, int(M.sum())) if M.any() else (1.0, 0)
        if etage:
            r, nb = note(0.0, 1.0, z0, s0)
            if nb < 4:
                continue
            j, p = _vus(C, K, F, x + u[0] * h0 / 2, y + u[1] * h0 / 2, z0, m, s0)
            if r < VIDE and j >= JUGES and p > VU_PLEIN:
                n["gardes_car_vus_pleins"] += 1; continue
            if r < VIDE:
                facteur[cle] = 0.0; n["etages_dans_le_vide"] += 1
            elif j >= 2 * JUGES and p < VU_VIDE and r < 1.0:
                facteur[cle] = 0.0; n["etages_traverses_par_les_photos"] += 1
            elif r < CLAIR:
                facteur[cle] = f0 * max(math.sqrt(r / CLAIR), 0.75); n["etages_retrecis"] += 1
        elif pied + h * (1 - f0) < 1.5 and h0 > 3.0:                          # arbre d'une pièce, feuillu depuis le sol : son tiers bas est-il vraiment plein ?
            for g in (1.0, 0.85, 0.72, 0.60):
                zp = z0 + (1 - g) * h0; r, nb = note(0.0, 0.35, zp, s0 * g); j, p = _vus(C, K, F, x, y, zp, m, s0 * g, 0.0, 0.35)
                if nb < 4 or (r >= VIDE and not (j >= 2 * JUGES and p < VU_VIDE and r < 0.8)) or (j >= JUGES and p > VU_PLEIN):
                    break
            if g < 1.0:
                facteur[cle] = f0 * g; n["arbres_releves"] += 1
    return n


if __name__ == "__main__":
    if sys.argv[1:] != ["mesurer"]:
        sys.exit(__doc__)
    mesurer()
