"""Vrais troncs du bord de la route, trouvés sur les photos 360° (29/12/2026).

Pourquoi : près de la route, trois troncs sur quatre étaient seulement supposés par le laser. Comparés aux 766 troncs relevés à l'œil sur
les photos, ces pieds supposés tombent à 2 m du vrai (médiane) : presque aucun n'est à sa place, et la voiture les heurte.

Méthode :
  1. chaque photo est déroulée en lanières : à une distance donnée de la caméra (14 distances, de 2,5 à 11 m), une image de 3,84 m de haut
     posée sur le relief laser, 3 cm par pixel. À la bonne distance, un tronc a son pied au sol et sa vraie grosseur ;
  2. un petit réseau (128 lignes de haut, 1,9 m de large) dit, colonne par colonne, s'il y a un tronc et de quel diamètre. Il est entraîné
     sur les troncs relevés à l'œil, puis une seconde fois après recalage de leur place entre photos voisines ;
  3. les photos se suivent tous les 5 m : chaque point du sol est vu par deux à six d'entre elles. Les avis s'additionnent, un avis
     contraire pesant peu (tronc caché derrière un autre). Les meilleurs points sont pris un à un ; chacun efface ses traces sur les photos.

Sortie : data/reference/troncs_photos.csv (x, y, diamètre, note, nombre de photos), lue par 10b_vegetation_reelle.py. La chaîne n'a donc besoin
ni des photos ni du réseau.

  python scripts/troncs_photos.py patchs     # vignettes d'apprentissage (venv habituel, 3 min)
  python scripts/troncs_photos.py apprendre  # réseau (venv_torch, ~8 min)
  python scripts/troncs_photos.py lire k n   # carte des avis, part k sur n (venv_torch, ~15 min au total)
  python scripts/troncs_photos.py choisir    # troncs retenus -> CSV
"""
from __future__ import annotations

import csv
import functools
import json
import math
import os
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent; REF = ROOT / "data" / "reference"
sys.path.insert(0, str(ROOT / "scripts")); sys.path.insert(0, str(ROOT / "scripts" / "outils"))
SORTIE = REF / "troncs_photos.csv"; TRAVAIL = Path("/home/user/donnees/journaux/troncs")
PIX, HAUT, LARGE, SOUS = 0.03, 128, 64, 0.30                        # m par pixel, lignes, colonnes d'une vignette, m gardés sous le sol
RAYONS = 2.5 * 1.12 ** np.arange(14); COTE = (12.0, 168.0)          # distances des lanières (m), azimuts utiles de chaque côté (degrés)


@functools.lru_cache(maxsize=2)
def photo(i):
    """Photo réduite au quart, au huitième et au seizième : la lanière prend celle dont le pixel vaut 1 à 2 cm à sa distance."""
    import cv2
    import chaussee_photos as cp
    import photos360 as p3
    a = cv2.imread(str(p3.PHOTOS / "hd" / f"{cp.poses()[0][i]}.jpg"), cv2.IMREAD_REDUCED_COLOR_4); b = cv2.resize(a, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA)
    return {4: a, 8: b, 16: cv2.resize(b, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA)}


def laniere(i, r, a0, n):
    """Image (HAUT, n, 3) déroulée à la distance r de la photo i, à partir de l'azimut a0 (degrés, dans la photo), n colonnes de 3 cm."""
    import cv2
    import chaussee_photos as cp
    _, q, C, _ = cp.poses(); c = C[i]; w = q[i, 0] + np.radians(a0) + np.arange(n) * PIX / r; x, y = c[0] + r * np.sin(w), c[1] + r * np.cos(w); z = cp._mnt()(x, y)
    h = (HAUT - 1 - np.arange(HAUT)) * PIX - SOUS; P = np.empty((HAUT, n, 3)); P[..., 0] = x; P[..., 1] = y; P[..., 2] = z + h[:, None]
    az, el, _ = cp.projeter(P.reshape(-1, 3), q[i], c); f = 4 if r > 7.0 else 8 if r > 3.6 else 16; im = photo(i)[f]; H, L = im.shape[:2]
    return cv2.remap(im, ((az / 360 + 0.5) * L - 0.5).astype(np.float32).reshape(HAUT, n), ((0.5 - el / 180) * H - 0.5).astype(np.float32).reshape(HAUT, n), cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)


def azimut(i, P):
    """Azimut dans la photo (degrés, -180 à 180) et distance de points au sol (n, 2)."""
    import chaussee_photos as cp
    _, q, C, _ = cp.poses(); v = np.atleast_2d(P)[:, :2] - C[i, :2]; return (np.degrees(np.arctan2(v[:, 0], v[:, 1]) - q[i, 0]) + 180) % 360 - 180, np.hypot(*v.T)


def vignette(i, r, a, plus=16):
    """Vignette centrée sur l'azimut a, avec une marge pour les décalages au hasard de l'apprentissage."""
    n = LARGE + 2 * plus; return laniere(i, r, a - np.degrees((n / 2 - 0.5) * PIX / r), n)


def releves():
    """Troncs et poteaux relevés à l'œil : id de photo, position, diamètre."""
    import chaussee_photos as cp
    ids = {k[:8]: j for j, k in enumerate(cp.poses()[0])}; T, X = [], []
    for o in csv.DictReader(open(REF / "releve_objets.csv", encoding="utf-8")):
        if not o["x_l93"] or not o["y_l93"]:
            continue
        e = dict(id=o["id"], type=o["type"], xy=np.array([float(o["x_l93"]), float(o["y_l93"])]), photo=ids.get(o["photo"][:8], -1), diam=float(o["diametre_m"] or "nan"), pk=float(o["pk_m"] or 0), sur=o["position"] == "pixel" and o["conf"] != "faible")
        (T if o["type"] == "arbre" else X).append(e)
    return T, X


# ---------------------------------------------------------------- 1. vignettes d'apprentissage
def _patchs(k, n, tour):
    """Vignettes d'une part des photos : troncs relevés (1), le reste (0) ; tour 2 : places recalées et toutes les photos qui voient le tronc."""
    import chaussee_photos as cp
    import plantes_du_bord as pb
    import pk_releve as pr
    rng = np.random.default_rng(100 * tour + k); T, X = releves(); ids, q, C, s = cp.poses(); B = pb.bords(); V, Y, D, PK, W = [], [], [], [], []
    lieu = {}
    if tour == 2:
        d = np.load(TRAVAIL / "recales.npz"); lieu = {str(a): (b, float(c)) for a, b, c in zip(d["id"], d["xy"], d["note"])}
        for e in T:
            if e["id"] in lieu:
                e["xy"] = lieu[e["id"]][0]
    M = avis(1)[0] if tour == 2 else None
    if tour == 2:                                                           # troncs sûrs du premier tour, que le relevé à l'œil n'avait pas notés
        connus = np.array([e["xy"] for e in T])
        for r in csv.DictReader(open(TRAVAIL / "choix1.csv", encoding="utf-8")):
            p = np.array([float(r["x_l93"]), float(r["y_l93"])])
            if float(r["note"]) >= 5.0 and int(r["photos_pour"]) >= 3 and np.hypot(*(connus - p).T).min() > 0.8:
                T.append(dict(id="+", type="arbre", xy=p, photo=-1, diam=np.nan, pk=float(r["pk_m"]), sur=True))
        lieu["+"] = (None, 1.0)
    XY = np.array([e["xy"] for e in T]); PO = np.array([e["xy"] for e in X if e["type"] in ("poteau", "panneau", "borne", "piquet", "balise")] or [[0.0, 0.0]])
    for i in range(k, len(ids), n):
        a, r = azimut(i, XY); ici = np.flatnonzero((r > 2.3) & (r < 11.5) & (np.abs(a) > COTE[0]) & (np.abs(a) < COTE[1])); bons = []
        for j in ici:
            e = T[j]
            if (tour == 1 and e["photo"] == i and e["sur"]) or (tour == 2 and e["id"] in lieu and lieu[e["id"]][1] > 0.5):
                bons.append(j)
        for j in bons:
            for rep in range(2 if tour == 1 else 1):
                rr = float(r[j] * np.exp(rng.normal(0, 0.05))); V.append(vignette(i, np.clip(rr, 2.4, 11.5), a[j])); Y.append(1); D.append(T[j]["diam"]); PK.append(T[j]["pk"]); W.append(1.0)
        # négatifs : au hasard dans le couloir, loin de tout tronc connu ; et à une fausse distance d'un tronc connu
        if tour == 1 and not bons and rng.random() > 0.5:
            continue
        for rep in range(5 if tour == 1 else 8):
            for essai in range(12):
                rr = float(rng.choice(RAYONS) * np.exp(rng.uniform(-0.05, 0.05))); aa = float(rng.choice([-1, 1]) * rng.uniform(*COTE)); w = q[i, 0] + np.radians(aa); p = C[i, :2] + rr * np.array([np.sin(w), np.cos(w)]); pk, t, b, _ = pb.au_bord(p[None], B)
                if not -0.2 < b[0] < 7.5:
                    continue
                da = np.radians(np.abs((a[ici] - aa + 180) % 360 - 180)) * rr; faux = (da < 0.35) & (np.abs(np.log(r[ici] / rr)) < 0.45)
                if (da < 0.7)[np.abs(np.log(r[ici] / rr)) < 0.45].any() and faux.any() or ((da >= 0.12) & (da < 0.5) & (np.abs(np.log(r[ici] / rr)) < 0.45)).any():
                    continue
                if tour == 2:                                                   # un tronc jamais relevé ? on ne l'apprend pas comme du vide ; et une photo sur deux : un piège
                    v1 = valeur(M, i, *azimut(i, p[None]))[0]; S1 = somme(M, p[None], [j for j in voisines(p[None], C)[0] if j != i])[0][0]
                    if S1 > -0.5 or (rep % 2 and essai < 11 and not v1 > 0):
                        continue
                V.append(vignette(i, rr, aa)); Y.append(0); D.append(np.nan); PK.append(float(pk[0])); W.append(1.0); break
        for j in bons[:2]:                                                  # même direction, mauvaise distance
            rr = float(r[j] * rng.choice([0.55, 0.62, 1.6, 1.85]))
            if 2.4 < rr < 11.5:
                V.append(vignette(i, rr, a[j])); Y.append(0); D.append(np.nan); PK.append(T[j]["pk"]); W.append(0.7)
        ap, rp = azimut(i, PO)
        for j in np.flatnonzero((rp > 2.4) & (rp < 11) & (np.abs(ap) > COTE[0]) & (np.abs(ap) < COTE[1])):     # poteaux et panneaux : pas des troncs
            V.append(vignette(i, float(rp[j]), ap[j])); Y.append(0); D.append(np.nan); PK.append(s[i]); W.append(1.0)
    TRAVAIL.mkdir(parents=True, exist_ok=True); np.savez(TRAVAIL / f"patchs{tour}_{k}.npz", V=np.array(V, np.uint8), Y=np.array(Y), D=np.array(D), PK=np.array(PK), W=np.array(W)); return len(Y), int(np.sum(Y))


def patchs(tour=1, n=3):
    import subprocess
    P = [subprocess.Popen([sys.executable, __file__, "patchs_part", str(k), str(n), str(tour)]) for k in range(n)]; return max(p.wait() for p in P)


# ---------------------------------------------------------------- 2. réseau
def entree(V):
    """Vignettes uint8 (n, H, L, 3) BVR -> (n, 3, H, L) : clarté ramenée à celle du voisinage (1 m), et deux rapports de couleur."""
    import torch
    import torch.nn.functional as F
    x = torch.as_tensor(V).permute(0, 3, 1, 2).float() / 255; x = torch.log(x.clamp(0, 1) ** 2.2 + 0.004); L = (0.1 * x[:, 0] + 0.7 * x[:, 1] + 0.2 * x[:, 2])[:, None]
    k = 33; p = F.pad(L, (k // 2,) * 4, mode="replicate"); p = torch.cat([p, p * p], 1); p = F.avg_pool2d(F.avg_pool2d(p, (k, 1), 1), (1, k), 1); m = p[:, :1]; v = p[:, 1:] - m * m
    return torch.cat([(L - m) / torch.sqrt(v.clamp(min=0) + 0.05), (x[:, 2:3] - x[:, 1:2]), (x[:, :1] - x[:, 1:2])], 1)


def reseau():
    import torch.nn as nn

    def bloc(a, b, k, s=(1, 1), d=(1, 1)):
        return nn.Sequential(nn.Conv2d(a, b, k, s, (d[0] * (k[0] - 1) // 2, d[1] * (k[1] - 1) // 2), d, bias=False), nn.BatchNorm2d(b), nn.ReLU(True))
    return nn.Sequential(bloc(3, 16, (5, 5), (2, 1)), bloc(16, 24, (3, 3), (2, 2)), bloc(24, 36, (3, 5), (2, 1)), bloc(36, 48, (3, 5), (2, 1), (1, 2)), nn.Dropout2d(0.1),
                         nn.Conv2d(48, 64, (8, 9), 1, (0, 4), bias=False), nn.BatchNorm2d(64), nn.ReLU(True), nn.Dropout(0.25), nn.Conv2d(64, 2, (1, 9), 1, (0, 4)))


def apprendre(tour=1, epoques=14, fils=2):
    import time
    import torch
    import torch.nn.functional as F
    torch.set_num_threads(fils); torch.manual_seed(tour); rng = np.random.default_rng(tour); Z = [np.load(f) for f in sorted(TRAVAIL.glob(f"patchs{tour}_*.npz"))]
    V, Y, D, PK, W = (np.concatenate([z[k] for z in Z]) for k in ("V", "Y", "D", "PK", "W")); test = (PK // 80).astype(int) % 5 == 2; P, N, E = np.flatnonzero((Y == 1) & ~test), np.flatnonzero((Y == 0) & ~test), np.flatnonzero(test)
    net = reseau(); f0 = TRAVAIL / "reseau1.pt"
    if tour == 2 and f0.exists():
        net.load_state_dict(torch.load(f0))
    pas = max(1, len(N) // 64); opt = torch.optim.AdamW(net.parameters(), 2e-3 if tour == 1 else 1.2e-3, weight_decay=0.02); pl = torch.optim.lr_scheduler.OneCycleLR(opt, 3e-3 if tour == 1 else 2e-3, epoques * pas); m = V.shape[2]; t0 = time.time(); print(len(P), "troncs,", len(N), "vides,", len(E), "contrôle,", pas, "pas", flush=True)

    def tirer(k, jeu=True):
        X = np.empty((len(k), HAUT, LARGE, 3), np.uint8); o = (m - LARGE) // 2
        for a, j in enumerate(k):
            d = o + (rng.integers(-1, 2) if jeu else 0); v = V[j, :, d:d + LARGE]
            if jeu:
                v = v[:, ::-1] if rng.random() < 0.5 else v; h = rng.integers(-4, 5); v = np.roll(v, h, 0); v = np.clip(v.astype(np.float32) * np.exp(rng.normal(0, 0.10, 3)) * np.exp(rng.normal(0, 0.25)), 0, 255)
            X[a] = v
        return X

    def noter():
        net.eval(); S = []
        with torch.no_grad():
            for a in range(0, len(E), 256):
                S.append(net(entree(tirer(E[a:a + 256], False)))[:, :, 0, LARGE // 4].numpy())
        S = np.concatenate(S); y = Y[E] == 1; s = S[:, 0]; r = np.argsort(np.argsort(s)); auc = (r[y].sum() - y.sum() * (y.sum() - 1) / 2) / (y.sum() * (~y).sum()); k = y & np.isfinite(D[E]); e = np.exp(S[k, 1]) / D[E][k]; q = np.quantile(s[~y], [0.9, 0.97]); return auc, (s[y] > q[0]).mean(), (s[y] > q[1]).mean(), np.percentile(e, [10, 50, 90]).round(2)
    for ep in range(epoques):
        net.train(); so = 0.0
        for a in range(pas):
            kp, kn = rng.choice(P, 32), rng.choice(N, 64); k = np.concatenate([kp, kn]); y = torch.as_tensor(Y[k]).float(); o = net(entree(tirer(k)))[:, :, 0, LARGE // 4 - 1:LARGE // 4 + 1].mean(2); w = torch.as_tensor(W[k]).float()
            d = torch.as_tensor(np.nan_to_num(np.log(np.maximum(D[k], 0.05)))).float(); md = torch.as_tensor((Y[k] == 1) & np.isfinite(D[k])).float(); cible = y * 0.95 + 0.03
            perte = (F.binary_cross_entropy_with_logits(o[:, 0], cible, reduction="none") * w).mean() + 0.3 * (F.smooth_l1_loss(o[:, 1], d, reduction="none") * md).sum() / md.sum().clamp(min=1); opt.zero_grad(); perte.backward(); opt.step(); pl.step(); so += float(perte.detach())
        if ep % 2 == 1 or ep == epoques - 1:
            print(f"époque {ep + 1} : perte {so / pas:.3f}, contrôle AUC {noter()[0]:.3f}, rappel à 10 % / 3 % de fausses {noter()[1]:.2f} / {noter()[2]:.2f}, diamètre lu / relevé {noter()[3]}, {time.time() - t0:.0f} s", flush=True)
    torch.save(net.state_dict(), TRAVAIL / f"reseau{tour}.pt")


# ---------------------------------------------------------------- 3. avis de toutes les photos
def lire(k, n, tour):
    """Avis du réseau, photo par photo : (côté, distance, azimut) -> note et diamètre."""
    import cv2
    import torch
    import chaussee_photos as cp
    cv2.setNumThreads(1); torch.set_num_threads(1); net = reseau(); net.load_state_dict(torch.load(TRAVAIL / f"reseau{tour}.pt")); net.eval(); N = len(cp.poses()[0]); G = {}
    with torch.no_grad():
        for i in range(k, N, n):
            for c, a0 in ((0, COTE[0]), (1, -COTE[1])):
                for j, r in enumerate(RAYONS):
                    m = int(np.radians(COTE[1] - COTE[0]) * r / PIX) // 2 * 2; o = net(entree(laniere(i, r, a0, m)[None]))[0, :, 0].numpy(); G[f"{i}_{c}_{j}"] = o.astype(np.float16)
    np.savez(TRAVAIL / f"avis{tour}_{k}.npz", **G); print(k, "fini", flush=True)


@functools.lru_cache(maxsize=2)
def avis(tour):
    """Avis rangés en tableaux réguliers (photo, côté, distance, azimut au dixième de degré... 0,25°)."""
    import chaussee_photos as cp
    N = len(cp.poses()[0]); na = int((COTE[1] - COTE[0]) / 0.25) + 1; A = np.full((N, 2, len(RAYONS), na), -9.0, np.float32); D = np.zeros_like(A); g = np.radians(np.arange(na) * 0.25)
    for f in sorted(TRAVAIL.glob(f"avis{tour}_*.npz")):
        with np.load(f) as z:
            for c in z.files:
                i, co, j = map(int, c.split("_")); o = z[c].astype(np.float32); u = g * RAYONS[j] / PIX / 2 - 0.25; A[i, co, j] = np.interp(u, np.arange(o.shape[1]), o[0]); D[i, co, j] = np.interp(u, np.arange(o.shape[1]), o[1])
    return A, D


def valeur(M, i, a, r):
    """Lecture d'un tableau d'avis aux azimuts a (degrés dans la photo) et distances r : interpolation simple."""
    c = (a < 0).astype(int); u = (np.where(c == 1, a + COTE[1], a - COTE[0])) / 0.25; v = np.log(np.maximum(r, 1.0) / RAYONS[0]) / np.log(1.12); ok = (u >= 0) & (u <= M.shape[3] - 1.001) & (v >= -0.5) & (v <= len(RAYONS) - 0.5)
    u = np.clip(u, 0, M.shape[3] - 1.001); v = np.clip(v, 0, len(RAYONS) - 1.001); u0, v0 = u.astype(int), v.astype(int); fu, fv = u - u0, v - v0; m = M[i]
    return np.where(ok, (m[c, v0, u0] * (1 - fu) + m[c, v0, u0 + 1] * fu) * (1 - fv) + (m[c, v0 + 1, u0] * (1 - fu) + m[c, v0 + 1, u0 + 1] * fu) * fv, np.nan)


CACHE, MAXI = 0.35, 3.0                                             # part des photos où un vrai tronc est caché ; poids le plus fort d'une photo


def poids(v):
    """Avis d'une photo -> poids pour (+) ou contre (-, borné : le tronc peut être caché)."""
    p = 1 / (1 + np.exp(-np.clip(v, -12, 12))); return np.minimum(np.log(CACHE + (1 - CACHE) * 2 * p / np.maximum(1 - p, 1e-4)), MAXI)


def voisines(P, C, portee=11.2):
    from scipy.spatial import cKDTree
    return cKDTree(C[:, :2]).query_ball_point(P, portee)


def somme(M, G, I):
    """Somme des avis des photos I aux points G."""
    S = np.zeros(len(G)); n = np.zeros(len(G), int)
    for i in I:
        v = valeur(M, i, *azimut(i, G)); ok = np.isfinite(v); S[ok] += poids(v[ok]); n += ok
    return S, n


def recaler(tour=1):
    """Place exacte des troncs relevés à l'œil : le meilleur point à moins de 90 cm, en restant sur le rayon de la photo où ils ont été lus."""
    import chaussee_photos as cp
    M, D = avis(tour); C = cp.poses()[2]; T, _ = releves(); g = np.arange(-0.9, 0.901, 0.05); G0 = np.array([(x, y) for x in g for y in g if x * x + y * y < 0.82]); out = []
    for e in T:
        d = np.hypot(*(C[:, :2] - e["xy"]).T); I = np.flatnonzero((d > 2.3) & (d < 11.2))
        if len(I) < 2:
            continue
        G = e["xy"] + G0; S, n = somme(M, G, I)
        if e["photo"] >= 0 and e["sur"]:
            v = e["xy"] - C[e["photo"], :2]; v = v / np.hypot(*v); S = S - 0.5 * (G0 @ np.array([v[1], -v[0]]) / 0.15) ** 2 - 0.5 * (G0 @ v / 0.6) ** 2
        else:
            S = S - 0.5 * (G0 ** 2).sum(1) / 0.6 ** 2
        k = int(S.argmax()); V = np.array([valeur(M, i, *azimut(i, G[k:k + 1]))[0] for i in I]); p = np.sort(1 / (1 + np.exp(-V[np.isfinite(V)])))[::-1]; out.append((e["id"], *G[k], float(p[:2].mean()) if len(p) > 1 else 0.0, np.hypot(*G0[k]), len(p), float(e["sur"]), e["pk"]))
    note = np.array([o[3] for o in out]); sur = np.array([o[6] for o in out]) > 0; dep = np.array([o[4] for o in out]); np.savez(TRAVAIL / "recales.npz", id=np.array([o[0] for o in out]), xy=np.array([o[1:3] for o in out]), note=note)
    print(len(out), "troncs relevés vus par deux photos au moins ; note > 0,5 :", round(float((note[sur] > 0.5).mean()), 2), "; déplacés de", np.percentile(dep[sur & (note > 0.5)], [50, 90]).round(2), "m")


def grille(pk0, pk1, pas=0.10, large=(-0.3, 7.0)):
    """Points du sol des deux côtés, de 30 cm dans l'enrobé à 7 m du bord."""
    import plantes_du_bord as pb
    pk, B = pb.bords(); s = np.arange(pk0, pk1, pas); b = np.arange(large[0], large[1] + 1e-6, pas); axe = np.column_stack([np.interp(s, pk, B["axe"][:, k]) for k in (0, 1)]); out = []
    for c in ("gauche", "droite"):
        E = np.column_stack([np.interp(s, pk, B[c][:, k]) for k in (0, 1)]); n = E - axe; n /= np.hypot(*n.T)[:, None]; out.append((E[:, None] + n[:, None] * b[None, :, None]).reshape(-1, 2))
    return np.vstack(out)


ECHO, JEU, RECALE = 0.28, 0.22, 0.30                               # m : de part et d'autre d'un tronc, le réseau hésite encore ; erreur de place admise d'une photo à l'autre ; rayon où la place est affinée


def pics(M):
    """Avis d'une photo (côté, distance, azimut) réduits à leurs pics : un tronc ne vote qu'à sa vraie place, à 22 cm près. Sans cela chacun
    laissait des échos à 45 cm de part et d'autre, retrouvés de photo en photo (29/12/2026, bouquet de pins du PK 4736)."""
    from scipy.ndimage import maximum_filter1d
    out = np.minimum(M, -2.2)
    for c in range(M.shape[0]):
        for j, r in enumerate(RAYONS):
            pas = np.radians(0.25) * r; e = max(int(round(ECHO / pas)), 1); t = int(np.ceil(JEU / pas)); m = M[c, j]; k = np.flatnonzero((m >= maximum_filter1d(m, 2 * e + 1)) & (m > -2.2))
            for d in range(-t, t + 1):
                q = k + d; w = (q >= 0) & (q < len(m)); np.maximum.at(out[c, j], q[w], np.minimum(m[k[w]], m[q[w]] + 1.5) - 0.9 * (d / max(t, 1)) ** 2)
    return out


def _choisir(pk0, pk1, tour, seuil):
    """Troncs d'un morceau de route : les meilleurs points un à un, chacun effaçant ses traces sur les photos qui le montrent."""
    import chaussee_photos as cp
    from scipy.spatial import cKDTree
    A, D = avis(tour); C = cp.poses()[2]; G = grille(pk0 - 12, pk1 + 12); I = np.flatnonzero(cKDTree(G).query(C[:, :2])[0] < 11.2); V = np.full((len(I), len(G)), np.nan, np.float32)
    P = {i: pics(A[i])[None] for i in I}; ici = []
    for a, i in enumerate(I):
        az, r = azimut(i, G); k = np.flatnonzero((r > 2.3) & (r < 11.2)); v = valeur(P[i], 0, az[k], r[k]); k, v = k[np.isfinite(v)], v[np.isfinite(v)]; V[a, k] = poids(v); ici.append((k, az[k].astype(np.float32), r[k].astype(np.float32)))
    S = np.nansum(V, 0); n = np.isfinite(V).sum(0); S[n < 2] = -9; T = cKDTree(G); out = []; brut = np.zeros(len(G), np.float32)
    for a, i in enumerate(I):                                                # la place exacte vient des avis entiers, les pics ne servent qu'à choisir
        k, az, r = ici[a]; brut[k] += np.nan_to_num(poids(valeur(A, i, az, r)))
    while True:
        q = int(S.argmax())
        if S[q] < seuil:
            break
        # au plus près : point moyen des voisins presque aussi bons
        k = np.array(T.query_ball_point(G[q], RECALE)); w = brut[k]; w = np.exp(1.5 * (w - w.max()) + 0.7 * (S[k] - S[q])); p = (G[k] * w[:, None]).sum(0) / w.sum(); pour = [a for a in range(len(I)) if np.isfinite(V[a, q]) and V[a, q] > 0.7]
        dia = [x for x in (float(valeur(D, I[a], *azimut(I[a], p[None]))[0]) for a in pour) if np.isfinite(x)]; diam = float(np.exp(np.median(dia))) if dia else 0.15; out.append((*p, S[q], len(pour), int(n[q]), diam))
        for a in pour:                                                       # ses traces : sa largeur et 12 cm de chaque côté, à toutes les distances
            i = I[a]; az, r = azimut(i, p[None]); c = int(az[0] < 0); u = (az[0] + COTE[1] if c else az[0] - COTE[0]) / 0.25; du = np.degrees((0.5 * diam + 0.12) / r[0]) / 0.25; u0, u1 = int(max(u - du, 0)), int(u + du) + 2; P[i][0, c, :, u0:u1] = np.minimum(P[i][0, c, :, u0:u1], -4.0)
            k, azk, rk = ici[a]; m = np.abs((azk - az[0] + 180) % 360 - 180) < (du + 2) * 0.25; km = k[m]; v = np.fmin(poids(valeur(P[i], 0, azk[m], rk[m])), V[a, km]); S[km] += v - V[a, km]; V[a, km] = v
        S[T.query_ball_point(p, 0.22 + 0.5 * diam)] = -9; S[T.query_ball_point(G[q], 0.22)] = -9
    return out


def _part(a):
    return _choisir(*a)


def _tous(tour, seuil, fils):
    """Troncs de toute la route : x, y, note, photos pour, photos, diamètre, PK final, écart à l'axe, distance au bord."""
    import multiprocessing as mp
    import plantes_du_bord as pb
    B = pb.bords(); bouts = [(a, a + 250.0, tour, seuil) for a in np.arange(-120, 6160, 250.0)]
    with mp.get_context("spawn").Pool(fils) as pool:
        L = pool.map(_part, bouts, 1)
    R = []
    for (a, z, *_), l in zip(bouts, L):
        if l:
            q = np.array(l); pk, t, b, _ = pb.au_bord(q[:, :2], B); k = (pk >= a) & (pk < z) & (b > -0.25); R.append(np.column_stack([q, pk, t, b])[k])
    R = np.vstack(R); return R[np.argsort(R[:, 6], kind="stable")]


def choisir(tour=2, seuil=2.0, fils=3):
    import time
    t0 = time.time(); R = _tous(tour, seuil, fils)
    with open(SORTIE if tour == 2 else TRAVAIL / "choix1.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n"); w.writerow(["x_l93", "y_l93", "diametre_m", "note", "photos_pour", "photos", "pk_m", "ecart_axe_m", "bord_m"])
        w.writerows([f"{r[0]:.2f}", f"{r[1]:.2f}", f"{r[5]:.2f}", f"{r[2]:.1f}", int(r[3]), int(r[4]), f"{r[6]:.1f}", f"{r[7]:.2f}", f"{r[8]:.2f}"] for r in R)
    b = R[:, 8]; print(len(R), "troncs ;", {f"{x}-{y} m": int(((b >= x) & (b < y)).sum()) for x, y in ((-0.3, 1.5), (1.5, 3), (3, 4.5), (4.5, 7))}, "; diamètres", np.percentile(R[:, 5], [10, 50, 90]).round(2), f"; {time.time() - t0:.0f} s")


# ---------------------------------------------------------------- 4. emploi par 10b : chaque houppier retrouve son vrai tronc
VU_M, NOTE_MIN, NOTE_SEUL = 3.2, 2.9, 4.2                        # largeur où un tronc non trouvé n'existe pas ; note retenue si le laser montre un arbre là, ou sans lui
SANS_PREUVE = 6.0                                          # note exigée d'un tronc que rien ne montre nettement (contrôle à l'œil de 24 cas, 29/12/2026)


PROFONDEUR = REF / "troncs_profondeur.csv"                  # inventaire mesuré sur les cartes de profondeur (troncs_profondeur.py, 29/12/2026) : il remplace celui d'avant
TROP_MINCE = 1.06                                          # largeurs lues sur deux bords flous (largeur_troncs.py) : un peu faibles, contrôle par les cartes de profondeur sur 110 troncs


def diametre(mesure, accord, attendu, oeil=np.nan):
    """Diamètre retenu : moyenne (géométrique) de la largeur mesurée sur les photos, du diamètre lu à l'œil et du diamètre courant pour cette hauteur ;
    chacun compte selon sa sûreté. accord > 1 : largeur tirée des cartes de profondeur (1,5 : deux photos ; 1,2 : une seule)."""
    mesure, accord, attendu, oeil = (np.asarray(x, float) for x in (mesure, accord, attendu, oeil)); a = np.where(np.isfinite(mesure), np.where(accord > 1.4, 40.0, np.where(accord > 1.1, 20.0, np.where(accord >= 0.75, 8.0, np.where(accord >= 0.5, 4.0, 2.0)))), 0.0); b = np.where(np.isfinite(oeil), 8.0, 0.0); c = 5.0; mesure = np.where(accord > 1.1, mesure, TROP_MINCE * mesure)
    return np.exp((a * np.log(np.where(a > 0, mesure, 1.0)) + b * np.log(np.where(b > 0, 0.95 * oeil, 1.0)) + c * np.log(attendu)) / (a + b + c))


def candidats():
    """Troncs trouvés, assez bien notés, sans les poteaux ni les panneaux relevés : (n, 10) x, y, largeur mesurée, note, distance au bord, accord des photos, PK final, place affinée (x, y), gardé (places_troncs.py)."""
    from scipy.spatial import cKDTree
    L = list(csv.DictReader(open(SORTIE, encoding="utf-8"))); P = np.array([[float(r.get(k) or "nan") for k in ("x_l93", "y_l93", "largeur_m", "note", "bord_m", "accord", "pk_m", "x_fin", "y_fin", "garde")] for r in L]); b = P[:, 4]
    sans_preuve = np.array([r.get("garde") == "1" and not r.get("vu_de") for r in L]) & (P[:, 3] < SANS_PREUVE)                # visible nettement sur aucune photo, et note faible : buisson ou paroi, 13 fois sur 16
    P = P[~sans_preuve & np.isfinite(P[:, 2]) & (P[:, 3] >= np.where(b < 0.25, 5.5, np.where(b < 0.8, 4.0, NOTE_MIN)))]                                                                                            # au ras de la route : seulement les plus sûrs
    X = np.array([[float(o["x_l93"]), float(o["y_l93"])] for o in csv.DictReader(open(REF / "releve_objets.csv", encoding="utf-8")) if o["x_l93"] and o["type"].startswith(("poteau", "panneau", "borne", "barriere", "garde_corps", "citerne"))])
    fin = np.where(np.isfinite(P[:, 7:9]), P[:, 7:9], P[:, :2]); return P[(cKDTree(X).query(P[:, :2])[0] > 0.6) & (_poteaux().query(fin)[0] > 0.75)]      # la place affinée tombe parfois sur le poteau voisin : c'était lui


def _poteaux():
    """Poteaux relevés et jambes de force (un point tous les 20 cm, du pied au poteau) : aucun tronc à leur place."""
    from scipy.spatial import cKDTree
    O = {o["id"]: (float(o["x_l93"]), float(o["y_l93"])) for o in csv.DictReader(open(REF / "releve_objets.csv", encoding="utf-8")) if o["x_l93"] and o["type"].startswith("poteau")}; Q = [np.array(list(O.values()))]
    for j in json.loads((REF / "releve_permanent.json").read_text(encoding="utf-8")).get("jambes_de_force", []):
        if j["poteau"] in O and j["pied"] in O:
            a, b = np.array(O[j["poteau"]]), np.array(O[j["pied"]]); Q.append(a + np.linspace(0, 1, 8)[:, None] * (b - a))
    f = REF / "plantes_corrigees.json"                                       # objets que la lecture des photos a pris pour des troncs, relus à l'œil
    for e in json.loads(f.read_text(encoding="utf-8")).get("faux_troncs", []) if f.exists() else []:
        a = np.linspace(0, 2 * np.pi, 9)[:-1]; Q.append(np.array([e["x_l93"], e["y_l93"]]) + np.vstack([[0.0, 0.0], 0.6 * e["rayon_m"] * np.column_stack([np.cos(a), np.sin(a)])]))
    return cKDTree(np.vstack(Q))


def troncs(ancien=False):
    """Vrais troncs, chacun une seule fois, à sa place : (n, 6) x, y, largeur mesurée, note, distance au bord, accord des photos."""
    from scipy.spatial import cKDTree
    if PROFONDEUR.exists() and not ancien:
        L = [r for r in csv.DictReader(open(PROFONDEUR, encoding="utf-8")) if r["garde"] == "1"]; P = np.array([(float(r["x_l93"]), float(r["y_l93"]), float(r["diametre_m"]), float(r["note"]), float(r["bord_m"]), (1.5 if int(r["photos"]) > 1 else 1.2) if r["source"] == "profondeur" else 1.15) for r in L]); return _sans_remarquables(_sans_doublons(_relus(P)))
    if not SORTIE.exists():
        return np.zeros((0, 6))
    P = candidats(); fin = np.isfinite(P[:, 9]).all()
    if fin:                                                                  # places_troncs.py est passé : ni doublon ni fantôme, places au centimètre
        P = P[P[:, 9] > 0]; P[:, :2] = P[:, 7:9]
    P = P[np.argsort(-P[:, 3]), :6]; garde = np.ones(len(P), bool)                   # copies d'un même tronc, à 30 ou 50 cm du vrai : la moins bien notée s'en va ; deux brins d'une vraie cépée, aussi bien notés l'un que l'autre, restent
    for i, j in sorted(cKDTree(P[:, :2]).query_pairs(0.55)) if not fin else []:
        if garde[i] and (P[j, 3] < 0.8 * P[i, 3] or np.hypot(*(P[i, :2] - P[j, :2])) < (P[i, 2] + P[j, 2]) / 2 + 0.10):
            garde[j] = False
    return _sans_remarquables(P[garde])


def relus():
    """Troncs relus à l'œil sur deux photos (troncs_relus.csv, et les faux troncs de plantes_corrigees.json) : faux (n, 3) x, y, rayon ; vrais (m, 5) x, y, diamètre, pente vers l'est et vers le nord (NaN : non lue)."""
    f, g = REF / "plantes_corrigees.json", REF / "troncs_relus.csv"; F = [(e["x_l93"], e["y_l93"], e["rayon_m"]) for e in json.loads(f.read_text(encoding="utf-8")).get("faux_troncs", [])] if f.exists() else []; W = []
    for r in csv.DictReader(open(g, encoding="utf-8")) if g.exists() else []:
        if r["avis"] == "faux":
            F.append((float(r["x_l93"]), float(r["y_l93"]), float(r["rayon_m"])))
        else:
            W.append(tuple(float(r[k] or "nan") for k in ("x_l93", "y_l93", "diametre_m", "pente_est", "pente_nord")))
    return np.array(F, float).reshape(-1, 3), np.array(W, float).reshape(-1, 5)


def _relus(P):
    """Les faux troncs s'en vont ; les vrais que la mesure a mal placés ou mal mesurés prennent la place lue (accord 2)."""
    F, W = relus()
    for x, y, r in F:
        P = P[np.hypot(P[:, 0] - x, P[:, 1] - y) > r]
    if len(W):
        import plantes_du_bord as pb
        b = pb.au_bord(W[:, :2], pb.bords())[2]; d = np.hypot(P[:, None, 0] - W[None, :, 0], P[:, None, 1] - W[None, :, 1]).min(1); P = np.vstack([P[d > 0.35], np.column_stack([W[:, :3], np.full(len(W), 9.0), b, np.full(len(W), 2.0)])])
    return P


def _sans_doublons(P):
    """Deux mesures du même tronc, que l'ajustement sur les photos a ramenées au même endroit : la mieux vue reste (29/12/2026 : deux gros fûts l'un dans l'autre aux PK 238, 433, 703, 3944, 4606)."""
    from scipy.spatial import cKDTree
    P = P[np.lexsort((-P[:, 3], -P[:, 5]))]; garde = np.ones(len(P), bool)
    for i, j in sorted(cKDTree(P[:, :2]).query_pairs(0.8)):
        if garde[i] and garde[j] and np.hypot(*(P[i, :2] - P[j, :2])) < 0.45 * (P[i, 2] + P[j, 2]):
            garde[j] = False
    return P[garde]


def accord(xy, portee=0.35):
    """Accord des photos sur le tronc le plus proche de chaque point (0 : aucun tronc vu là)."""
    from scipy.spatial import cKDTree
    P = troncs()
    if not len(P):
        return np.zeros(len(xy))
    d, k = cKDTree(P[:, :2]).query(xy); return np.where(d < portee, P[k, 5], 0.0)


def _sans_remarquables(P):
    f = REF / "arbres_remarquables.json"
    for e in json.loads(f.read_text(encoding="utf-8"))["arbres"] if f.exists() else []:                  # arbres posés un par un : leurs troncs sont déjà là
        P = P[np.hypot(P[:, 0] - e["x_l93"], P[:, 1] - e["y_l93"]) > max(e["vide_m"], 1.2)]
    return P


def lignes_de_vue(sol):
    """Regards des photos vers les troncs qu'elles montrent (colonne vu_de) : appareil (m, 3), tronc (m, 2) et altitude de son pied."""
    import chaussee_photos as cp
    if not SORTIE.exists():
        return np.zeros((0, 3)), np.zeros((0, 2)), np.zeros(0)
    ids, _, C, _ = cp.poses(); C = {i[:8]: c for i, c in zip(ids, C)}; f, x, y = (PROFONDEUR, "x_l93", "y_l93") if PROFONDEUR.exists() else (SORTIE, "x_fin", "y_fin"); L = [(C[p], float(r[x]), float(r[y])) for r in csv.DictReader(open(f, encoding="utf-8")) if r.get("garde") == "1" for p in (r.get("vu_de") or "").split() if p in C]
    A = np.array([a for a, _, _ in L]).reshape(-1, 3); T = np.array([[x, y] for _, x, y in L]).reshape(-1, 2); F = relus()[0]; vrai = np.ones(len(T), bool)
    for x, y, r in F:                                                                 # aucun regard à dégager vers un tronc qui n'existe pas
        vrai &= np.hypot(T[:, 0] - x, T[:, 1] - y) > r
    A, T = A[vrai], T[vrai]; zt = sol(T) if len(T) else np.zeros(0); ok = np.isfinite(zt); return A[ok], T[ok], zt[ok]


def encore_caches(P, haut, rayons, lignes):
    """Modèles déjà posés qui cachent encore un tronc vu sur les photos. P (n, 3) : pied du modèle ; haut (n) : sa hauteur ; rayons (n, 10) : son profil. Rend, par modèle,
    la hauteur à dégager au-dessus de son pied (0 : ne cache rien) et celle à ne pas dépasser (inf : sans objet)."""
    from scipy.spatial import cKDTree
    A, T, zt = lignes; n = len(P); mini, maxi = np.zeros(n), np.full(n, np.inf); K = cKDTree(P[:, :2]); large = rayons.max(1); r = np.linspace(0.04, 1.0, 40)
    for a, p, zp in zip(A, T, zt):
        d = p - a[:2]; l = float(np.hypot(*d)); v = np.array(K.query_ball_point(a[:2] + 0.5 * d, 0.5 * l + 3.0), int); w = P[v, :2] - a[:2]; t = np.abs(w @ np.array([-d[1], d[0]])) / l; v = v[t < 0.75 * large[v]]
        if not len(v):
            continue
        for h in (0.9, 1.4, 1.9):
            Q = a + (r * (1 - 0.12 / l))[:, None] * (np.array([p[0], p[1], zp + h]) - a); e = Q[:, None] - P[v][None]; f = e[..., 2] / haut[v]; q = np.hypot(e[..., 0], e[..., 1]) < 0.75 * rayons[v][np.arange(len(v))[None], np.clip((f * 10).astype(int), 0, 9)]; q &= (f > 0) & (f < 1); m = q.sum(0) * l / 40 > 0.25
            if m.any():
                y = np.where(q[:, m], e[:, m, 2], np.nan); np.maximum.at(mini, v[m], np.nanmax(y, 0) + 0.15); np.minimum.at(maxi, v[m], np.nanmin(y, 0) - 0.05)
    return mini, maxi


def degager(c, R, H, z, buis, sol):
    """Ce que les troncs visibles sur les photos exigent des autres plantes et de leur propre feuillage. Entre une photo et un tronc qu'elle montre
    (colonne vu_de de troncs_photos.csv), rien ne cache le tronc de 0,6 à 2 m du sol : le vrai feuillage est plus haut, ou assez clair pour qu'on
    voie au travers, ce que les modèles du jeu, plus pleins, ne permettent pas.
    c, R, H, z : centre du houppier, rayon, hauteur et altitude du pied ; sol(xy) : altitude du terrain. Rend, par plante, la hauteur sous laquelle un
    arbre n'a plus de feuillage (0 : sans objet) et celle qu'un buisson ne dépasse pas (inf : sans objet), puis le nombre de lignes de vue."""
    from scipy.spatial import cKDTree
    n = len(H); mini, maxi = np.zeros(n), np.full(n, np.inf)
    A, T, zt = lignes_de_vue(sol); large = 0.8 * 1.12 * np.maximum(R, 0.12 * H); K = cKDTree(c)
    for a, p, zp in zip(A, T, zt):
        d = p - a[:2]; l = float(np.hypot(*d)); e = d / l; v = np.array(K.query_ball_point(a[:2] + 0.5 * d, 0.5 * l + 4.0), int); w = c[v] - a[:2]; u = w @ e; t = np.abs(w @ np.array([-e[1], e[0]])); r = large[v]; m = (t < r) & np.isfinite(z[v]); v, u, r = v[m], u[m], np.sqrt(r[m] ** 2 - t[m] ** 2)
        u0, u1 = np.clip(u - r, 0.0, l), np.clip(u + r, 0.0, l - 0.10); m = u1 - u0 > 0.25; v, u0, u1 = v[m], u0[m], u1[m]                      # au moins 25 cm de feuillage traversés avant le tronc
        for h, haut in ((2.0, True), (0.6, False)):
            f = [a[2] + q / l * (zp + h - a[2]) - z[v] for q in (u0, u1)]
            if haut:
                np.maximum.at(mini, v, np.maximum(*f) + 0.10)
            else:
                np.minimum.at(maxi, v, np.minimum(*f) - 0.05)
    return np.where(buis, 0.0, np.maximum(mini, 0.0)), np.where(buis, maxi, np.inf), len(A)


def poser(V, B):
    """Range les pieds des arbres du bord sur les troncs vus. Rend V (complété) et un bilan.

    - arbre relevé à l'œil : remis à la place où plusieurs photos se recoupent, puis sur le tronc trouvé à moins de 90 cm ;
    - arbre du laser seul : prend le tronc libre qui lui va le mieux (distance au houppier, grosseur attendue, note) ;
    - arbre du laser sans tronc trouvé tout près de la route, où les photos voient tout : son houppier reste, sans tronc (forme « - ») ; plus loin,
      un pied mince à la place supposée, trop mince pour être heurté ;
    - tronc sûr sans houppier libre : un fût de plus, qui monte dans le feuillage des voisins."""
    from scipy.optimize import linear_sum_assignment
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    from scipy.spatial import cKDTree
    import plantes_du_bord as pb
    import inclinaison_troncs
    P = troncs(); n = len(V["H"])
    if not len(P):
        return V, {}
    # NDO (29/12/2026) : un tronc penché n'est pas sous son houppier. Place du houppier attendue d'après le penchant mesuré : il suit le tronc jusqu'à 5 m, puis se redresse à moitié.
    pente = np.nan_to_num(inclinaison_troncs.lire(P[:, :2])); monte = lambda j: (lambda z: np.minimum(z, 5.0) + 0.5 * np.maximum(z - 5.0, 0.0))(0.5 * (V["base"][j] + V["H"][j])); tete = lambda k, j: P[k, :2] + pente[k] * monte(j)  # noqa: E731
    buis = np.array([e.startswith("buisson") for e in V["ess"]]) | (V["H"] < 2.5); T = cKDTree(P[:, :2]); libre = np.ones(len(P), bool); loi = np.array([float(pb.diametre(e, max(h, 1.0))) for e, h in zip(V["ess"], V["H"])])

    def assortir(I, cout):
        """Assortiment de coût total le plus faible, groupe par groupe."""
        i, k, c = (np.array([e[q] for e in cout]) for q in range(3)); out = {}
        if not len(i):
            return out
        G = coo_matrix((np.ones(len(i)), (i, n + k)), shape=(n + len(P),) * 2); g = connected_components(G, False)[1]; o = np.argsort(g[i], kind="stable"); i, k, c = i[o], k[o], c[o]
        for m in np.split(np.arange(len(i)), np.flatnonzero(np.diff(g[i])) + 1):
            a, ia = np.unique(i[m], return_inverse=True); b, ib = np.unique(k[m], return_inverse=True); M = np.full((len(a), len(b) + len(a)), 9.0); M[:, len(b):] = 1.0; M[ia, ib] = c[m]; r, q = linear_sum_assignment(M)
            out.update({int(a[x]): int(b[y]) for x, y in zip(r, q) if y < len(b) and M[x, y] < 1.0})
        return out
    # 1. arbres relevés à l'œil
    A = np.flatnonzero(V["photo"] & ~buis); ou = {o["id"]: (float(o["x_l93"]), float(o["y_l93"])) for o in csv.DictReader(open(REF / "releve_objets.csv", encoding="utf-8")) if o["x_l93"]}; f = lambda v: float(v) if v else np.nan  # noqa: E731
    L = [r for r in csv.DictReader(open(REF / "troncs_releves.csv", encoding="utf-8")) if r["id"] in ou]; d, j = cKDTree(V["xy"][A]).query(np.array([ou[r["id"]] for r in L]), distance_upper_bound=0.3); dep = []; mes = np.full((n, 2), np.nan)
    for r, dd, k in zip(L, d, j):
        if np.isfinite(dd):
            i = A[k]; v = np.array([float(r["x_l93"]), float(r["y_l93"])]) - V["xy"][i]; dep.append(np.hypot(*v)); V["xy"][i] += v; mes[i] = f(r["largeur_m"]), f(r["accord"])
    q = assortir(A, [(i, k, np.hypot(*(P[k, :2] - V["xy"][i])) / 0.9) for i in A for k in T.query_ball_point(V["xy"][i], 0.9)])
    for i, k in q.items():
        V["xy"][i] = P[k, :2]; libre[k] = False
        if not np.isfinite(mes[i, 0]) or P[k, 5] > mes[i, 1]:
            mes[i] = P[k, 2], P[k, 5]
    V["diam"][A] = diametre(mes[A, 0], mes[A, 1], loi[A], V["diam"][A])
    vides = REF / "troncs_releves_vides.csv"; vides = {r["id"] for r in csv.DictReader(open(vides, encoding="utf-8"))} if vides.exists() else set(); reste = [int(A[k]) for r, dd, k in zip(L, d, j) if np.isfinite(dd) and r["id"] in vides and int(A[k]) not in q]; egares = len(reste)          # relevé à l'œil là où les photos voient à travers : son tronc est à côté
    q3 = assortir(reste, [(i, k, np.hypot(*(P[k, :2] - V["xy"][i])) / 2.4 + 0.3 * abs(np.log(P[k, 2] / max(float(V["diam"][i]), 0.05)))) for i in reste for k in T.query_ball_point(V["xy"][i], 2.2) if libre[k]])
    for i, k in q3.items():
        V["xy"][i] = P[k, :2]; libre[k] = False; V["diam"][i] = diametre(P[k, 2], P[k, 5], loi[i])
    V["forme"][[i for i in reste if i not in q3]] = "-"
    for i in A:                                                             # arbre à plusieurs troncs : les troncs voisins sont les siens
        if V["forme"][i][:1] == "B":
            libre[T.query_ball_point(V["xy"][i], 0.9)] = False
    # 2. arbres du laser
    L = np.flatnonzero(~V["photo"] & ~buis & (V["H"] >= 3.5)); C = []
    for i in L:
        lim = 0.8 + 0.75 * V["R"][i] + 0.12 * V["H"][i]
        for k in T.query_ball_point(V["c"][i], lim + 0.45 * float(monte(i))):
            if libre[k] and np.hypot(*(tete(k, i) - V["c"][i])) < lim:
                C.append((i, k, 0.65 * np.hypot(*(tete(k, i) - V["c"][i])) / lim + 0.25 * min(abs(np.log(P[k, 2] / loi[i])), 1.2) + 0.03 * (V["etage"][i] - 1) + 0.04 * max(4.5 - P[k, 3], 0.0)))
    q2 = assortir(L, C); pris = np.zeros(n, bool)
    for i, k in q2.items():
        V["xy"][i] = P[k, :2]; V["diam"][i] = diametre(P[k, 2], P[k, 5], loi[i]); V["photo"][i] = True; pris[i] = True; libre[k] = False
    # 2 bis. entre voisins de même sorte, chaque tronc mesuré prend le houppier qui se trouve au bout de son penchant (hauteur, rayon et base vont avec le houppier)
    ici, k = T.query(V["xy"]); J = np.flatnonzero((ici < 0.05) & ~buis & (V["H"] >= 3.0)); k = k[J]; pin = np.array(["pin" in V["ess"][j] for j in J]); TJ = cKDTree(V["c"][J]); C = []; lim = 0.8 + 0.75 * V["R"][J] + 0.12 * V["H"][J]
    for a, (j, m) in enumerate(zip(J, k)):
        for c in {a, *TJ.query_ball_point(tete(m, j), 5.0)}:
            q = J[c]
            if pin[c] == pin[a]:
                C.append((a, c, min(0.65 * np.hypot(*(tete(m, q) - V["c"][q])) / lim[c], 2.0) + 0.45 * min(abs(math.log(max(float(V["diam"][j]) if np.isfinite(V["diam"][j]) else float(loi[j]), 0.05) / loi[q])), 1.5) + 0.1 * (c != a)))
    echange = np.arange(len(J))
    if C:
        from scipy.sparse import csr_matrix
        i_, c_, v_ = (np.array([e[q] for e in C]) for q in range(3)); g = connected_components(csr_matrix((np.ones(len(i_)), (i_, c_)), shape=(len(J),) * 2), False)[1]
        for m in np.unique(g):
            a = np.flatnonzero(g == m)
            if len(a) > 1:
                rang = np.full(len(J), -1); rang[a] = np.arange(len(a)); s = g[i_] == m; M = np.full((len(a),) * 2, 50.0); M[rang[i_[s]], rang[c_[s]]] = v_[s]; x, y = linear_sum_assignment(M); echange[a[x]] = a[y]
    for cle in ("c", "H", "R", "base", "etage"):
        V[cle][J] = V[cle][J[echange]].copy()
    # 3. sans tronc trouvé
    reste = L[~pris[L]]; b = pb.au_bord(V["xy"][reste], B)[2]; pres = reste[b < VU_M]; nus = pres[V["base"][pres] >= 1.3]; V["forme"][nus] = "-"; minces = np.concatenate([pres[V["base"][pres] < 1.3], reste[(b >= VU_M) & (b < 6.5)]]); V["diam"][minces] = np.minimum(loi[minces], 0.15)
    # 4. troncs sans houppier
    arbre = np.flatnonzero(~buis); TC = cKDTree(V["c"][arbre]); plus = []
    for k in np.flatnonzero(libre & (P[:, 4] < 6.0) & (P[:, 4] > 0.3) & (P[:, 3] >= NOTE_SEUL)):
        v = [arbre[j] for j in TC.query_ball_point(P[k, :2], 3.0)]
        if not v:
            continue
        cime = max(V["H"][j] for j in v); i = v[int(np.argmin([np.hypot(*(V["c"][j] - P[k, :2])) for j in v]))]; H = float(np.clip((P[k, 2] - 0.03) / 0.013, 0.45 * cime, 0.85 * cime))
        if H < 2.6:
            continue
        plus.append(dict(xy=P[k, :2], c=P[k, :2] + (lambda g: g if np.hypot(*g) > 0.3 else 0.25 * (V["c"][i] - P[k, :2]))(pente[k] * min(0.8 * H, 6.0)), H=H, base=0.62 * H, R=max(0.13 * H, 0.5), diam=float(diametre(P[k, 2], P[k, 5], float(pb.diametre(V["ess"][i], H)))), etage=2, ess=V["ess"][i], photo=True, forme=""))
    if plus:
        V = {a: np.concatenate([v, np.array([e[a] for e in plus], dtype=v.dtype).reshape((len(plus),) + v.shape[1:])]) for a, v in V.items()}
    # 5. NDO (30/12/2026) : places relues à l'œil où il n'y a aucun tronc : le houppier reste, sans pied (il tient aux arbres voisins)
    KV, nus_relus = cKDTree(V["xy"]), 0
    for x, y, r in relus()[0]:
        for i in KV.query_ball_point((x, y), r):
            if not str(V["ess"][i]).startswith("buisson") and V["forme"][i] != "-" and T.query(V["xy"][i])[0] > 0.05:
                V["forme"][i] = "-"; nus_relus += 1
    return V, {"places_relues_sans_tronc": nus_relus, "troncs_vus_sur_photo": len(P), "arbres_releves_recales": len(dep), "releves_sans_tronc_a_leur_place": egares, "dont_remis_sur_un_tronc_voisin": len(q3), "decalage_median_m": round(float(np.median(dep)), 2) if dep else 0.0, "houppiers_laser_sur_un_vrai_tronc": len(q2), "houppiers_echanges_entre_voisins": int((echange != np.arange(len(J))).sum()), "houppiers_sans_tronc_visible": len(nus), "pieds_supposes": len(minces), "futs_ajoutes": len(plus)}


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "patchs_part":
        print(_patchs(int(a[1]), int(a[2]), int(a[3])), flush=True)
    elif a[0] == "patchs":
        sys.exit(patchs(int(a[1]) if len(a) > 1 else 1, int(a[2]) if len(a) > 2 else 3))
    elif a[0] == "apprendre":
        apprendre(int(a[1]) if len(a) > 1 else 1, int(a[2]) if len(a) > 2 else 14, int(a[3]) if len(a) > 3 else 2)
    elif a[0] == "lire":
        lire(int(a[1]), int(a[2]), int(a[3]))
    elif a[0] == "recaler":
        recaler(int(a[1]) if len(a) > 1 else 1)
    elif a[0] == "choisir":
        choisir(int(a[1]) if len(a) > 1 else 2, float(a[2]) if len(a) > 2 else 2.0, int(a[3]) if len(a) > 3 else 3)
