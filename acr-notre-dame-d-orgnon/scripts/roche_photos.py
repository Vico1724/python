"""Texture des parois lue sur les photos 360° : vraies fissures, vraie couleur, à 1,25 cm près (27/12/2026).

    python scripts/roche_photos.py           # cloud seulement (il faut les photos), 20 min -> data/reference/textures_projet/roche_photo_*.webp
    python scripts/roche_photos.py couleur   # refait seulement les réglages de couleur, depuis la dernière lecture (1 min)

Suite de roche_lidar.py (relief). Chaque point d'une paroi est vu par plusieurs photos, prises tous les 5 m : on garde celle qui le voit
de plus près, bien en face et sans buisson devant. L'éclairage du jour (soleil ou ombre, jugé sur l'enrobé de la même photo) est retiré ;
le feuillage qui reste est remplacé par le grain d'une roche libre (Poly Haven, CC0) à la couleur voisine.
Une seule photo par plage d'un à deux mètres, raccords étroits : en mêler plusieurs partout rendait la roche floue.
Résultat : des images de roche déroulée, rangées comme les planches de paquet_roche.py.
Extraits de « Région Sud, Panoramax, Etalab 2.0 ».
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
import paquet_roche as pr  # noqa: E402
import roche_lidar as rl  # noqa: E402

VUES, TEXEL, LARGE = 4, 0.0125, 8                  # photos essayées par point ; m par pixel ; colonnes de 25 cm calculées en plus de chaque côté
U, DEMI = 0.025 / TEXEL, round(TEXEL / pr.RES)      # les lissages sont réglés pour des pixels de 2,5 cm ; pixels de la planche finale par pixel lu
LUM = rl.LUM.astype(np.float32)
_v = np.arange(256, dtype=np.float32) / 255; LINEAIRE = np.where(_v <= 0.04045, _v / 12.92, ((_v + 0.055) / 1.055) ** 2.4).astype(np.float32)          # sRVB 8 bits -> lumière


def vegetal(lin):
    """Feuillage (0 à 1) d'après la teinte ; le ciel, vif et bleu, compte aussi comme un écran."""
    mx, mn = lin.max(-1), np.maximum(lin.min(-1), 1e-6); r, g, b = lin[..., 0], lin[..., 1], lin[..., 2]; e = np.maximum(mx - mn, 1e-9); sat = e / np.maximum(mx, 1e-6)
    t = np.where(mx == r, (g - b) / e, np.where(mx == g, 2 + (b - r) / e, 4 + (r - g) / e)) * 60 % 360
    v = np.clip((sat - 0.36) / 0.12, 0, 1) * np.clip((t - 46) / 8, 0, 1) * (t < 190); return np.maximum(v, ((b > 0.55) & (b > 1.12 * r))).astype(np.float32)


def part_de_soleil(l, ls, lo):
    return 1 / (1 + np.exp(-(l - (0.55 * ls + 0.45 * lo + 0.12)) / 0.30))


# Une paroi tournée vers le soleil (243°, 31° de haut) reçoit jusqu'à 1,9 fois la lumière directe de la route, une paroi rasante bien moins :
# sans cette correction, tous les talus de gauche sortaient deux fois trop clairs.
_az, _el = np.radians(243.0), np.radians(31.0); VERS_SOLEIL = np.array([np.sin(_az) * np.cos(_el), np.cos(_az) * np.cos(_el), np.sin(_el)])


def orientation(P0):
    """Ruban (colonnes, rangs, 3) -> lumière directe reçue par rapport à la route (0 à 1,94) et part de ciel vue, au relief lissé à 40 cm."""
    from scipy.ndimage import gaussian_filter
    ok = np.ones(P0.shape[:2], bool); pas = np.maximum(np.linalg.norm(np.gradient(P0, axis=0), axis=2), np.linalg.norm(np.gradient(P0, axis=1), axis=2)); ok &= pas < 1.5; G = [np.gradient(P0, axis=k) for k in (0, 1)]
    N = np.cross(G[0], G[1]); N /= np.maximum(np.linalg.norm(N, axis=2), 1e-9)[..., None]; N *= np.where(N[..., 2:] < 0, -1.0, 1.0); f = gaussian_filter(ok.astype(np.float64), 1.6); N = np.stack([gaussian_filter(N[..., k] * ok, 1.6) for k in range(3)], -1)
    N /= np.maximum(np.linalg.norm(N, axis=2), 1e-6)[..., None]; d = np.clip(N @ VERS_SOLEIL, 0, None) / VERS_SOLEIL[2]; plat = f < 0.05
    return np.where(plat, 1.0, d).astype(np.float32), np.where(plat, 1.0, 0.80 + 0.20 * N[..., 2]).astype(np.float32)


# --- choix des photos, tous les 12,5 cm -----------------------------------------------------------------------
def choisir(P, M):
    """Par côté : {photo: (colonne 0, rang 0, poids)} (mailles de 12,5 cm), et éclairage de l'enrobé de chaque photo."""
    import chaussee_photos as cp
    from scipy.ndimage import gaussian_filter
    from scipy.spatial import cKDTree
    ids, q, C, sp = cp.poses(); G = {}; J = {}
    for c in "gd":
        F = rl.fin2(P[c]); D = rl.fines(M[c]); N = np.cross(np.gradient(F, axis=0), np.gradient(F, axis=1)); N /= np.maximum(np.linalg.norm(N, axis=2), 1e-9)[..., None]; N *= np.sign(N[..., 2:] + 1e-9); k = np.flatnonzero(D.ravel()); X, NN = F.reshape(-1, 3)[k], N.reshape(-1, 3)[k]
        v = cKDTree(C[:, :2]).query(X[:, :2], k=8)[1]; r = C[v] - X[:, None]; L = np.linalg.norm(r, axis=2); co = np.einsum("ijk,ik->ij", r, NN) / L; note = np.log(np.clip(co, 0.02, 1) ** 0.7 / np.maximum(L, 2.5)); o = np.argsort(-note, 1)[:, :VUES]
        G[c] = {"k": k, "forme": D.shape, "X": X, "qui": np.take_along_axis(v, o, 1), "note": np.take_along_axis(note, o, 1), "cos": np.take_along_axis(co, o, 1)}
        for i in np.unique(G[c]["qui"]):
            J.setdefault(int(i), {})[c] = np.nonzero(G[c]["qui"] == i)
    lin = {c: np.zeros(G[c]["qui"].shape + (3,), np.float32) for c in "gd"}; route = {}
    with ProcessPoolExecutor(3, mp_context=multiprocessing.get_context("spawn")) as ex:
        for i, val, ro in ex.map(rl._photo, [(i, np.vstack([G[c]["X"][j[c][0]] for c in j])) for i, j in J.items()], chunksize=4):
            a = 0; route[i] = ro
            for c, (e, m) in J[i].items():
                lin[c][e, m] = val[a:a + len(e)]; a += len(e)
    ph = np.array(sorted(route)); S, O, rap = rl.lumieres(ph, np.array([route[i] for i in ph])); W = {}
    for c in "gd":
        g = G[c]; forme = g["forme"]; n = len(g["k"]); ix = np.searchsorted(ph, g["qui"]); Sl, Ol = (np.maximum(v @ rl.LUM, 1e-5) for v in (S, O)); dd, ci = (rl.fin2(A[..., None])[..., 0].ravel()[g["k"]][:, None] for A in orientation(P[c])); l = np.log(np.maximum(lin[c] @ rl.LUM, 1e-5)); vert = vegetal(lin[c]); lig, col = np.divmod(g["k"], forme[1])

        def par_photo(val, sig):
            """Lisse une valeur (n, VUES) dans l'image de chaque photo."""
            R = np.zeros_like(val, np.float32)
            for i, j in J.items():
                if c in j:
                    e, m = j[c]; a, b = lig[e], col[e]; a0, b0 = a.min(), b.min(); A, B = np.zeros((2, a.max() - a0 + 1, b.max() - b0 + 1), np.float32); A[a - a0, b - b0] = val[e, m]; B[a - a0, b - b0] = 1; R[e, m] = (gaussian_filter(A, sig) / np.maximum(gaussian_filter(B, sig), 1e-6))[a - a0, b - b0]
            return R
        w = part_de_soleil(par_photo(l, 4.0), np.log(Sl)[ix], np.log(Ol)[ix]) * pr.lisse(dd, 0.02, 0.15); la = l - (w * np.log((Sl - Ol)[ix] * np.clip(dd, 0.45, 1.95) + Ol[ix] * ci) + (1 - w) * np.log(Ol[ix] * ci)); vs = par_photo(vert, 1.5); med = np.nanmedian(np.where(vs > 0.4, np.nan, la) if n else la, axis=1, keepdims=True); med = np.where(np.isnan(med), np.median(la, 1, keepdims=True), med)
        score = par_photo(g["note"] - 0.7 * np.clip(np.abs(la - med), 0, 1.5) - 1.2 * (1 - pr.lisse(g["cos"], 0.10, 0.40)), 5.0) - 2.2 * vs; mieux = np.zeros_like(score); mieux[np.arange(n), score.argmax(1)] = 1.0; W[c] = {}
        for i, j in J.items():
            if c in j:
                e, m = j[c]; a, b = lig[e], col[e]; a0, b0 = a.min(), b.min(); A, B = np.zeros((2, a.max() - a0 + 1, b.max() - b0 + 1), np.float32); A[a - a0, b - b0] = mieux[e, m]; B[a - a0, b - b0] = pr.lisse(g["cos"][e, m], 0.10, 0.34); W[c][i] = (int(a0), int(b0), ((gaussian_filter(A, 0.9) ** 2 + 0.003 * np.exp(-2 * vs.mean())) * B).astype(np.float32))
    return W, {int(i): (S[k], O[k]) for k, i in enumerate(ph)}, rap


# --- lecture fine ---------------------------------------------------------------------------------------------
@functools.lru_cache(maxsize=3)
def _pyramide(i):
    import cv2
    import chaussee_photos as cp
    import photos360 as p3
    im = cv2.imread(str(p3.PHOTOS / "hd" / f"{cp.poses()[0][i]}.jpg"), cv2.IMREAD_REDUCED_COLOR_2 if TEXEL < 0.02 else cv2.IMREAD_REDUCED_COLOR_4)[..., ::-1].copy(); pyr = [im]                 # en 8 bits : quatre fois moins de mémoire
    for _ in range(2):
        pyr.append(cv2.resize(pyr[-1], None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA))
    return pyr


def _morceau(a):
    """Un morceau de paroi : logarithme de la couleur sans éclairage (h, l, 3) et part vue sans feuillage, à 2,5 cm."""
    import cv2
    import chaussee_photos as cp
    cv2.setNumThreads(1); n, P0, base, (i0, i1, k0, k1), vues = a; ids, q, C, sp = cp.poses(); m = round(rl.PAS / TEXEL); g = pr.MARGE // DEMI; w, h = (i1 - i0) * m + 2 * g, (k1 - k0) * m + 2 * g; col, rang = np.meshgrid(i0 + (np.arange(w) + 0.5 - g) / m, k0 + (h - np.arange(h) - 0.5 - g) / m)
    X = cv2.remap(P0, rang.astype(np.float32), (col - base[1]).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE).astype(np.float64) + base[0]; num, den = np.zeros((h, w, 3), np.float32), np.zeros((h, w), np.float32); dd, ci = (cv2.remap(A, rang.astype(np.float32), (col - base[1]).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE) for A in orientation(P0.astype(np.float64))); fl = lambda A, s: cv2.GaussianBlur(A, (0, 0), s, borderType=cv2.BORDER_REPLICATE)  # noqa: E731
    for i, (a0, b0, W, S, O) in vues.items():
        we = cv2.remap(W, (rang * 2 - b0).astype(np.float32), (col * 2 - a0).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT); ok = we > 1e-4
        if ok.sum() < 50:
            continue
        pyr = _pyramide(i); az, el, _ = cp.projeter(X[ok], q[i], C[i]); D = np.linalg.norm(X[ok] - C[i], axis=1); niv = np.clip(np.round(np.log2(TEXEL / (D * 2 * np.pi / pyr[0].shape[1]))), 0, 2).astype(int); lin = np.zeros((len(D), 3), np.float32)
        for k in range(3):
            for z in range(0, len(D), 30000):
                s = slice(z, z + 30000); u = niv[s] == k
                if u.any():
                    H, Lg = pyr[k].shape[:2]; lin[s][u] = LINEAIRE[cv2.remap(pyr[k], ((az[s][u] / 360 + 0.5) * Lg - 0.5).astype(np.float32)[None], ((0.5 - el[s][u] / 180) * H - 0.5).astype(np.float32)[None], cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)[0]]
        l = np.zeros((h, w), np.float32); l[ok] = np.log(np.maximum(lin @ LUM, 1e-5)); f = ok.astype(np.float32); lm = (fl(l * f, 20 * U) / np.maximum(fl(f, 20 * U), 1e-4))[ok]; e1, e2 = dd[ok], ci[ok][:, None]; so = (part_de_soleil(lm, np.log(max(S @ rl.LUM, 1e-5)), np.log(max(O @ rl.LUM, 1e-5))) * pr.lisse(e1, 0.02, 0.15))[:, None]; S, O = np.maximum(S, 1e-5), np.maximum(O, 1e-5)
        la = np.log(np.maximum(lin, 1e-4)) - (so * np.log(np.maximum(S - O, 0) * np.clip(e1, 0.45, 1.95)[:, None] + O * e2) + (1 - so) * np.log(O * e2)) + np.log(rl.ENROBE); v = np.zeros((h, w), np.float32); v[ok] = vegetal(lin); p = (we * (1 - pr.lisse(fl(v, 2.0 * U), 0.15, 0.5)))[ok]; num[ok] += (la * p[:, None]).astype(np.float32); den[ok] += p.astype(np.float32)
    return n, (num / np.maximum(den, 1e-9)[..., None]).astype(np.float32), den


def main():
    import cv2
    from PIL import Image
    t0 = time.time(); s, P, M = rl.relief(); R = {c: (P[c], M[c], None) for c in "gd"}; L = pr.morceaux(R); place, pages = pr.ranger(L); print(f"relief : {time.time() - t0:.0f} s, {len(L)} morceaux, {pages} planches", flush=True)
    W, E, rap = choisir(P, M); print(f"photos choisies : {len(E)}, soleil / ombre {rap.round(1)}, {time.time() - t0:.0f} s", flush=True); J = []
    for n, (c, i0, i1, k0, k1, g) in enumerate(L):
        e0, e1 = max(0, i0 - LARGE), min(P[c].shape[0] - 1, i1 + LARGE); b0 = P[c][i0, (k0 + k1) // 2].copy(); vues = {i: (a0, r0, w, *E[i]) for i, (a0, r0, w) in W[c].items() if a0 <= 2 * e1 and a0 + w.shape[0] > 2 * e0}
        J.append((n, (P[c][e0:e1 + 1] - b0).astype(np.float32), (b0, e0), (e0, e1, k0, k1), vues))
    with ProcessPoolExecutor(3, mp_context=multiprocessing.get_context("spawn")) as ex:
        F = {n: (la, den) for n, la, den in ex.map(_morceau, J, chunksize=3)}
    print(f"couleurs lues : {time.time() - t0:.0f} s", flush=True); np.savez("/home/user/donnees/journaux/roche_photos_brut.npz", **{f"la{n}": v[0].astype(np.float16) for n, v in F.items()}, **{f"d{n}": v[1].astype(np.float16) for n, v in F.items()}); finir(P, M, L, place, pages, F); print(f"planches écrites : {time.time() - t0:.0f} s")


def finir(P, M, L, place, pages, F):
    """Niveau de couleur le long de la route, contraste borné, trous de feuillage comblés, planches écrites."""
    import cv2
    from PIL import Image
    from scipy.ndimage import gaussian_filter
    m, g = round(rl.PAS / TEXEL), pr.MARGE // DEMI; COTE = pr.PAGE // DEMI; W, _ = pr.genres(P, M); NIV = {}
    for c in "gd":                                 # clarté et teinte moyennes à 5 m près, sur les seuls points vus
        n, K = P[c].shape[0], rl.RANGS; A, B = np.zeros((n, K, 4), np.float32), np.zeros((n, K), np.float32)
        for q, (cc, i0, i1, k0, k1, _) in enumerate(L):
            if cc == c:
                la, den = F[q]; e0 = max(0, i0 - LARGE); ok = (den > 0.002).astype(np.float32)[..., None]; r = lambda X: cv2.resize(X[g:-g, g:-g], ((X.shape[1] - 2 * g) // m, (X.shape[0] - 2 * g) // m), interpolation=cv2.INTER_AREA)[::-1].transpose(1, 0, 2)  # noqa: E731
                l = (la @ LUM)[..., None]; v = r(np.concatenate([l * ok, (la - l) * ok, ok], -1)); a = i0 - e0; A[i0:i1, k0:k1] += v[a:a + i1 - i0, :, :4]; B[i0:i1, k0:k1] += v[a:a + i1 - i0, :, 4]
        f = gaussian_filter(B, 20.0); NIV[c] = np.stack([gaussian_filter(A[..., k], 20.0) for k in range(4)], -1) / np.maximum(f, 1e-4)[..., None]; NIV[c][f < 1e-3] = (np.log(0.24), 0.05, 0.0, -0.13)
    pg = [np.full((COTE, COTE, 3), 118, np.uint8) for _ in range(pages)]; vu = []
    for q, (c, i0, i1, k0, k1, _) in enumerate(L):
        la, den = F[q]; e0 = max(0, i0 - LARGE); h, w = den.shape; fl = lambda A, s: cv2.GaussianBlur(A, (0, 0), s, borderType=cv2.BORDER_REPLICATE)  # noqa: E731
        ok = pr.lisse(fl((den > 0.0015).astype(np.float32), 1.5 * U), 0.35, 0.8).astype(np.float32); l = la @ LUM; C = la - l[..., None]; col, rang = np.meshgrid(e0 + (np.arange(w) + 0.5 - g) / m, k0 + (h - np.arange(h) - 0.5 - g) / m)
        lire = lambda T: cv2.remap(T[e0:e0 + w // m + 2], rang.astype(np.float32), (col - e0).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)  # noqa: E731
        loin = lire(NIV[c]); f = np.maximum(fl(ok, 30 * U), 1e-4); moy = fl(l * ok, 30 * U) / f; moy = np.where(f > 0.03, moy, loin[..., 0]); f2 = np.maximum(fl(ok, 12 * U), 1e-4); chm = np.where((f2 > 0.05)[..., None], np.stack([fl(C[..., k] * ok, 12 * U) for k in range(3)], -1) / f2[..., None], loin[..., 1:]); ch = np.stack([fl(C[..., k] * ok, 1.2 * U) for k in range(3)], -1) / np.maximum(fl(ok, 1.2 * U), 1e-3)[..., None]
        niv = np.clip(0.6 * loin[..., 0] + 0.4 * moy, np.log(0.11), np.log(0.42)); brut = l - moy; fin = np.where(brut < 0, 1.45 * np.tanh(brut / 1.45), 0.60 * np.tanh(brut / 0.65)); d = pr.detail(W[c], c, col, rang, DEMI); sec = 0.8 * np.log(np.clip(d, 0.3, 1.8))
        feu = lire(W[c][..., 3]) * (1 - ok); niv = niv + feu * 0.5 * (np.log(0.125) - niv); chm = chm + (feu * 0.6)[..., None] * (np.array([0.22, -0.02, -0.52], np.float32) - chm)          # talus de feuilles, là où un buisson cache le sol : litière, et non roche fissurée
        plat = np.maximum(pr.lisse(brut, 0.25, 0.7), pr.lisse(-brut, 0.8, 1.6)) * (1 - pr.lisse(fl(np.abs(brut - fl(brut, 3 * U)), 3 * U), 0.03, 0.12)); fin = fin + 0.75 * plat * sec                                                # zones brûlées ou bouchées de la photo : grain ajouté
        o = ok[..., None]; col_ = np.clip(o * ch + (1 - o) * chm, (-0.02, -0.12, -0.72), (0.46, 0.06, 0.0)) * 0.88 + (niv + ok * fin + (1 - ok) * sec)[..., None]; I = (np.clip(rl.srgb(np.exp(col_)), 0, 1) * 255 + 0.5).astype(np.uint8); a = (i0 - e0) * m; n, x0, y0 = place[q]; I = I[:, a:a + (i1 - i0) * m + 2 * g]; x0, y0 = x0 // DEMI, y0 // DEMI; pg[n][y0:y0 + I.shape[0], x0:x0 + I.shape[1]] = I[:COTE - y0, :COTE - x0]; vu.append((float(ok[:, a:a + (i1 - i0) * m].sum()), ok[:, a:a + (i1 - i0) * m].size))
    for f in [*pr.TEX.glob("roche_photo_*.jpg"), *pr.TEX.glob("roche_photo_*.webp")]:
        f.unlink()
    for n, I in enumerate(pg):
        Image.fromarray(I).save(pr.TEX / f"roche_photo_{n:02d}.webp", quality=80, method=5)
    v = np.array(vu); print(f"  part vue sur photo : {v[:, 0].sum() / v[:, 1].sum():.2f} ; {sum(f.stat().st_size for f in pr.TEX.glob('roche_photo_*.webp')) / 1e6:.1f} Mo")


def refinir():
    """Refait les planches depuis la dernière lecture des photos (réglages de couleur, une minute)."""
    s, P, M = rl.relief(); L = pr.morceaux({c: (P[c], M[c], None) for c in "gd"}); place, pages = pr.ranger(L); d = np.load("/home/user/donnees/journaux/roche_photos_brut.npz"); finir(P, M, L, place, pages, {n: (d[f"la{n}"].astype(np.float32), d[f"d{n}"].astype(np.float32)) for n in range(len(L))})


if __name__ == "__main__":
    refinir() if "couleur" in sys.argv[1:] else main()
