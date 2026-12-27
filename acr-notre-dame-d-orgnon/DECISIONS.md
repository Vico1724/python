# Décisions — Notre-Dame d'Orgnon (ES 2 et 5 du Sainte-Baume Rallye 2026)

Chaque ligne : date, choix, raison, comment revenir dessus. Les consignes du directeur (message du 27/12/2026) priment.

| N° | Date | Choix | Raison | Revenir dessus |
|---|---|---|---|---|
| 1 | 27/12/2026 | Projet créé depuis la v26 du Grand Caunet (commit 28cb98f) avec `creer_speciale.py`, création conforme | Consigne du directeur : la v32 est abandonnée | Recréer avec `--depuis` un autre dossier |
| 2 | 27/12/2026 | Travail et envois sur la branche `claude/notre-dame-d-orgnon` seulement | Consigne du directeur, qui l'emporte sur la branche proposée par la session | — |
| 3 | 27/12/2026 | Photos 360°, vidéos, LiDAR brut et roadbook gardés dans `/home/user/donnees`, hors du dépôt | Dépôt public | Les re-télécharger : voir REPRISE.md |
| 4 | 27/12/2026 | Rasters IGN téléchargés à quatre connexions par `scripts/outils/telecharger_rasters.py` ; ortho en JPEG | L'étape 03 demande les dalles une par une et peut rester bloquée | Supprimer le fichier de `data/raw` et relancer l'étape 03 |
