"""Rassemble les écarts photo / rendu relevés pendant un tour, et dit si le seuil est atteint (28/12/2026).

    python scripts/outils/ecarts_du_tour.py <dossier du tour> <numéro du tour>

Lit les fichiers lecture_*.json du dossier (un par lecteur, format décrit dans la consigne), écrit docs/releve/ecarts_tour<n>.csv et affiche le
compte par gravité, par catégorie, et la liste des écarts de gravité 3 et 2. Un écart jugé faux ou voulu après vérification est écarté en ajoutant
une ligne à docs/releve/ecarts_verifies.json : {"tour": 1, "pk": 1188, "cote": "d", "categorie": "sol", "verdict": "faux", "pourquoi": "..."}.
Seuil du directeur : aucun écart de gravité 3, cinq de gravité 2 au plus.
"""
import collections
import csv
import json
import sys
from pathlib import Path

DOCS = Path(__file__).resolve().parents[2] / "docs" / "releve"
CHAMPS = ["tour", "pk", "cote", "azimut_deg", "distance", "categorie", "gravite", "photo", "rendu", "cause", "verdict"]


def main():
    D, n = Path(sys.argv[1]), int(sys.argv[2]); L, notes = [], {}
    for f in sorted(D.glob("lecture_*.json")):
        for im in json.loads(f.read_text(encoding="utf-8"))["images"]:
            notes[int(im["pk"])] = float(im.get("ressemblance", 0))
            for e in im.get("ecarts", []):
                L.append({"tour": n, "pk": int(im["pk"]), "cote": e.get("cote", ""), "azimut_deg": round((float(e.get("x") or 780) / 1560 - 0.5) * 270), "distance": e.get("distance", ""), "categorie": e.get("categorie", ""), "gravite": int(e.get("gravite", 1)), "photo": e.get("photo", ""), "rendu": e.get("rendu", ""), "cause": e.get("cause", "") or "", "verdict": ""})
    f = DOCS / "ecarts_verifies.json"; V = [v for v in (json.loads(f.read_text(encoding="utf-8")) if f.exists() else []) if v["tour"] == n]
    for e in L:
        v = next((v for v in V if v["pk"] == e["pk"] and v.get("cote", e["cote"]) == e["cote"] and v.get("categorie", e["categorie"]) == e["categorie"]), None); e["verdict"] = f"{v['verdict']} : {v['pourquoi']}" if v else ""
    L.sort(key=lambda e: (e["pk"], -e["gravite"]))
    with open(DOCS / f"ecarts_tour{n}.csv", "w", newline="", encoding="utf-8") as h:
        w = csv.DictWriter(h, CHAMPS, lineterminator="\n"); w.writeheader(); w.writerows(L)
    R = [e for e in L if not e["verdict"]]; G = collections.Counter(e["gravite"] for e in R); print(f"tour {n} : {len(notes)} vues, ressemblance moyenne {sum(notes.values()) / max(len(notes), 1):.1f} sur 10 ; écarts restants : gravité 3 : {G[3]}, gravité 2 : {G[2]}, gravité 1 : {G[1]} ; seuil {'ATTEINT' if not G[3] and G[2] <= 5 else 'pas atteint'}")
    print("les plus basses :", " ".join(f"{p}:{v:.0f}" for p, v in sorted(notes.items(), key=lambda x: x[1])[:14]))
    for g in (3, 2):
        c = collections.Counter(e["categorie"] for e in R if e["gravite"] == g); print(f"gravité {g} par catégorie :", dict(c.most_common()))
        for e in (e for e in R if e["gravite"] == g and ("--tout" in sys.argv or g == 3)):
            print(f"  {e['pk']:5d} {e['cote']} {e['azimut_deg']:+4d}° {e['distance']:7s} {e['categorie']:9s} PHOTO {e['photo'][:90]} | RENDU {e['rendu'][:90]} | {e['cause'][:70]}")


if __name__ == "__main__":
    main()
