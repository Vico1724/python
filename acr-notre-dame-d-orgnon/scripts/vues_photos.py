"""Vues droites (perspective) tirées des photos 360°, à la place exacte d'une caméra de rendu (27/12/2026).

    python scripts/vues_photos.py planche <pk0> <pk1> <pas> <sortie.jpg> [regard] [fov]    # vues légendées, 3 par rang

regard : avant, arriere, gauche, droite (dans le sens de la course). La même caméra (position, cap, inclinaison, angle) sert
au rendu Blender de la boucle photo / rendu : `camera(i, regard, ...)`. Images hors du dépôt ; mention des extraits :
« Région Sud, Panoramax, Etalab 2.0 ».
"""
from __future__ import annotations

import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent / "outils"))
import chaussee_photos as cp  # noqa: E402
import orientation_photos360 as ori  # noqa: E402
import photos360 as p  # noqa: E402

REGARDS = {"avant": 0.0, "droite": 90.0, "arriere": 180.0, "gauche": -90.0}


def pres(pk):
    """Rang de la photo prise au plus près de ce PK."""
    return int(np.abs(cp.poses()[3] - pk).argmin())


def cap_route(s, avance=12.0):
    """Cap Lambert (degrés, depuis le nord vers l'est) de la route dans le sens de la course, visé `avance` mètres plus loin."""
    pk, x, y, _, _ = cp.axe()
    a, b = [np.array([np.interp(v, pk, x), np.interp(v, pk, y)]) for v in (s, s + avance)]
    return float(np.degrees(np.arctan2(*(b - a))))


def camera(i, regard="avant", fov=90.0, largeur=1280, hauteur=720, elevation=-4.0, avance=12.0):
    """Caméra de la vue : position Lambert, cap et élévation (degrés), champ horizontal, taille."""
    ids, _, C, s = cp.poses()
    if regard in REGARDS:
        cap = cap_route(s[i], avance if regard == "avant" else 4.0) + REGARDS[regard]
    else:
        cap = float(regard)
    return {"photo": ids[i], "pk": round(float(s[i]), 1), "regard": regard, "position": [round(float(v), 3) for v in C[i]], "cap_deg": round(cap % 360, 3),
            "elevation_deg": elevation, "fov_deg": fov, "largeur": largeur, "hauteur": hauteur}


def viser(pk, t, z=0.4, recul=6.0, fov=45.0, largeur=960, hauteur=640):
    """Caméra braquée sur un point (PK, écart à l'axe de relevé, hauteur au-dessus du sol), depuis la photo prise `recul` mètres avant."""
    x, y = cp.sur_axe(np.array([float(pk)]), np.array([float(t)])); P = np.array([x[0], y[0], cp.altitude(np.array([float(pk)]), np.array([float(t)]), x, y)[0] + z])
    i = pres(pk - recul); c = camera(i, "avant", fov, largeur, hauteur); d = P - np.array(c["position"])
    c["cap_deg"] = round(float(np.degrees(np.arctan2(d[0], d[1]))) % 360, 3); c["elevation_deg"] = round(float(np.degrees(np.arctan2(d[2], np.hypot(d[0], d[1])))), 3)
    c["regard"] = f"vers PK {pk} t {t:+.1f}"
    return c


def base(c):
    """Axes droite, avant, haut de la caméra, en Lambert."""
    a, e = np.radians(c["cap_deg"]), np.radians(c["elevation_deg"])
    av = np.array([np.sin(a) * np.cos(e), np.cos(a) * np.cos(e), np.sin(e)]); dr = np.array([np.cos(a), -np.sin(a), 0.0])
    return dr, av, np.cross(dr, av)


_cache = {}


def _pano(nom, reduit):
    k = (nom, reduit)
    if k not in _cache:
        _cache.clear()
        _cache[k] = cv2.imread(str(p.PHOTOS / "hd" / f"{nom}.jpg"), {1: cv2.IMREAD_COLOR, 2: cv2.IMREAD_REDUCED_COLOR_2, 4: cv2.IMREAD_REDUCED_COLOR_4}[reduit])
    return _cache[k]


def image(c, i=None):
    """La photo vue par cette caméra (BGR uint8)."""
    ids, q, _, _ = cp.poses(); i = ids.index(c["photo"]) if i is None else i
    w, h = c["largeur"], c["hauteur"]; f = w / 2 / np.tan(np.radians(c["fov_deg"]) / 2)
    ppd = f * np.pi / 180; reduit = 4 if ppd < 7 else 2 if ppd < 15 else 1
    im = _pano(ids[i], reduit); hh, ww = im.shape[:2]
    u, v = np.meshgrid((np.arange(w) + 0.5 - w / 2) / f, (h / 2 - np.arange(h) - 0.5) / f); dr, av, ha = base(c)
    d = (u[..., None] * dr + av + v[..., None] * ha).reshape(-1, 3); d /= np.linalg.norm(d, axis=1)[:, None]
    d = d @ ori.matrices(q[i][None])[0].T
    x = ((np.arctan2(d[:, 0], d[:, 1]) / (2 * np.pi) + 0.5) * ww - 0.5).reshape(h, w).astype(np.float32)
    y = ((0.5 - np.arcsin(np.clip(d[:, 2], -1, 1)) / np.pi) * hh - 0.5).reshape(h, w).astype(np.float32)
    return cv2.remap(im, x, y, cv2.INTER_AREA if reduit == 1 else cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)


def pixels(c, P):
    """Points Lambert -> pixels de la vue et profondeur (NaN derrière la caméra)."""
    d = np.atleast_2d(P) - np.array(c["position"]); dr, av, ha = base(c); f = c["largeur"] / 2 / np.tan(np.radians(c["fov_deg"]) / 2)
    z = d @ av; z = np.where(z > 0.05, z, np.nan)
    return c["largeur"] / 2 + f * (d @ dr) / z - 0.5, c["hauteur"] / 2 - f * (d @ ha) / z - 0.5, z


def mosaique(cams, sortie, rang=3):
    """Plusieurs vues quelconques (même taille) sur une planche légendée."""
    L = []
    for c in cams:
        im = image(c); s = f"PK {c['pk']:.0f} {c['regard']}"
        cv2.rectangle(im, (0, 0), (14 + 14 * len(s), 34), (0, 0, 0), -1); cv2.putText(im, s, (8, 25), 0, 0.75, (0, 255, 255), 2, cv2.LINE_AA); L.append(im)
    while len(L) % rang:
        L.append(np.zeros_like(L[0]))
    cv2.imwrite(str(sortie), np.vstack([np.hstack(L[j:j + rang]) for j in range(0, len(L), rang)]), [cv2.IMWRITE_JPEG_QUALITY, 88])


def planche(pks, sortie, regard="avant", fov=90.0, rang=3, largeur=960, hauteur=600, elevation=-2.0):
    L, vus = [], set()
    for k in pks:
        i = pres(k)
        if i in vus:
            continue
        vus.add(i); c = camera(i, regard, fov, largeur, hauteur, elevation); im = image(c, i)
        cv2.rectangle(im, (0, 0), (230, 34), (0, 0, 0), -1); cv2.putText(im, f"PK {c['pk']:.0f} {regard}", (8, 25), 0, 0.8, (0, 255, 255), 2, cv2.LINE_AA); L.append(im)
    while len(L) % rang:
        L.append(np.zeros_like(L[0]))
    cv2.imwrite(str(sortie), np.vstack([np.hstack(L[j:j + rang]) for j in range(0, len(L), rang)]), [cv2.IMWRITE_JPEG_QUALITY, 86])
    return len(vus)


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["planche"]:
        n = planche(np.arange(float(a[1]), float(a[2]) + 1e-6, float(a[3])), a[4], a[5] if len(a) > 5 else "avant", float(a[6]) if len(a) > 6 else 90.0)
        print(f"{n} vues dans {a[4]}")
