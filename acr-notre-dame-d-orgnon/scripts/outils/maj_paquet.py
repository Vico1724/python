"""Met à jour une partie du paquet Unreal sans relancer toute l'étape 16 (essais rapides de la boucle photo / rendu, 27/12/2026).

    python scripts/outils/maj_paquet.py vegetation [mobilier roche constructions herbes litiere sol ...]

Relit paquet_unreal/manifeste.json, retire les éléments des familles demandées, les refait avec les mêmes fonctions que
16_paquet_unreal.py et réécrit le manifeste. Le paquet livré au PC vient toujours d'un passage complet de l'étape 16.
"""
from __future__ import annotations

import csv
import gzip
import importlib.util
import json
import sys
import time
from pathlib import Path

ICI = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ICI))
_s = importlib.util.spec_from_file_location("paquet16", ICI / "16_paquet_unreal.py")
m16 = importlib.util.module_from_spec(_s); sys.modules["paquet16"] = m16; _s.loader.exec_module(m16)
FAMILLES = {"vegetation": ("reelles", "broussailles", "troncs", "lierre"), "mobilier": ("mobilier", "objets"), "roche": ("roche",), "constructions": ("constructions",), "herbes": ("herbes",), "litiere": ("litiere",), "sol": ("terrain_jeu",)}
PARTAGES = ("MaterialInstance", "Texture2D", "StaticMesh")          # déjà dans le paquet pour une autre famille : gardés tels quels


def main():
    t0 = time.time(); quoi = sys.argv[1:] or ["vegetation"]; S = m16.ROOT / "paquet_unreal"; f = S / "manifeste.json"; M = json.loads(f.read_text(encoding="utf-8"))
    ref = json.loads((m16.MOD / "repere.json").read_text(encoding="utf-8")); ch = m16.m08.chaussee(); pkf = m16.PK(ch, ref)
    P = m16.Paquet(S, m16.Axes("X,Z,Y"), False, None, None); otees = {x for q in quoi for x in FAMILLES[q]}
    noms = {"vegetation": ("T_GC_Ecorce", "MI_GC_Ecorce", "T_GC_Lierre", "MI_GC_Lierre", "T_GC_Genet", "MI_GC_Genet"), "roche": ("T_GC_Calcaire", "MI_GC_Calcaire"), "constructions": ("T_GC_Construction", "MI_GC_Construction"), "litiere": ("T_GC_Litiere", "MI_GC_Litiere", "T_GC_Nappe", "MI_GC_Nappe"), "sol": ("T_Sol_", "MI_Sol_")}; debuts = tuple(x for q in quoi for x in noms.get(q, ()))
    garde = [e for e in M["elements"] if not ((e.get("fichier", "").split("/")[1:2] or [""])[0] in otees or debuts and e["nom"].startswith(debuts))]
    for e in M["elements"]:
        if e not in garde and "fichier" in e and (S / e["fichier"]).exists():
            (S / e["fichier"]).unlink()
    P.elements = garde; P.vus = {e["nom"] for e in garde}; neuf = P.ajoute

    def ajoute(e):
        """Un élément partagé avec une autre famille est déjà là : gardé, mais sa fiche est remise à jour si le maillage vient d'être refait."""
        if e["nom"] not in P.vus or e["type"] not in PARTAGES:
            return neuf(e)
        x = next(x for x in P.elements if x["nom"] == e["nom"])
        if e["type"] == "StaticMesh":
            x.clear(); x.update(e)
        return x
    P.ajoute = ajoute; sol = m16.Sol(); print(f"paquet relu, {len(M['elements']) - len(garde)} éléments à refaire ({time.time() - t0:.0f} s)", flush=True)
    if "sol" in quoi:
        import argparse
        import numpy as np
        import shapely
        G, D = ch["G"][:, :2], ch["D"][:, :2]; ruban = shapely.union_all(shapely.make_valid(shapely.polygons([np.array([G[i], G[i + 1], D[i + 1], D[i], G[i]]) for i in range(len(G) - 1)]))); shapely.prepare(ruban)
        print(m16.terrain_jeu(P, ref, argparse.Namespace(bord_enrobe=0), ch, ruban), f"{time.time() - t0:.0f} s", flush=True); M["sol"] = P.sol
    if "vegetation" in quoi:
        import paquet_vegetation
        a = [r for r in csv.DictReader(open(m16.OUT / "arbres.csv", encoding="utf-8")) if r.get("maillage")]
        with gzip.open(m16.OUT / "arbustes.csv.gz", "rt", encoding="utf-8") as h:
            b = [r for r in csv.DictReader(h) if r.get("maillage")]
        paquet_vegetation.poser(P, m16, ref, sol, pkf, a, b)
    if "mobilier" in quoi:
        m16.mobilier_du_bord(P, ref, pkf, sol, None)
    if "roche" in quoi:
        import paquet_roche
        paquet_roche.poser(P, m16, ref, sol)
    if "constructions" in quoi:
        import constructions
        constructions.poser(P, m16, ref)
    if "litiere" in quoi:
        import litiere
        litiere.poser(P, m16, ref, ch)
    if "herbes" in quoi:
        m16.herbes_du_bord(P, ref, ch, pkf, sol, None, None)
    M["elements"] = P.elements; f.write_text(json.dumps(M, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n"); print(f"manifeste réécrit : {len(P.elements)} éléments ({time.time() - t0:.0f} s)")


if __name__ == "__main__":
    main()
