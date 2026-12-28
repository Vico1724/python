"""Cherche les trous visibles depuis la route : endroits où, sous l'horizon, le regard ne rencontre aucune face du décor (28/12/2026).

    python scripts/outils/trous_visibles.py [--pas 5] [--hauteurs 1.2 2.5] [--detail]

Le jeu ne dessine pas l'envers des faces. Depuis des points de l'axe, on lance des rayons dans toutes les directions sous l'horizon et on
suit chacun jusqu'à la première face vue de face. Deux défauts sont relevés :
  trou     : rien du tout (on verrait le ciel sous l'horizon) ;
  envers   : une face proche (moins de 25 m) vue de dos, traversée avant d'en trouver une autre plus d'un mètre derrière.
Écrit data/processed/trous_visibles.json. Les plantes, objets et modèles du jeu ne comptent pas. Demande embreex (cloud ou PC, facultatif).
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "scripts"))
PAQUET = RACINE / "paquet_unreal"


def lire_glb(b):
    n = int(np.frombuffer(b, "<u4", 1, 12)[0]); g = json.loads(b[20:20 + n]); p = g["meshes"][0]["primitives"][0]

    def acc(i):
        a = g["accessors"][i]; v = g["bufferViews"][a["bufferView"]]; k = {"SCALAR": 1, "VEC3": 3}[a["type"]]; return np.frombuffer(b, {5126: "<f4", 5125: "<u4", 5123: "<u2", 5121: "u1"}[a["componentType"]], a["count"] * k, 28 + n + v.get("byteOffset", 0) + a.get("byteOffset", 0)).reshape(-1, k)
    return acc(p["attributes"]["POSITION"]), acc(p["attributes"]["NORMAL"]), acc(p["indices"]).reshape(-1, 3).astype(np.int64)


def decor():
    """Sommets (est, nord, haut, relatifs au repère), triangles tournés comme dans le jeu, nom de l'élément de chaque triangle."""
    M = json.loads((PAQUET / "manifeste.json").read_text(encoding="utf-8")); V, T, Q, noms, n0 = [], [], [], [], 0
    for e in M["elements"]:
        if e["type"] != "StaticMesh" or not e.get("acteur") or "RallyTape" in e["nom"]:          # rubalise : ses deux faces sont confondues
            continue
        P, N, t = lire_glb((PAQUET / e["fichier"]).read_bytes()); a = np.array(e["acteur"]["position_cm"]) / 100; X = np.column_stack([P[:, 0] + a[0], -P[:, 2] - a[1], P[:, 1] + a[2]]); nn = np.column_stack([N[:, 0], -N[:, 2], N[:, 1]])
        f = np.cross(X[t[:, 1]] - X[t[:, 0]], X[t[:, 2]] - X[t[:, 0]]); s = np.sign((f * nn[t[:, 0]]).sum()); t = t if s >= 0 else t[:, [0, 2, 1]]; V.append(X); T.append(t + n0); Q.append(np.full(len(t), len(noms))); noms.append(e["nom"]); n0 += len(X)
    return np.vstack(V), np.vstack(T), np.concatenate(Q), noms


def main():
    import trimesh
    import pk_releve
    from trimesh.ray.ray_pyembree import RayMeshIntersector
    ap = argparse.ArgumentParser(); ap.add_argument("--pas", type=float, default=10.0); ap.add_argument("--fin", type=float, default=1.0, help="degrés entre deux rayons"); ap.add_argument("--hauteurs", type=float, nargs="+", default=[1.2, 2.5]); ap.add_argument("--detail", action="store_true"); ap.add_argument("--de", type=float, default=-110.0); ap.add_argument("--a", type=float, default=6150.0); a = ap.parse_args(); t0 = time.time()
    ref = json.loads((RACINE / "modele" / "repere.json").read_text(encoding="utf-8")); V, T, Q, noms = decor(); R = RayMeshIntersector(trimesh.Trimesh(V, T, process=False)); FN = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]); print(f"décor : {len(T)} triangles, {time.time() - t0:.0f} s", flush=True)
    ax = pk_releve._axe("final"); pk = np.arange(a.de, a.a, a.pas); C = np.column_stack([np.interp(pk, ax["pk"], ax["x"]) - ref["x0"], np.interp(pk, ax["pk"], ax["y"]) - ref["y0"], np.interp(pk, ax["pk"], ax["z"]) - ref["z0"]])
    az, el = np.meshgrid(np.radians(np.arange(0, 360, a.fin)), np.radians(np.concatenate([np.arange(-70, -20, 2 * a.fin), np.arange(-20, -1.0, a.fin)]))); D = np.column_stack([(np.sin(az) * np.cos(el)).ravel(), (np.cos(az) * np.cos(el)).ravel(), np.sin(el).ravel()]); trous, envers = [], []
    for k, c in enumerate(C):
        for h in a.hauteurs:
            o = np.repeat((c + [0, 0, h])[None], len(D), 0); vif = np.arange(len(D)); d1 = np.full(len(D), np.inf); q1 = np.full(len(D), -1); fin = np.full(len(D), np.inf)
            for _ in range(12):
                p, i, tri = R.intersects_location(o[vif], D[vif], multiple_hits=False); d = np.linalg.norm(p - (c + [0, 0, h]), axis=1); j = vif[i]; dos = (FN[tri] * D[j]).sum(1) > 0; m = dos & ~np.isfinite(d1[j]); d1[j[m]] = d[m]; q1[j[m]] = Q[tri[m]]; fin[j[~dos]] = d[~dos]; vif = j[dos]; o[vif] = p[dos] + D[vif] * 0.02            # 2 cm : sinon un rayon rasant retombe sur la même face
                if not len(vif):
                    break
            for j in np.flatnonzero(~np.isfinite(fin)):
                trous.append((pk[k], h, round(float(np.degrees(az.ravel()[j]))), round(float(np.degrees(el.ravel()[j]))), noms[q1[j]] if q1[j] >= 0 else ""))
            for j in np.flatnonzero(np.isfinite(fin) & (d1 < 25) & (np.nan_to_num(fin, posinf=0) - np.nan_to_num(d1, posinf=0) > 1.0)):
                x = c + [0, 0, h] + D[j] * d1[j]; envers.append((float(x[0]), float(x[1]), float(x[2]), float(pk[k]), float(fin[j] - d1[j]), noms[q1[j]], f"{pk[k]:g},{h:g},{np.degrees(az.ravel()[j]):.0f},{np.degrees(el.ravel()[j]):.0f}"))
    print(f"{len(C) * len(a.hauteurs)} points de vue, {len(D)} rayons chacun, {time.time() - t0:.0f} s"); print("rayons sans rien :", len(trous), "; points de vue touchés :", len({t[:2] for t in trous})); L = {}
    for x, y, z, p, e, n, vu in envers:
        L.setdefault((round(x / 1.5), round(y / 1.5), n), []).append((x, y, z, p, e, vu))
    F = []
    for (_, _, n), v in L.items():
        x = np.array([w[:5] for w in v]); q, ec = pk_releve.reperer(x[:, :2].mean(0)[None] + [ref["x0"], ref["y0"]]); F.append((len(v), round(float(q[0]), 1), round(float(ec[0]), 1), n, round(float(x[:, 4].max()), 1), v[int(np.argmax(x[:, 4]))][5]))
    F.sort(reverse=True); print("endroits vus de dos :", len(F)); (RACINE / "data" / "processed" / "trous_visibles.json").write_text(json.dumps({"trous": trous[:2000], "envers": F}, ensure_ascii=False), encoding="utf-8")
    for f in F[:40 if a.detail else 15]:
        print("  rayons, PK, écart, élément, profondeur, exemple (PK, hauteur, azimut, élévation) :", f)
    z = {}
    for t in trous:
        z.setdefault(round(t[0] / 25) * 25, []).append(t)
    print("sans rien, par tranche de 25 m :", {int(k): (len(v), "azimut", v[0][2], "élévation", v[0][3], v[0][4]) for k, v in sorted(z.items())})


if __name__ == "__main__":
    main()
