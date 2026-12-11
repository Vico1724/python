"""Contrôle hors jeu de la roche du paquet Unreal (cycle 4, 22/11/2026).

Mesure, pour les parois du bord de route (SM_*Rock_*) et la roche des talus (SM_*TalusRoche_*) :
  - l'étirement de la texture : rapport des deux valeurs singulières de l'application 3D -> UV de chaque triangle
    (1 = pas d'étirement) ; on donne la médiane, le 95e centile et la part au-delà de 2 ;
  - les faces « à l'envers » vues de la route : la normale stockée (celle de l'éclairage) et le sens des sommets
    (celui que le jeu utilise pour cacher la face arrière) doivent être d'accord ; sinon la face est éclairée d'un
    côté et visible de l'autre ;
  - les faces dont le côté visible ne regarde pas la route, alors qu'elles sont tournées vers elle (normale du sens
    des sommets opposée à la direction de la route la plus proche, pour une face à moins de 40 m de l'axe).

Usage : python scripts/outils/controle_roche.py [paquet_unreal]
"""
import csv
import json
import sys
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "scripts"))


def lire(path):
    b = Path(path).read_bytes()
    n = int(np.frombuffer(b, "<u4", 1, 12)[0])
    gl = json.loads(b[20:20 + n])
    binoff = 20 + n + 8

    def arr(i):
        a = gl["accessors"][i]
        v = gl["bufferViews"][a["bufferView"]]
        dt = {5126: np.float32, 5125: np.uint32, 5123: np.uint16}[a["componentType"]]
        k = {"SCALAR": 1, "VEC2": 2, "VEC3": 3}[a["type"]]
        return np.frombuffer(b, dt, a["count"] * k, binoff + v.get("byteOffset", 0)).reshape(-1, k).astype(np.float64)

    p = gl["meshes"][0]["primitives"][0]
    return arr(p["attributes"]["POSITION"]), arr(p["attributes"]["NORMAL"]), arr(p["attributes"]["TEXCOORD_0"]), \
        arr(p["indices"]).reshape(-1, 3).astype(np.int64)


def etirement(p3, t3):
    e1, e2 = p3[:, 1] - p3[:, 0], p3[:, 2] - p3[:, 0]
    u1, u2 = t3[:, 1] - t3[:, 0], t3[:, 2] - t3[:, 0]
    # repère orthonormé du triangle
    a = e1 / np.maximum(np.linalg.norm(e1, axis=1, keepdims=True), 1e-12)
    nn = np.cross(e1, e2)
    b = np.cross(nn, a)
    b /= np.maximum(np.linalg.norm(b, axis=1, keepdims=True), 1e-12)
    P = np.stack([np.stack([np.einsum("ij,ij->i", e1, a), np.einsum("ij,ij->i", e1, b)], 1),
                  np.stack([np.einsum("ij,ij->i", e2, a), np.einsum("ij,ij->i", e2, b)], 1)], 1)   # (n, 2 arêtes, 2)
    T = np.stack([u1, u2], 1)                                                                          # (n, 2, 2)
    ok = np.abs(np.linalg.det(P)) > 1e-8
    J = np.linalg.solve(P[ok], T[ok])
    s = np.linalg.svd(J, compute_uv=False)
    return s[:, 0] / np.maximum(s[:, 1], 1e-9)


def main():
    paquet = Path(sys.argv[1]) if len(sys.argv) > 1 else RACINE / "paquet_unreal"
    ref = json.loads((RACINE / "modele" / "repere.json").read_text(encoding="utf-8"))
    with open(RACINE / "data" / "processed" / "chaussee_precise.csv", encoding="utf-8") as h:
        axe = np.array([[float(r["x_axe"]), float(r["y_axe"])] for r in csv.DictReader(h)])
    bilan = {}
    for genre, motif in (("parois du bord de route", "SM_*Rock_*.glb"), ("roche des talus", "SM_*TalusRoche_*.glb")):
        fichiers = sorted(paquet.rglob(motif))
        etir, desaccord, n_tri, mal_tournees, proches = [], 0, 0, 0, 0
        for f in fichiers:
            pos, nrm, uv, tri = lire(f)
            p3, t3 = pos[tri], uv[tri]
            etir.append(etirement(p3, t3))
            fg = np.cross(p3[:, 1] - p3[:, 0], p3[:, 2] - p3[:, 0])
            fg /= np.maximum(np.linalg.norm(fg, axis=1, keepdims=True), 1e-12)
            ns = nrm[tri].mean(1)
            desaccord += int((np.einsum("ij,ij->i", fg, ns) < 0).sum())
            n_tri += len(tri)
            if ref is not None:
                cen = p3.mean(1)
                X, Y = cen[:, 0] + ref["x0"], ref["y0"] - cen[:, 2]
                d, k = cKDTree(axe).query(np.column_stack([X, Y]))
                vers_route = np.column_stack([axe[k, 0] - X, np.zeros(len(X)), -(axe[k, 1] - Y)])
                vers_route /= np.maximum(np.linalg.norm(vers_route, axis=1, keepdims=True), 1e-9)
                pres = (d < 40.0) & (np.abs(fg[:, 1]) < 0.7)          # faces raides proches de la route
                proches += int(pres.sum())
                mal_tournees += int((pres & (np.einsum("ij,ij->i", fg, vers_route) < -0.3)).sum())
        if not fichiers:
            continue
        e = np.concatenate(etir)
        bilan[genre] = {"maillages": len(fichiers), "triangles": n_tri,
                        "etirement_median": round(float(np.median(e)), 2), "etirement_p95": round(float(np.percentile(e, 95)), 2),
                        "part_etirement_sup_2": round(float((e > 2).mean()), 4),
                        "faces_normale_contre_sens": desaccord,
                        "faces_raides_proches": proches, "dont_dos_a_la_route": mal_tournees}
    print(json.dumps(bilan, ensure_ascii=False, indent=1))
    return bilan


if __name__ == "__main__":
    main()
