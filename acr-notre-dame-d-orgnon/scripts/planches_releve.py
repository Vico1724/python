"""Planches de lecture des bords de route, tirées des photos 360° (27/12/2026).

Une planche par photo : le côté gauche en haut, le côté droit en bas (dans le sens de la course), en vue cylindrique remise
d'aplomb (150° de large). Une règle posée sur le relief LiDAR donne tout de suite le PK et la distance au bord de
l'enrobé : un trait tous les 5 m de PK, un point à 1, 2, 5 et 10 m du bord. Un pixel lu sur la planche se reconvertit en
position réelle (rayon de la photo coupé par le relief) avec `position()`.

    python scripts/planches_releve.py liste                     # photos retenues (une tous les 15 m, toutes aux points serrés)
    python scripts/planches_releve.py planches [pk0 pk1]        # hors dépôt, 4 processus, environ 3 min pour tout

Les planches restent hors du dépôt (public). Mention des extraits : « Région Sud, Panoramax, Etalab 2.0 ».
"""
from __future__ import annotations

import csv
import functools
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent / "outils"))
import chaussee_photos as cp  # noqa: E402
import orientation_photos360 as ori  # noqa: E402
import photos360 as p  # noqa: E402

PLANCHES = p.PHOTOS / "planches"
W, H = 12288, 6144
PPD = 10.4                                   # pixels par degré
LARGE, BAS, HAUT = 150.0, -40.0, 40.0        # champ (°) : largeur, élévations
LP, HP = round(LARGE * PPD), round((HAUT - BAS) * PPD)
TITRE = 22
# Zones où toutes les photos sont lues : épingles, ponts, départ, arrivée, stop (demande du directeur)
SERRE = ((-60, 40), (110, 150), (800, 860), (1900, 1980), (3140, 3185), (5220, 5270), (5700, 5880), (5990, 6170))


def retenues(pas=15.0):
    """Indices des photos à lire : une tous les `pas` mètres, toutes dans les zones SERRE."""
    _, _, _, s = cp.poses(); out = []; dernier = -1e9
    for i in np.argsort(s):
        if any(a <= s[i] <= b for a, b in SERRE) or s[i] - dernier >= pas - 1.5:
            out.append(int(i)); dernier = s[i]
    return out


@functools.lru_cache(maxsize=1)
def _bords():
    import bords_chaussee as bc
    f = bc.CACHE / ("fusion.npz" if (bc.CACHE / "fusion.npz").exists() else "lidar.npz")
    return bc.grille()[0], np.load(f)["E"]


def _cap_cote(i, cote):
    """Cap Lambert (rad) vers lequel regarde la vue : perpendiculaire à la route, à gauche ou à droite de la course."""
    pk, _, _, _, nr = cp.axe(); s = cp.poses()[3][i]
    n = np.array([np.interp(s, pk, nr[:, k]) for k in (0, 1)])
    if cote == "gauche":
        n = -n
    return np.arctan2(n[0], n[1])


def _rayons(i, cote, u, v):
    """Pixels de la vue (u, v ; origine en haut à gauche de la vue) -> directions Lambert unitaires."""
    az = _cap_cote(i, cote) + np.radians((np.asarray(u, float) + 0.5) / PPD - LARGE / 2)
    el = np.radians(HAUT - (np.asarray(v, float) + 0.5) / PPD)
    return np.stack([np.sin(az) * np.cos(el), np.cos(az) * np.cos(el), np.sin(el)], -1)


def _pixels(i, cote, P):
    """Points Lambert -> pixels de la vue (NaN hors champ)."""
    C = cp.poses()[2][i]; d = np.atleast_2d(P) - C
    az = np.degrees(np.arctan2(d[:, 0], d[:, 1]) - _cap_cote(i, cote)); az = (az + 540) % 360 - 180
    el = np.degrees(np.arctan2(d[:, 2], np.hypot(d[:, 0], d[:, 1])))
    u, v = (az + LARGE / 2) * PPD - 0.5, (HAUT - el) * PPD - 0.5
    ok = (np.abs(az) < LARGE / 2) & (el > BAS) & (el < HAUT)
    return np.where(ok, u, np.nan), np.where(ok, v, np.nan)


@functools.lru_cache(maxsize=1)
def _demi(nom):
    """Photo décodée à la moitié de sa taille : 17 pixels par degré, assez pour des planches à 10."""
    return cv2.imread(nom, cv2.IMREAD_REDUCED_COLOR_2)[:, :, ::-1]


def vue(i, cote):
    ids, q, C, _ = cp.poses(); im = _demi(str(p.PHOTOS / "hd" / f"{ids[i]}.jpg")); hh, ww = im.shape[:2]
    u, v = np.meshgrid(np.arange(LP), np.arange(HP))
    d = _rayons(i, cote, u.ravel(), v.ravel()) @ ori.matrices(q[i][None])[0].T
    lon, lat = np.arctan2(d[:, 0], d[:, 1]), np.arcsin(np.clip(d[:, 2], -1, 1))
    x = ((lon / (2 * np.pi) + 0.5) * ww - 0.5).reshape(HP, LP).astype(np.float32); y = ((0.5 - lat / np.pi) * hh - 0.5).reshape(HP, LP).astype(np.float32)
    s = sum(cv2.remap(im, x + a, y + b, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP).astype(np.uint16) for a, b in ((-0.4, -0.4), (0.4, -0.4), (-0.4, 0.4), (0.4, 0.4)))
    return (s // 4).astype(np.uint8)


def _sol(x, y):
    return cp._mnt()(np.atleast_1d(x), np.atleast_1d(y))


def regle(im, i, cote):
    """Trace la règle PK / distance au bord."""
    S, E = _bords(); s0 = cp.poses()[3][i]; sg = -1 if cote == "gauche" else 1; c = 0 if cote == "gauche" else 1
    dist = np.array([0, 0.5, 1, 1.5, 2, 3, 4, 5, 6, 8, 10])
    for k in np.arange(np.ceil((s0 - 30) / 5) * 5, s0 + 30, 5):
        e = abs(float(np.interp(k, S, E[:, c]))); x, y = cp.sur_axe(np.full(len(dist), k), sg * (e + dist)); z = cp.altitude(np.full(len(dist), k), sg * (e + dist), x, y)
        u, v = _pixels(i, cote, np.column_stack([x, y, z])); ok = np.isfinite(u)
        if not ok[0]:
            continue
        pts = np.column_stack([u, v])[ok].round().astype(np.int32)
        cv2.polylines(im, [pts], False, (255, 230, 0), 1, cv2.LINE_AA)
        for d, a, b in zip(dist, u, v):
            if np.isfinite(a) and d in (1, 2, 5, 10):
                cv2.circle(im, (int(a), int(b)), 3, (0, 255, 255) if d in (1, 2) else (255, 0, 255), -1, cv2.LINE_AA)
        a, b = int(u[0]), int(v[0])
        cv2.circle(im, (a, b), 3, (255, 40, 40), -1); cv2.putText(im, f"{k:.0f}", (a - 14, b + 17), 0, 0.46, (0, 0, 0), 3, cv2.LINE_AA)
        cv2.putText(im, f"{k:.0f}", (a - 14, b + 17), 0, 0.46, (255, 255, 0), 1, cv2.LINE_AA)
    # bord de l'enrobé, en rouge
    k = np.arange(s0 - 30, s0 + 30, 0.5); e = np.interp(k, S, E[:, c]); x, y = cp.sur_axe(k, e); u, v = _pixels(i, cote, np.column_stack([x, y, cp.altitude(k, e, x, y)]))
    for a, b in zip(np.column_stack([u, v])[:-1], np.column_stack([u, v])[1:]):
        if np.isfinite(a).all() and np.isfinite(b).all() and np.hypot(*(a - b)) < 60:
            cv2.line(im, tuple(a.round().astype(int).tolist()), tuple(b.round().astype(int).tolist()), (255, 40, 40), 1, cv2.LINE_AA)
    return im


def nom(i):
    ids, _, _, s = cp.poses()
    return f"pk{s[i]:+05.0f}_{ids[i][:8]}.jpg"


def planche(i, sans_regle=False):
    ids, _, _, s = cp.poses(); L = []
    for cote in ("gauche", "droite"):
        im = vue(i, cote)
        if not sans_regle:
            im = regle(im.copy(), i, cote)
        t = np.zeros((TITRE, LP, 3), np.uint8)
        cv2.putText(t, f"{'GAUCHE' if cote == 'gauche' else 'DROITE'} - photo {ids[i][:8]} prise au PK {s[i]:.1f} - "
                       f"les PK montent vers la {'droite' if cote == 'gauche' else 'gauche'} de la vue", (6, 16), 0, 0.5, (255, 255, 255), 1, cv2.LINE_AA)
        L += [t, im]
    return np.vstack(L)


def position(i, u, v, au_sol=True):
    """Pixel de la planche entière (deux vues) -> (cote, x, y, z du sol, distance horizontale) ; None si le rayon ne touche
    pas le relief à moins de 60 m."""
    cote = "gauche" if v < TITRE + HP else "droite"
    vv = v - TITRE - (0 if cote == "gauche" else TITRE + HP)
    d = _rayons(i, cote, u, vv).reshape(3); C = cp.poses()[2][i]
    h = np.arange(1.5, 60, 0.05) / max(np.hypot(d[0], d[1]), 1e-6); P = C + h[:, None] * d
    z = _sol(P[:, 0], P[:, 1]); k = np.flatnonzero(P[:, 2] <= z)
    if not len(k):
        return None
    k = k[0]
    return cote, float(P[k, 0]), float(P[k, 1]), float(z[k]), float(np.hypot(*(P[k] - C)[:2]))


def _une(i):
    cv2.setNumThreads(1); f = PLANCHES / nom(i)
    if not f.exists():
        cv2.imwrite(str(f), planche(i)[:, :, ::-1], [cv2.IMWRITE_JPEG_QUALITY, 86])
    return i


if __name__ == "__main__":
    a = sys.argv[1:]; R = retenues(); _, _, _, s = cp.poses()
    if a[:1] == ["liste"]:
        print(len(R), "photos retenues")
    elif a[:1] == ["planches"]:
        PLANCHES.mkdir(parents=True, exist_ok=True); t0 = time.time()
        if len(a) > 2:
            R = [i for i in R if float(a[1]) <= s[i] < float(a[2])]
        with ProcessPoolExecutor(4) as ex:
            for k, _ in enumerate(ex.map(_une, R, chunksize=4), 1):
                if k % 100 == 0:
                    print(f"{k}/{len(R)} planches, {time.time() - t0:.0f} s", flush=True)
        print(f"FIN : {len(R)} planches en {time.time() - t0:.0f} s")
