"""Carte de couleur du sol corrigée d'après les photos 360° (27/12/2026). Utilisée par l'étape 16 (terrain_jeu).

Le terrain du jeu multiplie ses matières par une carte de couleur de 1,6 m par pixel, tirée jusqu'ici de la photo aérienne. Sous les
arbres, cette photo ne montre que les cimes : le sol des sous-bois prenait le vert sombre des feuillages, alors qu'il est couvert de
feuilles mortes et d'aiguilles brunes. Trois corrections :
  1. sous un couvert de plus de 2 m (laser), une teinte neutre : la couleur vient de la matière peinte (litière), pas des cimes ;
  2. à moins de 10 m de la route, la vraie couleur du sol lue sur les photos (sol_des_photos.py couleur, 29/12/2026) : divisée par la couleur
     habituelle des matières peintes à cet endroit (COUCHES). Une terre plus rouge, une marne plus blanche ressortent donc à leur vraie place, au
     mètre près. L'herbe garde sa couleur : les photos sont de septembre, la course de novembre ;
  3. sur les aires de gravier ou de terre à ciel ouvert, blanches et souvent éblouies sur les photos 360°, la clarté vient de la photo aérienne
     de l'IGN : rapport de l'aire à la route voisine, écrit dans aires_et_pistes.json (rapport_a_la_route) ; sous les arbres, elle vient de la correction 2,
     et plus loin que 10 m de la route, d'un rapport lu à l'œil (rapport_photos).

    python scripts/carte_du_sol.py aires          # refait rapport_a_la_route (photo aérienne de data/raw nécessaire)
    python scripts/carte_du_sol.py couches        # recalcule COUCHES (couleur habituelle de chaque matière) et l'accord obtenu, après l'étape 15b
"""
from __future__ import annotations

import functools
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pk_releve  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = np.array([125.0, 118.0, 105.0])            # sRVB : teinte moyenne de la carte sous laquelle les matières du jeu ont été réglées (Grand Caunet)
# Couleur habituelle de chaque matière du sol divisée par celle de l'enrobé (lumière linéaire, R V B), tirée de toutes les photos par `couches` : c'est elle que doit donner la matière du jeu
# sous une carte neutre (mêmes teintes dans l'aperçu, scene_blender.SOL). Ordre de l'étape 15b, puis le fond de gravier. Herbes : teintes de novembre, non mesurées.
COUCHES = {"aiguilles_de_pin": (0.791, 0.610, 0.342), "herbe_haute": (0.50, 0.65, 0.21), "herbe_seche": (1.0, 0.80, 0.42), "terre": (0.746, 0.572, 0.365), "cailloux": (0.869, 0.690, 0.463), "fond": (0.835, 0.764, 0.545)}
PRES_M = (8.0, 11.0)                                   # la couleur des photos vaut jusqu'à 8 m du bord, puis s'efface
ECART, TEINTE = (0.45, 2.4), (0.72, 1.40)              # écarts admis à la couleur habituelle : clarté, puis teinte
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


# Sous et entre les feuillages, le sol des photos est assombri (le ciel y est caché) et un peu rougi : écart moyen (logarithme, R V B) selon la part de feuillage à un mètre à la ronde,
# mesuré sur 360 000 cases, le même à 1 m et à 9 m de la route. Le jeu fait lui-même cette ombre : elle est retirée.
SOUS_FEUILLES = ((0.0, 0.03, 0.075, 0.15, 0.25, 0.375, 0.525, 0.72, 1.0), ((0.0, 0.0, 0.0), (-0.04, -0.04, -0.06), (-0.15, -0.15, -0.23), (-0.25, -0.22, -0.32), (-0.34, -0.30, -0.44), (-0.43, -0.36, -0.54), (-0.52, -0.43, -0.61), (-0.57, -0.48, -0.69), (-0.65, -0.55, -0.80)))


CLARTE = np.array([0.2126, 0.7152, 0.0722])
# clarté habituelle, rapportée à l'enrobé, de chaque sol lu à l'œil là où rien ne le cache (médianes de sol_des_photos.couleur) ; au plus 1,12 fois cela une fois l'ombre des plantes retirée
A_NU = {"aiguilles": 0.63, "feuilles_mortes": 0.68, "gravier_clair": 0.86, "herbe_seche": 0.70, "herbe_verte": 0.70, "terre_brune": 0.64, "terre_rouge": 0.66, "beton": 0.87, "roche": 0.95}


def _plafond(c, pk0, forme):
    """Logarithme de la clarté la plus haute admise après correction, cases de 50 cm : le sol lu sur l'accotement, puis celui du talus."""
    import bords_lus
    B = bords_lus.Bords(); T = B.t[c]; s = pk0 + 0.5 * np.arange(forme[0]) + 0.25; t = 0.5 * np.arange(forme[1]) + 0.25; i = lambda v: np.interp(s, B.pk, v)[:, None]                                    # noqa: E731
    pres = np.array([A_NU.get(str(x), 0.70) for x in T["sol"]]); roche = np.array([str(x) in ("talus_roche", "paroi") for x in T["apres"]]); loin = np.where(roche, np.maximum(pres, 0.88), pres); u = np.clip((t[None] - i(np.maximum(T["larg"], 0.6))) / 0.8, 0, 1)
    return np.log(1.12 * (i(pres) * (1 - u) + i(loin) * u))


@functools.lru_cache(maxsize=2)
def _lues(fin=False):
    """{côté: (logarithme de la couleur du sol / enrobé, lissée au mètre, confiance 0-1)}, cases de 50 cm, et PK final de la première colonne."""
    import sol_des_photos
    from scipy import ndimage as ndi
    C, pk0 = sol_des_photos.couleur(); N = sol_des_photos.lire()[0]; out = {}
    for c, v in C.items():
        h = N[c]["vert"]; h = np.pad(h, ((0, 2 * len(v) - len(h)), (0, 0)), constant_values=np.nan).reshape(len(v), 2, v.shape[1], 2); g = np.isfinite(h).astype(np.float32).sum((1, 3)); h = np.nansum(h, (1, 3)); h = ndi.gaussian_filter(h, 1.6) / np.maximum(ndi.gaussian_filter(g, 1.6), 1e-3)
        # 30/12/2026 : la même clarté rendue aux trois couleurs (le bleu, plus relevé que le rouge, virait au mauve : PK 404, 501), et jamais un sol plus clair que ne l'est la matière lue à l'œil
        # quand rien ne la cache : des feuilles mortes ombragées sortaient deux fois trop claires, et le liseré y faisait un trait sombre.
        cl = -(np.stack([np.interp(h, SOUS_FEUILLES[0], np.array(SOUS_FEUILLES[1])[:, k]) for k in range(3)], -1) @ CLARTE); v = (v + np.clip(np.minimum(cl, _plafond(c, pk0, v.shape[:2]) - np.log(np.exp(v) @ CLARTE)), 0.0, None)[..., None]).astype(np.float32)
        ok = np.isfinite(v[..., 0]).astype(np.float32) * (1.05 - np.clip(h, 0, 1)).astype(np.float32); V = np.nan_to_num(v) * ok[..., None]; fin = []
        for s in ((1.2, 0.5) if fin else (0.9, 0.9), (8.0, 1.5)):                                                                       # au mètre ; à défaut, ce qu'on voit à 4 m de là
            w = ndi.gaussian_filter(ok, s, mode="nearest"); fin.append((np.stack([ndi.gaussian_filter(V[..., k], s, mode="nearest") for k in range(3)], -1) / np.maximum(w, 1e-4)[..., None], w))
        f = np.clip(fin[0][1] / 0.35, 0, 1); out[c] = (fin[0][0] * f[..., None] + fin[1][0] * (1 - f[..., None]), np.maximum(f, np.clip(fin[1][1] / 0.10, 0, 1)))
    return out, pk0


def lue(pk, t, dist, fin=False):
    """(logarithme de la couleur du sol / enrobé (n, 3), confiance (n)) aux points donnés par leur PK final, leur côté (t < 0 : gauche) et leur distance au bord."""
    from scipy import ndimage as ndi
    L, pk0 = _lues(fin); v, w = np.zeros((len(pk), 3), np.float32), np.zeros(len(pk), np.float32); x = [(np.asarray(pk) - pk0) / 0.5 - 0.5, np.asarray(dist) / 0.5 - 0.5]
    for c, m in (("g", t < 0), ("d", t >= 0)):
        q = [x[0][m], x[1][m]]; w[m] = ndi.map_coordinates(L[c][1], q, order=1, mode="nearest"); v[m] = np.stack([ndi.map_coordinates(L[c][0][..., k], q, order=1, mode="nearest") for k in range(3)], -1)
    return v, w


@functools.lru_cache(maxsize=2)
def _matieres(flou, version):
    from scipy import ndimage as ndi
    z = np.load(ROOT / "modele" / "sols_jeu" / "proportions_l93.npz"); return [ndi.gaussian_filter(z[k].astype(np.float32), flou) for k in list(COUCHES)[:-1]]


def parts(x, y, flou=1.0):
    """Part (0-1) de chaque matière de COUCHES aux points Lambert-93, d'après l'étape 15b, moyennée sur un mètre."""
    import json
    from scipy import ndimage as ndi
    d = ROOT / "modele" / "sols_jeu"; e = json.loads((d / "sols_jeu.json").read_text(encoding="utf-8")); pas = e["pas_m"]; E = e["emprise_l93"]; q = [(E[3] - y) / pas - 0.5, (x - E[0]) / pas - 0.5]
    P = np.stack([ndi.map_coordinates(z, q, order=1, mode="nearest") for z in _matieres(flou, (d / "proportions_l93.npz").stat().st_mtime)], -1) / 255.0; return np.column_stack([P, np.clip(1 - P.sum(1), 0, 1)])


def carte_mesuree(x, y, pk, t, dist, fin=False):
    """(facteur de la carte de couleur (n, 3), poids (n)) : ce qu'il faut pour que les matières peintes prennent la couleur lue. La carte n'agit qu'à moitié : 2 x rapport - 1."""
    L = np.array([0.2126, 0.7152, 0.0722]); m, w = lue(pk, t, dist, fin); P = parts(x, y, 0.6 if fin else 1.0); r = np.exp(m) / (P @ np.array(list(COUCHES.values()))); l = r @ L; te = np.clip(r / l[:, None], *TEINTE); herbe = P[:, 1] + P[:, 2]
    r = te / (te @ L)[:, None] * np.clip(l, *ECART)[:, None]; return np.clip(2 * r - 1, 0.06, 4.6), w * (1 - 0.9 * np.clip(herbe, 0, 1))


def mesurer_couches():
    """Couleur habituelle de chaque matière : celle qui explique le mieux toutes les couleurs lues. Affiche aussi l'accord avant et après la carte."""
    import plantes_du_bord as pb
    from scipy.optimize import nnls
    B = pb.bords(); L, pk0 = _lues(); noms = list(COUCHES); A, M, F = [], [], []
    for c, cote in (("g", "gauche"), ("d", "droite")):
        i, j = np.nonzero(L[c][1] > 0.9); pk = pk0 + (i + 0.5) * 0.5; d = (j + 0.5) * 0.5; k = np.clip(np.searchsorted(B[0], pk), 1, len(B[0]) - 1); b = B[1][cote][k, :2]; u = b - B[1]["axe"][k, :2]; u /= np.linalg.norm(u, axis=1)[:, None]; p = b + u * d[:, None]
        P = parts(p[:, 0], p[:, 1]); s = P[:, 1] + P[:, 2] < 0.12; A.append(P[s]); M.append(np.exp(L[c][0][i, j][s])); F.append(d[s])
    A, M = np.vstack(A), np.vstack(M); X = np.array(list(COUCHES.values())).T.copy()
    for k in range(3):
        w = np.ones(len(A))
        for _ in range(12):
            q = [n for n, v in enumerate(noms) if not v.startswith("herbe")]; X[k, q] = nnls(A[:, q] * w[:, None], M[:, k] * w)[0]; e = np.log(np.maximum(A @ X[k], 1e-3) / M[:, k]); w = 1 / M[:, k] / np.maximum(np.abs(e), 0.05) ** 0.5
    for n, v in enumerate(noms):
        print(f"{v:17s} part {A[:, n].mean():.2f}   couleur / enrobé {X[:, n].round(3).tolist()}   sRVB {(_srvb(X[:, n] * _lin(np.array((0.50, 0.49, 0.47)) * 255)) / 255).round(3).tolist()}")
    e = np.log((A @ np.array(list(COUCHES.values()))) / M); print(f"{len(A)} cases ; écart type (log) entre la couleur lue et celle des matières seules, R V B : {np.median(np.abs(e), 0).round(3).tolist()}")


AIRES = ROOT / "data" / "reference" / "aires_et_pistes.json"
_FOND, _TERRE = np.array(COUCHES["fond"]), np.array(COUCHES["terre"])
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


def eclaircir_aires(f, xy, mesure):
    """Teinte des aires : la matière du jeu, teintée pour donner le rapport mesuré à la route. f (n, 3) modifié sur place ; mesure (n) : poids de la couleur lue sur les photos, gardée sous les arbres."""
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
        p = (mesure[b] if "rapport_a_la_route" not in e else np.zeros(len(b)))[:, None]; f[b] = f[b] * p + _srvb(_lin(REFERENCE) * k) * (1 - p); faites += 1
    return faites


def affiner(base, x93, y93):
    """Carte fine d'une dalle de terrain (29/12/2026). La carte du jeu n'a qu'un pixel tous les 1,34 m : une bande de gravier clair d'un mètre s'y noyait (sol clair rendu un tiers trop
    sombre au bord). base (n, m, 3) : la carte générale lue aux points x93, y93 ; près de la route, elle est remplacée par la couleur lue sur les photos, à la finesse demandée."""
    from scipy.spatial import cKDTree
    import plantes_du_bord as pb
    f = np.asarray(base, np.float32).copy(); axe = pk_releve._axe("final")["P"][::3, :2]; T = cKDTree(axe); p = 16; m = PRES_M[1] + 5.0; g = T.query(np.column_stack([x93[::p, ::p].ravel(), y93[::p, ::p].ravel()]), distance_upper_bound=m + 6.0)[0].reshape(x93[::p, ::p].shape)
    k = np.flatnonzero(np.repeat(np.repeat(np.isfinite(g), p, 0), p, 1)[:x93.shape[0], :x93.shape[1]].ravel())
    if not len(k):
        return f, 0
    r = f.reshape(-1, 3); xy = np.column_stack([x93.ravel(), y93.ravel()]); mesure = np.zeros(len(r), np.float32)
    for q in np.array_split(k, max(1, len(k) // 400000)):
        pk, t, d, _ = pb.au_bord(xy[q], pb.bords()); e, conf = carte_mesuree(xy[q, 0], xy[q, 1], pk, t, np.maximum(d, 0.0), fin=True); w = 1 - np.clip((d - PRES_M[0]) / (PRES_M[1] - PRES_M[0]), 0, 1); w = (w * w * (3 - 2 * w) * conf)[:, None]; r[q] = r[q] * (1 - w) + _srvb(_lin(REFERENCE) * e) * w; mesure[q] = w[:, 0]
    eclaircir_aires(r, xy, mesure); return np.clip(f, 0, 255), len(k)


def corriger(carte, x93, y93, bilan=None):
    """carte (n, m, 3), sRVB 0-255 à sa clarté finale ; x93, y93 (n, m). Renvoie la carte corrigée."""
    from scipy.spatial import cKDTree
    rng = np.random.default_rng(27); f = np.asarray(carte, np.float32).copy(); c = couvert(x93, y93)[..., None]; from scipy import ndimage as ndi
    g = ndi.gaussian_filter(rng.normal(size=x93.shape), 2.5); g /= g.std(); neutre = REFERENCE * (1 + 0.05 * np.clip(g, -2, 2))[..., None]; f = f * (1 - 0.85 * c) + neutre * 0.85 * c
    axe = pk_releve._axe("final"); xy = np.column_stack([x93.ravel(), y93.ravel()]); boite = (xy[:, 0] > axe["P"][:, 0].min() - 20) & (xy[:, 0] < axe["P"][:, 0].max() + 20) & (xy[:, 1] > axe["P"][:, 1].min() - 20) & (xy[:, 1] < axe["P"][:, 1].max() + 20)
    k = np.flatnonzero(boite); k = k[np.isfinite(cKDTree(axe["P"][::3, :2]).query(xy[k], distance_upper_bound=PRES_M[1] + 5.0)[0])]
    import plantes_du_bord as pb
    pk, t, d, _ = pb.au_bord(xy[k], pb.bords()); e, conf = carte_mesuree(xy[k, 0], xy[k, 1], pk, t, np.maximum(d, 0.0)); w = 1 - np.clip((d - PRES_M[0]) / (PRES_M[1] - PRES_M[0]), 0, 1); w = (w * w * (3 - 2 * w) * conf)[:, None]
    r = f.reshape(-1, 3); r[k] = r[k] * (1 - w) + _srvb(_lin(REFERENCE) * e) * w; mesure = np.zeros(len(r), np.float32); mesure[k] = w[:, 0]; e = e[w[:, 0] > 0.5]; cl = e @ np.array([0.2126, 0.7152, 0.0722])
    loin = cKDTree(axe["P"][::3, :2]).query(xy, distance_upper_bound=60.0)[0].reshape(x93.shape); a_, b_ = SOUS_BOIS["route_m"]; u = np.clip((np.where(np.isfinite(loin), loin, 60.0) - a_) / (b_ - a_), 0, 1); sb = (SOUS_BOIS["taux"] * u * u * (3 - 2 * u))[..., None] * c; f *= 1 - sb + sb * np.array(SOUS_BOIS["teinte"], np.float32)
    aires = eclaircir_aires(r, xy, mesure)
    if bilan is not None:
        bilan.update({"aires_eclaircies": aires, "part_sous_couvert": round(float(c.mean()), 3), "pixels_pres_de_la_route": int(len(k)), "clarte_5_50_95": np.percentile(cl, [5, 50, 95]).round(2).tolist(), "rouge_sur_bleu_5_50_95": np.percentile(e[:, 0] / e[:, 2], [5, 50, 95]).round(2).tolist()})
    return np.clip(f, 0, 255)


if __name__ == "__main__":
    if sys.argv[1:] == ["aires"]:
        mesurer_aires(); sys.exit()
    if sys.argv[1:] == ["couches"]:
        mesurer_couches(); sys.exit()
    import cv2
    X, Y = np.meshgrid(np.arange(919700, 922300, 1.6), np.arange(6256500, 6253300, -1.6)); b = {}; m = corriger(np.tile(REFERENCE * 0.9, X.shape + (1,)), X, Y, b); print(b); cv2.imwrite(sys.argv[1], m[..., ::-1].astype(np.uint8))
