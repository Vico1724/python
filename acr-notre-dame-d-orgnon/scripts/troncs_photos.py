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
    k = 33; p = F.pad(L, (k // 2,) * 4, mode="replicate"); m = F.avg_pool2d(p, k, 1); v = F.avg_pool2d(p * p, k, 1) - m * m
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
