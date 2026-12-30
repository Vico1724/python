"""Genêts d'Espagne du bord de la route : gerbes de tiges vertes dressées, faites par le projet (30/12/2026).

    python scripts/genets.py            (contrôle : dimensions et triangles des quatre modèles)

Le relevé des photos 360° note des genêts sur 156 des 1 016 bas-côtés lus (PK 2330 à 2910 surtout, puis 5000 à 5550). C'est une plante qu'on reconnaît de loin : un
éventail de joncs verts, bruns au pied, de 1 à 2 m (PK de relevé 5010, 5311 et 5513 à droite, 2866 à gauche). Le jeu n'en a pas : il ne propose qu'un saule en boule
(utilisé jusque-là) et un genêt rampant qui sort noir. Ici, des tiges en relief, sans feuille ni masque d'opacité : une centaine de tiges partent d'une souche étroite,
chacune finit en six ou sept brins. À plus de PRES_M du bord, une version légère de la même gerbe (six fois moins de
triangles, tiges deux fois plus larges) : à cette distance, une tige fait moins d'un point à l'écran. Couleurs mesurées sur les photos, dans la lumière commune. Aucune collision, comme les autres buissons.
Appelé par plantes_du_bord.formes() (dimensions), plantes_du_bord.BUISSONS (choix du modèle) et paquet_vegetation.poser (déclaration dans le paquet).
"""
from __future__ import annotations

import math
from functools import lru_cache

import numpy as np

DOSSIER = "Environments/NotreDameDOrgnon/Props/Plants"
PREFIXE = "SM_NotreDameDOrgnon"
#            hauteur, ouverture maxi (degrés), tiges, brins par tige, dessus : 0 = pointe, 1 = dôme
MODELES = {"GenetA": (1.50, 33.0, 84, 7, 0.75), "GenetB": (1.30, 46.0, 92, 7, 1.0), "GenetC": (1.75, 23.0, 72, 7, 0.6), "GenetD": (0.95, 37.0, 56, 6, 0.8)}
LEGERS, PRES_M = {"GenetA": "GenetE", "GenetB": "GenetF", "GenetC": "GenetG", "GenetD": "GenetH"}, 5.0
MODELES |= {LEGERS[n]: (h, o, 46 if h > 1 else 36, 5, d) for n, (h, o, _, _, d) in list(MODELES.items())}
DISPARITION_CM = {"pres": [9000, 14000], "leger": [14000, 20000]}          # quatre mille triangles par gerbe de près, six cents pour la version légère
# teintes linéaires : verts lus au soleil sur les photos (0,150 ; 0,158 ; 0,067), pied brun (0,16 ; 0,115 ; 0,07), quelques brins secs
VERTS = ((0.146, 0.158, 0.068), (0.118, 0.134, 0.060), (0.166, 0.172, 0.072), (0.134, 0.152, 0.074), (0.152, 0.160, 0.062), (0.126, 0.146, 0.066), (0.186, 0.176, 0.080), (0.176, 0.134, 0.082))
PIED = (0.150, 0.110, 0.070)
PART = (0.18, 0.16, 0.14, 0.16, 0.14, 0.12, 0.06, 0.04)


def _rubans(P, w, k, g, pointe=False):
    """Rubans effilés le long de lignes P (n, m, 3), largeurs w (n, m) ; k : couleur ; pointe : le dernier morceau finit en triangle. Positions, axes, UV et triangles d'une face."""
    n, m = P.shape[:2]; a = np.gradient(P, axis=1); a /= np.linalg.norm(a, axis=2, keepdims=True); o = g.normal(size=(n, 3)); c = np.cross(a, o[:, None]); c /= np.maximum(np.linalg.norm(c, axis=2, keepdims=True), 1e-9)
    X = np.stack([P - 0.5 * w[..., None] * c, P + 0.5 * w[..., None] * c], 2); i = np.arange(n * m * 2).reshape(n, m, 2); q = np.concatenate([np.stack([i[:, :-1, 0], i[:, :-1, 1], i[:, 1:, 1]], -1).reshape(-1, 3), np.stack([i[:, :-1, 0], i[:, 1:, 1], i[:, 1:, 0]], -1)[:, :m - 1 - pointe].reshape(-1, 3)])
    return X.reshape(-1, 3), np.repeat(np.cross(a, c)[:, :, None], 2, 2).reshape(-1, 3), np.repeat(np.repeat(k[:, None], m, 1)[..., None], 2, 2).reshape(-1), q


@lru_cache(maxsize=None)
def forme(nom):
    """(positions glTF, normales, UV, triangles) : y vers le haut, 0 = le sol ; boîte centrée sur le pied."""
    H, ouvre, nt, nb, dome = MODELES[nom]; leger = nom in LEGERS.values(); gros = 2.0 if leger else 1.0; g = np.random.default_rng(7100 + list(MODELES).index(nom)); haut = np.array([0.0, 1.0, 0.0])
    az = g.uniform(0, 2 * math.pi, nt); u = g.random(nt) ** 0.62; th = np.radians(ouvre) * u; pied = 0.02 + 0.09 * H * u[:, None] * np.column_stack([np.cos(az), np.zeros(nt), np.sin(az)]) + g.normal(0, 0.015 * H, (nt, 3)) * (1, 0, 1); pied[:, 1] = -0.04
    az2 = az + g.normal(0, 0.35, nt); d = np.column_stack([np.sin(th) * np.cos(az2), np.cos(th), np.sin(th) * np.sin(az2)]); L = H * g.uniform(0.80, 1.04, nt) * (1 - (1 - dome) * 0.45 * u ** 2)
    ligne = lambda b, d_, l, s, sag: b[:, None] + (l[:, None] * s)[..., None] * d_[:, None] + (sag[:, None] * s ** 2)[..., None] * haut          # noqa: E731
    f = g.uniform(0.30, 0.55, nt); s = np.linspace(0, 1, 2 if leger else 3)[None]; T1 = ligne(pied, d, L * f, s, 0.02 * L * f); X, N, K, F = _rubans(T1, np.repeat(np.array([[0.012, 0.007] if leger else [0.012, 0.009, 0.007]]), nt, 0) * gros * (0.7 + 0.2 * H), g.choice(8, nt, p=PART), g)
    i = np.repeat(np.arange(nt), nb); m = len(i); r = g.uniform(0.18, 1.0, m); b = T1[i, 0] + (T1[i, -1] - T1[i, 0]) * r[:, None]; e = g.normal(0, 0.17, (m, 3)) * (1, 0.3, 1); d2 = d[i] + e + 0.10 * haut; d2 /= np.linalg.norm(d2, axis=1, keepdims=True)
    l2 = np.maximum(L[i] * (1 - f[i] * r) * g.uniform(0.80, 1.03, m), 0.12); s = np.linspace(0, 1, 2 if leger else 3)[None]; T2 = ligne(b, d2, l2, s, g.normal(0.02, 0.05, m) * l2); X2, N2, K2, F2 = _rubans(T2, np.repeat(np.array([[0.0098, 0.0040] if leger else [0.0082, 0.0072, 0.0042]]), m, 0) * gros * (0.8 + 0.2 * H), g.choice(8, m, p=PART), g, True)
    F = np.vstack([F, F2 + len(X)]); X, N, K = np.vstack([X, X2]), np.vstack([N, N2]), np.concatenate([K, K2]); X[:, [0, 2]] -= 0.5 * (X[:, [0, 2]].min(0) + X[:, [0, 2]].max(0))
    v = np.clip(X[:, 1] / H, 0.0, 1.0); U = np.column_stack([(K + 0.5) / 8, 0.985 - 0.97 * v]); R = X * (1, 0, 1); R /= np.maximum(np.linalg.norm(R, axis=1, keepdims=True), 0.05); N = np.where((N * (R + 0.4 * haut)).sum(1, keepdims=True) < 0, -N, N)
    N = 0.45 * N + 0.75 * R + (0.25 + 0.5 * v)[:, None] * haut; N /= np.linalg.norm(N, axis=1, keepdims=True)          # touffe éclairée comme un volume : côté soleil clair, dos sombre
    return X.astype(np.float32), N.astype(np.float32), U.astype(np.float32), np.vstack([F, F[:, [0, 2, 1]]]).astype(np.int32)          # le jeu ne dessine pas l'envers : deux faces


def profils():
    """{maillage : (dossier, hauteur, dix rayons, part nue, rayon au pied)} pour plantes_du_bord.formes()."""
    out = {}
    for n, (H, *_) in MODELES.items():
        X = forme(n)[0]; r = np.hypot(X[:, 0], X[:, 2]); k = np.clip((10 * X[:, 1] / H).astype(int), 0, 9); p = np.array([np.percentile(r[k == i], 90) if (k == i).any() else 0.05 for i in range(10)]); out[PREFIXE + n] = (DOSSIER, H, p, 0.0, float(p[0]))
    return out


def image():
    """Huit teintes de tige côte à côte (128 px de large), du pied brun (bas) à la pointe (haut)."""
    from PIL import Image
    g = np.random.default_rng(7190); v = (np.arange(256) + 0.5)[::-1] / 256; A = np.zeros((256, 128, 3)); p = np.clip((0.34 - v) / 0.30, 0, 1)[:, None] ** 1.2
    for k, c in enumerate(VERTS):
        q = np.array(c) * (0.82 + 0.30 * v)[:, None] * (1 - p) + np.array(PIED) * p; A[:, 16 * k:16 * k + 16] = q[:, None] * (1 + 0.10 * g.normal(size=(256, 1, 1)) + 0.06 * g.normal(size=(256, 16, 1)))
    A = np.clip(A, 0, 1); return Image.fromarray(np.clip(255 * np.where(A <= 0.0031308, 12.92 * A, 1.055 * A ** (1 / 2.4) - 0.055) + 0.5, 0, 255).astype(np.uint8))


def alleger(maillages, bord):
    """Remplace la gerbe détaillée par sa version légère à plus de PRES_M du bord de l'enrobé (tableaux de même longueur)."""
    return np.array([m[:-6] + LEGERS[m[-6:]] if b > PRES_M and m[-6:] in LEGERS else m for m, b in zip(maillages, np.asarray(bord, float))], dtype=object)


def disparition(chemin):
    return DISPARITION_CM["leger" if chemin[-6:] in LEGERS.values() else "pres"]


def declarer(P, m16, chemins):
    """Image, matière et modèles utilisés par `chemins`, dans le paquet ; les groupes d'instances sont écrits par paquet_vegetation.poser."""
    essais = ["complet"]; D = f"{m16.UE}/Shared"; P.texture("T_GC_Genet", "commun", f"{D}/Textures", image(), essais)
    if "T_GC_ORM_R200M000" not in P.vus:
        P.texture("T_GC_ORM_R200M000", "commun", f"{D}/Textures", m16.image_unie((255, 200, 0)), essais)
    P.materiau("MI_GC_Genet", f"{D}/Materials", {"couleur": "T_GC_Genet", "orm": "T_GC_ORM_R200M000"}, essais, note="tiges de genêt (scripts/genets.py)")
    for n in [k for k in MODELES if any(c.endswith(PREFIXE + k) for c in chemins)]:
        V, N, U, F = forme(n); e = P.maillage(f"SM_{m16.NOM}{n}", "broussailles", f"{m16.UE}/Props/Plants", V, N, U, F, "MI_GC_Genet", essais, extra={"modele_d_instances": True}); e["acteur"] = None


if __name__ == "__main__":
    for n_ in MODELES:
        X_, _, _, F_ = forme(n_); print(n_, "boîte", X_.min(0).round(2).tolist(), X_.max(0).round(2).tolist(), "triangles", len(F_), "rayons", profils()[PREFIXE + n_][2].round(2).tolist())
