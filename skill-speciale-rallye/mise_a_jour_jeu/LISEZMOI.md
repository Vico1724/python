# Passer à une nouvelle version du jeu

*27/11/2026. Ce kit fait passer nos spéciales d'une version d'Assetto Corsa Rally à la suivante, après une mise à jour par Steam. Il a été préparé pour la 0.7, sortie le 19/11/2026 (Suède, Lancia Delta S4, « Online Rally Weekend », maniabilité et retour de force revus). Le jeu du directeur est encore en 0.6, version de construction 25170642.*

## 1. Ce qui dépend de la version du jeu

| Élément | Pourquoi une mise à jour le touche | Ce que fait le kit |
|---|---|---|
| Table commune du menu (`zz_acrxs_grandcaunet_table_9_P`) | Elle remplace en entier 7 tables du jeu (`DT_Levels`, `DT_Tracks`, `DT_TracksVariants`, `DT_TracksLocations`, logos, fonds, plaques). Une copie faite sur l'ancienne version cacherait les nouveautés (la Suède), ou ferait planter le menu si la forme des lignes a changé. | Il la refait sur la nouvelle version. Il vérifie ensuite qu'elle contient toutes les lignes du jeu. |
| Routes physiques (copies de Hafren South) et greffe sur Munster | Ce sont des copies des niveaux du jeu, faites au moment de la construction. | Il les reconstruit, en une minute environ chacune. |
| Fichier de correspondance (`Z:\acrxs\mappings\acr_<build>.usmap`) | Il décrit les structures du jeu pour une version donnée. | Il le refait avec `acr-mappings` (le jeu démarre, puis se ferme), puis le contrôle. |
| Caches d'extraction (`Z:\acrxs\construction\legacy-*`) | `Test-VanillaStamp` d'ACR Extra Stages les croit valables quelle que soit la version. Laissés en place, ils feraient construire les routes avec les paquets de Hafren de l'ancienne version. | Il les met de côté. |
| Décors cuits (`zz_gc_*`) | Ils ne contiennent que nos paquets. Ils renvoient seulement à environ 200 éléments du jeu (factices, matières, plaques). | Il les reprend tels quels, après avoir vérifié que ces éléments existent toujours. |
| Mod BioBio (registre `pakchunk99-SandoRegistry_2_P`) | Il remplace 6 tables du menu. Notre table part de la sienne, pour garder BioBio au menu. | Le kit le met de côté. Sans registre à jour, la table part des lignes modèles du jeu (§ 4.2). |
| Mesures d'adhérence et de retour de force (docs/24) | La maniabilité change « sur toutes les surfaces ». | Rien : elles sont à refaire au pilote (§ 5). |

Depuis le 27/11/2026, `4_construire.ps1`, `5_installer.ps1`, `6_table_asphalte.ps1` et `greffe_munster.ps1` **refusent de tourner** si le jeu installé n'est pas dans la version visée par la chaîne (`$script:BuildJeu` de `pc\scripts\commun.ps1`). Une construction lancée par mégarde après une mise à jour s'arrête donc avec un message qui renvoie ici. `$env:ACR_IGNORER_VERSION = '1'` passe outre.

## 2. Déroulé

Les scripts sont dans `C:\Users\Clement\Desktop\Projet_grand_caunet\projets\python\skill-speciale-rallye\mise_a_jour_jeu`. Tous écrivent un journal dans `Z:\acrxs\journal`. Chaque version du jeu a son dossier `Z:\acrxs\versions_jeu\<build>\`, avec le relevé, l'instantané, les tables exportées et le rapport.

1. **Avant la mise à jour**, jeu fermé : `avant_mise_a_jour.ps1` (§ 3).
2. **Mise à jour par Steam**, puis un premier lancement du jeu sans mods : la Suède doit apparaître au menu. Quitter le jeu.
3. **Diagnostic** : `apres_mise_a_jour.ps1`, qui écrit `Z:\acrxs\versions_jeu\<nouvelle>\RAPPORT.md` (§ 4).
4. **Décisions** : les points ⛔ du rapport, et si BioBio revient au menu (§ 4.2).
5. **Bascule de la chaîne** : `basculer_version.ps1` pour voir les changements, puis `-Appliquer`, puis commit.
6. **Reconstruction** : `reconstruire_speciales.ps1`, puis `-Installer`.
7. **Essai en jeu**, puis nouvelles mesures au pilote (§ 5).

## 3. Avant la mise à jour

Steam est réglé sur « mettre à jour au lancement » : **lancer le jeu, c'est installer la mise à jour.** Il faut donc lancer `avant_mise_a_jour.ps1` d'abord, jeu fermé.

```powershell
pwsh -File C:\Users\Clement\Desktop\Projet_grand_caunet\projets\python\skill-speciale-rallye\mise_a_jour_jeu\avant_mise_a_jour.ps1
```

Le script fait trois choses.

- **Relevé** : version, manifeste du dépôt Steam (pour revenir en arrière, § 6), fichiers du jeu avec leurs empreintes, liste des 54 260 morceaux de paquets avec l'empreinte de chacun (`retoc list --hash`, sans fichier de correspondance) et tables du menu exportées en JSON.
- **Instantané** (`jeu\`) : liens physiques vers les 354 fichiers livrés par Steam. Il ne coûte rien. D'habitude, Steam remplace les fichiers au lieu de les modifier, et l'instantané garde alors l'ancienne version entière. Le diagnostic le vérifie aux empreintes.
- **Retrait des mods** (`mods_du_jeu.ps1`) : nos spéciales (`~mods\zz_*`) et les mods tiers (`Paks\pakchunk99-*`, BioBio) sont déplacés dans `Z:\acrxs\versions_jeu\mods_retires\`. Rien n'est effacé. Le paquet « DLSS 5 Neural Rendering for OptiScaler » (`dxgi.dll`, `OptiScaler\`, ajouté le 25/10/2026 dans `acr\Binaries\Win64`) reste en place, sauf avec `-AussiInjecteurs`.

`-SansRetrait` ne fait que le relevé et l'instantané, et laisse les spéciales jouables. **Le relevé de la 0.6 a été fait ainsi le 27/11/2026** (`Z:\acrxs\versions_jeu\25170642`). Il reste à relancer le script sans `-SansRetrait` juste avant la mise à jour.

Le dossier `acr\Content\stby` contient de vieilles copies de nos mods, du 24/11. Le jeu ne lit pas ce dossier et le kit n'y touche pas.

## 4. Après la mise à jour

### 4.1 Diagnostic

Lancer le jeu une fois par Steam, sans mods. Le menu doit montrer la Suède. Quitter le jeu. S'il plante au démarrage, écarter le paquet OptiScaler avec la commande ci-dessous, puis réessayer :

```powershell
pwsh -File C:\Users\Clement\Desktop\Projet_grand_caunet\projets\python\skill-speciale-rallye\mise_a_jour_jeu\mods_du_jeu.ps1 -Action Retirer -Quoi Injecteurs
```

Ensuite, Steam ouvert (hors ligne conseillé) :

```powershell
pwsh -File C:\Users\Clement\Desktop\Projet_grand_caunet\projets\python\skill-speciale-rallye\mise_a_jour_jeu\apres_mise_a_jour.ps1
```

Le script n'écrit ni dans le jeu ni dans les projets. Il :

- relève la nouvelle version ;
- contrôle l'instantané ;
- met de côté les caches d'extraction ;
- produit le fichier de correspondance. Le jeu démarre seul, puis se ferme. Si les signatures d'ACR Extra Stages refusent la version (leur dépôt n'a rien publié depuis le 31/10/2026), le script réessaie avec `--allow-build-mismatch` ;
- le contrôle (`validate`) et compare ses types à ceux de l'ancien fichier ;
- vérifie que `retoc --version UE5_6` convertit encore les paquets ;
- compare les deux versions paquet par paquet (`comparer_versions.py`).

Le rapport, `RAPPORT.md`, donne un verdict par sujet : ✅ rien à faire, 🔧 à refaire (prévu par le kit), ⛔ bloquant. Les cas bloquants possibles :

| Constat ⛔ | Que faire |
|---|---|
| Fichier de correspondance non produit | Dumper-7 (méthode de secours de `pc\LISEZMOI.md` des projets ; il s'injecte dans le jeu, donc hors ligne seulement), puis `apres_mise_a_jour.ps1 -Usmap <fichier>`. |
| Types des tables changés, ou structure des lignes changée | `acr-ref rally-tables` (`Rally.cs`) et `acr-additive` copient des lignes modèles octet par octet. Leur code est à revoir avant de refaire la table (travail pour Claude, avec `diff_usmap.txt`). |
| Conversion `UE5_6` en échec | Le moteur a changé de version. `retoc`, le projet Unreal factice (`Z:\acrxs\unreal\acr`, 5.6) et la cuisson des décors sont à reprendre : gros chantier. |
| Éléments du jeu cités par nos décors retirés | Ces objets manqueraient dans le décor : les remplacer dans les projets, puis recuire (`chaine_decor.ps1`). |
| Munster sans ses 512 cellules, ou cellules de `hote_munster.toml` absentes | Relever à nouveau l'hôte (`acr-grand-caunet/docs/21` § 21.11) avant de refaire la greffe. |

### 4.2 BioBio

**Depuis le 27/11/2026, le menu est sans BioBio, par décision du directeur** (`modeles_du_jeu.par_defaut` dans `rallye_grand_caunet.json`, docs/19 § 19.5 du Grand Caunet). La table part de celle du jeu : le lieu « Sainte Baume Rallye » est copié du lieu Alsace, et nos spéciales de la spéciale de Munster (retouche 0012). Rien n'est donc à décider à la mise à jour. Le registre BioBio peut rester de côté.

Si `par_defaut` repasse à `false`, `6_table_asphalte.ps1` repart du registre BioBio quand il est installé et fait pour la version du jeu, et des lignes du jeu sinon. Nos spéciales gardent leur menu dans tous les cas. Seul BioBio en dépend :

1. **L'auteur de BioBio publie une version pour la nouvelle version du jeu** : l'installer dans `Paks` comme d'habitude, puis reconstruire. BioBio revient au menu, à côté de nos spéciales.
2. **Pas de nouvelle version de BioBio** : reconstruire sans lui. Nos spéciales sont au menu, avec la carte et l'image de Munster ; BioBio n'y est pas.
3. **L'ancien registre BioBio remis par erreur** : `6_table_asphalte.ps1` voit qu'il lui manque des lignes du jeu et le laisse de côté. `mods_du_jeu.ps1` refuse aussi de le remettre sur une autre version.

### 4.3 Bascule et reconstruction

```powershell
pwsh -File C:\Users\Clement\Desktop\Projet_grand_caunet\projets\python\skill-speciale-rallye\mise_a_jour_jeu\basculer_version.ps1
```

Sans option, le script montre les références à changer (environ 30 scripts dans les projets et le skill). `-Appliquer` fait le changement :

- il écrit `catalogue_jeu_<build>.txt.gz` et `acr_paks_build_<build>.csv` dans `data\reference` de chaque projet ;
- il passe `$script:BuildJeu`, les chemins du fichier de correspondance et ceux du catalogue à la nouvelle version.

Les relevés et les documents gardent la version où ils ont été faits. Le script refuse tant que le fichier de correspondance n'est pas validé, ou que le rapport signale un point bloquant (`-Forcer`). Ensuite, commiter.

```powershell
pwsh -File C:\Users\Clement\Desktop\Projet_grand_caunet\projets\python\skill-speciale-rallye\mise_a_jour_jeu\reconstruire_speciales.ps1 -Plan
```

```powershell
pwsh -File C:\Users\Clement\Desktop\Projet_grand_caunet\projets\python\skill-speciale-rallye\mise_a_jour_jeu\reconstruire_speciales.ps1
```

`-Plan` montre ce qui sera fait. Le script lit les spéciales dans `Z:\acrxs\construction\speciales_ajoutees` et les reconstruit dans cet ordre :

1. chaque copie de Hafren, avec les options de `4_construire.ps1` de son `7_tout_refaire.ps1` ;
2. la greffe sur Munster ;
3. le Grand Caunet, avec la table commune.

Il vérifie ensuite que la table garde toutes les lignes du jeu, et que chaque décor est toujours au bon endroit (`relever_placement.py --verifier`). Le tout est rangé dans `Z:\acrxs\unreal\dist\maj_<build>_<date>\`, avec les décors repris de la réserve. Si un décor est « À REPOSER », lancer `chaine_decor.ps1 -SansPaquet` dans son projet, puis remplacer son `zz_gc_*`. Pour poser le tout dans `~mods`, jeu fermé :

```powershell
pwsh -File C:\Users\Clement\Desktop\Projet_grand_caunet\projets\python\skill-speciale-rallye\mise_a_jour_jeu\reconstruire_speciales.ps1 -Installer
```

## 5. Essai en jeu

- **Menu** : la Suède (2 lieux, 14 variantes) ; « Sainte Baume Rallye » avec Le Grand Caunet, La Sainte Baume, La Sainte Baume (Munster) et Mazaugues - Rougiers ; BioBio s'il a été remis (§ 4.2).
- **Chaque spéciale**, en essai libre : chargement, départ et arrivée, chrono, officiels, décor complet, route visible calée sur la route physique, pneus asphalte.
- **Mesures** au pilote automatique (`Z:\acrxs\construction\telemetrie\pilote\pilote_auto.py`, protocole de docs/24 § 24.14 du Grand Caunet) sur Munster, le Grand Caunet et la Sainte Baume. Elles donnent la nouvelle référence. Le micro-relief de 3,3 mm, calé sur la texture de Munster en 0.6, est à rejuger. À la fin, remettre la boîte du jeu en manuel.
- **Paquet OptiScaler**, s'il a été écarté : `mods_du_jeu.ps1 -Action Remettre -Quoi Injecteurs`.

## 6. Revenir à la version précédente

- **Fichiers du jeu.** Si l'instantané est « intact » (rapport), recopier `Z:\acrxs\versions_jeu\<ancienne>\jeu\` sur le dossier du jeu, jeu fermé. Sinon, demander l'ancienne version à Steam : ouvrir la console (`steam://open/console`) et taper `download_depot 3917090 3917093 8347583511572866987` pour la 0.6. Steam télécharge dans `steamapps\content\app_3917090\depot_3917093`. Recopier ensuite ce dossier sur celui du jeu.
- **Chaîne** : `basculer_version.ps1 -Vers 25170642 -Appliquer`, ou `git revert` du commit de bascule.
- **Mods** : `mods_du_jeu.ps1 -Action Remettre -Quoi Speciales,Tiers -Forcer`. `-Forcer` est nécessaire parce que l'appmanifest de Steam annonce toujours la nouvelle version.
- Steam pourra proposer de nouveau la mise à jour : ne pas lancer le jeu par Steam tant qu'on veut rester sur l'ancienne version.

## 7. Fichiers du kit

| Fichier | Rôle |
|---|---|
| `commun_maj.ps1` | Réglages et fonctions communes : état Steam, relevé, vue d'origine, `retoc list`, exports `acr-ref`. |
| `avant_mise_a_jour.ps1` | Relevé, instantané, retrait des mods (§ 3). |
| `mods_du_jeu.ps1` | Retrait et remise des mods par groupe (`Speciales`, `Tiers`, `Injecteurs`) ; `-Action Etat` montre où ils sont. |
| `apres_mise_a_jour.ps1` | Diagnostic de la nouvelle version (§ 4.1). |
| `comparer_versions.py` | Comparaison des deux versions et `RAPPORT.md`. Python, sans dépendance. |
| `basculer_version.ps1` | Passage de la chaîne à une autre version (§ 4.3) ; `-AutreDepot` pour l'essayer sur une copie du dépôt. |
| `reconstruire_speciales.ps1` | Reconstruction, rangement, installation (§ 4.3). |

## 8. Essais faits, et ce qui n'a pas pu l'être

Le 27/11/2026, sur la 0.6 :

- **Relevé** : 19 s. La liste des paquets est identique à celle de la vue d'origine existante. Le catalogue régénéré par la bascule est identique à `catalogue_jeu_25170642.txt.gz` (47 246 éléments).
- **Diagnostic à blanc** (`apres_mise_a_jour.ps1 -Essai`) : 21 s, aucun faux écart. Il voit ce que chaque mod remplace dans le jeu : le registre BioBio, 6 tables ; notre table, 7 ; nos routes et nos décors, rien.
- **Comparateur sur une fausse nouvelle version** (une table, une cellule de Hafren et l'enrobé modifiés, un objet du décor retiré, un niveau suédois ajouté) : chaque changement est classé au bon endroit, et l'objet retiré est bloquant.
- **Bascule** vers une fausse version 99999999, puis retour, sur une copie du dépôt : 30 scripts changés, BOM gardés ; fichiers identiques octet par octet après le retour.
- **Reconstruction complète sans installation** : 3 min 30 au total (Mazaugues-Rougiers 58 s, Sainte Baume 55 s, greffe 18 s, Grand Caunet et table 56 s). Les décors sont en place, et la table garde les 9 spéciales, 46 variantes et 5 lieux du jeu. Comparaison avec ce qui est installé, empreinte par empreinte :
  - Mazaugues-Rougiers et la Sainte Baume : **identiques** (167 morceaux sur 167) ;
  - Grand Caunet : seule la gomme de la ligne (`SkidIntensity`) de la cellule `22VG…` change. La version installée a été transposée valeur par valeur ; la chaîne la recalcule depuis l'export. L'écart est de 0,007 en médiane, 0,11 au plus (docs/23 § 23.14) ;
  - table commune : seule la longueur du Grand Caunet au menu change, 6,738 → 6,737 km (`4_construire` la calcule ; la table installée avait la valeur par défaut de `6_table_asphalte`) ;
  - greffe Munster : elle reçoit le micro-relief de 3,3 mm, que la version installée (25/11) n'a pas. Physique et officiels changent en conséquence.

  Cet essai a trouvé un défaut, corrigé depuis : la greffe était refaite sous le nom « La Sainte Baume ». Le script reprend maintenant le nom et la longueur de la spécification installée, et signale tout changement de ce qui est inscrit au menu.
- **Table sans BioBio** (`6_table_asphalte.ps1 -ModelesDuJeu`, retouche 0012) : 15 s. La relecture indépendante trouve toutes les lignes du jeu, intactes, plus notre lieu et nos 4 spéciales. Avec le registre BioBio, le nouvel `acr-ref` redonne exactement la table et la route du Grand Caunet d'avant. Installée et vue en jeu le 27/11/2026 : le menu marche (docs/19 § 19.5).

Ce qui n'a pas pu être essayé sans la vraie mise à jour :

- `acr-mappings dump` sur une autre version, et `--allow-build-mismatch` ;
- le comportement réel de Steam (remplacement ou modification sur place des fichiers) ;
- la conduite de la 0.7.

## 9. Le passage réel à la 0.7 (27/11/2026)

**Version** : 25170642 → **26756580** (manifeste 281689506583320103), 10,3 Go téléchargés. Steam a remplacé les fichiers : l'instantané de la 0.6 est intact (`Z:\acrxs\versions_jeu\25170642\jeu`). Le rapport est dans `Z:\acrxs\versions_jeu\26756580\RAPPORT.md`.

**Diagnostic, sans point bloquant :**

- **Fichier de correspondance** : `acr-mappings` a d'abord refusé la version, puis l'a lue avec `--allow-build-mismatch`. Le fichier est validé. Aucun type des tables du menu n'a changé.
- **Tables** : seule la Suède s'ajoute (2 spéciales, 14 variantes, 1 lieu, 1 plaque).
- **Hafren South** : les maillages de la route et du terrain passent de `MeshesTrack/Splits` à `GeneratedSplits`. 58 cellules, la BakedData et les officiels changent. La cellule du décor `1LS8…` ne change pas.
- **Munster** : 3 cellules sont retirées (512 → 509), aucune n'est utilisée par la greffe.
- **Physique** : 55 paquets de surfaces changent, dont `PM_SurfaceTarmacSmooth` (nouveaux paramètres de frottement) et le registre des surfaces (pourcentages d'adhérence).
- **Décors** : les 199 éléments du jeu cités par nos décors existent tous. 61 ont changé, dont des matériaux maîtres : c'est à regarder en jeu.

**Ce qu'il a fallu corriger pour reconstruire :**

| Arrêt | Cause | Correction |
|---|---|---|
| `surface-map-check` : 7 FAIL | `PM_SurfaceSnow` et `PM_SurfaceDeepSnow` n'existent plus (neiges de la Suède). | Retouche **0013** de `config/surface-map.toml` : `PM_SurfaceSnowSweden`, `PM_SurfaceDeepSnowSweden`, `PM_SurfaceSnowBankSweden` (bords de neige), `PM_SurfaceIceLivigno` (glace). Nos spéciales n'ont pas de neige. |
| `stage-build` : « DMSplineComponent property 2 before SplineCurves » | `DMSplineComponent` perd ses propriétés propres (8 → 1) : `SplineCurves` passe du rang 9 au rang 2, `MetaData` du rang 7 au rang 0. `Splines.cs` les avait en dur. | Retouche **0014** : rangs lus dans le fichier de correspondance (valeurs de la 0.6 en secours). |
| `greffe_munster.ps1` attend 512 cellules | 509 en 0.7 | Nombre attendu selon la version (512 / 509). L'habillage passe en entier : 418 cellules mises de côté, les mêmes 895 acteurs cachés. |

Les autres propriétés qu'`acr-ref` lit à des rangs fixes n'ont pas changé : `SplineMeshComponent` (murs de réapparition), `WorldPartitionRuntimeLevelStreamingCell` (cellules), `DMSplineMetadata` (gomme). `acr-ref` est reconstruit sur la copie propre (`Z:\acrxs\construction\acrxs_0012` : 0001 à 0010, 0012, 0014). Les versions précédentes sont gardées dans `bin\acr-ref.avant_0012` et `bin\acr-ref.avant_0014`.

**Reconstruction et installation** : Mazaugues-Rougiers 44 s, la Sainte Baume 55 s, la greffe 29 s, le Grand Caunet et la table 51 s. Les décors sont en place. La table garde les 11 spéciales, 60 variantes et 6 lieux du jeu. Le tout est installé depuis `Z:\acrxs\unreal\dist\maj_26756580_20261127_2351`. La relecture de ce que le jeu charge est conforme : 7 lieux, dont la Suède et « Sainte Baume Rallye » avec ses 4 spéciales.

**Vu en jeu par le directeur le 28/11/2026 : « ça marche »** (menu, chargement, décors).

**Reste à faire** : les nouvelles mesures d'adhérence et de retour de force au pilote (§ 5), qui serviront de référence en 0.7.
