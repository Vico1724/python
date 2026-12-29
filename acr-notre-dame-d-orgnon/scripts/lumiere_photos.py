"""Une seule lumière pour toutes les photos 360° : gain de chaque photo dans chaque direction, mesuré sur le sol vu par ses voisines (29/12/2026).

L'appareil a cinq objectifs qui règlent chacun leur pose, et il écrase les clartés : le même talus sort trois fois plus sombre vu de côté que vu de l'avant. Mesurer la
lumière photo par photo sur l'enrobé laissait des plaques grises à côté de plaques roses sur les parois. Ici chaque point du sol, vu par une dizaine de photos, doit avoir
partout la même couleur : on en tire la courbe de l'appareil, le gain par direction, UN éclairement du soleil pour toute la route et la lumière d'ombre de chaque lieu.
Contrôle : neuf photos de la même paroi, d'accord à 0,15 près (en logarithme) au lieu de 0,5.

    python scripts/lumiere_photos.py lire       # couleurs de la route sur les 1 239 photos (hors du dépôt), trois à quatre minutes
    python scripts/lumiere_photos.py caler      # écrit data/reference/lumiere_photos.csv
"""
import csv
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SORTIE = ROOT / "data" / "reference" / "lumiere_photos.csv"
BRUT = Path("/home/user/donnees/journaux/lumiere_photos.npz")
PAS = 0.5; ROUTE = np.arange(-1.75, 1.76, 0.5); COTE = np.arange(2.5, 7.6, 0.5); T = np.concatenate([-COTE[::-1], ROUTE, COTE]); DS = np.arange(-20, 20.1, PAS)          # points lus : route et sol des deux côtés, même grille pour toutes les photos
LUM = np.array([0.2126, 0.7152, 0.0722])


def _photo(i):
    """Couleurs linéaires du sol vues par la photo i : (rang de grille du centre, (DS, T, 3), azimut dans la photo (DS, T))."""
    import cv2
    import chaussee_photos as cp
    import photos360 as p3
    cv2.setNumThreads(1); ids, q, C, sp = cp.poses(); im = cv2.imread(str(p3.PHOTOS / "hd" / f"{ids[i]}.jpg"), cv2.IMREAD_REDUCED_COLOR_4)[..., ::-1].astype(np.float32) / 255; im = np.where(im <= 0.04045, im / 12.92, ((im + 0.055) / 1.055) ** 2.4).astype(np.float32); pyr = [im]
    for _ in range(3):
        pyr.append(cv2.resize(pyr[-1], None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA))
    k0 = int(round(sp[i] / PAS)); ds, t = np.meshgrid(DS, T, indexing="ij"); ss = k0 * PAS + ds.ravel(); x, y = cp.sur_axe(ss, t.ravel()); P = np.column_stack([x, y, cp.altitude(ss, t.ravel(), x, y)])
    az, el, _ = cp.projeter(P, q[i], C[i]); D = np.linalg.norm(P - C[i], axis=1); niv = np.clip(np.round(np.log2(0.16 / (D * 2 * np.pi / im.shape[1]))), 0, 3).astype(int); r = np.zeros((len(P), 3), np.float32)
    for k in range(4):
        m = niv == k
        if m.any():
            h, w = pyr[k].shape[:2]; r[m] = cv2.remap(pyr[k], ((az[m] / 360 + 0.5) * w - 0.5).astype(np.float32)[None], ((0.5 - el[m] / 180) * h - 0.5).astype(np.float32)[None], cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)[0]
    r[np.hypot(P[:, 0] - C[i, 0], P[:, 1] - C[i, 1]) < 3.2] = 0; return i, k0, r.reshape(len(DS), len(T), 3), ((az + 180) % 360 - 180).reshape(len(DS), len(T))          # à moins de 3,2 m : la voiture


def lire(fils=3):
    import multiprocessing as mp
    import time
    from concurrent.futures import ProcessPoolExecutor

    import chaussee_photos as cp
    t = time.time(); n = len(cp.poses()[0]); K, V, A = np.zeros(n, int), np.zeros((n, len(DS), len(T), 3), np.float16), np.zeros((n, len(DS), len(T)), np.float16)
    with ProcessPoolExecutor(fils, mp_context=mp.get_context("spawn")) as ex:
        for i, k, v, a in ex.map(_photo, range(n), chunksize=8):
            K[i], V[i], A[i] = k, v, a
            if i % 200 == 199:
                print(i + 1, "photos,", round(time.time() - t), "s", flush=True)
    BRUT.parent.mkdir(parents=True, exist_ok=True); np.savez(BRUT, k=K, v=V, a=A); print("sol lu :", n, "photos en", round(time.time() - t), "s", flush=True)


# Courbe de l'appareil, mesurée sur les points de route vus par deux photos de poses différentes : valeur lue (linéaire sRVB) -> pente. Entre 0,06 et 0,25 l'image est
# fidèle ; au-dessus les clartés sont écrasées (0,9 lu vaut 1,8), au-dessous de 0,04 les noirs sont bouchés.
_LU = np.log(np.array([.0015, .01, .02, .03, .045, .06, .11, .18, .26, .34, .42, .50, .58, .66, .75, .85, .95, 1.0])); _PENTE = np.array([2.40, 2.40, 2.71, 2.96, 1.66, 1.23, 1.21, 1.07, 0.75, 0.61, 0.62, 0.73, 0.72, 0.78, 0.68, 0.41, 0.22, 0.17])
_X = np.linspace(np.log(.0015), 0, 2000); _i = 1 / np.interp(_X, _LU, _PENTE); _H = np.r_[0, np.cumsum((_i[1:] + _i[:-1]) / 2 * np.diff(_X))]; _H = (_H - np.interp(np.log(.1), _X, _H) + np.log(.1)).astype(np.float32)
BRULE = (0.90, 0.985)                               # au-delà, la photo est brûlée : la valeur ne veut plus rien dire


def vraie(lin):
    """Couleur lue (linéaire sRVB, 0 à 1) -> logarithme de la vraie clarté, à un gain par photo et par direction près. La courbe agit pour 3/8 sur chaque couleur et pour 5/8 sur la
    clarté d'ensemble : c'est le mélange qui rend à une même paroi le même rapport rouge / bleu, claire ou sombre."""
    lin = np.clip(np.asarray(lin, np.float32), 1.5e-3, 1.0); x = np.log(lin); y = np.log(lin @ LUM.astype(np.float32))[..., None]; return (0.375 * _courbe(x) + 0.625 * (x + _courbe(y) - y)).astype(np.float32)


def _courbe(x):
    k = (x - _X[0]) / (_X[1] - _X[0]); a = np.clip(k.astype(np.int32), 0, len(_X) - 2); f = (k - a).astype(np.float32); return _H[a] * (1 - f) + _H[a + 1] * f


def fiable(lin):
    """1 pour un pixel bien exposé, 0 pour un pixel brûlé."""
    return np.clip((BRULE[1] - lin.max(-1)) / (BRULE[1] - BRULE[0]), 0, 1).astype(np.float32)


def _niveau(v, brut):
    """Points de route (n, 3) en clarté commune, et leur clarté brute -> (niveau de l'enrobé au soleil, poids). Deux groupes nets, le clair plus rouge que le sombre : soleil et ombre
    mêlés. Un seul groupe : plein soleil si l'image est claire et chaude, ombre continue (forêt) si elle est sombre et bleue."""
    l = v @ LUM; t = v[:, 0] - v[:, 2]; s = np.sort(l); n = len(s); k = np.arange(int(.05 * n), int(.95 * n), max(1, n // 200)); cs = np.cumsum(s); var = [j * (n - j) * (cs[j - 1] / j - (cs[-1] - cs[j - 1]) / (n - j)) ** 2 for j in k]; b = l >= s[int(k[int(np.argmax(var))])]
    if np.median(l[b]) - np.median(l[~b]) > 1.0 and np.median(t[b]) - np.median(t[~b]) > 0.12:
        return np.median(l[b][l[b] > np.percentile(l[b], 30)]), 1.0
    if np.median(brut) > -0.9 and np.median(t) > 0.2:
        return np.median(l[l > np.percentile(l, 20)]), 0.5
    return (np.median(l) + ECART_OMBRE, 0.25) if np.median(brut) < -1.5 and np.median(t) < 0.25 else (0.0, 0.0)


ECART_OMBRE = 1.7                                   # à défaut de soleil dans les parages : l'enrobé à l'ombre est en gros cinq fois et demie plus sombre


def caler():
    """Gain de chaque photo dans chaque direction (36 secteurs de 10°), éclairement du soleil commun, lumière d'ombre du lieu."""
    from scipy.ndimage import gaussian_filter1d

    import chaussee_photos as cp
    d = np.load(BRUT); K, V, A = d["k"].astype(int), d["v"].astype(np.float32), d["a"].astype(np.float32); n = len(K); ids, _, _, sp = cp.poses(); Z = vraie(V); ok = (V.max(-1) < 0.93) & (V.min(-1) > 0.012); m = len(DS) // 2; lo = K.min() - m - 2; H = K.max() + m + 3 - lo; ix = K[:, None] - lo + np.arange(-m, m + 1)
    route = np.abs(T) < 2; av, ar = np.abs(A) < 28, np.abs(A) > 152; g = np.zeros((n, 2, 3)); hs = (np.arange(H) + lo) * PAS

    def carte():
        num, den = np.zeros((H, len(T), 3)), np.zeros((H, len(T)))
        for i in range(n):
            w = (ok[i] & (av[i] | ar[i])).astype(np.float32); num[ix[i]] += (Z[i] - np.where(av[i][..., None], g[i, 0], g[i, 1])) * w[..., None]; den[ix[i]] += w
        return np.where(den[..., None] > 0, num / np.maximum(den, 1)[..., None], np.nan)
    brut = carte() @ LUM
    for tour in range(14):                          # chaque objectif ramené à la carte commune ; la carte ramenée à un soleil constant le long de la route
        M = carte(); N = np.zeros((H // 10 + 1, 2))
        for k in range(len(N)):
            v, w = (x[max(0, 10 * k - 60):10 * k + 61, route] for x in (M, brut)); q = np.isfinite(v[..., 0])
            if q.sum() > 200:
                N[k] = _niveau(v[q], w[q])
        fn = gaussian_filter1d(N[:, 1], 5.0) + 1e-9; niv = gaussian_filter1d(N[:, 0] * N[:, 1], 5.0) / fn; S = np.median(N[N[:, 1] == 1, 0]); derive = np.interp(np.arange(H), np.arange(len(N)) * 10, niv - S); M = M - derive[:, None, None]; e_max = 0.0
        for i in range(n):
            e = Z[i] - M[ix[i]]
            for c, q in enumerate((av[i], ar[i])):
                q = q & ok[i] & np.isfinite(e[..., 0])
                if q.sum() > 40:
                    x = np.median(e[q], 0); y = x @ LUM; x = y + 0.85 * (x - y); e_max = max(e_max, abs(y - g[i, c] @ LUM)); g[i, c] = x                                                 # la balance des blancs bouge peu : teinte rappelée vers zéro
    v = M[:, route].reshape(-1, 3); v = v[np.isfinite(v[:, 0])]; t, l = v[:, 0] - v[:, 2], v @ LUM; S0 = np.median(v[np.abs(l - S) < 0.35], 0); P, poids = np.zeros((n, 36, 3)), np.zeros((n, 36))
    for i in range(n):                              # gain par direction : sol vu par cette photo contre la même place sur la carte commune
        e = Z[i] - M[ix[i]]; q = ok[i] & np.isfinite(e[..., 0]); s = ((A[i] + 180) % 360 // 10).astype(int) % 36
        for k in np.unique(s[q]):
            z = q & (s == k)
            if z.sum() >= 8:
                P[i, k] = np.median(e[z], 0); poids[i, k] = min(z.sum(), 40) / 40
    lisse = lambda x, sig: gaussian_filter1d(x, sig, axis=1, mode="wrap"); f = lisse(poids, 1.4); F = lisse(poids, 4.0); y = P @ LUM; Y = (lisse(y * poids, 1.4) + 0.05 * lisse(y * poids, 4.0) / np.maximum(F, 1e-6)) / (f + 0.05); G = Y[..., None] + 0.7 * lisse((P - y[..., None]) * poids[..., None], 4.0) / np.maximum(F, 1e-6)[..., None]
    O = np.full((n, 3), np.nan)                     # ombre du lieu : enrobé à l'ombre à moins de 15 m
    for i in range(n):
        v = M[max(0, K[i] - lo - 30):K[i] - lo + 31, route].reshape(-1, 3); v = v[np.isfinite(v[:, 0])]; v = v[((v - S0) @ LUM < -0.9) & (v[:, 0] - v[:, 2] < 0.30)]
        if len(v) > 60:
            O[i] = np.median(v, 0)
    r0 = np.nanmedian(O, 0); q = np.argsort(sp); c = np.isfinite(O[q, 0]).astype(float); x = gaussian_filter1d(np.nan_to_num(O[q]), 3.0, axis=0) + 0.05 * r0; O[q] = x / (gaussian_filter1d(c, 3.0) + 0.05)[:, None]
    print(f"photos calées : {n} ; dernier réglage {e_max:.3f} ; tranches au soleil {int((N[:, 1] == 1).sum())} sur {len(N)} ; dérive restante {np.std(niv[fn > 0.3] - S):.3f} ; gain par direction de {np.exp(np.percentile(Y, 5)):.2f} à {np.exp(np.percentile(Y, 95)):.2f}"); print("soleil", np.exp(S0).round(3), "ombre", np.exp(r0).round(3), "rapport", np.exp(S0 - r0).round(1), "; de", np.exp(np.percentile((S0 - O) @ LUM, 10)).round(1), "à", np.exp(np.percentile((S0 - O) @ LUM, 90)).round(1))
    with open(SORTIE, "w", encoding="utf-8", newline="") as h:
        w = csv.writer(h, lineterminator="\n"); w.writerow(["photo", "pk_releve_m", "ombre_r", "ombre_v", "ombre_b", "soleil_r", "soleil_v", "soleil_b", "teinte_r", "teinte_b", *(f"az{k * 10 - 175}" for k in range(36))])
        for i in q:
            c = np.median(G[i], 0); w.writerow([ids[i], f"{sp[i]:.1f}", *(f"{x:.3f}" for x in np.r_[O[i], S0, c[0] - c[1], c[2] - c[1]]), *(f"{x:.2f}" for x in Y[i])])


def lire_table():
    """{photo: (gain par direction (36, 3), soleil (3), ombre (3))}, en logarithmes : clarté commune = vraie(couleur lue) - gain ; soleil et ombre = enrobé éclairé par l'un et par l'autre."""
    S = {}
    for r in csv.DictReader(open(SORTIE, encoding="utf-8")):
        y = np.array([float(r[f"az{k * 10 - 175}"]) for k in range(36)]); t = np.array([float(r["teinte_r"]), 0.0, float(r["teinte_b"])]); t = t - t @ LUM; S[r["photo"]] = (y[:, None] + t, *(np.array([float(r[f"{a}_{c}"]) for c in "rvb"]) for a in ("soleil", "ombre")))
    return S


def gain(G, az):
    """Gain (…, 3) d'une photo dans la direction az (degrés, -180 à 180)."""
    x = ((np.asarray(az, np.float64) + 180) % 360 - 5) / 10; k = np.floor(x).astype(int); f = (x - k)[..., None]; return (G[k % 36] * (1 - f) + G[(k + 1) % 36] * f).astype(np.float32)


if __name__ == "__main__":
    if "lire" in sys.argv[1:]:
        lire(int(sys.argv[2]) if len(sys.argv) > 2 else 3)
    if "caler" in sys.argv[1:]:
        caler()
