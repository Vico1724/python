"""Refait bascule/patches/ : un petit patch commenté par script existant modifié pour Notre-Dame d'Orgnon.

    python bascule/refaire_patches.py            # écrit les patches (différence avec le projet tout neuf, commit e97a815)
    python bascule/refaire_patches.py controle   # vérifie que chaque script modifié a son explication et que chaque patch se repose à l'envers

Sur le PC, dans le projet recréé avec le skill du PC (voir BASCULE_PC.md) :
    git apply --check --3way bascule/patches/08-modele_3d.patch     puis sans --check
Un patch refusé veut dire que le script du skill a changé : lire le commentaire en tête, refaire la même idée à la main.
"""
import subprocess
import sys
from pathlib import Path

ICI = Path(__file__).resolve().parent
RACINE, SORTIE, DEPART = ICI.parent, ICI / "patches", "e97a815"
P = {
    "scripts/07_chaussee_precise.py": ("07-chaussee_precise", """La largeur calculée sur le relief comptait les aires de gravier et le pied des talus (jusqu'à 2 m de trop aux PK 950-975, 2520-2605,
3310-3370, 5020-5140, 5765-5850, 5895-5925). Quand data/reference/bords_mesures.csv existe, les vrais bords lus sur les photos 360° et
dans le nuage laser remplacent ceux du calcul (scripts/bords_chaussee.py).""",
        "après 07 : largeur moyenne 4,7 m, 5 % à 4,0 m, 95 % à 5,8 m ; aucun saut de largeur de plus de 0,5 m en 2 m ; puis 07b « tous passés »."),
    "scripts/08_modele_3d.py": ("08-modele_3d", """Cinq ajouts : le vrai dessus des ponts (scripts/ponts.py), des points de terrain au pied des parois relevées au laser, et un terrain
toujours forcé de passer DERRIÈRE la roche visible (paquet_roche.sommets_du_terrain et passer_derriere) : sans cela, des pointes de terre
sortaient devant les parois. Triangulation calculée autour d'un point proche : en Lambert-93 brut, elle perdait 120 000 sommets sur 448 000
(la v26 a sans doute le même défaut, sans effet visible connu). Les deux bouts de la route sont fermés par des points tous les 50 cm.""",
        "08 finit sans erreur en 50 s environ ; la ligne « terrain derrière la roche » donne une douzaine de points encore cachés sur 590 000 ; bords partagés à 100 %."),
    "scripts/09_export_stage_ir.py": ("09-export_stage_ir", """Point stop avancé de 25 m (STOP_RECUL_M) pour que son contrôle passe ; sens des notes contrôlé avec des marges plus courtes dans les
virages serrés ; sol physique prolongé sous les murs des ponts ; troncs réels du laser comme obstacles près de la route.""",
        "09 : « erreurs : [] », 799 portes dont 0 sans sol, 72 virages sur 72 dans le bon sens, longueur 5 868 m en 3D (5 879 officiels)."),
    "scripts/10_semis_arbres.py": ("10-semis_arbres", """choisir_extraits cherchait deux extraits de route avec tous les genres d'arbres et s'arrêtait s'il n'en trouvait pas : il prend maintenant
les meilleurs extraits disponibles, sans arrêt.""", "10 se termine et écrit arbres.csv."),
    "scripts/11_route_ouvrages.py": ("11-route_ouvrages", """Ponts modélisés à part (scripts/ponts.py) au lieu des parapets génériques ; aucune ligne peinte (la vraie route n'en a pas) ;
réparations, inscriptions et grilles relevées sur les photos, posées sur la chaussée (scripts/usure_reelle.py).""",
        "le bilan donne 3 ponts modélisés, 37 réparations, 16 inscriptions ou peintures, 0 mètre de ligne."),
    "scripts/12_carrefours_annexes.py": ("12-carrefours_annexes", """Ajoute les murs et bâtiments vus de la route (portail et oratoires d'Orgnon, mur de pierres sèches, glissière en rondins, maisons) :
scripts/constructions.py.""", "le bilan compte les blocs de choc des constructions ; aucune construction à moins de 0,3 m de la chaussée."),
    "scripts/15b_sols_du_jeu.py": ("15b-sols_du_jeu", """Le sol suit ce qui est lu sur les photos au bord de la route (scripts/bords_lus.py, puis tous les 25 cm scripts/sol_des_photos.py) et la vraie roche nue
(scripts/outils/roche_nue.py et les parois du laser), au lieu de couvrir de roche toute pente raide.""",
        "part de roche faible hors des parois ; ouvrir modele/sols_jeu/apercu_matieres.jpg."),
    "scripts/15_vues_decor.py": ("15-vues_decor", """Les vues de contrôle étaient écrites en dur pour le Grand Caunet (Lion d'Or, D1, arrivée au PK 6680) : elles sont prises maintenant aux
points de contrôle de speciale.json (controles.pk_apercus), convertis dans l'échelle de la chaîne. Sans ces points, rien ne change.""",
        "figures/phase5/ contient vue_pk_0000.png, vue_pk_0130.png, etc."),
    "scripts/16_paquet_unreal.py": ("16-paquet_unreal", """Rassemble les nouveautés : vraies plantes (10b), parois du projet (paquet_roche.py), objets du projet (objets_du_projet.py), constructions,
litière au bord de l'enrobé, fissures, carte de couleur du sol corrigée par les photos, herbe posée là où les photos la montrent (talus rocheux compris, petites touffes au ras de l'enrobé), petites plantes des parois, sous-bois sombre sur les versants (scripts/sous_vegetation.py, repris de La Sainte Baume), colonnes de tangage et de
roulis, sols sans marquage. Les réglages du sol vus en jeu au Grand Caunet ne sont pas touchés.""",
        "16 : code 0, « erreurs : [] » ; environ 615 maillages, 416 textures, 560 000 instances ; puis l'essai de montage dit ESSAI RÉUSSI."),
    "scripts/26_cameras_replay.py": ("26-cameras_replay", """Écrit pour le Grand Caunet, il lisait un rapport de construction absent ici : il part maintenant des places des caméras de l'hôte
(data/reference/cameras_hote.json), tient compte des vrais troncs, buissons, objets et rubalises, et place la caméra de départ à 4,5 m de
haut et 6 m du bord, avec le zoom avant la ligne.""", "37 caméras ; la voiture au départ est vue en entier (12 coins sur 12)."),
    "scripts/mobilier.py": ("mobilier", """Un objet peut être d'un côté ou de l'autre pour chacun de ses poteaux ; échelle, collision et assiette sur la pente ; dix personnages contrôlés
(jamais là où une voiture qui tire tout droit arriverait) ; blocs gris et moussus du sous-bois choisis par data/reference/blocs_teinte.json (teinter).""", "python scripts/mobilier.py finit sans erreur et liste 10 personnages."),
    "scripts/pierres_calcaires.py": ("pierres_calcaires", """Les blocs isolés avaient trois formes taillées, qui ressemblaient à des cristaux : ils en ont huit, aux arêtes usées
(scripts/blocs_naturels.py), types rocher_a à rocher_h. Les mêmes en pierre grise et moussue pour le sous-bois : types gris_a à gris_h,
matière MI_GC_RocheGrise (image roche_bloc_gris_couleur.jpg, faite par scripts/textures_roche.py).""",
        "python scripts/pierres_calcaires.py liste seize blocs (5 120 faces chacun) ; mobilier_bord_de_route.json contient les types rocher_a à rocher_h et gris_a à gris_h."),
    "scripts/regles_arbres.py": ("regles_arbres", "Les aires de gravier relevées ont un vrai contour (polygone_l93) au lieu d'un rectangle le long de la route.",
        "aucun arbre posé dans une aire (10b : « plantes_otees_des_aires »)."),
    "scripts/tout_lancer.py": ("tout_lancer", "Deux étapes de plus : 07c (71, altitudes au laser) et 10b (100, vraie végétation).", "python scripts/tout_lancer.py --liste les montre."),
    "scripts/photos360.py": None,                   # venu de Ceyreste, absent des projets créés par le skill : copié entier par reporter.py
    "pc/etape2_unreal/scripts_editeur/construire_niveau.py": ("construire_niveau", "Les véhicules du jeu posés sur un bas-côté en pente suivent la pente (tangage et roulis lus dans la table).",
        "dans le niveau, les quatre roues des véhicules touchent le sol."),
    "pc/etape2_unreal/outils/liste_factices.py": ("liste_factices", """Trois décalques de fissures du jeu ajoutés à la liste (sans eux, le montage ignorait les 107 fissures) ; matières héritées d'un mur du jeu
rangées avec leur parent.""", "173 factices ; aucune alerte « factice absent » au montage."),
    "pc/etape2_unreal/outils/essai_construire.py": ("essai_construire", """L'essai de montage hors d'Unreal était en retard sur les scripts : nos propres modèles d'instances, les matières sans image à nous et les
buissons bas y passaient pour des défauts.""", "python pc/etape2_unreal/outils/essai_construire.py paquet_unreal/manifeste.json : ESSAI RÉUSSI."),
}


def modifies():
    r = subprocess.run(["git", "diff", "--name-only", "--relative", "--diff-filter=M", DEPART, "--", "scripts", "pc/etape2_unreal/outils", "pc/etape2_unreal/scripts_editeur", "pc/scripts"], cwd=RACINE, capture_output=True, text=True, check=True)
    return [f for f in r.stdout.split("\n") if f.endswith((".py", ".ps1"))]


def main():
    L = modifies(); manque = [f for f in L if f not in P]
    if manque:
        sys.exit(f"sans explication : {manque}")
    if "controle" not in sys.argv[1:]:
        SORTIE.mkdir(exist_ok=True)
        for v in SORTIE.glob("*.patch"):
            v.unlink()
    for f in (f for f in L if P[f]):
        nom, pourquoi, verifier = P[f]; d = subprocess.run(["git", "diff", "--relative", DEPART, "--", f], cwd=RACINE, capture_output=True, check=True).stdout.decode("utf-8")
        tete = f"Fichier : {f}\nPourquoi : {pourquoi}\nVérifier : {verifier}\n\n"; q = SORTIE / f"{nom}.patch"
        if "controle" not in sys.argv[1:]:
            q.write_bytes((tete + d).encode("utf-8"))
        r = subprocess.run(["git", "apply", "--check", "-R", "--directory", RACINE.name, str(q)], cwd=RACINE.parent, capture_output=True, text=True)
        print(f"{nom:22s} {len(d.splitlines()):4d} lignes  {'se repose' if r.returncode == 0 else 'NE SE REPOSE PAS : ' + r.stderr[:160]}")


if __name__ == "__main__":
    main()
