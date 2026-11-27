---
name: speciale-rallye
description: Fabrique d'un trait une version essayable, dans Assetto Corsa Rally, d'une épreuve spéciale goudronnée réelle de Provence (route physique + décor Unreal). Il part du roadbook ou de la carte officielle, des vidéos embarquées (course, reconnaissance), des données IGN et des images Street View, qu'il télécharge automatiquement, et reprend les valeurs calibrées sur le projet acr-grand-caunet. À utiliser quand le directeur demande « crée-moi la spéciale X du rallye Y », fournit un roadbook, une carte d'ES ou des caméras embarquées, ou veut refaire une ES dans le jeu.
---

# Spéciale de rallye pour Assetto Corsa Rally

> **État au 18/11/2026.**
> - **Vérifié** :
>   - le créateur de projet refait à l'identique les scripts du Grand Caunet (`--essai`) ;
>   - une spéciale fictive se crée et ses scripts se compilent ;
>   - le relevé d'images de rue a donné, avec la clé Google, 94 images sur 94 au Grand Caunet, à moins de 6 m du point voulu.
> - **Vérifié aussi** : sur une spéciale fictive, le rallye propre est bien écrit (configuration des tables et plaque du logo).
> - **Vérifié en jeu par le directeur (18/11/2026)** : plusieurs spéciales dans « Sainte Baume Rallye ».
>   - Une copie d'essai a tourné à côté du Grand Caunet.
>   - Le Grand Caunet tourne maintenant sur sa propre copie de Hafren South.
>   - Hafren South aller et inverse, et BioBio, restent jouables.
>   - Détails : `docs/20_plusieurs_speciales.md` § 20.6 à 20.8.
> - **Pas encore vérifié** :
>   - la chaîne complète (calcul, construction, essai en jeu) sur une autre spéciale que le Grand Caunet ;
>   - l'installation automatique (`installer_auto.ps1`) et la reprise par tâche planifiée, jamais exécutées. La première spéciale faite avec ce skill sert donc aussi d'essai du skill : noter dans `pieges.md` tout ce qui casse.
>
> Les scripts sont ceux de `projets/python/acr-grand-caunet/`, qui contiennent des valeurs propres au Grand Caunet. Personne ne les modifie à la main : [`scripts/creer_speciale.py`](scripts/creer_speciale.py) fabrique le projet de la nouvelle spéciale à partir de `speciale.json` et vérifie chacun de ses remplacements (étape 0).

Travail en français, phrases complètes, pour le directeur de projet. Dans ce fichier, `<skill>` désigne le dossier de ce skill (`projets/python/skill-speciale-rallye/`), et `<id>` l'identifiant de la spéciale.

## Démarrage rapide (ce que fait Claude quand le directeur dit « crée-moi la spéciale X »)

1. Demander en une fois les entrées du § 1. Lancer le contrôle de la machine et du créateur (§ 2).
2. Faire lire le roadbook par un agent, puis remplir `speciale.json`. Créer le projet `acr-<id>` (étape 0) et remplir les points officiels (étape 1).
3. Télécharger les données IGN et calculer le tracé (étape 2) ; vérifier l'écart des PK.
4. En parallèle : un agent relève les lignes et les vidéos (étapes 3 et 5) pendant que le relevé d'images de rue tourne en arrière-plan (étape 4), puis un agent lit ses planches.
5. Lancer `--controle`, puis la chaussée, le décor et les contrôles hors jeu (étapes 6 et 7).
6. Une construction complète en arrière-plan (étape 8), la comparaison physique (étape 9), la revue de finition et au plus deux constructions de finition (étape 9 bis).
7. Installation automatique (étape 10), puis `RAPPORT.md` pour le directeur, qui fait l'essai en jeu. Ses retours ouvrent un nouveau cycle (étape 11).

Tout cela se fait **sans rien demander** (mode autonome, ci-dessous). Après chaque étape, mettre à jour `acr-<id>/REPRISE.md` : où on en est, et la commande suivante.

## 0. Ce que le skill produit, et ce qu'il ne fait pas

**Produit** : une spéciale jouable en Essai libre, **ajoutée au rallye « Sainte Baume Rallye » du menu, à côté du Grand Caunet** (mode ajout, 18/11/2026 ; `docs/20_plusieurs_speciales.md` du Grand Caunet). Elle est construite sur **sa propre copie** du niveau de Hafren South (`/Game/AcrXs/Stages/<NomUnreal>/`, voie additive d'ACR Extra Stages) : le Grand Caunet (lui aussi sur sa propre copie depuis le 18/11/2026), Hafren South aller et inverse, et BioBio restent installés et jouables. Elle comprend :
- la route physique au mètre (axe, bords, dévers, ouvrages), en asphalte avec les pneus asphalte, la ligne idéale et une humidité nulle ;
- le chronométrage, les intermédiaires, le point stop, les notes du copilote ;
- le décor cuit par Unreal 5.6.1 : sol aux matières du jeu, herbes, buissons, arbres relevés au LiDAR, relief lointain jusqu'à 30 km, falaises, parois rocheuses, parapets, glissières, poteaux et câbles, panneaux et rubalises du rallye, habillage de chaussée ;
- en option : commissaires et public du jeu, officiels animés du départ et de l'arrivée, parc d'assistance réduit.

**Domaine** : les spéciales goudronnées de **Provence** (décision du directeur, 17/11/2026). La palette d'essences, les teintes du sol et les matières du Grand Caunet s'appliquent telles quelles ; il n'y a rien à refaire pour la végétation.

**Ne fait pas** : une spéciale hors de Provence (palette à refaire), une spéciale sur terre (les réglages sont calibrés pour l'asphalte provençal ; une ES de terre ou de montagne enneigée est un nouveau projet de calibration), une spéciale de plus de 9 km, un mod partageable en ligne, un rallye propre à la spéciale (elle rejoint toujours le lieu du Grand Caunet, avec son logo, sa météo Alsace et sa température de référence ; `rallye_<id>.json` ne sert pas en mode ajout). **Plusieurs spéciales installées en même temps** : oui, chacune dans ses conteneurs (`zz_acrxs_<id>_P`, `zz_gc_<id>_P`, environ 380 Mo plus le décor). La table du menu reste unique (`zz_acrxs_grandcaunet_table_9_P`) : `6_table_asphalte.ps1` du Grand Caunet la refait avec toutes les spéciales inscrites dans `Z:\acrxs\construction\speciales_ajoutees`. Revenir à une ancienne version du Grand Caunet avec `choisir_decor.ps1` remet une table sans les spéciales ajoutées : elles disparaissent du menu sans rien casser, et réinstaller la dernière version de chacune les remet. **État** : voie vérifiée hors jeu puis en jeu par le directeur le 18/11/2026 (essai d'ajout, puis Grand Caunet sur sa copie).

**Budget visé** : trois constructions au plus avant la première version installée (une complète, deux de finition), puis **un seul essai en jeu** par le directeur. Tout ce qui se vérifie hors jeu est vérifié hors jeu.

## Mode autonome (règle du directeur, 18/11/2026)

Jusqu'à une **première version jouable, bien finie et installée**, Claude travaille seul :
- **Aucune question au directeur** après la demande de départ, sauf si le roadbook ou la carte de l'ES manque. Chaque fois qu'un choix se présente, Claude prend la valeur par défaut du skill ou du Grand Caunet. Il note chaque choix dans `acr-<id>/DECISIONS.md` (date, choix, raison, comment revenir dessus), pour que le directeur puisse le relire après coup.
- **Une entrée facultative manque** (vidéo de course, de reconnaissance, clé Google) : continuer sans elle, avec Street View, le LiDAR et les règles par défaut. Le noter dans `DECISIONS.md`.
- **Installation automatique** : `scripts/installer_auto.ps1` (étape 10), sans demander d'accord. Il n'installe qu'une construction conforme. Si le jeu est ouvert, il attend sa fermeture, et garde toujours la version précédente.
- **Installation d'outils** (prérequis, § 2) : avec `-Oui`, notée dans `DECISIONS.md`.
- **Reprise automatique** : une tâche planifiée relance le travail toutes les heures depuis `REPRISE.md`, par exemple après la limite des 5 heures (étape 0). Elle ne tourne que si l'application Claude est ouverte (sinon au lancement suivant), et les PC doivent rester allumés.
- **Permissions** : pour que rien ne s'arrête sur une demande d'autorisation, la session doit être en mode « Auto » ou « Bypass permissions ». La tâche planifiée reprend le mode de la session qui la crée. Si la session est dans un autre mode, le dire au directeur dans la toute première réponse : c'est la seule chose à lui signaler au départ.
- **« Bien finie »** : tous les contrôles hors jeu de l'étape 7 passent, la construction est conforme (étape 8), et la revue de finition (étape 9 bis) ne trouve plus aucun écart de gravité 3, et au plus 5 de gravité 2.
- **Fin du mode autonome** : la version est installée, `RAPPORT.md` est écrit pour le directeur (ce qui est fait, choix pris, limites, liste de contrôle de l'essai), `REPRISE.md` passe à « TERMINÉ » et la tâche planifiée est désactivée. Les retours d'essai du directeur ouvrent ensuite un nouveau cycle (étape 11), lui aussi en autonomie.
- **Limites de l'autonomie** : ne jamais toucher au projet du Grand Caunet ni à `Z:\acrxs\acr-extrastages`, ne rien commiter ni pousser, ne rien supprimer hors des dossiers de la spéciale. Si un blocage persiste après deux tentatives (même erreur), écrire `BLOQUE` dans `REPRISE.md` avec la raison, désactiver la tâche planifiée et s'arrêter : c'est le seul cas où le directeur est sollicité avant la fin.

## 0 bis. Hôte Munster (depuis le 25/11/2026)

Une spéciale peut être posée sur le niveau **Munster** du jeu (Alsace, asphalte) au lieu de Hafren South : `"hote": "munster"` dans `speciale.json`. Tout le reste du déroulé est inchangé. La construction se fait toujours sur Hafren, puis `4_construire.ps1` appelle `greffe_munster.ps1`, qui pose la spéciale dans une copie de Munster, au lieu de `ajout_copie.ps1`. Les détails, les fichiers et les limites sont dans `<skill>/hote_munster/LISEZMOI.md`. Outils : `Z:\acrxs\bin\acr-ref-munster` et `acr-additive-munster` (retouche 0011, `hote_munster/installer_outils_munster.ps1`). Une spéciale déjà construite sur Hafren peut aussi recevoir sa variante Munster sans recuire son décor (`greffe_munster.ps1 -Construction … -NiveauDecor …`). Premier essai : « La Sainte Baume (Munster) », installée le 25/11/2026, **pas encore vue en jeu**.

## 1. Entrées à demander une fois, au début

Poser les questions manquantes en une seule fois (AskUserQuestion), puis ne plus interrompre.

| Entrée | Obligatoire | Forme | Sert à |
|---|---|---|---|
| Nom du rallye, nom et numéro de l'ES, année | oui | texte | identifiant, menus |
| Roadbook ou carte officielle de l'ES | oui | PDF ou image | points CH, départ, intermédiaires, arrivée, stop avec leurs PK |
| Vidéo embarquée de **reconnaissance** | fortement conseillée | mp4, 1080p | décor fixe, bords, parois, ouvrages (fait foi) |
| Vidéo embarquée de **course** | fortement conseillée | mp4 | objets du rallye (panneaux, rubalises, horloge, public), lignes de départ et d'arrivée |
| Saison visée | non (défaut : celle de la vidéo de course) | mois | herbe verte ou sèche, feuillus roussis |
| Options | non | personnages / officiels / parc d'assistance (défaut : officiels oui, personnages oui, parc non) | `4_construire.ps1` |
| Clé Google Street View | non (sans elle : photos libres Panoramax, couverture faible en campagne) | créée une fois par le directeur ([`references/cle_google_streetview.md`](references/cle_google_streetview.md)), enregistrée par `scripts/configurer_cle_google.ps1` ; ne jamais la demander dans la conversation | relevé automatique des images de rue (§ 4, étape 4) |
| Captures Street View à lui | non | images | seulement pour les points où le relevé automatique ne trouve rien |

Écrire ces réponses dans un `speciale.json` (gabarit commenté, rempli avec le Grand Caunet : [`references/gabarit_speciale.json`](references/gabarit_speciale.json)). Ce fichier est la seule source des noms, PK, routes et options : pour changer une de ces valeurs, on modifie `speciale.json` et on recrée le projet, jamais les scripts.

## 2. Préalables (contrôle ; en mode autonome, installation des outils manquants avec `-Oui`)

1. **Machine** : PC Windows du directeur, jeu en version **25170642** (`pc/scripts/0_controle.ps1`). Si la version a changé : refaire le fichier de correspondance (`3_usmap.ps1`), relire `Z:\acrxs\acr-extrastages\docs\updating-after-a-patch.md`, et prévenir que les valeurs relevées dans le jeu sont à revérifier.
2. **Outils déjà construits** : `Z:\acrxs\bin\{acr-ref,retoc,acr-additive}` avec les retouches `pc/patches/0001` à `0010` (0009 : copie de la variante au menu ; 0010 : plaques et STOP), Unreal 5.6.1 et le projet factice `Z:\acrxs\unreal\acr\`. S'ils manquent : `1_prerequis.ps1 -Oui`, `2_recuperer_acrxs.ps1 -Oui`, notés dans `DECISIONS.md`.
3. **Jeu fermé, Steam hors ligne.** Aucune construction pendant que le jeu tourne (la route physique serait sautée).
4. **Mods tiers** : inventorier `Paks` **et** `Paks\~mods` (un registre installé dans `Paks` masque toute table de menus livrée ailleurs).
5. **Couverture LiDAR HD** de la zone (Géoplateforme) : sans elle, le relief proche et les falaises perdent l'essentiel de leur qualité ; le dire au directeur avant de continuer.
6. **Créateur à jour** : `python <skill>/scripts/creer_speciale.py <skill>/references/gabarit_speciale.json --essai` doit finir par « scripts identiques à la source : oui » et « CRÉATION CONFORME » (quelques secondes). Sinon, le code du Grand Caunet a changé depuis la dernière mise à jour du créateur : le message « ARRÊT » nomme le repère introuvable, et c'est la règle correspondante de `creer_speciale.py` qu'on met à jour, jamais la copie.

## 3. Règles d'économie (à tenir pendant toute la session)

- Les étapes de calcul sont des **scripts** : ne pas réécrire leur logique dans la conversation, ne pas relire leur sortie en entier. Lancer en arrière-plan ce qui dépasse 2 minutes (construction complète : 80 à 90 minutes) et filtrer les journaux par motif (`FAIL`, `Traceback`, bilans), comme le fait `7_tout_refaire.ps1`.
- Les relevés d'images (vidéos, Street View, planches) vont à des **agents sur un modèle moins coûteux**, avec un schéma JSON imposé ([`references/releves_video.md`](references/releves_video.md)) ; le modèle principal ne lit que leurs JSON.
- **Modèle et intensité par tâche.** Au Grand Caunet, presque tout a tourné sur Fable 5.2 en intensité élevée, voire maximale, y compris des tâches simples. Le skill répartit ainsi (paramètres `model` et `effort` de l'outil Agent) :

  | Tâche | Qui | Modèle | Intensité |
  |---|---|---|---|
  | Conception, choix de réglages, diagnostic d'un défaut, intégration des relevés, décision d'installer | session principale | Fable 5.2 ou Opus 5.5 | élevée |
  | Étude des archives ou du code du jeu et d'acr-ref (comment fait le studio) | agent | Opus 5.5 | élevée |
  | Relevé de planches vidéo, Street View, paires jeu / reconnaissance, au schéma imposé | agent | Opus 5.5 ou Sonnet 5.5 | moyenne |
  | Report de corrections dans les JSON de `data/reference`, recalages, petites retouches de données | agent | Sonnet 5.5 | moyenne |
  | Lecture du roadbook en tableau, inventaires, mise à jour de la documentation | agent | Sonnet 5.5 | moyenne |
  | Calculs, constructions, contrôles | scripts en arrière-plan | — | — |

  Un agent reçoit une consigne complète (fichiers, schéma, règles de lecture, ce qu'il ne doit pas toucher) et rend un JSON ou un bilan court. Deux agents n'écrivent jamais dans les mêmes fichiers en même temps.
- **Ne jamais inventer une valeur** de matière, de densité ou de réglage physique : prendre celle de [`references/valeurs_calibrees.md`](references/valeurs_calibrees.md) ; à défaut, la lire sur une spéciale goudronnée du jeu (Bollène, Sisteron, Munster) avec `acr-ref export`.
- Tout ce qui se contrôle hors jeu (formes, positions, dépassements, collisions, couverture des matières, relecture du conteneur) est contrôlé **avant** l'essai.
- Une nouveauté risquée (parent de matériau jamais porté par le jeu, nouveau type de maillage) s'essaie d'abord sur 200 m (`--etendue E4`), pas sur la spéciale entière.
- **Sessions courtes** : au Grand Caunet, une session de quatre jours a buté au moins dix fois sur la limite de cinq heures, et son historique coûtait à chaque tour. Après chaque étape longue, écrire une note de reprise dans le projet (où on en est, commande suivante) pour qu'une nouvelle session reparte de là.
- Avant de diagnostiquer un défaut signalé, demander l'endroit exact (capture, PK, côté) ; avant de déclarer une chose impossible, regarder comment le studio la fait sur ses spéciales.

## 4. Déroulé complet

Les numéros d'étape de `scripts/tout_lancer.py` sont entre crochets. Toutes les commandes à partir de l'étape 2 se lancent dans le projet créé à l'étape 0 (`projets/python/acr-<id>/`).

### Étape 0 : création du projet de la spéciale (quelques secondes)
- Remplir `speciale.json` avec ce que donne le roadbook (étape 1) : `id`, `id_stage_ir` (`<lieu>_rally_01_route_0`), nom, rallye, année, routes empruntées (numéros BD TOPO), intermédiaires retenus pour le chrono (deux, vers le tiers et les deux tiers), longueur, emprise en longitude / latitude (le tracé avec 1 km de marge ; le relief lointain à 30 km est téléchargé à part), options. Les rubriques facultatives (zone de départ, prolongements de carrefour, carrefour posé à part, PK d'essai, grilles) peuvent attendre les relevés : il suffit alors de recréer le projet.
- `python <skill>/scripts/creer_speciale.py speciale.json --essai`, puis la même commande sans `--essai`. Il copie `acr-grand-caunet` dans `projets/python/acr-<id>/`, remplace les valeurs du Grand Caunet par celles de `speciale.json` (identifiant, nom, emprise, routes, origines de grilles calculées sous l'emprise, PK, options de personnages, d'officiels et de parc), neutralise ce qui n'existe qu'au Grand Caunet (zone de départ, Lion d'Or, libellés de figures), et crée en **squelette** les fichiers de référence propres à une spéciale : mêmes rubriques, listes vides, réglages généraux gardés. Il compile tous les scripts Python, analyse les `.ps1`, et écrit son bilan dans `CREATION.json`.
- Il refuse d'écraser un dossier existant et ne touche jamais au projet du Grand Caunet. Il met le projet en **mode ajout** : `$script:IdAjout = '<NomUnreal>'` dans `pc/scripts/commun.ps1`. La route est construite et contrôlée comme au Grand Caunet, puis copiée avec tout Hafren South sous `/Game/AcrXs/Stages/<NomUnreal>/` et contrôlée par `acr-additive verify` (`pc/scripts/ajout_copie.ps1`) ; le décor est cuit au chemin de la cellule `1LS8…` de cette copie. Les conteneurs portent le nom de la spéciale (`zz_acrxs_<nomunreal>_P`, `zz_gc_<nomunreal>_P`), dans `Z:\acrxs\construction\ajout_<nomunreal>\` et `Z:\acrxs\unreal\dist\`. Seuls restent communs la table du menu (`zz_acrxs_grandcaunet_table_9_P`) et le lieu `GrandCaunet`. Au menu, sa variante est une copie de celle du Grand Caunet (`AcrXsGrandCaunetFullForward`, déjà en asphalte), faite par la retouche 0009. Les lignes `IdGrandCaunet` et `VarianteModeleAjout` de `commun.ps1` ne changent pas. La copie de `6_table_asphalte.ps1` refuse de tourner en mode ajout.
- « Restes à regarder » : des lignes de code qui citent encore le Grand Caunet. Ce sont des libellés et des textes de rapport, sans effet sur le résultat ; les lire une fois, sans les corriger dans la copie.
- **Rallye propre** : le créateur écrit `pc/scripts/rallye_<id>.json` d'après `speciale.json`.
  - Nom au menu (`rallye_menu`), texte de présentation, nom de la spéciale, météo (`options.meteo`, Alsace par défaut) et température de référence (`options.temperature_reference_c`, 30 °C par défaut).
  - Il pose aussi une version générique de `images_rallye.py`, qui choisit le logo dans cet ordre :
    1. l'image de `logo_rallye` ;
    2. pour le Sainte-Baume Rallye, la plaque officielle ;
    3. sinon, une plaque écrite au nom du rallye.
  - Le fond est la photo aérienne au PK `pk_fond_rallye_m`.
  - Si le roadbook porte un logo du rallye, un agent l'extrait dans le dossier de la spéciale et son chemin va dans `logo_rallye` avant la création.
- **Reprise automatique** (mode autonome), juste après la création :
  1. Écrire `acr-<id>/REPRISE.md` : statut (`EN COURS`, `TERMINÉ` ou `BLOQUE`), étape en cours, commande suivante, constructions déjà faites.
  2. Créer une tâche planifiée horaire avec l'outil `mcp__scheduled-tasks__create_scheduled_task` :
     - `taskId` : `reprise-speciale-<id>` ;
     - `cronExpression` : `7 * * * *` ;
     - `prompt` : le texte de [`references/reprise_autonome.md`](references/reprise_autonome.md), où `<id>` et `<projet>` sont remplacés par leurs valeurs.
  3. Tenir à jour `acr-<id>/VERROU.json` : `{"session": …, "vu_le": <maintenant>, "attendre_jusqu_a": <fin prévue d'un calcul en arrière-plan, sinon maintenant + 20 min>}`. L'écrire à chaque étape et avant chaque attente longue. La tâche planifiée ne relance rien tant que le verrou est valide, ce qui évite deux sessions sur la même spéciale.

### Étape 1 : identification et points officiels
- Lire le roadbook : CH, départ, intermédiaires, arrivée, point stop, avec PK et coordonnées. **Les PK font foi, pas les coordonnées imprimées** (au Grand Caunet, départ imprimé à 82 m de la route).
- Remplir `data/reference/es_<id>_<année>_officiel.json` (squelette créé à l'étape 0, avec un point d'exemple) : identifiants `DEPART`, `INTER1`…, `ARRIVEE`, `STOP` comme au Grand Caunet, PK en kilomètres, latitude et longitude.

### Étape 2 : données IGN et tracé [1, 2, 3, 4, 5, 6]
- `python scripts/tout_lancer.py --jusqua 6` (accès à `data.geopf.fr`).
- **Contrôle** : écart-type des PK mesurés aux intermédiaires officiels < 15 m (Grand Caunet : 6,9 m). Au-delà, revoir l'accrochage des points avant toute suite.

### Étape 3 : lignes de départ et d'arrivée
- Sur la vidéo de course : image où le panneau de départ (puis d'arrivée) sort du champ ; `data/reference/lignes_es.json`. Le PK 0 est la ligne de départ réelle.

### Étape 4 : images de rue, relevé automatique (après l'étape 2, quelques minutes)
- `python <skill>/scripts/releve_streetview.py projets/python/acr-<id>` (en arrière-plan). Comme les téléchargements IGN, il part du tracé calculé (`data/processed/axe_bdtopo_l93.csv`, `calage_es.json`, `points_officiels_recales.csv`, `carrefours_es.csv`) et va chercher seul l'image de rue la plus proche (30 m au plus). **Chaque position est prise sous trois angles** (vues de 90° vers la gauche, l'avant et la droite, dans le sens de la course ; règle du directeur du 27/11/2026) :
  - départ : PK −200 à +20 tous les 15 m ;
  - arrivée : ± 100 m tous les 20 m ; point stop : ± 50 m tous les 25 m ;
  - chaque carrefour : au carrefour, et 15 m avant pour une route revêtue qui débouche ;
  - en option : `--pas 100` (toute la spéciale tous les 100 m), `--pk 1250 3600` (doutes d'un relevé vidéo) ;
  - les lignes de départ et d'arrivée, le point stop et les PK de `--pk` ont en plus la vue arrière.
- **Plafond : 500 images au total pour la spéciale** (`--max-images`, déjà présentes comprises), ce qui tient aussi dans le quota Google de 500 requêtes par jour. Les vues sont prises par ordre d'utilité : départ, arrivée, stop, carrefours, PK demandés, puis le parcours, vues avant d'abord. Ce qui dépasse n'est pas pris, et le script le dit. Ordres de grandeur : 11 km, environ 180 images sans `--pas`, environ 510 avec `--pas 100` (le plafond coupe une dizaine de vues de côté du parcours) ; La Sainte Baume (17 km), 231 sans `--pas`, 732 prévues avec.
- Sources : Google Street View (Static API) si une clé est enregistrée sur le PC (`%USERPROFILE%\.cle_google_streetview.txt`, ou variable `GOOGLE_MAPS_API_KEY`), sinon Panoramax (photos libres, dont celles de l'IGN et de la Région Sud). Un point sans image Google est cherché sur Panoramax. `--plan` liste les vues prévues sans rien télécharger, et signale celles au-delà du plafond.
- Essais au Grand Caunet : sans clé Google (17/11), 5 images sur 94 (Panoramax, toutes sur la liaison avant le départ) ; avec la clé (18/11), 94 sur 94, à 2,7 m en médiane du point voulu (5,4 m au plus), prises en octobre 2025. La clé est déjà enregistrée sur le PC du directeur. Si elle manque (autre PC), le directeur la crée une fois en suivant [`references/cle_google_streetview.md`](references/cle_google_streetview.md) (15 minutes, plafond de 500 requêtes par jour : 0 € en pratique). Les métadonnées sont gratuites et chaque image compte dans le quota mensuel gratuit de l'API.
- Sorties **hors du dépôt**, jamais dans le mod : `Projet_grand_caunet/<id>_streetview/` contient une image par point (`PK+0068_avant.jpg`), `index.json` (PK, regard, cap, date de prise de vue, source, attribution, distance à la prise de vue) et des planches par zone, 4 positions par planche, une ligne par position (gauche, avant, droite, arrière). Le script reprend où il s'était arrêté.
- Les points restés sans image sont listés à la fin : demander au directeur ses propres captures pour ceux-là seulement.
- Un agent (Sonnet 5.5 ou Opus 5.5, intensité moyenne) lit les **planches** et `index.json`, et en tire `data/reference/zone_depart.json` au schéma du Grand Caunet : bâtiments, murs, aires, barrières, parkings, avec position, dimensions, matière et teinte mesurée. Il recopie dans `captures` les entrées de l'index, avec `montre` rempli.

### Étape 5 : relevé des vidéos (agents)
- Caler la reconnaissance : `python -P scripts/19_calage_video.py <video> --nom reco` depuis un dossier neutre ; contrôle : tous les changements de direction retrouvés, écart d'angle médian < 8°. Corriger le calage sur des repères sûrs (ponts vus au LiDAR, débouchés de pistes IGN) dans `calage_reco_reperes.json`.
- Planches d'images tous les 6 m, relevées par des agents selon `references/releves_video.md` : parapets et ouvrages, glissières, murs, parois rocheuses (genre lité / blocs / éboulis), poteaux, aires et pistes, bords de végétation (haies au ras, bords ouverts), marquage, rubalises et panneaux du rallye (vidéo de course, recalés sur un repère fixe de la reconnaissance).
- Règles : un objet est au PK de l'image où il **sort du champ** par le côté ; le LiDAR l'emporte pour les ponts et ponceaux ; permanent → reconnaissance, posé pour le rallye → course.
- Si un relevé apporte une zone de départ (aires de gravier, voies, parking à aplanir), une route fermée à prolonger au-delà d'une fermeture ou un carrefour posé d'après son plan, le reporter dans `speciale.json` et recréer le projet dans un nouveau dossier, en recopiant `data/`.
- **Contrôle avant la chaîne** : `python <skill>/scripts/creer_speciale.py --controle projets/python/acr-<id>` doit afficher « DONNÉES PRÊTES » : points officiels complets, lignes de départ et d'arrivée remplies, emprise du parc s'il est demandé. Il liste aussi les fichiers encore vides, ce qui est normal s'il n'y a rien de tel sur la spéciale.

### Étape 6 : chaussée au mètre [7, 70]
- `07_chaussee_precise.py`, `07b_regulariser_chaussee.py`, puis `07c_profil_travers_fin.py` (réglages calibrés tels quels). 07c mesure dans le relevé laser la forme fine du profil en travers (sommet arrondi, creux, affaissements : environ 5 mm d'écart aux deux pans, comme Munster) ; `4_construire.ps1` en fait une chaussée physique à 21 points en travers. À relancer après chaque passage de 07 ou 07b, sinon la construction s'arrête (« le ruban ne correspond pas au profil »).
- Carrefours complexes : lire le nuage de points LiDAR brut, pas les photos ; corrections dans `chaussee_corrections.json`.
- **Contrôles** : `17_diagnostic_trace.py` (aucune cassure > 5° sur l'axe), à-coups à 90 km/h ≈ 0,08 g moyen et < 0,5 g max ; aucun rayon modifié de plus de 10 % (07b refuse sinon) ; largeurs 5,5 à 7,5 m hors carrefours.

### Étape 7 : modèle, décor et export [8 11 12 10 9 13, puis 11 14 150 16]
- Reprendre **sans les modifier** les valeurs calibrées (`valeurs_calibrees.md`) et `data/reference/matieres_du_jeu.json` (copié du Grand Caunet : il est générique pour la Provence).
- La palette d'essences provençale s'applique telle quelle (domaine du skill). Seule la saison peut changer : herbe sèche ou verte, feuillus roussis, d'après la vidéo de course.
- **Contrôles hors jeu avant toute construction** :
  - `21_apercu_conducteur.py` et `23_apercu_lointain.py` à dix PK répartis (départ, arrivée, chaque falaise visible, chaque carrefour) ; comparer à la reconnaissance ;
  - aucune paroi en porte-à-faux, aucun arbre dans le bâti ou à moins de 1 m d'un mur, aucun houppier au-dessus de la chaussée sous 4,5 m, aucun objet perché ou enterré de plus de 0,5 m (contrôle de placement) ;
  - export : sol sous toutes les portes, aucun obstacle sur la chaussée, limites de reprise à plus de 15 m de la chaussée.

### Étape 8 : construction complète (arrière-plan, ~90 min)
- Noter l'heure de début, puis lancer en arrière-plan `pwsh -File pc/scripts/7_tout_refaire.ps1 -Journal <j>.log *> <j>.sortie.log`. Il enchaîne données, route physique (`-Ciel -Asphalte` et les options de personnages, officiels et parc retenues), relevé du placement, chaîne Unreal (`chaine_decor.ps1`), images du rallye, cuisson et relecture. Mettre `attendre_jusqu_a` du verrou à l'heure de début + 2 h.
- **Critères d'acceptation** :
  - aucune ligne `FAIL` de `stage-verify` ;
  - chaussée physique fine : le journal de `4_construire.ps1` affiche « profil fin ajouté » (21 points en travers, forme d'environ 5 mm d'écart type, contrôle du ruban sous 5 mm) puis « relief ajouté : écart type » d'environ 3 mm, et la copie de travail `acr-extrastages\work\ir\<id>` porte `rugosite.json` avec une rubrique `profil` ;
  - table relue : Tarmac, TarmacSnow, météo de `speciale.json`, longueur, rallye propre conforme (`6_table_asphalte.ps1` : une ligne de plus par table, aucune autre ligne changée) ;
  - `relire_decor.py` « RELECTURE CONFORME » ;
  - décalage route / décor de 0,0 cm.
  
  Le code de sortie de l'éditeur Unreal ne compte pas : c'est son rapport JSON qui fait foi. En cas d'échec, corriger la cause, puis reconstruire (deux tentatives sur la même erreur au plus, sinon `BLOQUE`).

### Étape 9 : comparaison physique avec une spéciale du jeu (une fois)
- `acr-ref export` de la route physique et de Munster ou Bollène : matière, couleurs physiques, rugosité, ligne idéale (écart à l'axe médian ~0,4 m, SkidIntensity médiane ~0,2), humidité de base 0, ligne de table. Tout écart se corrige avant l'essai.

### Étape 9 bis : revue de finition (agents, sans le jeu)
- Aperçus du conducteur (`21_apercu_conducteur.py`) tous les 200 m et à chaque PK de `controles.pk_apercus`, appariés à l'image de la reconnaissance au même PK. À défaut de vidéo, l'image Street View vers l'avant la plus proche.
- Un agent (Opus 5.5, intensité moyenne) note chaque écart au schéma de `references/releves_video.md` § 5 : PK, côté, catégorie, gravité 1 à 3, cause probable.
- La session principale regroupe les écarts par cause, corrige les données ou les règles, puis reconstruit (étape 8).
- On s'arrête quand il ne reste aucun écart de gravité 3 et au plus 5 de gravité 2, ou après deux constructions de finition. Les écarts restants vont dans `RAPPORT.md`.

### Étape 10 : installation automatique, puis essai par le directeur
- Sans demander : `pwsh -File <skill>/scripts/installer_auto.ps1 -Projet <projet> -Journal <j>.log,<j>.sortie.log -Depuis <heure de début> -Version <id>_v<n>`. Le script :
  - refuse une construction non conforme ;
  - inscrit la spéciale au menu : sa spécification `<nomunreal>.json` va dans `Z:\acrxs\construction\speciales_ajoutees`, puis `6_table_asphalte.ps1` du Grand Caunet refait la table commune avec toutes les spéciales inscrites (refus, et inscription retirée, si cette table n'est pas conforme) ;
  - range la construction dans `Z:\acrxs\unreal\dist\<id>_v<n>` : route et décor de la spéciale, table commune ;
  - attend que le jeu soit fermé, au plus 8 h, en vérifiant toutes les 2 minutes ;
  - installe les trois conteneurs ensemble avec `choisir_decor.ps1 -Oui`, **sans retirer le Grand Caunet ni les autres spéciales ajoutées** ;
  - écrit le résultat dans `INSTALLATION.json` et finit par « INSTALLÉ » ou « NON INSTALLÉ : <raison> ».
  
  Les versions précédentes restent disponibles. Le lancer en arrière-plan et mettre le verrou à jour.
- Écrire `RAPPORT.md` pour le directeur :
  - ce qui est fait, où trouver la spéciale au menu (Essai libre, rallye « Sainte Baume Rallye », à côté du Grand Caunet) ;
  - les choix de `DECISIONS.md` ;
  - les écarts restants ;
  - la liste de contrôle de [`references/essai_en_jeu.md`](references/essai_en_jeu.md), avec « Adhérence de départ » sur Optimale ;
  - la demande d'une vidéo de l'essai entier.
- Puis `REPRISE.md` → `TERMINÉ`, et désactiver la tâche planifiée (`mcp__scheduled-tasks__update_scheduled_task`, `enabled: false`).

### Étape 11 : après l'essai (si nécessaire)
- Caler la vidéo par la barre de progression (`19b_calage_barre.py`), paires jeu / reconnaissance tous les 40 m (`20_planches_comparees.py`), relevé par agents, corrections regroupées, **une** construction de retouche, installée automatiquement comme à l'étape 10. Ce cycle aussi se fait en autonomie : réactiver la tâche planifiée et remettre `REPRISE.md` à `EN COURS`. Consigner toute valeur nouvellement jugée bonne dans `valeurs_calibrees.md` avec sa date.

## 5. Valeurs calibrées (résumé)

Le détail, avec la raison et le nombre d'essais qu'a coûté chaque valeur, est dans [`references/valeurs_calibrees.md`](references/valeurs_calibrees.md). L'essentiel :

- **Route** : lissage en plan léger dans les virages, fort ailleurs ; altitude à 5 cm du LiDAR puis 3/4 des ondulations de plus de 6 m rendues (écrêtées à 1,5 cm) ; dévers à 2 % du mesuré ; tablier 10 cm sous la chaussée.
- **Physique** : `PM_SurfaceTarmacSmooth` ; ligne idéale à courbure minimale (marge 1,2 m, couloir 1,5 à 3,4 m, SkidIntensity selon le rayon) ; humidité de base 0 ; micro-relief de 3,3 mm sur l'enrobé physique, la texture de Munster (`4_construire.ps1 -Relief`, par défaut ; `-Relief 0` pour une route lisse ; acr-grand-caunet docs/24 § 24.16) ; profil en travers à 21 points mesuré dans le relevé laser, au lieu de deux pans plans (07c, `-SansProfilFin` pour revenir à trois points ; docs/24 § 24.17-24.18) ; table Tarmac / TarmacSnow, météo Alsace et 30 °C de référence (depuis le build 23 ; MonteCarlo = hiver, gel), dans un conteneur à part qui porte aussi le rallye propre ; portiques d'acr-ref enterrés, déclencheurs gardés.
- **Relief lointain** : au sol jusqu'à 450 m avec arbres entiers jusqu'à 650 m et frange jusqu'à 880 m ; LiDAR 0,5 m jusqu'à 600 m, LiDAR 2 m jusqu'à 2 km, RGE ALTI ensuite jusqu'à 30 km ; images en « vue rasante » ; falaises en roche du jeu jusqu'à 2 km.
- **Roche** : posée sur le relief LiDAR, jamais dressée devant un terrain plus bas ; bancs de 18 à 42 cm ; rocaille = sol peint + nos pierres.
- **Sol et herbe** : matériau de terrain de Bollène avec le fond pierreux clair ; herbe verte rase sur 2,2 m d'accotement ; touffes couchées sur la pente.
- **Habillage** : pas de feuilles mortes ; 2,5 paquets de débris par km ; traces de pneus dans les virages serrés.
- **Matières** : `matieres_du_jeu.json` tel quel ; couleur de sommet noire pour la pierre des murs ; marquage en `M_Simple`.
- **À ne jamais employer** : arbre à perruque, feuilles mortes et plantes rampantes du jeu, herbes à `UseRVTBaseColor`, pierres et rochers du jeu, décalque de marquage du jeu sur nos maillages, bande de terre mordant l'enrobé.

## 6. Pièges connus

Liste à relire avant chaque construction : [`references/pieges.md`](references/pieges.md) (hôte gallois, Unreal, cuisson, tables, vidéos, placement).

## 7. Ce qui est propre au Grand Caunet, et comment c'est traité

Inventaire fichier par fichier : [`references/generalisations.md`](references/generalisations.md). En résumé :

- **Traité par `creer_speciale.py`** (règles vérifiées une à une, plus des remplacements globaux) : identité (`STAGE_ID`, `NOM`, `export/stage_ir/<id>`, chemins Unreal `/Game/Environments/<Nom>`, rapports d'acr-ref, nom au menu), géographie (`BBOX_LONLAT`, `STAGE_ROADS`, `GRILLE0`, `LOIN0`, `ORIGINE_LOCALE`, points officiels), PK (`SPLITS`, arrivée, essais E3/E4, figure de chaussée), zone de départ (`ZD_FENETRE_L93`, `ZD_VOIES_L93`, `aplanissements.NOTES`), carrefours (`PROLONGEMENTS`, `CARREFOUR` de 25, grands carrefours de 07), routes des parapets par défaut et figures de 11, options de personnages, d'officiels et de parc.
- **Gardé tel quel, volontairement** : l'hôte Hafren South (chemins, cellule de décor `1LS8…`, cellules d'officiels), la variante modèle `AcrXsGrandCaunetFullForward`, la construction aux chemins de Hafren avant la copie relocalisée (le niveau gallois du jeu n'est jamais réécrit), le nom de la table commune et le lieu `GrandCaunet`, la version du jeu 25170642, les chemins `Z:\` et la palette d'essences provençale. Ils ne changent pas tant qu'on reste sur ce PC, ce jeu et cet hôte.
- **Plus tard, si l'on veut** : les généralisations du § 2 de `generalisations.md` (lire `speciale.json` directement dans les scripts du Grand Caunet, `hote.json` pour un second hôte). Elles rendraient le créateur inutile, mais demandent de reconstruire le Grand Caunet pour vérifier qu'il reste identique.
