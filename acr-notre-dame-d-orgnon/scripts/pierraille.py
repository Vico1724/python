"""Pierres éparses des accotements et du pied des talus (29/12/2026).

Demande du directeur : « ce que le pilote voit doit ressembler à la vraie route, mètre par mètre ». Au pied des parois et des talus, les photos 360°
montrent des pierres claires de 5 à 30 cm, tombées de la roche ; notre sol y était lisse. La carte des cailloux (scripts/15b_sols_du_jeu.py, d'après les
relevés et les photos) dit où ; les pierres sont celles du projet (scripts/pierres_calcaires.py), sans choc. Place et taille de chaque pierre tirées au
sort, graine fixe. Appelé par 16_paquet_unreal.py (herbes_du_bord).
Pied des parois : sur les photos, la bande de 0,3 à 2 m entre l'enrobé et la roche n'est jamais lisse. Cailloux au ras de l'enrobé, petites touffes
sèches ou vertes, débris jusque sur les premières marches de la roche : pied_des_parois() les pose.
"""
from __future__ import annotations

import numpy as np

PAR_M2 = 6.0                       # pierres par m² là où le sol n'est que cailloux
LARGE_M = (0.22, 6.5)              # du bord de l'enrobé
TAILLE_M = (0.09, 0.50, 0.05, 0.32)  # médiane, dispersion (logarithme), plus petite, plus grosse


def sous_bois_sans_pierre(xy):
    """Vrai là où l'œil a noté un tapis de feuilles ou d'aiguilles, sans roche ni gravier : les photos n'y montrent que quelques pierres (30/12/2026, PK 602 d : trop de cailloux clairs)."""
    import bords_lus
    import plantes_du_bord as pb
    pk, t, _, _ = pb.au_bord(xy, pb.bords()); L = bords_lus.Bords(); i = L.rang(pk); out = np.zeros(len(xy), bool)
    for c, k in (("g", t < 0), ("d", t >= 0)):
        T = L.t[c]; s, s2 = np.asarray(T["sol"])[i], np.asarray(T["sol2"])[i]; out |= k & np.isin(s, ("feuilles_mortes", "aiguilles")) & (s2 != "gravier_clair") & (np.asarray(T["roche"], float)[i] < 0.15)
    return out


def semer(cailloux, A, bords, libre, graine=2912):
    """cailloux(xy) : part de cailloux du sol, 0 à 1 ; A : axe, bords : (gauche, droite), un point par mètre (x, y en premier) ; libre(xy) : distance à ce qui doit
    rester net (chaussée, aires, cunette). Rend xy (n, 2), taille (n) et numéro du modèle de pierre (0 à 2)."""
    rng = np.random.default_rng(graine); X = []; n = int(PAR_M2 * (LARGE_M[1] - LARGE_M[0]))
    for b in bords:
        nrm = b[:, :2] - A[:, :2]; nrm = nrm / np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-9); tan = np.gradient(b[:, :2], axis=0); k = np.repeat(np.arange(len(b)), n)
        X.append(b[k, :2] + nrm[k] * rng.uniform(*LARGE_M, (len(k), 1)) + tan[k] * rng.uniform(-0.5, 0.5, (len(k), 1)))
    X = np.vstack(X); X = X[rng.random(len(X)) < np.clip(cailloux(X), 0.0, 1.0) ** 1.3]; d = libre(X); X, d = X[d > 0.06], d[d > 0.06]; m, s, a, b = TAILLE_M
    t = np.clip(m * np.exp(s * rng.normal(size=len(X))), a, b); t = np.minimum(t, 0.06 + 0.12 * d); import prairies; ok = ~prairies.dans(X, ("rase", "haute")) & ~(prairies.dans(X, ("seche",)) & (rng.random(len(X)) < 0.75)); ok &= ~sous_bois_sans_pierre(X) | (rng.random(len(X)) < 0.45); X, t = X[ok], t[ok]          # 29/12/2026 : des pierres blanches parsemaient les prés (5902, 6000, 6142), absentes des photos
    Y, u = bandes(); X, t = np.vstack([X, Y]), np.concatenate([t, u]); return X, t, rng.integers(0, 3, len(X))          # au ras de l'enrobé, de petites pierres seulement


def bandes(graine=2915):
    """Bandes de cailloux clairs vues sur les photos le long de l'enrobé (releve_permanent.json, bandes_de_cailloux) : serrés au bord, plus rares en s'éloignant."""
    import json
    from pathlib import Path

    import plantes_du_bord as pb
    f = Path(__file__).resolve().parents[1] / "data" / "reference" / "releve_permanent.json"; L = json.loads(f.read_text(encoding="utf-8")).get("bandes_de_cailloux", []) if f.exists() else []; rng = np.random.default_rng(graine); X, t = [np.zeros((0, 2))], [np.zeros(0)]; pk, B = pb.bords()
    for e in L:
        c = {"g": "gauche", "d": "droite"}[e["cote"]]; n = int(e["par_m2"] * (e["pk_fin_m"] - e["pk_debut_m"]) * (e["a_m"] - e["de_m"])); s = rng.uniform(e["pk_debut_m"], e["pk_fin_m"], n); u = e["de_m"] + (e["a_m"] - e["de_m"]) * rng.beta(1.1, 1.9, n); P = np.column_stack([np.interp(s, pk, B[c][:, k]) for k in (0, 1)]); A = np.column_stack([np.interp(s, pk, B["axe"][:, k]) for k in (0, 1)]); w = P - A
        m, d, a, b = e["taille_m"]; X.append(P + w / np.linalg.norm(w, axis=1, keepdims=True) * u[:, None]); t.append(np.minimum(np.clip(m * np.exp(d * rng.normal(size=n)), a, b), 0.08 + 0.22 * u))
    return np.vstack(X), np.concatenate(t)


PIED_LARGE_M = 2.5                  # au-delà, le pied de la paroi est un accotement ordinaire
PIED_PIERRES_M2, PIED_TOUFFES_M2, ROCHE_PIERRES_M2 = (4.0, 13.0), 4.2, 5.0      # pierres par m² : sol tout couvert de végétation, sol nu
PIED_TOUFFES = (("DryGrass05/SM_Drygrass05", 0.42, 0.34, 0.62), ("DryGrass06/SM_Drygrass06", 0.20, 0.26, 0.45), ("GreenGrassLong02/SM_GreengrassLong02", 0.24, 0.38, 0.70), ("GreenGrass03/SM_Greengrass03", 0.14, 0.45, 0.80))      # modèle, part, échelles


def pied_des_parois(graine=2914):
    """(pierres au sol : xy, taille ; pierres sur la roche : xyz, normale, taille ; touffes au sol : xy, modèle, échelle)."""
    import bords_lus
    import paquet_roche
    import plantes_du_bord as pb
    import roche_lidar
    import sol_des_photos
    rng = np.random.default_rng(graine); R, pk0 = roche_lidar.charger(); pkb, B = pb.bords(); XS, TS, XR, NR, TR, XT, MT, ET = ([] for _ in range(8)); D = np.load(sol_des_photos.FICHIER) if sol_des_photos.FICHIER.exists() else None
    for c, k in (("g", "gauche"), ("d", "droite")):
        P, M = R[c][0], R[c][1]; n = len(P); pk = pk0 + 0.25 * np.arange(n); E = np.column_stack([np.interp(pk, pkb, B[k][:, j]) for j in range(2)]); i = np.flatnonzero(M.any(1)); k0 = np.argmax(M[i], 1); F = P[i, k0, :2]; w = np.linalg.norm(F - E[i], axis=1); ok = (w > 0.15) & (w < PIED_LARGE_M); i, F, w = i[ok], F[ok], w[ok]
        # ce que les photos voient dans la bande : part de sol couvert (vert, sec, brun)
        couv, nu = np.full(len(i), 0.6), np.full(len(i), 0.5)
        if D is not None:
            v = [D[f"{c}_{q}"][np.minimum(i, len(D[f"{c}_{q}"]) - 1), :10].astype(np.float32) for q in ("vert", "sec", "brun")]; vu = (v[0] < 255) & (np.arange(10)[None] < np.maximum(np.ceil(w / 0.25), 1)[:, None]); s = (np.where(vu, v[0] + v[1] + 0.6 * v[2], 0).sum(1) / np.maximum(vu.sum(1), 1)) / 60.0
            couv = np.where(vu.any(1), np.clip(s, 0.30, 1.0), couv); nu = np.where(vu.any(1), np.clip(1.0 - (np.where(vu, v[0] + v[1] + v[2], 0).sum(1) / np.maximum(vu.sum(1), 1)) / 100.0, 0.0, 1.0), nu)
        couv = couv * (0.30 + 0.90 * bords_lus.herbe_lue(pk[i], np.full(len(i), c == "g")))                                          # peu de touffes là où l'œil ne voit pas d'herbe au pied de la paroi
        aire = 0.25 * w
        q = np.repeat(np.arange(len(i)), rng.poisson((PIED_PIERRES_M2[0] + (PIED_PIERRES_M2[1] - PIED_PIERRES_M2[0]) * nu) * aire)); u = rng.beta(0.8, 1.2, len(q)); d = 0.05 + u * np.maximum(w[q] - 0.02, 0.05); t = np.minimum(np.clip(0.075 * np.exp(0.50 * rng.normal(size=len(q))), 0.035, 0.24), 0.05 + 0.20 * d)          # au ras de l'enrobé, de petits cailloux
        XS.append(E[i[q]] + (F[q] - E[i[q]]) * (d / w[q])[:, None] + rng.uniform(-0.12, 0.12, (len(q), 2)) * np.minimum(d, 0.5)[:, None]); TS.append(t)
        q = np.repeat(np.arange(len(i)), rng.poisson(PIED_TOUFFES_M2 * aire * couv)); m = rng.choice(len(PIED_TOUFFES), len(q), p=[v[1] for v in PIED_TOUFFES]); e = rng.uniform(np.array([v[2] for v in PIED_TOUFFES])[m], np.array([v[3] for v in PIED_TOUFFES])[m]); d = np.maximum(rng.uniform(0.0, 1.0, len(q)) * (w[q] + 0.10), np.minimum(0.30, w[q]))
        XT.append(E[i[q]] + (F[q] - E[i[q]]) * (d / w[q])[:, None]); MT.append(np.array([v[0] for v in PIED_TOUFFES], dtype=object)[m]); ET.append(e)
        # débris sur les premières marches de la roche (deux mètres), là où les photos n'y voient pas la pierre nue
        nr = paquet_roche.normales(P, M); pente = np.degrees(np.arccos(np.clip(nr[..., 2], 0, 1))); l, te = sol_des_photos.litiere_de_paroi(c, pente); rang = np.arange(P.shape[1])[None] - np.argmax(M, 1)[:, None]; bas = M & (rang >= 0) & (rang < 8)
        a, b = np.nonzero(bas & (rng.random(M.shape) < ROCHE_PIERRES_M2 * 0.0625 * np.clip(0.25 + l + te, 0, 1) * np.clip((44.0 - pente) / 16.0, 0, 1))); XR.append(P[a, b] + nr[a, b] * paquet_roche.AVANT); NR.append(nr[a, b]); TR.append(np.clip(0.085 * np.exp(0.50 * rng.normal(size=len(a))), 0.04, 0.28))
    return (np.vstack(XS), np.concatenate(TS)), (np.vstack(XR), np.vstack(NR), np.concatenate(TR)), (np.vstack(XT), np.concatenate(MT), np.concatenate(ET))
