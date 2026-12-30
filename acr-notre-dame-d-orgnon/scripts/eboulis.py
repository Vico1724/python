"""Pierraille des talus et des éboulis, en plaques de pierres à nous (29/12/2026).

    python scripts/eboulis.py          (contrôle : modèles, nombre de plaques et répartition)

Demande du directeur : « ce que le pilote voit doit ressembler à la vraie route, mètre par mètre ». Sur les photos 360°, des talus entiers sont couverts de pierres
cassées de 3 à 25 cm (PK 2902 et 5600 à gauche, 2100, 4738…) ; notre sol y était lisse. Les photos disent où et combien (pierres_photos.py, à 25 cm près). Une plaque d'environ 1,4 m porte 38 à 130 pierres posées à plat, un tiers enfoncées ; trois grosseurs, quatre dessins chacune. Les plaques se couchent sur la
pente, comme les tapis de feuilles (tapis.py), dont le contrôle d'orientation est repris. Même matière que nos parois (MI_GC_Roche). Aucune collision."""
from __future__ import annotations

import csv
import math
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

# grosseur : nombre de pierres, longueur médiane, dispersion (logarithme), plus petite, plus grosse (m), ombre portée
GROSSEURS = {"Fine": (130, 0.045, 0.40, 0.022, 0.090, False), "Moyenne": (92, 0.090, 0.45, 0.040, 0.190, False), "Grosse": (38, 0.155, 0.45, 0.070, 0.340, True)}
MODELES = {f"Pierraille{g}{v}": (g, 10 * k + j) for k, g in enumerate(GROSSEURS) for j, v in enumerate("ABCD")}
RAYON, PAS_M, PENTE_MAX = 0.70, 0.90, 52.0
DE_M, A_M, UV_M = 0.45, 7.5, 2.5                        # du bord de l'enrobé
DISPARITION_CM = {"Fine": [3500, 5500], "Moyenne": [6000, 9000], "Grosse": [9000, 13000]}
FOND, ECHELLE = 0.025, 2.5
# ce que l'œil a lu derrière l'accotement -> (poids de la lecture, chances des trois grosseurs)
SELON = {"talus_roche": (1.15, (0.30, 0.45, 0.25)), "paroi": (1.15, (0.30, 0.45, 0.25)), "talus_terre": (1.0, (0.48, 0.40, 0.12)), "descente": (0.85, (0.50, 0.38, 0.12)), "plat": (0.8, (0.52, 0.40, 0.08))}
MARNE = (4040.0, 4960.0, 0.8, (0.78, 0.20, 0.02))       # coupes de marne claire : petits débris surtout


@lru_cache(maxsize=None)
def forme(nom):
    """(positions glTF, normales, UV, triangles, part du sol couverte) : x et z dans le plan du sol, y vers le haut ; 0 = le sol."""
    from scipy.spatial import ConvexHull
    g, graine = MODELES[nom]; n, med, disp, a, b, _ = GROSSEURS[g]; rng = np.random.default_rng(6400 + graine); V, N, U, pris, aire = [], [], [], [], 0.0
    for L in np.sort(np.clip(med * np.exp(disp * rng.normal(size=n)), a, b))[::-1]:
        for _ in range(60):                              # serrées au milieu, plus rares au bord ; elles se touchent sans se traverser
            r, t = RAYON * rng.random() ** 0.62, rng.uniform(0, 2 * math.pi); c = np.array([r * math.cos(t), r * math.sin(t)])
            if all((c[0] - p[0]) ** 2 + (c[1] - p[1]) ** 2 > (0.40 * (L + p[2])) ** 2 for p in pris):
                break
        else:
            continue
        pris.append((*c, L)); k = int(rng.integers(8, 11)); i = np.arange(k) + 0.5; phi, th = np.arccos(1 - 2 * i / k), math.pi * (1 + 5 ** 0.5) * i; d = np.column_stack([np.cos(th) * np.sin(phi), np.sin(th) * np.sin(phi), np.cos(phi)]) + rng.normal(0, 0.18, (k, 3))
        d /= np.linalg.norm(d, axis=1, keepdims=True); d = d / np.abs(d).max(1, keepdims=True) ** rng.uniform(0.45, 0.75) * rng.uniform(0.8, 1.0, (k, 1)); dim = L * np.array([1.0, rng.uniform(0.50, 0.88), rng.uniform(0.18, 0.46)]); p = d * dim / 2
        ro = rng.uniform(0, 2 * math.pi); R = np.array([[math.cos(ro), -math.sin(ro)], [math.sin(ro), math.cos(ro)]]); p[:, :2] = p[:, :2] @ R.T; p[:, 2] += p[:, :2] @ rng.uniform(-0.24, 0.24, 2); p[:, :2] += c; p[:, 2] += dim[2] * rng.uniform(0.10, 0.24)
        T = ConvexHull(p); f = p[T.simplices]; fn = np.cross(f[:, 1] - f[:, 0], f[:, 2] - f[:, 0]); e = (fn * (f.mean(1) - p.mean(0))).sum(1) < 0; f[e] = f[e][:, [0, 2, 1]]; fn[e] *= -1; fn /= np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-12)
        ok = (fn[:, 2] > -0.25) & (f[..., 2].max(1) > 0); f, fn = f[ok], fn[ok]; aire += math.pi / 4 * dim[0] * dim[1]; x = np.abs(fn).argmax(1); o = np.array([[1, 2], [0, 2], [0, 1]])[x]          # sans dessous : il est dans le sol
        uv = np.take_along_axis(f, np.repeat(o[:, None], 3, 1), 2) / UV_M + rng.uniform(0, 1, (1, 1, 2)); V.append(f.reshape(-1, 3)); N.append(np.repeat(fn, 3, 0)); U.append(uv.reshape(-1, 2))
    V, N, U = np.vstack(V)[:, [0, 2, 1]], np.vstack(N)[:, [0, 2, 1]], np.vstack(U); T = np.arange(len(V)).reshape(-1, 3)[:, [0, 2, 1]]          # le passage à « y vers le haut » retourne les triangles
    return V.astype(np.float32), N.astype(np.float32), U.astype(np.float32), T.astype(np.int32), aire / (math.pi * RAYON ** 2)


def couverture(pk, gauche, bord):
    """Part du sol couverte de pierres (0 à 0,35) : lecture de pierres_photos.py, étalonnée à l'œil sur huit endroits (fond de 2,5 % là où il n'y en a pas ; un cinquième du sol au PK 2902 g)."""
    import pierres_photos
    return np.clip(ECHELLE * (pierres_photos.part(pk, gauche, bord) - FOND), 0, 0.35)


def places(graine=2921):
    """(xy, grosseur, PK) des plaques."""
    import bords_lus
    import constructions
    import plantes_du_bord as pb
    import prairies
    import regles_arbres
    import shapely
    import tapis
    rng = np.random.default_rng(graine); B = pb.bords(); pk, L = B; X = []
    for c, sg in (("gauche", -1.0), ("droite", 1.0)):
        s, b = (x.ravel() for x in np.meshgrid(np.arange(pk[0] + 1, pk[-1] - 1, PAS_M), np.arange(DE_M + 0.2, A_M, PAS_M), indexing="ij")); s = s + rng.uniform(-0.45, 0.45, len(s)); b = np.maximum(b + rng.uniform(-0.42, 0.42, len(b)), DE_M)
        X.append((np.column_stack([np.interp(s, pk, L[c][:, k]) for k in (0, 1)]) + b[:, None] * pb.vers_l_exterieur(s, np.full(len(s), sg)), b))
    xy, voulu = np.vstack([x for x, _ in X]), np.concatenate([b for _, b in X]); q, t, b, _ = pb.au_bord(xy, B); ok = b > np.maximum(DE_M - 0.05, voulu - 0.35); xy, q, t, b = xy[ok], q[ok], t[ok], b[ok]                  # épingles : jamais sur l'autre bras de la route
    part = couverture(q, t < 0, b); lus = bords_lus.Bords(); i = lus.rang(q); ap = np.where(t < 0, lus.t["g"]["apres"][i], lus.t["d"]["apres"][i]).astype(str); f = np.array([SELON.get(a, (0.0, (1, 0, 0)))[0] for a in ap]); G = np.array([SELON.get(a, (0.0, (1.0, 0.0, 0.0)))[1] for a in ap])
    # NDO (30/12/2026) : des feuilles sèches en plein soleil passent pour des cailloux clairs (PK 5395, 5585 g…) ; la part lue par la machine ne compte en entier que là où l'œil a noté de la roche ou du gravier
    lu = lambda k: np.where(t < 0, lus.t["g"][k][i], lus.t["d"][k][i])  # noqa: E731
    f = f * np.clip(0.25 + 1.6 * lu("roche").astype(float) + 0.35 * ((lu("sol") == "gravier_clair") | (lu("sol2") == "gravier_clair")), 0.2, 1.0)
    m = (q > MARNE[0]) & (q < MARNE[1]); f[m] *= MARNE[2]; G[m] = MARNE[3]; aire = {g: np.mean([forme(n)[4] for n, (h, _) in MODELES.items() if h == g]) for g in GROSSEURS}
    k = (rng.random(len(q))[:, None] > np.cumsum(G / G.sum(1, keepdims=True), 1)).sum(1).clip(0, 2); couvre = np.array([aire[g] for g in GROSSEURS])[k] * math.pi * RAYON ** 2; p = np.clip(part * f, 0, 0.45) * PAS_M ** 2 / couvre * np.clip((A_M + 0.4 - b) / 2.0, 0, 1); garde = rng.random(len(q)) < p; xy, q, k = xy[garde], q[garde], k[garde]
    interdit = shapely.union_all([z for z, _ in regles_arbres.emprises_degagees(tapis.litiere.ROOT)] + [z.buffer(0.7) for z in constructions.contours_cunettes()]); shapely.prepare(interdit); garde = ~shapely.contains_xy(interdit, xy[:, 0], xy[:, 1]) & (tapis._roche().query(xy)[0] > 0.45) & ~prairies.dans(xy, ("rase", "haute")) & ~(prairies.dans(xy, ("seche",)) & (rng.random(len(xy)) < 0.6))
    return xy[garde], np.array(list(GROSSEURS))[k[garde]], q[garde]


def poser(P, m16, ref):
    """Déclare les plaques et écrit une table d'instances par modèle. Renvoie {groupe : nombre}."""
    essais = ["complet"]; m16.materiau_roche(P); mat = "MI_GC_Roche"; xy, gros, pk = places(); rng = np.random.default_rng(2922); sol = m16.Sol(); vu = lambda v: np.array([v[0], -v[1], v[2]])                                  # noqa: E731
    g = m16.m08.to_gltf(np.column_stack([xy, np.zeros(len(xy))]), ref).astype(float); d = 0.45; z = sol(g[:, 0], g[:, 2]); E, W, S, N = (sol(g[:, 0] + a, g[:, 2] + b) for a, b in ((d, 0), (-d, 0), (0, d), (0, -d))); n = np.column_stack([-(E - W) / (2 * d), (S - N) / (2 * d), np.ones(len(g))]); creux = 0.25 * (E + W + S + N) - z
    n /= np.linalg.norm(n, axis=1, keepdims=True); ok = np.isfinite(z) & np.isfinite(n).all(1) & (n[:, 2] > math.cos(math.radians(PENTE_MAX))) & (np.abs(creux) < 0.20); G, bilan = {}, {}
    for nom in MODELES:
        V, Nn, U, F, _ = forme(nom); e = P.maillage(f"SM_{m16.NOM}{nom}", "litiere", f"{m16.UE}/Props/Stones", V, Nn, U, F, mat, essais, extra={"modele_d_instances": True}); e["acteur"] = None; ue = m16.Axes.ue(V); lo, hi = ue.min(0), ue.max(0); G[nom] = (e["chemin_ue"], np.array([(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]]), [])
    noms = {k: [m for m, (x, _) in MODELES.items() if x == k] for k in GROSSEURS}
    for k in np.flatnonzero(ok):
        nom = noms[gros[k]][int(rng.integers(4))]; a, ech = rng.uniform(-math.pi, math.pi), float(rng.uniform(0.85, 1.20)); x = np.array([math.cos(a), math.sin(a), 0.0]); x -= (x @ n[k]) * n[k]; x /= np.linalg.norm(x); y = -np.cross(n[k], x); X, Y, Z = vu(x), vu(y), vu(n[k]); rot = m16._rotateur_ue(X, Y, Z)
        if max(float(np.abs(a_ - b_).max()) for a_, b_ in zip(m16._axes_ue(*rot), (X, Y, Z))) > 1e-6:
            raise SystemExit(f"eboulis : rotateur faux au PK {pk[k]:.0f}")
        _, piv, lot = G[nom]; q = 100.0 * np.array([g[k, 0], g[k, 2], z[k] + 0.4 * creux[k]]) + ech * (piv[0] * X + piv[1] * Y + piv[2] * Z); lot.append([len(lot), *(f"{v:.1f}" for v in q), f"{rot[1]:.2f}", "1.00", f"{pk[k]:.0f}", f"{ech:.3f}", f"{rot[0]:.2f}", f"{rot[2]:.2f}"])
    for nom, (chemin, _, lot) in sorted(G.items()):
        gr = MODELES[nom][0]; f = Path("instances") / "litiere" / f"SM_{m16.NOM}{nom}.csv"; (P.sortie / f).parent.mkdir(parents=True, exist_ok=True)
        with open(P.sortie / f, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh, lineterminator="\n"); w.writerow(["id", "x_cm", "y_cm", "z_cm", "lacet_deg", "hauteur_voulue_m", "pk_m", "echelle", "tangage_deg", "roulis_deg"]); w.writerows(lot)
        e = P.ajoute({"type": "InstanceGroup", "nom": f"GC_{nom}", "maillage_jeu": chemin, "present_au_catalogue": False, "fichier": f.as_posix(), "nombre": len(lot), "composant": "HierarchicalInstancedStaticMeshComponent", "collision": "NoCollision", "hauteur_native_cm": None,
                      "echelle": "colonne « echelle » de la table, maillage posé tel quel", "distances_de_disparition_cm": DISPARITION_CM[gr], "ombre_dynamique": GROSSEURS[gr][5], "retirees_sur_chaussee": 0, "essais": essais}); bilan[e["nom"]] = len(lot)
    print(f"  pierraille des talus : {sum(bilan.values())} plaques, {len(bilan)} modèles"); return bilan


if __name__ == "__main__":
    print({m: (len(forme(m)[3]), round(float(forme(m)[4]), 2)) for m in MODELES}); X_, G_, Q_ = places(); print(len(X_), "places ;", {k: int((G_ == k).sum()) for k in GROSSEURS}); print("par tranche de 500 m :", np.histogram(Q_, np.arange(-125, 6300, 500))[0].tolist())
    import collections
    h = collections.Counter((Q_ // 20 * 20).astype(int).tolist()); print("les plus pierreux (par 20 m) :", h.most_common(18))
