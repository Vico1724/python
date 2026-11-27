# La Sainte Baume (Sainte-Baume Rallye 2026)

Projet créé le 18/11/2026 par `skill-speciale-rallye/scripts/creer_speciale.py` à partir de `acr-grand-caunet`. Les valeurs propres à la spéciale viennent de `speciale.json` ; le bilan de création est dans `CREATION.json`.

- Ne pas modifier les scripts à la main pour changer une valeur de `speciale.json` : modifier `speciale.json`, puis recréer le projet dans un nouveau dossier (les données `data/raw`, `data/reference` remplies se recopient).
- Les fichiers de `data/reference/` marqués SQUELETTE sont à remplir par les relevés (skill, étape 5).
- Mode ajout (`$script:IdAjout = 'SainteBaume'` dans `pc/scripts/commun.ps1`) : la spéciale est construite sur sa propre copie de Hafren South (`/Game/AcrXs/Stages/SainteBaume/`) et s'AJOUTE au lieu « Sainte Baume Rallye », à côté du Grand Caunet. Ses conteneurs : `zz_acrxs_saintebaume_P` (route physique), `zz_gc_saintebaume_P` (décor). La table du menu reste commune (`zz_acrxs_grandcaunet_table_9_P`) : elle est refaite par `6_table_asphalte.ps1` du Grand Caunet (lancé par `installer_auto.ps1` du skill), jamais par la copie de ce projet. Voir `../acr-grand-caunet/docs/20_plusieurs_speciales.md`.
- `pc/scripts/rallye_sainte_baume.json` décrit un lieu propre à la spéciale ; il ne sert pas en mode ajout.
- Les documents de méthode restent ceux du Grand Caunet (`../acr-grand-caunet/docs/`, `pc/LISEZMOI.md`, `pc/etape2_unreal/PROTOCOLE.md`).
