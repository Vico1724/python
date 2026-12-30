"""Nappes basses de lierre et de jeunes pousses, sur les talus et dans les sous-bois du bord (30/12/2026).

    python scripts/nappes.py            (contrôle : modèles, nombre de plaques, part de sol couverte par tranche de 500 m)

Sur les photos 360°, le sol des talus boisés est vert à 40 % entre les arbres : du lierre rampant, des pousses de chêne et de salsepareille de 10 à 40 cm (PK 252 à
droite, 602 à droite, 1401 des deux côtés, 2106 à droite). Chez nous, on voyait la terre et les feuilles mortes seules. Ici, des plaques d'environ 1,5 m faites de
feuilles en relief : du lierre au ras du sol, ou des tiges basses. Même dessin de feuille que le lierre des troncs (lierre.py), en quatre verts.
Elles sont posées là où les photos lisent du vert au sol (sol_des_photos.npz), hors des prés, de la roche et des aires, moins là où un arbuste est déjà posé. Aucune collision.
"""
from __future__ import annotations

import csv
import math
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lierre  # noqa: E402
import tapis  # noqa: E402

GENRES = {"Lierre": dict(rampantes=170, tiges=5, haut=(0.09, 0.20), taille=0.074, verts=(0.55, 0.35, 0.05, 0.05)),          # verts : lierre sombre, lierre moyen, pousse claire, pousse olive
          "Pousses": dict(rampantes=75, tiges=14, haut=(0.12, 0.38), taille=0.061, verts=(0.12, 0.38, 0.33, 0.17))}
VERTS = ((0.078, 0.092, 0.038), (0.115, 0.126, 0.048), (0.160, 0.164, 0.052), (0.155, 0.136, 0.048))          # couleurs moyennes (linéaires) ; plantes basses lues sur les photos : (0,122 ; 0,121 ; 0,041), feuilles entassées qui s'ombrent entre elles
MODELES = {f"Nappe{g}{v}": (g, 40 * k + j) for k, g in enumerate(GENRES) for j, v in enumerate("ABCD")}
RAYON, PAS_M, DE_M, A_M = 0.72, 0.95, 0.35, 7.5
ECHELLES, PENTE_MAX, DISPARITION_CM = (0.80, 1.30), 56.0, [3800, 6000]
SEUIL, PLEIN = 0.08, 0.42                               # part de vert lue au sol : rien en dessous, nappe continue au-dessus


@lru_cache(maxsize=None)
def forme(nom):
    """(positions glTF, normales, UV, triangles) : x et z dans le plan du sol, y vers le haut ; 0 = le sol."""
    genre, graine = MODELES[nom]; p = GENRES[genre]; g = np.random.default_rng(6400 + graine); f = [(k, g.uniform(0.4, 1.0) / k ** 0.8, g.uniform(0, 6.3)) for k in (2, 3, 4, 5, 7)]
    bord = lambda a: RAYON * (0.80 + 0.20 * np.clip(sum(w * np.cos(k * a + o) for k, w, o in f) / sum(w for _, w, _ in f) * 1.6, -1, 1))                                  # noqa: E731
    n = p["rampantes"]; a = g.uniform(0, 2 * math.pi, n); rho = g.random(n) ** 0.56; r = rho * bord(a); W = [np.column_stack([r * np.cos(a), 0.012 + (1 - rho ** 2) * np.abs(g.normal(0, 0.050, n)) + g.uniform(0, 0.022, n), r * np.sin(a)])]
    nn = [np.column_stack([g.normal(0, 0.42, n), np.ones(n), g.normal(0, 0.42, n)])]; o = g.uniform(0, 2 * math.pi, n); B = [np.column_stack([np.cos(o), np.zeros(n), np.sin(o)])]; s = [np.clip(p["taille"] * np.exp(g.normal(0, 0.25, n)), 0.036, 0.105)]; dos = [np.zeros(n, bool)]
    for _ in range(p["tiges"]):                                  # tige basse : feuilles alternées autour d'un brin penché
        a0, q = g.uniform(0, 2 * math.pi), 0.88 * g.random() ** 0.55; c = q * bord(a0); h = g.uniform(*p["haut"]) * (1 - 0.45 * q); m = int(g.integers(7, 12)); u = np.sort(g.uniform(0.22, 1.0, m)); lean = g.normal(0, 0.28, 2); an = 2.4 * np.arange(m) + g.uniform(0, 6.3) + g.normal(0, 0.4, m); e = (0.030 + 0.030 * (1 - u)) * g.uniform(0.8, 1.3)
        W.append(np.column_stack([c * math.cos(a0) + lean[0] * h * u + e * np.cos(an), h * u + 0.01, c * math.sin(a0) + lean[1] * h * u + e * np.sin(an)])); mo = g.uniform(-0.55, 0.30, m); B.append(np.column_stack([np.cos(an), mo, np.sin(an)])); nn.append(np.column_stack([-mo * np.cos(an) + g.normal(0, 0.25, m), np.ones(m), -mo * np.sin(an) + g.normal(0, 0.25, m)])); s.append(np.clip(0.85 * p["taille"] * np.exp(g.normal(0, 0.22, m)), 0.030, 0.080)); dos.append(np.ones(m, bool))
    W, nn, B, s, dos = np.vstack(W), np.vstack(nn), np.vstack(B), np.concatenate(s), np.concatenate(dos); nn /= np.linalg.norm(nn, axis=1, keepdims=True); B -= (B * nn).sum(1, keepdims=True) * nn; B /= np.linalg.norm(B, axis=1, keepdims=True); A = np.cross(B, nn); n = len(W); dos |= nn[:, 1] < 0.88
    S = np.array([(0, -0.02, 0), (-0.47, 0.12, 0.10), (-0.40, 0.62, 0.08), (0, 1.0, -0.05), (0.40, 0.62, 0.08), (0.47, 0.12, 0.10)]) - (0, 0.35, 0); X = W[:, None] + s[:, None, None] * (S[None, :, :1] * A[:, None] + S[None, :, 1:2] * B[:, None] + S[None, :, 2:] * nn[:, None]); X[..., 1] = np.maximum(X[..., 1], 0.002)
    L = lierre._tirage()[-lierre.FEUILLES:][g.integers(0, lierre.FEUILLES, n)]; ca, sa = np.cos(L[:, 2]), np.sin(L[:, 2]); e = 0.93 * L[:, 3]; uv = np.stack([L[:, :1] + e[:, None] * (S[None, :, 0] * ca[:, None] - S[None, :, 1] * sa[:, None]), L[:, 1:2] + e[:, None] * (S[None, :, 0] * sa[:, None] + S[None, :, 1] * ca[:, None])], -1) / lierre.TUILE_M
    k = g.choice(4, n, p=p["verts"]); uv = (np.clip(uv, 0.004, 0.996) + np.column_stack([k % 2, k // 2])[:, None]) / 2; N = nn[:, None] + np.array([0, 0.35, 0.3, 0, -0.3, -0.35])[None, :, None] * -A[:, None] + np.array([0, 0.5, 0]); N /= np.linalg.norm(N, axis=2, keepdims=True)
    F = np.array([(0, 1, 2), (0, 2, 3), (0, 3, 4), (0, 4, 5)])[None] + 6 * np.arange(n)[:, None, None]; V, T = X.reshape(-1, 3), F.reshape(-1, 3); m = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]); r = (m * np.repeat(nn, 4, 0)).sum(1) < 0; T[r] = T[r][:, [0, 2, 1]]; T = np.vstack([T, T[np.repeat(dos, 4)][:, [0, 2, 1]]])          # le jeu ne dessine pas l'envers : les feuilles penchées ont deux faces
    return V.astype(np.float32), N.reshape(-1, 3).astype(np.float32), uv.reshape(-1, 2).astype(np.float32), T.astype(np.int32)


def images():
    """(couleur, relief) : l'image du lierre en quatre verts, deux par deux."""
    from PIL import Image
    c, r = lierre.image(); t = lierre.PX // 2; c, r = c.resize((t, t), Image.BOX), r.resize((t, t), Image.BOX); a = np.asarray(c, np.float32) / 255; lin = np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4); C, R = np.zeros((2 * t, 2 * t, 3), np.uint8), np.zeros((2 * t, 2 * t, 3), np.uint8)
    for k, v in enumerate(VERTS):
        x = lin * (np.array(v) / lin.mean((0, 1))); x = np.where(x <= 0.0031308, 12.92 * x, 1.055 * np.maximum(x, 1e-9) ** (1 / 2.4) - 0.055); i, j = k % 2, k // 2; C[j * t:(j + 1) * t, i * t:(i + 1) * t] = np.clip(255 * x + 0.5, 0, 255); R[j * t:(j + 1) * t, i * t:(i + 1) * t] = np.asarray(r)
    return Image.fromarray(C), Image.fromarray(R)


def places(graine=2931):
    """(xy, genre, PK) des plaques : une grille tirée au sort, gardée selon la part de vert lue au sol."""
    import bords_lus
    import constructions
    import plantes_du_bord as pb
    import prairies
    import regles_arbres
    import shapely
    import sol_des_photos as sp
    from scipy.ndimage import gaussian_filter, map_coordinates
    from scipy.spatial import cKDTree
    rng = np.random.default_rng(graine); B = pb.bords(); pk, L = B; X = []
    for c, sg in (("gauche", -1.0), ("droite", 1.0)):
        s, b = (x.ravel() for x in np.meshgrid(np.arange(pk[0] + 1, pk[-1] - 1, PAS_M), np.arange(DE_M + 0.15, A_M, PAS_M), indexing="ij")); s = s + rng.uniform(-0.48, 0.48, len(s)); b = np.maximum(b + rng.uniform(-0.45, 0.45, len(b)), DE_M)
        X.append((np.column_stack([np.interp(s, pk, L[c][:, k]) for k in (0, 1)]) + b[:, None] * pb.vers_l_exterieur(s, np.full(len(s), sg)), b))
    xy, voulu = np.vstack([x for x, _ in X]), np.concatenate([b for _, b in X]); q, t, b, _ = pb.au_bord(xy, B); ok = b > np.maximum(DE_M - 0.05, voulu - 0.35); xy, q, t, b = xy[ok], q[ok], t[ok], b[ok]                  # épingles : jamais sur l'autre bras de la route
    vert, sec = np.zeros(len(q)), np.zeros(len(q)); D = sp.lire()
    for c, m in (("g", t < 0), ("d", t >= 0)):                   # part de vert, et d'herbe sèche, dans un rayon d'environ 60 cm
        for nom, out in (("vert", vert), ("sec", sec)):
            A = D[0][c][nom]; ok = np.isfinite(A).astype(np.float32); n = gaussian_filter(ok, (2.0, 1.4)); K = gaussian_filter(np.nan_to_num(A).astype(np.float32), (2.0, 1.4)) / np.maximum(n, 1e-3) * np.clip((n - 0.2) / 0.5, 0, 1); out[m] = map_coordinates(K, np.stack([(q[m] - D[1]) / sp.CASE, b[m] / sp.CASE - 0.5]), order=1, mode="nearest")
    lus = bords_lus.Bords(); i = lus.rang(q); bois = np.zeros(len(q))
    for c, m in (("g", t < 0), ("d", t >= 0)):
        so, co = np.asarray(lus.t[c]["sol"])[i[m]], np.asarray(lus.t[c]["couvert"])[i[m]].astype(float); bois[m] = np.where(np.isin(so, ["feuilles_mortes", "aiguilles"]), 1.0, np.clip(0.30 + 1.1 * co, 0, 1))
    foin = np.zeros(len(q))                                      # l'œil a-t-il noté de l'herbe sèche ? Sinon le « sec » de la machine, ce sont des feuilles mortes
    for c, m in (("g", t < 0), ("d", t >= 0)):
        s1, s2 = (np.asarray(lus.t[c][k])[i[m]] == "herbe_seche" for k in ("sol", "sol2")); foin[m] = np.where(s1, 1.0, np.where(s2, 0.5, 0.1))
    herbe = foin * np.clip((sec / np.maximum(vert + sec, 1e-3) - 0.22) / 0.25, 0, 1); p = np.clip((vert - SEUIL) / (PLEIN - SEUIL), 0, 1) * bois * (1 - 0.65 * herbe) * np.clip((b - 0.20) / 0.45, 0, 1) * np.clip((A_M + 0.4 - b) / 2.0, 0, 1)
    import hauteurs_basses                                       # 30/12/2026 : part de vert lue au ras du sol (moins de 45 cm), sans les buissons qui se projettent dessus
    if hauteurs_basses.charger() is not None:
        M = hauteurs_basses.dans_le_rond(q, t < 0, b, np.full(len(q), 0.5)); bas = M[:, :, :3].sum((1, 2)); ras = M[:, 0, :3].sum(1) / np.maximum(bas, 1e-3); p = np.where(bas > 10.0, np.clip((ras - 0.07) / 0.33, 0, 1) * np.maximum(bois, 0.5) * (1 - 0.65 * herbe) * np.clip((b - 0.20) / 0.45, 0, 1) * np.clip((A_M + 0.4 - b) / 2.0, 0, 1), p)
    f = tapis.litiere.ROOT / "data" / "processed" / "arbustes.csv.gz"
    if f.exists():                                               # moins sous un arbuste bas déjà posé
        import pandas as pd
        a = pd.read_csv(f, usecols=["x_l93", "y_l93", "hauteur_m", "diametre_m", "dist_axe_m"]); a = a[(a.dist_axe_m < 14) & (a.hauteur_m < 1.6)]; d, j = cKDTree(a[["x_l93", "y_l93"]].to_numpy()).query(xy); p *= np.where(d < 0.45 * a.diametre_m.to_numpy()[j], 0.35, 1.0)
    g = rng.random(len(q)) < p; xy, q, t, b, vert = xy[g], q[g], t[g], b[g], vert[g]
    interdit = shapely.union_all([z for z, _ in regles_arbres.emprises_degagees(tapis.litiere.ROOT)] + [z.buffer(0.7) for z in constructions.contours_cunettes()]); shapely.prepare(interdit); g = ~shapely.contains_xy(interdit, xy[:, 0], xy[:, 1]) & (tapis._roche().query(xy)[0] > 0.45) & ~prairies.dans(xy, ("rase", "haute")) & ~(prairies.dans(xy, ("seche",)) & (rng.random(len(xy)) < 0.7)); xy, q, vert = xy[g], q[g], vert[g]
    T = lierre.table(); pl = 0.30 + (0.52 * np.exp(-(cKDTree(T[:, :2]).query(xy)[0] / 28.0) ** 2) if len(T) else 0) - 0.12 * (q > 3000); return xy, np.where(rng.random(len(q)) < pl, "Lierre", "Pousses"), q          # le lierre rampe là où il grimpe aux troncs


def poser(P, m16, ref):
    """Déclare l'image, la matière et les plaques ; une table d'instances par modèle. Renvoie {groupe : nombre}."""
    essais = ["complet"]; D = f"{m16.UE}/Shared"; c, r = images(); P.texture("T_GC_Nappe", "commun", f"{D}/Textures", c, essais); P.texture("T_GC_NappeRelief", "commun", f"{D}/Textures", r, essais, relief=True)
    if "T_GC_ORM_R140M000" not in P.vus:                          # déjà déclarée par lierre.py dans un paquet complet
        P.texture("T_GC_ORM_R140M000", "commun", f"{D}/Textures", m16.image_unie((255, 140, 0)), essais)
    P.materiau("MI_GC_Nappe", f"{D}/Materials", {"couleur": "T_GC_Nappe", "orm": "T_GC_ORM_R140M000", "relief": "T_GC_NappeRelief"}, essais, note="lierre rampant et jeunes pousses du sous-bois (scripts/nappes.py)")
    xy, genre, pk = places(); rng = np.random.default_rng(2932); sol = m16.Sol(); vu = lambda v: np.array([v[0], -v[1], v[2]])                                  # noqa: E731
    g = m16.m08.to_gltf(np.column_stack([xy, np.zeros(len(xy))]), ref).astype(float); d = 0.50; z = sol(g[:, 0], g[:, 2]); E, W, S, N = (sol(g[:, 0] + a, g[:, 2] + b) for a, b in ((d, 0), (-d, 0), (0, d), (0, -d))); n = np.column_stack([-(E - W) / (2 * d), (S - N) / (2 * d), np.ones(len(g))]); creux = 0.25 * (E + W + S + N) - z
    n /= np.linalg.norm(n, axis=1, keepdims=True); ok = np.isfinite(z) & np.isfinite(n).all(1) & (n[:, 2] > math.cos(math.radians(PENTE_MAX))) & (np.abs(creux) < 0.20); G, bilan = {}, {}
    for nom in MODELES:
        V, Nn, U, F = forme(nom); e = P.maillage(f"SM_{m16.NOM}{nom}", "litiere", f"{m16.UE}/Props/Roadside", V, Nn, U, F, "MI_GC_Nappe", essais, extra={"modele_d_instances": True}); e["acteur"] = None; ue = m16.Axes.ue(V); lo, hi = ue.min(0), ue.max(0); G[nom] = (e["chemin_ue"], np.array([(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]]), [])
    noms = {k: [m for m, (x, _) in MODELES.items() if x == k] for k in GENRES}
    for k in np.flatnonzero(ok):
        nom = noms[genre[k]][int(rng.integers(4))]; a, ech = rng.uniform(-math.pi, math.pi), float(rng.uniform(*ECHELLES)); x = np.array([math.cos(a), math.sin(a), 0.0]); x -= (x @ n[k]) * n[k]; x /= np.linalg.norm(x); y = -np.cross(n[k], x); X, Y, Z = vu(x), vu(y), vu(n[k]); rot = m16._rotateur_ue(X, Y, Z)
        if max(float(np.abs(a_ - b_).max()) for a_, b_ in zip(m16._axes_ue(*rot), (X, Y, Z))) > 1e-6:
            raise SystemExit(f"nappes : rotateur faux au PK {pk[k]:.0f}")
        _, piv, lot = G[nom]; q = 100.0 * np.array([g[k, 0], g[k, 2], z[k] + 0.5 * creux[k]]) + ech * (piv[0] * X + piv[1] * Y + piv[2] * Z); lot.append([len(lot), *(f"{v:.1f}" for v in q), f"{rot[1]:.2f}", "1.00", f"{pk[k]:.0f}", f"{ech:.3f}", f"{rot[0]:.2f}", f"{rot[2]:.2f}"])
    for nom, (chemin, _, lot) in sorted(G.items()):
        f = Path("instances") / "litiere" / f"SM_{m16.NOM}{nom}.csv"; (P.sortie / f).parent.mkdir(parents=True, exist_ok=True)
        with open(P.sortie / f, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh, lineterminator="\n"); w.writerow(["id", "x_cm", "y_cm", "z_cm", "lacet_deg", "hauteur_voulue_m", "pk_m", "echelle", "tangage_deg", "roulis_deg"]); w.writerows(lot)
        e = P.ajoute({"type": "InstanceGroup", "nom": f"GC_{nom}", "maillage_jeu": chemin, "present_au_catalogue": False, "fichier": f.as_posix(), "nombre": len(lot), "composant": "HierarchicalInstancedStaticMeshComponent", "collision": "NoCollision", "hauteur_native_cm": None,
                      "echelle": "colonne « echelle » de la table, maillage posé tel quel", "distances_de_disparition_cm": DISPARITION_CM, "ombre_dynamique": False, "retirees_sur_chaussee": 0, "essais": essais}); bilan[e["nom"]] = len(lot)
    print(f"  nappes de lierre et de pousses : {sum(bilan.values())} plaques, {len(bilan)} modèles"); return bilan


if __name__ == "__main__":
    print({m: len(forme(m)[3]) for m in MODELES}); X_, G_, Q_ = places(); print(len(X_), "places ;", {k: int((G_ == k).sum()) for k in GENRES}); print("par tranche de 500 m :", np.histogram(Q_, np.arange(-125, 6300, 500))[0].tolist())
