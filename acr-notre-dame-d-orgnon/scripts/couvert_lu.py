"""Garrigue basse des talus ouverts, à la densité lue sur les photos (29/12/2026).

Constat : aux PK 3700, 4170, 4350, 4930 ou 4980, les photos montrent une garrigue serrée de 40 à 90 cm (romarin, ciste, chêne kermès, genévrier) sur
40 à 60 % du sol ; notre décor y laissait un talus presque nu. Deux raisons : le laser de 2021 range ces petites plantes avec le sol, et au soleil leur
vert-gris passe, dans le tri par couleur, pour de l'herbe sèche.
La densité vient donc de la lecture à l'œil des photos (`buis.dens` de data/reference/releve_bords, tous les 12 m, des deux côtés). Les plantes vont là où
la photo montre des plantes, vertes ou grises, plutôt que la roche ou la terre ; jamais sur une pente de plus de 53 degrés.
Appelé par 10b_vegetation_reelle.py après les autres sources : il ne complète que ce qui manque encore.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
RACINE = Path(__file__).resolve().parents[1]
GARRIGUE = {"garrigue", "genevrier", "genet"}                     # groupes d'espèces des talus ouverts (GROUPE dans 10b)
FENETRE, PRES, LOIN = 3.0, 6.0, 14.0                              # m : longueur de travail, largeur jugée par l'œil, largeur complétée
RESTE = 0.05                                                      # la lecture compte aussi un peu d'herbe : on vise cette part de moins


def _preuve(c, n):
    """Part de plantes, vertes ou grises, vue par les photos : carreaux de 50 cm (n, 40) ; au-delà de dix mètres, la moyenne des derniers mètres vus."""
    from scipy.ndimage import uniform_filter1d
    S = np.load(RACINE / "data" / "reference" / "sol_des_photos.npz"); E = np.full((n, 40), np.nan, np.float32); T = {}
    for k in ("vert", "sec"):
        a = S[f"{c}_{k}"][: 2 * n].astype(np.float32); a[a > 100] = np.nan; a = np.vstack([a, np.full((2 * n - len(a), a.shape[1]), np.nan, np.float32)]); T[k] = np.nanmean(np.stack([a[i::2, j::2] for i in (0, 1) for j in (0, 1)]), 0)
    e = np.clip((T["vert"] + 0.85 * T["sec"]) / 100, 0, 1); E[:, :e.shape[1]] = e; b = E[:, 13:20]; m = np.isfinite(b).sum(1); v = uniform_filter1d(np.where(m > 0, np.nansum(b, 1), 0.0), 9) / np.maximum(uniform_filter1d(m.astype(float), 9), 1e-3); E[:, 20:] = np.where(uniform_filter1d((m > 0).astype(float), 9) > 0.1, v, np.nan)[:, None]
    return E


def completer(V, lus, rng):
    """Ajoute à V (dict de tableaux de l'étape 10b) les plantes basses qui manquent. Renvoie (V, bilan)."""
    import warnings
    from scipy.ndimage import gaussian_filter
    from scipy.spatial import cKDTree

    import buissons_photos
    import couvert_bas
    import sous_bois_photos
    R = couvert_bas.ruban(); s, t = R["s"], R["t"]; PAS = couvert_bas.PAS; neuf = []; bilan = {"talus_completes_m": 0.0, "couvert_avant": [], "couvert_vise": []}
    bas = np.flatnonzero((V["base"] < 0.9) & (V["R"] > 0.12)); rayon = np.where(V["H"][bas] > 3.0, 0.75, 0.9) * V["R"][bas] + 0.08
    for c in "gd":
        X, bon = R[c]; L = lus[c]; pk = np.array([e[0] for e in L]); arbre = cKDTree(X.reshape(-1, 2)); pris = np.zeros(X.shape[:2], bool); vois = arbre.query_ball_point(V["c"][bas], rayon)
        pris.reshape(-1)[np.concatenate([np.asarray(v, int) for v in vois if len(v)])] = True; i0 = np.abs(pk[None] - s[:, None]).argmin(1)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore"); E = _preuve(c, len(s))
        dens, larg = np.interp(s, pk, [e[2] for e in L]), np.interp(s, pk, [e[1] for e in L]); hl = np.interp(s, pk, [e[3] for e in L]); part = np.array([sum(v for k, v in e[5].items() if k in GARRIGUE) / max(sum(e[5].values()), 1e-6) for e in L])
        ouvert = np.array([e[6] in ("aire", "chemin", "parapet", "mur") for e in L])[i0]; zone = ((s > sous_bois_photos.GARRIGUE[0]) & (s < sous_bois_photos.GARRIGUE[1])) | (np.interp(s, pk, part) >= 0.4); zone &= ~ouvert & (s < sous_bois_photos.APRES_ARRIVEE)
        z = buissons_photos._sol(X); raide = np.hypot(np.gradient(z, PAS, axis=0), np.gradient(z, PAS, axis=1)); libre = bon & (raide < 1.35) & np.isfinite(z) & (t[None] > np.maximum(larg, 0.8)[:, None]); e = np.where(np.isfinite(E), E, 0.35); e = gaussian_filter(e, 0.7); grain = gaussian_filter(rng.normal(size=e.shape), 1.1); grain /= grain.std(); note = e + 0.16 * grain - 0.12 * np.clip(raide - 0.8, 0, 1)
        for i in range(0, len(s), int(FENETRE / PAS)):
            I = slice(i, i + int(FENETRE / PAS)); m = i + int(FENETRE / PAS) // 2
            if m >= len(s) or not zone[m]:
                continue
            for a, b_ in ((larg[m], larg[m] + PRES), (larg[m] + PRES, LOIN)):
                K = bon[I] & (t[None] >= max(a, 0.8)) & (t[None] < b_); vise = (min(dens[m], 0.85) - RESTE) * K.sum(); avant = (pris[I] & K).sum(); manque = vise - avant
                if K.sum() < 8 or manque < 0.06 * K.sum():
                    continue
                bilan["talus_completes_m"] += FENETRE * (a < 3); bilan["couvert_avant"].append(avant / K.sum()); bilan["couvert_vise"].append(vise / K.sum()); ii, kk = np.nonzero(K & libre[I] & ~pris[I] & (e[I] > 0.22)); ii = ii + i
                for q in np.argsort(-note[ii, kk]):
                    if manque <= 0:
                        break
                    u, w = ii[q], kk[q]
                    if pris[u, w]:
                        continue
                    esp = {k: v * (1.0 if k in GARRIGUE else 0.35) for k, v in L[i0[u]][5].items()}; esp["garrigue"] = esp.get("garrigue", 0.0) + 0.45; noms = list(esp); p = np.array([esp[k] for k in noms]); g = noms[rng.choice(len(noms), p=p / p.sum())]; petit = g == "garrigue"
                    H = float(np.clip(rng.uniform(0.45, 0.8) * min(hl[u], 1.5), 0.35, 0.95 if petit else 1.3)); r = float(min(np.clip((0.62 if petit else 0.5) * H + rng.uniform(0.0, 0.14), 0.28, 0.72), max(t[w] - 0.35, 0.28))); P = X[u, w] + rng.uniform(-0.2, 0.2, 2); neuf.append((*P, H, r, f"buisson_{g}" + ("_bas" if g == "caduc" else ""))); v = np.asarray(arbre.query_ball_point(P, 0.9 * r + 0.08), int); v = np.append(v, u * len(t) + w); nouveaux = v[~pris.reshape(-1)[v]]; pris.reshape(-1)[v] = True; manque -= len(nouveaux)
    n = len(neuf); bilan["plantes_ajoutees"] = n; bilan["talus_completes_m"] = int(bilan["talus_completes_m"])
    for k in ("couvert_avant", "couvert_vise"):
        bilan[k] = round(float(np.mean(bilan[k])), 2) if bilan[k] else None
    if n:
        xy = np.array([a[:2] for a in neuf]); W = {"xy": xy, "c": xy.copy(), "H": np.array([a[2] for a in neuf]), "base": np.zeros(n), "R": np.array([a[3] for a in neuf]), "diam": np.full(n, np.nan), "etage": np.full(n, 3), "ess": np.array([a[4] for a in neuf], dtype=object), "photo": np.zeros(n, bool), "forme": np.full(n, "", dtype=object)}
        V = {k: np.concatenate([V[k], W[k]]) for k in V}
    return V, bilan
