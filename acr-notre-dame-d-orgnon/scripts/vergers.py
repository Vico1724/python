"""Vergers vus de la route : un olivier par couronne, à sa vraie place et à sa vraie taille (29/12/2026).

    python scripts/vergers.py            # data/raw/{mns,mnt}_lidarhd_50cm.tif -> data/reference/vergers.json (10 s)
    python scripts/vergers.py planche f.jpg   # contrôle : couronnes trouvées sur la photo aérienne

Le découpage du laser en arbres (vegetation_reelle.py) est réglé pour la forêt : il coupait chaque olivier en deux ou trois petites plantes de
2,5 m, alors que la photo aérienne et les photos 360° montrent des couronnes rondes de 4 à 6 m de large et de 4 m de haut. Dans les contours de
data/reference/plantes_corrigees.json (« vergers »), chaque tache de la carte des hauteurs devient un arbre. Quatre-vingts centimètres de plus en
hauteur : quatre ans de pousse entre le vol (juin 2021) et les photos (septembre 2025), vérifié sur la photo du PK de relevé 985.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]; REF = ROOT / "data" / "reference"; SORTIE = REF / "vergers.json"
sys.path.insert(0, str(Path(__file__).resolve().parent))
MINI, POUSSE = 0.9, 0.8                              # hauteur à partir de laquelle une tache est un arbre ; m gagnés depuis le vol


def contours():
    return [(e["nom"], np.array(e["contour"]), e.get("hauteur_max_m", 4.6)) for e in json.loads((REF / "plantes_corrigees.json").read_text(encoding="utf-8"))["vergers"]]


def relever():
    import rasterio
    import shapely
    from rasterio.windows import from_bounds
    from scipy.ndimage import distance_transform_edt, gaussian_filter, label, maximum_filter
    from scipy.spatial import cKDTree
    out = []
    for nom, c, hmax in contours():
        b = (c[:, 0].min() - 5, c[:, 1].min() - 5, c[:, 0].max() + 5, c[:, 1].max() + 5); Z = []
        for f in ("mns", "mnt"):
            with rasterio.open(ROOT / "data" / "raw" / f"{f}_lidarhd_50cm.tif") as s:
                w = from_bounds(*b, s.transform).round_offsets().round_lengths(); Z.append(s.read(1, window=w).astype(float)); T = s.window_transform(w)
        H = np.clip(np.nan_to_num(Z[0] - Z[1]), 0, 30); L, C = np.indices(H.shape); X, Y = T.c + (C + 0.5) * T.a, T.f + (L + 0.5) * T.e; dans = shapely.contains_xy(shapely.Polygon(c), X.ravel(), Y.ravel()).reshape(H.shape)
        M = H > MINI; lab, _ = label(M); aire = np.bincount(lab.ravel()); M &= aire[lab] >= 8; D = distance_transform_edt(np.pad(M, 1))[1:-1, 1:-1] * T.a; S = gaussian_filter(D, 0.9)                # une couronne = un sommet de la distance au vide
        i, j = np.nonzero((S == maximum_filter(S, 5)) & (S > 0.65) & M); o = np.argsort(-S[i, j]); garde = []
        for k in o:
            p = np.array([X[i[k], j[k]], Y[i[k], j[k]]])
            if all(np.hypot(*(p - q[0])) > 0.62 * (q[1] + D[i[k], j[k]]) + 0.4 for q in garde):
                garde.append((p, D[i[k], j[k]]))
        if not garde:
            continue
        P = np.array([g[0] for g in garde]); m = np.nonzero(M); q = cKDTree(P).query(np.column_stack([X[m], Y[m]]))[1]
        for a in range(len(P)):
            u = q == a; n = int(u.sum()); h = float(np.percentile(H[m][u], 97)) if n else 0.0; x, y = float(X[m][u].mean()), float(Y[m][u].mean())
            if n < 8 or not shapely.contains_xy(shapely.Polygon(c), x, y) or h > hmax:                                                                                                                    # plus haut : un autre arbre, gardé tel quel
                continue
            out.append({"verger": nom, "x_l93": round(x, 2), "y_l93": round(y, 2), "hauteur_m": round(h + POUSSE, 2), "rayon_m": round(float(np.sqrt(n * T.a ** 2 / np.pi)) + 0.15, 2)})
    SORTIE.write_text(json.dumps({"note": __doc__.split("\n")[0], "arbres": out}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n"); return out


def poser(V):
    """Met les arbres de vergers.json à la place des plantes que le laser voyait sous ces couronnes. Rend (V, nombre d'arbres)."""
    from scipy.spatial import cKDTree
    if not SORTIE.exists():
        return V, 0
    A = json.loads(SORTIE.read_text(encoding="utf-8"))["arbres"]
    if not A:
        return V, 0
    P = np.array([[a["x_l93"], a["y_l93"], a["hauteur_m"], a["rayon_m"]] for a in A]); d, k = cKDTree(P[:, :2]).query(V["c"]); oter = (d < P[k, 3] + 0.3) & (V["H"] < 6.0); V = {n: v[~oter] for n, v in V.items()}; n = len(P); alea = np.random.default_rng(1985).random(n)
    W = {"xy": P[:, :2], "c": P[:, :2].copy(), "H": P[:, 2], "base": 0.24 * P[:, 2], "R": P[:, 3], "diam": 0.045 * P[:, 2] + 0.04, "etage": np.ones(n, int), "ess": np.full(n, "olivier", dtype=object), "photo": np.ones(n, bool), "forme": np.where(alea < 0.45, "B2", np.where(alea < 0.7, "S", "")).astype(object)}
    return {q: np.concatenate([V[q], W[q].astype(V[q].dtype)]) for q in V}, n


def tondu(c, H, buis, B):
    """Buissons à ne pas poser : entre les arbres du verger, et tout ce qui a moins de 60 cm dans les prés et jardins d'après l'arrivée. Les photos y montrent
    de l'herbe tondue ; le laser, lui, y voyait l'herbe de juin."""
    import plantes_du_bord as pb
    from scipy.spatial import cKDTree
    pk, _, b, _ = pb.au_bord(c, B); out = buis & (pk > 5850.0) & (b > 3.0) & (H < 0.6)
    if SORTIE.exists():
        A = json.loads(SORTIE.read_text(encoding="utf-8"))["arbres"]
        if A:
            out |= buis & (H < 1.7) & (cKDTree(np.array([[a["x_l93"], a["y_l93"]] for a in A])).query(c)[0] < 4.5)
    return out


def planche(sortie):
    import cv2
    import rasterio
    from rasterio.windows import from_bounds
    A = json.loads(SORTIE.read_text(encoding="utf-8"))["arbres"]; ims = []
    for nom, c, _ in contours():
        m = (c.min(0) + c.max(0)) / 2; r = float((c.max(0) - c.min(0)).max()) / 2 + 6
        with rasterio.open(ROOT / "data" / "raw" / "ortho_20cm.tif") as s:
            im = cv2.resize(s.read(window=from_bounds(m[0] - r, m[1] - r, m[0] + r, m[1] + r, s.transform))[:3].transpose(1, 2, 0)[..., ::-1].copy(), (640, 640), interpolation=cv2.INTER_CUBIC)
        p = lambda q: ((np.asarray(q) - [m[0] - r, m[1] + r]) * [1, -1] * 640 / (2 * r)).astype(int)  # noqa: E731
        cv2.polylines(im, [p(c)], True, (0, 255, 255), 1)
        for a in A:
            if a["verger"] == nom:
                cv2.circle(im, tuple(int(v) for v in p([a["x_l93"], a["y_l93"]])), int(a["rayon_m"] * 320 / r), (0, 255, 0), 1); cv2.putText(im, f"{a['hauteur_m']:.1f}", tuple(int(v) for v in p([a["x_l93"], a["y_l93"]])), 0, 0.35, (255, 255, 255), 1)
        ims.append(im)
    cv2.imwrite(sortie, np.hstack(ims), [1, 88])


if __name__ == "__main__":
    if sys.argv[1:2] == ["planche"]:
        planche(sys.argv[2])
    else:
        L = relever(); print(len(L), "arbres de verger ; hauteur", np.percentile([a["hauteur_m"] for a in L], (10, 50, 90)).round(1).tolist(), "m, largeur", np.percentile([2 * a["rayon_m"] for a in L], (10, 50, 90)).round(1).tolist(), "m")
