"""Contrôle d'un relevé de bords rendu par un agent (docs/releve/consigne_bords.md), et position réelle de chaque objet.

    python scripts/outils/verifier_releve.py <fichier.json> <pk0> <pk1>     # erreurs, puis « OK »

Vérifie les codes, la présence de chaque planche attendue, et compare la position calculée depuis le pixel du pied (rayon de
la photo coupé par le relief LiDAR) au PK et à la distance lus sur la règle.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import chaussee_photos as cp  # noqa: E402
import planches_releve as pr  # noqa: E402

SOLS = {"terre_rouge", "terre_brune", "gravier_clair", "aiguilles", "feuilles_mortes", "herbe_verte", "herbe_seche", "roche", "enrobe", "beton"}
APRES = {"paroi", "talus_roche", "talus_terre", "plat", "descente", "parapet", "mur", "cloture", "aire", "chemin"}
ESPECES = {"pin_alep", "pin_sylvestre", "chene_vert", "chene_blanc", "chene_kermes", "genevrier", "cypres", "olivier", "buis", "romarin", "ciste",
           "thym", "genet", "lentisque", "filaire", "arbousier", "erable", "frene", "peuplier", "figuier", "ronces", "lierre", "salsepareille",
           "herbe_haute"}
TYPES = {"arbre", "chemin", "poteau_bois", "poteau_beton", "poteau_metal", "cable", "panneau", "borne", "balise", "cloture", "grillage", "portail",
         "barriere", "mur", "muret", "parapet", "garde_corps", "glissiere", "buse", "tampon", "armoire", "maison", "citerne", "rocher", "souche",
         "tas_de_pierres", "ruine", "ligne_peinte", "autre"}
esp_ok = lambda e: e in ESPECES or str(e).startswith("autre:")


def attendues(pk0, pk1):
    ids, _, _, s = cp.poses()
    return {ids[i][:8]: i for i in pr.retenues() if pk0 <= s[i] < pk1}


def controler(L, pk0, pk1):
    err, avis = [], []
    att = attendues(pk0, pk1); ids, _, _, s = cp.poses()
    vues = [e.get("photo") for e in L]
    err += [f"planche absente : {k} (PK {s[i]:.0f})" for k, i in att.items() if k not in vues]
    err += [f"planche inconnue ou hors de ton lot : {k}" for k in vues if k not in att]
    err += [f"planche en double : {k}" for k in set(vues) if vues.count(k) > 1]
    for e in L:
        n = e.get("photo")
        for c in ("g", "d"):
            v = e.get(c)
            if not isinstance(v, dict):
                err.append(f"{n} : côté « {c} » absent"); continue
            if v.get("sol") not in SOLS: err.append(f"{n} {c} : sol « {v.get('sol')} »")
            if v.get("sol2") is not None and v.get("sol2") not in SOLS: err.append(f"{n} {c} : sol2 « {v.get('sol2')} »")
            if v.get("apres") not in APRES: err.append(f"{n} {c} : apres « {v.get('apres')} »")
            for k, a, b in (("larg", 0, 30), ("roche", 0, 100), ("hroche", 0, 40)):
                if not isinstance(v.get(k), (int, float)) or not a <= v[k] <= b: err.append(f"{n} {c} : {k} = {v.get(k)}")
            b, a = v.get("buis") or {}, v.get("arbres") or {}
            if not isinstance(b.get("dens"), (int, float)) or not isinstance(b.get("h"), (int, float)) or not all(map(esp_ok, b.get("esp") or [])):
                err.append(f"{n} {c} : buis {b}")
            if not isinstance(a.get("couvert"), (int, float)) or not isinstance(a.get("h"), (int, float)) or not all(map(esp_ok, (a.get("esp") or {}))):
                err.append(f"{n} {c} : arbres {a}")
            if not isinstance(v.get("surplomb"), bool): err.append(f"{n} {c} : surplomb doit être true ou false")
        for o in e.get("objets") or []:
            q = f"{n} objet {o.get('type')} PK {o.get('pk')}"
            if o.get("type") not in TYPES: err.append(f"{q} : type inconnu")
            if o.get("cote") not in ("g", "d"): err.append(f"{q} : cote « {o.get('cote')} »")
            if o.get("conf") not in ("elevee", "moyenne", "faible"): err.append(f"{q} : conf « {o.get('conf')} »")
            if o.get("type") == "arbre" and not esp_ok(o.get("esp")): err.append(f"{q} : esp « {o.get('esp')} »")
            pd = o.get("pied")
            if not (isinstance(pd, list) and len(pd) == 2 and 0 <= pd[0] < pr.LP and 0 <= pd[1] < 2 * (pr.HP + pr.TITRE)):
                err.append(f"{q} : pied {pd} hors de la planche"); continue
            if ("g" if pd[1] < pr.TITRE + pr.HP else "d") != o.get("cote"):
                err.append(f"{q} : le pied {pd} est dans l'autre vue"); continue
            if n in att and isinstance(o.get("pk"), (int, float)):
                r = pr.position(att[n], *pd)
                if r is None:
                    avis.append(f"{q} : pied au-dessus de l'horizon ou à plus de 60 m"); continue
                import lidar_brut as lb
                pk, t = lb.repere_route(np.array([[r[1], r[2]]])); S, E = pr._bords()
                d = abs(float(t[0])) - abs(float(np.interp(pk[0], S, E[:, 0 if o["cote"] == "g" else 1])))
                if abs(pk[0] - o["pk"]) > 6 or abs(d - (o.get("dist") or 0)) > 4:
                    avis.append(f"{q} : la règle donne PK {o['pk']} à {o.get('dist')} m, ton pixel tombe au PK {pk[0]:.0f} à {d:.1f} m : revois le pied ou le PK")
    return err, avis


if __name__ == "__main__":
    f, pk0, pk1 = sys.argv[1], float(sys.argv[2]), float(sys.argv[3])
    L = json.loads(Path(f).read_text(encoding="utf-8")); err, avis = controler(L, pk0, pk1)
    for x in err[:60]:
        print("ERREUR", x)
    for x in avis[:40]:
        print("À REVOIR", x)
    print(f"{len(L)} planches, {sum(len(e.get('objets') or []) for e in L)} objets, {len(err)} erreurs, {len(avis)} positions à revoir")
    print("OK" if not err else "À CORRIGER")
