# Reprise — La Sainte Baume (spéciale unique, 16,802 km)

Statut : TERMINÉ

Projet : `C:\Users\Clement\Desktop\Projet_grand_caunet\projets\python\acr-sainte-baume` (id `sainte_baume`, Unreal `SainteBaume`).
Spec : `Z:\Projet_sainte_baume\specs\speciale_sainte_baume.json`. Roadbook relu : `Z:\Projet_sainte_baume\es8_roadbook.json`.

Étape en cours : optimisation en jeu, axes 1 et 2 faits (DECISIONS 74). Décor installé : `sainte_baume_v9` (27/11/2026, 2 h 45), sans champs de distance (paquet de 6,94 Go au lieu de 8,31) et avec la chaussée sans ombre, sur la route physique `v8_relief`. Il reste à mesurer la fluidité en jeu. Axes suivants proposés au directeur : 3 (niveaux de détail du relief lointain), 4 (ombres des arbres lointains), 5 (regroupement des petits objets), 6 (tapis lointain plus clairsemé, couverture égale) et 7 (taille des blocs de plantes).
Route physique installée : `sainte_baume_v8_relief` (26/11/2026, 19 h 54). C'est la v8 avec un micro-relief de 3,3 mm sur l'enrobé, calé sur la texture de Munster (DECISIONS 72). `4_construire.ps1` l'applique maintenant par défaut (`-Relief 0` pour une route lisse). À juger au volant.
Commande suivante : quand les retours arrivent, ouvrir le cycle 9. Pour un décor seul : `pc/etape2_unreal/scripts_pc/chaine_decor.ps1` (avec `-SansPaquet` si l'étape 16 n'a pas changé), puis remplacer `zz_gc_saintebaume_P.*` dans `~mods`, jeu fermé (DECISIONS 69). Les cycles 4 à 8 ne sont ni commités ni poussés. Depuis le 26/11, la pose du décor est incrémentale par défaut (DECISIONS 73) : seuls les maillages et textures dont la source a changé sont réimportés ; `-Complet` pour tout refaire. Mesuré le 26/11 : 13 min pour la chaîne du décor sans paquet (3 h 39 auparavant), avec un paquet identique à la v8 hors niveau et images du menu.

Versions installées jusqu'ici : v1 (19/11), v2 (20/11, 5 h 17), v3 (20/11, 21 h 19, construction v6, installée et rangée dans `Z:\acrxs\unreal\dist\`) ; v4 (23/11, 2 h 48, construction v7, installée et rangée) ; v5 (23/11, 23 h 37, construction v8, installée et rangée) ; v6 (24/11, 4 h 42, construction v9) ; v6_gomme_gc (25/11) ; v7 (25/11, 4 h 10, décor v10) ; v8 (26/11, 0 h 45, décor v11) ; v8_relief (26/11, 19 h 54, route physique avec micro-relief, installée).
