# Décisions — Notre-Dame d'Orgnon (ES 2 et 5 du Sainte-Baume Rallye 2026)

Chaque ligne : date, choix, raison, comment revenir dessus. Les consignes du directeur (message du 27/12/2026) priment.

| N° | Date | Choix | Raison | Revenir dessus |
|---|---|---|---|---|
| 1 | 27/12/2026 | Projet créé depuis la v26 du Grand Caunet (commit 28cb98f) avec `creer_speciale.py`, création conforme | Consigne du directeur : la v32 est abandonnée | Recréer avec `--depuis` un autre dossier |
| 2 | 27/12/2026 | Travail et envois sur la branche `claude/notre-dame-d-orgnon` seulement | Consigne du directeur, qui l'emporte sur la branche proposée par la session | — |
| 3 | 27/12/2026 | Photos 360°, vidéos, LiDAR brut et roadbook gardés dans `/home/user/donnees`, hors du dépôt | Dépôt public | Les re-télécharger : voir REPRISE.md |
| 4 | 27/12/2026 | Rasters IGN téléchargés à quatre connexions par `scripts/outils/telecharger_rasters.py` ; ortho en JPEG | L'étape 03 demande les dalles une par une et peut rester bloquée | Supprimer le fichier de `data/raw` et relancer l'étape 03 |
| 5 | 27/12/2026 | Bords de l'enrobé mesurés au mètre par deux méthodes indépendantes (intensité du LiDAR brut, photos 360° redressées), fusionnées dans `bords_mesures.csv`, que l'étape 07 prend comme bords | La détection automatique comptait les aires de gravier dans la route ; les deux mesures sont à 5 à 7 cm l'une de l'autre en médiane | Renommer `data/reference/bords_mesures.csv` : l'étape 07 reprend sa détection |
| 6 | 27/12/2026 | Enrobé visible large de 4,28 m en moyenne ; 20 cm d'enrobé ajoutés de chaque côté sous les aiguilles (largeur retenue 4,68 m en moyenne, 3,5 m au moins) | Aiguilles et terre recouvrent les bords ; la valeur du directeur (4,7 m) est retrouvée | `RECOUVERT` et `LARGEUR_MIN` dans `scripts/bords_chaussee.py` |
| 7 | 27/12/2026 | Sur les ponts d'Orgnon et d'Angèle, l'enrobé va d'un parapet à l'autre (4,3 à 4,7 m et 4,4 à 5,0 m), faces des parapets lues dans le LiDAR | Les aiguilles s'y posent sur l'enrobé | `PARAPETS` dans `scripts/bords_chaussee.py` |
| 8 | 27/12/2026 | Altitudes de la chaussée prises dans le LiDAR brut (étape 07c, nouvelle), et non dans le MNT à 50 cm | Écart médian au relevé ramené de 1,9 à 0,8 cm ; tablier du pont d'Orgnon 25 cm plus bas que la droite entre culées | Ne pas lancer l'étape 71 |
| 9 | 27/12/2026 | Caméra des photos 360° à 1,965 m du sol (et non 2,5 m), penchée de 1,13° vers l'avant du véhicule | Mesuré sur 3 736 couples de vues : écart entre vues de 3,5 cm avec ces valeurs, 32 cm sans | `data/reference/orientation_photos360.csv` |
| 10 | 27/12/2026 | Une vidéo de plus, `RPraW-7U8OI` (ES 2 de 2026, de nuit), gardée comme appoint ; `WjPGtKK9EH4` (2011) écartée | Trouvée en cherchant de nouvelles vidéos | — |
