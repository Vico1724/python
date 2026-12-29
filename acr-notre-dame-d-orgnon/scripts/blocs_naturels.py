"""Blocs de calcaire isolés du bord de route : formes usées, comme sur les photos (29/12/2026).

Pourquoi : les blocs repris du Grand Caunet (scripts/pierres_calcaires.py) sont des enveloppes convexes d'une quarantaine de facettes. Vus de
près au bord de la route, ils ressemblent à des cristaux taillés. Les vrais sont des morceaux de banc calcaire : faces de cassure à peu près
planes, arêtes émoussées par l'eau, petits creux, lits horizontaux, fissures.

Méthode : une sphère fine est ramenée sur un polyèdre de cassure (six faces de banc, quelques pans coupés) avec un minimum adouci, qui arrondit
les arêtes ; puis des lits, une ou deux fissures et un relief à trois échelles. Graine fixe : les formes ne changent pas d'une fabrication à l'autre.
Même sortie que pierres_calcaires.forme() : 1 m de long à l'échelle 1, pivot au centre de la base, matière MI_GC_Roche.
"""
from __future__ import annotations

import numpy as np

FINESSE = 4                                       # 5 120 triangles par bloc : une arête tous les 6 cm pour un bloc d'un mètre
# nom : (longueur, largeur, hauteur) pour 1 m de long, graine ; deux formes par proportion, pour que deux blocs voisins ne se ressemblent pas
BLOCS = {"BlocA": ((1.0, 0.86, 0.32), 31), "BlocB": ((1.0, 0.72, 0.36), 32), "BlocC": ((1.0, 0.80, 0.50), 33), "BlocD": ((1.0, 0.68, 0.56), 34),
         "BlocE": ((1.0, 0.84, 0.70), 35), "BlocF": ((1.0, 0.74, 0.78), 36), "BlocG": ((1.0, 0.70, 0.98), 37), "BlocH": ((1.0, 0.82, 1.12), 38)}


def _bruit(p, pas, graine):
    """Relief lisse, entre -1 et 1, de longueur d'onde « pas » (mètres)."""
    g = np.random.default_rng(graine).uniform(-1, 1, (32, 32, 32)); q = p / pas + 97.0; i = np.floor(q).astype(int); f = q - i; f = f * f * (3 - 2 * f); out = 0.0
    for a in (0, 1):
        for b in (0, 1):
            for c in (0, 1):
                out = out + g[(i[:, 0] + a) % 32, (i[:, 1] + b) % 32, (i[:, 2] + c) % 32] * np.abs(1 - a - f[:, 0]) * np.abs(1 - b - f[:, 1]) * np.abs(1 - c - f[:, 2])
    return out


def _normales(p, tri):
    fn = np.cross(p[tri[:, 1]] - p[tri[:, 0]], p[tri[:, 2]] - p[tri[:, 0]]); n = np.zeros_like(p)
    for k in range(3):
        np.add.at(n, tri[:, k], fn)
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12), fn


def forme(nom, uv_m=2.5):
    """(positions, normales, uv, triangles, couleurs), repère glTF du projet : Y vers le haut, base à Y = 0."""
    import trimesh
    dim, graine = np.array(BLOCS[nom][0]), BLOCS[nom][1]; rng = np.random.default_rng(graine); S = trimesh.creation.icosphere(subdivisions=FINESSE); d, tri = np.asarray(S.vertices, float), np.asarray(S.faces)
    # polyèdre de cassure
    N = np.vstack([np.eye(3), -np.eye(3)]) + rng.normal(0, 0.13, (6, 3)); N /= np.linalg.norm(N, axis=1, keepdims=True); o = 0.5 * (np.abs(N) @ dim) * rng.uniform(0.80, 0.94, 6)
    C = rng.normal(0, 1, (9, 3)); C[:, 2] = np.abs(C[:, 2]) * 0.8; C /= np.linalg.norm(C, axis=1, keepdims=True); oc = 0.5 * (np.abs(C) @ dim) * rng.uniform(0.60, 0.80, 9); N, o = np.vstack([N, C]), np.concatenate([o, oc])
    e = d * dim; e /= np.linalg.norm(e, axis=1, keepdims=True); c = e @ N.T; t = np.where(c > 0.05, o / np.maximum(c, 0.05), 9.0); doux = 26.0; r = -np.log(np.exp(-doux * (t - t.min(1, keepdims=True))).sum(1)) / doux + t.min(1); p = e * r[:, None]
    n, _ = _normales(p, tri)
    # lits du calcaire (un peu penchés), sur les faces verticales surtout
    lit = p @ np.array([rng.normal(0, 0.12), rng.normal(0, 0.12), 1.0]) + 0.03 * _bruit(p, 0.35, graine + 50); ep = rng.uniform(0.13, 0.19); s = np.abs((lit / ep) % 1.0 - 0.5) * 2; creux = -0.020 * np.clip((s - 0.72) / 0.28, 0, 1) ** 1.5 * np.sqrt(np.clip(1 - n[:, 2] ** 2, 0, 1))
    # fissures
    for k in range(2):
        a = rng.uniform(0, np.pi); u = np.array([np.cos(a), np.sin(a), rng.normal(0, 0.25)]); u /= np.linalg.norm(u); x = p @ u - rng.uniform(-0.22, 0.22) + 0.035 * _bruit(p, 0.22, graine + 60 + k); creux -= 0.030 * np.exp(-(x / 0.020) ** 2)
    p = p + n * (creux + 0.030 * _bruit(p, 0.42, graine + 1) + 0.016 * _bruit(p, 0.17, graine + 2) + 0.007 * _bruit(p, 0.075, graine + 3))[:, None]
    lo, hi = p.min(0), p.max(0); p = (p - (lo + hi) / 2) / (hi - lo) * dim; p[:, 2] -= p[:, 2].min()
    g = p[:, [0, 2, 1]]; tri = tri[:, [0, 2, 1]]; n, fn = _normales(g, tri)                      # échange des axes : le sens des faces change
    if (fn * (g[tri].mean(1) - g.mean(0))).sum() < 0:
        tri = tri[:, [0, 2, 1]]; n, fn = _normales(g, tri)
    # dépliage : chaque face sur le plan le plus proche ; les coutures tombent sur les arêtes
    axe = np.abs(fn).argmax(1); cle = tri * 3 + axe[:, None]; u, inv = np.unique(cle, return_inverse=True); v, a = u // 3, u % 3; autres = np.array([[2, 1], [0, 2], [0, 1]])[a]; uv = np.take_along_axis(g[v], autres, axis=1) / uv_m + rng.uniform(0, 1, 2) + a[:, None] * np.array([0.31, 0.17])
    usure = np.clip(0.42 + 6 * creux[v], 0.15, 0.6); coul = np.column_stack([(255 * usure).astype(np.uint8), np.zeros(len(v), np.uint8), np.full(len(v), 255, np.uint8), np.full(len(v), 255, np.uint8)])
    return g[v], n[v], uv, inv.reshape(-1, 3), coul


if __name__ == "__main__":
    for nom in BLOCS:
        P, N, U, T, _ = forme(nom); d = P.max(0) - P.min(0); print(f"{nom} : {len(T)} triangles, {d[0]:.2f} x {d[2]:.2f} x {d[1]:.2f} m, normales vers l'extérieur {((N * (P - P.mean(0))).sum(1) > 0).mean():.2f}")
