"""Crée le projet d'une nouvelle spéciale à partir de celui du Grand Caunet, sans retouche à la main.

Le projet acr-grand-caunet contient encore, dans son code, des valeurs propres au Grand Caunet (identifiant, emprise,
routes, origines de grilles, zone de départ, carrefour du Lion d'Or, PK d'essai…). Ce script en fait une copie
`acr-<id>` et y remplace chacune de ces valeurs par celle de `speciale.json`, en vérifiant que chaque remplacement a
trouvé son repère exactement le nombre de fois attendu. Si le code du Grand Caunet a changé et qu'un repère manque,
il s'arrête avant d'écrire quoi que ce soit et dit lequel.

Il ne modifie jamais le projet du Grand Caunet : il le lit seulement.

Ce qu'il produit dans <vers> :
  - scripts/ et pc/ du Grand Caunet, avec les valeurs de la spéciale ;
  - les fichiers de référence génériques copiés tels quels (matières, catalogue du jeu, ressources) ;
  - les fichiers de référence propres à une spéciale en SQUELETTE : mêmes rubriques, listes vides, à remplir par les
    relevés (étape 5 du skill) ; leurs réglages généraux (types, genres, valeurs par défaut) sont gardés ;
  - pc/config/noms-<id>.toml (nom au menu), speciale.json, CREATION.json (bilan) et LISEZMOI.md ;
  - avec « "hote": "munster" » dans speciale.json (greffe sur Munster, 25/11/2026 ; défaut « hafren », rien ne change) :
    greffe_munster.ps1 et hote_munster.toml du skill dans pc/scripts/, la retouche 0011 dans pc/hote_munster/,
    $script:Hote = 'Munster' dans commun.ps1, et 4_construire.ps1 appelle greffe_munster.ps1 au lieu de ajout_copie.ps1.

Usage :
  python creer_speciale.py <speciale.json> [--depuis <acr-grand-caunet>] [--vers <dossier>] [--essai]
  python creer_speciale.py --controle <dossier acr-<id>>      # données prêtes pour tout_lancer.py ?

  --essai : tout est calculé et vérifié, la copie est faite dans un dossier temporaire puis compilée, et rien
            n'est laissé ailleurs. C'est le test à lancer après toute mise à jour du projet du Grand Caunet.

Test d'acceptation : avec le speciale.json du Grand Caunet (references/gabarit_speciale.json), les scripts copiés sont
identiques octet pour octet à ceux du Grand Caunet (bilan « scripts identiques à la source : oui »).
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import pprint
import py_compile
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ICI = Path(__file__).resolve().parent
SOURCE_DEFAUT = ICI.parents[1] / "acr-grand-caunet"

# --- ce qui est copié -------------------------------------------------------------------------------------------
COPIER = ["scripts", "pc", "requirements.txt"]
IGNORER = {"__pycache__", "echantillon"}                     # échantillon : 200 m du Grand Caunet, pour l'essai E4
REF_GENERIQUES = ["matieres_du_jeu.json", "ressources_cc0.json", "catalogue_jeu_25170642.txt.gz",
                  "acr_paks_build_25170642.csv"]
# fichiers de référence propres à la spéciale : squelette (listes vidées, réglages généraux gardés)
REF_SQUELETTES = ["aires_et_pistes.json", "aspect_chaussee.json", "bords_vegetation.json", "calage_reco_reperes.json",
                  "carrefours_annexes.json", "chaussee_corrections.json", "glissieres.json", "marquage_route.json",
                  "mobilier_bord_de_route.json", "notes_copilote_retouches.json", "ouvrages_parapets.json",
                  "parois_rocheuses.json", "zone_depart.json"]
# rubriques gardées telles quelles dans les squelettes (catalogues du jeu, réglages) même si ce sont des listes
GARDER = {"mobilier_bord_de_route.json": {"types", "conventions_du_jeu", "vehicules_du_jeu"}}
# textes protégés des remplacements globaux. Depuis le 18/11/2026 (docs/20_plusieurs_speciales.md du Grand Caunet), une
# nouvelle spéciale s'AJOUTE au lieu « Sainte Baume Rallye » à côté du Grand Caunet (mode ajout) : ses conteneurs portent
# son nom (zz_acrxs_<id>_P, zz_gc_<id>_P). Restent communs : le conteneur des tables du menu, unique, fait par le Grand
# Caunet ; la ligne du lieu commun ; le dossier du directeur (vidéos).
# Depuis le 18/11/2026 (§ 20.8), le Grand Caunet est lui-même sur sa copie AcrXsGrandCaunet : son identifiant et sa
# variante, modèle des spéciales ajoutées, restent ceux du Grand Caunet dans la copie.
PROTEGES = ["zz_acrxs_grandcaunet_table_9_P", "$script:LieuAjout = 'GrandCaunet'", "Projet_grand_caunet",
            "$script:IdGrandCaunet = 'AcrXsGrandCaunet'", "$script:VarianteModeleAjout = 'AcrXsGrandCaunetFullForward'"]
NE_PAS_TOUCHER = ("pc/patches/",)                           # retouches d'acr-ref : appliquées telles quelles
EXT_CODE = {".py", ".ps1", ".toml"}
# Second hôte, Munster (greffe du 25/11/2026, dossier hote_munster/ du skill). Ses fichiers sont copiés tels quels APRÈS les
# remplacements : greffe_munster.ps1 cite le lieu « GrandCaunet » et la variante « AcrXsGrandCaunetFullForward », qui
# doivent rester. La retouche 0011 ne va pas dans pc/patches : 2_recuperer_acrxs.ps1 y applique tout sans
# --ignore-whitespace, ce qui échoue sur tools/acr-ref/Program.cs (en CRLF dans Z:\acrxs\acr-extrastages), et il
# construirait bin\acr-ref et bin\acr-additive au lieu des dossiers -munster que lit la greffe. Elle est installée par
# hote_munster/installer_outils_munster.ps1 du skill.
HOTES = ("hafren", "munster")
HOTE_MUNSTER = ICI.parent / "hote_munster"
FICHIERS_MUNSTER = {"pc/scripts/greffe_munster.ps1": "greffe_munster.ps1",
                    "pc/scripts/hote_munster.toml": "hote_munster.toml",
                    "pc/hote_munster/0011-hote-munster.patch": "0011-hote-munster.patch"}


class Echec(Exception):
    pass


def lire_brut(p: Path) -> str:
    """Texte tel quel, fins de ligne comprises (CRLF des .ps1), pour que l'écriture ne change que ce qui est voulu."""
    with open(p, encoding="utf-8", newline="") as f:
        return f.read()


def lire_hote(v) -> str:
    """Rubrique « hote » de speciale.json : « hafren » (défaut ; le gabarit écrit « Hafren South 1/2 ») ou « munster »."""
    h = str(v or "hafren").strip().lower()
    return "hafren" if h.startswith("hafren") else h


# --- lecture et valeurs dérivées --------------------------------------------------------------------------------
def charger(chemin: Path) -> dict:
    s = json.loads(chemin.read_text(encoding="utf-8"))
    manque = [k for k in ("id", "id_stage_ir", "nom", "rallye", "annee", "routes_bd_topo", "intermediaires_chrono",
                          "longueur_menu_km", "emprise_lonlat", "options") if k not in s]
    if manque:
        raise Echec(f"speciale.json : rubriques manquantes : {', '.join(manque)}")
    if not re.fullmatch(r"[a-z][a-z0-9_]*", s["id"]):
        raise Echec("speciale.json : « id » en minuscules, chiffres et _ (ex. col_de_l_espigoulier)")
    if not re.fullmatch(r"[a-z][a-z0-9_]*_rally_\d\d_route_\d", s["id_stage_ir"]):
        raise Echec("speciale.json : « id_stage_ir » de la forme <lieu>_rally_<nn>_route_<n> (exigé par acr-ref)")
    s.setdefault("lieu", "France")
    s.setdefault("routes_ouvrages", {"avant": s["routes_bd_topo"][0], "apres": s["routes_bd_topo"][-1],
                                     "pk_pont_modele_m": 0.0})
    s.setdefault("grands_carrefours_routes", [])
    s.setdefault("zone_depart", {})
    s.setdefault("prolongements", {})
    s.setdefault("carrefour_pose_a_part_pk", None)
    s.setdefault("pk_arrivee_m", round(1000 * s["longueur_menu_km"]))
    lg = 1000 * s["longueur_menu_km"]
    s.setdefault("pk_essai", {"e3": round(0.25 * lg), "e4": [round(0.25 * lg) - 100, round(0.25 * lg) + 100],
                              "figure_chaussee": [round(0.3 * lg), round(0.3 * lg) + 300]})
    s["nom_unreal"] = s.get("nom_unreal") or "".join(m.capitalize() for m in s["id"].split("_"))
    if not re.fullmatch(r"[A-Z][A-Za-z0-9]{2,40}", s["nom_unreal"]):
        raise Echec("speciale.json : « nom_unreal » en PascalCase, lettres et chiffres (identifiant de la copie de Hafren South)")
    s["id_compact"] = s["id"].replace("_", "")
    s["grilles"] = s.get("grilles") or grilles_depuis_emprise(s["emprise_lonlat"])
    s["hote"] = lire_hote(s.get("hote"))
    if s["hote"] not in HOTES:
        raise Echec(f"speciale.json : « hote » « {s['hote']} » inconnu : {' ou '.join(HOTES)} (défaut : hafren)")
    if s["hote"] == "munster":
        if s["id"] == "grand_caunet":
            raise Echec("speciale.json : le Grand Caunet reste sur sa copie de Hafren South (« hote » : hafren)")
        manque = [n for n in FICHIERS_MUNSTER.values() if not (HOTE_MUNSTER / n).is_file()]
        if manque:
            raise Echec(f"hôte Munster : absent(s) de {HOTE_MUNSTER} : {', '.join(manque)}")
    return s


def grilles_depuis_emprise(e: list[float]) -> dict:
    """Origines des grilles en Lambert-93, sous l'emprise : ce ne sont que des origines d'index (dalles de 500 m et
    100 m, grille kilométrique de l'anneau lointain qui va jusqu'à 30 km de la route, origine soustraite avant le
    passage en float32). Toute valeur au sud-ouest de ce qu'elles indexent convient."""
    from pyproj import Transformer
    t = Transformer.from_crs("EPSG:4326", "EPSG:2154", always_xy=True)
    xs, ys = zip(*(t.transform(lon, lat) for lon in (e[0], e[2]) for lat in (e[1], e[3])))
    x0, y0 = min(xs), min(ys)
    return {"grille0": [math.floor(x0 / 500) * 500.0, math.floor(y0 / 500) * 500.0],
            "loin0": [math.floor((x0 - 32000) / 1000) * 1000, math.floor((y0 - 32000) / 1000) * 1000],
            "origine_locale": [math.floor(x0 / 20000) * 20000.0, math.floor(y0 / 20000) * 20000.0]}


def py(v) -> str:
    """Littéral Python lisible (tuples pour les couples)."""
    return repr(v)


# --- les remplacements ------------------------------------------------------------------------------------------
def regles(s: dict) -> list[tuple]:
    """(fichier, ancien, nouveau, nombre attendu). « ancien » est une chaîne exacte, ou re.compile(...) pour un bloc.
    Une règle dont le nouveau texte est égal à l'ancien ne change rien : c'est le cas de toutes avec le Grand Caunet."""
    o = s["options"]
    g = s["grilles"]
    ro = s["routes_ouvrages"]
    pe = s["pk_essai"]
    zd = s["zone_depart"]
    R = []
    # identité, géographie
    R += [("scripts/acr_geo.py", 'OFFICIAL = REF / "es_grand_caunet_2026_officiel.json"',
           f'OFFICIAL = REF / "es_{s["id"]}_{s["annee"]}_officiel.json"', 1),
          ("scripts/acr_geo.py", "BBOX_LONLAT = (5.610, 43.225, 5.685, 43.268)",
           "BBOX_LONLAT = (" + ", ".join(f"{v:.3f}" for v in s["emprise_lonlat"]) + ")", 1),
          ("scripts/02_trace_es.py", 'STAGE_ROADS = {"D3D", "D1", "D3"}',
           "STAGE_ROADS = {" + ", ".join(f'"{r}"' for r in s["routes_bd_topo"]) + "}", 1),
          ("scripts/02_trace_es.py", "ES Le Grand Caunet 2026", f"ES {s['nom']} {s['annee']}", 3),
          ("scripts/06_figures.py", "Sainte-Baume Rallye 2026", f"{s['rallye']} {s['annee']}", 1),
          ("scripts/09_export_stage_ir.py", 'STAGE_ID = "grand_caunet_rally_01_route_0"',
           f'STAGE_ID = "{s["id_stage_ir"]}"', 1),
          ("scripts/09_export_stage_ir.py", 'NOM = "Le Grand Caunet"', f'NOM = "{s["nom"]}"', 1),
          ("scripts/09_export_stage_ir.py", '"name": "Le Grand Caunet, Bouches-du-Rhône, France"',
           f'"name": "{s["nom"]}, {s["lieu"]}"' if s["id"] != "grand_caunet" else
           '"name": "Le Grand Caunet, Bouches-du-Rhône, France"', 1),
          ("scripts/09_export_stage_ir.py", 'SPLITS = ("INTER2", "INTER6")',
           "SPLITS = (" + "".join(f'"{x}", ' for x in s["intermediaires_chrono"]).rstrip(", ")
           + ("," if len(s["intermediaires_chrono"]) == 1 else "") + ")", 1),
          ("pc/scripts/commun.ps1", "$script:IdSpeciale = 'grand_caunet_rally_01_route_0'",
           f"$script:IdSpeciale = '{s['id_stage_ir']}'", 1),
          # mode ajout : la spéciale a sa propre copie de Hafren South, rangée dans le lieu du Grand Caunet
          ("pc/scripts/commun.ps1", "$script:IdAjout = 'AcrXsGrandCaunet'",
           "$script:IdAjout = 'AcrXsGrandCaunet'" if s["id"] == "grand_caunet" else f"$script:IdAjout = '{s['nom_unreal']}'", 1),
          ("pc/scripts/6_table_asphalte.ps1", "[double]$LongueurKm = 6.738",
           f"[double]$LongueurKm = {s['longueur_menu_km']}", 1),
          ("pc/scripts/6_table_asphalte.ps1", "6_table_asphalte.ps1 -LongueurKm 6.738",
           f"6_table_asphalte.ps1 -LongueurKm {s['longueur_menu_km']}", 1)]
    # grilles
    R += [("scripts/16_paquet_unreal.py", "GRILLE0 = (913500.0, 6240500.0)",
           f"GRILLE0 = ({g['grille0'][0]:.1f}, {g['grille0'][1]:.1f})", 1),
          ("scripts/16_paquet_unreal.py", "LOIN0 = (880000, 6210000)",
           f"LOIN0 = ({int(g['loin0'][0])}, {int(g['loin0'][1])})", 1),
          ("scripts/14_textures_sol.py", "ORIGINE_LOCALE = (900000.0, 6240000.0)",
           f"ORIGINE_LOCALE = ({g['origine_locale'][0]:.1f}, {g['origine_locale'][1]:.1f})", 1)]
    # PK d'essai et de contrôle
    R += [("scripts/16_paquet_unreal.py", "PK_E3 = 1653.0", f"PK_E3 = {float(pe['e3']):.1f}", 1),
          ("scripts/16_paquet_unreal.py", "PK_E4 = (1600.0, 1800.0)",
           f"PK_E4 = ({float(pe['e4'][0]):.1f}, {float(pe['e4'][1]):.1f})", 1),
          ("scripts/16_paquet_unreal.py", '"figure": {"pk": (2100.0, 2400.0)',
           f'"figure": {{"pk": ({float(pe["figure_chaussee"][0]):.1f}, {float(pe["figure_chaussee"][1]):.1f})', 1),
          ("scripts/16_paquet_unreal.py", '("arrivée (PK 6736)", 6736.0)',
           f'("arrivée (PK {int(s["pk_arrivee_m"])})", {float(s["pk_arrivee_m"]):.1f})', 1)]
    # ouvrages : route avant / après la limite (valeurs par défaut des parapets), pont pris comme modèle des figures
    a, b = ro["avant"], ro["apres"]
    R += [("scripts/11_route_ouvrages.py", 'route = "D3D" if c < dflt["pk_limite_D3D_D1_m"] else "D1"',
           f'route = "{a}" if c < dflt["pk_limite_D3D_D1_m"] else "{b}"', 1)]
    ancien_fig = ('    d3d = min((d for d in decks if d["cfg"]["route"] == "D3D"), key=lambda d: abs(sum(d["pk"]) / 2 - 1661))\n'
                  '    d1 = max((d for d in decks if d["cfg"]["route"] == "D1"), key=lambda d: d["pk"][1] - d["pk"][0])\n'
                  '    for nom, d, kw in (("pont_d3d", d3d, {}), ("pont_d1", d1, {"recul": 30.0, "lat": 45.0, "haut": 8.0})):\n'
                  '        e_, a_ = vue_pont(ch, ref, mnt, rg, d, **kw)\n'
                  '        vues.append((nom, e_, a_, 55))\n'
                  '    i = int(np.searchsorted(ch["pk"], d3d["pk"][0])) - 30                 # vue conducteur avant le pont\n'
                  '    vues.append(("pont_d3d_conducteur",')
    if s["id"] == "grand_caunet":
        nouveau_fig = ancien_fig
    else:   # sans pont sur l'une des routes, la figure est sautée au lieu d'arrêter l'étape 11
        nouveau_fig = (f'    d3d = min((d for d in decks if d["cfg"]["route"] == "{a}"), key=lambda d: abs(sum(d["pk"]) / 2 - {float(ro["pk_pont_modele_m"]):.0f}), default=None)\n'
                       f'    d1 = max((d for d in decks if d["cfg"]["route"] == "{b}"), key=lambda d: d["pk"][1] - d["pk"][0], default=None)\n'
                       '    for nom, d, kw in (("pont_d3d", d3d, {}), ("pont_d1", d1, {"recul": 30.0, "lat": 45.0, "haut": 8.0})):\n'
                       '        if d is None:\n'
                       '            continue\n'
                       '        e_, a_ = vue_pont(ch, ref, mnt, rg, d, **kw)\n'
                       '        vues.append((nom, e_, a_, 55))\n'
                       '    i = int(np.searchsorted(ch["pk"], (d3d or d1 or {"pk": [float(ch["pk"][len(ch["pk"]) // 2])]})["pk"][0])) - 30   # vue conducteur avant le pont\n'
                       '    vues.append(("pont_d3d_conducteur",')
    R += [("scripts/11_route_ouvrages.py", ancien_fig, nouveau_fig, 1),
          ("scripts/07_chaussee_precise.py", 'half = 30 if r["numero"] == "D1" else JUNCTION_HALF',
           'half = 30 if r["numero"] == "D1" else JUNCTION_HALF' if s["id"] == "grand_caunet" else
           f'half = 30 if r["numero"] in {set(s["grands_carrefours_routes"]) or "()"} else JUNCTION_HALF', 1)]
    # zone de départ (fenêtre des aires de gravier, voies, parking aplani) et carrefours
    loin = [-1.0e7, -1.0e7, -1.0e7 + 1, -1.0e7 + 1]              # fenêtre hors de toute grille : rien n'y est fait
    if s["id"] != "grand_caunet":
        fen = zd.get("fenetre_l93") or loin
        R += [("scripts/15b_sols_du_jeu.py", "ZD_FENETRE_L93 = (916950.0, 6240930.0, 917070.0, 6241070.0)",
               "ZD_FENETRE_L93 = (" + ", ".join(f"{float(v):.1f}" for v in fen) + ")", 1),
              ("scripts/15b_sols_du_jeu.py", re.compile(r"^ZD_VOIES_L93 = \[.*?^\]\r?\n", re.S | re.M),
               "ZD_VOIES_L93 = " + py([[tuple(p) for p in v] for v in zd.get("voies_l93", [])]) + "\n", 1),
              ("scripts/aplanissements.py", 'NOTES = ("parking du Grand Caunet", "accès nord du parking")',
               "NOTES = " + py(tuple(zd.get("aplanir_notes", []))), 1),
              ("scripts/12_carrefours_annexes.py", re.compile(r"^PROLONGEMENTS = \{.*?^\}\r?\n", re.S | re.M),
               "PROLONGEMENTS = " + pprint.pformat(s["prolongements"], width=110, sort_dicts=False) + "\n", 1),
              ("scripts/25_recaler_objets_reco.py", "CARREFOUR = (3600.0, 3712.0)",
               "CARREFOUR = " + (py(tuple(float(v) for v in s["carrefour_pose_a_part_pk"]))
                                 if s["carrefour_pose_a_part_pk"] else "(-1.0e9, -1.0e9)"), 1)]
    # libellés des figures de contrôle placés à des PK du Grand Caunet (06, 07) : retirés
    if s["id"] != "grand_caunet":
        R += [("scripts/06_figures.py",
               '(("D3D\\nForêt de Font-Blanche", 1500, -150, 0), ("Le Lion d\'Or\\n(carrefour D3D / D1)", 3619, 20, 12),\n'
               '                           ("D1 vers Roquefort-la-Bédoule", 5200, -60, 22))', "()", 1),
              ("scripts/06_figures.py", 'f"point bas {z[i]:.0f} m\\n(Le Lion d\'Or)"', 'f"point bas {z[i]:.0f} m"', 1),
              ("scripts/07_chaussee_precise.py", ', (3620.0, "carrefour du Lion d\'Or")]', "]", 1),
              ("scripts/07_chaussee_precise.py", '"approche : contrôle horaire, carrefour D3 / D3D"',
               '"approche : contrôle horaire"', 1),
              ("scripts/07_chaussee_precise.py", '"approche : parking"', '"approche (PK -90)"', 1),
              # étendue traitée par 07 : jusqu'au point stop + 197 m, comme au Grand Caunet (STOP 7 263 -> 7 460) ;
              # oubli trouvé sur La Sainte Baume 1 le 18/11/2026 (IndexError : zone « sortie » vide)
              ("scripts/07_chaussee_precise.py", "PK_MIN, PK_MAX = -200.0, 7460.0",
               f"PK_MIN, PK_MAX = -200.0, {float(s.get('pk_stop_m', s['pk_arrivee_m'] + 527)) + 197.0:.1f}", 1),
              ("scripts/07_chaussee_precise.py", '"longueur_officielle_m": 6702,',
               f'"longueur_officielle_m": {round(1000 * s["longueur_menu_km"])},', 1),
              ("scripts/02_trace_es.py", '"longueur_officielle_m": 6702,',
               f'"longueur_officielle_m": {round(1000 * s["longueur_menu_km"])},', 1),
              # liste « ouvrages » vide (squelette, ou spéciale sans ouvrage relevé) : valeurs par défaut de la route ;
              # oubli trouvé sur La Sainte Baume 1 le 18/11/2026 (ValueError : min() iterable argument is empty)
              ("scripts/11_route_ouvrages.py",
               '        ent = min(cfg["ouvrages"], key=lambda o: abs(o["pk_centre_m"] - c))\n'
               '        if abs(ent["pk_centre_m"] - c) > 40:',
               '        ent = min(cfg["ouvrages"], key=lambda o: abs(o["pk_centre_m"] - c), default=None)\n'
               '        if ent is None or abs(ent["pk_centre_m"] - c) > 40:', 1),
              # bilan des rendus : une route sans pont (oubli trouvé sur La Sainte Baume le 18/11/2026, TypeError)
              ("scripts/11_route_ouvrages.py", '"pont_d3d_pk": [round(x) for x in d3d["pk"]],',
               '"pont_d3d_pk": [round(x) for x in d3d["pk"]] if d3d else None,', 1),
              ("scripts/11_route_ouvrages.py", '"pont_d1_pk": [round(x) for x in d1["pk"]]})',
               '"pont_d1_pk": [round(x) for x in d1["pk"]] if d1 else None})', 1)]
    # contrôle du sens des notes de 09 : entrée contre sortie se trompe au-delà de 180° (épingles de 185 à 267° sur
    # La Sainte Baume, 18/11/2026) ; on cumule la rotation porte à porte sur tout le virage
    if s["id"] != "grand_caunet":
        # 10 compressait selon la taille (> 8 Mo) alors que 09, 14, 15, 16 et la chaîne Unreal lisent toujours
        # arbres.csv en clair et arbustes.csv.gz compressé : vrai au Grand Caunet (6,6 Mo d'arbres) par hasard de
        # taille ; sur La Sainte Baume (17 km), arbres.csv.gz -> boucle infinie de 14 et troncs absents de la physique
        R += [("scripts/10_semis_arbres.py", "    if len(data) > 8e6:\n", '    if path.name == "arbustes.csv":\n', 1)]
        # murs de soutènement BD TOPO posés d'office par 11 (1,3 m au moins) : liste d'exclusion lue dans
        # ouvrages_parapets.json → murs_bdtopo_ignores (cleabs), quand les images montrent un parapet bas ou rien
        # (La Sainte Baume, revue de finition du 19/11/2026, PK 14 000, 15 000, 15 200)
        R += [("scripts/11_route_ouvrages.py",
               '        if f["properties"].get("nature") != "Mur de soutènement" or f["geometry"]["type"] != "LineString":\n',
               '        if f["properties"].get("nature") != "Mur de soutènement" or f["geometry"]["type"] != "LineString":\n'
               '            continue\n'
               '        if f["properties"].get("cleabs") in set(json.loads((REF / "ouvrages_parapets.json").read_text('
               'encoding="utf-8")).get("murs_bdtopo_ignores", [])):\n', 1)]
        R += [("scripts/09_export_stage_ir.py",
               '        f0, f1 = cen[i0 + 1] - cen[i0], cen[i1 + 1] - cen[i1]\n'
               '        droite = float(np.dot(f1, np.cross(f0, [0, 1, 0]))) > 0\n',
               '        fv = np.diff(cen[i0:i1 + 2], axis=0)             # rotation cumulée (épingles de plus de 180°)\n'
               '        fv = fv / (np.linalg.norm(fv, axis=1, keepdims=True) + 1e-9)\n'
               '        droite = float(np.einsum("ij,ij->i", fv[1:], np.cross(fv[:-1], [0, 1, 0])).sum()) > 0\n', 1)]
    # options : parc d'assistance, personnages, officiels
    if not o.get("parc_assistance", {}).get("actif", True):
        R += [("scripts/09_export_stage_ir.py", '"service_park": parc_assistance(ch, A, G, ref),',
               '"service_park": None,', 1)]
    elif "emprise" in o.get("parc_assistance", {}):
        R += [("scripts/09_export_stage_ir.py", 'PARC = {"emprise": "parking",',
               f'PARC = {{"emprise": "{o["parc_assistance"]["emprise"]}",', 1)]
    ligne7 = ("-Personnages -CellulesDecor '1LS8FPM8JIMX697U3QIPKC01K' -ExclureVisuels "
              "'Z:\\acrxs\\unreal\\hybride\\zones_complet.json' -CellulesOfficiels "
              "'A0I1JHQ2458PSST2XD0UTWQ2I','0QY7AIYF1F7BYQ1BH0V2NX22R'")
    nouv7 = ligne7
    if not o.get("personnages", True):
        nouv7 = nouv7.replace("-Personnages ", "")
    if not o.get("officiels", True):
        nouv7 = nouv7.replace(" -CellulesOfficiels 'A0I1JHQ2458PSST2XD0UTWQ2I','0QY7AIYF1F7BYQ1BH0V2NX22R'", "")
    R += [("pc/scripts/7_tout_refaire.ps1", ligne7, nouv7, 1)]
    # second hôte : greffe sur Munster (hote_munster/ du skill, 25/11/2026). Avec Hafren South, aucune règle.
    if s["hote"] == "munster":
        R += [("pc/scripts/commun.ps1", "$script:Projet = (Resolve-Path",
               "# Hôte (skill-speciale-rallye, hote_munster, 25/11/2026). 'Munster' : la spéciale, construite et contrôlée sur\n"
               "# Hafren South comme d'habitude, est greffée sur une copie du niveau de Munster par greffe_munster.ps1, que\n"
               "# 4_construire.ps1 appelle à la place de ajout_copie.ps1 (mêmes sorties : construction\\ajout_<id>\\dist). Outils :\n"
               "# bin\\acr-ref-munster, bin\\acr-additive-munster et bin\\acr-additive avec DataLayersFrom (retouche 0011,\n"
               "# installer_outils_munster.ps1 du skill). '' : copie de Hafren South (ajout_copie.ps1).\n"
               "$script:Hote = 'Munster'\n"
               "$script:Projet = (Resolve-Path", 1),
              ("pc/scripts/4_construire.ps1",
               "if ($Ajout) { . (Join-Path $PSScriptRoot 'ajout_copie.ps1') }\n",
               "if ($Ajout -and $script:Hote -eq 'Munster') {\n"
               "    # hôte Munster ($script:Hote de commun.ps1) : la construction sur Hafren South ci-dessus est greffée sur une copie\n"
               "    # du niveau de Munster (greffe_munster.ps1), au lieu d'être copiée avec tout Hafren South (ajout_copie.ps1) ;\n"
               "    # conteneur zz_acrxs_<id>_P et spécification <id>.json dans $dist, décor attendu au chemin de Get-NiveauDecor\n"
               "    $nomMenu = if ($NomAjout) { $NomAjout } else { ($stage.name -split ',')[0].Trim() }\n"
               "    $km = [math]::Round($stage.length_m / 1000, 3)\n"
               "    try { & (Join-Path $PSScriptRoot 'greffe_munster.ps1') -Construction $work -Id $Ajout -NomMenu $nomMenu -LongueurKm $km -Dist $dist -Jeu $Jeu -Travail $Travail }\n"
               "    catch { Echec \"greffe sur Munster : $_\" }\n"
               "} elseif ($Ajout) { . (Join-Path $PSScriptRoot 'ajout_copie.ps1') }\n", 1)]
    return R


def globaux(s: dict) -> list[tuple[str, str]]:
    """Remplacements appliqués à tout le code copié (.py, .ps1, .toml), hors retouches d'acr-ref, après les règles."""
    return [("noms-grand-caunet", f"noms-{s['id'].replace('_', '-')}"),
            ("ES Le Grand Caunet", f"ES {s['nom']}"),
            ("GrandCaunet", s["nom_unreal"]),
            ("grand_caunet", s["id"]),
            ("grandcaunet", s["id_compact"])]


# --- exécution --------------------------------------------------------------------------------------------------
def appliquer(dest: Path, s: dict, bilan: dict):
    textes: dict[Path, str] = {}

    def lire(rel):
        p = dest / rel
        if p not in textes:
            if not p.exists():
                raise Echec(f"fichier attendu absent de la source : {rel}")
            textes[p] = lire_brut(p)
        return textes[p]

    # 1. règles ciblées : toutes vérifiées avant toute écriture
    for rel, ancien, nouveau, n in regles(s):
        t = lire(rel)
        nl = "\r\n" if "\r\n" in t else "\n"           # les repères sont écrits avec des \n
        if nl != "\n":
            nouveau = nouveau.replace("\n", nl)
            if not isinstance(ancien, re.Pattern):
                ancien = ancien.replace("\n", nl)
        if isinstance(ancien, re.Pattern):
            trouve = len(ancien.findall(t))
            if trouve != n:
                raise Echec(f"{rel} : repère « {ancien.pattern[:60]} » trouvé {trouve} fois au lieu de {n}")
            textes[dest / rel] = ancien.sub(lambda m: nouveau, t, count=n)
        else:
            trouve = t.count(ancien)
            if trouve != n:
                raise Echec(f"{rel} : repère « {ancien[:70]} » trouvé {trouve} fois au lieu de {n}")
            textes[dest / rel] = t.replace(ancien, nouveau)
        motif = ancien.pattern if isinstance(ancien, re.Pattern) else ancien
        bilan["regles"].append({"fichier": rel, "repere": motif[:80], "change": textes[dest / rel] != t})
    # 2. remplacements globaux sur tout le code copié
    for p in sorted(dest.rglob("*")):
        rel = p.relative_to(dest).as_posix()
        if p.suffix not in EXT_CODE or not p.is_file() or rel.startswith(NE_PAS_TOUCHER):
            continue
        t = textes.get(p) or lire_brut(p)
        avant = t
        for k, prot in enumerate(PROTEGES):
            t = t.replace(prot, f"\x00{k}\x00")
        for ancien, nouveau in globaux(s):
            t = t.replace(ancien, nouveau)
        for k, prot in enumerate(PROTEGES):
            t = t.replace(f"\x00{k}\x00", prot)
        if t != avant or p in textes:
            textes[p] = t
    for p, t in textes.items():
        p.write_text(t, encoding="utf-8", newline="")
    # 3. le fichier des noms au menu
    vieux = dest / "pc" / "config" / "noms-grand-caunet.toml"
    neuf = dest / "pc" / "config" / f"noms-{s['id'].replace('_', '-')}.toml"
    t = lire_brut(vieux)
    t = t.replace('"Le Grand Caunet (essai)"', f'"{s["nom"]} (essai)"').replace('"Le Grand Caunet"', f'"{s["nom"]}"')
    vieux.unlink()
    neuf.write_text(t, encoding="utf-8", newline="")
    # 4. rallye propre (docs/19_rallye_propre.md du Grand Caunet) : configuration des tables et images du menu
    if s["id"] != "grand_caunet":
        rallye_propre(dest, s, bilan)


def rallye_propre(dest: Path, s: dict, bilan: dict):
    """Le lieu du menu (« rallye ») et la spéciale qu'il contient, propres à cette spéciale."""
    vieux = dest / "pc" / "scripts" / "rallye_grand_caunet.json"
    if not vieux.exists():
        bilan["rallye_propre"] = "absent de la source (Grand Caunet antérieur au build 22) : spéciale rangée au pays de Galles"
        return
    cfg = json.loads(vieux.read_text(encoding="utf-8"))

    def remplacer(v):
        if isinstance(v, str):
            return v.replace("GrandCaunet", s["nom_unreal"])
        if isinstance(v, list):
            return [remplacer(x) for x in v]
        if isinstance(v, dict):
            return {k: remplacer(x) for k, x in v.items()}
        return v
    cfg = remplacer(cfg)
    o = s["options"]
    km = float(s["longueur_menu_km"])
    cfg["_note"] = (f"Rallye propre de {s['nom']}, écrit par creer_speciale.py d'après speciale.json (modèle : "
                    f"rallye_grand_caunet.json). " + cfg.get("_note", ""))
    cfg["location"]["name"] = s.get("rallye_menu") or s["rallye"]
    cfg["location"]["trivia"] = s.get("presentation_rallye") or (
        f"{s['rallye']}. Sa spéciale {s['nom']} ({s.get('lieu', 'France')}) est reconstituée d'après les données "
        f"publiques de l'IGN (relevé laser LiDAR HD, BD TOPO, photographie aérienne) et les vidéos embarquées. "
        f"Asphalte, {km:.1f} km. Essai libre seulement.")
    cfg["track"]["name"] = s["nom"]
    cfg["track"]["weather_distribution"] = o.get("meteo", "Alsace")
    cfg["track"]["optimal_air_temperature"] = float(o.get("temperature_reference_c", 30.0))
    neuf = dest / "pc" / "scripts" / f"rallye_{s['id']}.json"
    neuf.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    vieux.unlink()
    # images du menu : version générique (logo fourni, plaque Sainte-Baume ou plaque écrite ; fond aérien au PK voulu)
    shutil.copy2(ICI / "modeles" / "images_rallye.py", dest / "pc" / "etape2_unreal" / "outils" / "images_rallye.py")
    bilan["rallye_propre"] = {"lieu": cfg["location"]["name"], "ligne": cfg["location"]["row"],
                              "spéciale": cfg["track"]["name"], "météo": cfg["track"]["weather_distribution"],
                              "logo": s.get("logo_rallye") or "Sainte-Baume ou plaque écrite"}


def copier(src: Path, dest: Path):
    for nom in COPIER:
        a = src / nom
        if a.is_dir():
            shutil.copytree(a, dest / nom, ignore=shutil.ignore_patterns(*IGNORER))
        else:
            shutil.copy2(a, dest / nom)
    ref_s, ref_d = src / "data" / "reference", dest / "data" / "reference"
    ref_d.mkdir(parents=True)
    for nom in REF_GENERIQUES:
        shutil.copy2(ref_s / nom, ref_d / nom)


def copier_hote_munster(dest: Path, bilan: dict):
    """Hôte Munster : fichiers du skill copiés tels quels, après les remplacements (voir FICHIERS_MUNSTER)."""
    for rel, nom in FICHIERS_MUNSTER.items():
        (dest / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(HOTE_MUNSTER / nom, dest / rel)
    bilan["hote_munster"] = {"source": str(HOTE_MUNSTER), "fichiers": list(FICHIERS_MUNSTER),
                             "outils": "hote_munster/installer_outils_munster.ps1 du skill (retouche 0011, "
                                       "bin\\acr-ref-munster, bin\\acr-additive-munster ; -RemplacerAcrAdditive)"}


def squelettes(src: Path, dest: Path, s: dict, bilan: dict):
    ref_s, ref_d = src / "data" / "reference", dest / "data" / "reference"
    jour = dt.date.today().strftime("%d/%m/%Y")
    for nom in REF_SQUELETTES:
        d = json.loads((ref_s / nom).read_text(encoding="utf-8"))
        garder = GARDER.get(nom, set())
        out = {}
        for k, v in d.items():
            if k in garder or not isinstance(v, list):
                out[k] = v
            else:
                out[k] = []
        if nom == "ouvrages_parapets.json":           # valeurs par défaut des parapets : par route de la spéciale
            vd = d["valeurs_par_defaut"]
            ro = s["routes_ouvrages"]
            out["valeurs_par_defaut"] = {k: v for k, v in vd.items() if k not in ("D3D", "D1")}
            out["valeurs_par_defaut"][ro["avant"]] = dict(vd["D3D"], statut="supposé (repris du Grand Caunet)")
            out["valeurs_par_defaut"][ro["apres"]] = dict(vd["D1"], statut="supposé (repris du Grand Caunet)")
            out["valeurs_par_defaut"]["pk_limite_D3D_D1_m"] = ro.get("pk_limite_m", 1.0e9)
        note = out.get("note", "")
        out["note"] = (f"SQUELETTE créé par creer_speciale.py le {jour} pour {s['nom']} : rubriques du Grand Caunet, "
                       f"listes vidées, à remplir par les relevés (skill, étape 5). Note d'origine : " + note)
        texte = json.dumps(out, ensure_ascii=False, indent=2) + "\n"
        if s["id"] != "grand_caunet":
            # maillages du projet (pierres_calcaires.py) rangés sous le nom de la spéciale, pas du Grand Caunet
            # (oubli trouvé sur La Sainte Baume le 19/11/2026 : poteau béton et blocs pointaient vers GrandCaunet)
            texte = texte.replace("/Game/Environments/GrandCaunet/", f"/Game/Environments/{s['nom_unreal']}/") \
                         .replace("SM_GrandCaunet", f"SM_{s['nom_unreal']}")
        (ref_d / nom).write_text(texte, encoding="utf-8")
        bilan["squelettes"].append(nom)
    # points officiels et lignes : à remplir d'après le roadbook (étapes 2 et 3)
    off = json.loads((ref_s / "es_grand_caunet_2026_officiel.json").read_text(encoding="utf-8"))
    offn = {k: None for k in off if k != "points"}
    offn.update({"rallye": s["rallye"], "epreuve": f"E.S. {s.get('es', '?')} - {s['nom']}",
                 "longueur_officielle_km": s["longueur_menu_km"], "revetement": s.get("revetement", "asphalte"),
                 "points": [], "_gabarit_d_un_point": off["points"][0]})
    (ref_d / f"es_{s['id']}_{s['annee']}_officiel.json").write_text(json.dumps(offn, ensure_ascii=False, indent=2) + "\n",
                                                                     encoding="utf-8")
    lig = json.loads((ref_s / "lignes_es.json").read_text(encoding="utf-8"))
    lig["note"] = "SQUELETTE : PK de départ et d'arrivée à relever sur la vidéo de course (skill, étape 3). " + lig.get("note", "")
    lig["_valeurs_du_grand_caunet"] = {"depart": lig["depart"], "arrivee": lig["arrivee"]}
    lig["depart"] = {k: None for k in lig["depart"]}
    lig["arrivee"] = {k: None for k in lig["arrivee"]}
    (ref_d / "lignes_es.json").write_text(json.dumps(lig, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def verifier(dest: Path, src: Path, s: dict, bilan: dict):
    erreurs = []
    for p in sorted(dest.rglob("*.py")):
        try:
            py_compile.compile(str(p), cfile=str(Path(tempfile.gettempdir()) / "creer_speciale_compile.pyc"), doraise=True)
        except py_compile.PyCompileError as e:
            erreurs.append(f"compilation : {p.relative_to(dest)} : {e.msg[:200]}")
    pwsh = shutil.which("pwsh")
    if pwsh:
        ps1 = [str(p) for p in dest.rglob("*.ps1")]
        cmd = ("$e=0; foreach($f in $args){ $t=$null; $x=$null; "
               "[void][System.Management.Automation.Language.Parser]::ParseFile($f,[ref]$t,[ref]$x); "
               "if($x){ $e++; Write-Output (\"$f : \" + $x[0].Message) } }; exit $e")
        r = subprocess.run([pwsh, "-NoProfile", "-Command", cmd, *ps1], capture_output=True, text=True)
        erreurs += [f"PowerShell : {l}" for l in r.stdout.splitlines() if l.strip()]
        bilan["powershell_verifie"] = True
    else:
        bilan["powershell_verifie"] = False
    # restes du Grand Caunet dans le code (hors commentaires évidents) : signalés, pas bloquants
    restes = []
    if s["id"] != "grand_caunet":
        motif = re.compile(r"Grand Caunet|Lion d'Or|\bD3D\b|1653|1661|6736")
        for p in sorted(dest.rglob("*")):
            rel = p.relative_to(dest).as_posix()
            if p.suffix not in {".py", ".ps1"} or rel.startswith(NE_PAS_TOUCHER) or rel in FICHIERS_MUNSTER:
                continue
            for i, l in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
                code = l.split("#", 1)[0]                 # commentaires : l'historique du Grand Caunet y reste
                if motif.search(code):
                    restes.append(f"{rel}:{i}: {l.strip()[:140]}")
    bilan["restes_a_regarder"] = restes
    # hôte Munster : fichiers du skill à l'identique, aiguillage de 4_construire.ps1 et réglage de commun.ps1 en place
    if s["hote"] == "munster":
        for rel, nom in FICHIERS_MUNSTER.items():
            if not (dest / rel).is_file() or (dest / rel).read_bytes() != (HOTE_MUNSTER / nom).read_bytes():
                erreurs.append(f"hôte Munster : {rel} absent ou différent de {HOTE_MUNSTER / nom}")
        for rel, motif in (("pc/scripts/commun.ps1", "$script:Hote = 'Munster'"),
                           ("pc/scripts/4_construire.ps1", "& (Join-Path $PSScriptRoot 'greffe_munster.ps1') -Construction $work"),
                           ("pc/scripts/4_construire.ps1", "} elseif ($Ajout) { . (Join-Path $PSScriptRoot 'ajout_copie.ps1') }")):
            if lire_brut(dest / rel).count(motif) != 1:
                erreurs.append(f"hôte Munster : « {motif[:60]} » absent de {rel}")
    # identité : avec le Grand Caunet, les scripts doivent être ceux de la source
    if s["id"] == "grand_caunet":
        diff = []
        for p in sorted((dest / "scripts").rglob("*")) + sorted((dest / "pc").rglob("*")):
            if p.is_file():
                q = src / p.relative_to(dest)
                if not q.exists() or q.read_bytes() != p.read_bytes():
                    diff.append(p.relative_to(dest).as_posix())
        diff = [d for d in diff if not d.startswith("pc/config/noms-")]
        bilan["scripts_identiques_a_la_source"] = not diff
        if diff:
            erreurs.append("identité : fichiers différents de la source : " + ", ".join(diff[:10]))
    bilan["erreurs"] = erreurs
    return erreurs


def lisez_moi(dest: Path, s: dict, src: Path):
    n = s["nom_unreal"]
    if s["hote"] == "munster":
        copie = (f"construite et contrôlée sur Hafren South, puis greffée sur sa propre copie du niveau de Munster "
                 f"(`/Game/AcrXs/Stages/{n}/`, voir ci-dessous)")
        hote = ("- **Hôte : Munster** (`\"hote\": \"munster\"` de `speciale.json`, `$script:Hote = 'Munster'` dans "
                "`pc/scripts/commun.ps1`). `pc/scripts/4_construire.ps1` construit et contrôle la route sur Hafren South "
                "comme d'habitude, puis appelle `pc/scripts/greffe_munster.ps1` (réglages `pc/scripts/hote_munster.toml`) "
                "au lieu de `ajout_copie.ps1` : copie du niveau de Munster (512 cellules, persistant habillé par "
                f"`acr-ref host-dress`) sous `/Game/AcrXs/Stages/{n}/{n}`, avec la cellule de jeu, les officiels, la "
                f"BakedData et les notes construites sur Hafren. Mêmes sorties que la copie de Hafren "
                f"(`Z:\\acrxs\\construction\\ajout_{n.lower()}\\dist\\` : `zz_acrxs_{n.lower()}_P`, `{n.lower()}.json`) ; "
                f"le décor est cuit au même chemin (`/Game/AcrXs/Stages/{n}/{n}/_Generated_/1LS8FPM8JIMX697U3QIPKC01K`). "
                "Outils : `Z:\\acrxs\\bin\\acr-ref-munster`, `Z:\\acrxs\\bin\\acr-additive-munster`, et "
                "`Z:\\acrxs\\bin\\acr-additive` doit comprendre `DataLayersFrom` (table commune) : retouche "
                "`pc/hote_munster/0011-hote-munster.patch`, installée par "
                "`skill-speciale-rallye/hote_munster/installer_outils_munster.ps1 -RemplacerAcrAdditive`, jamais par "
                "`2_recuperer_acrxs.ps1`. Perdus par rapport à la copie de Hafren (persistant de Hafren non repris) : le "
                "ciel réglé sur la Provence, les personnages et le parc d'assistance déplacés ; gardés de Munster : ciel, "
                "lumière et météo d'Alsace. Revenir à Hafren : `$script:Hote = ''`.\n")
    else:
        copie = f"construite sur sa propre copie de Hafren South (`/Game/AcrXs/Stages/{n}/`)"
        hote = "- Hôte : Hafren South (`\"hote\": \"hafren\"`, valeur par défaut ; copie faite par `pc/scripts/ajout_copie.ps1`).\n"
    (dest / "LISEZMOI.md").write_text(
        f"# {s['nom']} ({s['rallye']} {s['annee']})\n\n"
        f"Projet créé le {dt.date.today():%d/%m/%Y} par `skill-speciale-rallye/scripts/creer_speciale.py` à partir de "
        f"`{src.name}`. Les valeurs propres à la spéciale viennent de `speciale.json` ; le bilan de création est dans "
        f"`CREATION.json`.\n\n"
        "- Ne pas modifier les scripts à la main pour changer une valeur de `speciale.json` : modifier `speciale.json`, "
        "puis recréer le projet dans un nouveau dossier (les données `data/raw`, `data/reference` remplies se recopient).\n"
        "- Les fichiers de `data/reference/` marqués SQUELETTE sont à remplir par les relevés (skill, étape 5).\n"
        f"- Mode ajout (`$script:IdAjout = '{s['nom_unreal']}'` dans `pc/scripts/commun.ps1`) : la spéciale est {copie} "
        "et s'AJOUTE au lieu « Sainte Baume Rallye », à côté du Grand Caunet. Ses conteneurs : "
        f"`zz_acrxs_{s['nom_unreal'].lower()}_P` (route physique), `zz_gc_{s['nom_unreal'].lower()}_P` (décor). "
        "La table du menu reste commune (`zz_acrxs_grandcaunet_table_9_P`) : elle est refaite par "
        "`6_table_asphalte.ps1` du Grand Caunet (lancé par `installer_auto.ps1` du skill), jamais par la copie de ce "
        "projet. Voir `../acr-grand-caunet/docs/20_plusieurs_speciales.md`.\n"
        + hote +
        f"- `pc/scripts/rallye_{s['id']}.json` décrit un lieu propre à la spéciale ; il ne sert pas en mode ajout.\n"
        "- Les documents de méthode restent ceux du Grand Caunet (`../acr-grand-caunet/docs/`, `pc/LISEZMOI.md`, "
        "`pc/etape2_unreal/PROTOCOLE.md`).\n", encoding="utf-8")


def controle(dest: Path) -> int:
    """Les données d'entrée sont-elles prêtes pour tout_lancer.py ? (après les étapes 2, 3 et 5 du skill)"""
    s = json.loads((dest / "speciale.json").read_text(encoding="utf-8"))
    ref = dest / "data" / "reference"
    pb = []
    off = json.loads((ref / f"es_{s['id']}_{s['annee']}_officiel.json").read_text(encoding="utf-8"))
    ids = {p.get("id") for p in off["points"]}
    if len(off["points"]) < 2:
        pb.append("points officiels : moins de deux points (départ et arrivée au moins)")
    for x in ["DEPART"] + s["intermediaires_chrono"] + ["ARRIVEE", "STOP"]:
        if x not in ids:
            pb.append(f"points officiels : « {x} » absent (identifiant attendu par 02 et 09, comme au Grand Caunet)")
    lig = json.loads((ref / "lignes_es.json").read_text(encoding="utf-8"))
    if any(v is None for v in list(lig["depart"].values()) + list(lig["arrivee"].values())):
        pb.append("lignes_es.json : départ ou arrivée non rempli")
    if s["options"].get("parc_assistance", {}).get("actif", True):
        zd = json.loads((ref / "zone_depart.json").read_text(encoding="utf-8"))
        emp = s["options"].get("parc_assistance", {}).get("emprise", "parking")
        if not any(o.get("genre") == emp and o.get("emprise_l93") for o in zd.get("objets", [])):
            pb.append(f"zone_depart.json : aucun objet de genre « {emp} » avec emprise_l93 (parc d'assistance demandé)")
    # personnages demandés : 4_construire.ps1 -Personnages exige la rubrique characters de stage.json, faite d'après
    # cette liste (vide dans le squelette : route physique en échec sur La Sainte Baume, 19/11/2026)
    if s["options"].get("personnages", True):
        mob = json.loads((ref / "mobilier_bord_de_route.json").read_text(encoding="utf-8"))
        if not any(e.get("personnages") for e in (mob.get("commissaires_et_public_non_poses") or {}).get("liste", [])):
            pb.append("mobilier_bord_de_route.json : commissaires_et_public_non_poses.liste sans aucun « personnages » "
                      "(options.personnages demandé ; 10 personnages du jeu à placer, voir mobilier.PERSONNAGES_DU_JEU)")
    # micro-relief de la chaussée (4_construire.ps1 -Relief, acr-grand-caunet docs/24 § 24.16) : il vient avec pc/scripts
    # du Grand Caunet ; sans lui, la route physique serait lisse, moins vivante que Munster
    p4 = dest / "pc" / "scripts" / "4_construire.ps1"
    if not (dest / "pc" / "scripts" / "rugosite_chaussee.py").exists() or \
            "rugosite_chaussee.py" not in p4.read_text(encoding="utf-8-sig"):
        pb.append("micro-relief : pc/scripts/rugosite_chaussee.py absent ou non appelé par 4_construire.ps1 "
                  "(reprendre ceux du Grand Caunet)")
    # profil en travers fin (07c, acr-grand-caunet docs/24 § 24.18) : sans lui, la chaussée physique n'a que deux pans plans
    if not (dest / "scripts" / "07c_profil_travers_fin.py").exists() or \
            "07c_profil_travers_fin.py" not in (dest / "scripts" / "tout_lancer.py").read_text(encoding="utf-8") or \
            "--profil" not in p4.read_text(encoding="utf-8-sig"):
        pb.append("profil en travers fin : scripts/07c_profil_travers_fin.py absent, absent de tout_lancer.py ou non passé "
                  "par 4_construire.ps1 (reprendre ceux du Grand Caunet)")
    # hôte Munster : fichiers de la greffe dans le projet, et outils construits avec la retouche 0011 (sinon la construction
    # échouerait à la greffe, après la route physique)
    if lire_hote(s.get("hote")) == "munster":
        for rel in FICHIERS_MUNSTER:
            if not (dest / rel).is_file():
                pb.append(f"hôte Munster : {rel} absent (recréer le projet avec creer_speciale.py)")
        if "$script:Hote = 'Munster'" not in lire_brut(dest / "pc" / "scripts" / "commun.ps1"):
            pb.append("hôte Munster : $script:Hote = 'Munster' absent de pc/scripts/commun.ps1")
        if "greffe_munster.ps1" not in lire_brut(dest / "pc" / "scripts" / "4_construire.ps1"):
            pb.append("hôte Munster : pc/scripts/4_construire.ps1 n'appelle pas greffe_munster.ps1")
        m = re.search(r"\$script:TravailParDefaut = '([^']+)'", lire_brut(dest / "pc" / "scripts" / "commun.ps1"))
        bin_ = Path(m.group(1) if m else r"Z:\acrxs") / "bin"
        outil = HOTE_MUNSTER / "installer_outils_munster.ps1"
        for f in ("acr-ref-munster/acr-ref.exe", "acr-additive-munster/acr-additive.exe"):
            if not (bin_ / f).is_file():
                pb.append(f"hôte Munster : {bin_ / f} absent (lancer {outil})")
        dll = bin_ / "acr-additive" / "acr-additive.dll"
        if not dll.is_file() or b"DataLayersFrom" not in dll.read_bytes():
            pb.append(f"hôte Munster : {dll} ne comprend pas DataLayersFrom (table commune du menu ; lancer {outil} "
                      "-RemplacerAcrAdditive)")
    vides =[n for n in REF_SQUELETTES if all(not v for k, v in json.loads((ref / n).read_text(encoding="utf-8")).items()
                                               if isinstance(v, list))]
    for p in pb:
        print("À FAIRE :", p)
    if vides:
        print("encore vides (normal si rien de tel sur la spéciale) :", ", ".join(vides))
    print("DONNÉES PRÊTES" if not pb else f"DONNÉES INCOMPLÈTES ({len(pb)})")
    return 1 if pb else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("speciale", nargs="?", type=Path)
    ap.add_argument("--depuis", type=Path, default=SOURCE_DEFAUT)
    ap.add_argument("--vers", type=Path)
    ap.add_argument("--essai", action="store_true")
    ap.add_argument("--controle", type=Path)
    a = ap.parse_args()
    if a.controle:
        sys.exit(controle(a.controle))
    if not a.speciale:
        ap.error("speciale.json attendu")
    try:
        s = charger(a.speciale)
        src = a.depuis.resolve()
        tmp = None
        if a.essai:
            tmp = Path(tempfile.mkdtemp(prefix="creer_speciale_"))
            dest = tmp / f"acr-{s['id'].replace('_', '-')}"
        else:
            dest = (a.vers or src.parent / f"acr-{s['id'].replace('_', '-')}").resolve()
        if dest.exists():
            raise Echec(f"{dest} existe déjà : rien n'est écrasé (choisir --vers, ou supprimer ce dossier soi-même)")
        if dest == src or src in dest.parents:
            raise Echec("la destination ne peut pas être dans le projet source")
        bilan = {"cree_le": dt.datetime.now().isoformat(timespec="seconds"), "source": str(src), "speciale": s["id"],
                 "hote": s["hote"], "valeurs_derivees": {"nom_unreal": s["nom_unreal"], "grilles": s["grilles"]},
                 "regles": [], "squelettes": []}
        dest.mkdir(parents=True)
        try:
            copier(src, dest)
            appliquer(dest, s, bilan)
            if s["hote"] == "munster":
                copier_hote_munster(dest, bilan)
            squelettes(src, dest, s, bilan)
            (dest / "speciale.json").write_text(a.speciale.read_text(encoding="utf-8"), encoding="utf-8")
            lisez_moi(dest, s, src)
            erreurs = verifier(dest, src, s, bilan)
        except Exception:
            shutil.rmtree(dest, ignore_errors=True)
            raise
        (dest / "CREATION.json").write_text(json.dumps(bilan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"règles appliquées : {len(bilan['regles'])} ; squelettes : {len(bilan['squelettes'])} ; "
              f"PowerShell vérifié : {'oui' if bilan['powershell_verifie'] else 'non (pwsh absent)'} ; hôte : {s['hote']}")
        if "scripts_identiques_a_la_source" in bilan:
            print("scripts identiques à la source :", "oui" if bilan["scripts_identiques_a_la_source"] else "NON")
        print(f"restes à regarder : {len(bilan['restes_a_regarder'])}")
        for r in bilan["restes_a_regarder"][:25]:
            print("  ", r)
        for e in erreurs:
            print("ERREUR :", e)
        if tmp:
            shutil.rmtree(tmp, ignore_errors=True)
            print("essai : copie supprimée")
        else:
            print("projet créé :", dest)
        print("CRÉATION CONFORME" if not erreurs else "CRÉATION EN ÉCHEC")
        sys.exit(1 if erreurs else 0)
    except Echec as e:
        print("ARRÊT :", e)
        sys.exit(2)


if __name__ == "__main__":
    main()
