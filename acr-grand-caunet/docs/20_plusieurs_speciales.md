# 20. Plusieurs spéciales dans « Sainte Baume Rallye »

Demande du directeur, 18 novembre 2026 : une nouvelle spéciale fabriquée par le skill (`projets/python/skill-speciale-rallye/`) doit **s'ajouter** au rallye « Sainte Baume Rallye », à côté du Grand Caunet, au lieu de le remplacer. Les deux doivent rester installées et jouables en Essai libre.

Marques : **[vérifié]** contrôlé hors jeu ; **[jeu]** vu en jeu ; **[à voir en jeu]** pas encore vu.

## 20.1 Principe retenu

- **Le Grand Caunet ne change pas.** Il reste construit sur la variante 1/2 de Hafren South, avec les mêmes conteneurs (`zz_acrxs_grandcaunet_P`, `zz_gc_gc_P`, `zz_acrxs_grandcaunet_table_9_P`). Sans spéciale ajoutée, ses scripts produisent exactement la même chose qu'avant.
- **Chaque spéciale ajoutée a sa propre copie de Hafren South**, sous `/Game/AcrXs/Stages/<Id>/`. C'est la voie « additive » d'ACR Extra Stages (`mods/additive/build.ps1`, `docs/additive-plan.md`). Aucun paquet du jeu, de BioBio ou du Grand Caunet n'est remplacé par le conteneur de cette spéciale.
- **Son décor est cuit directement au chemin de la cellule de la copie** (`/Game/AcrXs/Stages/<Id>/<Id>/_Generated_/1LS8FPM8JIMX697U3QIPKC01K`). On ne renomme jamais un niveau cuit après coup : c'est ce qui avait échoué le 11/11/2026 (PROTOCOLE.md § 0 quater, docs/17).
- **La table du menu reste unique.** Un conteneur qui livre une table du jeu la livre en entier ; deux conteneurs se masqueraient. `zz_acrxs_grandcaunet_table_9_P` reste la seule table, et elle part toujours de celle du registre BioBio.

## 20.2 Pourquoi aucune retouche d'acr-ref n'a été nécessaire

L'étude prévoyait une retouche `0009` pour que les officiels, personnages, scenery, BakedEdit, l'humidité, la ligne idéale et `rally-tables` acceptent une autre racine de paquets que celle de Hafren South. Elle est inutile.

**Lu dans leur `mods/additive/build.ps1` (`Build-PortedStage`).** `stage-build` écrit toujours aux chemins de Hafren South. Le script copie ensuite tout l'arbre de Hafren South d'origine, pose la sortie de `stage-build` par-dessus, puis renomme le tout avec `acr-additive relocate`.

Toutes nos retouches modifient l'un des paquets suivants, qui sont tous renommés :
- le niveau persistant (personnages, scenery, ciel, humidité, parc) ;
- les cellules (route, officiels) ;
- le BakedData (tracé, ligne idéale, collisionneurs) ;
- les notes du copilote.

**[vérifié]** `relocate` lit sans difficulté la sortie de notre `stage-build` retouché (0001 à 0008) : 166 paquets renommés, dont le niveau persistant (167 noms) et le BakedData (4 noms).

L'échec de docs/17 concernait seulement **nos niveaux cuits par Unreal avec versions**, que l'outil ne sait pas lire. Le décor est donc cuit directement au bon chemin.

## 20.3 Le menu : `acr-additive registry` appliqué à notre table

Leur `acr-additive registry` lit quatre tables dans un dossier : `DT_Levels`, `DT_Tracks`, `DT_TracksVariants` et `DT_TracksLocations`. Pour chaque spéciale décrite par une spécification, il ajoute :
- une ligne `DT_Levels`, qui désigne le niveau de la copie ;
- une spéciale, copiée d'une spéciale modèle ;
- une variante, copiée d'une variante modèle ;
- la spéciale dans un lieu **existant**.

`6_table_asphalte.ps1` l'applique à **notre** dossier de tables, après `pneus_asphalte.py` et `rally-tables`, avec les modèles suivants :
- **lieu** : `GrandCaunet` (Sainte Baume Rallye) ;
- **spéciale modèle** : `GrandCaunet`. La spéciale ajoutée en reprend donc les images, la météo tirée (Alsace) et les 30 °C ;
- **variante modèle** : `WelesS4HafrenSouthFullForward`, déjà passée en asphalte. La spéciale ajoutée en reprend donc la surface, les pneus et la configuration météo ;
- **nom et longueur** : ceux de la spéciale ajoutée.

**[vérifié]** Le registre BioBio livre aussi `DT_Levels` : 11 lignes, contre 9 dans le jeu (`SandoChlBio`, `SandoChlBioRev`). Avec des spéciales ajoutées, notre conteneur livre donc aussi `DT_Levels`, et cette table part de celle du registre, sinon BioBio ne se chargerait plus. Sans spéciale ajoutée, `DT_Levels` n'est pas livrée, comme avant.

Les spécifications sont rangées dans `Z:\acrxs\construction\speciales_ajoutees\<id>.json`. `installer_auto.ps1` du skill y dépose celle de la spéciale qu'il installe. `6_table_asphalte.ps1 -SansAjouts` les ignore.

## 20.4 Ce qui change dans les scripts

| Fichier | Changement |
|---|---|
| `pc/scripts/commun.ps1` | `$script:IdAjout` (vide = Grand Caunet), `LieuAjout`, `NomTableCommune`, `CelluleDecor` ; fonctions `Get-NomRoute`, `Get-NomDecor`, `Get-NiveauDecor`, `Get-DossierAjouts`. |
| `pc/scripts/4_construire.ps1` | `-Ajout <Id>` (par défaut `IdAjout`) et `-NomAjout`. Dossier de travail `construction\ajout_<id>`. `-Noms` est ignoré et `-Longueur` refusé. La construction et ses contrôles restent ceux d'aujourd'hui, puis `ajout_copie.ps1` prend le relais. |
| `pc/scripts/ajout_copie.ps1` (nouveau) | Arbre complet de Hafren South, superposition, `relocate`, contrôle par `acr-additive verify` (registre d'essai fait des tables du jeu, jamais installé ; **ALL PASS exigé**). Retire ensuite la cellule de décor, empaquette `zz_acrxs_<id>_P` et écrit la spécification `<id>.json`. |
| `pc/scripts/6_table_asphalte.ps1` | Inscrit les spéciales ajoutées (§ 20.3). Les contrôles sont étendus : nouvelles lignes attendues, variante, pneus, longueur, niveau, liste des spéciales du lieu. Le script refuse de tourner dans la copie d'une spéciale ajoutée. |
| `pc/scripts/7_tout_refaire.ps1` | Relit le rapport de la route physique dans le bon dossier. |
| `pc/etape2_unreal/scripts_pc/chaine_decor.ps1` | Niveau et conteneur d'après `commun.ps1`, ou `-Ajout`. `-NiveauSeul` reprend les éléments déjà importés : pose seule (environ 3 minutes) et cuisson de ce niveau seul. |
| `pc/etape2_unreal/scripts_pc/choisir_decor.ps1` | Le nom du décor vient de `Get-NomDecor`. |
| `pc/etape2_unreal/outils/relire_decor.py` | `--niveau` (chemin du niveau), `--autres` (conteneurs ajoutés à la vue). |
| skill : `creer_speciale.py` | Met la nouvelle spéciale en mode ajout (`IdAjout = <NomUnreal>`) et retire `-Noms` de sa chaîne. Ne protège plus que la table commune, le lieu commun et le dossier du directeur : les conteneurs prennent le nom de la spéciale. |
| skill : `installer_auto.ps1` | Mode ajout : inscrit la spéciale, refait la table commune (et retire l'inscription si elle échoue), range route, décor et table dans la version, installe sans rien retirer. |

Avec le speciale.json du Grand Caunet, `creer_speciale.py --essai` donne toujours « scripts identiques à la source : oui » et « CRÉATION CONFORME ».

## 20.5 Tailles et limites

- **Taille** : une spéciale ajoutée pèse environ 380 Mo pour la route (copie complète de Hafren South, 163 cellules, BakedData), plus son décor (environ 2 Go pour une spéciale complète).
- **Cellules inutiles** : leur retrait n'est pas fait, il faudrait réécrire le niveau persistant (`docs/additive-plan.md` § 4).
- **Partagé avec Hafren South** : `WalesS4HafrenSouth_BuiltData`, les couches de données `DL_HafrenSouth*`, les maillages et les matériaux.
- **Pas de lieu propre** : une spéciale ajoutée ne peut pas avoir son propre rallye au menu, elle rejoint toujours Sainte Baume Rallye. Ce serait possible plus tard avec `Location.Template` d'acr-additive.
- **Réglages hérités du Grand Caunet** : la spéciale ajoutée en reprend la météo et la température de référence.
- **Retour à une ancienne version du Grand Caunet** (`choisir_decor.ps1`) : la table commune remise ne connaît pas les spéciales ajoutées. Elles disparaissent du menu, rien ne casse, et il suffit de réinstaller la dernière version de chacune.
- **Désinstaller une spéciale ajoutée** : retirer sa spécification de `speciales_ajoutees`, refaire la table commune (`6_table_asphalte.ps1`), l'installer, puis retirer les deux conteneurs de la spéciale. Ce n'est pas automatisé.
- **[à voir en jeu]** Points incertains :
  - le menu lit-il nos lignes ajoutées comme celles de BioBio ?
  - le niveau copié se charge-t-il ?
  - le décor apparaît-il dans la cellule de la copie ?
  - le chronométrage et les notes du copilote fonctionnent-ils ?
  
  Les 30 spéciales DR2 d'ACR Extra Stages construites par cette voie n'ont jamais été vues en jeu. La seule spéciale de cette voie vue en jeu est la preuve de chargement, qui remplaçait Hafren et ne relocalisait rien.

## 20.6 Preuve du 18/11/2026 : « Le Grand Caunet (essai d'ajout) »

La spéciale d'essai est le Grand Caunet lui-même, construit en mode ajout sous l'identifiant `AcrXsGcEssai`. Son décor de niveau seul reprend les éléments de `zz_gc_gc_P`. Les deux spéciales sont donc identiques à conduire. Seuls diffèrent leur nom au menu et le niveau chargé.

1. Route physique :

   ```
   4_construire.ps1 -Ciel -Asphalte -Personnages -CellulesDecor 1LS8FPM8JIMX697U3QIPKC01K -ExclureVisuels Z:\acrxs\unreal\hybride\zones_complet.json -CellulesOfficiels A0I1JHQ2458PSST2XD0UTWQ2I,0QY7AIYF1F7BYQ1BH0V2NX22R -Ajout AcrXsGcEssai -NomAjout "Le Grand Caunet (essai d'ajout)"
   ```

   **[vérifié]** Contrôles d'aujourd'hui aux chemins de Hafren : ALL PASS. Copie : 164 niveaux sous `/Game/AcrXs/Stages/AcrXsGcEssai/AcrXsGcEssai`. `acr-additive verify` : ALL PASS (niveau, 163 cellules qui renvoient au niveau, BakedData, identifiants de paquets, imports). Conteneur `zz_acrxs_acrxsgcessai_P` : 380 Mo.
2. Décor : `chaine_decor.ps1 -Ajout AcrXsGcEssai -NiveauSeul`.

   **[vérifié]** Pose et cuisson en 6 minutes. Le niveau est créé à `/Game/AcrXs/Stages/AcrXsGcEssai/AcrXsGcEssai/_Generated_/1LS8FPM8JIMX697U3QIPKC01K` (576 maillages, 581 994 instances, aucune alerte).

   Le conteneur `zz_gc_acrxsgcessai_P` (77 Mo) ne contient que ce niveau. `relire_decor.py --niveau … --autres <zz_gc_gc_P installé>` : RELECTURE CONFORME, 584 maillages posés pour 584 attendus.

   L'éditeur se ferme avec le code −1073741819, comme pour la construction du build 24 : son journal finit normalement.
3. Table commune et installation, jeu fermé :

   ```
   installer_auto.ps1 -Projet acr-grand-caunet -Ajout AcrXsGcEssai -Journal <4_construire>,<chaîne du décor> -Depuis 2026-11-18T01:40 -Version ajout_essai_acrxsgcessai_v1
   ```

   **[vérifié]** La table commune est refaite à partir du registre BioBio. Le lieu « Sainte Baume Rallye » compte 2 spéciales (`GrandCaunet`, `AcrXsGcEssai`). La variante de l'essai est en asphalte, avec les pneus TarmacSnow, 6,737 km et son propre niveau. Les 47 autres variantes sont identiques à la table de départ, BioBio et Hafren South inverse compris. `DT_Levels` garde les 9 lignes du jeu et les 2 de BioBio.

   **[vérifié]** Relecture de la copie avec ses deux vrais conteneurs, route et décor : 165 paquets, aucun paquet du jeu remplacé, identifiants uniques, 2 564 imports résolus. Le niveau se charge, ses 163 cellules aussi, et son BakedData est le sien. Seule ligne FAIL : la cellule de décor ne renvoie pas à l'objet de cellule du niveau persistant, parce que c'est un niveau Unreal ordinaire. La cellule `1LS8…` du Grand Caunet installé est exactement dans le même cas (même nombre d'objets, même nom de monde, pas de renvoi), et elle se charge en jeu depuis le 11/11/2026.

   Installés dans `~mods`, en plus du Grand Caunet, qui n'a pas été touché :
   - `zz_acrxs_acrxsgcessai_P` ;
   - `zz_gc_acrxsgcessai_P` ;
   - la nouvelle `zz_acrxs_grandcaunet_table_9_P`.

   La version est rangée dans `Z:\acrxs\unreal\dist\ajout_essai_acrxsgcessai_v1`. L'ancienne table, celle du build 24, est gardée dans `Z:\acrxs\construction\sauvegarde_avant_ajout_20261118` (copie de `dist` et de `~mods`).
4. Le Grand Caunet sans spéciale ajoutée reste identique : `6_table_asphalte.ps1 -SansAjouts` produit des tables legacy identiques, octet pour octet, à celles de la version commitée du script. Seul l'empaquetage par retoc varie d'une fois à l'autre : trois empreintes différentes pour le même contenu.

**Pour revenir à l'état d'avant** (jeu fermé) :
- recopier `sauvegarde_avant_ajout_20261118\mods_installe\zz_acrxs_grandcaunet_table_9_P.*` dans `~mods` ;
- retirer de `~mods` les fichiers `zz_acrxs_acrxsgcessai_P.*` et `zz_gc_acrxsgcessai_P.*` ;
- supprimer `Z:\acrxs\construction\speciales_ajoutees\acrxsgcessai.json`. Tant que ce fichier existe, toute nouvelle table commune, y compris celle d'une reconstruction du Grand Caunet, inscrit l'essai au menu.

## 20.7 Essai en jeu demandé au directeur (18/11/2026)

Steam hors ligne, Essai libre :
1. Le rallye « Sainte Baume Rallye » montre deux spéciales : « Le Grand Caunet » et « Le Grand Caunet (essai d'ajout) ».
2. « Le Grand Caunet » se charge et se conduit comme avant (décor, officiels, chronomètre).
3. « Le Grand Caunet (essai d'ajout) » se charge, et on y retrouve le même décor, la même route et les officiels. On la conduit jusqu'à l'arrivée : chronomètre, intermédiaires, notes du copilote.
4. Pays de Galles : Hafren South en sens inverse se charge (route galloise d'origine).
5. Chili : BioBio se charge.

Si le point 1 ou le point 3 échoue, la voie additive ne marche pas en jeu telle quelle. Le noter ici avec ce que montre le jeu (message, écran noir, retour au menu, plantage), puis revenir à l'état d'avant (ci-dessus). Pistes, dans l'ordre :
- la cellule de décor, que l'on peut garder dans le conteneur de la spéciale pour savoir si c'est elle ;
- les tables, avec un `Location.Template` propre ;
- le crochet d'exécution de `additive-plan.md` § 2 (c).

**Résultat (essai du directeur, 18/11/2026)** :
- points 1 à 3 : **réussis**. Les deux spéciales du Grand Caunet se chargent et se conduisent. **La voie additive marche en jeu**, malgré la cellule de décor sans référence de retour.
- point 4 : **échec**. Sur Hafren South inverse, la voiture apparaît sous la carte et le parc d'assistance ne s'affiche pas.
- point 5 : pas d'anomalie signalée.

**Cause du point 4.** Ce défaut ne vient pas de l'ajout : la variante inverse et le contenu ajouté sont hors de cause (§ 20.6). Il vient du Grand Caunet lui-même, depuis qu'il occupe le niveau de Hafren South.
- Hafren South aller et inverse chargent le même niveau (`WalesS4HafrenSouth`). Seuls les calques de données changent (FullForward ou FullReverse, doc 16).
- Le conteneur `zz_acrxs_grandcaunet_P` réécrit ce niveau en place, aux chemins de Hafren. Il y met notre paysage à la place du relief gallois, il range les cellules galloises dans des calques qui ne se chargent plus, et il déplace et enfonce le parc d'assistance (retouches 0005 et 0006).
- Le départ inverse gallois tombe donc sur un relief qui n'est plus le sien, et le parc a quitté sa place.
- C'est déduit de la construction, pas mesuré point par point. Rien n'indique que Hafren South inverse ait été essayé en jeu depuis que le Grand Caunet est installé.

**Correction possible.** Comme la voie additive marche, le Grand Caunet peut passer lui aussi sur sa propre copie de Hafren South, comme l'essai. Le niveau de Hafren redevient alors celui du jeu, à l'aller comme au retour. **Retenue par le directeur le 18/11/2026** (§ 20.8).

## 20.8 Le Grand Caunet sur sa propre copie (18/11/2026)

**Principe.** Le Grand Caunet est construit comme une spéciale ajoutée, sous l'identifiant `AcrXsGrandCaunet`. Sa route, ses cellules, ses données et ses notes passent sous `/Game/AcrXs/Stages/AcrXsGrandCaunet/`, et son décor est cuit dans la cellule `1LS8…` de cette copie. Plus aucun de nos conteneurs ne réécrit un paquet de `/Game/Levels/WalesS4HafrenSouth/`. Hafren South aller et inverse redeviennent ceux du jeu, et le pays de Galles retrouve ses deux variantes.

**Ce qui change.**

| Fichier | Changement |
|---|---|
| `pc/scripts/commun.ps1` | `$script:IdGrandCaunet = 'AcrXsGrandCaunet'`, `$script:IdAjout = 'AcrXsGrandCaunet'`, `$script:VarianteModeleAjout = 'AcrXsGrandCaunetFullForward'`. `Test-GrandCaunet` garde au Grand Caunet ses noms de conteneurs (`zz_acrxs_grandcaunet_P`, `zz_gc_gc_P`), en place comme sur sa copie. `$script:IdAjout = ''` redonne l'ancien montage. |
| `pc/patches/0009-rallye-copie.patch` (acr-ref, `Rally.cs`) | `rally-tables` lit deux champs facultatifs de la configuration. Avec `track.variant_template`, il **copie** cette variante sous le nom `track.variant`, avec le nom « Le Grand Caunet » ; la spéciale hôte garde la sienne. Avec `track.level_package`, il ajoute à `DT_Levels` la ligne `track.level`. Sans ces champs, rien ne change. La retouche contient aussi une première version du bloc « sticker » (plaque de la voiture), écrite en même temps par la session principale. Ce bloc ne fait rien sans section `sticker` dans la configuration, et `0010-plaques-et-stop.patch` le remplace. |
| `pc/scripts/rallye_grand_caunet.json` | `level` = `AcrXsGrandCaunet`, `level_package`, `variant` = `AcrXsGrandCaunetFullForward`, `variant_template` = `WelesS4HafrenSouthFullForward`. |
| `pc/scripts/6_table_asphalte.ps1` | Mode copie : `rally-tables`, puis `pneus_asphalte.py --derniere` sur la nouvelle ligne, qui est la dernière de la table. `DT_Levels` est toujours livrée. La relecture exige les 48 lignes de départ identiques (Hafren aller compris), Hafren South avec ses deux variantes, et notre spéciale sur le niveau de sa copie. |
| `pc/scripts/4_construire.ps1` | Pour le Grand Caunet en copie : la route est copiée dans `construction\dist` (où `5_installer.ps1` et `choisir_decor.ps1` la prennent), et `-Asphalte` refait la table. |
| `pc/scripts/ajout_copie.ps1` | Les spéciales ajoutées copient la variante `AcrXsGrandCaunetFullForward` (déjà en asphalte). |
| `pc/scripts/7_tout_refaire.ps1` | Plus de `-Noms` : la table `ST_Track` du jeu n'est plus remplacée, et les noms de Hafren reviennent. |
| `chaine_decor.ps1` | Le Grand Caunet en copie garde l'essai `gc`, donc `zz_gc_gc_P`, avec `Environments/GrandCaunet` et le dossier de sa copie. |
| Skill : `creer_speciale.py`, `installer_auto.ps1` | Les lignes `IdGrandCaunet` et `VarianteModeleAjout` sont protégées. La règle sur `commun.ps1` part de `'AcrXsGrandCaunet'`. `installer_auto.ps1` traite le Grand Caunet comme avant. |

**L'essai d'ajout** (`AcrXsGcEssai`) a fait sa preuve. Il est retiré du menu : sa spécification a quitté `construction\speciales_ajoutees`, et une copie reste dans `unreal\dist\ajout_essai_acrxsgcessai_v1`, avec ses conteneurs.

**Sauvegardes**, dans `Z:\acrxs\construction\sauvegarde_avant_ajout_20261118` :
- `acr-ref_avant_0009` : l'ancien `acr-ref` ;
- `dist_build24` : la route du build 24, en place ;
- la table du build 24.
Le décor du build 24 reste dans sa version de `unreal\dist`.

**Contrôles hors jeu de la route** : `stage-build` donne ALL PASS, `acr-additive verify` de la copie donne ALL PASS (163 cellules), la table est conforme, les 48 lignes de départ sont inchangées, et Hafren South garde l'aller et l'inverse.

**Décor** : chaîne complète en 59 min. Relecture conforme : 584 maillages posés sur 584 attendus, 581 978 instances, et 2 319 fichiers, tous dans `Environments/GrandCaunet` ou dans la copie (aucun sous `Levels/WalesS4HafrenSouth`).

**Installé le 18/11/2026 vers 10 h 45** : version `sol_jeu` de `unreal\dist`, avec la route, la table et le décor. Le build 24 en place est gardé sous `sol_jeu_cycle24_du_18_11`, et `choisir_decor.ps1 -Decor sol_jeu_cycle24_du_18_11` le remet. Les conteneurs de l'essai d'ajout sont retirés de `~mods`. Cette version contient déjà les commissaires du STOP centrés (changement d'`Officials.cs` de la session principale), mais pas encore le parapet du PK 6092 ni la plaque de la voiture, prévus au build 25.

**Essai en jeu demandé au directeur** (Steam hors ligne, Essai libre) :
1. Pays de Galles : Hafren South aller et Hafren South inverse se chargent sur la route galloise, au sol, et le parc d'assistance s'affiche.
2. « Sainte Baume Rallye » ne montre plus qu'une spéciale, « Le Grand Caunet » ; elle se charge et se conduit comme au build 24 (décor, officiels, chronomètre, notes).
3. BioBio (Chili) se charge.

**Résultat (essai du directeur, 18/11/2026)** : ça marche. Hafren South aller et inverse, « Le Grand Caunet » et BioBio fonctionnent en jeu. Le Grand Caunet est donc sur sa propre copie, et le niveau WalesS4HafrenSouth est rendu au jeu. La version `sol_jeu` de `unreal\dist` est la première vue en jeu dans cette forme. Les spéciales ajoutées ensuite prendront pour modèle `AcrXsGrandCaunetFullForward`.
