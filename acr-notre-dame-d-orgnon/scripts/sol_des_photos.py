"""De quoi est fait le sol des bords, vu sur les photos 360° ? Herbe sèche, feuillage, litière ou pierre, à 25 cm près (28/12/2026)

    python scripts/sol_des_photos.py            # cloud seulement (il faut les photos), 45 min -> data/reference/sol_des_photos.npz
    python scripts/sol_des_photos.py ranger     # refait le rangement depuis la dernière lecture (15 s)
    python scripts/sol_des_photos.py couleur    # refait seulement la carte de couleur (un quart d'heure)
    python scripts/sol_des_photos.py reprendre  # après un déplacement des bords : ne relit que les colonnes qui ont bougé (quelques minutes)

Les relevés (bords_lus.py) décrivent le bord tous les 10 à 15 m ; ici, chaque point des bords (relief de roche_lidar.py, tous les 25 cm) est
regardé sur les photos les plus proches (12/09/2025), et rangé par sa teinte, une fois retirée la couleur de la lumière (soleil ou ombre,
jugée sur l'enrobé de la même photo) :
  vert : feuillage ; sec : herbe jaunie, debout ou couchée ; brun : feuilles mortes, aiguilles, terre ; le reste : gravier, roche, enrobé ;
  la marne et la terre claire ont la même teinte brune que la litière : elles en sont séparées par la couleur mesurée près de l'enrobé (_marne).
Résultat rangé en plan : colonnes de 25 cm le long de la route, cases de 25 cm depuis le bord de l'enrobé (10 m) ; parts de 0 à 100 ;
255 = caché ou vu trop en biais. Une troisième carte donne la vraie couleur du sol nu ou couvert de feuilles, divisée par celle de l'enrobé (29/12/2026,
couleur()) : même lumière pour toutes les photos (lumiere_photos.py), soleil et ombre séparés en chaque point, feuillage vert écarté. Sur les parois, trop raides pour un plan, une seconde carte suit les rangs de 25 cm de la roche. Utilisé par 15b (matières du sol) et 16 (touffes d'herbe), qui n'ont pas besoin des photos.
Photos : Région Sud, Panoramax, Etalab 2.0.
"""
from __future__ import annotations

import functools
import multiprocessing
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent)); sys.path.insert(0, str(Path(__file__).resolve().parent / "outils"))
import roche_lidar as rl  # noqa: E402

FICHIER = rl.REF / "sol_des_photos.npz"
RANGS, AVANCE, CASES, CASE = 56, 6.0, 40, 0.25      # rangs de 25 cm lus ; m de route de part et d'autre d'une photo ; cases en plan
RAPPORT = np.array([5.6, 4.5, 3.7])                  # enrobé au soleil / à l'ombre, mesuré sur toutes les photos (R, V, B)
CLASSES = ("vert", "sec", "brun", "clair")
LITIERE = ("feuilles_mortes", "aiguilles", "terre_brune")
MARNE = ((1.10, 1.60), (1.60, 1.25), (0.60, 0.95))   # un sol brun est de la marne ou de la terre claire, non de la litière, s'il est plus clair que l'enrobé voisin, ou peu coloré (rouge / bleu) sans être sombre
# herbe sèche « vue » là où il n'y en a pas : au pixel, le mélange de feuilles vertes et de feuilles mortes a la teinte de l'herbe jaunie (29/12/2026).
# Part lue, selon la part de vert, sur les 3,7 km de bords que l'œil a notés sans herbe
FAUSSE = ((0.0, 0.07, 0.15, 0.25, 0.35, 0.45, 0.55, 0.65, 0.75, 0.87, 1.0), (0.12, 0.24, 0.27, 0.29, 0.28, 0.25, 0.22, 0.18, 0.14, 0.09, 0.0))
COULEUR = (-2.2, 75.0)                                # logarithme (couleur du sol / enrobé) rangé en 0 à 254 : départ et pas
BRUT = Path("/home/user/donnees/journaux/sol_photos_brut.npz")                       # hors dépôt


@functools.lru_cache(maxsize=1)
def lire():
    """({côté: {classe: part 0-1 (colonnes de 25 cm, cases de 25 cm depuis le bord), nan = non vu}}, PK final de la première colonne) ; ou None."""
    if not FICHIER.exists():
        return None
    d = np.load(FICHIER); return {c: {k: np.where(d[f"{c}_{k}"] == 255, np.nan, d[f"{c}_{k}"] / 100.0).astype(np.float32) for k in CLASSES[:3]} for c in "gd"}, float(d["pk0"])


def couleur():
    """({côté: logarithme (colonnes de 50 cm, cases de 50 cm depuis le bord, 3) de la couleur du sol divisée par celle de l'enrobé, nan = non vu}, PK final de la première colonne) ; ou None."""
    d = np.load(FICHIER) if FICHIER.exists() else {}
    return ({c: np.where(d[f"{c}_couleur"] == 255, np.nan, d[f"{c}_couleur"] / COULEUR[1] + COULEUR[0]).astype(np.float32) for c in "gd"}, float(d["pk0"])) if "g_couleur" in d else None


def _marche(x, a, b):
    """0 sous a, 1 au-dessus de b, courbe douce entre les deux (a et b : nombres ou tableaux)."""
    t = np.clip((x - a) / (b - a), 0.0, 1.0); return t * t * (3.0 - 2.0 * t)


@functools.lru_cache(maxsize=2)
def _oeil(c, pk0, forme):
    """(herbe, litière) : ce que l'œil a noté sur les photos tous les 10 à 15 m (bords_lus.py), de 0 à 1 : herbe attendue à cet endroit, et feuilles mortes ou aiguilles.
    Au-delà de l'accotement lu, l'herbe se fait plus rare sous un couvert dense."""
    import bords_lus
    T = bords_lus.Bords(); e = T.t[c]; s = pk0 + CASE * np.arange(forme[0]); t = CASE * (np.arange(forme[1]) + 0.5); herbe, lit = np.char.startswith(e["sol"], "herbe"), np.isin(e["sol"], LITIERE); h2, l2 = np.char.startswith(e["sol2"], "herbe"), np.isin(e["sol2"], LITIERE)
    h = np.where(herbe, 1.0, np.where(lit, np.where(h2, 0.55, 0.10), np.where(h2, 0.70, 0.40))); l = np.where(lit, 1.0, 0.5 * l2); ombre = np.clip(np.maximum(e["couvert"], 0.8 * e["buis"]), 0, 1); i = lambda v: np.interp(s, T.pk, v)[:, None]  # noqa: E731
    loin = _marche(t[None] - np.maximum(i(e["larg"]), 0.8), -0.3, 0.9); h, l = i(h), i(l); return (h * (1 - loin) + loin * (0.5 * h + 0.5 * (1 - i(ombre)))).astype(np.float32), (l * (1 - 0.35 * loin)).astype(np.float32)


@functools.lru_cache(maxsize=1)
def cartes():
    """{côté: (confiance, herbe, litière)} : ce que vaut la lecture (0 : caché par un feuillage), part d'herbe, et part de litière dans le reste."""
    from scipy.ndimage import gaussian_filter
    L = lire(); out = {}
    if L is None:
        return None
    for c in "gd":
        ok = np.isfinite(L[0][c]["vert"]).astype(np.float32); n = gaussian_filter(ok, (1.0, 0.7)); V, H, B = (gaussian_filter(np.nan_to_num(L[0][c][k]), (1.0, 0.7)) / np.maximum(n, 1e-3) for k in CLASSES[:3])
        # sur un sol clair (marne, cailloux), des touffes sèches éparses laissent voir la pierre : il en faut deux fois plus pour faire une herbe continue
        ma = _marne(c, L[1], ok.shape); ho, lo = _oeil(c, L[1], ok.shape); H0, H = H, np.maximum(H - 1.15 * (1.0 - ho) * np.interp(V, *FAUSSE), 0.0); sol = np.maximum(1.0 - V, 0.15); lit = B * (1.0 - ma); out[c] = tuple(v.astype(np.float32) for v in (_marche(n, 0.2, 0.7) * _marche(1.0 - V, 0.15, 0.5), _marche(H / sol, 0.10 + 0.10 * ma, 0.45 + 0.45 * ma), np.maximum(lit / np.maximum(lit + np.maximum(1.0 - V - H0 - lit, 0.0), 0.02), 0.75 * lo)))
        out[c] = (out[c][0], np.maximum(out[c][1], _plancher(c, L[1], ok.shape) * (1.0 - 0.3 * ma)).astype(np.float32), out[c][2])
    return out, L[1]


def _plancher(c, pk0, forme):
    """Part d'herbe au moins : l'herbe rase à l'ombre d'un arbre a la teinte de la terre et la mesure au pixel la manque (ligne d'arrivée, côté droit).
    Là où l'accotement a été lu « herbe » à l'œil (bords_lus.py), il en reste au moins 60 %, à partir de 40 cm de l'enrobé et sur la largeur lue."""
    import bords_lus
    T = bords_lus.Bords(); s = pk0 + CASE * np.arange(forme[0]); t = CASE * (np.arange(forme[1]) + 0.5); h = np.array([q.startswith("herbe") for q in T.t[c]["sol"]], float); w = _marche(np.interp(s, T.pk, h), 0.35, 0.9)
    larg = np.maximum(np.interp(s, T.pk, T.t[c]["larg"]), 0.8); return 0.60 * w[:, None] * _marche(t, 0.12, 0.5)[None] * (1.0 - _marche(t[None] - larg[:, None], -0.3, 0.4))


def _marne(c, pk0, forme):
    """Part de marne ou de terre claire dans ce qui paraît brun, d'après la teinte mesurée à côté de l'enrobé (teinte_du_bord.csv, même lumière)."""
    import teinte_du_bord as tb
    pk, R = tb.lire()["gauche" if c == "g" else "droite"]; R = R[:, 1:]; Y = R @ rl.LUM; m = np.maximum(_marche(Y, *MARNE[0]), (1.0 - _marche(R[..., 0] / np.maximum(R[..., 2], 0.02), *MARNE[1][::-1])) * _marche(Y, *MARNE[2])); s = pk0 + CASE * np.arange(forme[0]); t = CASE * (np.arange(forme[1]) + 0.5); b = np.array([(a + z) / 2 for a, z in tb.BANDES[1:]])
    A = np.column_stack([np.interp(s, pk, m[:, j]) for j in range(m.shape[1])]); k = np.clip(np.searchsorted(b, t) - 1, 0, len(b) - 2); f = np.clip((t - b[k]) / (b[k + 1] - b[k]), 0, 1); return ((A[:, k] * (1 - f) + A[:, k + 1] * f) * (1.0 - 0.7 * _oeil(c, pk0, tuple(forme))[1])).astype(np.float32)


def au_point(pk, gauche, bord):
    """(confiance, herbe, litière) aux points donnés : PK final, côté gauche ou non, distance au bord de l'enrobé (m)."""
    from scipy.ndimage import map_coordinates
    K = cartes(); out = np.zeros((3, len(pk)), np.float32)
    if K is None:
        return out
    for c, m in (("g", np.asarray(gauche)), ("d", ~np.asarray(gauche))):
        x = np.stack([(np.asarray(pk)[m] - K[1]) / CASE, np.asarray(bord)[m] / CASE - 0.5])
        for j in range(3):
            out[j, m] = map_coordinates(K[0][c][j], x, order=1, mode="nearest")
    out[0] *= 1.0 - _marche(np.asarray(bord), CASES * CASE - 2.5, CASES * CASE - 0.25); return out


@functools.lru_cache(maxsize=1)
def _verts():
    from scipy.ndimage import gaussian_filter
    L = lire(); out = {}
    if L is None:
        return None
    for c in "gd":
        ok = np.isfinite(L[0][c]["vert"]).astype(np.float32); n = gaussian_filter(ok, (1.0, 0.7)); out[c] = (gaussian_filter(np.nan_to_num(L[0][c]["vert"]), (1.0, 0.7)) / np.maximum(n, 1e-3) * _marche(n, 0.2, 0.7)).astype(np.float32)
    return out, L[1]


def verdure_au_point(pk, gauche, bord):
    """Part du sol couverte de feuillage vert sur les photos (0 : rien, ou pas vu) aux points donnés. En septembre ce vert est celui des arbustes : l'herbe ne pousse qu'entre eux."""
    from scipy.ndimage import map_coordinates
    K = _verts(); out = np.zeros(len(pk), np.float32)
    if K is None:
        return out
    for c, m in (("g", np.asarray(gauche)), ("d", ~np.asarray(gauche))):
        out[m] = map_coordinates(K[0][c], np.stack([(np.asarray(pk)[m] - K[1]) / CASE, np.asarray(bord)[m] / CASE - 0.5]), order=1, mode="nearest")
    out *= 1.0 - _marche(np.asarray(bord), CASES * CASE - 2.5, CASES * CASE - 0.25); return out


def peindre(p, X, Y, lig, col, dist):
    """15b : remet à leur vraie place, sur les dix premiers mètres, l'herbe, la litière et la pierre des couches `p` (tableaux 2-D modifiés sur place).
    Les parts de chaque famille (herbe verte ou sèche, aiguilles ou terre, cailloux ou gravier) restent celles des relevés (bords_lus.py)."""
    import pk_releve
    pk, t = pk_releve.reperer(np.column_stack([X, Y])); w, h, l = au_point(pk, t < 0, np.maximum(dist, 0.05)); q = {k: p[k][lig, col] for k in ("aiguilles_de_pin", "herbe_haute", "herbe_seche", "terre", "cailloux")}
    fond = np.clip(1.0 - sum(q.values()), 0.0, 1.0); r = lambda a, b, d, n: (a + n * d) / (a + b + n)  # noqa: E731
    v = r(q["herbe_haute"], q["herbe_seche"], 0.66, 0.15); a = r(q["aiguilles_de_pin"], q["terre"], 0.80, 0.20); c = r(q["cailloux"], fond, 0.25, 0.25); neuf = {"herbe_haute": 0.92 * h * v, "herbe_seche": 0.92 * h * (1 - v), "aiguilles_de_pin": (1 - h) * l * a + 0.05 * h, "terre": (1 - h) * l * (1 - a) + 0.03 * h, "cailloux": (1 - h) * (1 - l) * c}
    for k in q:
        p[k][lig, col] = (q[k] * (1 - w) + neuf[k] * w).astype(np.float32)
    return w


def herbe_sur_roche():
    """16 : [(côté, colonnes, rangs, part d'herbe)] des mailles de 25 cm de paroi où les photos montrent de l'herbe."""
    if not FICHIER.exists():
        return []
    from scipy.ndimage import gaussian_filter
    d = np.load(FICHIER); out = []
    for c in "gd":
        A = d[f"roche_{c}_sec"]; ok = A < 255; n = gaussian_filter(ok.astype(np.float32), 0.7); s = gaussian_filter(np.where(ok, A / 100.0, 0.0), 0.7) / np.maximum(n, 1e-3); V = np.where(ok, d[f"roche_{c}_vert"] / 100.0, 0.0); ma = _marne(c, float(d["pk0"]), A.shape); h = _marche(s, 0.16 + 0.08 * ma, 0.50 + 0.35 * ma) * (1.0 - _marche(V, 0.5, 0.8)); i, k = np.nonzero(ok & (h > 0.03)); out.append((c, i, k, h[i, k]))
    return out


def litiere_de_paroi(c, pente):
    """(litière, terre) : parts (0-1) par maille de 25 cm d'une paroi ou d'un talus, là où les photos ne montrent pas la roche nue, étendues à ce
    que les buissons cachent. Les feuilles ne tiennent pas sur les pentes de plus de 70° : de la terre à cailloux. `pente` (n, rangs) en degrés."""
    from scipy.ndimage import gaussian_filter
    out = np.zeros(pente.shape, np.float32); d = np.load(FICHIER) if FICHIER.exists() else {}
    if f"roche_{c}_brun" not in d:
        return out, out
    n, k = min(len(out), d[f"roche_{c}_brun"].shape[0]), min(out.shape[1], RANGS); B, V, H = (d[f"roche_{c}_{q}"][:n, :k] for q in ("brun", "vert", "sec")); ok = B < 255; nu = np.where(ok, 1.0 - V / 100.0, 0.0).astype(np.float32); b = np.where(ok, np.minimum(B + 0.7 * H, 100.0) / 100.0, 0.0).astype(np.float32); num = den = 0
    for sig, poids in (((2.0, 1.5), 1.0), ((6.0, 4.0), 0.08), ((16.0, 10.0), 0.004)):          # la mesure la plus proche l'emporte
        num = num + poids * gaussian_filter(b * nu, sig); den = den + poids * gaussian_filter(nu, sig)
    out[:n, :k] = _marche(num / np.maximum(den, 1e-6), 0.38, 0.68) * (den > 1e-5); p = _marche(pente, 58.0, 72.0); return out * (1.0 - p), out * p


# --- lecture des photos ---------------------------------------------------------------------------------------
def lumiere(route):
    """Couleur de l'enrobé au soleil et à l'ombre d'une photo (linéaire), d'après 322 points de la chaussée."""
    l = np.log(np.maximum(route @ rl.LUM, 1e-4)); o = np.argsort(l); l = l[o]; k = np.arange(8, len(l) - 8); m = [abs(l[j:].mean() - l[:j].mean()) - 0.9 * (l[j:].std() + l[:j].std()) for j in k]; j = int(k[int(np.argmax(m))])
    if l[j:].mean() - l[:j].mean() > 0.75:
        return np.median(route[o[j:]], 0), np.median(route[o[:j]], 0)
    c = np.median(route, 0); return (c * RAPPORT, c) if c[2] / c[0] > 0.80 else (c, c / RAPPORT)


def classes(lin, S, O, pas=1.0):
    """(vert, sec, brun, clair), de 0 à 1, d'une image linéaire R, V, B ; `pas` : finesse de l'image (1 = 6 144 pixels de tour)."""
    import cv2
    from roche_photos import part_de_soleil
    l = np.log(np.maximum(lin @ rl.LUM.astype(np.float32), 1e-4)); ls, lo = np.log(S @ rl.LUM), np.log(O @ rl.LUM); w = part_de_soleil(cv2.GaussianBlur(l, (0, 0), 14.0 * pas), ls, lo)
    # couleurs telles quelles : à l'ombre, la lumière du ciel est plus bleue ; on y demande moins de saturation, et la litière y est moins rouge
    r, g, b = lin[..., 0], lin[..., 1], lin[..., 2]; mx, mn = lin.max(-1), lin.min(-1); d = np.maximum(mx - mn, 1e-9); sat = d / np.maximum(mx, 1e-6); m = lambda s, o: w * s + (1 - w) * o  # noqa: E731
    t = np.where(mx == r, (g - b) / d, np.where(mx == g, 2 + (b - r) / d, 4 + (r - g) / d)) * 60; c = lambda a, z0, z1: np.clip((a - z0) / (z1 - z0), 0, 1)  # noqa: E731
    vert = c(sat, 0.30, 0.45) * c(t, 44, 54) * (t < 190) * (mx < 0.6); sec = c(sat, m(0.42, 0.28), m(0.54, 0.40)) * c(t, m(31, 33), m(35, 37)) * (1 - vert) * (t < 60)
    brun = c(sat, m(0.34, 0.22), m(0.46, 0.34)) * c(-t, m(-33, -37), m(-28, -32)) * (t > -40) * (1 - vert) * (1 - sec); clair = np.clip(np.exp(l - w * ls - (1 - w) * lo) * float(rl.ENROBE @ rl.LUM), 0, 1)
    return tuple(v.astype(np.float32) for v in (vert, sec, brun, clair))


def image(id_, reduit=2):
    import cv2
    import photos360 as p3
    im = cv2.imread(str(p3.PHOTOS / "hd" / f"{id_}.jpg"), {2: cv2.IMREAD_REDUCED_COLOR_2, 4: cv2.IMREAD_REDUCED_COLOR_4}[reduit])[..., ::-1]; H, L = im.shape[:2]; im = im[int(H * 0.30):int(H * 0.80)]; lin = cv2.GaussianBlur(im, (0, 0), 0.8).astype(np.float32) / 255; return np.where(lin < 0.04045, lin / 12.92, ((lin + 0.055) / 1.055) ** 2.4).astype(np.float32), H, L, int(H * 0.30)


VOITURE = ((0, 45, 90, 135, 180), (-26, -30, -44, -34, -26))          # la voiture du relevé cache tout sous cette élévation, selon la direction (degrés)


@functools.lru_cache(maxsize=1)
def _lumieres():
    import lumiere_photos as lp
    return lp.lire_table()


def vraie_couleur(lin, id_, vert, L):
    """Image linéaire R, V, B (bande de la photo) -> (log de la couleur du sol divisée par celle de l'enrobé éclairé pareil) x poids, et poids.
    Au soleil ou à l'ombre ? La clarté le dit presque toujours ; pour une pierre blanche à l'ombre, c'est la couleur : aucun sol n'est plus bleu que l'enrobé."""
    import cv2
    import lumiere_photos as lp
    G, S0, O = _lumieres()[id_]; rel = lp.vraie(lin) - (lp.gain(G, (np.arange(L) + 0.5) / L * 360 - 180) + S0)[None]; l = np.log(np.exp(rel) @ rl.LUM.astype(np.float32))
    w = 1.0 / (1.0 + np.exp(-2.0 * np.clip((l - np.log(0.30)) / 0.35 + (rel[..., 0] - rel[..., 2] - np.log(1.15)) / 0.35, -8, 8))); w = cv2.GaussianBlur(w.astype(np.float32), (0, 0), 3.0)
    p = lp.fiable(lin) * (1.0 - vert) ** 2 * np.abs(2.0 * w - 1.0); rho = np.clip(rel - (1.0 - w)[..., None] * (O - S0).astype(np.float32), -3.5, 2.0); return cv2.GaussianBlur(np.dstack([rho * p[..., None], p]).astype(np.float32), (0, 0), 0.8)


def _teinte(a):
    """Une photo au quart de sa taille : couleur vraie du sol en chaque maille de 25 cm (cinq points par maille). Rend (côté, première colonne, couleur x poids et poids)."""
    import cv2
    import chaussee_photos as cp
    cv2.setNumThreads(1); i, lots = a; ids, q, C, _ = cp.poses(); lin, H, L, y0 = image(ids[i], 4); r, g, b = lin[..., 0], lin[..., 1], lin[..., 2]; mx = lin.max(-1); d = np.maximum(mx - lin.min(-1), 1e-6); t = np.where(mx == r, (g - b) / d, np.where(mx == g, 2 + (b - r) / d, 9)) * 60
    W = vraie_couleur(lin, ids[i], np.clip((d / np.maximum(mx, 1e-6) - 0.25) / 0.15, 0, 1) * np.clip((t - 42) / 10, 0, 1) * (t < 190), L); out = []
    for c, j0, X in lots:
        n, K = X.shape[:2]; az, el, D = (v.reshape(n, K) for v in cp.projeter(X.reshape(-1, 3), q[i], C[i])); e = X - C[i]; haut = np.degrees(np.arctan2(e[..., 2], np.hypot(e[..., 0], e[..., 1]))); avant = np.maximum.accumulate(np.concatenate([np.full((n, 1), -90.0), haut[:, :-1]], 1), axis=1)
        vu = np.isfinite(haut) & (haut > avant - 0.4) & (el > np.interp(np.abs(az), *VOITURE)) & (el < 34) & (np.abs(np.degrees(np.gradient(np.radians(haut), axis=1))) > 0.12); u, g_ = np.gradient(X, axis=1), np.gradient(X, axis=0) if n > 1 else np.zeros_like(X); u, g_ = (v / np.maximum(np.linalg.norm(v, axis=2, keepdims=True), 1e-6) for v in (u, g_)); m = 0
        for a_, b_ in ((0, 0), (-0.08, -0.08), (0.08, -0.08), (-0.08, 0.08), (0.08, 0.08)):
            az, el, _ = cp.projeter((X + a_ * g_ + b_ * u).reshape(-1, 3), q[i], C[i]); m = m + cv2.remap(W, ((az / 360 + 0.5) * L - 0.5).reshape(n, K).astype(np.float32), ((0.5 - el / 180) * H - 0.5 - y0).reshape(n, K).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE) / 5
        out.append((c, j0, np.nan_to_num(m) * (vu / np.maximum(D, 1.0) ** 2)[..., None].astype(np.float32)))
    return out


def lire_couleur():
    """Couleur vraie du sol sur toutes les photos, ajoutée à la dernière lecture (un quart d'heure)."""
    import chaussee_photos as cp
    import pk_releve
    t0 = time.time(); Z = dict(np.load(BRUT)); s = Z["s"]; sr = pk_releve.convertir(s, de="final", vers="releve"); _, _, _, sp = cp.poses(); J = []; K = {c: np.zeros((len(s), RANGS, 4), np.float32) for c in "gd"}
    for i in np.argsort(sp):
        j = np.flatnonzero(np.abs(sr - sp[i]) <= AVANCE)
        if len(j):
            J.append((int(i), [(c, int(j[0]), Z[f"P{c}"][j[0]:j[-1] + 1]) for c in "gd"]))
    with ProcessPoolExecutor(3, mp_context=multiprocessing.get_context("spawn")) as ex:
        for m, out in enumerate(ex.map(_teinte, J, chunksize=8)):
            for c, j0, k in out:
                K[c][j0:j0 + len(k)] += k
            if m % 200 == 199:
                print(f"{m + 1} photos, {time.time() - t0:.0f} s", flush=True)
    np.savez(BRUT, **{k: v for k, v in Z.items() if k not in ("Kg", "Kd")}, Kg=K["g"], Kd=K["d"]); print(f"couleur lue en {time.time() - t0:.0f} s", flush=True)


def _photo(a):
    import cv2
    import chaussee_photos as cp
    cv2.setNumThreads(1); i, lots = a; ids, q, C, sp = cp.poses(); lin, H, L, y0 = image(ids[i])

    def lire(im, az, el):
        return cv2.remap(im, ((az / 360 + 0.5) * L - 0.5).astype(np.float32), ((0.5 - el / 180) * H - 0.5 - y0).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    ds, t = np.meshgrid(np.concatenate([np.arange(-16, -4.9, 0.5), np.arange(5, 16.1, 0.5)]), np.arange(-1.5, 1.6, 0.5)); ss = sp[i] + ds.ravel(); x, y = cp.sur_axe(ss, t.ravel()); az, el, _ = cp.projeter(np.column_stack([x, y, cp.altitude(ss, t.ravel(), x, y)]), q[i], C[i])
    V = np.dstack(classes(lin, *lumiere(lire(lin, az[None], el[None])[0]))); V = [cv2.GaussianBlur(V, (0, 0), s) for s in (3.0, 6.0, 12.0)]; out = []
    for c, j0, X in lots:
        n, K = X.shape[:2]; az, el, D = cp.projeter(X.reshape(-1, 3), q[i], C[i]); az, el, D = (v.reshape(n, K) for v in (az, el, D)); d = X - C[i]; haut = np.degrees(np.arctan2(d[..., 2], np.hypot(d[..., 0], d[..., 1])))
        avant = np.maximum.accumulate(np.concatenate([np.full((n, 1), -90.0), haut[:, :-1]], 1), axis=1); vu = np.isfinite(haut) & (haut > avant - 0.4) & (el > np.interp(np.abs(az), *VOITURE)) & (el < 34); taille = np.degrees(np.gradient(np.radians(haut), axis=1)); vu &= np.abs(taille) > 0.12; k = np.where(D < 3.0, 2, np.where(D < 7.0, 1, 0)); v = np.zeros((n, K, 4), np.float32)
        for z in range(3):
            v = np.where((k == z)[..., None], lire(V[z], az, el), v)
        out.append((c, j0, np.where(vu[..., None], v, 0), (vu / np.maximum(D, 1.0) ** 2).astype(np.float32)))
    return out


def deja_lues(s, P):
    """Par côté : colonne de la lecture précédente au même endroit (bord à 16 cm près, même direction), ou -1 : à relire."""
    from scipy.spatial import cKDTree
    Z = np.load(BRUT); out = {}
    for c in "gd":
        A, B = Z[f"P{c}"], P[c][:, :RANGS]; d, j = cKDTree(A[:, 0, :2]).query(B[:, 0, :2]); ok = d < 0.16
        for r in (8, 20):
            ok &= np.linalg.norm(A[j, r] - B[:, r], axis=1) < 0.25 + 0.01 * r
        out[c] = np.where(ok, j, -1); print(c, f"colonnes reprises : {ok.mean():.2f}", flush=True)
    return Z, out


def main(reprise=False):
    import chaussee_photos as cp
    import pk_releve
    t0 = time.time(); s, P, _ = rl.relief(); print(f"relief : {time.time() - t0:.0f} s", flush=True); sr = pk_releve.convertir(s, de="final", vers="releve"); _, _, _, sp = cp.poses(); J = []
    Z, deja = deja_lues(s, P) if reprise else (None, {c: np.full(len(s), -1) for c in "gd"})
    for i in np.argsort(sp):
        lots = []
        for c in "gd":
            j = np.flatnonzero((sr >= sp[i] - AVANCE) & (sr <= sp[i] + AVANCE) & (deja[c] < 0))
            if len(j):
                lots.append((c, int(j[0]), P[c][j[0]:j[-1] + 1, :RANGS].astype(np.float64)))
        if lots:
            J.append((int(i), lots))
    print(f"{len(J)} photos à lire", flush=True)
    N = {c: np.zeros((len(s), RANGS, 4), np.float32) for c in "gd"}; D = {c: np.zeros((len(s), RANGS), np.float32) for c in "gd"}
    with ProcessPoolExecutor(3, mp_context=multiprocessing.get_context("spawn")) as ex:
        for m, r in enumerate(ex.map(_photo, J, chunksize=8)):
            for c, j0, v, w in r:
                e = np.s_[j0:j0 + len(v)]; N[c][e] += v * w[..., None]; D[c][e] += w
            if m % 200 == 199:
                print(f"{m + 1} photos, {time.time() - t0:.0f} s", flush=True)
    V = {c: (N[c] / np.maximum(D[c], 1e-9)[..., None]).astype(np.float16) for c in "gd"}
    for c in "gd":
        k = deja[c] >= 0
        if k.any():
            V[c][k], D[c][k] = Z[f"V{c}"][deja[c][k]], Z[f"D{c}"][deja[c][k]]
    np.savez(BRUT, s=s, **{f"P{c}": P[c][:, :RANGS].astype(np.float64) for c in "gd"}, **{f"V{c}": V[c] for c in "gd"}, **{f"D{c}": D[c].astype(np.float32) for c in "gd"}); lire_couleur(); ranger(); print(f"{time.time() - t0:.0f} s")


def ranger():
    """Des points lus aux deux cartes du dépôt : en plan pour le sol, par rang pour la roche."""
    Z = np.load(BRUT); s = Z["s"]; B = rl.rubans(); R, _ = rl.charger(); out = {}; oct_ = lambda v, ok: np.where(ok, np.clip(np.round(v * 25) * 4, 0, 100), 255).astype(np.uint8)  # noqa: E731
    for c in "gd":
        E, Nn = B[c]; P, V, D = Z[f"P{c}"], Z[f"V{c}"].astype(np.float32), Z[f"D{c}"]; u = ((P[..., :2] - E[:, None, :2]) * Nn[:, None]).sum(2); i, k = np.nonzero((D > 0) & (u >= 0) & (u < CASES * CASE)); q = (u[i, k] / CASE).astype(int); a, b = np.zeros((len(s), CASES, 4), np.float32), np.zeros((len(s), CASES), np.float32)
        np.add.at(a, (i, q), V[i, k] * D[i, k][:, None]); np.add.at(b, (i, q), D[i, k]); M = R[c][1]; m = np.zeros((len(s), RANGS), bool); n = min(RANGS, M.shape[1]); m[:, :n] = M[:len(s), :n]
        for j, nom in enumerate(CLASSES[:3]):
            v = out[f"{c}_{nom}"] = oct_(a[..., j] / np.maximum(b, 1e-9), b > 0); k = v < 255; print(c, f"{nom:5s} vus {k.mean():.2f} ; par mètre depuis le bord :", [round(float(v[:, z:z + 4][k[:, z:z + 4]].mean()) / 100, 2) for z in range(0, CASES, 4)])
        for j, nom in ((0, "vert"), (1, "sec"), (2, "brun")):
            out[f"roche_{c}_{nom}"] = v = oct_(V[..., j], m & (D > 0)); print(c, "sur la roche,", nom, round(float(v[v < 255].mean()) / 100, 2))
        if f"K{c}" in Z:                                                         # vraie couleur du sol, hors parois, en cases de 50 cm
            K = Z[f"K{c}"]; i, k = np.nonzero((K[..., 3] > 0) & (u >= 0) & (u < CASES * CASE) & ~m); a = np.zeros(((len(s) + 1) // 2, CASES // 2, 4), np.float32); np.add.at(a, (i // 2, (u[i, k] / (2 * CASE)).astype(int)), K[i, k])
            ok = a[..., 3] > 0.004; out[f"{c}_couleur"] = np.where(ok[..., None], np.clip(np.round((a[..., :3] / np.maximum(a[..., 3:], 1e-9) - COULEUR[0]) * COULEUR[1]), 0, 254), 255).astype(np.uint8); print(c, f"couleur connue sur {ok.mean():.2f} des cases ; médiane :", np.exp(np.median(a[ok][:, :3] / a[ok][:, 3:], 0)).round(2))
    np.savez_compressed(FICHIER, pk0=s[0], **out); print(f"{FICHIER.name} : {FICHIER.stat().st_size / 1e3:.0f} ko")


if __name__ == "__main__":
    if sys.argv[1:] == ["couleur"]:
        lire_couleur()
    ranger() if sys.argv[1:] in (["ranger"], ["couleur"]) else main(sys.argv[1:] == ["reprendre"])
