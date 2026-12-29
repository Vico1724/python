"""Tapis de feuilles mortes et d'aiguilles en relief, sur les talus et dans les sous-bois du bord (29/12/2026).

    python scripts/tapis.py            (contrôle : modèles, nombre de plaques et répartition)

Au tour 1 de comparaison, l'écart le plus fréquent (57 vues) était le même : « terre nue, lisse et rosée » là où les photos montrent un tapis de feuilles brunes.
La carte des sols avait la bonne teinte, mais aucun relief. Ici, des plaques irrégulières d'environ 1,5 m, bombées de 2 à 4 cm, dont le bord s'enfonce sous le sol
(pas de contour net), avec des feuilles détachées autour ; dans les pinèdes, des aiguilles et des brindilles. Même image que le liseré (litiere.py), donc même
couleur mesurée sur les photos : le tapis continue le liseré. Elles sont posées là où les photos 360° lisent de la litière (sol_des_photos.npz), à 25 cm près,
couchées sur la pente. Aucune collision.
Revu le 29/12 au soir (PK 5599) : isolées, les plaques faisaient des îlots sombres sur un sol clair. Elles se touchent maintenant là où la litière est continue, elles sont
moins épaisses, et deux fois plus de feuilles détachées fondent leur bord dans le sol."""
from __future__ import annotations

import csv
import math
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import litiere  # noqa: E402

MODELES = {f"Tapis{n}{v}": (g, 40 * k + j) for k, (g, n, vs) in enumerate((("feuilles", "Feuilles", "ABCDEF"), ("aiguilles", "Aiguilles", "ABCD"))) for j, v in enumerate(vs)}
RAYON, PAS_M = 0.72, 1.05                               # m : demi-largeur d'une plaque (l'image fait 1,50 m) ; écart moyen entre deux plaques
PRES_M, LOIN_M = 0.80, 7.5                              # m du bord de l'enrobé : le liseré s'arrête à 0,1 m, sa bande de terre à 0,8 m
ECHELLES, PENTE_MAX = (0.90, 1.55), 50.0
DISPARITION_CM = [4500, 7000]


@lru_cache(maxsize=None)
def forme(nom):
    """(positions glTF, normales, UV, triangles) : x et z dans le plan du sol, y vers le haut ; 0 = le sol."""
    import shapely
    from scipy.spatial import Delaunay
    genre, graine = MODELES[nom]; rng = np.random.default_rng(6200 + graine); i, j = litiere.QUART[genre]; V, T, U, d = [], [], [], 0
    th = np.linspace(0, 2 * math.pi, 49)[:-1]; b = sum(rng.uniform(0.4, 1.0) / k ** 0.8 * np.cos(k * th + rng.uniform(0, 6.3)) for k in (2, 3, 4, 5, 7, 9, 13)); b = (b - b.min()) / np.ptp(b); r = RAYON * (0.62 + 0.38 * b); C = np.column_stack([r * np.cos(th), 0.86 * r * np.sin(th)])
    ondes = [(rng.uniform(0.3, 1.0), rng.uniform(0, 6.3), *(rng.normal(size=2) * f)) for f in (4.0, 4.0, 7.0, 7.0, 11.0, 11.0, 18.0, 18.0, 28.0, 28.0)]; bosse = lambda P: sum(a / (1 + 0.06 * math.hypot(u, v)) * np.cos(u * P[:, 0] + v * P[:, 1] + f) for a, f, u, v in ondes) / 2.6                                  # noqa: E731
    poly = shapely.Polygon(C).buffer(0); g = np.stack(np.meshgrid(np.arange(-RAYON, RAYON, 0.085), np.arange(-RAYON, RAYON, 0.085)), -1).reshape(-1, 2); g += rng.uniform(-0.024, 0.024, g.shape); g = g[shapely.contains_xy(poly.buffer(-0.03), g[:, 0], g[:, 1])]; P = np.vstack([C, g]); t = Delaunay(P).simplices; m = P[t].mean(1); t = t[shapely.contains_xy(poly, m[:, 0], m[:, 1])]
    haut = lambda Q: -0.040 + 0.056 * (lambda q: q * q * (3 - 2 * q))(np.clip(np.where(shapely.contains_xy(poly, Q[:, 0], Q[:, 1]), shapely.distance(shapely.boundary(poly), shapely.points(Q)), 0.0) / 0.30, 0, 1)) + 0.011 * bosse(Q)                                  # noqa: E731
    uv = lambda Q: np.column_stack([(i + np.clip(0.5 + Q[:, 0] / litiere.COTE_M, 0.01, 0.99)) / 2, (j + np.clip(0.5 + Q[:, 1] / litiere.COTE_M, 0.01, 0.99)) / 2])                                  # noqa: E731
    V.append(np.column_stack([P, haut(P)])); T.append(t); U.append(uv(P)); d += len(P)
    fi, fj = litiere.QUART["feuilles"]
    for _ in range(190 if genre == "feuilles" else 40):                          # feuilles détachées, six coins, couleur prise au hasard dans l'image
        a, q = rng.uniform(0, 2 * math.pi), RAYON * 1.55 * rng.random() ** 0.60; c = np.array([[q * math.cos(a), 0.9 * q * math.sin(a)]]); L, l = rng.uniform(0.018, 0.034), rng.uniform(0.010, 0.018); ro = rng.uniform(0, 2 * math.pi); R = np.array([[math.cos(ro), math.sin(ro)], [-math.sin(ro), math.cos(ro)]])
        f = np.array([[-L, 0], [-0.35 * L, -l], [0.45 * L, -0.8 * l], [L, 0], [0.45 * L, 0.8 * l], [-0.35 * L, l]]); pente = rng.uniform(-0.42, 0.42, 2); z = max(float(haut(c)[0]), 0.0) + rng.uniform(0.004, 0.014) + f @ pente; z -= min(z.min() - 0.001, 0.0) if z.min() < 0.001 else 0.0; o = rng.uniform(0.06, 0.94, 2)
        V.append(np.column_stack([f @ R + c, z])); T.append(d + np.array([[0, 1, 5], [1, 2, 5], [2, 4, 5], [2, 3, 4]])); U.append(np.column_stack([(fi + o[0] + 0.22 * f[:, 0]) / 2, (fj + o[1] + 0.22 * f[:, 1]) / 2])); d += 6
    for _ in range(4 if genre == "feuilles" else 15):                            # brindilles : un petit toit de deux pans
        a, q = rng.uniform(0, 2 * math.pi), RAYON * 1.2 * rng.random() ** 0.6; c = np.array([q * math.cos(a), 0.9 * q * math.sin(a)]); L, l = rng.uniform(0.03, 0.12), rng.uniform(0.002, 0.004); ro = rng.uniform(0, 2 * math.pi); x, y = np.array([math.cos(ro), math.sin(ro)]), np.array([-math.sin(ro), math.cos(ro)]); f = np.array([c - L * x - l * y, c + L * x - l * y, c + L * x, c - L * x, c + L * x + l * y, c - L * x + l * y])
        z = np.maximum(haut(f), 0.0) + np.array([0.003, 0.003, 0.003 + 2.2 * l, 0.003 + 2.2 * l, 0.003, 0.003]) + rng.uniform(0, 0.008); o = rng.uniform(0.1, 0.9, 2); V.append(np.column_stack([f, z])); T.append(d + np.array([[0, 1, 2], [0, 2, 3], [3, 2, 4], [3, 4, 5]])); U.append(np.tile([(i + o[0]) / 2, (j + o[1]) / 2], (6, 1)) + rng.uniform(-0.002, 0.002, (6, 2))); d += 6
    V, U, T = np.vstack(V), np.vstack(U), np.vstack(T); G = V[:, [0, 2, 1]]; n = np.cross(G[T[:, 1]] - G[T[:, 0]], G[T[:, 2]] - G[T[:, 0]]); r = n[:, 1] < 0; T[r] = T[r][:, [0, 2, 1]]; n[r] *= -1
    N = np.zeros_like(G); [np.add.at(N, T[:, k], n) for k in range(3)]; N += np.array([0, 1e-7, 0]); N /= np.linalg.norm(N, axis=1, keepdims=True); return G.astype(np.float32), N.astype(np.float32), U.astype(np.float32), T.astype(np.int32)


def _roche():
    """Points en plan des parois (maille de 25 cm), pour n'y poser aucune plaque."""
    import roche_lidar
    from scipy.spatial import cKDTree
    R, _ = roche_lidar.charger(); X = [R[c][0][np.asarray(R[c][1], bool)][:, :2] for c in "gd"]; return cKDTree(np.vstack(X))


def places(graine=2916):
    """(xy, genre, PK) des plaques : une grille de 1,25 m tirée au sort, gardée selon la part de litière lue sur les photos."""
    import bords_lus
    import carte_du_sol
    import constructions
    import plantes_du_bord as pb
    import prairies
    import regles_arbres
    import shapely
    import sol_des_photos
    rng = np.random.default_rng(graine); B = pb.bords(); pk, L = B; X = []
    for c, sg in (("gauche", -1.0), ("droite", 1.0)):
        s, b = (x.ravel() for x in np.meshgrid(np.arange(pk[0] + 1, pk[-1] - 1, PAS_M), np.arange(PRES_M, LOIN_M, PAS_M), indexing="ij")); s = s + rng.uniform(-0.5, 0.5, len(s)); b = np.maximum(b + rng.uniform(-0.45, 0.45, len(b)), PRES_M)
        X.append((np.column_stack([np.interp(s, pk, L[c][:, k]) for k in (0, 1)]) + b[:, None] * pb.vers_l_exterieur(s, np.full(len(s), sg)), b))
    xy, voulu = np.vstack([x for x, _ in X]), np.concatenate([b for _, b in X]); q, t, b, _ = pb.au_bord(xy, B); ok = b > np.maximum(PRES_M - 0.05, voulu - 0.35); xy, q, t, b = xy[ok], q[ok], t[ok], b[ok]                  # épingles : jamais sur l'autre bras de la route
    conf, herbe, lit = sol_des_photos.au_point(q, t < 0, b); ve = np.clip(sol_des_photos.verdure_au_point(q, t < 0, b), 0, 1); lus = bords_lus.Bords(); i = lus.rang(q); pins, litiere_lue = np.zeros(len(q)), np.zeros(len(q))
    for c, m in (("g", t < 0), ("d", t >= 0)):
        so, co, pi = (np.asarray(lus.t[c][k])[i[m]] for k in ("sol", "couvert", "pins")); litiere_lue[m] = np.where(np.isin(so, ["feuilles_mortes", "aiguilles"]), 0.85, 0.50 * co.astype(float)); pins[m] = np.where(so == "aiguilles", np.maximum(pi.astype(float), 0.8), pi.astype(float))
    v_, w_ = carte_du_sol.lue(q, t, b, True); trop_clair = np.where(w_ > 0.3, np.exp(v_) @ np.array([0.2126, 0.7152, 0.0722]), 0.0)          # 29/12/2026 : pas de feuilles brunes sur un sol que les photos montrent clair
    part = conf * lit + (1 - conf) * litiere_lue; p = np.clip((part - 0.12) / 0.33, 0, 1) * (1 - 0.6 * np.clip(herbe * conf, 0, 1)) * (1 - 0.35 * ve) * np.clip((LOIN_M + 0.6 - b) / 2.5, 0, 1) * (1 - np.clip((trop_clair - 0.86) / 0.14, 0, 1)); g = rng.random(len(q)) < p; xy, q, pins = xy[g], q[g], pins[g]
    interdit = shapely.union_all([z for z, _ in regles_arbres.emprises_degagees(litiere.ROOT)] + [z.buffer(0.7) for z in constructions.contours_cunettes()]); shapely.prepare(interdit); g = ~shapely.contains_xy(interdit, xy[:, 0], xy[:, 1]) & (_roche().query(xy)[0] > 0.60) & ~prairies.dans(xy, ("rase", "haute")) & ~(prairies.dans(xy, ("seche",)) & (rng.random(len(xy)) < 0.7)); xy, q, pins = xy[g], q[g], pins[g]
    return xy, np.where(rng.random(len(q)) < pins, "aiguilles", "feuilles"), q


def poser(P, m16, ref):
    """Déclare les plaques et écrit une table d'instances par modèle (matière MI_GC_Litiere, déclarée par litiere.py). Renvoie {groupe : nombre}."""
    essais = ["complet"]; xy, genre, pk = places(); rng = np.random.default_rng(2917); sol = m16.Sol(); vu = lambda v: np.array([v[0], -v[1], v[2]])                                  # noqa: E731
    g = m16.m08.to_gltf(np.column_stack([xy, np.zeros(len(xy))]), ref).astype(float); d = 0.55; z = sol(g[:, 0], g[:, 2]); E, W, S, N = (sol(g[:, 0] + a, g[:, 2] + b) for a, b in ((d, 0), (-d, 0), (0, d), (0, -d))); n = np.column_stack([-(E - W) / (2 * d), (S - N) / (2 * d), np.ones(len(g))]); creux = 0.25 * (E + W + S + N) - z
    n /= np.linalg.norm(n, axis=1, keepdims=True); ok = np.isfinite(z) & np.isfinite(n).all(1) & (n[:, 2] > math.cos(math.radians(PENTE_MAX))) & (np.abs(creux) < 0.16); G, bilan = {}, {}
    for nom, (ge, _) in MODELES.items():
        V, Nn, U, F = forme(nom); e = P.maillage(f"SM_{m16.NOM}{nom}", "litiere", f"{m16.UE}/Props/Roadside", V, Nn, U, F, "MI_GC_Litiere", essais, extra={"modele_d_instances": True}); e["acteur"] = None; ue = m16.Axes.ue(V); lo, hi = ue.min(0), ue.max(0); G[nom] = (e["chemin_ue"], np.array([(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]]), [])
    noms = {k: [m for m, (x, _) in MODELES.items() if x == k] for k in ("feuilles", "aiguilles")}
    for k in np.flatnonzero(ok):
        nom = noms[genre[k]][int(rng.integers(len(noms[genre[k]])))]; a, ech = rng.uniform(-math.pi, math.pi), float(rng.uniform(*ECHELLES)); x = np.array([math.cos(a), math.sin(a), 0.0]); x -= (x @ n[k]) * n[k]; x /= np.linalg.norm(x); y = -np.cross(n[k], x); X, Y, Z = vu(x), vu(y), vu(n[k]); rot = m16._rotateur_ue(X, Y, Z)
        if max(float(np.abs(a_ - b_).max()) for a_, b_ in zip(m16._axes_ue(*rot), (X, Y, Z))) > 1e-6:
            raise SystemExit(f"tapis : rotateur faux au PK {pk[k]:.0f}")
        _, piv, lot = G[nom]; q = 100.0 * np.array([g[k, 0], g[k, 2], z[k] + 0.30 * max(creux[k], 0.0) - 0.5 * max(-creux[k] - 0.04, 0.0)]) + ech * (piv[0] * X + piv[1] * Y + piv[2] * Z); lot.append([len(lot), *(f"{v:.1f}" for v in q), f"{rot[1]:.2f}", "1.00", f"{pk[k]:.0f}", f"{ech:.3f}", f"{rot[0]:.2f}", f"{rot[2]:.2f}"])
    for nom, (chemin, _, lot) in sorted(G.items()):
        f = Path("instances") / "litiere" / f"SM_{m16.NOM}{nom}.csv"; (P.sortie / f).parent.mkdir(parents=True, exist_ok=True)
        with open(P.sortie / f, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh, lineterminator="\n"); w.writerow(["id", "x_cm", "y_cm", "z_cm", "lacet_deg", "hauteur_voulue_m", "pk_m", "echelle", "tangage_deg", "roulis_deg"]); w.writerows(lot)
        e = P.ajoute({"type": "InstanceGroup", "nom": f"GC_Litiere_{nom}", "maillage_jeu": chemin, "present_au_catalogue": False, "fichier": f.as_posix(), "nombre": len(lot), "composant": "HierarchicalInstancedStaticMeshComponent", "collision": "NoCollision", "hauteur_native_cm": None,
                      "echelle": "colonne « echelle » de la table, maillage posé tel quel", "distances_de_disparition_cm": DISPARITION_CM, "ombre_dynamique": False, "retirees_sur_chaussee": 0, "essais": essais}); bilan[e["nom"]] = len(lot)
    print(f"  tapis de feuilles et d'aiguilles : {sum(bilan.values())} plaques, {len(bilan)} modèles"); return bilan


if __name__ == "__main__":
    print({m: (len(forme(m)[0]), len(forme(m)[3])) for m in MODELES}); X_, G_, Q_ = places(); print(len(X_), "places ;", {k: int((G_ == k).sum()) for k in ("feuilles", "aiguilles")}); print("par tranche de 500 m :", np.histogram(Q_, np.arange(-125, 6300, 500))[0].tolist())
