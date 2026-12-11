"""Parois ajoutées d'après le LiDAR et l'ortho, là où un talus raide n'a pas de paroi relevée.

Repris de La Sainte Baume (son cycle 2, 20/11/2026) par Mazaugues - Rougiers (28/11/2026), puis par le Grand Caunet
(11/12/2026). Au Grand Caunet, les parois ont été RELUES sur la reconnaissance tous les 6 m (13/11/2026) : la liste fait
foi, et ce script ne sert ici qu'en essai (--essai), pour comparer le LiDAR au relevé. SEUIL est celui de Mazaugues
(0,5 ; 0,25 à La Sainte Baume) ; --seuil permet d'essayer une autre valeur.

Entrées : data/processed/talus_raides.json (scripts/outils/talus_raides.py) et data/processed/roche_nue_50cm.tif
(scripts/outils/roche_nue.py). Pour chaque tronçon raide couvert à moins de 60 % par une paroi relevée, la part de roche
nue est lue sur les 8 premiers mètres du talus ; au-delà de SEUIL, une paroi « lite » est ajoutée, de hauteur relevée
minimale (0,5 à 1 m) : c'est le masque de roche nue qui la fait monter (16_paquet_unreal.py, ROCHE_MASQUE), seulement là
où la roche est nue. Les parois ajoutées portent "source": SOURCE ; relancer le script les remplace.

Usage : python scripts/outils/parois_auto.py [--essai] [--seuil 0.5]
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import rasterio

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "scripts"))
import mobilier  # noqa: E402

SEUIL = 0.5          # 0,25 à La Sainte Baume, 0,5 à Mazaugues - Rougiers (voir plus haut)
COUV_MAX = 0.6
SOURCE = "auto_lidar_20261211"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--essai", action="store_true")
    ap.add_argument("--seuil", type=float, default=SEUIL)
    a = ap.parse_args()
    f_p = RACINE / "data" / "reference" / "parois_rocheuses.json"
    cfg = json.loads(f_p.read_text(encoding="utf-8"))
    cfg["parois"] = [p for p in cfg["parois"] if p.get("source") != SOURCE]
    talus = json.loads((RACINE / "data" / "processed" / "talus_raides.json").read_text(encoding="utf-8"))["troncons"]
    route = mobilier.Route()
    with rasterio.open(RACINE / "data" / "processed" / "roche_nue_50cm.tif") as d:
        M, tr = d.read(1), d.transform
    OO = np.arange(0.0, 8.01, 0.5)
    ajout = []
    for t in talus:
        if t["part_couverte_par_paroi"] >= COUV_MAX:
            continue
        S = np.arange(t["pk_debut_m"], t["pk_fin_m"] + 0.01, 2.0)
        parts = []
        for s in S:
            x, y, _, _ = route.point(s, t["cote"], 0.0)
            x1, y1, _, _ = route.point(s, t["cote"], 1.0)
            n = np.array([x1 - x, y1 - y]) / max(np.hypot(x1 - x, y1 - y), 1e-9)
            c = ((x + n[0] * OO - tr.c) / tr.a).astype(int)
            l = ((y + n[1] * OO - tr.f) / tr.e).astype(int)
            ok = (c >= 0) & (l >= 0) & (c < M.shape[1]) & (l < M.shape[0])
            parts.append(float(M[l[ok], c[ok]].max()) if ok.any() else 0.0)
        part = float(np.mean(parts))
        if part < a.seuil:
            continue
        # seulement les parties sans paroi relevée du même côté (6 m de marge : les parois sont allongées de 6 m)
        morceaux = [(t["pk_debut_m"], t["pk_fin_m"])]
        for e in cfg["parois"]:
            if e["cote"] != t["cote"] or e["genre"] == "eboulis":
                continue
            q0, q1 = (float(x) for x in (e.get("pk_corrige_m") or (e["pk_debut_m"], e["pk_fin_m"])))
            q0, q1 = q0 - 6.0, q1 + 6.0
            nouveaux = []
            for a0, a1 in morceaux:
                if q1 <= a0 or q0 >= a1:
                    nouveaux.append((a0, a1))
                    continue
                if q0 > a0:
                    nouveaux.append((a0, q0))
                if q1 < a1:
                    nouveaux.append((q1, a1))
            morceaux = nouveaux
        for a0, a1 in morceaux:
            if a1 - a0 < 10.0:
                continue
            ajout.append({"pk_debut_m": round(a0, 1), "pk_fin_m": round(a1, 1), "cote": t["cote"],
                      "decalage_m": 0.8, "hauteur_m": [0.5, 1.0], "genre": "lite", "raide": True,
                      "couleur": "calcaire blanc à crème", "confiance": "moyenne", "source": SOURCE,
                      "detail": (f"talus LiDAR de {t['hauteur_mediane_m']} m (max {t['hauteur_max_m']} m) à {t['pente_mediane_deg']:.0f}°, "
                                 f"couvert à {t['part_couverte_par_paroi'] * 100:.0f} % par les parois relevées ; roche nue {part:.2f}")})
    print(f"{len(ajout)} parois ajoutées, {sum(p['pk_fin_m'] - p['pk_debut_m'] for p in ajout):.0f} m")
    for p in ajout:
        print(f"  {p['cote']:6s} {p['pk_debut_m']:7.0f}-{p['pk_fin_m']:7.0f}  {p['detail']}")
    if not a.essai:
        sauve = f_p.with_name("parois_rocheuses.avant_parois_auto_20261211.json")
        if not sauve.exists():
            sauve.write_bytes(f_p.read_bytes())
        cfg["parois"] += ajout
        f_p.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"écrit : {f_p}")


if __name__ == "__main__":
    main()
