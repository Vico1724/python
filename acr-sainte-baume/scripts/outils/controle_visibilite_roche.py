"""Faces de roche vues par l'envers depuis la route (cycle 4, 22/11/2026).

Le jeu ne dessine pas l'envers d'une face : un pixel dont la face la plus proche est vue par l'envers montre ce qu'il y
a derrière (le ciel, le terrain), c'est un « trou » ou une roche « creuse ». Ce script rend, depuis l'œil du pilote
(1,2 m au-dessus de l'axe, dans le sens de la course), le terrain, la route et la roche du paquet Unreal (parois du bord
de route et roche des talus), sans éliminer les envers, et compte les pixels de roche dont la face visible est un envers.
Il écrit aussi une image par PK : roche à l'endroit en gris, à l'envers en rouge.

Usage : python scripts/outils/controle_visibilite_roche.py <PK> [<PK> ...] [--paquet paquet_unreal] [--portee 70]
"""
import argparse
import csv
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))

sys.path.insert(0, str(RACINE / "scripts"))


def lire_glb_projet(path):
    import importlib.util
    spec = importlib.util.spec_from_file_location("s16", RACINE / "scripts" / "16_paquet_unreal.py")
    s16 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(s16)
    return s16.lire_glb(path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pk", nargs="+", type=float)
    ap.add_argument("--paquet", default=str(RACINE / "paquet_unreal"))
    ap.add_argument("--portee", type=float, default=70.0)
    ap.add_argument("--sortie", default=str(RACINE / "figures" / "controle_visibilite_roche"))
    ap.add_argument("--script", default=str(RACINE / "scripts" / "16_paquet_unreal.py"), help="version de 16_paquet_unreal.py à contrôler")
    a = ap.parse_args()
    sortie = Path(a.sortie)
    sortie.mkdir(parents=True, exist_ok=True)
    ref = json.loads((RACINE / "modele" / "repere.json").read_text(encoding="utf-8"))
    with open(RACINE / "data" / "processed" / "chaussee_precise.csv", encoding="utf-8") as h:
        r = list(csv.DictReader(h))
    pk = np.array([float(x["pk_m"]) for x in r])
    A = np.array([[float(x["x_axe"]) - ref["x0"], float(x["z_axe"]) - ref["z0"], ref["y0"] - float(x["y_axe"])] for x in r])
    import importlib.util
    spec = importlib.util.spec_from_file_location("s16", a.script)
    s16 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(s16)

    class Recolte:
        vus, echantillon = set(), False

        def __init__(self):
            self.m = []

        def texture(self, *x, **k):
            pass

        def materiau(self, *x, **k):
            pass

        def maillage(self, nom, fam, dest, pos, nrm, uv, tri, *x, **k):
            self.m.append((np.asarray(pos, float), np.asarray(tri).reshape(-1, 3)))

    rec = Recolte()
    s16.parois_rocheuses(rec, ref, s16.Sol())
    ms = s16.lire_glb(s16.MOD / "terrain_sol.glb")
    tpos = np.vstack([m["pos"] for m in ms])
    off = np.cumsum([0] + [len(m["pos"]) for m in ms[:-1]])
    ttri = np.vstack([m["idx"].reshape(-1, 3) + o for m, o in zip(ms, off)])
    garde = s16.roche_des_talus(rec, ref, tpos, ttri, s16.m08.chaussee())
    roches = rec.m
    autres = [(tpos, ttri[garde])]
    for m in s16.lire_glb(s16.MOD / "route.glb"):
        autres.append((np.asarray(m["pos"], float), np.asarray(m["idx"]).reshape(-1, 3)))
    bilan = {}
    W, H, champ = 640, 330, 62.0
    f = (W / 2) / np.tan(np.radians(champ) / 2)
    for p in a.pk:
        i = int(np.argmin(np.abs(pk - p)))
        j = min(i + 8, len(pk) - 1)
        oeil = A[i] + np.array([0.0, 1.2, 0.0])
        vers = A[j] - A[i]
        vers[1] = 0.0
        vers /= np.linalg.norm(vers)
        haut = np.array([0.0, 1.0, 0.0])
        droite = np.cross(vers, haut)
        zb = np.full((H, W), 1e9)
        genre = np.zeros((H, W), np.int8)          # 0 ciel, 1 autre, 2 roche endroit, 3 roche envers
        ombre = np.ones((H, W), np.float32)        # éclairage simple (soleil du matin au sud-est), pour juger la forme
        for liste, est_roche in ((autres, False), (roches, True)):
            for pos, tri in liste:
                pres = np.linalg.norm(pos[:, [0, 2]] - oeil[[0, 2]], axis=1) < a.portee
                tri = tri[pres[tri].all(1)]
                if not len(tri):
                    continue
                v = pos - oeil
                cam = np.column_stack([v @ droite, v @ haut, v @ vers])
                q = cam[tri]
                devant = (q[:, :, 2] > 0.4).all(1)
                tri, q = tri[devant], q[devant]
                if not len(tri):
                    continue
                px = W / 2 + f * q[:, :, 0] / q[:, :, 2]
                py = H * 0.45 - f * q[:, :, 1] / q[:, :, 2]
                # sens des sommets vu de l'œil : endroit si la normale géométrique regarde vers l'œil
                ng = np.cross(pos[tri[:, 1]] - pos[tri[:, 0]], pos[tri[:, 2]] - pos[tri[:, 0]])
                envers = np.einsum("ij,ij->i", ng, oeil - pos[tri[:, 0]]) < 0
                nu_ = ng / np.maximum(np.linalg.norm(ng, axis=1, keepdims=True), 1e-12)
                nu_ = np.where(envers[:, None], -nu_, nu_)
                lum_ = 0.35 + 0.65 * np.clip(nu_ @ (np.array([0.74, 0.42, 0.52]) / np.linalg.norm([0.74, 0.42, 0.52])), 0.0, 1.0)
                for k in range(len(tri)):
                    xs, ys = px[k], py[k]
                    xa, xb = int(max(0, np.floor(xs.min()))), int(min(W - 1, np.ceil(xs.max())))
                    ya, yb = int(max(0, np.floor(ys.min()))), int(min(H - 1, np.ceil(ys.max())))
                    if xa > xb or ya > yb:
                        continue
                    d = (ys[1] - ys[2]) * (xs[0] - xs[2]) + (xs[2] - xs[1]) * (ys[0] - ys[2])
                    if abs(d) < 1e-9:
                        continue
                    X, Y = np.meshgrid(np.arange(xa, xb + 1), np.arange(ya, yb + 1))
                    l0 = ((ys[1] - ys[2]) * (X - xs[2]) + (xs[2] - xs[1]) * (Y - ys[2])) / d
                    l1 = ((ys[2] - ys[0]) * (X - xs[2]) + (xs[0] - xs[2]) * (Y - ys[2])) / d
                    l2 = 1 - l0 - l1
                    m = (l0 >= 0) & (l1 >= 0) & (l2 >= 0)
                    z = 1.0 / (l0 / q[k, 0, 2] + l1 / q[k, 1, 2] + l2 / q[k, 2, 2] + 1e-12)
                    zz = zb[ya:yb + 1, xa:xb + 1]
                    m &= z < zz
                    if not m.any():
                        continue
                    zz[m] = z[m]
                    gg = genre[ya:yb + 1, xa:xb + 1]
                    gg[m] = (3 if envers[k] else 2) if est_roche else 1
                    ombre[ya:yb + 1, xa:xb + 1][m] = lum_[k]
        n_roche = int((genre >= 2).sum())
        n_env = int((genre == 3).sum())
        bilan[p] = {"pixels_roche": n_roche, "pixels_envers": n_env, "part_envers": round(n_env / max(n_roche, 1), 4)}
        img = np.zeros((H, W, 3), np.uint8)
        img[genre == 0] = (168, 186, 204)
        img[genre == 1] = (120, 116, 96)
        img[genre == 2] = (205, 200, 188)
        img = (img.astype(np.float32) * np.where(genre >= 1, ombre, 1.0)[:, :, None]).astype(np.uint8)
        img[genre == 3] = (230, 30, 30)
        Image.fromarray(img).save(sortie / f"pk_{int(p):05d}.png")
        print(f"PK {p:.0f} : {n_roche} pixels de roche, {n_env} vus par l'envers ({100 * n_env / max(n_roche, 1):.2f} %)", flush=True)
    (sortie / "bilan.json").write_text(json.dumps(bilan, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
