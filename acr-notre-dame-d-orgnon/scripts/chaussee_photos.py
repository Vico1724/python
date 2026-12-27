"""Vue de dessus de la chaussée tirée des photos 360° (27/12/2026).

L'orthophoto IGN ne voit pas la route sous les pins. Les photos 360°, elles, la voient tous les 5 m depuis 2 m de haut.
Avec leur orientation exacte (scripts/outils/orientation_photos360.py) et le relief LiDAR, on les redresse à plat le long
de l'axe : une bande continue, PK en abscisse, écart à l'axe en ordonnée (gauche en haut), 2 cm par pixel, sous les arbres
comme au soleil. On y lit les bords de l'enrobé, les réparations, les fissures, la terre et les aiguilles.

    python scripts/chaussee_photos.py bandes [pk0 pk1]     # toutes les bandes de 50 m, hors dépôt (5 min)
    python scripts/chaussee_photos.py planche <pk0> <pk1> [sortie]     # bande graduée, pour lecture

Images entières et bandes restent hors du dépôt (public). Mention des extraits : « Région Sud, Panoramax, Etalab 2.0 ».
"""
from __future__ import annotations

import csv
import functools
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent / "outils"))
import orientation_photos360 as ori  # noqa: E402
import photos360 as p  # noqa: E402
from acr_geo import OUT, REF  # noqa: E402

BANDES = p.PHOTOS / "bandes"
RES, DEMI, LONG = 0.02, 7.0, 50.0
AXE_RELEVE = REF / "axe_de_releve.csv"       # axe figé : les bandes gardent le même repère quand l'étape 07 est relancée
# Silhouette de la voiture dans l'image (identique sur toutes les photos) : azimut depuis le centre -> élévation du bord
VOITURE = np.array([[-180, -30.5], [-165, -32], [-150, -35], [-135, -41], [-120, -46], [-105, -48.5], [-90, -49], [-75, -47.5],
                    [-60, -44], [-46, -37.5], [-41, -31], [-28, -30], [-20, -27], [0, -26], [20, -27], [28, -30], [40, -31],
                    [46, -37.5], [60, -43.5], [75, -46.5], [90, -48], [105, -47], [120, -43.5], [135, -38.5], [150, -34],
                    [165, -31.5], [180, -30.5]])
MARGE_VOITURE = 3.0
PONTS = ((118.0, 143.0), (1908.0, 1929.0), (3148.0, 3176.0))


@functools.lru_cache(maxsize=1)
def axe():
    """Axe de relevé figé : pk, x, y, z (chaussée, ponts compris), dévers (pente vers la droite), normale à droite."""
    from scipy.ndimage import gaussian_filter1d
    if not AXE_RELEVE.exists():
        with open(OUT / "chaussee_precise.csv", encoding="utf-8") as f:
            L = list(csv.DictReader(f))
        a = np.array([[float(r[k]) for k in ("pk_m", "x_axe", "y_axe", "z_axe")] for r in L])
        a[:, 1:3] = gaussian_filter1d(a[:, 1:3], 3.0, axis=0, mode="nearest")
        with open(AXE_RELEVE, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f); w.writerow(["pk_m", "x_l93", "y_l93", "z_ngf"]); w.writerows(np.round(a, 3).tolist())
    with open(AXE_RELEVE, encoding="utf-8") as f:
        a = np.array([[float(v) for v in r] for r in list(csv.reader(f))[1:]])
    pk, x, y, z = a.T
    dx, dy = gaussian_filter1d(np.gradient(x), 2), gaussian_filter1d(np.gradient(y), 2); n = np.hypot(dx, dy)
    return pk, x, y, z, np.column_stack([dy / n, -dx / n])


def sur_axe(s, t):
    """(PK, écart à droite) -> x, y Lambert-93."""
    pk, x, y, _, nr = axe()
    s, t = np.broadcast_arrays(np.asarray(s, float), np.asarray(t, float))
    return (np.interp(s, pk, x) + t * np.interp(s, pk, nr[:, 0]), np.interp(s, pk, y) + t * np.interp(s, pk, nr[:, 1]))


@functools.lru_cache(maxsize=1)
def _mnt():
    return ori.relief()


def altitude(s, t, x, y):
    """Relief sous la bande ; sur les ponts, le tablier (droite entre les deux culées)."""
    pk, _, _, z, _ = axe()
    Z = _mnt()(x.ravel(), y.ravel()).reshape(x.shape)
    for a, b in PONTS:
        m = (s > a) & (s < b) & (np.abs(t) < 6)
        if m.any():
            Z = np.where(m, np.interp(s, pk, z), Z)
    return Z


@functools.lru_cache(maxsize=1)
def poses():
    """Orientation et position de chaque photo : dictionnaire id -> (angles rad, centre), et tableaux rangés par PK."""
    with open(ori.SORTIE, encoding="utf-8") as f:
        L = list(csv.DictReader(f))
    q = np.radians([[float(r[k]) for k in ("cap_l93_deg", "tangage_deg", "roulis_deg")] for r in L])
    C = np.array([[float(r[k]) for k in ("x_l93", "y_l93", "z_ngf")] for r in L])
    pk, x, y, _, _ = axe()
    s = np.array([pk[int(np.argmin((x - c[0]) ** 2 + (y - c[1]) ** 2))] for c in C])
    return [r["id"] for r in L], q, C, s


def projeter(P, q, C):
    """Points -> (azimut, élévation) en degrés dans l'image, distance horizontale."""
    d = (P - C) @ ori.matrices(q[None])[0].T
    return np.degrees(np.arctan2(d[:, 0], d[:, 1])), np.degrees(np.arctan2(d[:, 2], np.hypot(d[:, 0], d[:, 1]))), np.hypot(*(P - C)[:, :2].T)


def bande(pk0, pk1, res=RES, demi=DEMI, portee=13.0, gains=None):
    """Image redressée (RVB float32), et numéro de la photo dominante par pixel."""
    ids, q, C, sp = poses()
    ss = np.arange(pk0, pk1, res) + res / 2; tt = np.arange(-demi, demi, res) + res / 2
    # grille grossière (10 cm) pour les projections, interpolée ensuite : 25 fois moins de calcul
    g = 5
    sg = np.arange(pk0 - 2 * res * g, pk1 + 3 * res * g, res * g); tg = np.arange(-demi - 2 * res * g, demi + 3 * res * g, res * g)
    S, T = np.meshgrid(sg, tg)
    X, Y = sur_axe(S, T); Z = altitude(S, T, X, Y)
    P = np.column_stack([X.ravel(), Y.ravel(), Z.ravel()])
    # indices de la grille fine dans la grossière
    ii = ((ss - sg[0]) / (res * g)).astype(np.float32); jj = ((tt - tg[0]) / (res * g)).astype(np.float32)
    mi, mj = np.meshgrid(ii, jj)
    cand = np.flatnonzero((sp > pk0 - portee) & (sp < pk1 + portee))
    H, W = 6144, 12288
    som = np.zeros((len(tt), len(ss), 3), np.float32); poids = np.zeros((len(tt), len(ss)), np.float32)
    meilleur = np.full((len(tt), len(ss)), 1e3, np.float32); qui = np.full((len(tt), len(ss)), -1, np.int16)
    infos = []
    for k in cand:
        az, el, d = projeter(P, q[k], C[k])
        bord = np.interp(az, VOITURE[:, 0], VOITURE[:, 1]) + MARGE_VOITURE
        score = np.where((el > bord) & (d < portee) & (el < -8), d, 99.0).reshape(S.shape).astype(np.float32)
        infos.append((k, az.reshape(S.shape).astype(np.float32), el.reshape(S.shape).astype(np.float32), score))
    Sc = np.stack([i[3] for i in infos]); mini = Sc.min(0)
    for (k, az, el, score) in infos:
        w = np.where(score < 90, np.exp(-np.clip(score - mini, 0, 20) / 0.25), 0).astype(np.float32)
        if (w > 0.02).sum() == 0:
            continue
        J, I = np.nonzero(w > 0.02)
        j0, j1 = max(0, int((J.min() - jj[0]) * g) - g), min(len(tt), int((J.max() - jj[0]) * g) + 2 * g)
        i0, i1 = max(0, int((I.min() - ii[0]) * g) - g), min(len(ss), int((I.max() - ii[0]) * g) + 2 * g)
        if j1 <= j0 or i1 <= i0:
            continue
        a, b = mi[j0:j1, i0:i1], mj[j0:j1, i0:i1]
        f = lambda m: cv2.remap(m, a, b, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        # l'azimut se replie à ±180° : on interpole sinus et cosinus
        r = np.radians(az)
        A = np.degrees(np.arctan2(f(np.sin(r)), f(np.cos(r)))); E = f(el)
        im = p._ouvrir(str(p.PHOTOS / "hd" / f"{ids[k]}.jpg"))
        u = ((A / 360 + 0.5) * W - 0.5).astype(np.float32); v = ((0.5 - E / 180) * H - 0.5).astype(np.float32)
        px = cv2.remap(im, u, v, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP).astype(np.float32)
        if gains is not None:
            px *= gains[k]
        wf = f(w); wf[wf < 0.02] = 0
        som[j0:j1, i0:i1] += px * wf[..., None]; poids[j0:j1, i0:i1] += wf
        sf = f(score); m = sf < meilleur[j0:j1, i0:i1]
        meilleur[j0:j1, i0:i1][m] = sf[m]; qui[j0:j1, i0:i1][m] = k
    return som / np.maximum(poids, 1e-6)[..., None], qui


def _une(pk0):
    f = BANDES / f"pk_{pk0:+06.0f}.jpg"
    if not f.exists():
        cv2.setNumThreads(1)
        im, _ = bande(pk0, pk0 + LONG)
        cv2.imwrite(str(f), np.clip(im, 0, 255).astype(np.uint8)[:, :, ::-1], [cv2.IMWRITE_JPEG_QUALITY, 92])
    return pk0


def lire(pk0, pk1):
    """Bande RVB entre deux PK, assemblée depuis les fichiers de 50 m."""
    a0 = np.floor(pk0 / LONG) * LONG; out = []
    n = round(LONG / RES)
    while a0 < pk1:
        im = cv2.imread(str(BANDES / f"pk_{a0:+06.0f}.jpg"))
        im = np.zeros((round(2 * DEMI / RES), n, 3), np.uint8) if im is None else im[:, :, ::-1]          # au-delà des photos : noir
        i0, i1 = max(0, round((pk0 - a0) / RES)), min(n, round((pk1 - a0) / RES))
        out.append(im[:, i0:i1]); a0 += LONG
    return np.hstack(out)


def planche(pk0, pk1, sortie, demi=5.0, echelle=0.5, bords=None):
    """Bande graduée : traits verticaux tous les 5 m (PK), horizontaux tous les mètres (écart à l'axe, gauche en haut)."""
    im = lire(pk0, pk1); c = im.shape[0] // 2; h = round(demi / RES)
    im = im[c - h:c + h]
    im = cv2.resize(im, None, fx=echelle, fy=echelle, interpolation=cv2.INTER_AREA).copy(); m = echelle / RES
    if bords is not None:
        for t, coul in bords:
            pts = np.column_stack([(np.arange(len(t)) + 0.0) * m, (np.asarray(t) + demi) * m]).round().astype(np.int32)
            cv2.polylines(im, [pts], False, coul, 1, cv2.LINE_AA)
    for k in np.arange(np.ceil(pk0 / 5) * 5, pk1, 5):
        u = int((k - pk0) * m); cv2.line(im, (u, 0), (u, 6), (255, 255, 0), 1); cv2.line(im, (u, im.shape[0] - 6), (u, im.shape[0]), (255, 255, 0), 1)
        cv2.putText(im, f"{k:.0f}", (u + 2, 11), 0, 0.36, (255, 255, 0), 1, cv2.LINE_AA)
    for t in range(-int(demi) + 1, int(demi)):
        v = int((t + demi) * m)
        for u in range(0, im.shape[1], int(5 * m)):
            cv2.line(im, (u, v), (u + 5, v), (0, 255, 255), 1); cv2.putText(im, f"{t:+d}", (u + 7, v + 3), 0, 0.3, (0, 255, 255), 1, cv2.LINE_AA)
    cv2.imwrite(str(sortie), im[:, :, ::-1], [cv2.IMWRITE_JPEG_QUALITY, 90])
    return sortie


def feuille(pk0, sortie, bords=None, rangs=4, long=25.0, demi=3.6):
    """Feuille de lecture à pleine finesse (2 cm par pixel) : quatre rangs de 25 m, règle en mètres sur le côté."""
    L = []
    for k in np.arange(rangs) * long + pk0:
        im = lire(k, k + long); c = im.shape[0] // 2; h = round(demi / RES); im = im[c - h:c + h].copy()
        for u in range(0, im.shape[1], round(5 / RES)):
            cv2.line(im, (u, 0), (u, 9), (255, 255, 0), 1); cv2.line(im, (u, im.shape[0] - 9), (u, im.shape[0]), (255, 255, 0), 1)
            cv2.putText(im, f"{k + u * RES:.0f}", (u + 3, 13), 0, 0.42, (0, 0, 0), 3, cv2.LINE_AA); cv2.putText(im, f"{k + u * RES:.0f}", (u + 3, 13), 0, 0.42, (255, 255, 0), 1, cv2.LINE_AA)
        for m in range(-3, 4):
            v = round((m + demi) / RES); cv2.line(im, (0, v), (8, v), (0, 255, 255), 1); cv2.putText(im, f"{m:+d}", (10, v + 4), 0, 0.36, (0, 0, 0), 3, cv2.LINE_AA); cv2.putText(im, f"{m:+d}", (10, v + 4), 0, 0.36, (0, 255, 255), 1, cv2.LINE_AA)
        if bords is not None:
            S, E = bords; s = k + np.arange(im.shape[1]) * RES
            for q in (0, 1):
                y = (np.interp(s, S, E[:, q]) + demi) / RES
                for u in range(0, im.shape[1], 24):                              # pointillé : on voit l'enrobé dessous
                    cv2.circle(im, (u, int(y[u])), 1, (255, 40, 40), -1)
        L += [im, np.full((6, im.shape[1], 3), 255, np.uint8)]
    cv2.imwrite(str(sortie), np.vstack(L)[:, :, ::-1], [cv2.IMWRITE_JPEG_QUALITY, 88])
    return sortie


if __name__ == "__main__":
    a = sys.argv[1:]
    pk = axe()[0]
    if a[:1] == ["bandes"]:
        BANDES.mkdir(parents=True, exist_ok=True); t0 = time.time()
        d, f = (float(a[1]), float(a[2])) if len(a) > 2 else (pk[0], pk[-1])
        L = [k for k in np.arange(np.floor(d / LONG) * LONG, f, LONG)]
        with ProcessPoolExecutor(3) as ex:
            for k, _ in enumerate(ex.map(_une, L), 1):
                if k % 20 == 0:
                    print(f"{k}/{len(L)} bandes, {time.time() - t0:.0f} s", flush=True)
        print(f"FIN : {len(L)} bandes en {time.time() - t0:.0f} s")
    elif a[:1] == ["planche"]:
        print(planche(float(a[1]), float(a[2]), a[3] if len(a) > 3 else p.PHOTOS / f"planche_{a[1]}.jpg"))
