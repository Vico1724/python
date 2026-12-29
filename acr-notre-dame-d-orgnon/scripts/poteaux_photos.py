"""Place exacte des poteaux, panneaux et bornes relevés, par recoupement de plusieurs photos 360° (29/12/2026).

Pourquoi : le pied d'un poteau n'a été lu que sur une photo. Sa direction est sûre, sa distance non : un pied caché par l'herbe ou un sol mal
connu déplace le poteau de 1 à 2 m (PK 140 à gauche : 2,2 m du bord au lieu de 0,6). Un poteau est droit et presque vertical : sur une photo
déroulée à la bonne distance, ses deux bords restent alignés de 0,6 à 5,5 m de haut (penché de 7 % au plus). On cherche donc, autour de la
place lue, le point où toutes les photos voisines montrent ces deux bords. Même recherche pour le mât d'un panneau (plus fin) et pour une borne
(plus large et basse). Les cas ratés (jambes de force, poteau dans un mur, panneau à deux pieds) sont triangulés à la main : colonnes lues sur trois photos, accord à 3 cm près (`MAIN`).

  python scripts/poteaux_photos.py [noms…]    # mesure et écrit data/reference/poteaux_recales.json (photos nécessaires)
  python scripts/poteaux_photos.py ecrire     # reporte ces places dans data/reference/releve_objets.csv (place d'origine gardée dans le JSON)
"""
from __future__ import annotations

import csv
import functools
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent; REF = ROOT / "data" / "reference"; sys.path.insert(0, str(ROOT / "scripts")); sys.path.insert(0, str(ROOT / "scripts" / "outils"))
SORTIE, PIX = REF / "poteaux_recales.json", 0.03
LARGEURS = PENTES = H = np.zeros(1)                 # réglés objet par objet (regler)
MAIN = {"pot0194": (920099.70, 6256019.04), "pot0287": (920389.26, 6255860.25), "pot0319": (920493.48, 6255850.24), "pot0370": (920545.83, 6255809.48), "pot0409": (920627.91, 6255931.97),
        "pot0431": (920667.76, 6255922.32), "pot0429": (920656.12, 6255915.40), "pot0438": (920694.80, 6255869.52),
        "pan0584": (921418.64, 6255599.56), "bor0493": (921064.30, 6255750.59), "pan0425": (920645.79, 6255919.67), "pan0189": (920088.74, 6256013.41), "pan0283": (920385.82, 6255851.73), "bor0860": (921755.44, 6254399.29), "pan1200": (920927.39, 6253665.85)}
NOTE_MIN, GAIN_MIN = 0.4, 0.1                     # en dessous, la place lue est gardée ; une jambe de force aussi (le calcul trouve le poteau qu'elle étaie)


def regler(o):
    """Finesse, hauteurs et largeurs cherchées, selon l'objet."""
    global PIX, LARGEURS, PENTES, H
    if o["type"].startswith("poteau"):
        PIX, LARGEURS, PENTES, H = 0.03, np.array([0.12, 0.15, 0.18, 0.21, 0.24, 0.28, 0.33]), np.arange(-0.07, 0.071, 0.01), np.arange(5.5, 0.6, -0.03)
    elif o["type"] == "borne":
        PIX, LARGEURS, PENTES, H = 0.015, np.array([0.18, 0.22, 0.26, 0.30, 0.36]), np.arange(-0.06, 0.061, 0.015), np.arange(0.75, 0.12, -0.015)
    else:
        PIX, LARGEURS, PENTES, H = 0.015, np.array([0.045, 0.06, 0.075, 0.09, 0.12]), np.arange(-0.06, 0.061, 0.015), np.arange(min(1.9, float(o["hauteur_m"] or 2) * 0.62), 0.25, -0.015)
    _bande.cache_clear()


def a_recaler(o):
    return o["type"].startswith("poteau") or (o["type"] in ("panneau", "borne") and "clou" not in o["desc"] and (float(o["bord_m"]) < 7 or o["id"] in MAIN))


@functools.lru_cache(maxsize=64)
def _bande(i, r100, a10, n):
    """Logarithme de la clarté, déroulée à la distance r de la photo i : lignes de 5,5 à 0,6 m de haut, colonnes de 3 cm autour de l'azimut a."""
    import cv2
    import chaussee_photos as cp
    import troncs_photos as tp
    r = r100 / 100; _, q, C, _ = cp.poses(); c = C[i]; w = q[i, 0] + np.radians(a10 / 10) + (np.arange(n) - (n - 1) / 2) * PIX / r; x, y = c[0] + r * np.sin(w), c[1] + r * np.cos(w); z = cp._mnt()(x, y); P = np.empty((len(H), n, 3)); P[..., 0] = x; P[..., 1] = y; P[..., 2] = z + H[:, None]
    az, el, _ = cp.projeter(P.reshape(-1, 3), q[i], c); f = 4 if r > 7.0 else 8 if r > 3.6 else 16; im = tp.photo(i)[f]; h, L = im.shape[:2]
    v = cv2.remap(im, ((az / 360 + 0.5) * L - 0.5).astype(np.float32).reshape(len(H), n), ((0.5 - el / 180) * h - 0.5).astype(np.float32).reshape(len(H), n), cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP); return np.log(v.astype(np.float32) @ np.array([0.1, 0.7, 0.2], np.float32) + 6.0)


def colonnes(i, r, a, demi):
    """Force d'un poteau, colonne par colonne (3 cm), autour de l'azimut a de la photo i, à la distance r : (écarts du pied en m, force par largeur)."""
    n = int(2 * demi / PIX) // 2 * 2 + 1; L = _bande(i, int(round(100 * r)), int(round(10 * a)), n); g = np.zeros_like(L); g[:, 1:-1] = L[:, 2:] - L[:, :-2]; g = np.clip(g, -0.5, 0.5); u = (np.arange(n) - (n - 1) / 2) * PIX; mieux = np.full((len(LARGEURS), n), -9.0)
    for p in PENTES:
        d = np.round(p * H / PIX).astype(int); j = np.clip(np.arange(n)[None] + d[:, None], 0, n - 1); G = np.take_along_axis(g, j, 1); A, Sg = np.abs(G).mean(0), G.mean(0); fond = np.convolve(np.pad(A, 25, mode="edge"), np.ones(51) / 51, "valid") + 0.012
        for k, w in enumerate(LARGEURS):
            a0, a1 = np.interp(u - w / 2, u, A / fond), np.interp(u + w / 2, u, A / fond); s0, s1 = np.interp(u - w / 2, u, Sg / fond), np.interp(u + w / 2, u, Sg / fond); f = np.minimum(np.maximum(a0, 1.5 * np.abs(s0)), np.maximum(a1, 1.5 * np.abs(s1))) - 1.0 + 0.25 * np.clip(-s0 * s1, 0, 1); mieux[k] = np.maximum(mieux[k], f - 1.5 * abs(p))
    return u, mieux


def photos_voisines(p, n=9, loin=14.0):
    import chaussee_photos as cp
    _, _, C, _ = cp.poses(); d = np.hypot(*(C[:, :2] - p).T); return [int(i) for i in np.argsort(d)[:n] if 1.8 < d[i] < loin]


def recaler(o):
    """(position, note, largeur, nombre de photos, note à la place lue) d'un poteau."""
    import chaussee_photos as cp
    import troncs_photos as tp
    ids, q, C, _ = cp.poses(); p = np.array([float(o["x_l93"]), float(o["y_l93"])]); src = next((j for j, k in enumerate(ids) if k.startswith(o["photo"][:8])), None); I = photos_voisines(p)
    if src is None or len(I) < 2:
        return p, 0.0, 0.0, len(I), 0.0
    v = p - C[src, :2]; dist = float(np.hypot(*v)); v /= dist; w = np.array([v[1], -v[0]]); R = np.arange(max(-2.6, 1.6 - dist), 2.61, 0.05); T = np.arange(-0.6, 0.61, 0.05); G = np.array([p + a * v + b * w for a in R for b in T]); prior = np.array([-(b / 0.3) ** 2 / 2 * 0.06 - abs(a) * 0.03 for a in R for b in T]); N = []
    for i in I:
        az, r = tp.azimut(i, G)
        if np.abs(az).min() < 6 or np.abs(az).max() > 174 or r.min() < 1.2:
            continue
        a0 = float(tp.azimut(i, p[None])[0][0]); rr = np.exp(np.arange(np.log(max(r.min(), 1.3)), np.log(r.max()) + 0.05, 0.05)); demi = float(np.radians(np.abs((az - a0 + 180) % 360 - 180).max()) * r.max()) + 0.6; k = np.clip(np.log(r / rr[0]) / 0.05, 0, len(rr) - 1.001); k0 = k.astype(int); f = k - k0; e = np.radians((az - a0 + 180) % 360 - 180) * r; V = np.zeros((len(G), len(LARGEURS)))
        for j in range(len(rr)):
            m = (k0 == j) | (k0 + 1 == j)
            if m.any():
                u, M = colonnes(i, float(rr[j]), a0, demi); po = np.where(k0[m] == j, 1 - f[m], f[m])
                for z in range(len(LARGEURS)):
                    V[m, z] += po * np.interp(e[m], u, M[z])
        N.append(np.clip(V, -0.3, 1.2))
    if len(N) < 2:
        return p, 0.0, 0.0, len(N), 0.0
    N = np.sort(np.array(N), 0); N = N[1:] if len(N) > 4 else N; N = N.mean(0) + prior[:, None]; k, z = np.unravel_index(int(N.argmax()), N.shape); ici = int(np.abs(G - p).sum(1).argmin()); return G[k], float(N[k, z]), float(LARGEURS[z]), len(I), float(N[ici].max())


def ecrire():
    """Places recalées reportées dans releve_objets.csv : coordonnées, altitude du sol, PK, distances."""
    import plantes_du_bord as pb
    K = json.loads(SORTIE.read_text(encoding="utf-8")); p = REF / "releve_objets.csv"
    with open(p, encoding="utf-8", newline="") as h:
        r = csv.DictReader(h); L = list(r); champs = r.fieldnames
    B, n = pb.bords(), 0
    for o in L:
        k = K.get(o["id"])
        if k is None or not (k.get("a_la_main") or (k["note"] >= NOTE_MIN and k["note"] - k["note_avant"] >= GAIN_MIN and "jambe" not in o["desc"])):
            continue
        k.setdefault("x_avant", float(o["x_l93"])); k.setdefault("y_avant", float(o["y_l93"])); xy = np.array([[k["x_l93"], k["y_l93"]]]); pk, t, b, _ = pb.au_bord(xy, B)
        o.update({"x_l93": f"{xy[0, 0]:.2f}", "y_l93": f"{xy[0, 1]:.2f}", "z_sol": f"{altitude(*xy[0]):.2f}", "pk_m": f"{pk[0]:.1f}", "ecart_axe_m": f"{t[0]:.2f}", "bord_m": f"{b[0]:.2f}"}); n += 1
    with open(p, "w", encoding="utf-8", newline="") as h:
        w = csv.DictWriter(h, champs, lineterminator="\n"); w.writeheader(); w.writerows(L)
    SORTIE.write_text("{\n" + ",\n".join(f' "{a}": {json.dumps(v)}' for a, v in K.items()) + "\n}\n", encoding="utf-8"); print(n, "poteaux, panneaux et bornes recalés dans releve_objets.csv")


def altitude(x, y):
    import rasterio
    with rasterio.open(ROOT / "data" / "raw" / "mnt_lidarhd_50cm.tif") as d:
        return float(next(d.sample([(x, y)]))[0])


def main():
    import plantes_du_bord as pb
    if sys.argv[1:] == ["ecrire"]:
        return ecrire()
    noms = [a for a in sys.argv[1:] if a[:3] in ("pot", "pan", "bor")]; O = [o for o in csv.DictReader(open(REF / "releve_objets.csv", encoding="utf-8")) if a_recaler(o) and (not noms or o["id"] in noms)]; B = pb.bords(); out = {}
    for o in O:
        regler(o); q, note, l, n, avant = recaler(o); p = np.array([float(o["x_l93"]), float(o["y_l93"])]); b0, b1 = pb.au_bord(p[None], B)[2][0], pb.au_bord(q[None], B)[2][0]; out[o["id"]] = {"x_l93": round(float(q[0]), 2), "y_l93": round(float(q[1]), 2), "note": round(note, 2), "note_avant": round(avant, 2), "largeur_m": l, "photos": n, "deplace_m": round(float(np.hypot(*(q - p))), 2)}
        if o["id"] in MAIN:
            q = np.array(MAIN[o["id"]]); out[o["id"]].update({"x_l93": float(q[0]), "y_l93": float(q[1]), "a_la_main": True, "ecart_automatique_m": round(float(np.hypot(*(q - [out[o["id"]]["x_l93"], out[o["id"]]["y_l93"]]))), 2)})
        print(o["id"], o["pk_m"], o["cote"], o["desc"][:30], "| bord", round(float(b0), 2), "->", round(float(b1), 2), "| note", round(avant, 2), "->", round(note, 2), "| photos", n, "| déplacé de", out[o["id"]]["deplace_m"], flush=True)
    if not noms:
        SORTIE.write_text("{\n" + ",\n".join(f' "{k}": {json.dumps(v)}' for k, v in out.items()) + "\n}\n", encoding="utf-8")
    return out


if __name__ == "__main__":
    main()
