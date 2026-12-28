"""Texture des murs de pont lue sur les photos 360° : vraies pierres, vraies fissures, à 5 mm près (27/12/2026).

    python scripts/ponts_photos.py          # cloud seulement (il faut les photos), 1 min -> data/reference/textures_projet/ponts_photo.webp et ponts_photo.json

Les six murs (data/reference/ponts.json) sont déroulés à plat, l'un sous l'autre : en abscisse la longueur du mur, en ordonnée la face
côté route puis le dessus. La face extérieure, jamais vue par les photos, garde la matière générale du mur.
L'éclairage du jour (soleil ou ombre) est retiré comme pour les parois (roche_photos.py) ; une seule photo par plage, raccords étroits.
Extraits de « Région Sud, Panoramax, Etalab 2.0 ».
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent)); sys.path.insert(0, str(Path(__file__).resolve().parent / "outils"))
import ponts  # noqa: E402
from acr_geo import REF  # noqa: E402

TEXEL = 0.005                     # m par pixel
BAS = 0.62                        # m : la face côté route est lue de 62 cm sous le dessus jusqu'en haut
COTE_X, COTE_Y = 4096, 2048
PONTS = ("Orgnon", "Angèle")      # les bordures du troisième pont sont cachées par l'herbe : elles gardent un béton général
SANS_CALAGE = ("Angèle",)         # à découvert, la position publiée est juste à 5 cm près (coins recoupés sur trois photos) ; le calage s'y trompait
CLAIR_FACE = 1.5                  # une face verticale reçoit moins de ciel que la chaussée, qui sert de repère de lumière
# Haut de la voiture du relevé dans l'image : élévation (degrés) tous les 15° d'azimut, de 0 à 180 (mesuré sur 30 photos)
VOITURE = (-27.4, -27.5, -34.5, -38.5, -43.8, -46.6, -47.8, -46.5, -42.4, -38.0, -32.0, -30.0, -29.8)
SORTIE, PLACES = REF / "textures_projet" / "ponts_photo.webp", REF / "ponts_photo.json"


def places():
    """Bandes de la planche : [{mur, k (rang du mur), s0, s1 (PK de relevé), x, y (pixel du coin haut gauche)}], hauteur d'une bande en pixels."""
    d = ponts.charge(); e = max(m["epaisseur_m"] for m in d["murs"]); h = int(round((BAS + e) / TEXEL)); L, x, y = [], 0, 0; long = COTE_X * TEXEL
    for k, m in enumerate(d["murs"]):
        if m["pont"] not in PONTS:
            continue
        a, b = float(m["p"]["pk"][0]), float(m["p"]["pk"][-1])
        while a < b - 1e-6:
            c = min(b, a + long); w = int(np.ceil((c - a) / TEXEL))
            if x + w > COTE_X:
                x, y = 0, y + h + 16
            L.append({"k": k, "mur": f"{m['pont']} {m['cote']}", "s0": a, "s1": c, "x": x, "y": y}); x += w + 16; a = c
    assert y + h <= COTE_Y, (y + h, COTE_Y)
    return L, h


def grille(m, s, H):
    """Points (h, l, 3) et normales de la bande déroulée d'un mur aux abscisses `s` : rang 0 = bord extérieur du dessus, dernier rang = pied."""
    p, n = m["p"], m["n"]; e = m["epaisseur_m"]; I = lambda v: np.interp(s, p["pk"], v)  # noqa: E731
    dm = I(p["demi"])[:, None]; C = np.column_stack([I(p["x"]), I(p["y"])]); nn = np.column_stack([I(n[:, 0]), I(n[:, 1])]); nn /= np.linalg.norm(nn, axis=1, keepdims=True); z = I(p["z_dessus"])
    v = (np.arange(H) + 0.5) * TEXEL; P, N = np.zeros((H, len(s), 3)), np.zeros((H, len(s), 3))
    for i, a in enumerate(v):
        if a < e:                                                     # dessus, de l'extérieur vers la route
            P[i, :, :2], P[i, :, 2], N[i] = C + dm * (1 - 2 * a / e) * nn, z, (0, 0, 1)
        else:                                                         # face côté route, vers le bas
            P[i, :, :2], P[i, :, 2] = C - dm * nn, z - (a - e); N[i, :, :2] = -nn
    return P, N


def aretes(d, s0):
    """Lignes de contrôle d'un pont autour de l'abscisse `s0` : (points clairs du dessus, points sombres de l'autre côté de l'arête)."""
    out = []
    for m in d["murs"]:
        p = m["p"]; s = np.arange(max(p["pk"][0] + 0.3, s0 - 3.2), min(p["pk"][-1] - 0.3, s0 + 3.2), 0.08)
        if len(s) < 12 or m["pont"] not in PONTS or m["pont"] in SANS_CALAGE:
            continue
        I = lambda v: np.interp(s, p["pk"], v)  # noqa: E731
        c = np.column_stack([I(p["x"]), I(p["y"])]); n = np.column_stack([I(m["n"][:, 0]), I(m["n"][:, 1])]); z = I(p["z_dessus"]); e = I(p["demi"]); f = lambda o, dz: np.column_stack([c + o[:, None] * n, z + dz])  # noqa: E731
        out.append(([f(-e + 0.05, 0), f(-e + 0.10, 0)], [f(-e, -0.06), f(-e, -0.12)])); out.append(([f(e - 0.06, 0), f(e - 0.12, 0)], [f(e + 0.06, 0.0), f(e + 0.14, 0.0)]))
    return out


def caler(im, d, s0, q, C, nd):
    """Petite correction de la place et du roulis d'une photo : les arêtes des murs doivent tomber sur le passage du clair au sombre.
    Sous les arbres, la position publiée est fausse de 5 à 35 cm : sans cela, la texture du dessus glisserait sur la face."""
    import cv2
    import chaussee_photos as cp
    L = aretes(d, s0)
    if not L:
        return q, C, (0.0, 0.0, 0.0), 0.0
    g = cv2.GaussianBlur(np.log(cv2.cvtColor(im, cv2.COLOR_RGB2GRAY).astype(np.float32) + 8), (0, 0), 4); H, W = g.shape

    def note(x):
        a, c, s = q + np.array([0, 0, np.radians(x[2])]), C + np.array([x[0] * nd[0], x[0] * nd[1], x[1]]), 0.0
        for cl, so in L:
            v = []
            for PP in (cl, so):
                r = 0
                for P in PP:
                    az, el, _ = cp.projeter(P, a, c); r = r + cv2.remap(g, ((az / 360 + 0.5) * W - 0.5).astype(np.float32)[None], ((0.5 - el / 180) * H - 0.5).astype(np.float32)[None], cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)[0] / len(PP)
                v.append(r)
            s += float(np.mean(np.clip(v[0] - v[1], -0.6, 0.9)))
        return s - 0.4 * (abs(x[0]) + 2 * abs(x[1])) - 0.03 * abs(x[2])
    G = [(u, v, w) for u in np.arange(-0.6, 0.61, 0.06) for v in (-0.08, 0, 0.08) for w in np.arange(-4, 4.1, 1.0)]; x = max(G, key=note)
    for pas in ((0.03, 0.04, 0.5), (0.015, 0.02, 0.25)):
        x = max([(x[0] + i * pas[0], x[1] + j * pas[1], x[2] + k * pas[2]) for i in (-2, -1, 0, 1, 2) for j in (-1, 0, 1) for k in (-1, 0, 1)], key=note)
    return q + np.array([0, 0, np.radians(x[2])]), C + np.array([x[0] * nd[0], x[0] * nd[1], x[1]]), x, note(x)


def propre(la, den, e, vert, fl, LUM):
    """Bouche ce qui n'est pas du mur : derrière le bord extérieur du dessus (feuillage du fond), et le sol au pied, par la matière voisine."""
    la = la.copy(); g = fl(vert, 2.0); H, n = g.shape
    sombre = (la @ LUM) < np.log(0.05); fond = (g > 0.35) | (fl(sombre.astype(np.float32), 2.0) > 0.6)
    from scipy.ndimage import maximum_filter1d, median_filter      # bord extérieur : jusqu'à 22 cm, premier rang qui montre vraiment le mur
    r0 = np.where(fond[:3].any(0), np.where(fond[:46].all(0), 46, np.argmin(fond[:46], 0)), 0); r0 = median_filter(maximum_filter1d(r0, 25), 61, mode="nearest"); r0 = np.where(r0 > 0, r0 + 4, 0)
    for x in np.flatnonzero((r0 > 0) & (r0 < 46)):
        r = int(r0[x]); la[:r, x] = la[2 * r - 1:r - 1:-1, x][:r]
    vide = den < 1e-7
    if vide.any():                                                 # jamais vu (voiture du relevé) : miroir le long du mur
        for y in range(H):
            v = np.flatnonzero(~vide[y]); t = np.flatnonzero(vide[y])
            if len(t) and len(v) > 20:
                j = np.clip(np.searchsorted(v, t), 0, len(v) - 1); a = v[j]; m = np.clip(2 * a - t, 0, n - 1); m = np.where(vide[y, m], a, m); la[y, t] = la[y, m]
    return la


def main():
    import cv2
    import chaussee_photos as cp
    import photos360 as p3
    import roche_lidar as rl
    from PIL import Image
    from roche_photos import LINEAIRE, part_de_soleil, vegetal
    ids, q, C, sp = cp.poses(); L, h = places(); d = ponts.charge(); planche = np.full((COTE_Y, COTE_X, 3), 128, np.uint8); LUM = rl.LUM.astype(np.float32); vus = {}
    besoin = sorted({int(i) for b in L for i in np.flatnonzero((sp > b["s0"] - 5) & (sp < b["s1"] + 5))}); R = [rl._photo((i, np.zeros((1, 3)) + C[i] + (3, 0, -1))) for i in besoin]; S, O, rap = rl.lumieres(np.array(besoin), np.array([r[2] for r in R])); print(f"{len(besoin)} photos, soleil / ombre {rap.round(1)}")
    fl = lambda A, s: cv2.GaussianBlur(A, (0, 0), s, borderType=cv2.BORDER_REPLICATE)  # noqa: E731
    B = {}; ax = cp.axe(); IM = {}
    for i in besoin:                                                    # une lecture par photo, et son petit calage
        IM[i] = cv2.imread(str(p3.PHOTOS / "hd" / f"{ids[i]}.jpg"))[..., ::-1].copy(); j = int(np.argmin(np.abs(ax[0] - sp[i]))); a0, a1 = max(j - 4, 0), min(j + 4, len(ax[0]) - 1); t = np.array([ax[1][a1] - ax[1][a0], ax[2][a1] - ax[2][a0]]); t /= np.linalg.norm(t)
        q[i], C[i], x, no = caler(IM[i], d, sp[i], q[i], C[i], np.array([t[1], -t[0]])); print(f"photo {ids[i][:8]} PK {sp[i]:.1f} : à droite {x[0]:+.2f} m, haut {x[1]:+.2f} m, roulis {x[2]:+.1f}°, note {no:.2f}")
    for b in L:
        m = d["murs"][b["k"]]; w = int(np.ceil((b["s1"] - b["s0"]) / TEXEL)); s = b["s0"] + (np.arange(w) + 0.5) * TEXEL; P, N = grille(m, s, h); Q = P.reshape(-1, 3); B[id(b)] = [np.zeros((h, w, 3), np.float32), np.zeros((h, w), np.float32), s]
        for i in np.flatnonzero((sp > b["s0"] - 5) & (sp < b["s1"] + 5)):
            r = C[i] - P; D = np.linalg.norm(r, axis=2); cs = (r * N).sum(2) / D
            ds = s - sp[i]; we = (np.exp(-((ds / 1.55) ** 4)) + 0.004 * np.exp(-((ds / 3.5) ** 2)))[None] * np.clip((cs - 0.05) / 0.2, 0, 1)      # la photo d'en face, 2,5 m de chaque côté ; les voisines bouchent les trous
            if we.max() < 0.02 or i not in IM:
                continue
            im = IM[i]; az, el, _ = cp.projeter(Q, q[i], C[i]); we = we * np.clip((el - np.interp(np.abs(az), np.arange(13) * 15.0, VOITURE) - 0.8) / 1.2, 0, 1).reshape(h, w); H_, W_ = im.shape[:2]; u, v = ((az / 360 + 0.5) * W_ - 0.5).reshape(h, w).astype(np.float32), ((0.5 - el / 180) * H_ - 0.5).reshape(h, w).astype(np.float32)
            pas = 0.5 * (np.median(np.abs(np.diff(u, axis=1))) + np.median(np.abs(np.diff(v, axis=0)))); im = im if pas < 1.6 else cv2.GaussianBlur(im, (0, 0), 0.4 * pas)
            lin = LINEAIRE[cv2.remap(im, u, v, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)]; k = besoin.index(i); l = np.log(np.maximum(lin @ LUM, 1e-5)); so = part_de_soleil(fl(l, 6), np.log(max(S[k] @ rl.LUM, 1e-5)), np.log(max(O[k] @ rl.LUM, 1e-5)))[..., None]
            la = np.log(np.maximum(lin, 1e-4)) - (so * np.log(np.maximum(S[k], 1e-5)) + (1 - so) * np.log(np.maximum(O[k], 1e-5))) + np.log(rl.ENROBE); la[int(round(m["epaisseur_m"] / TEXEL)):] += ((1 - so) * np.log(CLAIR_FACE))[int(round(m["epaisseur_m"] / TEXEL)):]; B[id(b)][0] += (we[..., None] * la).astype(np.float32); B[id(b)][1] += we.astype(np.float32); vus.setdefault(b["mur"], []).append(ids[i])
    for b in L:
        num, den, s = B[id(b)]; la = num / np.maximum(den, 1e-9)[..., None]; m = d["murs"][b["k"]]; e = int(round(m["epaisseur_m"] / TEXEL)); la = propre(la, den, e, vegetal(np.exp(la)), fl, LUM); l = la @ LUM; lent = cv2.GaussianBlur(l, (0, 0), sigmaX=150, sigmaY=2, borderType=cv2.BORDER_REPLICATE); moy = fl(l - 0.45 * (lent - np.median(lent, 1, keepdims=True)), 60)      # la moitié des écarts lents d'une photo à l'autre est retirée
        c = la - l[..., None]; cm = fl(c, 60); vg = fl(vegetal(np.exp(la)), 1.5)[..., None]; c = cm + 0.85 * (c - cm); c = np.where(vg > 0.35, np.clip(c, (-0.6, -0.1, -1.2), (0.2, 0.35, 0.0)), np.clip(c, (-0.03, -0.10, -0.55), (0.36, 0.05, 0.0))) * np.clip((l[..., None] - np.log(0.012)) / 1.2, 0.15, 1); fin = l - fl(l, 60); fin = np.where(fin < 0, 1.0 * np.tanh(fin), 0.6 * np.tanh(fin / 0.6)); I = np.clip(rl.srgb(np.exp(np.clip(moy, np.log(0.10), np.log(0.50)) + fin)[..., None] * np.exp(c)), 0, 1)
        planche[b["y"]:b["y"] + h, b["x"]:b["x"] + I.shape[1]] = (I * 255 + 0.5).astype(np.uint8); w = I.shape[1]; X1 = min(COTE_X, b["x"] + w + 8); planche[b["y"]:b["y"] + h, b["x"] + w:X1] = planche[b["y"]:b["y"] + h, b["x"] + w - 1:b["x"] + w]; planche[b["y"] + h:b["y"] + h + 8, b["x"]:X1] = planche[b["y"] + h - 1:b["y"] + h, b["x"]:X1]
        print(b["mur"], round(b["s0"], 1), round(b["s1"], 1), "clarté dessus / face", np.exp(np.median(l[:e])).round(3), np.exp(np.median(l[e:e + 60])).round(3))
    Image.fromarray(planche).save(SORTIE, quality=82, method=5); PLACES.write_text(json.dumps({"note": "Murs des ponts déroulés (ponts_photos.py), extraits de Région Sud, Panoramax, Etalab 2.0. s0, s1 : PK de relevé ; x, y : pixel du coin haut gauche ; rang 0 = bord extérieur du dessus.", "texel_m": TEXEL, "bas_m": BAS, "taille": [COTE_X, COTE_Y], "hauteur_px": h, "bandes": [{**b, "photos": sorted(set(vus[b["mur"]]))} for b in L]}, ensure_ascii=False, indent=1), encoding="utf-8"); print(SORTIE.stat().st_size / 1e6, "Mo")


if __name__ == "__main__":
    main()
