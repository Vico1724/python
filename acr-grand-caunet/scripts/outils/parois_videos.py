"""Parois rocheuses recoupées avec les vidéos (reconnaissance et course) : data/reference/releve_parois_videos.json.

Demande du directeur (12/12/2026) : « recroise Street View avec les différentes vidéos car le bas des reliefs sur Street
View est parfois flouté », après son jugement sur la version du 11/12 : parois « modélisées à moitié », strates « en
escalier » et « en excroissance ». Le relevé (136 points, vidéos et Street View côte à côte) classe chaque paroi :
  A front massif karstique, B bande basse de bancs cassés en blocs, C plaquettes délitées : ROCHE EN PLACE, face plane à
    joints, sans marche saillante -> clé « roche_du_jeu » : habillée des parois sculptées du jeu (16_paquet_unreal.py) ;
  D talus de marne et de cailloutis à 40-60°, sans face franche -> genre « eboulis » (sol peint, pierres semées) ;
  E blocs et lapiaz épars -> roche du jeu, basse ;
  F rocaille ou talus bas -> genre « eboulis ».
Il corrige aussi les hauteurs (la plus haute des deux lectures, sauf quand la vidéo dit « trop haut »), la distance du
pied au bord de l'enrobé, et retire ce qui n'est pas de la roche (ponts, aire sableuse, talus d'herbe).

Réécrit data/reference/parois_rocheuses.json à partir de la sauvegarde parois_rocheuses.avant_videos_20261212.json,
créée au premier passage : on peut le relancer.

Usage : python scripts/outils/parois_videos.py [--essai]
"""
import argparse
import json
import shutil
from pathlib import Path

import numpy as np

RACINE = Path(__file__).resolve().parents[2]
F = RACINE / "data" / "reference" / "parois_rocheuses.json"
SAUVE = RACINE / "data" / "reference" / "parois_rocheuses.avant_videos_20261212.json"
RELEVE = RACINE / "data" / "reference" / "releve_parois_videos.json"
SOURCE = "videos_2026_12_12"

ROCHE = set("ABCE")                                   # types habillés de roche du jeu
BORNES = {18: (1686.0, None), 25: (2705.0, None), 26: (None, 2975.0), 38: (4600.0, None), 17: (1548.0, None), 0: (None, 3210.0)}
RETIREES = {43}                                       # PK 6 439-6 464 : herbe seule sur les deux vidéos
TEINTES = {19: "ocre", 20: "ocre", 27: "ocre", 22: "clair", 23: "clair", 41: "clair", 2: "clair"}
VIDEO_SEULE = {41}                                    # la vidéo dit « un peu forte » : sa hauteur l'emporte
AJOUTS = [  # absentes du fichier, vues à la course (confiance basse) : bande basse entre deux parois
    {"pk_debut_m": 3757.0, "pk_fin_m": 3790.0, "cote": "gauche", "decalage_m": 0.5, "hauteur_m": [0.7, 1.1], "genre": "lite",
     "raide": True, "couleur": "bande rocheuse grise basse", "teinte": "gris", "continue": True, "type_releve": "B",
     "roche_du_jeu": True, "inclinaison_deg": [60, 80], "confiance": "basse", "source": SOURCE},
]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--essai", action="store_true", help="n'écrit rien")
    a = ap.parse_args()
    if not SAUVE.exists():
        shutil.copyfile(F, SAUVE)
    cfg = json.loads(SAUVE.read_text(encoding="utf-8"))
    rel = json.loads(RELEVE.read_text(encoding="utf-8"))
    parois = cfg["parois"]
    garde = []
    for r in rel["parois"]:
        i = r["indice_parois_rocheuses"]
        if i is None or i in RETIREES:
            continue
        e = dict(parois[i])
        t = r["type_releve"].split()[0]
        d0, d1 = BORNES.get(i, (None, None))
        if d0:
            e["pk_debut_m"] = d0
        if d1:
            e["pk_fin_m"] = d1
        e.pop("pk_corrige_m", None) if (d0 or d1) else None
        h = r["hauteur_m"]
        profil = [[float(p), float(v)] for p, v in h] if h and isinstance(h[0], list) else None
        ancien = e.get("profil_hauteur_m")
        if profil:
            pk = sorted({p for p, _ in profil} | {p for p, _ in (ancien or [])})
            pk = [p for p in pk if e["pk_debut_m"] <= p <= e["pk_fin_m"]] or [e["pk_debut_m"], e["pk_fin_m"]]
            v = np.interp(pk, *zip(*profil))
            if ancien and i not in VIDEO_SEULE and t in ROCHE:
                v = np.maximum(v, np.interp(pk, *zip(*ancien)))
            e["profil_hauteur_m"] = [[float(p), round(float(x), 2)] for p, x in zip(pk, v)]
            e["hauteur_m"] = [round(float(v.min()), 2), round(float(v.max()), 2)]
        else:
            e["hauteur_m"] = [float(h[0]), float(h[1])] if t not in ROCHE or not ancien else \
                [min(float(h[0]), e["hauteur_m"][0]), max(float(h[1]), e["hauteur_m"][1])]
            if not ancien:
                e.pop("hauteur_corrigee_m", None)
        e["type_releve"] = t
        e["inclinaison_deg"] = r["inclinaison_deg"]
        pied = r["pied"].get("distance_bord_enrobe_m")
        e["pied_m"] = pied
        if t in ROCHE:
            e["roche_du_jeu"] = True
            e["genre"] = "blocs" if t == "E" else "lite"
            e["raide"] = True
            e["continue"] = True
            if pied:
                e["decalage_m"] = round(float(np.clip(0.6 * pied[0] + 0.4 * pied[1], 0.35, 4.0)), 2)
            e["teinte"] = TEINTES.get(i, "gris")
        else:
            e["genre"] = "eboulis"
            e["raide"] = False
            for c in ("continue", "profil_hauteur_m", "teinte", "roche_du_jeu"):
                e.pop(c, None)
            if t == "D":
                e["nature"] = "marne"                 # talus de marne et de cailloutis, beige-ocre
                e["hauteur_m"] = [min(1.5, e["hauteur_m"][0]), min(1.5, e["hauteur_m"][1])]   # rocaille : pierres au pied du talus
        e["releve_videos"] = r["ecart_avec_parois_rocheuses"]
        e["source_videos"] = SOURCE
        if e["pk_fin_m"] - e["pk_debut_m"] >= 6.0:
            garde.append(e)
    garde += AJOUTS
    garde.sort(key=lambda e: (e["cote"], e["pk_debut_m"]))
    cfg["parois"] = garde
    cfg["videos_20261212"] = {"script": "scripts/outils/parois_videos.py", "releve": "data/reference/releve_parois_videos.json",
                              "sauvegarde": SAUVE.name, "types": rel["types"]}
    n_r = sum(1 for e in garde if e.get("roche_du_jeu"))
    print(f"{len(garde)} parois ({len(parois)} avant) : {n_r} en roche du jeu, "
          f"{sum(e['pk_fin_m'] - e['pk_debut_m'] for e in garde if e.get('roche_du_jeu')):.0f} m ; "
          f"{sum(1 for e in garde if e['genre'] == 'eboulis')} en rocaille ou talus")
    for e in garde:
        print(f"  {e['pk_debut_m']:6.0f}-{e['pk_fin_m']:6.0f} {e['cote'][:1]} {e.get('type_releve', '?')} {e['genre']:8s} "
              f"h {e['hauteur_m']} pied {e['decalage_m']} {e.get('teinte', '')}")
    if not a.essai:
        F.write_text(json.dumps(cfg, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
