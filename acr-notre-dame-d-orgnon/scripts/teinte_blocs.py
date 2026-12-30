"""Teinte des blocs isolés du bord, mesurée sur les photos 360° (29/12/2026).

Pourquoi : tous les blocs avaient la même pierre claire. Dans le sous-bois, beaucoup sont couverts de mousse et de poussière : bruns ou vert sombre, à
peine plus clairs que le sol. Un bloc blanc à leur place saute aux yeux.
Pour chaque bloc relevé, deux à quatre photos proches : clarté de la pierre rapportée à celle du sol juste autour, dans la même lumière. La pierre claire
rend au moins une fois et demie la clarté du sol ; la pierre grise ou moussue, à peine plus que lui. Quand le relevé décrit la pierre, c'est lui qui décide.

  python scripts/teinte_blocs.py                       # écrit data/reference/blocs_teinte.json {place : [rapport, vert, photos, « clair » ou « gris »]}
  python scripts/teinte_blocs.py blancs                # ensuite : parmi les blocs clairs, ceux de calcaire blanc (« blanc » dans le même fichier)
  python scripts/teinte_blocs.py planche <sortie.jpg> [n] [graine]     # contrôle à l'œil

mobilier.py lit le fichier (`teinter`) : un bloc gris prend le modèle gris et moussu (types gris_a à gris_h, scripts/pierres_calcaires.py).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT / "scripts")); sys.path.insert(0, str(ROOT / "scripts" / "outils"))
SORTIE = ROOT / "data" / "reference" / "blocs_teinte.json"
CLAIR = 1.45                                                                  # clarté pierre / sol : à partir de là, pierre claire


def teinte(source, rapport=None):
    """« clair » ou « gris » : d'après la description du relevé, sinon d'après la mesure ; gris si l'on ne sait pas."""
    d = source.lower(); d = d.split(":", 1)[-1]
    return "gris" if any(m in d for m in ("mouss", "sombre", "brun", "lichen", "lierre")) else "clair" if "blanc" in d else "clair" if rapport is not None and rapport >= CLAIR else "gris"


def cle(x, y):
    return f"{x:.1f}_{y:.1f}"


def blocs():
    """Blocs du bord posés d'après les photos : [(x, y, z du sol, longueur, hauteur visible)]."""
    import blocs_naturels as bn
    import mobilier
    out = []
    for o in mobilier.objets()[0]:
        if o["type"].startswith(("rocher_", "gris_")) and not o["source"].startswith("photos des PK de relevé 5990"):
            L = float(o["echelle"]); d = bn.BLOCS["Bloc" + o["type"][-1].upper()][0]; out.append((o["x"], o["y"], o["z_sol"], L * (d[0] + d[1]) / 2, max(L * d[2] - o["enfoncement_m"], 0.15), o["source"]))
    return out


def carre(i, p, z, r, h):
    """Découpe de la photo i, centrée sur le point p à la hauteur z : (image linéaire, demi-largeur en pixels de r mètres, idem en hauteur de h)."""
    import chaussee_photos as cp
    import troncs_photos as tp
    _, q, C, _ = cp.poses(); c = C[i]; d = float(np.hypot(*(p - c[:2]))); az, el, _ = cp.projeter(np.array([[p[0], p[1], z]]), q[i], c); im = tp.photo(i)[4]; H, L = im.shape[:2]; u, v = (az[0] / 360 + 0.5) * L, (0.5 - el[0] / 180) * H; pr = L / 360 * np.degrees(r / d); ph = H / 180 * np.degrees(h / d); n = int(np.ceil(2.2 * max(pr, ph))) + 2
    k = (np.arange(-n, n + 1) + int(round(u))) % L; j = np.clip(np.arange(-n, n + 1) + int(round(v)), 0, H - 1); a = im[j][:, k].astype(np.float32) / 255; return np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4), pr, ph, d


def mesurer(b, nb=4):
    import chaussee_photos as cp
    x, y, z, L, h, _ = b; p = np.array([x, y]); C = cp.poses()[2]; D = np.hypot(*(C[:, :2] - p).T); I = [int(i) for i in np.argsort(D)[:nb] if 1.8 < D[i] < 11]; R = []
    for i in I:
        v = C[i, :2] - p; v = v / np.hypot(*v); a, pr, ph, d = carre(i, p + 0.35 * L * v, z + 0.5 * h, 0.5 * L, 0.5 * h); n = len(a) // 2; yy, xx = np.mgrid[-n:n + 1, -n:n + 1]; Y = a @ np.array([0.114, 0.587, 0.299], np.float32)
        dedans = (np.abs(xx) < 0.75 * pr + 1) & (np.abs(yy) < 0.75 * ph + 1); autour = (yy > 1.15 * ph) & (yy < 1.15 * ph + max(1.2 * ph, 4)) & (np.abs(xx) < 1.6 * pr) | (np.abs(xx) > 1.3 * pr) & (np.abs(xx) < 2.0 * pr) & (np.abs(yy) < ph)
        if dedans.sum() < 12 or autour.sum() < 12 or np.median(Y[dedans]) > 0.85:
            continue
        m = np.median(a[dedans], 0); R.append((np.percentile(Y[dedans], 60) / max(np.median(Y[autour]), 1e-3), m[1] / max((m[0] + m[2]) / 2, 1e-3)))
    return (float(np.median([r[0] for r in R])), float(np.median([r[1] for r in R])), len(R)) if R else None


def blancs():
    """Blocs clairs en calcaire blanc : pierre rapportée à l'enrobé au soleil, dans la lumière commune des photos (lumiere_photos.py). Blanc à partir de 1,35 fois l'enrobé si le
    relevé le dit blanc (ou s'il le dit et que le bloc est à l'ombre sur les photos), de 1,60 sinon : notre pierre claire rend 1,3 fois l'enrobé."""
    import chaussee_photos as cp
    import lumiere_photos as lp
    T = json.loads(SORTIE.read_text(encoding="utf-8")); ids, q, C, _ = cp.poses(); G_ = lp.lire_table(); n = 0; W = np.array([.2126, .7152, .0722])
    for x, y, z, L, h, source in blocs():
        k = cle(x, y)
        if k not in T or T[k][3] == "gris":
            continue
        p = np.array([x, y]); D = np.hypot(*(C[:, :2] - p).T); R = []
        for i in [int(i) for i in np.argsort(D)[:3] if 1.8 < D[i] < 11 and ids[i] in G_]:
            v = C[i, :2] - p; v = v / np.hypot(*v); a, pr, ph, _ = carre(i, p + 0.35 * L * v, z + 0.55 * h, 0.5 * L, 0.5 * h); m = len(a) // 2; yy, xx = np.mgrid[-m:m + 1, -m:m + 1]; g = (np.abs(xx) < 0.7 * pr + 1) & (np.abs(yy) < 0.75 * ph + 1); az = float(cp.projeter(np.array([[x, y, z]]), q[i], C[i])[0][0]); G, S0, _ = G_[ids[i]]
            Q = np.exp(lp.vraie(a[g][:, ::-1][None])[0] - lp.gain(G, np.full((1, int(g.sum())), az))[0] - S0); Y = Q @ W; R.append(float(np.median(Y[Y >= np.percentile(Y, 60)])))
        V = float(np.median(R)) if len(R) >= 2 else 0.0; dit = "blanc" in source.lower(); T[k][3] = "blanc" if V >= (1.35 if dit else 1.60) or dit and 0 < V < 0.60 else "clair"; n += T[k][3] == "blanc"
    SORTIE.write_text(json.dumps(T, ensure_ascii=False, indent=0).replace(",\n", ", ").replace("[\n", "[").replace("\n]", "]") + "\n", encoding="utf-8"); print(n, "blocs blancs")


def planche(sortie, n=30, graine=2):
    import cv2
    import chaussee_photos as cp
    T = json.loads(SORTIE.read_text(encoding="utf-8")); B = [b for b in blocs() if T.get(cle(b[0], b[1]), [None])[0] is not None]; rng = np.random.default_rng(graine); C = cp.poses()[2]; V = []
    for b in sorted((B[k] for k in rng.choice(len(B), min(n, len(B)), replace=False)), key=lambda b: T[cle(b[0], b[1])][0]):
        p = np.array(b[:2]); D = np.hypot(*(C[:, :2] - p).T); i = [int(k) for k in np.argsort(D) if D[k] > 1.8][0]; v = C[i, :2] - p; v = v / np.hypot(*v); a, pr, ph, d = carre(i, p + 0.35 * b[3] * v, b[2] + 0.5 * b[4], 0.5 * b[3], 0.5 * b[4]); m = len(a) // 2
        im = (255 * np.clip(1.055 * np.clip(a, 0, 1) ** (1 / 2.4) - 0.055, 0, 1)).astype(np.uint8); s = 180 / len(im); im = cv2.resize(im, (180, 180), interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_LINEAR); im = np.ascontiguousarray(im)
        cv2.rectangle(im, (int((m - pr) * s), int((m - ph) * s)), (int((m + pr) * s), int((m + ph) * s)), (0, 255, 255), 1); t = T[cle(b[0], b[1])]; cv2.putText(im, f"{t[0]:.2f} v{t[1]:.2f}", (4, 16), 0, 0.5, (0, 255, 255), 1, cv2.LINE_AA); V.append(im)
    while len(V) % 10:
        V.append(np.zeros((180, 180, 3), np.uint8))
    cv2.imwrite(sortie, np.vstack([np.hstack(V[k:k + 10]) for k in range(0, len(V), 10)]), [1, 86])


def main():
    import pk_releve
    B = blocs(); pk = pk_releve.reperer(np.array([b[:2] for b in B]))[0]; T = {}
    for k in np.argsort(pk):
        m = mesurer(B[k]); T[cle(B[k][0], B[k][1])] = [round(m[0], 2), round(m[1], 2), m[2], teinte(B[k][5], m[0])] if m else [None, None, 0, teinte(B[k][5])]
    SORTIE.write_text(json.dumps(T, ensure_ascii=False, indent=0).replace(",\n", ", ").replace("[\n", "[").replace("\n]", "]") + "\n", encoding="utf-8"); v = np.array([t[0] for t in T.values() if t[0] is not None]); print(len(B), "blocs,", len(v), "mesurés ; pierre / sol, quantiles 10 25 50 75 90 :", np.percentile(v, (10, 25, 50, 75, 90)).round(2), "; gris :", sum(t[3] == "gris" for t in T.values()), "; clairs :", sum(t[3] == "clair" for t in T.values()))


if __name__ == "__main__":
    if sys.argv[1:2] == ["blancs"]:
        blancs()
    elif sys.argv[1:2] == ["planche"]:
        planche(sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 30, int(sys.argv[4]) if len(sys.argv) > 4 else 2)
    else:
        main()
