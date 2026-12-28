"""Carte de couleur du sol corrigée d'après les photos 360° (27/12/2026). Utilisée par l'étape 16 (terrain_jeu).

Le terrain du jeu multiplie ses matières par une carte de couleur de 1,6 m par pixel, tirée jusqu'ici de la photo aérienne. Sous les
arbres, cette photo ne montre que les cimes : le sol des sous-bois prenait le vert sombre des feuillages, alors qu'il est couvert de
feuilles mortes et d'aiguilles brunes. Trois corrections :
  1. sous un couvert de plus de 2 m (laser), une teinte neutre : la couleur vient de la matière peinte (litière), pas des cimes ;
  2. à moins de 12 m de la route, l'écart local mesuré sur les photos (teinte_du_bord.py) : le rapport du sol du bord à l'enrobé, divisé
     par le rapport habituel de la même sorte de sol. Une terre plus rouge ou un gravier plus clair ressortent donc à leur vraie place ;
  3. sur les aires de gravier ou de terre à ciel ouvert, blanches et souvent éblouies sur les photos 360°, la clarté vient de la photo aérienne
     de l'IGN : rapport de l'aire à la route voisine, écrit dans aires_et_pistes.json (rapport_a_la_route) ; sous les arbres, des photos 360° (rapport_photos).

    python scripts/carte_du_sol.py aires          # refait rapport_a_la_route (photo aérienne de data/raw nécessaire)
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pk_releve  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = np.array([125.0, 118.0, 105.0])            # sRVB : teinte moyenne de la carte sous laquelle les matières du jeu ont été réglées (Grand Caunet)
# Rapport sol / enrobé médian par sorte de sol (lumière linéaire), mesuré sur les 1 239 photos : (0,12 à 0,6 m), (0,6 à 1,4), (1,4 à 2,6), (2,6 à 4,4)
HABITUEL = {"herbe_seche": ((0.77, 0.60, 0.40), (0.73, 0.60, 0.37), (0.72, 0.59, 0.37), (0.64, 0.53, 0.32)), "feuilles_mortes": ((0.95, 0.70, 0.49), (0.73, 0.58, 0.37), (0.52, 0.44, 0.26), (0.42, 0.37, 0.23)),
            "gravier_clair": ((0.99, 0.81, 0.68), (0.96, 0.78, 0.62), (0.77, 0.61, 0.45), (0.78, 0.64, 0.42)), "aiguilles": ((0.96, 0.72, 0.56), (0.92, 0.75, 0.55), (0.96, 0.80, 0.45), (0.95, 0.75, 0.46)),
            "terre_rouge": ((0.80, 0.64, 0.46), (0.75, 0.60, 0.42), (0.75, 0.60, 0.40), (0.70, 0.56, 0.37)), "terre_brune": ((0.80, 0.64, 0.46), (0.75, 0.60, 0.42), (0.65, 0.53, 0.35), (0.62, 0.51, 0.33))}
TOUTES = ((0.88, 0.69, 0.50), (0.80, 0.65, 0.44), (0.68, 0.55, 0.36), (0.62, 0.52, 0.32))
PRES_M = (6.0, 12.0)
FORCE_CLARTE, FORCE_TEINTE = 0.5, 0.85                 # la clarté d'une photo garde un reste d'ombre et de soleil ; la teinte est plus sûre
CLARTE, TEINTE = (0.72, 1.35), (0.78, 1.28)
SOUS_BOIS = {"route_m": (12.0, 22.0), "taux": 0.75, "teinte": (0.62, 0.68, 0.48)}          # sous les arbres, loin de la route : sous-bois sombre, réglé en jeu à La Sainte Baume (SOUS_VEG, « couloir »)


def _lin(c):
    c = np.asarray(c, float) / 255.0; return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def _srvb(c):
    c = np.clip(c, 0, 1); return 255.0 * np.where(c <= 0.0031308, 12.92 * c, 1.055 * np.maximum(c, 1e-9) ** (1 / 2.4) - 0.055)


def couvert(x, y, pas=1.5):
    """Part (0-1) couverte par de la végétation de plus de 2 m aux points Lambert-93, d'après le laser."""
    import rasterio
    from rasterio.enums import Resampling
    from scipy import ndimage as ndi
    a = {}
    for k in ("mns", "mnt"):
        with rasterio.open(ROOT / "data" / "raw" / f"{k}_lidarhd_50cm.tif") as s:
            f = max(1, int(round(pas / s.transform.a))); a[k] = s.read(1, out_shape=(s.height // f, s.width // f), resampling=Resampling.average).astype(np.float32); T = s.transform; f0, f1 = s.width / (s.width // f), s.height / (s.height // f)
    h = np.nan_to_num(np.where((a["mns"] < -100) | (a["mnt"] < -100), 0, a["mns"] - a["mnt"])); c = ndi.gaussian_filter(np.clip((h - 1.2) / 1.6, 0, 1), 0.8)
    return ndi.map_coordinates(c, [(T.f - np.asarray(y)) / (-T.e * f1) - 0.5, (np.asarray(x) - T.c) / (T.a * f0) - 0.5], order=1, mode="nearest")


def ecart_local(pk, t, dist):
    """Écart (n, 3) entre la teinte mesurée au bord et la teinte habituelle du même sol, en rapport linéaire."""
    import bords_lus
    import teinte_du_bord
    L = teinte_du_bord.lire(); B = bords_lus.Bords(); milieux = np.array([np.mean(b) for b in teinte_du_bord.BANDES[1:]]); out = np.ones((len(pk), 3)); u = np.interp(dist, milieux, np.arange(len(milieux))); i0 = np.clip(u.astype(int), 0, len(milieux) - 2); f = (u - i0)[:, None]
    for c, k, m in (("gauche", "g", t < 0), ("droite", "d", t >= 0)):
        p, R = L[c]; j = np.clip(np.searchsorted(p, pk[m]), 1, len(p) - 1); a = np.clip((pk[m] - p[j - 1]) / np.maximum(p[j] - p[j - 1], 1e-6), 0, 1)[:, None]; r = np.arange(m.sum())
        val = [np.log(R[j - 1, 1 + q]) * (1 - a) + np.log(R[j, 1 + q]) * a for q in range(len(milieux))]; V = np.stack(val, 1); mes = V[r, i0[m]] * (1 - f[m]) + V[r, i0[m] + 1] * f[m]
        s = B.t[k]["sol"][B.rang(pk[m])]; H = np.log(np.array([HABITUEL.get(q, TOUTES) for q in s])); hab = H[r, i0[m]] * (1 - f[m]) + H[r, i0[m] + 1] * f[m]; out[m] = np.exp(mes - hab)
    return out


AIRES = ROOT / "data" / "reference" / "aires_et_pistes.json"
_FOND, _TERRE = (_lin(np.array(c) * 255) / _lin(np.array((0.50, 0.49, 0.47)) * 255) for c in ((0.50, 0.445, 0.38), (0.49, 0.41, 0.33)))          # sol / enrobé, sous la carte neutre
SOUS_AIRE = {"pierre": (_FOND, (0.9, 1.8)), "terre": (0.78 * _TERRE + 0.22 * _FOND, (0.6, 1.6))}          # matière peinte par 15b ; clarté admise


def mesurer_aires():
    """Rapport (lumière linéaire) de chaque aire à la route voisine, sur la photo aérienne, là où rien ne la cache."""
    import json
    import rasterio
    from matplotlib.path import Path as Contour
    d = json.loads(AIRES.read_text(encoding="utf-8")); s = rasterio.open(ROOT / "data" / "raw" / "ortho_20cm.tif"); I = s.read()[:3]; T = s.transform; axe = pk_releve._axe("final"); R = axe["P"][::40, :2]; rng = np.random.default_rng(3)
    lire = lambda q: _lin(I[:, np.round((T.f - q[:, 1]) / 0.2).astype(int), np.round((q[:, 0] - T.c) / 0.2).astype(int)].T); L = np.array([0.2126, 0.7152, 0.0722])  # noqa: E731
    clair = lambda c: (lambda l: np.median(c[(l >= np.percentile(l, 50)) & (l <= np.percentile(l, 88))], 0))(c @ L)          # la moitié éclairée, sans les points brûlés  # noqa: E731
    libre = R[couvert(R[:, 0], R[:, 1]) < 0.2]; n = 0
    for e in d["emprises"]:
        P = np.array(e["polygone_l93"], float); q = rng.uniform(P.min(0), P.max(0), (6000, 2)); q = q[Contour(P).contains_points(q)]; q = q[couvert(q[:, 0], q[:, 1]) < 0.3]; e.pop("rapport_a_la_route", None)
        k = np.argsort(((libre - P.mean(0)) ** 2).sum(1))[:16]; route = np.vstack([libre[k] + j * np.array([0.4, 0.3]) for j in (-1, 0, 1)])
        if len(q) >= 100:
            r = clair(lire(q)) / np.maximum(clair(lire(route)), 0.20); r = r if r @ L > 0.55 else None
            if r is not None:
                e["rapport_a_la_route"] = r.round(3).tolist(); n += 1
    d["note_rapport"] = "rapport_a_la_route : clarté de l'aire divisée par celle de la route voisine (rouge, vert, bleu, lumière linéaire), sur la photo aérienne IGN (carte_du_sol.py aires) ; absent sous les arbres."
    AIRES.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8"); print(f"{n} aires mesurées sur {len(d['emprises'])} :", [(round(e["pk_debut_m"]), e["cote"][0], e["matiere"], [round(v, 2) for v in e["rapport_a_la_route"]]) for e in d["emprises"] if "rapport_a_la_route" in e])


def eclaircir_aires(f, xy):
    """Teinte des aires : la matière du jeu, teintée pour donner le rapport mesuré à la route. f (n, 3) modifié sur place."""
    import json
    from matplotlib.path import Path as Contour
    L = np.array([0.2126, 0.7152, 0.0722]); faites = 0
    for e in json.loads(AIRES.read_text(encoding="utf-8"))["emprises"] if AIRES.exists() else []:
        r = e.get("rapport_a_la_route", e.get("rapport_photos"))
        if r is None:
            continue
        fond, (l0, l1) = SOUS_AIRE["pierre" if e["matiere"] == "pierre" else "terre"]; r = np.array(r); r = r / (r @ L) * np.clip(r @ L, l0, l1)
        k = np.clip(2 * r / fond - 1, 0.25, 4.6); l = k @ L; k = np.clip(k / l, 0.80, 1.40) * np.clip(l, 0.5, 3.4)          # la carte n'agit qu'à moitié
        P = np.array(e["polygone_l93"], float); b = np.flatnonzero((xy >= P.min(0) - 1).all(1) & (xy <= P.max(0) + 1).all(1)); b = b[Contour(P).contains_points(xy[b], radius=0.0)]
        f[b] = _srvb(_lin(REFERENCE) * k); faites += 1
    return faites


def corriger(carte, x93, y93, bilan=None):
    """carte (n, m, 3), sRVB 0-255 à sa clarté finale ; x93, y93 (n, m). Renvoie la carte corrigée."""
    from scipy.spatial import cKDTree
    rng = np.random.default_rng(27); f = np.asarray(carte, np.float32).copy(); c = couvert(x93, y93)[..., None]; from scipy import ndimage as ndi
    g = ndi.gaussian_filter(rng.normal(size=x93.shape), 2.5); g /= g.std(); neutre = REFERENCE * (1 + 0.05 * np.clip(g, -2, 2))[..., None]; f = f * (1 - 0.85 * c) + neutre * 0.85 * c
    axe = pk_releve._axe("final"); xy = np.column_stack([x93.ravel(), y93.ravel()]); boite = (xy[:, 0] > axe["P"][:, 0].min() - 20) & (xy[:, 0] < axe["P"][:, 0].max() + 20) & (xy[:, 1] > axe["P"][:, 1].min() - 20) & (xy[:, 1] < axe["P"][:, 1].max() + 20)
    k = np.flatnonzero(boite); k = k[np.isfinite(cKDTree(axe["P"][::3, :2]).query(xy[k], distance_upper_bound=PRES_M[1] + 5.0)[0])]
    import plantes_du_bord as pb
    pk, t, d, _ = pb.au_bord(xy[k], pb.bords()); e = ecart_local(pk, t, np.maximum(d, 0.0)); L = np.array([0.2126, 0.7152, 0.0722]); cl = e @ L; te = e / cl[:, None]
    cl = np.clip(cl ** FORCE_CLARTE, *CLARTE); te = np.clip(te ** FORCE_TEINTE, *TEINTE); w = 1 - np.clip((d - PRES_M[0]) / (PRES_M[1] - PRES_M[0]), 0, 1); w = (w * w * (3 - 2 * w))[:, None]
    r = f.reshape(-1, 3); r[k] = r[k] * (1 - w) + _srvb(_lin(REFERENCE) * te * cl[:, None]) * w
    loin = cKDTree(axe["P"][::3, :2]).query(xy, distance_upper_bound=60.0)[0].reshape(x93.shape); a_, b_ = SOUS_BOIS["route_m"]; u = np.clip((np.where(np.isfinite(loin), loin, 60.0) - a_) / (b_ - a_), 0, 1); sb = (SOUS_BOIS["taux"] * u * u * (3 - 2 * u))[..., None] * c; f *= 1 - sb + sb * np.array(SOUS_BOIS["teinte"], np.float32)
    aires = eclaircir_aires(r, xy)
    if bilan is not None:
        bilan.update({"aires_eclaircies": aires, "part_sous_couvert": round(float(c.mean()), 3), "pixels_pres_de_la_route": int(len(k)), "clarte_5_50_95": np.percentile(cl, [5, 50, 95]).round(2).tolist(), "rouge_sur_bleu_5_50_95": np.percentile(te[:, 0] / te[:, 2], [5, 50, 95]).round(2).tolist()})
    return np.clip(f, 0, 255)


if __name__ == "__main__":
    if sys.argv[1:] == ["aires"]:
        mesurer_aires(); sys.exit()
    import cv2
    X, Y = np.meshgrid(np.arange(919700, 922300, 1.6), np.arange(6256500, 6253300, -1.6)); b = {}; m = corriger(np.tile(REFERENCE * 0.9, X.shape + (1,)), X, Y, b); print(b); cv2.imwrite(sys.argv[1], m[..., ::-1].astype(np.uint8))
