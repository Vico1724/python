"""Parois rocheuses du bord de route reprises du relevé Street View du 11/12/2026 (data/reference/releve_bords_sv.json).

Demande du directeur (11/12/2026) : « beaucoup de parois ne ressemblent pas à de la vraie roche [...] Les vraies parois sont
des falaises et des talus rocheux continus (voir Street View) ». Le relevé, tous les 50 m et des deux côtés, montre :
  - 1 000 m de roche réelle rendue en rocaille (talus « eboulis » : sol peint et pierres semées) ;
  - 350 m de roche réelle sans rien dans le jeu ;
  - des parois du jeu découpées en courts « lite » séparés par de la rocaille, là où la réalité est une seule face.

Ce script remplace ces morceaux par des FACES CONTINUES (FACES ci-dessous), chacune avec un profil de hauteur le long du
PK (clé « profil_hauteur_m », lue par 16_paquet_unreal.py) et, pour la craie blanche des PK 2 280-2 470, 2 710-3 025
et 3 036-3 186 droite, la teinte « craie » (MI_GC_Roche_craie). Emprises lues sur les planches figures/bords_sv/ et
le LiDAR 50 cm (relief du bord : scripts/outils/talus_raides.py, profils en travers) ; les aires, débouchés de piste et
ponts (aires_et_pistes.json, ouvrages_parapets.json) les coupent. Les « eboulis » couverts par une face sont retirés
(plus de rocaille devant la roche), ceux qui la débordent sont rognés ; les « lite » couverts sont fondus dans la face.

Réécrit data/reference/parois_rocheuses.json (indentation 1) à partir de la sauvegarde
data/reference/parois_rocheuses.avant_street_view_20261211.json, créée au premier passage : on peut le relancer.

Usage : python scripts/outils/parois_street_view.py [--essai]
"""
import argparse
import json
import shutil
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
F = RACINE / "data" / "reference" / "parois_rocheuses.json"
SAUVE = RACINE / "data" / "reference" / "parois_rocheuses.avant_street_view_20261211.json"
SOURCE = "street_view_2026_12_11"

# (pk_debut, pk_fin, côté, genre, teinte, décalage du pied (m), profil [(pk, hauteur visible m)], relevé Street View)
FACES = [
    (278, 416, "gauche", "lite", "gris", 0.5, [(280, 0.9), (300, 1.2), (330, 1.6), (350, 2.2), (368, 2.0), (385, 1.4), (400, 1.2), (414, 0.9)],
     "PK 300 : banc de calcaire gris clair en lits de 0,8 à 1,5 m au ras ; PK 350 : paroi continue de 2 à 2,5 m ; PK 400 : bancs de 1 à 1,5 m"),
    (478, 533, "gauche", "lite", "gris", 1.5, [(480, 1.0), (495, 1.5), (515, 1.6), (530, 1.0)],
     "PK 500 : affleurement de calcaire gris clair en bancs de 1,2 à 1,8 m, en retrait, herbe sèche devant"),
    (588, 772, "gauche", "lite", "gris", 0.5, [(590, 0.6), (605, 1.1), (620, 1.6), (650, 1.8), (672, 1.7), (690, 0.9), (705, 1.0), (725, 2.1),
                                             (745, 2.2), (760, 1.5), (770, 1.0)],
     "PK 650 : paroi de calcaire en bancs horizontaux de 1,5 à 2 m ; PK 700 : bancs affleurants de 0,5 à 1,5 m sous la garrigue ; "
     "PK 750 : talus rocheux très fracturé de 1,5 à 2,5 m, garrigue dans les fissures"),
    (812, 926, "gauche", "lite", "gris", 0.4, [(814, 0.7), (830, 0.9), (850, 1.1), (875, 1.2), (895, 0.9), (915, 0.8), (924, 0.6)],
     "PK 800 à 900 : bancs calcaires gris bas, 0,5 à 1,2 m, au ras, garrigue et pins dessus"),
    (966, 1197, "gauche", "lite", "gris", 0.3, [(968, 0.9), (985, 1.3), (1010, 1.4), (1030, 1.4), (1050, 1.3), (1075, 1.2), (1095, 1.6),
                                              (1115, 1.6), (1135, 1.0), (1155, 1.0), (1175, 1.4), (1195, 1.0)],
     "PK 1 000 à 1 200 : talus rocheux continu de calcaire gris clair fracturé, 1 à 2 m, au ras, garrigue dense et pins dessus"),
    (1575, 1646, "gauche", "blocs", "gris", 0.3, [(1577, 0.6), (1590, 0.8), (1605, 1.2), (1625, 1.3), (1644, 1.0)],
     "PK 1 600 : talus rocheux continu de blocs calcaires gris disjoints dans une terre rouge, 1 à 1,5 m"),
    (1663, 1772, "gauche", "lite", "gris", 0.5, [(1665, 1.0), (1685, 1.2), (1700, 1.1), (1725, 0.9), (1750, 0.8), (1770, 0.6)],
     "PK 1 700 : dalle et bancs de calcaire blanc-gris, 0,5 à 1,5 m ; PK 1 750 : calcaire blanc fracturé en dalles de 0,5 à 1 m"),
    (1810, 1869, "gauche", "lite", "gris", 0.3, [(1812, 0.8), (1830, 1.2), (1850, 1.3), (1866, 1.0)],
     "PK 1 850 : bancs de calcaire gris en lits fins sous une terre rouge, 1 à 1,5 m continus"),
    (1885, 1916, "gauche", "lite", "gris", 0.3, [(1887, 0.8), (1900, 1.1), (1914, 1.0)],
     "PK 1 900 : banc continu de calcaire gris en lits fins, 0,8 à 1,2 m"),
    (1934, 1982, "gauche", "lite", "gris", 0.5, [(1936, 0.8), (1950, 1.2), (1965, 1.0), (1980, 1.2)],
     "PK 1 950 : talus de calcaire blanc très clair, broyé et fissuré, 1 à 1,5 m"),
    (1996, 2193, "gauche", "lite", "gris", 0.3, [(1998, 1.0), (2015, 1.2), (2035, 1.6), (2060, 1.5), (2090, 1.4), (2110, 2.0), (2125, 3.0),
                                               (2140, 3.8), (2152, 4.0), (2165, 3.2), (2180, 2.2), (2191, 1.4)],
     "PK 2 050 et 2 100 : banc continu de calcaire gris clair de 1 à 2 m sous terre rouge et garrigue dense ; "
     "PK 2 150 : haute paroi de calcaire gris très clair à grandes fissures verticales, 4 m"),
    (2278, 2472, "gauche", "lite", "craie", 0.3, [(2280, 1.4), (2300, 1.5), (2320, 2.0), (2340, 2.8), (2360, 3.0), (2385, 2.8),
                                                (2405, 2.6), (2430, 2.6), (2450, 2.6), (2468, 1.6)],
     "PK 2 300 : calcaire marneux beige-gris délité, 1 à 2 m ; PK 2 350 : grand talus rocheux gris-blanc, 2,5 à 4 m ; "
     "PK 2 400 et 2 450 : calcaire crayeux beige clair, 2 à 3 m"),
    (2658, 2758, "gauche", "lite", "craie", 0.3, [(2660, 0.8), (2680, 1.0), (2700, 1.3), (2720, 1.2), (2735, 2.4), (2748, 3.0), (2756, 2.0)],
     "PK 2 650 et 2 700 : talus de calcaire blanc délité de 1 à 1,5 m ; PK 2 750 : haute tranchée de calcaire blanc crayeux, 2,5 à 4 m"),
    (2779, 3027, "gauche", "lite", "craie", 0.3, [(2781, 2.2), (2795, 3.0), (2810, 2.6), (2830, 1.8), (2850, 1.5), (2875, 1.4), (2900, 1.2),
                                                (2925, 1.4), (2948, 2.2), (2965, 1.8), (2985, 1.1), (3020, 0.9)],
     "PK 2 800 : talus raide de calcaire blanc-gris délité, 2 à 3 m ; PK 2 850 : calcaire blanc sous un fourré de chênes ; "
     "PK 2 950 : talus rocheux continu de calcaire beige-blanc délité, 1,5 à 2,5 m ; PK 3 000 : 0,8 à 1,2 m sous les pins"),
    (3036, 3186, "droite", "lite", "craie", 0.8, [(3038, 1.0), (3055, 1.5), (3075, 1.4), (3100, 2.0), (3125, 2.8), (3140, 2.4), (3160, 1.5),
                                                 (3184, 1.0)],
     "PK 3 050 à 3 150 (à droite) : talus de calcaire marneux blanc-gris délité, 1 à 2,5 m, herbe verte au pied, garrigue dessus"),
    (3477, 3524, "gauche", "blocs", "gris", 0.5, [(3479, 1.4), (3490, 2.0), (3505, 1.6), (3522, 1.0)],
     "PK 3 500 : talus raide de terre rousse et de blocs calcaires gris, 1,5 à 2 m"),
    (3822, 4064, "gauche", "lite", "gris", 0.2, [(3824, 0.8), (3845, 1.0), (3870, 1.5), (3895, 1.0), (3920, 1.1), (3955, 1.5), (3985, 1.4),
                                               (4005, 1.1), (4030, 1.0), (4050, 1.0), (4062, 0.8)],
     "PK 3 850 à 4 050 : banc continu de calcaire gris clair fracturé, 0,8 à 1,5 m, nappe de garrigue verte dessus"),
    (4112, 4180, "gauche", "lite", "gris", 0.3, [(4114, 0.7), (4130, 1.0), (4155, 1.1), (4178, 0.8)],
     "PK 4 150 : bancs calcaires gris fracturés dans une terre rouge-brique, 0,8 à 1,2 m, garrigue verte dessus"),
    (4272, 4334, "gauche", "lite", "gris", 0.3, [(4274, 0.7), (4290, 1.0), (4310, 1.1), (4332, 0.8)],
     "PK 4 300 : talus continu de calcaire gris en plaquettes et dalles empilées, 0,8 à 1,2 m, nappe de garrigue"),
    (5572, 5672, "gauche", "lite", "gris", 0.2, [(5588, 2.0), (5600, 3.4), (5615, 3.5), (5630, 2.8), (5645, 1.3), (5660, 1.0), (5670, 0.7)],
     "PK 5 600 : paroi de calcaire gris très clair à fissures, 3 à 4 m, garrigue et pins au sommet ; PK 5 650 : bancs blancs de 0,5 à 1,5 m"),
]

# hauteurs corrigées sans changer d'emprise (planches relues)
CORRECTIONS = {
    (4425.3, "gauche"): ([0.4, 0.7], "PK 4 400 et 4 450 (planches) : talus bas de plaquettes calcaires de 0,3 à 0,5 m sous herbe et garrigue, "
                                     "et non une paroi de 2 à 2,5 m ; gardé bas (« roche_a_retirer » de confiance 0,7 : la roche existe, basse)"),
}
# rocaille retirée entière : celle du pont des PK 2 761-2 778 (parapet gauche, ouvrages_parapets.json), restée en bout
RETIRER = {(2750.0, "gauche")}
# « roche_a_retirer » de l'écart non suivis : PK 575-625 (vue gauche éblouie, la vue avant montre le banc des PK 605-640 :
# fondu dans la face 603-772) et PK 1 625-1 675 (pont des PK 1 648-1 662 ; la paroi 1 605-1 634 est vue au PK 1 600).


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--essai", action="store_true", help="affiche le bilan sans écrire")
    a = ap.parse_args()
    if not SAUVE.exists():
        shutil.copyfile(F, SAUVE)
    d = json.loads(SAUVE.read_text(encoding="utf-8"))
    parois = d["parois"]
    nouvelles, retirees, rognees, fondues = [], [], [], []
    for e in parois:
        e = dict(e)
        c = (round(float(e["pk_debut_m"]), 1), e["cote"])
        if c in CORRECTIONS:
            e["avant_street_view"] = {"hauteur_m": e["hauteur_m"]}
            e["hauteur_m"], e["note_street_view"] = CORRECTIONS[c]
            e["source_correction"] = SOURCE
        a0, a1 = float(e["pk_debut_m"]), float(e["pk_fin_m"])
        if c in RETIRER:
            retirees.append(f"{a0:.0f}-{a1:.0f} {e['cote']} {e['genre']}")
            continue
        morceaux = [(a0, a1)]
        for f in FACES:
            if f[2] != e["cote"]:
                continue
            b0, b1 = f[0] - 2.0, f[1] + 2.0
            suite = []
            for m0, m1 in morceaux:
                if m1 <= b0 or m0 >= b1:
                    suite.append((m0, m1))
                    continue
                if m0 < b0:
                    suite.append((m0, b0))
                if m1 > b1:
                    suite.append((b1, m1))
            morceaux = suite
        morceaux = [(m0, m1) for m0, m1 in morceaux if m1 - m0 >= (8.0 if e["genre"] == "eboulis" else 12.0)]
        if morceaux == [(a0, a1)]:
            nouvelles.append(e)
            continue
        if not morceaux:
            (retirees if e["genre"] == "eboulis" else fondues).append(f"{a0:.0f}-{a1:.0f} {e['cote']} {e['genre']}")
            continue
        for m0, m1 in morceaux:
            r = dict(e, pk_debut_m=round(m0, 1), pk_fin_m=round(m1, 1), rogne_street_view=[a0, a1])
            r.pop("pk_corrige_m", None)
            nouvelles.append(r)
        rognees.append(f"{a0:.0f}-{a1:.0f} {e['cote']} {e['genre']} -> " + ", ".join(f"{m0:.0f}-{m1:.0f}" for m0, m1 in morceaux))
    for p0, p1, cote, genre, teinte, dec, profil, releve in FACES:
        hs = [h for _, h in profil]
        nouvelles.append({"pk_debut_m": float(p0), "pk_fin_m": float(p1), "cote": cote, "decalage_m": dec,
                          "hauteur_m": [round(min(hs), 1), round(max(hs), 1)], "genre": genre, "raide": True,
                          "couleur": "calcaire blanc crayeux à beige, délité" if teinte == "craie" else "calcaire gris clair fracturé en bancs",
                          "teinte": teinte, "continue": True, "profil_hauteur_m": [[float(p), float(h)] for p, h in profil],
                          "pk_reconnaissance_m": [p0, p1], "confiance": "bonne", "source": SOURCE,
                          "releve_street_view": releve})
    nouvelles.sort(key=lambda e: (e["cote"], float(e["pk_debut_m"])))
    d["parois"] = nouvelles
    d["genres"] = dict(d["genres"], blocs="roche en place en gros blocs disjoints : maillage de roche (16_paquet_unreal.py)")
    d["street_view_20261211"] = {
        "note": "Faces continues reprises du relevé Street View du 11/12/2026 (releve_bords_sv.json, écarts « roche_a_ajouter », "
                "« roche_a_ajouter_sur_rocaille », « roche_a_rehausser ») : scripts/outils/parois_street_view.py. Liste d'avant : "
                "parois_rocheuses.avant_street_view_20261211.json. Clés nouvelles : profil_hauteur_m ([PK, hauteur visible]), "
                "teinte (gris : MI_GC_Roche ; craie : MI_GC_Roche_craie), continue (face d'un seul tenant, sans lacune).",
        "faces": len(FACES), "longueur_faces_m": round(sum(f[1] - f[0] for f in FACES), 0),
        "eboulis_retires": retirees, "parois_fondues": fondues, "rognees": rognees}
    meshees = [e for e in nouvelles if e["genre"] != "eboulis"]
    print(f"{len(parois)} parois avant -> {len(nouvelles)} après ; maillées : "
          f"{sum(1 for e in parois if e['genre'] != 'eboulis')} ({sum(e['pk_fin_m'] - e['pk_debut_m'] for e in parois if e['genre'] != 'eboulis'):.0f} m) -> "
          f"{len(meshees)} ({sum(e['pk_fin_m'] - e['pk_debut_m'] for e in meshees):.0f} m) ; éboulis "
          f"{sum(e['pk_fin_m'] - e['pk_debut_m'] for e in parois if e['genre'] == 'eboulis'):.0f} m -> "
          f"{sum(e['pk_fin_m'] - e['pk_debut_m'] for e in nouvelles if e['genre'] == 'eboulis'):.0f} m")
    print("éboulis retirés :", ", ".join(retirees))
    print("parois fondues :", ", ".join(fondues))
    print("rognées :", "; ".join(rognees))
    if not a.essai:
        F.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print("écrit :", F)


if __name__ == "__main__":
    main()
