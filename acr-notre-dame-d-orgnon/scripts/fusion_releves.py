"""Fusion des relevés de bords lus sur les photos 360° : une ligne par objet, à sa vraie place (27/12/2026).

    python scripts/fusion_releves.py            # data/reference/releve_bords/*.json -> data/reference/releve_objets.csv

Pour chaque objet, le pixel du pied est reconverti en position : rayon de la photo coupé par le relief LiDAR
(planches_releve.position). Si ce point s'écarte trop du PK et de la distance lus sur la règle (pied caché), on garde la
lecture de la règle. La hauteur vient du pixel du sommet, à la même distance. Les PK écrits ici sont les PK finaux de la
chaîne ; « bord_m » est la distance au bord de l'enrobé (négative : sur l'enrobé). À lancer dans le cloud seulement :
les photos et leur orientation précise n'existent pas sur le PC, qui lit le résultat.
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import chaussee_photos as cp  # noqa: E402
import pk_releve  # noqa: E402
import planches_releve as pl  # noqa: E402
from acr_geo import OUT, ROOT  # noqa: E402

REF = ROOT / "data" / "reference"
CHAMPS = ["id", "type", "cote", "essence", "x_l93", "y_l93", "z_sol", "pk_m", "ecart_axe_m", "bord_m", "hauteur_m", "diametre_m", "pk_fin_m", "conf",
          "position", "photo", "pk_releve", "desc"]


def bords_finaux():
    r = list(csv.DictReader(open(OUT / "chaussee_precise.csv", encoding="utf-8")))
    pk = np.array([float(x["pk_m"]) for x in r])
    return pk, {k: np.array([[float(x[f"{a}_{k}"]) for a in "xyz"] for x in r]) for k in ("axe", "gauche", "droite")}


def distance_au_bord(xy, B):
    """(PK final, écart à l'axe, distance au bord de l'enrobé du même côté : négative sur l'enrobé)."""
    pk, t = pk_releve.reperer(xy); s, L = B; demi = {}
    for k in ("gauche", "droite"):
        demi[k] = np.interp(pk, s, np.linalg.norm(L[k][:, :2] - L["axe"][:, :2], axis=1))
    return pk, t, np.abs(t) - np.where(t < 0, demi["gauche"], demi["droite"])


def lire():
    P = []
    for f in sorted((REF / "releve_bords").glob("bords_*.json")):
        P += json.loads(f.read_text(encoding="utf-8"))
    vus, out = set(), []
    for e in sorted(P, key=lambda e: e["pk"]):
        if e["photo"] not in vus:
            vus.add(e["photo"]); out.append(e)
    return out


def fusionner():
    ids, _, C, s = cp.poses(); rang = {n[:8]: i for i, n in enumerate(ids)}; S, E = pl._bords(); B = bords_finaux(); L = []; n_regle = 0
    for e in lire():
        i = rang[e["photo"]]
        for o in e.get("objets") or []:
            sg = -1 if o["cote"] == "g" else 1; c = 0 if o["cote"] == "g" else 1
            lu = None
            if isinstance(o.get("pk"), (int, float)):
                t = sg * (abs(float(np.interp(o["pk"], S, E[:, c]))) + float(o.get("dist") or 0)); x, y = cp.sur_axe(np.array([float(o["pk"])]), np.array([t])); lu = np.array([x[0], y[0]])
            r = pl.position(i, *o["pied"]); q, comment = None, "pixel"
            if r is not None and r[0][0] == o["cote"]:
                q = np.array(r[1:3])
                if lu is not None and np.hypot(*(q - lu)) > max(3.0, 0.35 * (np.hypot(*(lu - C[i][:2])))):
                    q = None
            if q is None:
                if lu is None:
                    continue
                q, comment = lu, "regle"; n_regle += 1
            z = float(pl._sol(q[0], q[1])[0]); d = float(np.hypot(*(q - C[i][:2]))); h = ""
            if isinstance(o.get("haut"), list) and len(o["haut"]) == 2:
                cote = "gauche" if o["cote"] == "g" else "droite"; vv = o["haut"][1] - pl.TITRE - (0 if c == 0 else pl.TITRE + pl.HP)
                if vv > 4:                                                  # sinon le sommet sort de la vue
                    u = pl._rayons(i, cote, o["haut"][0], vv).reshape(3); h = round(float(C[i][2] + d * u[2] / max(np.hypot(u[0], u[1]), 1e-6) - z), 1)
            L.append({"type": o["type"], "cote": o["cote"], "essence": o.get("esp") or "", "x_l93": q[0], "y_l93": q[1], "z_sol": z, "hauteur_m": h,
                      "diametre_m": o.get("diam") or "", "pk2": o.get("pk2"), "conf": o.get("conf") or "", "position": comment, "photo": e["photo"],
                      "pk_releve": o.get("pk"), "desc": " ".join(str(o.get("desc") or "").split())})
    pk, t, b = distance_au_bord(np.array([[o["x_l93"], o["y_l93"]] for o in L]), B)
    for o, a, u, v in zip(L, pk, t, b):
        o.update(pk_m=round(float(a), 1), ecart_axe_m=round(float(u), 2), bord_m=round(float(v), 2), x_l93=round(o["x_l93"], 2), y_l93=round(o["y_l93"], 2), z_sol=round(o["z_sol"], 2))
        fin = o.pop("pk2"); o["pk_fin_m"] = round(float(pk_releve.convertir([fin])[0]), 1) if isinstance(fin, (int, float)) else ""
    L.sort(key=lambda o: o["pk_m"])
    # un même objet noté sur deux planches voisines : même type, même essence, à moins de 1,2 m (0,7 m pour un arbre)
    garde = []
    for o in L:
        r = 0.7 if o["type"] == "arbre" else 1.2
        d = next((g for g in reversed(garde[-60:]) if g["type"] == o["type"] and g["essence"] == o["essence"] and np.hypot(g["x_l93"] - o["x_l93"], g["y_l93"] - o["y_l93"]) < r and g["photo"] != o["photo"]), None)
        if d is None:
            garde.append(o)
    for k, o in enumerate(garde):
        o["id"] = f"{o['type'][:3]}{k:04d}"
    with open(REF / "releve_objets.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, CHAMPS, lineterminator="\n"); w.writeheader(); w.writerows(garde)
    b = np.array([o["bord_m"] for o in garde])
    print(f"releve_objets.csv : {len(garde)} objets ({len(L) - len(garde)} doublons retirés), {n_regle} placés d'après la règle ; "
          f"{(b < 0).sum()} sur l'enrobé, {(b < -0.5).sum()} à plus de 0,5 m dedans")
    return garde


if __name__ == "__main__":
    fusionner()
