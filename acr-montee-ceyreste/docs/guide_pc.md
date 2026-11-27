# Guide PC - Montée historique de Ceyreste dans Assetto Corsa Rally

*Mis à jour le 27/11/2026 : mode ajout, table du menu, micro-relief, construction incrémentale, installation et paquet du testeur, repris du Grand Caunet (build 25) et de La Sainte Baume (cycles 4 à 8). Origine de chaque reprise : `docs/02_reutilisation.md` § 7.*

**Rien de ce kit n'a été exécuté sous Windows ni dans le jeu pour la montée.** Les mécanismes repris ont, eux, tourné sur le PC du directeur pour le Grand Caunet et La Sainte Baume. Marques : **[vu GC/SB]** = vu en jeu sur le Grand Caunet ou La Sainte Baume ; **[jamais vu]** = jamais vu en jeu ; **[neuf]** = écrit pour la montée, jamais exécuté.

Conventions : `<JEU>` = dossier du jeu ; `<ATELIER>` = dossier de travail de la montée, **sur le même disque que le jeu** (liens physiques), par défaut `<disque du jeu>\acrxs_ceyreste` ; `<PROJET>` = ce dossier `acr-montee-ceyreste`. Toutes les commandes se lancent depuis `<PROJET>`, dans PowerShell 7 (`pwsh`), **jeu fermé, Steam hors ligne**, plus de 30 Go libres sur C: (cache d'Unreal).

```powershell
$env:ACR_JEU = '<JEU>'                    # sinon : emplacement Steam par défaut
$env:ACR_ATELIER = '<ATELIER>'            # facultatif
$env:ACR_GRAND_CAUNET = '<dossier acr-grand-caunet>'   # seulement sur un PC qui a le Grand Caunet (table commune)
```

## 0. Ce qui a changé, et ce qu'il faut savoir avant

- **Mode ajout** (`pc.id_ajout` = `Ceyreste` dans `epreuve.json`) **[vu GC/SB]** : la route est construite et contrôlée sur Hafren South comme avant, puis copiée avec tout le niveau sous `/Game/AcrXs/Stages/Ceyreste/Ceyreste` (`pc\scripts\ajout_copie.ps1`, contrôle `acr-additive verify` : ALL PASS exigé). Le décor est cuit dans la cellule `1LS8…` de cette copie. Le niveau gallois du jeu n'est plus réécrit : Hafren South aller et inverse, le Grand Caunet, La Sainte Baume et BioBio restent jouables.
- **Plus de bascule avec le Grand Caunet** : niveau, cellule de décor et conteneurs (`zz_acrxs_ceyreste_P`, `zz_cey_cey_P`) sont propres à la montée. Seule la **table du menu** reste unique (un conteneur qui livre une table la livre en entier). `5_installer.ps1` la choisit :
  - **PC qui a le Grand Caunet** : la montée **s'ajoute au rallye « Sainte Baume Rallye »**, comme La Sainte Baume (table commune refaite par `6_table_asphalte.ps1` du Grand Caunet) **[voie vue GC/SB]** ;
  - **PC sans le Grand Caunet, et paquet du testeur** : **table autonome** `zz_acrxs_ceyreste_table_9_P`, tables du jeu seules, montée au lieu **Alsace** (spéciale copiée de Munster : météo Alsace, 30 °C ; variante de Hafren South passée en Tarmac / TarmacSnow) **[neuf]**.
  `bascule_*.ps1` ne servent plus qu'à l'ancien montage (`-AncienMontage`).
- **Hôte** : Hafren South (copie) par défaut. Munster : variante facultative, **non essayée** (§ 6).
- **Version du jeu** : 0.6, build 25170642 (`pc.build_jeu` d'`epreuve.json`, seule valeur ; `ACR_BUILD` la remplace). 0.7 : § 7.

## 1. Outils (une fois, 10 à 20 min ; faits le 18/11/2026 sur le PC de la montée sauf 0 et 3)

| # | Commande | Contrôle |
|---|---|---|
| 1 | `pwsh -ExecutionPolicy Bypass -File pc\scripts\0_controle.ps1` | « rien à signaler », build 25170642 |
| 2 | `pwsh -ExecutionPolicy Bypass -File pc\scripts\1_prerequis.ps1` (si 0 signale un manque) | rouvrir la fenêtre |
| 3 | `pwsh -ExecutionPolicy Bypass -File pc\scripts\2_recuperer_acrxs.ps1` | **10 retouches** appliquées (0007 à 0010 nouvelles : rallye, officiels et foule de l'arrivée, copie de variante, plaques et STOP) ; `acr-ref`, `acr-additive`, `retoc` reconstruits. Il reste calé sur le commit étudié `1324f07d` : le dépôt amont actuel n'est pas repris |
| 4 | `pwsh -ExecutionPolicy Bypass -File pc\scripts\3_usmap.ps1` | `<ATELIER>\mappings\acr_25170642.usmap` |
| 5 | Unreal Engine **5.6.1** et un projet « acr » : `<ATELIER>\unreal\acr` (projet factice préparé comme celui du Grand Caunet, `pc\etape2_unreal\projet\DefaultEngine_extrait.ini`, Nanite coupé). Le projet du Grand Caunet convient aussi (`-Projet`) : tout le décor de la montée est sous `Environments/MonteeCeyreste` et `AcrXs/Stages/Ceyreste` | — |

## 2. La commande unique : construire, installer, préparer le paquet du testeur

```powershell
pwsh -NoProfile -ExecutionPolicy Bypass -Command "& 'pc\scripts\construire_et_installer.ps1'"
```

80 à 240 minutes (première fois : import complet du décor). Elle enchaîne :
1. `7_tout_refaire.ps1` : données 8 → 16 sans retéléchargement (même génération pour route, placement et décor) ; route physique `4_construire.ps1 -Ciel -Asphalte -Personnages -Relief 3.3` avec officiels du départ et de l'arrivée, copie de Hafren South, table autonome ; relevé du placement (le paquet 16 est refait si le placement a bougé, et la première fois) ; chaîne du décor incrémentale ;
2. refus si le journal contient `FAIL`, `ÉCHEC`, `Traceback`… ou s'il manque « RELECTURE CONFORME » (ou « … HORS NIVEAU ») et « TABLE AUTONOME CONFORME » ;
3. `5_installer.ps1 -Oui` : range la version dans `<ATELIER>\versions\ceyreste_v<n>`, choisit la table (Auto), attend la fermeture du jeu (8 h au plus), garde ce qu'il remplace, installe, écrit `INSTALLATION.json` ;
4. `paquet_testeur.ps1` : `<ATELIER>\testeur\MonteeCeyreste_<date>_jeu25170642.zip` (§ 4).

Options : `-SansInstaller` (rien installé sur ce PC), `-Relief 0` (chaussée lisse) ou `-Relief 2.5`, `-Complet` (réimport complet du décor), `-GrandCaunet <dossier>`.
Journaux : `<ATELIER>\journal\construire_<date>.log`, `.sortie.log`, `.etape1.log`. En cas de refus, transmettre ces trois fichiers.

## 3. Pas à pas (si la commande unique s'arrête)

| # | Commande | Contrôle |
|---|---|---|
| a | `python scripts\tout_lancer.py --depuis 8 --sans-telechargement -- --sol photo` (première fois) | export 0 erreur, paquet 0 erreur |
| b | `pwsh -NoProfile -ExecutionPolicy Bypass -Command "& 'pc\scripts\4_construire.ps1' -Ciel -Asphalte -Personnages -CellulesDecor '1LS8FPM8JIMX697U3QIPKC01K' -ExclureVisuels decor -CellulesOfficiels 'A0I1JHQ2458PSST2XD0UTWQ2I','0QY7AIYF1F7BYQ1BH0V2NX22R'"` | aucune ligne `FAIL` ; « relief ajouté : écart type » ≈ 3 mm ; copie « ALL PASS » ; « TABLE AUTONOME CONFORME » |
| c | `python pc\etape2_unreal\outils\relever_placement.py --rapport <ATELIER>\construction\ajout_ceyreste\stage-ceyreste.report.json` | `releves\placement_etape1.json` |
| d | `python scripts\tout_lancer.py --seulement 16` (sol « façon jeu », découpage avec le placement) | `"erreurs": []` |
| e | `pwsh -ExecutionPolicy Bypass -File pc\etape2_unreal\scripts_pc\chaine_decor.ps1 -SansPaquet` | « RELECTURE CONFORME » |
| f | `pwsh -NoProfile -ExecutionPolicy Bypass -File pc\scripts\5_installer.ps1` (ou `-SansDecor` pour un premier essai de la route seule) | « INSTALLÉ » |
| g | `pwsh -NoProfile -ExecutionPolicy Bypass -File pc\scripts\paquet_testeur.ps1` | « PAQUET DU TESTEUR PRÊT » |

**Essai (10 min)** : Essai libre → « Sainte Baume Rallye » (table commune) ou **Alsace** (table autonome) → « Montée historique de Ceyreste » ; « Adhérence de départ » = Optimale. Filmer tout le parcours. À juger : chargement, départ au Plan de Masse, chrono, intermédiaire PK 1500 (technique), arrivée PK 3000, arrêt PK 3700, notes dans les lacets, murs invisibles, trous de sol, sensation de la chaussée (micro-relief), végétation qui disparaît en s'approchant, fluidité.

Réglages repris : sol `TSD+`/`DBK+`/`GRS+`, obstacles, portes à 10 m, pneus TarmacSnow, humidité de base 0, ligne idéale calculée avec la gomme de Munster, **météo Alsace et 30 °C** **[vu GC/SB]** ; micro-relief de 3,3 mm **[vu SB, mesuré, pas encore jugé au volant par le directeur]** ; champs de distance coupés et chaussée sans ombre portée **[construit SB, gain non mesuré]**.

## 4. Le paquet du testeur

`paquet_testeur.ps1` assemble `<ATELIER>\testeur\MonteeCeyreste_<date>_jeu<build>\` et son `.zip` : `paks\` (9 fichiers : route, décor, **table autonome**), `INSTALLER.cmd`, `DESINSTALLER.cmd` (Windows PowerShell 5.1 suffit chez le testeur), `NOTICE_TESTEUR.md`, `paquet.json` (version du jeu, empreintes SHA-256). Il refuse une table faite avec `-DepuisMods`. Ces fichiers sont cuits sur le PC et **ne vont jamais dans le dépôt**. Notice : `docs/NOTICE_TESTEUR.md`.

## 5. Retour arrière

- **Revenir à la version d'avant** : `pwsh -NoProfile -File pc\scripts\5_installer.ps1 -Version ceyreste_v<n>` ; la liste : `pc\etape2_unreal\scripts_pc\choisir_decor.ps1`.
- **Tout retirer** : `pwsh -NoProfile -File pc\scripts\6_desinstaller.ps1` : retire les trois conteneurs de la montée, remet ce que la dernière installation avait remplacé (par exemple la table commune d'avant l'inscription) et retire l'inscription au rallye commun. Steam « Vérifier l'intégrité » ne touche pas à `~mods`.
- **Ancien montage** (avant le 27/11) : `bascule_vers_grand_caunet.ps1 -AncienMontage`, `6_table_ancien_montage.ps1`.

## 6. Variante Munster (facultative, non essayée)

`pwsh -File pc\hote_munster\installer_outils_munster.ps1 -Travail <ATELIER> -RemplacerAcrAdditive` (une fois), puis, après le décor, `pc\scripts\variante_munster.ps1` : greffe de la même route et du même décor sur une copie de Munster (ciel, lumière, gestionnaires et foule d'Alsace). **Jamais vue en jeu**, chargement incertain, parc d'assistance caché (Essai libre seulement), aucun effet mesuré de l'hôte sur le pneu (acr-grand-caunet docs/24 § 24.14). Ne s'inscrit au menu que par la table commune. Hors du paquet du testeur.

## 7. Passage du jeu à la 0.7 (PRÉVU, NON ESSAYÉ)

Le PC est en 0.6. Quand le jeu passe en 0.7 :
1. **Avant le premier lancement en 0.7**, retirer de `Paks\~mods` tous les `zz_*` (montée, Grand Caunet, tables) : `6_desinstaller.ps1`, et la même chose pour les autres projets. Une table de menu 0.6 dans un jeu 0.7 casserait presque sûrement le menu.
2. Noter le nouveau build (`steamapps\appmanifest_3917090.acf`, `buildid`) et le mettre dans `epreuve.json` → `pc.build_jeu` (ou `$env:ACR_BUILD`).
3. `0_controle.ps1` : il signalera l'absence de liste de référence des archives pour ce build (à relever).
4. `3_usmap.ps1 -AutreVersion` : acr-mappings refuse un build qu'il ne connaît pas ; l'option `--allow-build-mismatch` (à confirmer par `acr-mappings dump --help`) passe outre ; sinon Dumper-7 puis `3_usmap.ps1 -Usmap <fichier>`. Le contrôle `validate` doit passer.
5. `construire_et_installer.ps1 -SansInstaller`, relire les journaux ; puis installer. Les lignes modèles des tables (Munster, Alsace, Hafren South) et les cellules `1LS8…`, `22VG…`, `A0I1…`, `0QY7…` peuvent avoir changé : tout écart arrête les contrôles.
6. Le micro-relief (3,3 mm) est calé sur la Munster de la 0.6 : à réétalonner si le pneu ou la physique changent.

## 8. Pièges repris des autres spéciales

- Jeu fermé et Steam hors ligne pour construire et pour remplacer des fichiers ; aucune construction pendant que le jeu tourne (la route physique serait sautée).
- Lancer les scripts qui reçoivent des listes par `pwsh -NoProfile -Command "& '…'"` et non `-File` (une liste passée par `-File` arrive en une seule chaîne).
- Décor découpé avec un placement périmé (« paquet découpé avec un autre placement ») : refaire l'étape 16 puis `chaine_decor.ps1 -SansPaquet`.
- Au-delà d'environ 1,1 million d'instances, la relecture finit par « RELECTURE CONFORME HORS NIVEAU » (la montée en a environ 243 000).
- Plus de 30 Go libres sur C: (cache Zen d'Unreal) ; le code de sortie de l'éditeur (-1073741819) ne compte pas, son rapport fait foi.
- Une réinstallation d'un autre mod de spéciales qui livre les tables du menu (Thiérache) et notre table s'excluent.
- Variante Munster : `DataLayersFrom` et non `DataLayers` (fait par la greffe).
- Non applicables à la montée : collision de chicane (aucune chicane), porte d'arrivée reculée quand l'axe finit au point stop (l'axe de la montée va au-delà, jusqu'au PK 3760).
